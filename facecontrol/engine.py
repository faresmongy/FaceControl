"""منطق التحكم الخالص (بلا كاميرا ولا واجهة) — قابل للاختبار بالكامل.

الخيط الذي يعالج الكاميرا يستدعي Controller.step() مع كل إطار، والواجهة تستدعي
بقية الدوال. كل الحالة محمية بقفل واحد. كل الأزمنة بالثواني.
"""
import math
import threading
from collections import deque
from dataclasses import dataclass


@dataclass
class FaceSignals:
    yaw: float = 0.0       # درجات، موجب = يمين الشاشة
    pitch: float = 0.0     # درجات، موجب = أعلى
    nose_x: float = 0.5    # 0..1 في الصورة المعكوسة
    nose_y: float = 0.5
    blink_l: float = 0.0   # 0 مفتوحة .. 1 مغمضة
    blink_r: float = 0.0
    jaw: float = 0.0       # 0 مغلق .. 1 مفتوح


class OneEuro:
    """مرشح One Euro: تنعيم قوي عند الثبات وتأخير قليل عند الحركة السريعة."""

    def __init__(self, min_cutoff=1.0, beta=0.004, d_cutoff=1.0):
        self.min_cutoff, self.beta, self.d_cutoff = min_cutoff, beta, d_cutoff
        self.reset()

    def reset(self):
        self.x = None
        self.dx = 0.0

    @staticmethod
    def _alpha(cutoff, dt):
        r = 2 * math.pi * cutoff * dt
        return r / (r + 1)

    def __call__(self, x, dt):
        if self.x is None:
            self.x = x
            return x
        dt = max(dt, 1e-3)
        a_d = self._alpha(self.d_cutoff, dt)
        self.dx += a_d * ((x - self.x) / dt - self.dx)
        a = self._alpha(self.min_cutoff + self.beta * abs(self.dx), dt)
        self.x += a * (x - self.x)
        return self.x


class ClickEngine:
    """مصنّف إغماض العين.
    - أقل من blink_min_s            : رمشة لاإرادية تُتجاهل
    - blink_min_s .. right_click_s  : نقرة (تُؤجَّل double_click_gap لانتظار الثانية)
    - رمشتان متعمدتان               : نقر مزدوج
    - right_click_s .. drag_hold_s  : نقرة يمين
    - >= drag_hold_s                : بدء سحب، وتُفلت برمشة متعمدة
    """

    def __init__(self):
        self.reset()

    def reset(self):
        self.closed_since = None
        self.drag = False
        self.drag_armed = False
        self.pending_t = None
        self.wink_since = None
        self.wink_fired = False

    def held(self, now):
        return 0.0 if self.closed_since is None else now - self.closed_since

    def update(self, now, closed, still, wink, cfg):
        acts = []
        gap = cfg["double_click_gap"]
        if self.pending_t is not None and now - self.pending_t >= gap:
            second_started = (self.closed_since is not None and self.closed_since - self.pending_t < gap)
            if not second_started:
                acts.append("click")
                self.pending_t = None

        if wink and still and not closed and not self.drag:
            if self.wink_since is None:
                self.wink_since = now
            if not self.wink_fired and now - self.wink_since >= cfg["wink_hold_s"]:
                acts.append("double")
                self.wink_fired = True
                self.pending_t = None
        else:
            self.wink_since = None
            self.wink_fired = False

        if closed:
            if self.drag:
                if self.closed_since is None and not self.drag_armed:
                    self.closed_since = now
                return acts
            if self.closed_since is None:
                if still:
                    self.closed_since = now
            elif cfg["blink_drag"] and now - self.closed_since >= cfg["drag_hold_s"]:
                self.drag = self.drag_armed = True
                self.closed_since = self.pending_t = None
                acts.append("drag_start")
            return acts

        if self.drag:
            if self.drag_armed:
                self.drag_armed = False
            elif self.closed_since is not None:
                held = now - self.closed_since
                self.closed_since = None
                if held >= cfg["blink_min_s"]:
                    self.drag = False
                    acts.append("drag_end")
        elif self.closed_since is not None:
            held = now - self.closed_since
            started, self.closed_since = self.closed_since, None
            if cfg["blink_min_s"] <= held < cfg["right_click_s"]:
                if self.pending_t is not None and started - self.pending_t <= gap:
                    acts.append("double")
                    self.pending_t = None
                else:
                    self.pending_t = now
            elif cfg["right_click_s"] <= held < cfg["drag_hold_s"]:
                acts.append("right")
                self.pending_t = None
        return acts


class DwellEngine:
    """النقر بالتحديق: إبقاء المؤشر داخل دائرة صغيرة مدة معينة.
    بعد كل نقرة يجب إخراج المؤشر من الدائرة قبل نقرة جديدة."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.anchor = None
        self.since = 0.0
        self.armed = False       # لا نقرة حتى يتحرك المستخدم مرة على الأقل
        self.progress = 0.0

    def block(self, x, y):
        """بعد نقرة من مصدر آخر: لا تنقر ثانية في نفس المكان."""
        self.anchor, self.armed, self.progress = (x, y), False, 0.0

    def update(self, now, x, y, cfg):
        if self.anchor is None:
            self.anchor, self.since = (x, y), now
            return False
        if math.hypot(x - self.anchor[0], y - self.anchor[1]) > cfg["dwell_radius"]:
            self.anchor, self.since, self.armed, self.progress = (x, y), now, True, 0.0
            return False
        if not self.armed:
            return False
        self.progress = min((now - self.since) / cfg["dwell_time"], 1.0)
        if self.progress >= 1.0:
            self.armed, self.progress = False, 0.0
            return True
        return False


DWELL_ACTIONS = ("left", "right", "double", "drag", "scroll")


class Controller:
    LOST_RELEASE_S = 1.0
    SCROLL_IDLE_EXIT_S = 3.0
    CAL_SETTLE_S = 0.6

    def __init__(self, cfg, output, notify=None):
        self.cfg = cfg
        self.out = output
        self.notify = notify or (lambda event, data=None: None)
        self.lock = threading.RLock()
        self.clicks = ClickEngine()
        self.dwell = DwellEngine()
        self.fx = OneEuro()
        self.fy = OneEuro()
        self.paused = False
        self.suppress_dwell = False      # المؤشر فوق زر يملك مؤقته الخاص
        self.dwell_action = "left"
        self._reset_runtime()
        self.center = None

    def _reset_runtime(self):
        self.prev_t = None
        self.sw, self.sh = self.out.screen_size()
        self.x, self.y = self.sw / 2, self.sh / 2
        self.history = deque(maxlen=20)  # (t, x, y) لاسترجاع الموضع قبل بدء الإغماض
        self.eyes_closed = False
        self.dragging = False
        self.scrolling = False
        self.scroll_from_mouth = False
        self.scroll_ref = None
        self.scroll_acc = 0.0
        self.scroll_idle = None
        self.mouth_since = None
        self.mouth_latched = False
        self.lost_since = None
        self.cal = None

    # ── أوامر من الواجهة/الصوت ──────────────────────────────
    def start(self):
        with self.lock:
            self._reset_runtime()
            self.center = None
            self.clicks.reset()
            self.dwell.reset()
            self.fx.reset()
            self.fy.reset()
            self.paused = False

    def stop(self):
        with self.lock:
            self.release_all()
            self.cal = None

    def set_paused(self, paused):
        with self.lock:
            if paused == self.paused:
                return
            self.paused = paused
            self.release_all()
            self.notify("pause" if paused else "resume")

    def toggle_pause(self):
        self.set_paused(not self.paused)

    def set_dwell_action(self, action):
        if action in DWELL_ACTIONS:
            with self.lock:
                self.dwell_action = action
                self.dwell.block(self.x, self.y)
                self.notify("dwell_action", action)

    def recenter(self):
        with self.lock:
            self.center = None
            self.fx.reset()
            self.fy.reset()
            self.notify("recenter")

    def calibrate(self, phase, now, duration=2.0):
        """phase: 'open' (يضبط المركز أيضاً) أو 'closed'."""
        with self.lock:
            self.release_all()
            self.cal = {"phase": phase, "start": now, "end": now + duration, "samples": []}

    def release_all(self):
        with self.lock:
            if self.dragging:
                self.dragging = False
                self.out.up()
            self.scrolling = False
            self.clicks.reset()
            self.dwell.block(self.x, self.y)

    def drag(self, on):
        with self.lock:
            if on and not self.dragging and not self.paused:
                self.dragging = True
                self.out.down()
                self.notify("drag_start")
            elif not on and self.dragging:
                self.dragging = False
                self.clicks.drag = False
                self.out.up()
                self.notify("drag_end")

    # ── كل إطار ────────────────────────────────────────────
    def step(self, sig, now):
        with self.lock:
            dt = min(now - self.prev_t, 0.2) if self.prev_t is not None else 1 / 30
            self.prev_t = now
            if sig is None:
                return self._lost(now)
            self.lost_since = None
            cfg = self.cfg
            if self.cal:
                self._calibration(sig, now)
                return self._snapshot(sig, now)

            thresh = cfg["blink_thresh"]
            both = min(sig.blink_l, sig.blink_r)   # الغمزة لا تُحسب إغماضاً
            self.eyes_closed = both > (thresh - 0.08 if self.eyes_closed else thresh)
            wink = (cfg["wink_double"] and max(sig.blink_l, sig.blink_r) > thresh
                    and both < thresh - 0.2)

            target = self._target(sig)
            speed = self._move(sig, target, now, dt, wink)
            still = speed < 0.12 * self.sh         # بكسل/ثانية

            self._mouth(sig, now)
            if self.scrolling:
                self._scroll(target, now, dt)

            if cfg["blink_click"] and not self.paused and not self.scrolling:
                for act in self.clicks.update(now, self.eyes_closed, still, wink, cfg):
                    self._do_blink(act)
            else:
                self.clicks.reset()

            if (cfg["dwell_click"] and not self.paused and not self.scrolling
                    and not self.suppress_dwell and not self.eyes_closed):
                if self.dwell.update(now, self.x, self.y, cfg):
                    self._do_dwell()
            elif self.suppress_dwell:
                self.dwell.block(self.x, self.y)
            else:
                self.dwell.progress = 0.0
                self.dwell.since = now
            return self._snapshot(sig, now)

    def _lost(self, now):
        if self.lost_since is None:
            self.lost_since = now
        elif now - self.lost_since > self.LOST_RELEASE_S and (self.dragging or self.scrolling):
            self.release_all()
            self.notify("face_lost_release")
        self.clicks.closed_since = None
        self.clicks.pending_t = None
        self.dwell.block(self.x, self.y)
        self.mouth_since = None
        return self._snapshot(None, now)

    def _target(self, sig):
        cfg = self.cfg
        if cfg["pointer_source"] == "rotation":
            raw = (sig.yaw, -sig.pitch)
            span = (16.0, 12.0)           # درجات من المركز إلى حافة الشاشة
        else:
            raw = (sig.nose_x, sig.nose_y)
            span = (0.14, 0.11)
        if self.center is None or self.center[0] != cfg["pointer_source"]:
            self.center = (cfg["pointer_source"], raw[0], raw[1])
        nx = (raw[0] - self.center[1]) / span[0] * cfg["sensitivity"]
        ny = (raw[1] - self.center[2]) / span[1] * cfg["sensitivity"] * cfg["vertical_boost"]
        if cfg["invert_x"]:
            nx = -nx
        if cfg["invert_y"]:
            ny = -ny
        if cfg["acceleration"]:           # دقة قرب المركز وسرعة عند الأطراف
            r = math.hypot(nx, ny)
            gain = 0.75 + 0.25 * min(r / 0.5, 1.0) + max(r - 0.5, 0) * 0.35
            nx, ny = nx * gain, ny * gain
        return (min(max(self.sw / 2 * (1 + nx), 0), self.sw - 1),
                min(max(self.sh / 2 * (1 + ny), 0), self.sh - 1))

    def _move(self, sig, target, now, dt, wink):
        thresh = self.cfg["blink_thresh"]
        closing = (self.cfg["blink_click"] and
                   (min(sig.blink_l, sig.blink_r) > thresh * 0.7 or wink))
        if self.scrolling:
            return 0.0
        if closing and not self.dragging:
            # ارجع إلى موضع ما قبل بدء الإغماض بلحظة ثم جمّد
            if self.history:
                past = [p for p in self.history if p[0] <= now - 0.12]
                if past:
                    _, self.x, self.y = past[-1]
                    self.out.move(self.x, self.y)
                    self.history.clear()
            return 0.0
        smooth = self.cfg["smoothing"]
        self.fx.min_cutoff = self.fy.min_cutoff = 3.0 / smooth
        nx, ny = self.fx(target[0], dt), self.fy(target[1], dt)
        speed = math.hypot(nx - self.x, ny - self.y) / dt
        self.x, self.y = nx, ny
        self.history.append((now, nx, ny))
        self.out.move(nx, ny)
        return speed

    def _mouth(self, sig, now):
        cfg = self.cfg
        if not cfg["mouth_scroll"] or self.paused:
            self.mouth_since = None
            return
        if sig.jaw > cfg["mouth_thresh"]:
            if self.mouth_since is None:
                self.mouth_since = now
            if not self.mouth_latched and now - self.mouth_since >= cfg["mouth_hold_s"]:
                self.mouth_latched = True
                if self.scrolling:
                    self._end_scroll()
                else:
                    self._begin_scroll(from_mouth=True)
        elif sig.jaw < cfg["mouth_thresh"] * 0.6:
            self.mouth_since = None
            self.mouth_latched = False

    def _begin_scroll(self, from_mouth):
        self.scrolling = True
        self.scroll_from_mouth = from_mouth
        self.scroll_ref = None
        self.scroll_acc = 0.0
        self.scroll_idle = None
        self.clicks.reset()
        self.notify("scroll_on")

    def _end_scroll(self):
        self.scrolling = False
        self.dwell.block(self.x, self.y)
        self.fx.reset()
        self.fy.reset()
        self.notify("scroll_off")

    def _scroll(self, target, now, dt):
        if self.scroll_ref is None:
            self.scroll_ref = target[1]
        diff = (target[1] - self.scroll_ref) / self.sh
        dead = 0.07
        if abs(diff) <= dead:
            self.scroll_acc = 0.0
            if self.scroll_idle is None:
                self.scroll_idle = now
            elif not self.scroll_from_mouth and now - self.scroll_idle >= self.SCROLL_IDLE_EXIT_S:
                self._end_scroll()
            return
        self.scroll_idle = None
        if self.paused:
            return
        self.scroll_acc += self.cfg["scroll_speed"] * min((abs(diff) - dead) / 0.15, 3.0) * dt
        notches = int(self.scroll_acc)
        if notches:
            self.scroll_acc -= notches
            self.out.scroll(-notches if diff > 0 else notches)

    def _do_blink(self, act):
        if act == "drag_start":
            self.drag(True)
            return
        if act == "drag_end":
            self.drag(False)
            return
        if self.dragging:
            self.drag(False)
            return
        if act == "click":
            self.out.click("left")
        elif act == "right":
            self.out.click("right")
        elif act == "double":
            self.out.double_click()
        self.dwell.block(self.x, self.y)
        self.notify(act)

    def _do_dwell(self):
        act = self.dwell_action
        if self.dragging:
            self.drag(False)
        elif act == "drag":
            self.drag(True)
            return                     # يبقى وضع السحب حتى الإفلات
        elif act == "scroll":
            self._begin_scroll(from_mouth=False)
        elif act == "double":
            self.out.double_click()
            self.notify("double")
        else:
            self.out.click(act)
            self.notify("click" if act == "left" else "right")
        if self.dwell_action != "left":
            self.dwell_action = "left"
            self.notify("dwell_action", "left")

    def _calibration(self, sig, now):
        cal = self.cal
        if now - cal["start"] >= self.CAL_SETTLE_S:
            cal["samples"].append(((sig.blink_l + sig.blink_r) / 2, sig))
        if now < cal["end"]:
            return
        self.cal = None
        samples = cal["samples"]
        if len(samples) < 8:
            self.notify("cal_failed", cal["phase"])
            return
        blink = sorted(s[0] for s in samples)[len(samples) // 2]
        if cal["phase"] == "open":
            self.open_level = blink
            self.center = None
            self.fx.reset()
            self.fy.reset()
            # تقدير مبدئي يُستبدل بدقة أعلى بعد معايرة الإغماض
            self.cfg["blink_thresh"] = min(max(blink + 0.35, 0.35), 0.65)
            self.notify("cal_open_done", blink)
        else:
            opened = getattr(self, "open_level", 0.1)
            if blink - opened < 0.2:
                self.notify("cal_failed", "closed")
                return
            self.cfg["blink_thresh"] = opened + (blink - opened) * 0.55
            self.notify("cal_closed_done", blink)

    def _snapshot(self, sig, now):
        held = self.clicks.held(now)
        return {
            "face": sig is not None,
            "paused": self.paused,
            "dragging": self.dragging,
            "scrolling": self.scrolling,
            "calibrating": self.cal["phase"] if self.cal else None,
            "eyes_closed": self.eyes_closed and sig is not None,
            "blink": 0.0 if sig is None else min(sig.blink_l, sig.blink_r),
            "jaw": 0.0 if sig is None else sig.jaw,
            "dwell": self.dwell.progress,
            "held": held,
            "dwell_action": self.dwell_action,
        }

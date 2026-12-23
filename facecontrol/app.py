"""ربط المحرك والكاميرا والصوت بالواجهة."""
import argparse
import logging
import sys
import time

from PySide6.QtCore import QAbstractNativeEventFilter, QLockFile, QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import QApplication, QMessageBox

from . import APP_NAME, __version__, commands
from .config import Config, data_dir, setup_logging
from .engine import Controller
from .output import Sounds, SystemOutput, open_app
from .ui import theme
from .ui.keyboard import KeyboardWindow
from .ui.main_window import MainWindow
from .ui.overlay import Ring, Toolbar
from .ui.widgets import DwellHub
from .ui.wizard import SetupWizard
from .vision import CameraWorker
from .voice import Speaker, VoiceService
from .words import Predictor

log = logging.getLogger(__name__)

ACTIVITY = {"click": "نقرة", "right": "نقرة يمين", "double": "نقر مزدوج", "drag_start": "بدأ السحب",
            "drag_end": "تم الإفلات", "scroll_on": "بدأ التمرير", "scroll_off": "انتهى التمرير",
            "pause": "إيقاف مؤقت", "resume": "استئناف", "recenter": "تم توسيط المؤشر",
            "cal_open_done": "تمت معايرة الوضع الطبيعي", "cal_closed_done": "تمت معايرة الإغماض",
            "cal_failed": "فشلت المعايرة", "face_lost_release": "اختفى الوجه فتم الإفلات"}


class Bridge(QObject):
    """ينقل الأحداث من خيوط الخلفية إلى خيط الواجهة."""
    frame = Signal(object, object, object, int)
    camera_error = Signal(str)
    event = Signal(str, object)
    voice_text = Signal(str)
    voice_status = Signal(str, str)


class Hotkey(QAbstractNativeEventFilter):
    """Ctrl+Alt+P على ويندوز: إيقاف مؤقت من أي برنامج."""
    ID = 0x4643

    def __init__(self, callback):
        super().__init__()
        self.callback = callback
        self.ok = False
        if sys.platform == "win32":
            import ctypes
            self.ok = bool(ctypes.windll.user32.RegisterHotKey(None, self.ID, 0x0001 | 0x0002 | 0x4000, ord("P")))

    def nativeEventFilter(self, event_type, message):
        if self.ok and event_type == b"windows_generic_MSG":
            from ctypes import wintypes
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == 0x0312 and msg.wParam == self.ID:
                self.callback()
                return True, 0
        return False, 0


class Application(QObject):
    def __init__(self, qapp, cfg=None, output=None):
        super().__init__()
        self.qapp = qapp
        self.cfg = cfg or Config()
        theme.apply(qapp, self.cfg["theme"])
        self.out = output or SystemOutput()
        self.bridge = Bridge()
        self.controller = Controller(self.cfg, self.out, notify=lambda name, data=None: self.bridge.event.emit(name, data))
        self.sounds = Sounds(self.cfg)
        self.speaker = Speaker(self.cfg)
        self.predictor = Predictor()
        self.hub = DwellHub(self.cfg)
        self.worker = CameraWorker(self.cfg, self.controller, self._on_frame_thread,
                                   self.bridge.camera_error.emit)
        self.voice = VoiceService(self.cfg, self.speaker, self.bridge.voice_text.emit,
                                  self.bridge.voice_status.emit)
        self.ring = Ring()
        self.wizard = None
        self.active = False
        self.last_preview = 0.0
        self.last_frame_at = 0.0
        self._stall_notice = False
        self.bridge.frame.connect(self._on_frame)
        self.bridge.camera_error.connect(self._on_camera_error)
        self.bridge.event.connect(self._on_event)
        self.bridge.voice_text.connect(self._on_voice_text)
        self.bridge.voice_status.connect(self._on_voice_status)
        self._build_windows()
        self.save_timer = QTimer(self, singleShot=True, interval=800, timeout=self.cfg.save)
        self.sync = QTimer(self, interval=33, timeout=self._sync)
        self.sync.start()
        self.hotkey = Hotkey(self.toggle_pause)
        qapp.installNativeEventFilter(self.hotkey)
        if sys.platform == "win32" and not self.hotkey.ok:
            self.window.add_activity("تعذّر تسجيل Ctrl+Alt+P لأن برنامجاً آخر يستخدمه. "
                                     "الإيقاف المؤقت من النافذة يعمل.")
        qapp.aboutToQuit.connect(self.shutdown)

    def _build_windows(self):
        self.window = MainWindow(self.cfg, self.hub, self.predictor)
        self.keyboard = KeyboardWindow(self.cfg, self.hub, self.out, self.predictor,
                                       self.speaker, self.sounds)
        self.toolbar = Toolbar(self.hub, self.controller.set_dwell_action, self.toggle_keyboard,
                               self.controller.recenter, self.toggle_pause)
        w = self.window
        w.start_requested.connect(self.start)
        w.stop_requested.connect(self.stop)
        w.pause_requested.connect(self.toggle_pause)
        w.calibrate_requested.connect(self.calibrate)
        w.recenter_requested.connect(self.controller.recenter)
        w.keyboard_requested.connect(self.toggle_keyboard)
        w.voice_requested.connect(self.toggle_voice)
        w.settings_changed.connect(self._settings_changed)
        w.theme_changed.connect(lambda name: QTimer.singleShot(0, lambda: self.change_theme(name)))
        w.closing.connect(self.qapp.quit)
        w.set_running(False)

    def change_theme(self, name):
        """يعيد بناء النوافذ كي تُرسم الأيقونات بألوان المظهر الجديد."""
        theme.apply(self.qapp, name)
        old = (self.window, self.keyboard, self.toolbar)
        page = self.window.pages.currentIndex()
        geometry = self.window.saveGeometry()
        keyboard_open = self.keyboard.isVisible()
        self.hub.reset_current()
        self._build_windows()
        self.window.restoreGeometry(geometry)
        self.window.set_running(self.active)
        self.window.pages.setCurrentIndex(page)
        self.window.nav.button(page).setChecked(True)
        if self.voice.running:
            self.window.set_voice("listening", "")
        self.window.show()
        for widget in old:
            widget.hide()
            widget.deleteLater()
        if keyboard_open:
            self.keyboard.open()
        self._show_toolbar()

    def show(self, first_run=None):
        self.window.show()
        if first_run if first_run is not None else not self.cfg["onboarded"]:
            QTimer.singleShot(200, self.run_wizard)
        elif self.cfg["start_tracking_on_launch"]:
            QTimer.singleShot(400, self.start)

    # ── التتبع ──
    def start(self):
        if self.active:
            return
        if not self.worker.start():
            self.window.add_activity("الكاميرا ما زالت تُغلق، أعد المحاولة")
            return
        self.active = True
        self.last_frame_at = time.monotonic()
        self._stall_notice = False
        self.hub.enabled = True
        self.window.set_running(True)
        self.window.camera.message = "جارٍ تشغيل الكاميرا…"
        self.window.camera.update()
        self._show_toolbar()
        if self.cfg["voice_on_start"]:
            self.voice.start()
        self.window.add_activity("بدأ التحكم")

    def stop(self):
        if not self.active:
            return
        self.active = False
        self.worker.stop()
        self.hub.enabled = False
        self.hub.reset_current()
        self.toolbar.hide()
        self.ring.hide()
        self.window.set_running(False)
        self.window.add_activity("توقف التحكم")

    def toggle_pause(self):
        if self.active:
            self.controller.toggle_pause()

    def toggle_keyboard(self):
        if self.keyboard.isVisible():
            self.keyboard.hide()
        else:
            self.keyboard.open()

    def toggle_voice(self):
        self.voice.stop() if self.voice.running else self.voice.start()

    def calibrate(self):
        """معايرة كاملة بمرحلتين مع إرشاد صوتي."""
        if not self.active:
            return
        self.speaker.say("انظر للأمام وعيناك مفتوحتان")
        self._calibrating_full = self.cfg["blink_click"]
        self.controller.calibrate("open", time.monotonic(), 3.0)

    def run_wizard(self):
        wizard = SetupWizard(self.hub, self.window)
        self.wizard = wizard
        was_active = self.active
        wizard.method_chosen.connect(self.window.set_method)

        def camera():
            self.start()
            self.controller.set_paused(True)     # لا نقرات عشوائية أثناء الإعداد

        wizard.camera_needed.connect(camera)
        wizard.calibrate.connect(
            lambda phase, s: self.controller.calibrate(phase, time.monotonic(), s))
        wizard.exec()
        self.wizard = None
        self.cfg["onboarded"] = True
        self.cfg.save()
        if self.active:
            self.controller.set_paused(False)
            if wizard.result() != SetupWizard.DialogCode.Accepted and not was_active:
                self.stop()

    # ── أحداث ──
    def _on_frame_thread(self, rgb, landmarks, snap, fps):
        now = time.monotonic()
        preview = now - self.last_preview >= 1 / 20
        if preview:
            self.last_preview = now
        self.bridge.frame.emit(rgb if preview else None, landmarks, snap, fps)

    def _on_frame(self, rgb, landmarks, snap, fps):
        if not self.active:
            return
        self.last_frame_at = time.monotonic()
        self.hub.eyes_closed = snap["eyes_closed"]
        if self.wizard and rgb is not None:
            self.wizard.on_frame(rgb, landmarks, snap)
        if rgb is not None:
            if self.window.isVisible() and not self.window.isMinimized():
                self.window.camera.set_frame(rgb, landmarks)
                self.window.update_snapshot(snap, fps)
            self.toolbar.set_state(snap["dwell_action"], snap["paused"], self.cfg["dwell_click"])
        # الحلقة حول المؤشر
        if snap["dwell"] > 0:
            self.ring.show_progress(snap["dwell"], theme.C["accent"])
        elif snap["held"] > 0.2 and not snap["dragging"]:
            held, c = snap["held"], self.cfg
            if held < c["right_click_s"]:
                color = theme.C["ok" if held >= c["blink_min_s"] else "accent"]
                self.ring.show_progress(held / c["right_click_s"], color)
            else:
                self.ring.show_progress(held / c["drag_hold_s"], theme.C["warn"])
        else:
            self.ring.show_progress(0, "")

    def _sync(self):
        self._check_camera_frames()
        # لا نقر تحديقي عاماً فوق أزرار تملك مؤقتها الخاص أو فوق نوافذنا الطافية
        pos = self.cursor_pos()
        self.hub.paused = self.controller.paused
        zones = [self.keyboard] if self.cfg["key_dwell"] else []
        over = self.hub.over_button or any(
            w.isVisible() and w.frameGeometry().contains(pos) for w in zones)
        self.controller.suppress_dwell = bool(over)

    def _check_camera_frames(self):
        """لو توقفت الصور فالكاميرا غالباً مفتوحة عند برنامج آخر: أظهر رسالة وأعد المحاولة."""
        if not self.active:
            return
        if time.monotonic() - self.last_frame_at <= 2.5:
            self._stall_notice = False
            return
        if self._stall_notice:
            return
        self._stall_notice = True
        self.window.camera.clear("لا تصل صور من الكاميرا. قد تكون مستخدمة في برنامج آخر، "
                                 "وسأحاول فتحها مرة أخرى.")
        self.window.add_activity("الكاميرا لا ترسل صوراً")

    @staticmethod
    def cursor_pos():
        from PySide6.QtGui import QCursor
        return QCursor.pos()

    def _on_camera_error(self, message):
        self.stop()
        self.window.camera.clear(message)
        self.window.add_activity("مشكلة في الكاميرا")
        self.sounds.play("error")
        if self.wizard:
            self.wizard.on_error(message)

    def _on_event(self, name, data):
        if name in ("pause", "resume"):
            self._show_toolbar()
        if name in ACTIVITY:
            self.window.add_activity(ACTIVITY[name])
        self.sounds.play("cal" if name.startswith("cal_") and name != "cal_failed"
                         else "error" if name == "cal_failed" else name)
        if name in ("cal_open_done", "cal_closed_done", "cal_failed"):
            self.cfg.save()
            for s in self.window.sliders:
                s.refresh()
            if self.wizard:
                self.wizard.on_calibration(name != "cal_failed")
            elif name == "cal_open_done" and getattr(self, "_calibrating_full", False):
                self.speaker.say("الآن أغمض عينيك حتى تسمع النغمة")
                QTimer.singleShot(2800, lambda: self.active and self.controller.calibrate(
                    "closed", time.monotonic(), 3.0))
            elif name != "cal_failed":
                self.speaker.say("تمت المعايرة")

    def _on_voice_status(self, state, message):
        self.window.set_voice(state, message)
        if state == "error":
            self.window.add_activity(message)

    def _on_voice_text(self, text):
        action, arg = commands.match(text)
        self.window.voice_state.setText(f"سمعت: «{text}»")
        if action is None:
            return
        # أثناء الإيقاف المؤقت لا يُقبل إلا ما يعيد التحكم أو يوقفه
        if self.controller.paused and action not in ("resume", "start", "stop", "calibrate"):
            return
        self.run_command(action, arg)

    def run_command(self, action, arg=None):
        o, c = self.out, self.controller
        table = {
            "left_click": lambda: o.click("left"), "right_click": lambda: o.click("right"),
            "double_click": o.double_click, "drag_on": lambda: c.drag(True),
            "drag_off": lambda: c.drag(False), "scroll_up": lambda: o.scroll(5),
            "scroll_down": lambda: o.scroll(-5), "zoom_in": lambda: o.hotkey("ctrl", "+"),
            "zoom_out": lambda: o.hotkey("ctrl", "-"), "copy": lambda: o.hotkey("ctrl", "c"),
            "paste": lambda: o.hotkey("ctrl", "v"), "cut": lambda: o.hotkey("ctrl", "x"),
            "undo": lambda: o.hotkey("ctrl", "z"), "redo": lambda: o.hotkey("ctrl", "y"),
            "select_all": lambda: o.hotkey("ctrl", "a"), "delete": lambda: o.press("delete"),
            "enter": lambda: o.press("enter"), "escape": lambda: o.press("esc"),
            "alt_tab": lambda: o.hotkey("alt", "tab"), "desktop": lambda: o.hotkey("win", "d"),
            "open_browser": lambda: open_app("browser"), "open_notepad": lambda: open_app("notepad"),
            "open_calc": lambda: open_app("calc"), "keyboard": self.keyboard.open,
            "close_keyboard": self.keyboard.hide, "calibrate": self.calibrate,
            "recenter": c.recenter, "pause": lambda: c.set_paused(True),
            "resume": lambda: c.set_paused(False), "start": self.start, "stop": self.stop,
            "type": lambda: o.type_text(arg),
        }
        table[action]()
        title = commands.COMMANDS.get(action, ("كتابة بالصوت",))[0]
        self.window.add_activity(f"أمر صوتي: {title}")

    def _show_toolbar(self):
        if self.active and (self.cfg["show_toolbar"] or self.controller.paused):
            if not self.toolbar.isVisible():
                self.toolbar.set_state(self.controller.dwell_action, self.controller.paused,
                                       self.cfg["dwell_click"])
                self.toolbar.dock()
                self.toolbar.show()
        else:
            self.toolbar.hide()

    def _settings_changed(self):
        self.save_timer.start()
        self._show_toolbar()
        if self.keyboard.isVisible():
            self.keyboard.refresh()

    def shutdown(self):
        self.voice.stop()
        self.worker.stop(wait=True)
        self.controller.release_all()
        self.cfg.save()
        for w in (self.keyboard, self.toolbar, self.ring):
            w.hide()


def self_test():
    """فحص سريع للنسخة المبنية: المكتبات والملفات المرفقة والنموذج."""
    import numpy as np
    from .config import resource
    from .vision import FaceDetector, find_model
    problems = []
    for module in ("pyautogui", "pyttsx3", "speech_recognition", "pyaudio", "vosk"):
        try:
            __import__(module)
        except Exception as e:
            if sys.platform == "win32" or module == "pyautogui":
                problems.append(f"{module}: {e}")
    model = find_model()
    if model is None:
        problems.append("face_landmarker.task missing")
    else:
        d = FaceDetector(model)
        d.detect(np.zeros((480, 640, 3), np.uint8))
        d.close()
    for rel in ("data/words_ar.txt", "data/words_en.txt", "assets/fonts"):
        if not resource(*rel.split("/")).exists():
            problems.append(f"{rel} missing")
    print("SELF TEST:", "OK" if not problems else problems, flush=True)
    logging.info("self test: %s", problems or "OK")
    return 1 if problems else 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog=APP_NAME)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--version", action="version", version=__version__)
    args = parser.parse_args(argv)
    setup_logging()
    log.info("starting %s %s", APP_NAME, __version__)
    if args.self_test:
        return self_test()
    qapp = QApplication(sys.argv[:1])
    qapp.setApplicationName(APP_NAME)
    qapp.setQuitOnLastWindowClosed(False)
    qapp.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    theme.load_fonts()
    lock = QLockFile(str(data_dir() / "app.lock"))
    if not lock.tryLock(100):
        QMessageBox.information(None, "Face Control", "البرنامج يعمل بالفعل.")
        return 0
    try:
        app = Application(qapp)
        app.show()
        return qapp.exec()
    except Exception as e:
        log.critical("startup failed", exc_info=True)
        QMessageBox.critical(None, "Face Control", f"تعذّر تشغيل البرنامج:\n{e}\n\nالتفاصيل في مجلد السجل.")
        return 1

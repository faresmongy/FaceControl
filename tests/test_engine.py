import pytest

from facecontrol.engine import Controller, FaceSignals

FPS = 30


class Sim:
    def __init__(self, cfg, out):
        self.events = []
        self.c = Controller(cfg, out, notify=lambda e, d=None: self.events.append(e))
        self.c.start()
        self.t = 100.0
        self.snap = None

    def run(self, seconds, **kw):
        sig = None if kw.get("lost") else FaceSignals(**kw)
        for _ in range(round(seconds * FPS)):
            self.t += 1 / FPS
            self.snap = self.c.step(sig, self.t)
        return self

    def blink(self, seconds):
        return self.run(seconds, blink_l=0.9, blink_r=0.9).run(0.1)


@pytest.fixture
def sim(cfg, out):
    return Sim(cfg, out).run(1.0)


def test_natural_blink_ignored(sim, out):
    for _ in range(5):
        sim.blink(0.2).run(0.5)
    assert out.names() == []


def test_deliberate_blink_is_single_click(sim, out):
    sim.blink(0.5).run(1.0)
    assert out.calls and out.names() == ["click"]


def test_two_blinks_are_one_double_click(sim, out):
    sim.blink(0.45).run(0.2).blink(0.45).run(1.0)
    assert out.names() == ["double_click"]


def test_long_blink_is_right_click(sim, out):
    sim.blink(1.3).run(1.0)
    assert [c for c in out.calls if c[0] != "move"] == [("click", "right")]


def test_blink_drag_and_release(sim, out):
    sim.blink(2.3).run(0.5)
    assert out.names() == ["down"]
    sim.run(0.5, yaw=8)
    sim.run(0.8, yaw=8).blink(0.5).run(1.0, yaw=8)
    assert out.names() == ["down", "up"]


def test_wink_does_not_click(sim, out):
    sim.run(0.8, blink_l=0.9, blink_r=0.05).run(1.0)
    assert out.names() == []


def test_head_right_and_up_moves_right_and_up(sim, out):
    sim.run(1.5, yaw=8, pitch=6)
    assert sim.c.x > 1200 and sim.c.y < 400


def test_pointer_frozen_while_eyes_closing(sim):
    sim.run(1.0, yaw=5)
    before = sim.c.x
    sim.run(0.5, yaw=9, blink_l=0.9, blink_r=0.9)
    assert abs(sim.c.x - before) < 5


def test_pointer_stays_inside_screen(sim, out):
    sim.run(2.0, yaw=80, pitch=-80)
    assert sim.c.x <= 1919 and sim.c.y <= 1079


def test_dwell_clicks_once_until_moved(cfg, out):
    cfg["dwell_click"], cfg["blink_click"] = True, False
    s = Sim(cfg, out).run(3.0)
    assert out.names() == []                      # لا نقرة قبل أول حركة
    s.run(0.7, yaw=7).run(6.0, yaw=7)
    assert out.names() == ["click"]
    s.run(0.7, yaw=-7).run(4.0, yaw=-7)
    assert out.names() == ["click", "click"]


def test_dwell_action_is_one_shot(cfg, out):
    cfg["dwell_click"] = True
    s = Sim(cfg, out).run(0.5)
    s.c.set_dwell_action("right")
    s.run(0.7, yaw=7).run(3.0, yaw=7)
    assert ("click", "right") in out.calls and s.c.dwell_action == "left"


def test_dwell_drag_then_drop(cfg, out):
    cfg["dwell_click"] = True
    s = Sim(cfg, out).run(0.5)
    s.c.set_dwell_action("drag")
    s.run(0.7, yaw=7).run(3.0, yaw=7)
    assert out.names() == ["down"]
    s.run(0.7, yaw=-7).run(3.0, yaw=-7)
    assert out.names() == ["down", "up"]


def test_suppressed_dwell_over_own_buttons(cfg, out):
    cfg["dwell_click"] = True
    s = Sim(cfg, out).run(0.5)
    s.c.suppress_dwell = True
    s.run(0.7, yaw=7).run(3.0, yaw=7)
    assert out.names() == []


def test_mouth_scroll(sim, out):
    sim.run(0.2, jaw=0.8).run(0.5)                  # فتحة قصيرة (كلام) تُتجاهل
    assert not sim.c.scrolling
    sim.run(0.8, jaw=0.8).run(0.5)
    assert sim.c.scrolling
    sim.run(1.0, pitch=-8)
    scrolls = [c[1] for c in out.calls if c[0] == "scroll"]
    assert scrolls and all(n < 0 for n in scrolls)
    sim.run(0.8, jaw=0.8)
    assert not sim.c.scrolling


def test_dwell_scroll_exits_when_head_is_neutral(cfg, out):
    cfg["dwell_click"] = True
    s = Sim(cfg, out).run(0.5)
    s.c.set_dwell_action("scroll")
    s.run(0.7, yaw=7).run(1.5, yaw=7)
    assert s.c.scrolling
    s.run(4.0, yaw=7)
    assert not s.c.scrolling


def test_pause_blocks_clicks_but_pointer_moves(sim, out):
    sim.c.set_paused(True)
    sim.blink(0.5).run(1.0, yaw=8)
    assert out.names() == [] and sim.c.x > 1200


@pytest.mark.parametrize("how", ["pause", "stop", "lost"])
def test_drag_never_stays_pressed(sim, out, how):
    sim.c.drag(True)
    if how == "pause":
        sim.c.set_paused(True)
    elif how == "stop":
        sim.c.stop()
    else:
        sim.run(1.5, lost=True)
    assert out.names() == ["down", "up"] and not sim.c.dragging


def test_two_phase_calibration(sim, cfg):
    sim.c.calibrate("open", sim.t, 2.0)
    sim.run(2.2, blink_l=0.15, blink_r=0.15)
    sim.c.calibrate("closed", sim.t, 2.0)
    sim.run(2.2, blink_l=0.65, blink_r=0.65)
    assert "cal_closed_done" in sim.events
    assert 0.35 < cfg["blink_thresh"] < 0.55


def test_calibration_fails_if_eyes_not_closed(sim):
    sim.c.calibrate("open", sim.t, 2.0)
    sim.run(2.2, blink_l=0.1, blink_r=0.1)
    sim.c.calibrate("closed", sim.t, 2.0)
    sim.run(2.2, blink_l=0.15, blink_r=0.15)
    assert "cal_failed" in sim.events

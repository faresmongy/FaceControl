import numpy as np
import pytest
from PySide6.QtCore import QPoint

from facecontrol.app import Application


@pytest.fixture
def app(qapp, cfg, out):
    a = Application(qapp, cfg, out)
    a.show(first_run=False)
    qapp.processEvents()
    yield a
    a.shutdown()
    for w in (a.window, a.keyboard, a.toolbar):
        w.hide()
        w.deleteLater()


def button(widget, text):
    from facecontrol.ui.widgets import DwellButton
    return next(b for b in widget.findChildren(DwellButton) if b.text().strip(" ") == text)


def test_arabic_typing_and_send(app, out):
    k = app.keyboard
    k.open()
    for ch in "دأ":
        button(k, ch).click()
    button(k, "إرسال").click()
    assert ("type_text", "دأ") in out.calls and k.text == ""


def test_english_is_lowercase_and_shift_once(app):
    k = app.keyboard
    k.open()
    k.show_page("en")
    button(k, "⇧").click()
    button(k, "a").click()
    button(k, "a").click()
    assert k.text == "Aa"


def test_direct_mode_word_completion(app, cfg, out):
    k = app.keyboard
    cfg["type_direct"] = True
    k.open()
    k.type_key("م")
    k.type_key("س")
    word = k.predictions[0].text()
    k.insert_word(0)
    assert out.names().count("press") == 2 and ("type_text", word + " ") in out.calls


def test_no_dangerous_shortcuts():
    from facecontrol.ui.keyboard import SHORTCUTS
    assert not {"win+l", "alt+f4"} & {k for _, k in SHORTCUTS}


def test_dwell_button_fires_once_and_not_while_eyes_closed(app, qapp):
    k = app.keyboard
    k.open()
    qapp.processEvents()
    b = button(k, "إرسال")
    k.text = "x"
    fired = []
    b.clicked.connect(lambda: fired.append(1))
    pos = b.mapToGlobal(QPoint(b.width() // 2, b.height() // 2))
    hub = app.hub
    hub.timer.stop()
    hub.enabled = True
    hub.eyes_closed = True
    for i in range(100):
        hub.tick(pos, i * 0.05)
    assert not fired
    hub.eyes_closed = False
    for i in range(100, 300):
        hub.tick(pos, i * 0.05)
    assert fired == [1]


def test_voice_command_blocked_while_paused(app, out):
    app.controller.paused = True
    app._on_voice_text("حذف")
    assert out.names() == []
    app._on_voice_text("استئناف")
    assert not app.controller.paused


def test_every_command_has_a_handler(app, monkeypatch):
    from facecontrol import commands
    monkeypatch.setattr("facecontrol.app.open_app", lambda n: None)
    for action in commands.COMMANDS:
        app.run_command(action)


def test_theme_switch_and_settings(app, cfg, qapp):
    app.window.set_method("dwell")
    assert cfg["dwell_click"] and not cfg["blink_click"]
    cfg["theme"] = "light"
    app.change_theme("light")
    qapp.processEvents()
    assert app.window.isVisible()


def test_wizard_dwell_flow(app, qapp):
    from facecontrol.ui.wizard import SetupWizard
    w = SetupWizard(app.hub, app.window)
    w.method = "dwell"
    w.show()
    w.steps.setCurrentIndex(2)
    w._run_phase("open", 1.0)
    w.on_calibration(True)
    assert w.steps.currentIndex() == 3
    w.close()


def test_camera_failure_resets_ui(app, monkeypatch):
    monkeypatch.setattr(app.worker, "start", lambda: True)
    app.start()
    app._on_frame(np.zeros((48, 64, 3), np.uint8), None, app.controller.step(None, 1.0), 30)
    app._on_camera_error("تعذّر فتح الكاميرا")
    assert not app.active and not app.hub.enabled and not app.toolbar.isVisible()


def test_stop_needs_confirmation(app, monkeypatch):
    monkeypatch.setattr(app.worker, "start", lambda: True)
    app.start()
    app.window.start_button.click()
    assert app.active
    app.window.start_button.click()
    assert not app.active


def test_command_buttons_dwell_only_for_dwell_users_or_when_paused(app, cfg):
    b = app.toolbar.pause_button
    assert not b.dwell_allowed()
    app.hub.paused = True
    assert b.dwell_allowed()
    app.hub.paused = False
    cfg["dwell_click"] = True
    assert b.dwell_allowed()


def test_toolbar_appears_when_paused_even_if_hidden(app, cfg, monkeypatch, qapp):
    monkeypatch.setattr(app.worker, "start", lambda: True)
    cfg["show_toolbar"] = False
    app.start()
    assert not app.toolbar.isVisible()
    app.controller.set_paused(True)
    qapp.processEvents()
    assert app.toolbar.isVisible()


def test_camera_thread_end_to_end(app, qapp, monkeypatch, cfg):
    """خيط الكاميرا الحقيقي + MediaPipe مع كاميرا مزيفة تبث صورة وجه."""
    import time
    data = pytest.importorskip("skimage.data")
    from test_vision import MODEL
    if not MODEL.is_file():
        pytest.skip("face_landmarker.task not present")
    frame = data.astronaut()[:, ::-1, ::-1].copy()       # BGR معكوسة كما تأتي من الكاميرا

    class FakeCapture:
        def __init__(self, *a):
            pass

        def isOpened(self):
            return True

        def set(self, *a):
            return True

        def read(self):
            time.sleep(0.03)
            return True, frame.copy()

        def release(self):
            pass

    monkeypatch.setattr("cv2.VideoCapture", FakeCapture)
    monkeypatch.setattr("facecontrol.vision.find_model", lambda: MODEL)
    app.start()
    end = time.time() + 15
    while time.time() < end and app.window.camera.image is None:
        qapp.processEvents()
        time.sleep(0.01)
    assert app.window.camera.image is not None and app.window.camera.landmarks
    app.controller.set_paused(True)
    app.stop()
    app.worker.stop(wait=True)
    assert not app.worker.running

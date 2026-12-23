import json
import logging

import pytest

from facecontrol import commands
from facecontrol.config import DEFAULTS, Config
from facecontrol.words import Predictor


@pytest.mark.parametrize("text,action", [
    ("كليك", "left_click"), ("إفلات", "drag_off"), ("افلت", "drag_off"), ("معايرة", "calibrate"),
    ("توقف مؤقت", "pause"), ("افتح الكيبورد", "keyboard"), ("اقفل الكيبورد", "close_keyboard"),
    ("حذف", "delete"), ("انا مش عايز حذف الملف ده", None), ("send", None), ("support", None),
    ("انا رايح فوق السطح دلوقتي", None), ("خروج", None),
])
def test_commands(text, action):
    assert commands.match(text)[0] == action


def test_dictation_keeps_original_spelling():
    assert commands.match("اكتب إزيك يا أحمد") == ("type", "إزيك يا أحمد")


def test_config_rejects_bad_values(tmp_path):
    p = tmp_path / "s.json"
    p.write_text(json.dumps({"sensitivity": "fast", "smoothing": 999, "theme": "pink",
                             "dwell_click": 1, "junk": 5}), encoding="utf-8")
    c = Config(p)
    assert c["sensitivity"] == DEFAULTS["sensitivity"] and c["smoothing"] == 10
    assert c["theme"] == "dark" and c["dwell_click"] is False
    p.write_text("{broken", encoding="utf-8")
    assert Config(p)["smoothing"] == DEFAULTS["smoothing"]


def test_config_roundtrip(tmp_path):
    c = Config(tmp_path / "s.json")
    c["dwell_click"] = True
    c.save()
    assert Config(tmp_path / "s.json")["dwell_click"] is True


def test_prediction_and_learning(tmp_path):
    p = Predictor(tmp_path / "w.json")
    assert p.predict("مس", "ar") and all(w.startswith("مس") for w in p.predict("مس", "ar"))
    assert all(w.lower().startswith("hel") for w in p.predict("Hel", "en"))
    for _ in range(3):
        p.learn("أنا عطشان جداً")
    assert p.predict("أنا ", "ar")[0] == "عطشان"
    assert Predictor(tmp_path / "w.json").predict("أنا ", "ar")[0] == "عطشان"
    p.forget()
    assert Predictor(tmp_path / "w.json").counts == {}


def test_log_level_comes_from_the_environment(monkeypatch):
    from facecontrol.config import _log_level
    monkeypatch.delenv("FACECONTROL_LOG_LEVEL", raising=False)
    assert _log_level() == logging.INFO
    monkeypatch.setenv("FACECONTROL_LOG_LEVEL", "debug")
    assert _log_level() == logging.DEBUG
    monkeypatch.setenv("FACECONTROL_LOG_LEVEL", "nonsense")
    assert _log_level() == logging.INFO

"""الإعدادات والمسارات وسجل الأخطاء."""
import json
import logging
import os
import sys
import threading
from logging.handlers import RotatingFileHandler
from pathlib import Path

from . import APP_NAME


def data_dir() -> Path:
    base = os.environ.get("FACECONTROL_HOME")
    if base:
        p = Path(base)
    elif sys.platform == "win32":
        p = Path(os.environ.get("APPDATA", Path.home())) / APP_NAME
    else:
        p = Path.home() / ".config" / APP_NAME.lower()
    p.mkdir(parents=True, exist_ok=True)
    return p


def resource(*parts) -> Path:
    """ملف مرفق مع البرنامج (يعمل من المصدر ومن داخل PyInstaller)."""
    base = getattr(sys, "_MEIPASS", None)
    root = Path(base) if base else Path(__file__).resolve().parent.parent
    return root.joinpath(*parts)


# المفتاح: (القيمة الافتراضية، الحد الأدنى، الحد الأقصى) للأرقام، أو (الافتراضي، الاختيارات) للنصوص
SPEC = {
    # المؤشر
    "pointer_source": ("rotation", ("rotation", "nose")),
    "sensitivity": (1.0, 0.4, 2.5),
    "vertical_boost": (1.25, 0.6, 2.0),
    "smoothing": (5, 1, 10),
    "acceleration": (True,),
    "invert_x": (False,),
    "invert_y": (False,),
    # الرمش
    "blink_click": (True,),
    "blink_thresh": (0.45, 0.2, 0.85),
    "blink_min_s": (0.35, 0.2, 0.8),
    "right_click_s": (1.0, 0.7, 2.0),
    "drag_hold_s": (2.0, 1.5, 4.0),
    "double_click_gap": (0.55, 0.35, 1.2),
    "blink_drag": (True,),
    "wink_double": (False,),
    "wink_hold_s": (0.45, 0.25, 1.0),
    # النقر بالتحديق
    "dwell_click": (False,),
    "dwell_time": (1.2, 0.5, 3.0),
    "dwell_radius": (32, 12, 80),
    # السكرول
    "mouth_scroll": (True,),
    "mouth_thresh": (0.40, 0.15, 0.8),
    "mouth_hold_s": (0.6, 0.3, 1.5),
    "scroll_speed": (10, 3, 30),
    # الكيبورد
    "key_dwell": (True,),
    "key_dwell_time": (1.0, 0.4, 2.5),
    "word_prediction": (True,),
    "learn_words": (True,),
    "type_direct": (False,),
    # الصوت
    "voice_engine": ("offline", ("offline", "online")),
    "voice_language": ("ar-EG", ("ar-EG", "ar-SA", "en-US")),
    "voice_on_start": (False,),
    "tts_enabled": (True,),
    "tts_speed": (170, 90, 260),
    "sounds": (True,),
    # عام
    "theme": ("dark", ("dark", "light")),
    "camera_index": (0, 0, 5),
    "start_tracking_on_launch": (False,),
    "show_toolbar": (True,),
    "onboarded": (False,),
}
DEFAULTS = {k: v[0] for k, v in SPEC.items()}


def validate(key, value):
    """يعيد قيمة صالحة، أو None إن تعذّر قبولها."""
    spec = SPEC.get(key)
    if spec is None:
        return None
    default = spec[0]
    if isinstance(default, bool):
        return value if isinstance(value, bool) else None
    if isinstance(default, str):
        return value if value in spec[1] else None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value:
        return None
    value = max(spec[1], min(spec[2], value))
    return int(round(value)) if isinstance(default, int) else float(value)


class Config:
    def __init__(self, path: Path = None):
        self.path = path or data_dir() / "settings.json"
        self._data = dict(DEFAULTS)
        self._lock = threading.RLock()
        self.load()

    def __getitem__(self, key):
        return self._data[key]

    def __setitem__(self, key, value):
        v = validate(key, value)
        if v is None:
            raise ValueError(f"invalid setting {key}={value!r}")
        with self._lock:
            self._data[key] = v

    def load(self):
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            for k, v in data.items():
                v = validate(k, v)
                if v is not None:
                    self._data[k] = v
        except FileNotFoundError:
            pass
        except Exception:
            logging.getLogger(__name__).exception("settings file unreadable; using defaults")

    def save(self):
        with self._lock:
            tmp = self.path.with_suffix(".tmp")
            try:
                tmp.write_text(json.dumps(self._data, ensure_ascii=False, indent=2), encoding="utf-8")
                os.replace(tmp, self.path)
            except OSError:
                logging.getLogger(__name__).exception("could not save settings")

    def reset(self):
        keep = self._data["onboarded"]
        with self._lock:
            self._data = dict(DEFAULTS)
            self._data["onboarded"] = keep


def _log_level():
    """مستوى السجل: INFO افتراضياً، ويمكن تغييره بمتغير FACECONTROL_LOG_LEVEL."""
    level = logging.getLevelName(os.environ.get("FACECONTROL_LOG_LEVEL", "INFO").upper())
    return level if isinstance(level, int) else logging.INFO


def setup_logging():
    logdir = data_dir() / "logs"
    logdir.mkdir(exist_ok=True)
    handler = RotatingFileHandler(logdir / "facecontrol.log", maxBytes=500_000,
                                  backupCount=3, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.setLevel(_log_level())
    root.addHandler(handler)
    sys.excepthook = lambda t, v, tb: logging.critical("unhandled", exc_info=(t, v, tb))
    threading.excepthook = lambda a: logging.critical(
        "unhandled in thread", exc_info=(a.exc_type, a.exc_value, a.exc_traceback))
    return logdir

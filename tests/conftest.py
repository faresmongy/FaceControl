import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["FACECONTROL_HOME"] = tempfile.mkdtemp(prefix="fc-test-")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest  # noqa: E402


class FakeOutput:
    def __init__(self):
        self.calls = []

    def screen_size(self):
        return (1920, 1080)

    def __getattr__(self, name):
        def record(*args, **kwargs):
            self.calls.append((name, *args))
        return record

    def names(self, *ignore):
        return [c[0] for c in self.calls if c[0] not in ("move", *ignore)]


@pytest.fixture
def out():
    return FakeOutput()


@pytest.fixture
def cfg(tmp_path):
    from facecontrol.config import Config
    return Config(tmp_path / "settings.json")


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])

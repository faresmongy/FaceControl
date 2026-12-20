"""يعمل فقط إن وُجد ملف النموذج و scikit-image (صورة وجه للاختبار)."""
import os
from pathlib import Path

import pytest

from facecontrol.config import resource
from facecontrol.vision import FaceDetector, signals_from_result

MODEL = Path(os.environ.get("FACECONTROL_MODEL", resource("face_landmarker.task")))


def test_real_model_on_photo():
    data = pytest.importorskip("skimage.data")
    if not MODEL.is_file():
        pytest.skip("face_landmarker.task not present")
    d = FaceDetector(MODEL)
    sig = signals_from_result(d.detect(data.astronaut().copy()))
    d.close()
    assert sig is not None
    assert sig.blink_l < 0.3 and sig.blink_r < 0.3 and sig.jaw < 0.3
    assert abs(sig.yaw) < 30 and abs(sig.pitch) < 40

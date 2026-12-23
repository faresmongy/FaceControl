"""الكاميرا + MediaPipe → FaceSignals. تعمل في خيط مستقل يملك الكاميرا وحده."""
import logging
import math
import os
import shutil
import sys
import threading
import time
import urllib.request

from .config import data_dir, resource
from .engine import FaceSignals

log = logging.getLogger(__name__)

MODEL_NAME = "face_landmarker.task"
MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/"
             "face_landmarker/face_landmarker/float16/1/face_landmarker.task")
MODEL_MIN_BYTES = 1_000_000


def find_model():
    for p in (resource(MODEL_NAME), data_dir() / MODEL_NAME):
        if p.is_file() and p.stat().st_size > MODEL_MIN_BYTES:
            return p
    return None


def download_model():
    dest = data_dir() / MODEL_NAME
    tmp = dest.with_suffix(".part")
    try:
        with urllib.request.urlopen(MODEL_URL, timeout=30) as r, open(tmp, "wb") as f:
            shutil.copyfileobj(r, f)
        if tmp.stat().st_size < MODEL_MIN_BYTES:
            raise IOError("incomplete model download")
        os.replace(tmp, dest)
        return dest
    finally:
        if tmp.exists():
            tmp.unlink()


def signals_from_result(result):
    """نتيجة FaceLandmarker (لصورة معكوسة) → FaceSignals أو None."""
    if not result.face_landmarks or not result.face_blendshapes:
        return None
    lm = result.face_landmarks[0]
    shapes = {c.category_name: c.score for c in result.face_blendshapes[0]}
    yaw = pitch = 0.0
    if result.facial_transformation_matrixes:
        m = result.facial_transformation_matrixes[0]
        fx, fy, fz = float(m[0][2]), float(m[1][2]), float(m[2][2])   # اتجاه نظر الوجه
        yaw = math.degrees(math.atan2(fx, fz))
        pitch = math.degrees(math.atan2(fy, math.hypot(fx, fz)))
    return FaceSignals(yaw=yaw, pitch=pitch, nose_x=lm[1].x, nose_y=lm[1].y,
                       blink_l=shapes.get("eyeBlinkLeft", 0.0),
                       blink_r=shapes.get("eyeBlinkRight", 0.0),
                       jaw=shapes.get("jawOpen", 0.0))


class FaceDetector:
    def __init__(self, model_path):
        import mediapipe as mp
        self.mp = mp
        vision = mp.tasks.vision
        opts = vision.FaceLandmarkerOptions(
            # القراءة كـ bytes تتفادى مشاكل المسارات غير ASCII (اسم مستخدم عربي)
            base_options=mp.tasks.BaseOptions(model_asset_buffer=model_path.read_bytes()),
            running_mode=vision.RunningMode.VIDEO, num_faces=1,
            output_face_blendshapes=True, output_facial_transformation_matrixes=True,
            min_face_detection_confidence=0.5, min_face_presence_confidence=0.5,
            min_tracking_confidence=0.5)
        self.landmarker = vision.FaceLandmarker.create_from_options(opts)
        self.last_ts = 0

    def detect(self, rgb):
        ts = max(self.last_ts + 1, int(time.monotonic() * 1000))
        self.last_ts = ts
        image = self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=rgb)
        return self.landmarker.detect_for_video(image, ts)

    def close(self):
        self.landmarker.close()


class CameraWorker:
    """on_frame(rgb, landmarks|None, snapshot, fps) و on_error(message) من خيط الكاميرا."""

    def __init__(self, cfg, controller, on_frame, on_error):
        self.cfg, self.controller = cfg, controller
        self.on_frame, self.on_error = on_frame, on_error
        self._stop = threading.Event()
        self._thread = None

    @property
    def running(self):
        return bool(self._thread and self._thread.is_alive() and not self._stop.is_set())

    def start(self):
        if self.running:
            return True
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=3)
            if self._thread.is_alive():
                log.warning("previous camera thread still running; not starting a second one")
                return False
        self._stop = threading.Event()
        self.controller.start()
        self._thread = threading.Thread(target=self._run, args=(self._stop,), daemon=True)
        self._thread.start()
        return True

    def stop(self, wait=False):
        self._stop.set()
        self.controller.stop()
        if wait and self._thread:
            self._thread.join(timeout=3)
            if self._thread.is_alive():
                log.warning("camera thread did not finish within 3 s; "
                            "the device may still be open")

    def _open(self, cv2):
        index = self.cfg["camera_index"]
        cap = (cv2.VideoCapture(index, cv2.CAP_DSHOW) if sys.platform == "win32"
               else cv2.VideoCapture(index))
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        cap.set(cv2.CAP_PROP_FPS, 30)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        return cap

    def _open_error_message(self, cv2):
        """رسالة مختلفة: كاميرا مشغولة مقابل كاميرا غير موجودة."""
        try:
            probe = cv2.VideoCapture(self.cfg["camera_index"])
            if probe.isOpened():
                probe.release()
                return ("الكاميرا موجودة لكن برنامجاً آخر يستخدمها. "
                        "أغلق البرنامج الآخر ثم اضغط «ابدأ التحكم» مرة أخرى.")
        except Exception:
            log.exception("camera probe failed")
        return "لم يتم العثور على كاميرا متصلة. وصّل الكاميرا ثم اضغط «ابدأ التحكم» مرة أخرى."

    def _run(self, stop):
        cap = detector = None
        try:
            import cv2
            model = find_model() or download_model()
            detector = FaceDetector(model)
            cap = self._open(cv2)
            if not cap.isOpened():
                self.on_error(self._open_error_message(cv2))
                return
            fails = frames = fps = 0
            mark = time.monotonic()
            while not stop.is_set():
                if cap is None:
                    stop.wait(1.0)
                    if stop.is_set():
                        break
                    try:
                        cap = self._open(cv2)
                        fails = 0
                        log.info("camera reopened")
                    except Exception:
                        log.exception("could not reopen the camera; retrying")
                    continue
                ok, frame = cap.read()
                if not ok:
                    fails += 1
                    self.controller.step(None, time.monotonic())
                    stop.wait(0.05)
                    if fails >= 40:
                        log.warning("camera stalled, reopening")
                        cap.release()
                        cap = None
                    continue
                fails = 0
                rgb = cv2.cvtColor(cv2.flip(frame, 1), cv2.COLOR_BGR2RGB)
                result = detector.detect(rgb)
                if stop.is_set():
                    break
                sig = signals_from_result(result)
                snap = self.controller.step(sig, time.monotonic())
                frames += 1
                if time.monotonic() - mark >= 1.0:
                    fps, frames, mark = frames, 0, time.monotonic()
                self.on_frame(rgb, result.face_landmarks[0] if sig else None, snap, fps)
        except Exception as e:
            log.exception("camera worker crashed")
            self.on_error(f"توقف التتبع بسبب خطأ: {e}")
        finally:
            stop.set()
            self.controller.stop()
            if cap is not None:
                cap.release()
            if detector is not None:
                detector.close()

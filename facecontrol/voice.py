"""التعرف الصوتي (Vosk بلا إنترنت، أو Google عبر الإنترنت) والنطق."""
import json
import logging
import queue
import threading
import time

from .config import data_dir, resource

log = logging.getLogger(__name__)


class Speaker:
    """pyttsx3 يُهيَّأ ويُستعمل في خيط واحد. quiet_until يمنع سماع البرنامج لنفسه."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.quiet_until = 0.0
        self.available = True
        self._q = queue.Queue()
        self._thread = None

    def say(self, text, force=False):
        if not text or not (force or self.cfg["tts_enabled"]) or not self.available:
            return
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, daemon=True)
            self._thread.start()
        while not self._q.empty():
            try:
                self._q.get_nowait()
            except queue.Empty:
                break
        self._q.put(text)

    def _run(self):
        try:
            import pyttsx3
            engine = pyttsx3.init()
        except Exception:
            log.exception("text to speech unavailable")
            self.available = False
            return
        while True:
            text = self._q.get()
            self.quiet_until = time.monotonic() + 60
            try:
                engine.setProperty("rate", self.cfg["tts_speed"])
                if any("؀" <= c <= "ۿ" for c in text):
                    for v in engine.getProperty("voices"):
                        desc = f"{v.id} {v.name}".lower()
                        if "ar-" in desc or "arabic" in desc or "hoda" in desc or "naayf" in desc:
                            engine.setProperty("voice", v.id)
                            break
                engine.say(text)
                engine.runAndWait()
            except Exception:
                log.exception("speech failed")
            self.quiet_until = time.monotonic() + 1.0


def vosk_model_dir(language):
    code = language.split("-")[0]
    for p in (data_dir() / f"vosk-{code}", resource(f"vosk-{code}")):
        if (p / "am").is_dir() or (p / "conf").is_dir():
            return p
    return None


class VoiceService:
    """on_text(text) و on_status(state, message) من خيط الصوت. state: loading|listening|off|error."""

    def __init__(self, cfg, speaker, on_text, on_status):
        self.cfg, self.speaker = cfg, speaker
        self.on_text, self.on_status = on_text, on_status
        self._stop = None

    @property
    def running(self):
        return self._stop is not None and not self._stop.is_set()

    def start(self):
        if self.running:
            return
        self._stop = threading.Event()
        threading.Thread(target=self._run, args=(self._stop,), daemon=True).start()

    def stop(self):
        if self._stop:
            self._stop.set()
        self.on_status("off", "")

    def _deliver(self, text, stop):
        if text and not stop.is_set() and time.monotonic() >= self.speaker.quiet_until:
            self.on_text(text)

    def _fail(self, stop, message):
        if not stop.is_set():
            stop.set()
            self.on_status("error", message)

    def _run(self, stop):
        self.on_status("loading", "")
        try:
            if self.cfg["voice_engine"] == "offline":
                self._offline(stop)
            else:
                self._online(stop)
        except ImportError as e:
            log.exception("voice dependency missing")
            self._fail(stop, f"مكتبة الصوت غير متوفرة: {e.name}")
        except Exception as e:
            log.exception("voice failed")
            self._fail(stop, f"تعذّر تشغيل الميكروفون: {e}")

    def _offline(self, stop):
        path = vosk_model_dir(self.cfg["voice_language"])
        if path is None:
            self._fail(stop, "نموذج الصوت غير مثبّت. راجع «دليل الصوت» أو اختر التعرف عبر الإنترنت.")
            return
        import pyaudio
        import vosk
        vosk.SetLogLevel(-1)
        rec = vosk.KaldiRecognizer(vosk.Model(str(path)), 16000)
        pa = pyaudio.PyAudio()
        stream = None
        try:
            stream = pa.open(format=pyaudio.paInt16, channels=1, rate=16000, input=True,
                             frames_per_buffer=4000)
            self.on_status("listening", "")
            while not stop.is_set():
                if rec.AcceptWaveform(stream.read(4000, exception_on_overflow=False)):
                    self._deliver(json.loads(rec.Result()).get("text", "").strip(), stop)
        finally:
            if stream is not None:
                stream.close()
            pa.terminate()

    def _online(self, stop):
        import speech_recognition as sr
        rec = sr.Recognizer()
        rec.pause_threshold = 0.6
        mic = sr.Microphone()
        with mic as src:
            rec.adjust_for_ambient_noise(src, duration=0.8)
        self.on_status("listening", "")
        while not stop.is_set():
            try:
                with mic as src:
                    audio = rec.listen(src, timeout=2, phrase_time_limit=6)
                if stop.is_set() or time.monotonic() < self.speaker.quiet_until:
                    continue
                self._deliver(rec.recognize_google(audio, language=self.cfg["voice_language"]), stop)
            except (sr.WaitTimeoutError, sr.UnknownValueError):
                pass
            except sr.RequestError:
                log.warning("speech service unreachable", exc_info=True)
                self.on_status("listening", "لا يوجد اتصال بالإنترنت")
                stop.wait(3)

"""إخراج الماوس والكيبورد. على ويندوز يُكتب النص بـ SendInput يونيكود (يدعم العربية)."""
import ctypes
import logging
import os
import subprocess
import sys
import threading

log = logging.getLogger(__name__)
IS_WIN = sys.platform == "win32"


def _pg():
    import pyautogui
    pyautogui.FAILSAFE = False
    pyautogui.PAUSE = 0
    return pyautogui


if IS_WIN:
    from ctypes import wintypes

    class _KI(ctypes.Structure):
        _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                    ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]

    class _MI(ctypes.Structure):        # أكبر عضو في الاتحاد، يحدد حجم INPUT
        _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                    ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
                    ("dwExtraInfo", ctypes.c_size_t)]

    class _U(ctypes.Union):
        _fields_ = [("ki", _KI), ("mi", _MI)]

    class _INPUT(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("u", _U)]


class SystemOutput:
    def __init__(self):
        self.pg = _pg()

    def screen_size(self):
        if IS_WIN:
            u = ctypes.windll.user32
            return u.GetSystemMetrics(0), u.GetSystemMetrics(1)
        return tuple(self.pg.size())

    def _safe(self, fn, *args, **kw):
        try:
            fn(*args, **kw)
        except Exception:
            log.exception("input injection failed")

    def move(self, x, y):
        if IS_WIN:
            ctypes.windll.user32.SetCursorPos(int(x), int(y))
        else:
            self._safe(self.pg.moveTo, int(x), int(y), _pause=False)

    def click(self, button="left"):
        self._safe(self.pg.click, button=button)

    def double_click(self):
        self._safe(self.pg.doubleClick)

    def down(self):
        self._safe(self.pg.mouseDown)

    def up(self):
        self._safe(self.pg.mouseUp)

    def scroll(self, notches):
        # pyautogui على ويندوز يمرر القيمة كما هي، و120 = نقرة عجلة واحدة
        self._safe(self.pg.scroll, int(notches) * (120 if IS_WIN else 1))

    def press(self, key):
        self._safe(self.pg.press, key)

    def hotkey(self, *keys):
        self._safe(self.pg.hotkey, *keys)

    def type_text(self, text):
        if not text:
            return
        if IS_WIN:
            self._safe(self._send_unicode, text)
        else:
            self._safe(self._paste, text)

    def _send_unicode(self, text):
        data = text.encode("utf-16-le")
        events = []
        for i in range(0, len(data), 2):
            unit = int.from_bytes(data[i:i + 2], "little")
            for flags in (0x0004, 0x0004 | 0x0002):       # UNICODE ثم KEYUP
                events.append(_INPUT(1, _U(ki=_KI(0, unit, flags, 0, 0))))
        arr = (_INPUT * len(events))(*events)
        sent = ctypes.windll.user32.SendInput(len(events), arr, ctypes.sizeof(_INPUT))
        if sent != len(events):
            log.warning("SendInput sent %s of %s (elevated target window?)", sent, len(events))

    def _paste(self, text):
        import pyperclip
        pyperclip.copy(text)
        self.pg.hotkey("ctrl", "v")


APPS = {"browser": "https://www.google.com", "notepad": "notepad",
        "calc": "calc", "explorer": "explorer"}


def open_app(name):
    target = APPS.get(name)      # قائمة داخلية فقط
    if not target:
        return
    try:
        if IS_WIN:
            os.startfile(target)
        else:
            subprocess.Popen(["xdg-open", target])
    except Exception:
        log.exception("could not open %s", name)


class Sounds:
    TONES = {"click": [(880, 60)], "right": [(520, 90)], "double": [(880, 40), (1040, 40)],
             "drag_start": [(520, 60), (700, 60)], "drag_end": [(700, 60), (520, 60)],
             "scroll_on": [(700, 80)], "scroll_off": [(500, 80)], "pause": [(400, 150)],
             "resume": [(800, 150)], "cal": [(660, 90), (880, 120)], "key": [(1000, 30)],
             "error": [(220, 150)]}

    def __init__(self, cfg):
        self.cfg = cfg
        self._busy = threading.Lock()

    def play(self, name):
        if not (IS_WIN and self.cfg["sounds"] and name in self.TONES):
            return

        def run():
            if not self._busy.acquire(blocking=False):
                return
            try:
                import winsound
                for f, d in self.TONES[name]:
                    winsound.Beep(f, d)
            except Exception:
                log.warning("could not play the %s cue", name, exc_info=True)
            finally:
                self._busy.release()

        threading.Thread(target=run, daemon=True).start()


def set_autostart(enabled):
    """تشغيل البرنامج مع ويندوز (مفتاح Run للمستخدم الحالي)."""
    if not IS_WIN:
        return False
    import winreg
    cmd = f'"{sys.executable}"'
    if not getattr(sys, "frozen", False):
        from pathlib import Path
        cmd += f' "{Path(__file__).resolve().parent.parent / "run.py"}"'
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                        r"Software\Microsoft\Windows\CurrentVersion\Run", 0,
                        winreg.KEY_SET_VALUE) as k:
        if enabled:
            winreg.SetValueEx(k, "FaceControl", 0, winreg.REG_SZ, cmd)
        else:
            try:
                winreg.DeleteValue(k, "FaceControl")
            except FileNotFoundError:
                pass
    return True


def get_autostart():
    if not IS_WIN:
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Run") as k:
            winreg.QueryValueEx(k, "FaceControl")
        return True
    except OSError:
        return False

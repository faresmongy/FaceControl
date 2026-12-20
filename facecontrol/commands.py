"""جدول الأوامر الصوتية والمطابقة (كلمة كاملة، مع تطبيع عربي)."""
import re

# action: (العنوان المعروض، العبارات)
COMMANDS = {
    "left_click": ("نقرة", ["كليك", "انقر", "اضغط", "click"]),
    "right_click": ("نقرة يمين", ["كليك يمين", "يمين", "right click"]),
    "double_click": ("نقر مزدوج", ["نقر مزدوج", "دبل", "دبل كليك", "double click"]),
    "drag_on": ("بدء السحب", ["اسحب", "سحب", "drag"]),
    "drag_off": ("إفلات", ["إفلات", "افلت", "سيب", "drop"]),
    "scroll_up": ("تمرير لأعلى", ["لأعلى", "فوق", "scroll up"]),
    "scroll_down": ("تمرير لأسفل", ["لأسفل", "تحت", "scroll down"]),
    "zoom_in": ("تكبير", ["تكبير", "كبر", "zoom in"]),
    "zoom_out": ("تصغير", ["تصغير", "صغر", "zoom out"]),
    "copy": ("نسخ", ["نسخ", "انسخ", "copy"]),
    "paste": ("لصق", ["لصق", "الصق", "paste"]),
    "cut": ("قص", ["قص", "cut"]),
    "undo": ("تراجع", ["تراجع", "undo"]),
    "redo": ("إعادة", ["إعادة", "redo"]),
    "select_all": ("تحديد الكل", ["تحديد الكل", "select all"]),
    "delete": ("حذف", ["حذف", "امسح", "delete"]),
    "enter": ("إدخال", ["إدخال", "إنتر", "enter"]),
    "escape": ("هروب", ["هروب", "escape"]),
    "alt_tab": ("تبديل النوافذ", ["تبديل", "switch window"]),
    "desktop": ("سطح المكتب", ["سطح المكتب", "show desktop"]),
    "open_browser": ("فتح المتصفح", ["افتح جوجل", "افتح المتصفح", "open google"]),
    "open_notepad": ("فتح المفكرة", ["افتح المفكرة", "مفكرة", "open notepad"]),
    "open_calc": ("فتح الحاسبة", ["افتح الحاسبة", "حاسبة", "calculator"]),
    "keyboard": ("لوحة المفاتيح", ["كيبورد", "لوحة المفاتيح", "افتح الكيبورد", "keyboard"]),
    "close_keyboard": ("إغلاق الكيبورد", ["اقفل الكيبورد", "أغلق الكيبورد", "close keyboard"]),
    "calibrate": ("معايرة", ["معايرة", "calibrate"]),
    "recenter": ("توسيط المؤشر", ["توسيط", "وسط", "center"]),
    "pause": ("إيقاف مؤقت", ["توقف مؤقت", "استراحة", "pause"]),
    "resume": ("استئناف", ["استئناف", "كمل", "resume"]),
    "start": ("بدء التحكم", ["ابدأ التحكم", "start tracking"]),
    "stop": ("إيقاف التتبع", ["إيقاف التتبع", "stop tracking"]),
}
# لا تُنفَّذ إلا إذا كانت الجملة كلها هي الأمر
EXACT_ONLY = {"delete", "stop", "escape", "cut", "left_click", "right_click", "double_click",
              "scroll_up", "scroll_down", "recenter"}
TYPE_PREFIXES = ("اكتب", "type")
_MARKS = re.compile(r"[ً-ٰٟـ]")


def norm(text):
    text = _MARKS.sub("", text.lower().strip())
    for a, b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ى", "ي"), ("ة", "ه")):
        text = text.replace(a, b)
    return " ".join(text.split())


_TABLE = sorted(((norm(p), a) for a, (_, ps) in COMMANDS.items() for p in ps),
                key=lambda x: -len(x[0]))


def match(text):
    """يعيد (action, argument) أو (None, None)."""
    words = text.strip().split()
    if len(words) > 1 and norm(words[0]) in TYPE_PREFIXES:
        return "type", " ".join(words[1:])
    t = norm(text)
    for phrase, action in _TABLE:
        if t == phrase:
            return action, None
    for phrase, action in _TABLE:
        if action not in EXACT_ONLY and re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", t):
            if len(t.split()) <= len(phrase.split()) + 1:      # جملة قصيرة لا حديث عابر
                return action, None
    return None, None

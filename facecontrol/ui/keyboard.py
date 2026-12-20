"""كيبورد الشاشة: عربي/إنجليزي/أرقام/اختصارات/برامج/عبارات سريعة."""
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLineEdit, QSizePolicy,
                               QStackedWidget, QVBoxLayout, QWidget)

from ..output import open_app
from . import theme
from .overlay import FLOATING, no_activate
from .widgets import DwellButton

LAYOUTS = {
    "ar": ["ض ص ث ق ف غ ع ه خ ح ج د", "ش س ي ب ل ا ت ن م ك ط ذ", "ئ ء ؤ ر لا ى ة و ز ظ أ إ", "آ ، . ؟ !"],
    "en": ["q w e r t y u i o p", "a s d f g h j k l", "z x c v b n m , . ?"],
    "num": ["1 2 3 4 5 6 7 8 9 0", "+ - * / = < > ( ) %", "@ # $ & _ \" ' : ; !", "[ ] { } \\ | ~ ^ ` ?"],
}
SHORTCUTS = [
    ("نسخ", "ctrl+c"), ("لصق", "ctrl+v"), ("قص", "ctrl+x"), ("تراجع", "ctrl+z"), ("إعادة", "ctrl+y"),
    ("تحديد الكل", "ctrl+a"), ("حفظ", "ctrl+s"), ("بحث", "ctrl+f"), ("تبويب جديد", "ctrl+t"),
    ("إغلاق التبويب", "ctrl+w"), ("تبديل النوافذ", "alt+tab"), ("سطح المكتب", "win+d"),
    ("تكبير", "ctrl++"), ("تصغير", "ctrl+-"), ("تحديث", "f5"), ("ملء الشاشة", "f11"),
    ("▲ سهم", "up"), ("▼ سهم", "down"), ("◀ سهم", "left"), ("▶ سهم", "right"),
    ("البداية", "home"), ("النهاية", "end"), ("Tab", "tab"), ("Esc", "esc"), ("حذف", "delete"),
]
APPS = [("المتصفح", "browser"), ("المفكرة", "notepad"), ("الحاسبة", "calc"), ("الملفات", "explorer")]
PHRASES = ["محتاج مساعدة", "من فضلك", "شكراً", "نعم", "لا", "أنا عطشان", "أنا جعان", "أنا تعبان",
           "عندي ألم", "عايز أنام", "الجو حر", "الجو برد", "عايز أروح الحمام", "كلّم الدكتور",
           "أنا بخير", "استنى شوية"]


class KeyboardWindow(QWidget):
    def __init__(self, cfg, hub, output, predictor, speaker, sounds):
        super().__init__(None, FLOATING)
        self.cfg, self.hub, self.out = cfg, hub, output
        self.predictor, self.speaker, self.sounds = predictor, speaker, sounds
        self.lang = "ar"
        self.shift = False
        self.text = ""
        self.at_top = False
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("Face Control — الكيبورد")
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        frame = QFrame(objectName="kbd")
        outer.addWidget(frame)
        box = QVBoxLayout(frame)
        box.setContentsMargins(12, 10, 12, 12)
        box.setSpacing(8)

        top = QHBoxLayout()
        self.display = QLineEdit(readOnly=True)
        self.display.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.display.setPlaceholderText("اكتب هنا ثم اضغط «إرسال» أو «انطق»")
        self.display.setMinimumHeight(48)
        top.addWidget(self.display, 1)
        for text, icon, slot, kind in (("إرسال", "send", self.send, "primary"),
                                       ("انطق", "speak", self.speak, None),
                                       ("مسح", "close", self.clear, None)):
            top.addWidget(self._button(text, slot, icon=icon, kind=kind, w=104))
        self.direct_button = self._button("مباشر", self.toggle_direct, w=84)
        self.direct_button.setCheckable(True)
        self.direct_button.setToolTip("كتابة كل حرف مباشرة في البرنامج المفتوح")
        top.addWidget(self.direct_button)
        self.move_button = self._button("", self.flip_position, icon="up", w=52)
        top.addWidget(self.move_button)
        top.addWidget(self._button("", self.hide, icon="close", w=52))
        box.addLayout(top)

        preds = QHBoxLayout()
        self.predictions = []
        for i in range(6):
            b = self._button("", lambda i=i: self.insert_word(i), kind="word", h=44)
            self.predictions.append(b)
            preds.addWidget(b, 1)
        box.addLayout(preds)

        self.pages = QStackedWidget()
        box.addWidget(self.pages, 1)
        self.page_index = {}
        for name in ("ar", "en", "num"):
            self._add_page(name, self._letters(name))
        self._add_page("short", self._grid(
            [(t, lambda k=k: self.shortcut(k)) for t, k in SHORTCUTS], 5))
        self._add_page("apps", self._grid(
            [(t, lambda k=k: self.launch(k)) for t, k in APPS], 2))
        self._add_page("phrases", self._grid(
            [(t, lambda t=t: self.phrase(t)) for t in PHRASES], 4))

        tabs = QHBoxLayout()
        self.tabs = {}
        for key, text in (("ar", "عربي"), ("en", "English"), ("num", "123"), ("phrases", "عبارات"),
                          ("short", "اختصارات"), ("apps", "برامج")):
            b = self._button(text, lambda k=key: self.show_page(k), h=44)
            b.setCheckable(True)
            self.tabs[key] = b
            tabs.addWidget(b, 1)
        box.addLayout(tabs)
        self.show_page("ar")

    # ── البناء ──
    def _button(self, text, slot, icon=None, kind=None, repeat=False, w=None, h=48):
        b = DwellButton(self.hub, text, kind=kind, repeat=repeat, icon_name=icon)
        b.setMinimumHeight(h)
        b.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        if w:
            b.setFixedWidth(w)
        b.setIconSize(QSize(20, 20))
        b.clicked.connect(lambda _=False: slot())
        return b

    def _add_page(self, name, widget):
        self.page_index[name] = self.pages.addWidget(widget)

    def _letters(self, name):
        page = QWidget()
        page.setLayoutDirection(Qt.LayoutDirection.LeftToRight)   # ترتيب الكيبورد الفعلي
        box = QVBoxLayout(page)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(6)
        rows = [r.split() for r in LAYOUTS[name]]
        for i, keys in enumerate(rows):
            line = QHBoxLayout()
            line.setSpacing(6)
            if name == "en" and i == 2:
                self.shift_button = self._button("⇧", self.toggle_shift, kind="key", h=46)
                self.shift_button.setCheckable(True)
                line.addWidget(self.shift_button, 2)
            for key in keys:
                b = self._button(key, lambda: None, kind="key", repeat=True, h=46)
                b.clicked.disconnect()
                b.clicked.connect(lambda _=False, btn=b: self.type_key(btn.text().replace("&&", "&")))
                if key == "&":
                    b.setText("&&")
                line.addWidget(b, 2)
            box.addLayout(line, 1)
        line = QHBoxLayout()
        line.setSpacing(6)
        line.addWidget(self._button("", self.backspace, icon="backspace", kind="key", repeat=True), 2)
        line.addWidget(self._button("مسافة", lambda: self.type_key(" "), repeat=True), 5)
        line.addWidget(self._button("إدخال", self.enter, icon="enter"), 2)
        box.addLayout(line, 1)
        return page

    def _grid(self, items, columns):
        page = QWidget()
        grid = QGridLayout(page)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(6)
        for i, (text, slot) in enumerate(items):
            grid.addWidget(self._button(text, slot), i // columns, i % columns)
        return page

    # ── السلوك ──
    def show_page(self, name):
        if name in ("ar", "en"):
            self.lang = name
        self.pages.setCurrentIndex(self.page_index[name])
        for k, b in self.tabs.items():
            b.setChecked(k == name)
        self.hub.reset_current()
        self.refresh()

    def refresh(self):
        self.display.setText(self.text)
        self.display.setCursorPosition(len(self.text))
        self.direct_button.setChecked(self.cfg["type_direct"])
        words = (self.predictor.predict(self.text, self.lang, len(self.predictions))
                 if self.cfg["word_prediction"] else [])
        for i, b in enumerate(self.predictions):
            word = words[i] if i < len(words) else ""
            b.setText(word)
            b.setEnabled(bool(word))

    def type_key(self, key):
        if self.shift and len(key) == 1 and key.isalpha():
            key = key.upper()
            self.toggle_shift()
        self.text += key
        if self.cfg["type_direct"]:
            self.out.type_text(key)
        self.sounds.play("key")
        self.refresh()

    def toggle_shift(self):
        self.shift = not self.shift
        self.shift_button.setChecked(self.shift)

    def backspace(self):
        if self.cfg["type_direct"]:
            self.out.press("backspace")
        self.text = self.text[:-1]
        self.sounds.play("key")
        self.refresh()

    def enter(self):
        if self.cfg["type_direct"]:
            self._learn()
            self.text = ""
        elif self.text:
            self.send()
        self.out.press("enter")
        self.refresh()

    def insert_word(self, i):
        word = self.predictions[i].text()
        if not word:
            return
        partial = "" if not self.text or self.text[-1].isspace() else self.text.split()[-1]
        if self.cfg["type_direct"]:
            for _ in partial:
                self.out.press("backspace")
            self.out.type_text(word + " ")
        self.text = self.text[:len(self.text) - len(partial)] + word + " "
        self.sounds.play("key")
        self.refresh()

    def _learn(self):
        if self.cfg["learn_words"]:
            self.predictor.learn(self.text)

    def send(self):
        if not self.text:
            return
        self._learn()
        if not self.cfg["type_direct"]:
            self.out.type_text(self.text)
        self.text = ""
        self.refresh()

    def speak(self):
        if self.text:
            self._learn()
            self.speaker.say(self.text, force=True)

    def phrase(self, text):
        self.text = text
        self.refresh()
        self.speaker.say(text, force=True)

    def clear(self):
        self.text = ""
        self.refresh()

    def toggle_direct(self):
        self.cfg["type_direct"] = not self.cfg["type_direct"]
        self.text = ""
        self.refresh()

    def shortcut(self, combo):
        keys = ["ctrl", "+"] if combo == "ctrl++" else combo.split("+")
        if len(keys) == 1:
            self.out.press(keys[0])
        else:
            self.out.hotkey(*keys)
        self.sounds.play("key")

    def launch(self, name):
        open_app(name)

    # ── الموضع ──
    def dock(self):
        geo = QGuiApplication.primaryScreen().availableGeometry()
        w = min(1120, geo.width() - 180)
        h = min(430, int(geo.height() * 0.52))
        x = geo.left() + (geo.width() - w) // 2
        y = geo.top() + 8 if self.at_top else geo.bottom() - h - 8
        self.setGeometry(x, y, w, h)
        self.move_button.setIcon(theme.icon("down" if self.at_top else "up"))

    def flip_position(self):
        self.at_top = not self.at_top
        self.hub.reset_current()
        self.dock()

    def open(self):
        self.dock()
        self.refresh()
        self.show()

    def showEvent(self, e):
        super().showEvent(e)
        no_activate(self)

"""النافذة الرئيسية."""
import time

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QImage, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QButtonGroup, QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel,
                               QMainWindow, QMessageBox, QPushButton, QScrollArea, QSizePolicy,
                               QStackedWidget, QVBoxLayout, QWidget)

from .. import __version__
from ..commands import COMMANDS
from ..config import data_dir
from ..output import get_autostart, set_autostart
from . import theme
from .widgets import Card, DwellButton, Meter, SettingSlider, Toggle, label, row, set_tone

OUTLINE = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377,
           152, 148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109, 10]
LEFT_EYE = [33, 160, 158, 133, 153, 144, 33]
RIGHT_EYE = [362, 385, 387, 263, 373, 380, 362]
MOUTH = [61, 40, 37, 0, 267, 270, 291, 321, 314, 17, 84, 91, 61]


class CameraView(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(300, 225)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.image = None
        self.landmarks = None
        self.message = "اضغط «ابدأ التحكم» لتشغيل الكاميرا"

    def set_frame(self, rgb, landmarks):
        h, w = rgb.shape[:2]
        self.image = QImage(rgb.data, w, h, 3 * w, QImage.Format.Format_RGB888).copy()
        self.landmarks = None if landmarks is None else [(p.x, p.y) for p in landmarks]
        self.update()

    def clear(self, message):
        self.image, self.landmarks, self.message = None, None, message
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(self.rect()), 12, 12)
        p.setClipPath(clip)
        p.fillRect(self.rect(), QColor("#080B11"))
        if self.image is None:
            cx, cy = self.width() / 2, self.height() / 2
            p.drawPixmap(QPointF(cx - 32, cy - 62), theme.pixmap("face", "#5B6880", 64))
            p.setPen(QColor("#8F9BB0"))
            p.setFont(theme.font(14))
            p.drawText(QRectF(16, cy + 14, self.width() - 32, 60),
                       Qt.AlignmentFlag.AlignHCenter | Qt.TextFlag.TextWordWrap, self.message)
            return
        iw, ih = self.image.width(), self.image.height()
        scale = min(self.width() / iw, self.height() / ih)
        target = QRectF((self.width() - iw * scale) / 2, (self.height() - ih * scale) / 2,
                        iw * scale, ih * scale)
        p.drawImage(target, self.image)
        if self.landmarks:
            def pt(i):
                x, y = self.landmarks[i]
                return QPointF(target.x() + x * target.width(), target.y() + y * target.height())
            p.setPen(QPen(QColor(90, 150, 255, 190), 1.6))
            for path in (OUTLINE, LEFT_EYE, RIGHT_EYE, MOUTH):
                p.drawPolyline([pt(i) for i in path])
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#34D399"))
            p.drawEllipse(pt(1), 5, 5)


def scroll_page(title, subtitle, cards):
    area = QScrollArea(widgetResizable=True)
    page = QWidget(objectName="page")
    box = QVBoxLayout(page)
    box.setContentsMargins(28, 24, 28, 24)
    box.setSpacing(16)
    head = QVBoxLayout()
    head.setSpacing(2)
    head.addWidget(label(title, "h1"))
    head.addWidget(label(subtitle, "muted", wrap=True))
    box.addLayout(head)
    for c in cards:
        box.addWidget(c)
    box.addStretch(1)
    area.setWidget(page)
    return area


class MainWindow(QMainWindow):
    start_requested = Signal()
    stop_requested = Signal()
    pause_requested = Signal()
    calibrate_requested = Signal()
    recenter_requested = Signal()
    keyboard_requested = Signal()
    voice_requested = Signal()
    settings_changed = Signal()
    theme_changed = Signal(str)
    closing = Signal()

    def __init__(self, cfg, hub, predictor):
        super().__init__()
        self.cfg, self.hub, self.predictor = cfg, hub, predictor
        self.setWindowTitle("Face Control")
        self.setWindowIcon(theme.logo(128))
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setMinimumSize(980, 640)
        self.resize(1160, 740)
        self.toggles = {}
        self.sliders = []
        self.activity = []

        central = QWidget(objectName="page")
        self.setCentralWidget(central)
        layout = QHBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        side = QFrame(objectName="sidebar")
        side.setFixedWidth(216)
        sbox = QVBoxLayout(side)
        sbox.setContentsMargins(14, 20, 14, 16)
        sbox.setSpacing(4)
        brand = QHBoxLayout()
        mark = QLabel()
        pm = theme.logo(80)
        pm.setDevicePixelRatio(2)
        mark.setPixmap(pm)
        brand.addWidget(mark)
        names = QVBoxLayout()
        names.setSpacing(0)
        names.addWidget(label("Face Control", "h2"))
        names.addWidget(label("تحكم بلا يدين", "muted"))
        brand.addLayout(names)
        brand.addStretch(1)
        sbox.addLayout(brand)
        sbox.addSpacing(18)

        self.pages = QStackedWidget()
        self.nav = QButtonGroup(self)
        for i, (text, icon, page) in enumerate((
                ("الرئيسية", "home", self._home()),
                ("المؤشر والنقر", "pointer", self._pointer_page()),
                ("الكيبورد", "keyboard", self._keyboard_page()),
                ("الأوامر الصوتية", "mic", self._voice_page()),
                ("دليل الاستخدام", "book", self._guide_page()),
                ("الإعدادات", "gear", self._settings_page()))):
            b = QPushButton("  " + text)
            b.setIcon(theme.icon(icon, theme.C["muted"]))
            b.setIconSize(QSize(20, 20))
            b.setProperty("kind", "nav")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            self.nav.addButton(b, i)
            sbox.addWidget(b)
            self.pages.addWidget(page)
        self.nav.idClicked.connect(self.pages.setCurrentIndex)
        self.nav.button(0).setChecked(True)
        sbox.addStretch(1)
        sbox.addWidget(label("الإيقاف المؤقت للمرافق:", "muted"))
        keys = label("Ctrl + Alt + P", "muted")
        keys.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        sbox.addWidget(keys)
        sbox.addWidget(label(f"الإصدار {__version__}", "muted"))
        layout.addWidget(side)
        layout.addWidget(self.pages, 1)

    # ── صفحات ──
    def _home(self):
        page = QWidget(objectName="page")
        box = QVBoxLayout(page)
        box.setContentsMargins(24, 20, 24, 20)
        box.setSpacing(14)
        head = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(0)
        titles.addWidget(label("لوحة التحكم", "h1"))
        self.headline = label("التحكم متوقف", "muted")
        titles.addWidget(self.headline)
        head.addLayout(titles)
        head.addStretch(1)
        self.face_pill = label(role="pill")
        self.state_pill = label(role="pill")
        for p in (self.face_pill, self.state_pill):
            p.setFixedHeight(30)
            head.addWidget(p)
        set_tone(self.face_pill, "off", "لا توجد كاميرا")
        set_tone(self.state_pill, "off", "متوقف")
        box.addLayout(head)

        body = QHBoxLayout()
        body.setSpacing(14)
        cam = Card()
        cam.box.setContentsMargins(10, 10, 10, 10)
        self.camera = CameraView()
        cam.box.addWidget(self.camera, 1)
        meters = QGridLayout()
        meters.setContentsMargins(6, 0, 6, 4)
        meters.setHorizontalSpacing(12)
        self.blink_meter, self.mouth_meter = Meter(), Meter()
        for i, (t, m) in enumerate((("إغماض العين", self.blink_meter), ("فتح الفم", self.mouth_meter))):
            meters.addWidget(label(t, "muted"), i, 0)
            meters.addWidget(m, i, 1)
        self.fps_label = label("", "muted")
        self.fps_label.setMinimumWidth(78)
        meters.addWidget(self.fps_label, 0, 2, 2, 1)
        cam.box.addLayout(meters)
        body.addWidget(cam, 5)

        side = QVBoxLayout()
        side.setSpacing(12)
        controls = Card()
        self.start_button = QPushButton("\u2002ابدأ التحكم")
        self.start_button.setProperty("kind", "primary")
        self.start_button.setMinimumHeight(60)
        self.start_button.setFont(theme.font(17, 700))
        self.start_button.clicked.connect(self._start_stop)
        self.confirm_timer = QTimer(self, singleShot=True, interval=4000,
                                    timeout=lambda: self.set_running(self.running))
        controls.box.addWidget(self.start_button)
        self.running = False
        grid = QGridLayout()
        grid.setSpacing(8)
        self.home_buttons = {}
        for i, (key, text, icon, sig) in enumerate((
                ("pause", "إيقاف مؤقت", "pause", self.pause_requested),
                ("recenter", "توسيط المؤشر", "center", self.recenter_requested),
                ("calibrate", "معايرة العين", "target", self.calibrate_requested),
                ("keyboard", "الكيبورد", "keyboard", self.keyboard_requested),
                ("voice", "تشغيل الصوت", "mic", self.voice_requested))):
            b = DwellButton(self.hub, text, seconds_key="dwell_time", icon_name=icon)
            b.setMinimumHeight(48)
            b.clicked.connect(lambda _=False, s=sig: s.emit())
            self.home_buttons[key] = b
            grid.addWidget(b, i // 2, i % 2, 1, 2 if key == "voice" else 1)
        controls.box.addLayout(grid)
        self.voice_state = label("الصوت متوقف", "muted", wrap=True)
        controls.box.addWidget(self.voice_state)
        side.addWidget(controls)

        method = Card("طريقة النقر")
        self.method_buttons = {}
        line = QHBoxLayout()
        line.setSpacing(6)
        for key, text in (("blink", "بالرمش"), ("dwell", "بالتحديق"), ("both", "الاثنان")):
            b = QPushButton(text)
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, k=key: self.set_method(k))
            self.method_buttons[key] = b
            line.addWidget(b)
        method.box.addLayout(line)
        side.addWidget(method)

        recent = self.recent_card = Card("آخر الأحداث")
        self.activity_label = label("لا توجد أحداث بعد", "muted", wrap=True)
        self.activity_label.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeading)
        recent.box.addWidget(self.activity_label, 1)
        side.addWidget(recent, 4)
        side.addStretch(1)
        holder = QWidget()
        holder.setLayout(side)
        side.setContentsMargins(0, 0, 0, 0)
        holder.setFixedWidth(322)
        body.addWidget(holder)
        box.addLayout(body, 1)
        self.refresh_method()
        return page

    def _toggle(self, card, key, title, hint=None):
        t = Toggle(self.cfg[key])
        t.toggled.connect(lambda v, k=key: self._set(k, v))
        self.toggles.setdefault(key, []).append(t)
        card.box.addWidget(row(title, t, hint))

    def _slider(self, card, key, title, step, fmt="{:.1f}", hint=None):
        s = SettingSlider(self.cfg, key, step, fmt)
        s.changed.connect(self.settings_changed.emit)
        self.sliders.append(s)
        card.box.addWidget(row(title, s, hint))

    def _combo(self, card, key, title, options, hint=None, after=None):
        c = QComboBox()
        for value, text in options:
            c.addItem(text, value)
        c.setCurrentIndex(c.findData(self.cfg[key]))

        def changed(_):
            self._set(key, c.currentData())
            if after:
                after(c.currentData())

        c.currentIndexChanged.connect(changed)
        card.box.addWidget(row(title, c, hint))
        return c

    def _set(self, key, value):
        self.cfg[key] = value
        self.sync_toggles()
        self.settings_changed.emit()

    def sync_toggles(self):
        for key, items in self.toggles.items():
            for t in items:
                t.blockSignals(True)
                t.setChecked(self.cfg[key])
                t.blockSignals(False)
                t.update()
        self.refresh_method()

    def set_method(self, method):
        self.cfg["blink_click"] = method in ("blink", "both")
        self.cfg["dwell_click"] = method in ("dwell", "both")
        self.sync_toggles()
        self.settings_changed.emit()

    def refresh_method(self):
        if not hasattr(self, "method_buttons"):
            return
        b, d = self.cfg["blink_click"], self.cfg["dwell_click"]
        current = "both" if b and d else "blink" if b else "dwell" if d else None
        for key, button in self.method_buttons.items():
            button.setChecked(key == current)

    def _pointer_page(self):
        move = Card("حركة المؤشر")
        self._combo(move, "pointer_source", "طريقة التتبع",
                    [("rotation", "دوران الرأس (موصى به)"), ("nose", "موضع الأنف")])
        self._slider(move, "sensitivity", "سرعة المؤشر", 0.1)
        self._slider(move, "vertical_boost", "تعزيز الحركة الرأسية", 0.05, "{:.2f}")
        self._slider(move, "smoothing", "تنعيم الاهتزاز", 1, "{}", "قيمة أعلى = أثبت وأبطأ قليلاً")
        self._toggle(move, "acceleration", "تسريع ذكي", "دقة قرب المنتصف وسرعة نحو الأطراف")
        self._toggle(move, "invert_x", "عكس الاتجاه الأفقي")
        self._toggle(move, "invert_y", "عكس الاتجاه الرأسي")
        dwell = Card("النقر بالتحديق", "ثبّت المؤشر في مكانه لحظة فيتم النقر. مناسب لمن لا يستطيع الرمش بإرادته.")
        self._toggle(dwell, "dwell_click", "تفعيل النقر بالتحديق")
        self._slider(dwell, "dwell_time", "مدة التثبيت", 0.1, "{:.1f} ث")
        self._slider(dwell, "dwell_radius", "هامش الارتعاش", 2, "{} px")
        blink = Card("النقر بالرمش", "الرمشة العادية السريعة تُتجاهل. أغمض عينيك عن قصد للنقر.")
        self._toggle(blink, "blink_click", "تفعيل النقر بالرمش")
        self._slider(blink, "blink_min_s", "أقل مدة إغماض للنقرة", 0.05, "{:.2f} ث")
        self._slider(blink, "right_click_s", "إغماض النقرة اليمنى", 0.1, "{:.1f} ث")
        self._slider(blink, "drag_hold_s", "إغماض بدء السحب", 0.1, "{:.1f} ث")
        self._slider(blink, "double_click_gap", "المهلة بين رمشتي النقر المزدوج", 0.05, "{:.2f} ث")
        self._slider(blink, "blink_thresh", "عتبة الإغماض", 0.01, "{:.2f}", "تضبطها المعايرة تلقائياً")
        self._toggle(blink, "blink_drag", "السحب بالإغماض الطويل")
        self._toggle(blink, "wink_double", "غمزة عين واحدة = نقر مزدوج")
        self._slider(blink, "wink_hold_s", "مدة الغمزة", 0.05, "{:.2f} ث")
        scroll = Card("التمرير", "افتح فمك لحظة لبدء التمرير، حرّك رأسك لأعلى وأسفل، وافتحه ثانية للإنهاء.")
        self._toggle(scroll, "mouth_scroll", "التمرير بفتح الفم")
        self._slider(scroll, "mouth_thresh", "عتبة فتح الفم", 0.01, "{:.2f}")
        self._slider(scroll, "mouth_hold_s", "مدة فتح الفم", 0.1, "{:.1f} ث")
        self._slider(scroll, "scroll_speed", "سرعة التمرير", 1, "{}")
        return scroll_page("المؤشر والنقر", "التغييرات تُطبَّق فوراً وتُحفظ تلقائياً.",
                           [move, dwell, blink, scroll])

    def _keyboard_page(self):
        typing = Card("الكتابة")
        self._toggle(typing, "key_dwell", "الكتابة بالتحديق على المفتاح")
        self._slider(typing, "key_dwell_time", "مدة التحديق على المفتاح", 0.1, "{:.1f} ث")
        self._toggle(typing, "type_direct", "كتابة مباشرة", "كل حرف يظهر فوراً في البرنامج المفتوح")
        words = Card("اقتراح الكلمات", "يتعلّم من كتابتك ويحفظ ما تعلّمه على هذا الجهاز فقط.")
        self._toggle(words, "word_prediction", "إظهار الاقتراحات")
        self._toggle(words, "learn_words", "التعلّم من كتابتي")
        forget = QPushButton("مسح الكلمات المتعلَّمة")
        forget.clicked.connect(self._forget_words)
        words.box.addWidget(forget, 0, Qt.AlignmentFlag.AlignLeading)
        open_card = Card()
        b = DwellButton(self.hub, "فتح الكيبورد", kind="primary", seconds_key="dwell_time", icon_name="keyboard")
        b.setMinimumHeight(52)
        b.clicked.connect(lambda: self.keyboard_requested.emit())
        open_card.box.addWidget(b)
        return scroll_page("الكيبورد", "عربي وإنجليزي وأرقام وعبارات سريعة تُنطق بصوت واختصارات.",
                           [open_card, typing, words])

    def _forget_words(self):
        if QMessageBox.question(self, "تأكيد", "هل تريد مسح كل الكلمات المتعلَّمة؟") == QMessageBox.StandardButton.Yes:
            self.predictor.forget()

    def _voice_page(self):
        engine = Card("محرك التعرف")
        self._combo(engine, "voice_engine", "طريقة التعرف",
                    [("offline", "بدون إنترنت (خاص)"), ("online", "عبر الإنترنت (Google)")],
                    "خيار الإنترنت يرسل تسجيلات صوتك إلى خوادم Google")
        self._combo(engine, "voice_language", "اللغة",
                    [("ar-EG", "العربية (مصر)"), ("ar-SA", "العربية (السعودية)"), ("en-US", "English")])
        self._toggle(engine, "voice_on_start", "تشغيل الصوت مع بدء التحكم")
        folder = QPushButton("فتح مجلد نماذج الصوت")
        folder.setIcon(theme.icon("folder"))
        folder.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(data_dir()))))
        engine.box.addWidget(label("للعمل بدون إنترنت: نزّل نموذج Vosk وفكّه في هذا المجلد باسم vosk-ar أو vosk-en.",
                                   "muted", wrap=True))
        engine.box.addWidget(folder, 0, Qt.AlignmentFlag.AlignLeading)
        speak = Card("النطق")
        self._toggle(speak, "tts_enabled", "رسائل صوتية من البرنامج")
        self._slider(speak, "tts_speed", "سرعة الكلام", 10, "{}")
        cmds = Card("الأوامر المتاحة", "قل «اكتب» ثم النص لكتابته مباشرة.")
        grid = QGridLayout()
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(6)
        for i, (_, (title, phrases)) in enumerate(COMMANDS.items()):
            r, c = divmod(i, 2)
            grid.addWidget(label(title), r, c * 2)
            grid.addWidget(label("«" + "»  «".join(phrases[:2]) + "»", "muted"), r, c * 2 + 1)
        cmds.box.addLayout(grid)
        return scroll_page("الأوامر الصوتية", "اختيارية، وتعمل مع حركة الرأس أو وحدها.", [engine, speak, cmds])

    def _guide_page(self):
        def table(title, items):
            card = Card(title)
            for icon, what, result in items:
                w = QWidget()
                h = QHBoxLayout(w)
                h.setContentsMargins(0, 2, 0, 2)
                pic = QLabel()
                pic.setPixmap(theme.pixmap(icon, theme.C["accent"], 24))
                h.addWidget(pic)
                h.addWidget(label(what), 1)
                h.addWidget(label(result, "muted"))
                card.box.addWidget(w)
            return card

        tips = Card("لأفضل تتبع")
        for t in ("اجعل الإضاءة أمام وجهك لا خلفك.", "ضع الكاميرا بمستوى العينين وعلى بعد ذراع تقريباً.",
                  "أعد المعايرة عند تغيير مكان الجلوس أو ارتداء النظارة.",
                  "إن شعرت بتعب العين استخدم النقر بالتحديق."):
            tips.box.addWidget(label("•  " + t, wrap=True))
        return scroll_page("دليل الاستخدام", "كل ما تحتاجه في صفحة واحدة.", [
            table("حركة الوجه", [("pointer", "حرّك رأسك", "يتحرك المؤشر"),
                                 ("left", "أغمض نحو نصف ثانية", "نقرة"),
                                 ("double", "إغماضتان متتاليتان", "نقر مزدوج"),
                                 ("right", "أغمض من ثانية إلى ثانيتين", "نقرة يمين"),
                                 ("drag", "أغمض ثانيتين أو أكثر", "سحب، ورمشة متعمدة للإفلات"),
                                 ("scroll", "افتح فمك لحظة", "بدء أو إنهاء التمرير")]),
            table("النقر بالتحديق", [("target", "ثبّت المؤشر حتى تكتمل الحلقة", "نقرة"),
                                     ("grip", "اختر من الشريط الجانبي أولاً", "يمين، مزدوج، سحب، تمرير"),
                                     ("scroll", "في التمرير ثبّت رأسك ٣ ثوانٍ", "ينتهي التمرير")]),
            tips])

    def _settings_page(self):
        general = Card("عام")
        self._combo(general, "theme", "المظهر", [("dark", "داكن"), ("light", "فاتح")],
                    after=lambda v: self.theme_changed.emit(v))
        self._combo(general, "camera_index", "الكاميرا", [(i, f"كاميرا {i + 1}") for i in range(4)],
                    "يُطبَّق عند بدء التحكم التالي")
        self._toggle(general, "start_tracking_on_launch", "بدء التحكم عند فتح البرنامج")
        auto = Toggle(get_autostart())
        auto.toggled.connect(self._autostart)
        auto.setEnabled(__import__("sys").platform == "win32")
        general.box.addWidget(row("تشغيل البرنامج مع ويندوز", auto))
        self._toggle(general, "show_toolbar", "إظهار شريط الأدوات الطافي")
        self._toggle(general, "sounds", "أصوات التنبيه")
        support = Card("الدعم", "عند حدوث مشكلة أرسل ملف السجل من هذا المجلد. لا يحتوي على صور أو صوت.")
        line = QHBoxLayout()
        logs = QPushButton("فتح مجلد السجل")
        logs.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(data_dir() / "logs"))))
        reset = QPushButton("استعادة الإعدادات الافتراضية")
        reset.setProperty("kind", "danger")
        reset.clicked.connect(self._reset)
        line.addWidget(logs)
        line.addWidget(reset)
        line.addStretch(1)
        support.box.addLayout(line)
        about = Card("الخصوصية", "صور الكاميرا تُعالج على جهازك ولا تُحفظ ولا تُرسل. "
                                 "قوائم الكلمات من مشروع wordfreq (CC BY-SA 4.0) والخط IBM Plex Sans Arabic (OFL).")
        return scroll_page("الإعدادات", "تُحفظ تلقائياً.", [general, support, about])

    def _autostart(self, on):
        try:
            set_autostart(on)
        except OSError as e:
            QMessageBox.warning(self, "Face Control", f"تعذّر تغيير التشغيل التلقائي: {e}")

    def _reset(self):
        if QMessageBox.question(self, "تأكيد", "استعادة كل الإعدادات الافتراضية؟") != QMessageBox.StandardButton.Yes:
            return
        self.cfg.reset()
        for s in self.sliders:
            s.refresh()
        self.sync_toggles()
        self.settings_changed.emit()
        self.theme_changed.emit(self.cfg["theme"])

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.recent_card.setVisible(self.height() >= 720)

    def _start_stop(self):
        # إيقاف التحكم لا يستطيع المستخدم التراجع عنه وحده، لذا يلزم تأكيد
        if not self.running:
            self.start_requested.emit()
        elif self.confirm_timer.isActive():
            self.confirm_timer.stop()
            self.stop_requested.emit()
        else:
            self.confirm_timer.start()
            self.start_button.setText("اضغط مرة أخرى للإيقاف")

    # ── تحديث الحالة ──
    def set_running(self, running):
        self.running = running
        self.confirm_timer.stop()
        self.start_button.setText("\u2002" + ("إيقاف التحكم" if running else "ابدأ التحكم"))
        self.start_button.setProperty("kind", "danger" if running else "primary")
        self.start_button.setIcon(theme.icon("stop" if running else "play",
                                             theme.C["danger" if running else "on_accent"]))
        self.start_button.style().unpolish(self.start_button)
        self.start_button.style().polish(self.start_button)
        for key in ("pause", "recenter", "calibrate"):
            self.home_buttons[key].setEnabled(running)
        if not running:
            self.camera.clear("اضغط «ابدأ التحكم» لتشغيل الكاميرا")
            set_tone(self.face_pill, "off", "لا توجد كاميرا")
            set_tone(self.state_pill, "off", "متوقف")
            self.headline.setText("التحكم متوقف")
            self.blink_meter.set(0, self.cfg["blink_thresh"])
            self.mouth_meter.set(0, self.cfg["mouth_thresh"])
            self.fps_label.setText("")

    def update_snapshot(self, snap, fps):
        set_tone(self.face_pill, "ok" if snap["face"] else "danger",
                 "الوجه ظاهر" if snap["face"] else "لا يوجد وجه")
        if snap["calibrating"]:
            tone, state, text = "warn", "معايرة", ("انظر للأمام وعيناك مفتوحتان"
                                                  if snap["calibrating"] == "open" else "أغمض عينيك حتى تسمع النغمة")
        elif snap["paused"]:
            tone, state, text = "warn", "مؤقت", "النقر متوقف. اختر «استئناف» للمتابعة"
        elif snap["dragging"]:
            tone, state, text = "warn", "سحب", "حرّك إلى المكان المطلوب ثم أفلت"
        elif snap["scrolling"]:
            tone, state, text = "warn", "تمرير", "حرّك رأسك لأعلى أو أسفل"
        else:
            tone, state, text = "ok", "يعمل", "حرّك رأسك لتحريك المؤشر"
        set_tone(self.state_pill, tone, state)
        self.headline.setText(text)
        self.home_buttons["pause"].setText("استئناف" if snap["paused"] else "إيقاف مؤقت")
        self.blink_meter.set(snap["blink"], self.cfg["blink_thresh"])
        self.mouth_meter.set(snap["jaw"], self.cfg["mouth_thresh"])
        self.fps_label.setText(f"{fps} إطار/ث" if fps else "")

    def set_voice(self, state, message):
        text = {"off": "الصوت متوقف", "loading": "جارٍ تشغيل الميكروفون…",
                "listening": "الميكروفون يستمع", "error": "الصوت متوقف"}[state]
        self.voice_state.setText(f"{text}. {message}" if message else text)
        self.home_buttons["voice"].setText("إيقاف الصوت" if state in ("loading", "listening") else "تشغيل الصوت")

    def add_activity(self, text):
        self.activity.insert(0, f"{time.strftime('%H:%M')}  —  {text}")
        del self.activity[5:]
        self.activity_label.setText("\n".join(self.activity))

    def closeEvent(self, e):
        self.closing.emit()
        e.accept()

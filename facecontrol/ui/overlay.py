"""النوافذ الطافية: حلقة التقدم حول المؤشر، وشريط الأدوات."""
import sys

from PySide6.QtCore import QPoint, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QCursor, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QFrame, QVBoxLayout, QWidget

from . import theme
from .widgets import DwellButton

FLOATING = (Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus)


def no_activate(widget):
    """لا تسرق التركيز من البرنامج المستهدف عند النقر (WS_EX_NOACTIVATE)."""
    widget.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
    if sys.platform == "win32":
        import ctypes
        hwnd = int(widget.winId())
        user32 = ctypes.windll.user32
        user32.SetWindowLongW(hwnd, -20, user32.GetWindowLongW(hwnd, -20) | 0x08000000)


class Ring(QWidget):
    """حلقة لا تعترض النقرات، تُظهر تقدم التحديق أو مدة الإغماض."""

    def __init__(self):
        super().__init__(None, FLOATING | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.resize(64, 64)
        self.progress, self.color = 0.0, "#4F8DFD"

    def show_progress(self, progress, color):
        if progress <= 0.02:
            if self.isVisible():
                self.hide()
            return
        self.progress, self.color = min(progress, 1.0), color
        self.move(QCursor.pos() - QPoint(32, 32))
        if not self.isVisible():
            self.show()
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(8, 8, 48, 48)
        p.setPen(QPen(QColor(0, 0, 0, 150), 9))
        p.drawEllipse(r)
        p.setPen(QPen(QColor(255, 255, 255, 90), 5))
        p.drawEllipse(r)
        pen = QPen(QColor(self.color), 5)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawArc(r, 90 * 16, -int(360 * 16 * self.progress))


class Toolbar(QWidget):
    """شريط جانبي: نوع النقرة التالية، الكيبورد، التوسيط، الإيقاف المؤقت."""
    ACTIONS = [("left", "نقرة"), ("right", "يمين"), ("double", "مزدوج"), ("drag", "سحب"),
               ("scroll", "تمرير")]

    def __init__(self, hub, on_action, on_keyboard, on_recenter, on_pause):
        super().__init__(None, FLOATING)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setWindowTitle("Face Control — شريط الأدوات")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        frame = QFrame(objectName="toolbar")
        outer.addWidget(frame)
        self.box = QVBoxLayout(frame)
        self.box.setContentsMargins(8, 8, 8, 8)
        self.box.setSpacing(6)
        self.action_buttons = {}
        for key, text in self.ACTIONS:
            b = self._button(hub, text, key, lambda _=False, k=key: on_action(k))
            b.setCheckable(True)
            self.action_buttons[key] = b
        self.action_buttons["left"].setChecked(True)
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet(f"background: {theme.C['border']}")
        self.box.addWidget(line)
        self._button(hub, "كيبورد", "keyboard", lambda _=False: on_keyboard())
        self._button(hub, "توسيط", "center", lambda _=False: on_recenter())
        self.pause_button = self._button(hub, "إيقاف مؤقت", "pause", lambda _=False: on_pause())

    def _button(self, hub, text, icon_name, slot):
        b = DwellButton(hub, text, seconds_key="dwell_time", icon_name=icon_name)
        b.setIconSize(QSize(22, 22))
        b.setFixedSize(124, 52)
        b.clicked.connect(slot)
        self.box.addWidget(b)
        return b

    def set_state(self, action, paused, dwell_enabled):
        for key, b in self.action_buttons.items():
            b.setChecked(key == action)
            b.setVisible(dwell_enabled)
        text = "استئناف" if paused else "إيقاف مؤقت"
        if self.pause_button.text().strip("\u2002") != text:
            self.pause_button.setText(text)
            self.pause_button.setIcon(theme.icon("play" if paused else "pause", theme.C["text"]))
        self.adjustSize()

    def dock(self):
        geo = QGuiApplication.primaryScreen().availableGeometry()
        self.adjustSize()
        self.move(geo.left() + 8, geo.top() + max(8, (geo.height() - self.height()) // 2))

    def showEvent(self, e):
        super().showEvent(e)
        no_activate(self)

"""ألوان وخطوط وأيقونات وورقة الأنماط."""
from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from ..config import resource

PALETTES = {
    "dark": dict(bg="#0C1017", side="#111722", card="#151C28", card2="#1D2635", hover="#273247",
                 border="#263146", text="#EDF1F8", muted="#8F9BB0", accent="#4F8DFD",
                 accent_hover="#6BA0FF", accent_soft="#1B2C4D", on_accent="#FFFFFF",
                 ok="#34D399", ok_soft="#12332B", warn="#FBBF24", warn_soft="#3A2E10",
                 danger="#F87171", danger_soft="#3C1C22"),
    "light": dict(bg="#F3F5F9", side="#FFFFFF", card="#FFFFFF", card2="#EEF1F7", hover="#E2E8F3",
                  border="#DDE3ED", text="#162033", muted="#5F6C82", accent="#2563EB",
                  accent_hover="#1D4FD0", accent_soft="#E3ECFF", on_accent="#FFFFFF",
                  ok="#047857", ok_soft="#DDF5EA", warn="#A16207", warn_soft="#FCF0CF",
                  danger="#C62F2F", danger_soft="#FCE4E4"),
}
C = dict(PALETTES["dark"])
FAMILY = ["IBM Plex Sans Arabic", "Segoe UI", "Tahoma"]


def load_fonts():
    for f in sorted(resource("assets", "fonts").glob("*.ttf")):
        QFontDatabase.addApplicationFont(str(f))


def font(px, weight=400):
    f = QFont()
    f.setFamilies(FAMILY)
    f.setPixelSize(px)
    f.setWeight(QFont.Weight(weight))
    return f


# أيقونات خطية 24×24 مرسومة خصيصاً للبرنامج
_P = {
    "home": '<path d="M4 11l8-7 8 7"/><path d="M6 10v10h12V10"/>',
    "pointer": '<path d="M5 3l14 8-6 2-3 6z"/>',
    "keyboard": '<rect x="2" y="6" width="20" height="12" rx="2.5"/><path d="M6 10h.01M10 10h.01M14 10h.01M18 10h.01M8 14h8"/>',
    "mic": '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/>',
    "book": '<path d="M12 6c-2-1.5-5-2-8-1v14c3-1 6-.5 8 1 2-1.5 5-2 8-1V5c-3-1-6-.5-8 1zM12 6v14"/>',
    "gear": '<circle cx="12" cy="12" r="3"/><path d="M10.3 3h3.4l.5 2.6 1.9 1.1 2.5-.9 1.7 3-2 1.7v2.2l2 1.7-1.7 3-2.5-.9-1.9 1.1-.5 2.6h-3.4l-.5-2.6-1.9-1.1-2.5.9-1.7-3 2-1.7v-2.2l-2-1.7 1.7-3 2.5.9 1.9-1.1z"/>',
    "play": '<path d="M7 4.5v15l12-7.5z"/>',
    "stop": '<rect x="6" y="6" width="12" height="12" rx="2"/>',
    "pause": '<path d="M8 5v14M16 5v14"/>',
    "target": '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="2.5"/><path d="M12 1.5v4M12 18.5v4M1.5 12h4M18.5 12h4"/>',
    "center": '<circle cx="12" cy="12" r="3"/><path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5"/>',
    "left": '<rect x="6" y="3" width="12" height="18" rx="6"/><path d="M12 3v7H6"/><path d="M8 7h2" stroke-width="3.5"/>',
    "right": '<rect x="6" y="3" width="12" height="18" rx="6"/><path d="M12 3v7h6"/><path d="M14 7h2" stroke-width="3.5"/>',
    "double": '<path d="M7 7l9 5-4 1.5-2 4z"/><path d="M4 4l1.5 1.5M10 3v2M3 10h2"/>',
    "drag": '<path d="M12 3v18M3 12h18M9 6l3-3 3 3M9 18l3 3 3-3M6 9l-3 3 3 3M18 9l3 3-3 3"/>',
    "scroll": '<path d="M12 4v16M8 8l4-4 4 4M8 16l4 4 4-4"/>',
    "check": '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    "close": '<path d="M6 6l12 12M18 6L6 18"/>',
    "up": '<path d="M6 15l6-6 6 6"/>',
    "down": '<path d="M6 9l6 6 6-6"/>',
    "backspace": '<path d="M9 6h11v12H9l-6-6z"/><path d="M12 9.5l5 5M17 9.5l-5 5"/>',
    "enter": '<path d="M19 6v6H6M10 8l-4 4 4 4"/>',
    "send": '<path d="M4 12l16-8-6 16-3-6z"/>',
    "speak": '<path d="M4 9v6h4l5 4V5L8 9zM16 9a4 4 0 0 1 0 6M18.5 6.5a8 8 0 0 1 0 11"/>',
    "eye": '<path d="M2 12s3.500-6.500 10-6.500S22 12 22 12s-3.500 6.500-10 6.500S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    "face": '<circle cx="12" cy="12" r="9"/><path d="M8.500 10h.01M15.500 10h.01M8.500 15c2 2 5 2 7 0"/>',
    "folder": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    "grip": '<path d="M9 6h.01M15 6h.01M9 12h.01M15 12h.01M9 18h.01M15 18h.01" stroke-width="3"/>',
}


def pixmap(name, color, size=22, ratio=2):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" '
           f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{_P[name]}</svg>')
    pm = QPixmap(size * ratio, size * ratio)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    QSvgRenderer(QByteArray(svg.encode())).render(p, QRectF(0, 0, size * ratio, size * ratio))
    p.end()
    pm.setDevicePixelRatio(ratio)
    return pm


def icon(name, color=None, size=22):
    return QIcon(pixmap(name, color or C["text"], size))


def logo(size=64):
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#3B7BF6"))
    p.drawRoundedRect(QRectF(0, 0, size, size), size * 0.28, size * 0.28)
    pen = p.pen()
    pen.setStyle(Qt.PenStyle.SolidLine)
    pen.setColor(QColor("white"))
    pen.setWidthF(size * 0.065)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    s = size
    p.drawEllipse(QRectF(s * .22, s * .22, s * .56, s * .56))
    p.drawPoint(int(s * .40), int(s * .43))
    p.drawPoint(int(s * .60), int(s * .43))
    p.drawArc(QRectF(s * .36, s * .38, s * .28, s * .27), 215 * 16, 110 * 16)
    p.end()
    return pm


def apply(app, name):
    C.clear()
    C.update(PALETTES.get(name, PALETTES["dark"]))
    app.setFont(font(14))
    app.setStyleSheet(QSS.format(**C))


QSS = """
QWidget {{ color: {text}; font-family: "IBM Plex Sans Arabic", "Segoe UI"; }}
QMainWindow, QDialog, #page {{ background: {bg}; }}
QScrollArea {{ background: {bg}; border: none; }}
#sidebar {{ background: {side}; border: none; }}
#card, #toolbar, #kbd {{ background: {card}; border: 1px solid {border}; border-radius: 16px; }}
#kbd {{ background: {side}; }}
QLabel {{ background: transparent; }}
QLabel[role="h1"] {{ font-size: 24px; font-weight: 700; }}
QLabel[role="h2"] {{ font-size: 16px; font-weight: 600; }}
QLabel[role="muted"] {{ color: {muted}; font-size: 13px; }}
QLabel[role="pill"] {{ border-radius: 14px; padding: 4px 14px; font-weight: 600; font-size: 13px; }}
QLabel[tone="off"] {{ background: {card2}; color: {muted}; }}
QLabel[tone="ok"] {{ background: {ok_soft}; color: {ok}; }}
QLabel[tone="warn"] {{ background: {warn_soft}; color: {warn}; }}
QLabel[tone="danger"] {{ background: {danger_soft}; color: {danger}; }}
QPushButton {{ background: {card2}; border: 1px solid {border}; border-radius: 12px;
               padding: 9px 16px; font-weight: 600; }}
QPushButton:hover {{ background: {hover}; }}
QPushButton:focus {{ border: 2px solid {accent}; }}
QPushButton:disabled {{ color: {muted}; }}
QPushButton:checked {{ background: {accent_soft}; border: 1px solid {accent}; color: {text}; }}
QPushButton[kind="primary"] {{ background: {accent}; border-color: {accent}; color: {on_accent}; }}
QPushButton[kind="primary"]:hover {{ background: {accent_hover}; }}
QPushButton[kind="danger"] {{ background: {danger_soft}; border-color: {danger}; color: {danger}; }}
QPushButton[kind="ghost"] {{ background: transparent; border: none; }}
QPushButton[kind="ghost"]:hover {{ background: {hover}; }}
QPushButton[kind="nav"] {{ background: transparent; border: none; text-align: right; padding: 12px 14px;
                           color: {muted}; font-size: 14px; }}
QPushButton[kind="nav"]:hover {{ background: {card2}; color: {text}; }}
QPushButton[kind="nav"]:checked {{ background: {accent_soft}; color: {text}; }}
QPushButton[kind="key"] {{ font-size: 21px; padding: 0; border-radius: 10px; }}
QPushButton[kind="word"]:disabled {{ background: transparent; border-color: {border}; }}
QPushButton[kind="word"] {{ background: {accent_soft}; border-color: {accent_soft}; font-size: 16px; padding: 0 8px; }}
QSlider {{ min-height: 24px; }}
QSlider::groove:horizontal {{ height: 6px; border-radius: 3px; background: {card2}; }}
QSlider::sub-page:horizontal {{ background: {accent}; border-radius: 3px; }}
QSlider::add-page:horizontal {{ background: {card2}; border-radius: 3px; }}
QSlider::handle:horizontal {{ width: 18px; height: 18px; margin: -7px 0; border-radius: 10px;
                              background: white; border: 2px solid {accent}; }}
QComboBox {{ background: {card2}; border: 1px solid {border}; border-radius: 10px; padding: 7px 12px; min-width: 190px; }}
QComboBox QAbstractItemView {{ background: {card2}; selection-background-color: {accent_soft}; border: 1px solid {border}; }}
QPlainTextEdit {{ background: {card2}; border: 1px solid {border}; border-radius: 10px; padding: 6px; }}
QLineEdit {{ background: {card2}; border: 1px solid {border}; border-radius: 10px; padding: 8px 12px; font-size: 20px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar::handle:vertical {{ background: {border}; border-radius: 5px; min-height: 40px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QToolTip {{ background: {card2}; color: {text}; border: 1px solid {border}; padding: 6px; }}
"""

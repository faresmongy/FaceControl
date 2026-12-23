"""عناصر مشتركة: أزرار التحديق، البطاقات، المفاتيح المنزلقة، العدّادات."""
import logging
import time
import weakref

from PySide6.QtCore import QObject, QPoint, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QCursor, QPainter, QPen
from PySide6.QtWidgets import (QAbstractButton, QFrame, QHBoxLayout, QLabel, QPushButton, QSlider,
                               QVBoxLayout, QWidget)

from . import theme

log = logging.getLogger(__name__)


class DwellHub(QObject):
    """يشغّل مؤقت التحديق لكل DwellButton ظاهر. يعمل حتى أثناء الإيقاف المؤقت
    كي يستطيع المستخدم الاستئناف بنفسه."""

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.enabled = False        # أثناء التتبع فقط
        self.eyes_closed = False
        self.paused = False
        self.buttons = weakref.WeakSet()
        self.over_button = False
        self.current = None
        self.since = 0.0
        self.fired_at = None
        self.timer = QTimer(self, interval=33, timeout=self.tick)
        self.timer.start()

    def button_at(self, pos: QPoint):
        for b in list(self.buttons):
            try:
                if b.isVisible() and b.isEnabled() and not b.window().isMinimized():
                    local = b.mapFromGlobal(pos)
                    if b.rect().contains(local) and b.visibleRegion().contains(local):
                        return b
            except RuntimeError:       # حُذف كائن Qt
                log.debug("dropping a button whose Qt object was deleted")
                self.buttons.discard(b)
        return None

    def reset_current(self):
        if self.current is not None:
            try:
                self.current.set_progress(0.0)
            except RuntimeError:
                log.debug("dwell progress not reset: the Qt object was deleted")
        self.current = None
        self.fired_at = None

    def tick(self, pos=None, now=None):
        now = time.monotonic() if now is None else now
        button = self.button_at(pos or QCursor.pos()) if self.enabled else None
        self.over_button = button is not None and button.dwell_allowed()
        if button is not self.current:
            self.reset_current()
            self.current, self.since = button, now
            return
        if button is None or not button.dwell_allowed():
            self.since = now
            return
        if self.eyes_closed:           # الرمش يتولى النقر؛ لا تكرّر
            self.since = now
            button.set_progress(0.0)
            return
        if self.fired_at is not None:
            # تكرار الحرف ممكن بعد مهلة، أما أزرار الأفعال فتتطلب الخروج أولاً
            if button.repeat and now - self.fired_at > 0.7:
                self.fired_at, self.since = None, now
            return
        progress = (now - self.since) / button.dwell_seconds()
        button.set_progress(min(progress, 1.0))
        if progress >= 1.0:
            self.fired_at = now
            button.set_progress(0.0)
            button.click()

    def manual_click(self, button):
        if button is self.current:
            self.fired_at = time.monotonic()
            button.set_progress(0.0)


class DwellButton(QPushButton):
    def __init__(self, hub, text="", kind=None, repeat=False, seconds_key="key_dwell_time",
                 icon_name=None, parent=None):
        super().__init__(text, parent)
        self.hub, self.repeat, self.seconds_key = hub, repeat, seconds_key
        self._progress = 0.0
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        if kind:
            self.setProperty("kind", kind)
        if icon_name:
            color = theme.C["on_accent"] if kind == "primary" else theme.C["text"]
            self.setIcon(theme.icon(icon_name, color))
            self.setText(text)
        hub.buttons.add(self)
        self.pressed.connect(lambda: hub.manual_click(self))

    def setText(self, text):
        # مسافة بين الأيقونة والنص
        super().setText(f"\u2002{text}" if text and not self.icon().isNull() else text)

    def dwell_allowed(self):
        if self.seconds_key == "key_dwell_time":
            return self.hub.cfg["key_dwell"]
        # أزرار الأوامر: لمستخدم التحديق، أو أثناء الإيقاف المؤقت ليستطيع أي مستخدم الاستئناف
        return self.hub.cfg["dwell_click"] or self.hub.paused

    def dwell_seconds(self):
        return self.hub.cfg[self.seconds_key]

    def set_progress(self, value):
        if value != self._progress:
            self._progress = value
            self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        if self._progress > 0:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(theme.C["ok"]))
            w = (self.width() - 12) * self._progress
            p.drawRoundedRect(QRectF(6, self.height() - 7, w, 4), 2, 2)


def label(text="", role=None, wrap=False):
    lb = QLabel(text)
    if role:
        lb.setProperty("role", role)
    lb.setWordWrap(wrap)
    return lb


def set_tone(lb, tone, text):
    lb.setText(text)
    if lb.property("tone") != tone:
        lb.setProperty("tone", tone)
        lb.style().unpolish(lb)
        lb.style().polish(lb)


class Card(QFrame):
    def __init__(self, title=None, subtitle=None):
        super().__init__()
        self.setObjectName("card")
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(20, 18, 20, 18)
        self.box.setSpacing(12)
        if title:
            self.box.addWidget(label(title, "h2"))
        if subtitle:
            self.box.addWidget(label(subtitle, "muted", wrap=True))


class Toggle(QAbstractButton):
    def __init__(self, checked=False):
        super().__init__()
        self.setCheckable(True)
        self.setChecked(checked)
        self.setFixedSize(48, 28)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        on = self.isChecked()
        p.setPen(QPen(QColor(theme.C["accent"]), 2) if self.hasFocus() else Qt.PenStyle.NoPen)
        p.setBrush(QColor(theme.C["accent"] if on else theme.C["hover"]))
        p.drawRoundedRect(QRectF(1, 1, 46, 26), 13, 13)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("white"))
        p.drawEllipse(QRectF(23 if on else 3, 3, 22, 22))


def row(title, widget, hint=None):
    w = QWidget()
    h = QHBoxLayout(w)
    h.setContentsMargins(0, 2, 0, 2)
    h.setSpacing(16)
    texts = QVBoxLayout()
    texts.setSpacing(0)
    texts.addWidget(label(title))
    if hint:
        texts.addWidget(label(hint, "muted", wrap=True))
    h.addLayout(texts, 1)
    h.addWidget(widget, 0, Qt.AlignmentFlag.AlignVCenter)
    widget.setAccessibleName(title)
    return w


class SettingSlider(QWidget):
    changed = Signal()

    def __init__(self, cfg, key, step, fmt="{:.1f}"):
        super().__init__()
        from ..config import SPEC
        _, lo, hi = SPEC[key]
        self.cfg, self.key, self.step, self.fmt = cfg, key, step, fmt
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setFixedWidth(220)
        self.slider.setRange(round(lo / step), round(hi / step))
        self.value = label(role="muted")
        self.value.setMinimumWidth(52)
        h.addWidget(self.slider)
        h.addWidget(self.value)
        self.refresh()
        self.slider.valueChanged.connect(self._on_change)

    def refresh(self):
        self.slider.blockSignals(True)
        self.slider.setValue(round(self.cfg[self.key] / self.step))
        self.slider.blockSignals(False)
        self.value.setText(self.fmt.format(self.cfg[self.key]))

    def _on_change(self, v):
        self.cfg[self.key] = v * self.step
        self.value.setText(self.fmt.format(self.cfg[self.key]))
        self.changed.emit()


class Meter(QWidget):
    """شريط قيمة 0..1 مع علامة العتبة."""

    def __init__(self):
        super().__init__()
        self.value = 0.0
        self.threshold = 0.5
        self.setFixedHeight(12)

    def set(self, value, threshold):
        self.value, self.threshold = value, threshold
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        w, h = self.width(), self.height()
        rtl = self.layoutDirection() == Qt.LayoutDirection.RightToLeft
        p.setBrush(QColor(theme.C["card2"]))
        p.drawRoundedRect(QRectF(0, 2, w, h - 4), 4, 4)
        fill = max(0.0, min(self.value, 1.0)) * w
        p.setBrush(QColor(theme.C["ok" if self.value > self.threshold else "accent"]))
        p.drawRoundedRect(QRectF(w - fill if rtl else 0, 2, fill, h - 4), 4, 4)
        x = self.threshold * w
        p.setBrush(QColor(theme.C["text"]))
        p.drawRect(QRectF(w - x - 1 if rtl else x - 1, 0, 2, h))

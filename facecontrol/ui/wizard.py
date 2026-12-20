"""معالج الإعداد الأول: طريقة النقر، فحص الكاميرا، المعايرة."""
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import QDialog, QProgressBar, QPushButton, QStackedWidget, QVBoxLayout, QWidget

from . import theme
from .main_window import CameraView
from .widgets import DwellButton, label, set_tone


class SetupWizard(QDialog):
    method_chosen = Signal(str)
    camera_needed = Signal()
    calibrate = Signal(str, float)      # phase, seconds

    def __init__(self, hub, parent=None):
        super().__init__(parent)
        self.hub = hub
        self.method = "blink"
        self.face = False
        self.calibrating = False
        self.setWindowTitle("إعداد Face Control")
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.resize(660, 600)
        box = QVBoxLayout(self)
        box.setContentsMargins(32, 28, 32, 24)
        self.steps = QStackedWidget()
        box.addWidget(self.steps)

        # 1) طريقة النقر
        p, v = self._page("أهلاً بك", "كيف تريد أن تنقر؟ يمكنك تغيير ذلك لاحقاً.")
        for key, title, hint in (("blink", "بالرمش", "تستطيع إغماض عينيك بإرادتك"),
                                 ("dwell", "بالتحديق", "تثبّت المؤشر لحظة دون رمش"),
                                 ("both", "الاثنان معاً", "للمستخدم المتمرّس")):
            b = self._button(f"{title}\n{hint}")
            b.setMinimumHeight(86)
            b.clicked.connect(lambda _=False, k=key: self._choose(k))
            v.addWidget(b)
        v.addStretch(1)

        # 2) الكاميرا
        p, v = self._page("ضبط الجلسة", "اجعل وجهك في منتصف الصورة والإضاءة أمامك.")
        self.camera = CameraView()
        self.camera.message = "جارٍ تشغيل الكاميرا…"
        v.addWidget(self.camera, 1)
        self.face_pill = label(role="pill")
        set_tone(self.face_pill, "off", "ننتظر الكاميرا")
        v.addWidget(self.face_pill, 0, Qt.AlignmentFlag.AlignHCenter)
        self.next_button = self._button("التالي", primary=True)
        self.next_button.setEnabled(False)
        self.next_button.clicked.connect(lambda: self.steps.setCurrentIndex(2))
        v.addWidget(self.next_button)

        # 3) المعايرة
        p, v = self._page("المعايرة", "انظر إلى منتصف الشاشة. ستسمع نغمة عند انتهاء كل خطوة.")
        v.addStretch(1)
        self.cal_text = label("اضغط «ابدأ المعايرة» عندما تكون مستعداً.", "h2", wrap=True)
        self.cal_text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.addWidget(self.cal_text)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(8)
        self.progress.setRange(0, 100)
        self.progress.setStyleSheet(
            f"QProgressBar {{ background: {theme.C['card2']}; border: none; border-radius: 4px; }}"
            f"QProgressBar::chunk {{ background: {theme.C['accent']}; border-radius: 4px; }}")
        v.addWidget(self.progress)
        v.addStretch(1)
        self.cal_button = self._button("ابدأ المعايرة", primary=True)
        self.cal_button.clicked.connect(lambda: self._run_phase("open", 3.0))
        v.addWidget(self.cal_button)

        # 4) انتهى
        p, v = self._page("كل شيء جاهز", "")
        self.done_text = label("", wrap=True)
        v.addWidget(self.done_text)
        v.addStretch(1)
        finish = self._button("ابدأ الاستخدام", primary=True)
        finish.clicked.connect(self.accept)
        v.addWidget(finish)

        skip = QPushButton("تخطّي الإعداد")
        skip.setAutoDefault(False)
        skip.setProperty("kind", "ghost")
        skip.clicked.connect(self.reject)
        box.addWidget(skip, 0, Qt.AlignmentFlag.AlignHCenter)

        self.timer = QTimer(self, interval=50, timeout=self._tick)
        self.elapsed = self.duration = 0.0

    def _page(self, title, subtitle):
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(12)
        v.addWidget(label(title, "h1"))
        if subtitle:
            v.addWidget(label(subtitle, "muted", wrap=True))
        self.steps.addWidget(page)
        return page, v

    def _button(self, text, primary=False):
        b = DwellButton(self.hub, text, kind="primary" if primary else None, seconds_key="dwell_time")
        b.setMinimumHeight(52)
        b.setAutoDefault(False)
        return b

    def _choose(self, method):
        self.method = method
        self.method_chosen.emit(method)
        self.steps.setCurrentIndex(1)
        self.camera_needed.emit()

    def on_frame(self, rgb, landmarks, snap):
        if self.steps.currentIndex() == 1:
            self.camera.set_frame(rgb, landmarks)
            set_tone(self.face_pill, "ok" if snap["face"] else "danger",
                     "ممتاز، الوجه ظاهر" if snap["face"] else "لا أرى وجهك")
            self.next_button.setEnabled(snap["face"])

    def on_error(self, message):
        self.camera.clear(message)
        set_tone(self.face_pill, "danger", "مشكلة في الكاميرا")

    def _run_phase(self, phase, seconds):
        self.phase = phase
        self.cal_button.setEnabled(False)
        self.cal_text.setText("انظر للأمام وعيناك مفتوحتان" if phase == "open"
                              else "أغمض عينيك الآن حتى تسمع النغمة")
        self.elapsed, self.duration = 0.0, seconds
        self.calibrate.emit(phase, seconds)
        self.timer.start()

    def _tick(self):
        self.elapsed += 0.05
        self.progress.setValue(int(min(self.elapsed / self.duration, 1) * 100))
        if self.elapsed >= self.duration + 1.5:
            self.on_calibration(False)       # لم يصل ردّ من المتتبع

    def on_calibration(self, ok):
        if not self.timer.isActive():
            return
        self.timer.stop()
        if not ok:
            self.cal_text.setText("لم تنجح المعايرة. تأكد أن وجهك ظاهر ثم أعد المحاولة.")
            self.cal_button.setText("أعد المعايرة")
            self.cal_button.setEnabled(True)
            return
        if self.phase == "open" and self.method != "dwell":
            self.cal_text.setText("جيد. بعد ثانيتين أغمض عينيك…")
            QTimer.singleShot(2000, lambda: self.isVisible() and self._run_phase("closed", 3.0))
            return
        how = {"blink": "أغمض عينيك نحو نصف ثانية للنقر.",
               "dwell": "ثبّت المؤشر على الهدف حتى تكتمل الحلقة.",
               "both": "انقر بالإغماض أو بتثبيت المؤشر."}[self.method]
        self.done_text.setText(f"{how}\n\nالشريط الجانبي فيه الكيبورد والتوسيط والإيقاف المؤقت.")
        self.steps.setCurrentIndex(3)

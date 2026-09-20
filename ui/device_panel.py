"""Panneau d'état d'une baguette (connexion, accélération, dernière frappe)."""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QFrame, QLabel, QProgressBar, QVBoxLayout


class DevicePanel(QFrame):
    def __init__(self, title):
        super().__init__()
        self.setFrameShape(QFrame.Shape.StyledPanel)
        layout = QVBoxLayout(self)

        head = QLabel(title)
        head.setStyleSheet("font-weight: bold; font-size: 14px;")
        layout.addWidget(head)

        self.dot = QLabel("● DISCONNECTED")
        layout.addWidget(self.dot)

        self.port = QLabel("Port: —")
        self.acc = QLabel("Acceleration: —")
        self.hit = QLabel("Last hit: —")
        self.vel = QLabel("Velocity: —")
        for widget in (self.port, self.acc, self.hit, self.vel):
            layout.addWidget(widget)

        layout.addWidget(QLabel("ACTIVITY"))
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setValue(0)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(10)
        self.bar.setStyleSheet(
            "QProgressBar::chunk { background-color: #3498db; }")
        layout.addWidget(self.bar)
        layout.addStretch(1)

        self._flash_timer = QTimer(self)
        self._flash_timer.setSingleShot(True)
        self._flash_timer.timeout.connect(self._unflash)

    def update_state(self, st):
        if st["connected"]:
            self.dot.setText("● CONNECTED")
            self.dot.setStyleSheet("color: #2ecc71; font-weight: bold;")
            self.port.setText(f"Port: {st['port']}")
        else:
            self.dot.setText("● DISCONNECTED")
            self.dot.setStyleSheet("color: #e74c3c;")
            self.port.setText("Port: —")
        self.acc.setText(f"Acceleration: {st['last_acc_g']:.2f} G   "
                         f"Gyro: {st['last_gyro_dps']:.0f} °/s   "
                         f"{st['hz']:.0f} Hz")
        if st["last_instrument"]:
            self.hit.setText(f"Last hit: {st['last_instrument'].upper()}")
            self.vel.setText(f"Velocity: {st['last_velocity']}")
        self.bar.setValue(min(100, int(st["last_acc_g"] * 25)))

    def flash_hit(self):
        self.setStyleSheet(
            "DevicePanel { background-color: #24425e; border-radius: 4px; }")
        self._flash_timer.start(120)

    def _unflash(self):
        self.setStyleSheet("")

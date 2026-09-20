"""Fenêtre principale de l'application Electronic Drum."""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QMainWindow, QMessageBox,
                               QPushButton, QVBoxLayout, QWidget)

from .device_panel import DevicePanel
from .mapping_panel import MappingPanel
from .monitor_panel import MonitorPanel
from .settings_panel import SettingsPanel


class MainWindow(QMainWindow):
    def __init__(self, controller):
        super().__init__()
        self.ctrl = controller
        self.setWindowTitle("Electronic Drum — DIY Sticks")
        self.resize(980, 760)

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)

        title = QLabel("ELECTRONIC DRUM")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet(
            "font-size: 22px; font-weight: bold; letter-spacing: 6px;")
        root.addWidget(title)

        sticks_row = QHBoxLayout()
        self.left_panel = DevicePanel("LEFT STICK")
        self.right_panel = DevicePanel("RIGHT STICK")
        sticks_row.addWidget(self.left_panel)
        sticks_row.addWidget(self.right_panel)
        root.addLayout(sticks_row)

        self.settings_panel = SettingsPanel(controller)
        root.addWidget(self.settings_panel)

        self.mapping_panel = MappingPanel(controller)
        root.addWidget(self.mapping_panel)

        bottom = QHBoxLayout()
        self.btn_connect = QPushButton("CONNECT")
        self.btn_sim = QPushButton("SIMULATION: OFF")
        self.btn_calib = QPushButton("CALIBRATE")
        self.btn_audio = QPushButton("START AUDIO")
        bottom.addWidget(self.btn_connect)
        bottom.addWidget(self.btn_sim)
        bottom.addWidget(self.btn_calib)
        bottom.addStretch(1)
        bottom.addWidget(self.btn_audio)
        root.addLayout(bottom)

        self.monitor = MonitorPanel()
        root.addWidget(self.monitor)

        self.btn_connect.clicked.connect(self._on_connect)
        self.btn_sim.clicked.connect(self._on_sim)
        self.btn_calib.clicked.connect(self._on_calibrate)
        self.btn_audio.clicked.connect(self._on_audio)

        # touches L / R = frappe simulée quand le mode simulation est actif
        QShortcut(QKeySequence("L"), self, activated=lambda: self._sim_hit("L"))
        QShortcut(QKeySequence("R"), self, activated=lambda: self._sim_hit("R"))

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refresh)
        self._timer.start(33)                    # ~30 Hz, jamais bloquant

    # ---- actions utilisateur ----
    def _on_connect(self):
        if self.ctrl._serial.active():
            self.ctrl.disconnect_serial()
        else:
            self.ctrl.connect_serial()

    def _on_sim(self):
        if self.ctrl.snapshot()["simulation"]:
            self.ctrl.stop_simulation()
        else:
            self.ctrl.start_simulation()

    def _sim_hit(self, side_char):
        if self.ctrl.snapshot()["simulation"]:
            self.ctrl.sim_trigger(side_char)

    def _on_calibrate(self):
        snap = self.ctrl.snapshot()
        if not any(s["connected"] for s in snap["sticks"].values()):
            QMessageBox.warning(
                self, "Calibration",
                "Connecte au moins une baguette (ou active le mode simulation) "
                "avant de calibrer.")
            return
        box = QMessageBox(self)
        box.setWindowTitle("Calibration")
        box.setText(
            "Place les deux baguettes en position de repos, sans bouger.\n\n"
            "Clique sur OK pour démarrer (~1 seconde).")
        box.setStandardButtons(QMessageBox.StandardButton.Ok
                               | QMessageBox.StandardButton.Cancel)
        if box.exec() == QMessageBox.StandardButton.Ok:
            self.ctrl.start_calibration()

    def _on_audio(self):
        if self.ctrl.engine.running:
            self.ctrl.audio_stop()
        else:
            self.ctrl.audio_start()

    # ---- rafraîchissement périodique ----
    def _refresh(self):
        snap = self.ctrl.snapshot()
        self.left_panel.update_state(snap["sticks"]["LEFT"])
        self.right_panel.update_state(snap["sticks"]["RIGHT"])
        self.monitor.update_state(snap)
        self.monitor.set_calibrating(
            any(s["calibrating"] for s in snap["sticks"].values()))
        for event in snap["events"]:
            panel = (self.left_panel if event["side"] == "LEFT"
                     else self.right_panel)
            panel.flash_hit()
        self.btn_connect.setText(
            "DISCONNECT" if self.ctrl._serial.active() else "CONNECT")
        self.btn_sim.setText(
            "SIMULATION: ON" if snap["simulation"] else "SIMULATION: OFF")
        self.btn_audio.setText(
            "STOP AUDIO" if snap["audio"]["running"] else "START AUDIO")

    def closeEvent(self, event):
        self.ctrl.shutdown()
        super().closeEvent(event)

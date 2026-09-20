"""Panneau de diagnostic temps réel."""
import time

from PySide6.QtWidgets import QFrame, QGridLayout, QLabel


class MonitorPanel(QFrame):
    def __init__(self):
        super().__init__()
        self.setFrameShape(QFrame.Shape.StyledPanel)
        grid = QGridLayout(self)
        grid.addWidget(QLabel("MONITORING"), 0, 0, 1, 2)

        self.left_hz = QLabel("—")
        self.right_hz = QLabel("—")
        self.audio = QLabel("—")
        self.hits = QLabel("—")
        self.bad = QLabel("—")
        self.voices = QLabel("—")
        self.ports = QLabel("—")
        self.fps = QLabel("—")
        self.calib = QLabel("")

        rows = [
            ("LEFT Serial", self.left_hz),
            ("RIGHT Serial", self.right_hz),
            ("Audio Engine", self.audio),
            ("Hits (L / R)", self.hits),
            ("Dropped/corrupt frames", self.bad),
            ("Active voices", self.voices),
            ("Serial ports", self.ports),
            ("UI refresh", self.fps),
        ]
        for row, (name, widget) in enumerate(rows, start=1):
            grid.addWidget(QLabel(name), row, 0)
            grid.addWidget(widget, row, 1)
        grid.addWidget(self.calib, row + 1, 0, 1, 2)

        self._frames = 0
        self._fps_t = time.monotonic()

    def update_state(self, snap):
        sticks = snap["sticks"]
        audio = snap["audio"]
        serial = snap["serial"]
        self.left_hz.setText(
            f"{sticks['LEFT']['hz']:.0f} Hz   {sticks['LEFT']['last_acc_g']:.2f} G")
        self.right_hz.setText(
            f"{sticks['RIGHT']['hz']:.0f} Hz   {sticks['RIGHT']['last_acc_g']:.2f} G")
        state = "running" if audio["running"] else "stopped"
        self.audio.setText(
            f"{state}, {audio['latency_ms']} ms, xruns={audio['xruns']}, "
            f"played={audio['played']}")
        self.hits.setText(
            f"{sticks['LEFT']['hits']} / {sticks['RIGHT']['hits']}")
        bad = sum(p["bad"] for p in serial["ports"].values())
        self.bad.setText(f"{bad}")
        self.voices.setText(f"{audio['voices']}")
        sides = serial["sides"]
        sim = "SIM" if snap["simulation"] else None
        ports_txt = ", ".join(f"{s}→{p}" for s, p in sorted(sides.items()))
        if sim:
            ports_txt = (ports_txt + ", " if ports_txt else "") + sim
        self.ports.setText(ports_txt or "aucun")

        self._frames += 1
        now = time.monotonic()
        if now - self._fps_t >= 1.0:
            self.fps.setText(f"{self._frames / (now - self._fps_t):.0f} FPS")
            self._frames = 0
            self._fps_t = now

    def set_calibrating(self, active):
        self.calib.setText("⟳ CALIBRATING… reste immobile" if active else "")

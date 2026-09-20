"""Panneau de réglages de sensibilité (mise à jour en direct)."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QFrame, QGridLayout, QLabel, QSlider)


class SettingsPanel(QFrame):
    def __init__(self, controller):
        super().__init__()
        self.ctrl = controller
        self.setFrameShape(QFrame.Shape.StyledPanel)
        grid = QGridLayout(self)
        grid.addWidget(QLabel("SENSITIVITY"), 0, 0, 1, 4)

        det = lambda key, default: controller.cfg.get("detection", key,
                                                      default=default)

        self._slider(grid, 1, "Hit threshold (g)",
                     10, 300, int(det("threshold_g", 0.6) * 100),
                     lambda v: f"{v / 100.0:.2f}",
                     lambda v: self.ctrl.update_detection({"threshold_g": v / 100.0}))
        self._slider(grid, 2, "Sensitivity",
                     10, 300, int(det("sensitivity", 1.0) * 100),
                     lambda v: f"{v / 100.0:.2f}",
                     lambda v: self.ctrl.update_detection({"sensitivity": v / 100.0}))
        self._slider(grid, 3, "Retrigger (ms)",
                     20, 400, int(det("retrigger_ms", 80)),
                     lambda v: f"{v}",
                     lambda v: self.ctrl.update_detection({"retrigger_ms": float(v)}))
        self._slider(grid, 4, "Smoothing",
                     5, 95, int(det("smoothing", 0.35) * 100),
                     lambda v: f"{v / 100.0:.2f}",
                     lambda v: self.ctrl.update_detection({"smoothing": v / 100.0}))
        self._slider(grid, 5, "Min velocity",
                     0, 127, int(det("min_velocity", 20)),
                     lambda v: f"{v}",
                     lambda v: self.ctrl.update_detection({"min_velocity": int(v)}))
        self._slider(grid, 6, "Max velocity",
                     1, 127, int(det("max_velocity", 127)),
                     lambda v: f"{v}",
                     lambda v: self.ctrl.update_detection({"max_velocity": int(v)}))
        self._slider(grid, 7, "Master volume",
                     0, 100, int(controller.cfg.get("audio", "master_volume",
                                                    default=0.9) * 100),
                     lambda v: f"{v}%",
                     lambda v: self.ctrl.set_volume(v / 100.0))

    @staticmethod
    def _slider(grid, row, label, vmin, vmax, v0, fmt, callback):
        grid.addWidget(QLabel(label), row, 0)
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(vmin, vmax)
        slider.setValue(v0)
        value_label = QLabel(fmt(v0))
        slider.valueChanged.connect(
            lambda v: (value_label.setText(fmt(v)), callback(v)))
        grid.addWidget(slider, row, 1, 1, 2)
        grid.addWidget(value_label, row, 3)

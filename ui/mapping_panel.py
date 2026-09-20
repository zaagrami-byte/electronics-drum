"""Panneau mapping baguettes → instruments + sélection du kit + tests."""
from PySide6.QtWidgets import (QComboBox, QFrame, QGridLayout, QLabel,
                               QPushButton)

from src.drum_mapper import INSTRUMENTS


class MappingPanel(QFrame):
    def __init__(self, controller):
        super().__init__()
        self.ctrl = controller
        self._loading = False
        self.setFrameShape(QFrame.Shape.StyledPanel)
        grid = QGridLayout(self)

        grid.addWidget(QLabel("MAPPING / DRUM KIT"), 0, 0)

        self.left_combo = QComboBox()
        self.left_combo.addItems(INSTRUMENTS)
        self.right_combo = QComboBox()
        self.right_combo.addItems(INSTRUMENTS)
        grid.addWidget(QLabel("Left Stick:"), 1, 0)
        grid.addWidget(self.left_combo, 1, 1)
        grid.addWidget(QLabel("Right Stick:"), 2, 0)
        grid.addWidget(self.right_combo, 2, 1)

        self.kit_combo = QComboBox()
        grid.addWidget(QLabel("Drum Kit:"), 3, 0)
        grid.addWidget(self.kit_combo, 3, 1)

        self.btn_test_snare = QPushButton("Test Snare")
        self.btn_test_hihat = QPushButton("Test Hi-Hat")
        grid.addWidget(self.btn_test_snare, 1, 2)
        grid.addWidget(self.btn_test_hihat, 2, 2)

        mapping = controller.mapper.mapping
        self.left_combo.setCurrentText(mapping.get("LEFT", "snare"))
        self.right_combo.setCurrentText(mapping.get("RIGHT", "hihat_closed"))
        self.refresh_kits()

        self.left_combo.currentTextChanged.connect(
            lambda text: self.ctrl.set_mapping("LEFT", text))
        self.right_combo.currentTextChanged.connect(
            lambda text: self.ctrl.set_mapping("RIGHT", text))
        self.kit_combo.currentTextChanged.connect(self._on_kit_changed)
        self.btn_test_snare.clicked.connect(lambda: self.ctrl.engine.play("snare", 105))
        self.btn_test_hihat.clicked.connect(
            lambda: self.ctrl.engine.play("hihat_closed", 95))

    def refresh_kits(self):
        if self._loading:
            return
        self._loading = True
        current = self.ctrl.cfg.get("kit", default="default")
        self.kit_combo.clear()
        self.kit_combo.addItems(self.ctrl.kits.list_kits())
        self.kit_combo.setCurrentText(current)
        self._loading = False

    def _on_kit_changed(self, name):
        if self._loading or not name:
            return
        self.ctrl.set_kit(name)

from copy import deepcopy

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QGridLayout, QHBoxLayout,
                             QLabel, QMessageBox, QPushButton, QSlider, QVBoxLayout)

from .concert import FORMS, INSTRUMENTS, PRESETS, defaults


class Mixer(QDialog):
    def __init__(self, parent, preset, rows):
        super().__init__(parent)
        self.preset = preset
        self.rows = deepcopy(rows)
        self.setWindowTitle(PRESETS[preset]+'  ·  Concert settings')
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.addWidget(QLabel('Higher weights increase the chance of selection. Zero excludes a choice.'))
        grid = QGridLayout()
        grid.setHorizontalSpacing(15)
        layout.addLayout(grid)
        self.pick = QComboBox()
        self.pick.addItems(FORMS)
        self.pick.setCurrentIndex(parent.form)
        grid.addWidget(QLabel('FORM WEIGHTS'), 0, 0, 1, 3)
        grid.addWidget(QLabel('Instruments for'), 0, 3)
        grid.addWidget(self.pick, 0, 4, 1, 2)
        self.sliders = []
        for col, names in [(0, FORMS), (3, INSTRUMENTS)]:
            for i, name in enumerate(names):
                slider = QSlider(Qt.Orientation.Horizontal)
                slider.setAccessibleName(name)
                slider.setMinimumWidth(140)
                slider.setRange(0, 8)
                value = QLabel()
                value.setMinimumWidth(14)
                grid.addWidget(QLabel(name), i+1, col)
                grid.addWidget(slider, i+1, col+1)
                grid.addWidget(value, i+1, col+2)
                self.sliders.append((slider, value))
                slider.valueChanged.connect(value.setNum)
                slider.valueChanged.connect(lambda x, i=i, col=col: self.change(col, i, x))
        self.pick.currentIndexChanged.connect(self.reload)
        self.reload()
        row = QHBoxLayout()
        reset = QPushButton('Restore preset')
        reset.clicked.connect(self.reset)
        row.addWidget(reset)
        row.addStretch()
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
        row.addWidget(buttons)
        layout.addLayout(row)

    def reload(self):
        for (slider, label), weight in zip(self.sliders, self.rows[0]+self.rows[self.pick.currentIndex()+1]):
            slider.blockSignals(True)
            slider.setValue(weight)
            slider.blockSignals(False)
            label.setNum(weight)

    def change(self, col, index, value):
        self.rows[self.pick.currentIndex()+1 if col else 0][index] = value

    def reset(self):
        self.rows = defaults()[self.preset]
        self.reload()

    def save(self):
        for i, row in enumerate(self.rows):
            if not sum(row):
                if i:
                    self.pick.setCurrentIndex(i-1)
                QMessageBox.warning(self, 'Empty selection', 'Give at least one choice a positive weight in each group.')
                return
        self.accept()

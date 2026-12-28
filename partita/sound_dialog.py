"""Persistent performance settings. A cancelled dialog never changes playback."""

from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSlider,
    QSpinBox,
    QVBoxLayout,
)

from .sound import ROOMS, TUNINGS, Sound, validate


def edit_sound(parent, current):
    d = QDialog(parent)
    d.setWindowTitle("Sound and tempo")
    d.setMinimumWidth(535)
    layout = QVBoxLayout(d)
    form = QFormLayout()
    layout.addLayout(form)
    fonts = QComboBox()
    fonts.addItem("Partita · built-in", "")
    if current.font:
        fonts.addItem(Path(current.font).name, current.font)
        fonts.setCurrentIndex(1)
    browse = QPushButton("Open SF2…")

    def choose():
        path, _ = QFileDialog.getOpenFileName(
            d, "Open SoundFont", "", "SoundFont (*.sf2 *.SF2)"
        )
        if not path:
            return
        try:
            validate(path)
        except (ValueError, OSError) as exc:
            QMessageBox.warning(d, "Unable to load SoundFont", str(exc))
            return
        fonts.addItem(Path(path).name, path)
        fonts.setCurrentIndex(fonts.count() - 1)

    browse.clicked.connect(choose)
    bank = QHBoxLayout()
    bank.addWidget(fonts, 1)
    bank.addWidget(browse)
    form.addRow("SoundFont", bank)

    def pick(title, options, index):
        control = QComboBox()
        control.addItems(options)
        control.setCurrentIndex(index)
        form.addRow(title, control)
        return control

    def number(title, low, high, value, suffix):
        control = QSpinBox()
        control.setRange(low, high)
        control.setSuffix(suffix)
        control.setValue(value)
        form.addRow(title, control)
        return control

    room = pick("Acoustics", ROOMS, current.room)
    wet = number("Reverb", 0, 100, current.wet, " %")
    room.currentIndexChanged.connect(lambda i: wet.setEnabled(bool(i)))
    wet.setEnabled(bool(current.room))
    tuning = pick("Temperament", TUNINGS, current.tuning)
    hz = number("Concert A", 380, 480, current.hz, " Hz")
    tempo = pick(
        "C.P.U. Bach tempo",
        ("Original opening pulse", "Partita form defaults"),
        int(not current.original),
    )
    speed = number("Playback speed", 50, 125, current.speed, " %")
    layout.addWidget(QLabel("Voice mixer"))
    grid = QGridLayout()
    layout.addLayout(grid)
    grid.addWidget(QLabel("Volume"), 0, 1)
    grid.addWidget(QLabel("Left    ·    Right"), 0, 3)

    def slider(row, col, low, value, name):
        s = QSlider(Qt.Orientation.Horizontal)
        s.setAccessibleName(f"Voice {row} {name}")
        s.setRange(low, 100)
        s.setValue(value)
        label = QLabel(str(value))
        label.setMinimumWidth(41)
        s.valueChanged.connect(label.setNum)
        grid.addWidget(s, row, col)
        grid.addWidget(label, row, col + 1)
        return s

    levels = []
    pans = []
    for i in range(4):
        grid.addWidget(QLabel(f"Voice {i + 1}"), i + 1, 0)
        levels.append(slider(i + 1, 1, 0, current.levels[i], "volume"))
        pans.append(slider(i + 1, 3, -100, current.pan[i], "pan"))
    buttons = QDialogButtonBox(
        QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
    )

    def reset():
        defaults = Sound()
        for ctr, val in [(room, defaults.room), (tuning, 0), (tempo, 0), (fonts, 0)]:
            ctr.setCurrentIndex(val)
        for ctr, val in zip(
            [wet, hz, speed, *levels, *pans],
            [defaults.wet, 440, 100, *defaults.levels, *defaults.pan],
        ):
            ctr.setValue(val)

    buttons.addButton("Reset", QDialogButtonBox.ButtonRole.ResetRole).clicked.connect(
        reset
    )
    classic = buttons.addButton(
        "Restore C.P.U. Bach Classic", QDialogButtonBox.ButtonRole.ActionRole
    )
    classic.setToolTip(
        "Fugue, harpsichord, original opening tempo and default sound. Keep the seed."
    )
    classic.clicked.connect(lambda: d.done(2))
    buttons.accepted.connect(d.accept)
    buttons.rejected.connect(d.reject)
    layout.addWidget(buttons)
    result = d.exec()
    if result == 2:
        parent.restore_classic()
    elif result == QDialog.DialogCode.Accepted:
        return Sound(
            font=fonts.currentData(),
            room=room.currentIndex(),
            wet=wet.value(),
            tuning=tuning.currentIndex(),
            hz=hz.value(),
            speed=speed.value(),
            original=not tempo.currentIndex(),
            levels=tuple(x.value() for x in levels),
            pan=tuple(x.value() for x in pans),
        )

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

from .sound import BANKS, ROOMS, TUNINGS, Sound, bank_choices, validate


def edit_sound(parent, current):
    d = QDialog(parent)
    d.setWindowTitle("Sound and tempo")
    d.setMinimumWidth(535)
    layout = QVBoxLayout(d)
    form = QFormLayout()
    layout.addLayout(form)
    fonts = QComboBox()
    fonts.setAccessibleName("Instrument bank")
    for key, name in bank_choices():
        fonts.addItem(name, key)
    # Keep the last custom file available even when a bundled bank is active.
    custom = parent.settings.value("customSoundFont", "")
    if current.font and current.font not in BANKS:
        custom = current.font
    if custom and Path(custom).is_file():
        fonts.addItem(Path(custom).name, custom)
    fonts.setCurrentIndex(max(0, fonts.findData(current.font)))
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
        index = fonts.findData(path)
        if index < 0:
            index = fonts.count()
            fonts.addItem(Path(path).name, path)
        fonts.setCurrentIndex(index)

    browse.clicked.connect(choose)
    bank = QHBoxLayout()
    bank.addWidget(fonts, 1)
    bank.addWidget(browse)
    form.addRow("Instrument bank", bank)

    def import_disc():
        if parent.import_disc():
            selected = fonts.currentData()
            for key, name in bank_choices():
                if fonts.findData(key) < 0:
                    fonts.insertItem(1, name, key)
            fonts.setCurrentIndex(fonts.findData(selected))
            disc.setText("3DO instruments added")

    disc = QPushButton("Import 3DO disc…")
    disc.setToolTip(
        "Import original instruments and concert presets from your US BIN or ZIP."
    )
    disc.clicked.connect(import_disc)
    form.addRow("", disc)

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
    if result in (2, QDialog.DialogCode.Accepted):
        selected = fonts.currentData()
        if selected and selected not in BANKS:
            custom = selected
        if custom:
            parent.settings.setValue("customSoundFont", custom)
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

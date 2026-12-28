"""Exercise the KDE bank selector in a disposable profile with dummy audio."""

import os
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication, QComboBox, QFileDialog, QPushButton

from partita import midi, sound
from partita.__main__ import Window
from partita.concert import BANK
from research.import_presets import import_disc


def main():
    with TemporaryDirectory() as tmp:
        os.environ.update(
            XDG_CONFIG_HOME=tmp,
            XDG_CACHE_HOME=tmp,
            QT_QPA_PLATFORM="offscreen",
            SDL_AUDIODRIVER="dummy",
            PARTITA_SF2="",
        )
        app = QApplication([])
        root = Path(tmp)
        local_font = root / "instruments/Partita.sf2"
        disc = BANK.with_name("disc-path")
        source = Path(disc.read_text().strip()) if disc.exists() else None
        with patch.dict(
            sound.BANKS, {sound.ORIGINAL: ("C.P.U. Bach · Original", local_font)}
        ):

            def select(window, key, load=False):
                result = []

                def configure():
                    dialog = app.activeModalWidget()
                    try:
                        (menu,) = [
                            c
                            for c in dialog.findChildren(QComboBox)
                            if c.accessibleName() == "Instrument bank"
                        ]
                        assert menu.currentData() == window.sound_settings.font
                        if load:
                            assert menu.findData(sound.ORIGINAL) == -1
                            (button,) = [
                                b
                                for b in dialog.findChildren(QPushButton)
                                if b.text() == "Import 3DO disc…"
                            ]
                            with (
                                patch.object(
                                    QFileDialog,
                                    "getOpenFileName",
                                    return_value=(str(source), ""),
                                ),
                                patch(
                                    "research.import_presets.import_disc",
                                    side_effect=lambda path: import_disc(
                                        path, root / "presets.json"
                                    ),
                                ),
                            ):
                                button.click()
                            assert menu.currentData() == ""
                        assert menu.findData(key) >= 0
                        menu.setCurrentIndex(menu.findData(key))
                        result.append(menu.currentData())
                        dialog.accept()
                    finally:
                        if not result:
                            dialog.reject()

                QTimer.singleShot(0, configure)
                window.sound_dialog()
                assert result == [key] and window.sound_settings.font == key

            window = Window()
            window.show()
            assert not window.sound_settings.font
            window.assign(window.seed, 42)
            window.assign(window.instrument, 3)  # organ
            window.nav["invention"].click()

            def score():
                return midi.encode(window.score, window.bpm.value(), window.programs)

            original = score()
            hashes = {sha256(window.sound()).digest()}
            for key in ([sound.ORIGINAL] if source else []) + [sound.CHAMBER]:
                select(window, key, load=key == sound.ORIGINAL)
                assert score() == original
                digest = sha256(window.sound()).digest()
                assert digest not in hashes
                hashes.add(digest)
                window.close()
                window = Window()
                window.show()
                assert window.sound_settings.font == key
                window.assign(window.seed, 42)
                window.assign(window.instrument, 3)
                window.nav["invention"].click()
            select(window, "")
            assert score() == original and sha256(window.sound()).digest() in hashes
            window.close()
            print(
                f"{len(hashes)} banks, persistent choices, distinct audio and identical MIDI passed"
            )


if __name__ == "__main__":
    main()

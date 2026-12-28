"""KDE player integration checks using an isolated library and dummy SDL output."""

import os
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import QApplication, QCheckBox, QComboBox, QListWidget

from partita.__main__ import Window
from partita.listening import HOURS, SLEEP, Track

from .desktop import wait


def until(check, limit=300):
    for _ in range(limit):
        if check():
            return
        wait(40)
    raise AssertionError("timed out")


def main():
    with TemporaryDirectory() as home:
        os.environ.update(
            XDG_CONFIG_HOME=home, SDL_AUDIODRIVER="dummy", QT_QPA_PLATFORM="offscreen"
        )
        app = QApplication([])
        w = Window()
        w.show()
        w.nav["serial"].click()
        l = w.listening
        assert not l.library.rows("history")
        assert l.theme == -1
        app.styleHints().colorSchemeChanged.emit(Qt.ColorScheme.Dark)
        assert w.stage.dark == 1
        app.styleHints().colorSchemeChanged.emit(Qt.ColorScheme.Light)
        assert w.stage.dark == 0

        def configure():
            d = app.activeModalWidget()
            theme, timer, hours = d.findChildren(QComboBox)
            assert [timer.itemText(i) for i in range(5)] == ["Off"] + [
                f"{x} minutes" for x in SLEEP[1:]
            ]
            assert [hours.itemText(i) for i in range(4)] == [
                f"{x} hours" for x in HOURS
            ]
            assert theme.currentText() == "System default"
            theme.setCurrentIndex(3)
            timer.setCurrentIndex(1)
            d.findChildren(QCheckBox)[1].setChecked(True)
            hours.setCurrentIndex(1)
            d.accept()

        QTimer.singleShot(30, configure)
        w.preferences.click()
        assert l.saver and l.hours == 4 and l.sleep.isActive() and w.stage.dark == 2
        app.styleHints().colorSchemeChanged.emit(Qt.ColorScheme.Light)
        assert w.stage.dark == 2 and not w.grab().isNull()
        with patch("partita.listening.plugged_in", return_value=True):
            l.fill.setInterval(50)
            until(lambda: len(l.library.rows("queue")) >= 3)
        l.fill.stop()
        with patch("partita.listening.plugged_in", return_value=False):
            key = l.library.rows("queue")[-1][0]
            cached = l.library.get(key)
            w.new()
            assert w.score == cached.score
            first = l.track()
            assert Track.decode(first.encode()) == first
            w.auto.setChecked(True)
            w.seek(0.95)
            w.toggle()
            player = w.player
            until(lambda: l.prepared is not None)
            expected = l.prepared[0]
            until(lambda: w.score.seed != first.score.seed)
            assert w.player is player and player.device and w.score == expected.score
            print("SDL continuous boundary passed with unchanged device")
            l.sleep.start(200)
            until(lambda: not w.player)
            assert len(l.library.rows("history")) == 2
            w.seek(0.372)
            l.settings.setValue("resume",True)
            w.close()
        w = Window()
        w.show()
        l = w.listening
        assert (
            w.score == expected.score
            and abs(w.fraction - 0.372) < 1e-9
            and w.player is None
        )
        assert l.hours == 4 and w.stage.dark == 2 and w.auto.isChecked()
        l.fill.stop()

        def choose():
            d = app.activeModalWidget()
            d.findChild(QListWidget).setCurrentRow(1)
            d.accept()

        QTimer.singleShot(30, choose)
        l.history()
        assert w.score == first.score and w.fraction == 0
        for i in range(103):
            l.library.add("history", first)
        assert len(l.library.rows("history")) == 100
        l.library.clear("history")
        assert not l.library.rows("history") and l.library.rows("queue")
        w.close()
        print(
            "History, exact resume, OLED, sleep expiry, charging and battery reuse passed"
        )


if __name__ == "__main__":
    main()

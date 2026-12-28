"""Exercise the optional Qt Cast workflow with a loopback receiver."""

import os
from tempfile import TemporaryDirectory
from time import monotonic
from types import SimpleNamespace
from unittest.mock import patch
from PyQt6.QtWidgets import QApplication, QMessageBox
from partita.__main__ import Window
from .desktop import wait
from .test_cast import Receiver


def until(check):
    end = monotonic() + 5
    while not check():
        if monotonic() > end:
            raise AssertionError("Cast transition timed out")
        wait(20)


def main():
    receiver = Receiver()
    device = SimpleNamespace(host="127.0.0.1", friendly_name="Test receiver")
    with (
        TemporaryDirectory() as folder,
        patch("partita.cast_dialog.choose", return_value=device),
        patch("partita.cast.connect", return_value=receiver),
        patch.object(QMessageBox, "warning") as warning,
    ):
        os.environ.update(
            XDG_CONFIG_HOME=folder, SDL_AUDIODRIVER="dummy", QT_QPA_PLATFORM="offscreen"
        )
        app = QApplication([])
        w = Window()
        w.switch("canon")
        w.show()
        w.seek(0.2)
        w.toggle()
        w.cast_button.click()
        until(lambda: len(receiver.loads) == 1)
        assert w.output and w.cast_button.text() == "Stop casting"
        assert receiver.loads[0][2] == w.pcm
        assert 0.19 <= receiver.loads[0][1]["current_time"] / w.seconds < 0.25
        w.seek(0.55)
        until(lambda: len(receiver.loads) == 2)
        assert abs(receiver.loads[1][1]["current_time"] / w.seconds - 0.55) < 0.001
        w.toggle()
        until(lambda: receiver.stops == 2)
        assert not w.player and w.output
        w.toggle()
        until(lambda: len(receiver.loads) == 3)
        w.cast_button.click()
        until(lambda: receiver.closed)
        assert not w.player and not w.output and w.cast_button.text() == "Cast"
        w.toggle()
        assert w.player.device
        receiver.socket_client.is_connected = False
        w.cast_button.click()
        until(lambda: warning.called)
        assert not w.output and not w.player
        w.close()
        app.processEvents()
        print(
            "Desktop Cast handoff, stereo sound, seek, pause, disconnect, local playback and lost connection passed"
        )


if __name__ == "__main__":
    main()

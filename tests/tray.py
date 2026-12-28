"""Exercise tray behavior without registering an icon in the user's desktop."""
import os
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication, QSystemTrayIcon
from partita.__main__ import Window
from partita.desktop import Desktop
from .desktop import wait


def main():
    with TemporaryDirectory() as folder, patch.object(Desktop, '_forward_launch', return_value=False):
        os.environ.update(XDG_CONFIG_HOME=folder, SDL_AUDIODRIVER='dummy', QT_QPA_PLATFORM='offscreen')
        app = QApplication([])
        with patch.object(Desktop, '_forward_launch', return_value=True):
            factory = Mock()
            duplicate = Desktop(factory)
            assert not duplicate.start() and duplicate.window is None
            factory.assert_not_called()
        with patch.object(QSystemTrayIcon, 'isSystemTrayAvailable', return_value=False):
            normal = Desktop(Window)
            assert normal.start() and normal.tray is None
            assert normal.window.close() and app.quitOnLastWindowClosed()

        with patch.object(QSystemTrayIcon, 'isSystemTrayAvailable', return_value=True):
            desktop = Desktop(Window)
            assert desktop.start() and desktop.tray.isVisible()
            w = desktop.window
            assert not app.quitOnLastWindowClosed()
            while w.job:
                wait(50)
            w.toggle()
            w.queue = [['minuet',45,2,1,112,0,'Next']]
            player = w.player
            assert player and not w.close()
            wait(350)
            assert not w.isVisible() and w.player is player and w.fraction > 0
            assert w.queue and w.timer.isActive()
            desktop.tray.activated.emit(QSystemTrayIcon.ActivationReason.Trigger)
            assert w.isVisible() and w.stage.position == w.fraction
            w.close()
            actions = {a.text(): a for a in desktop.tray.contextMenu().actions()}
            actions['Show Partita'].trigger()
            assert w.isVisible() and w.player is player
            w.close()
            QTimer.singleShot(0, actions['Quit'].trigger)
            QTimer.singleShot(2500, lambda: app.exit(1))
            assert app.exec() == 0
            assert not desktop.tray.isVisible() and not w.queue
            assert w.player is None and not player.device and not w.timer.isActive()
            print('Tray checks passed')


if __name__ == '__main__':
    main()

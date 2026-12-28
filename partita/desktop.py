"""Desktop integration for the running Partita window."""
from PyQt6.QtCore import QObject, QEvent, Qt, pyqtSlot
from PyQt6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

SERVICE = 'org.longprogramming.Partita'
OBJECT = '/Partita'


class Desktop(QObject):
    def __init__(self, create_window):
        super().__init__()
        self.create_window = create_window
        self.window = None
        self.tray = None
        self.quitting = False

    def start(self):
        """Return False when the launcher has reopened the existing window."""
        if self._forward_launch():
            return False
        # Window construction opens the library, chooses a seed and starts
        # the composer. Only the process that owns the window should do this.
        self.window = self.create_window()
        self.setParent(self.window)
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray = QSystemTrayIcon(self.window.windowIcon(), self)
            self.tray.setToolTip('Partita')
            self.menu = QMenu()
            self.menu.addAction('Show Partita', self.restore)
            self.menu.addSeparator()
            self.menu.addAction('Quit', self.quit)
            self.tray.setContextMenu(self.menu)
            self.tray.activated.connect(self._activated)
            self.tray.show()
            self.window.installEventFilter(self)
            QApplication.setQuitOnLastWindowClosed(False)
        QApplication.instance().aboutToQuit.connect(self.shutdown)
        self.window.show()
        return True

    def _forward_launch(self):
        # Only export the activation slot, never the window's own slots.
        try:
            from PyQt6.QtDBus import QDBusConnection, QDBusMessage
        except ImportError:
            return False
        bus = QDBusConnection.sessionBus()
        if not bus.isConnected() or not bus.registerObject(
                OBJECT, self, QDBusConnection.RegisterOption.ExportAllSlots):
            return False
        if bus.registerService(SERVICE):
            return False
        message = QDBusMessage.createMethodCall(SERVICE, OBJECT, '', 'Show')
        return bus.call(message).type() == QDBusMessage.MessageType.ReplyMessage

    @pyqtSlot(name='Show')
    def restore(self):
        if self.window is None:
            return  # The first launch is still constructing the visible window.
        self.window.setWindowState(self.window.windowState() & ~Qt.WindowState.WindowMinimized)
        self.window.show()
        target = QApplication.activeModalWidget() or self.window
        target.raise_()
        target.activateWindow()

    def _activated(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger,
                      QSystemTrayIcon.ActivationReason.DoubleClick):
            self.restore()

    def eventFilter(self, obj, event):
        if obj is self.window and event.type() == QEvent.Type.Close and not self.quitting:
            if (not QApplication.instance().isSavingSession() and self.tray.isVisible()
                    and QSystemTrayIcon.isSystemTrayAvailable()):
                event.ignore()
                self.window.hide()
                return True
            # Plasma may have gone away since startup. Never strand a hidden app.
            QApplication.setQuitOnLastWindowClosed(True)
        return super().eventFilter(obj, event)

    def quit(self):
        self.quitting = True
        QApplication.quit()

    def shutdown(self):
        self.quitting = True
        if self.tray:
            self.tray.hide()
        self.window.shutdown()

"""Discover receivers only on request. Stop discovery when the picker closes."""

from concurrent.futures import ThreadPoolExecutor
from importlib.util import find_spec
from threading import Event
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QListWidget,
    QMessageBox,
    QVBoxLayout,
)
from .cast import discover


def choose(parent):
    if not find_spec("pychromecast"):
        QMessageBox.information(
            parent,
            "Cast",
            "Install the optional Cast support with ./install-cast in the Partita folder, then reopen Partita.",
        )
        return None
    dialog = QDialog(parent)
    dialog.setWindowTitle("Cast to a device")
    dialog.setMinimumWidth(390)
    layout = QVBoxLayout(dialog)
    message = QLabel()
    layout.addWidget(message)
    items = QListWidget()
    layout.addWidget(items)
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
    scan = buttons.addButton("Search again", QDialogButtonBox.ButtonRole.ActionRole)
    play = buttons.addButton("Cast", QDialogButtonBox.ButtonRole.AcceptRole)
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    items.itemDoubleClicked.connect(dialog.accept)
    layout.addWidget(buttons)
    pool = ThreadPoolExecutor(1)
    cancel = Event()
    timer = QTimer(dialog)
    devices = []

    def start():
        nonlocal task
        items.clear()
        devices.clear()
        play.setEnabled(False)
        scan.setEnabled(False)
        message.setText("Looking for Cast devices on this network…")
        task = pool.submit(discover, cancel)
        timer.start(100)

    def poll():
        if not task.done():
            return
        timer.stop()
        scan.setEnabled(True)
        try:
            devices.extend(task.result())
        except Exception as exc:
            message.setText("Could not search for devices.")
            message.setToolTip(str(exc))
            return
        for device in devices:
            items.addItem(device.friendly_name or device.host)
        if devices:
            message.setText("Choose a device to play the current piece.")
            items.setCurrentRow(0)
            play.setEnabled(True)
        else:
            message.setText(
                "No devices found. Check that both devices share a network."
            )

    task = None
    scan.clicked.connect(start)
    timer.timeout.connect(poll)
    start()
    try:
        if dialog.exec() and items.currentRow() >= 0:
            return devices[items.currentRow()]
    finally:
        timer.stop()
        cancel.set()
        pool.shutdown(wait=False, cancel_futures=True)
        dialog.deleteLater()

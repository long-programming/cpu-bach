"""Local Qt painter and interruptible FFmpeg export."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from PyQt6.QtCore import QThread, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QImage, QPainter, QRadialGradient
from PyQt6.QtWidgets import QDialog, QPushButton, QProgressBar, QVBoxLayout
from . import sound
from .video import Movie, SIZE, FPS, level


def paint(image, commands, clear=False):
    p = QPainter(image)
    try:
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if clear:
            gradient = QRadialGradient(300, 370, 980)
            for at, color in ((0, '#103635'), (.6, '#0a2223'), (1, '#051417')):
                gradient.setColorAt(at, QColor(color))
            p.fillRect(image.rect(), gradient)
        for op in commands:
            if not op[0]:
                _, x, y, w, h, color, radius = op
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor('#'+color))
                p.drawRoundedRect(round(x), round(y), round(w), round(h), radius, radius)
            else:
                _, x, y, value, size, color, style, width, right = op
                font = QFont('serif' if style == 2 else 'sans-serif')
                font.setBold(style == 1)
                font.setPixelSize(size)
                p.setFont(font)
                length = p.fontMetrics().horizontalAdvance(value)
                if length > width:
                    font.setPixelSize(max(15, int(size*width/length)))
                    p.setFont(font)
                p.setPen(QColor('#'+color))
                flags = Qt.AlignmentFlag.AlignVCenter | (
                    Qt.AlignmentFlag.AlignRight if right else Qt.AlignmentFlag.AlignLeft)
                p.drawText(x-width if right else x, y-65, width, 130, flags,
                           p.fontMetrics().elidedText(value, Qt.TextElideMode.ElideRight, width))
    finally:
        p.end()


def export(path, score, title, instrument, bpm, programs, cfg, stop, progress):
    executable = shutil.which('ffmpeg')
    if not executable:
        raise RuntimeError('Install FFmpeg with libx264 and AAC to export MP4 video.')
    movie = Movie(title, score.seed, instrument, bpm, cfg.speed, score.total, score.decisions,
                  [(n.start, n.duration, n.pitch, n.voice) for n in score.notes], score.mode == 'cellular')
    cache = Path(os.environ.get('XDG_CACHE_HOME', Path.home()/'.cache'))/'partita'
    with tempfile.TemporaryDirectory(dir=Path(path).parent) as directory:
        wav = Path(directory)/'audio.wav'
        output = Path(directory)/'movie.mp4'
        sound.encode(wav, 'WAV', sound.blocks(score.messages(), score.total, bpm, programs, cfg, cache, stop))
        level(wav, stop)
        base = QImage(SIZE, SIZE, QImage.Format.Format_RGB32)
        args = [executable, '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgra',
                '-s', f'{SIZE}x{SIZE}', '-r', str(FPS), '-i', '-', '-i', str(wav),
                '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '16', '-pix_fmt', 'yuv420p',
                '-g', '60', '-c:a', 'aac', '-b:a', '256k', '-movflags', '+faststart', str(output)]
        with tempfile.TemporaryFile() as errors, subprocess.Popen(
                args, stdin=subprocess.PIPE, stderr=errors) as encoder:
            try:
                for f in range(movie.frames):
                    if stop():
                        raise InterruptedError
                    layer, changes = movie.frame(f)
                    if layer:
                        paint(base, layer, True)
                    image = base.copy()
                    paint(image, changes)
                    encoder.stdin.write(image.constBits().asstring(image.sizeInBytes()))
                    if not f % 10:
                        progress(100*f//movie.frames)
                encoder.stdin.close()
                if encoder.wait():
                    raise BrokenPipeError
            except BrokenPipeError:
                errors.seek(0)
                raise RuntimeError(errors.read().decode(errors='replace')[-600:] or 'FFmpeg failed')
            finally:
                if encoder.poll() is None:
                    encoder.kill()
        if not stop():
            os.replace(output, path)


class Worker(QThread):
    progress = pyqtSignal(int)
    error = None

    def run(self):
        try:
            export(*self.args, self.isInterruptionRequested, self.progress.emit)
        except InterruptedError:
            pass
        except Exception as exc:
            self.error = str(exc)


def save(parent, *args):
    worker = Worker()
    worker.args = args
    dialog = QDialog(parent)
    dialog.setWindowTitle('Export MP4 video')
    layout = QVBoxLayout(dialog)
    progress = QProgressBar()
    layout.addWidget(progress)
    cancel = QPushButton('Cancel')
    layout.addWidget(cancel)
    cancel.clicked.connect(dialog.reject)
    worker.progress.connect(progress.setValue)
    worker.finished.connect(dialog.accept)
    worker.start()
    if not dialog.exec():
        worker.requestInterruption()
    worker.wait()
    dialog.deleteLater()
    if worker.error:
        raise RuntimeError(worker.error)

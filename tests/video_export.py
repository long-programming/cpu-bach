"""Optional local end-to-end export check. See README for dependencies."""
import json
from pathlib import Path
import subprocess
import tempfile

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication

from partita import music, qtvideo, sound


def main():
    app = QApplication([])
    with tempfile.TemporaryDirectory() as directory:
        target = Path(directory)/'test.mp4'
        target.write_bytes(b'keep')
        for mode, seed, bpm, speed in [('waltz', 42, 78, 85), ('cellular', 51949, 90, 100)]:
            score = music.compose(mode, seed)
            args = (None, str(target), score, music.title(music.MODES[mode][0], score),
                    'Harpsichord', bpm, (6,)*4, sound.Sound(speed=speed))
            if mode == 'waltz':
                QTimer.singleShot(50, lambda: app.activeModalWidget().reject())
                qtvideo.save(*args)
                assert target.read_bytes() == b'keep'
            qtvideo.save(*args)
            streams = json.loads(subprocess.check_output([
                'ffprobe', '-v', 'error', '-show_streams', '-of', 'json', str(target)]))['streams']
            video, audio = streams
            assert video['codec_name'] == 'h264' and video['width'] == video['height'] == 1080
            assert audio['codec_name'] == 'aac' and audio['channels'] == 2
            expected = score.total * 6000 / (music.PPQ * bpm * speed) + 1
            assert all(abs(float(t['duration'])-expected) < 1/30 for t in streams)
            subprocess.run(['ffmpeg', '-v', 'error', '-xerror', '-i', str(target),
                            '-f', 'null', '-'], check=True)
            print(mode, 'passed')


if __name__ == '__main__':
    main()

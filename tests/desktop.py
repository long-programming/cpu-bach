"""Headless desktop smoke test and process CPU sample, using no physical output."""
import os
from tempfile import TemporaryDirectory
import time
import sys

from PyQt6.QtCore import QTimer, QEventLoop
from PyQt6.QtWidgets import QApplication
from partita.__main__ import Window
from partita.options import Mixer


def wait(ms):
    loop = QEventLoop()
    QTimer.singleShot(ms,loop.quit)
    loop.exec()


def measure(stage):
    start = time.monotonic()
    before = time.process_time()
    wait(5000)
    print(f'{stage}  {(time.process_time()-before)*100/(time.monotonic()-start):.3f}% of one CPU')


def main():
    with TemporaryDirectory() as folder:
        os.environ.update(XDG_CONFIG_HOME=folder,SDL_AUDIODRIVER='dummy',QT_QPA_PLATFORM='offscreen')
        app = QApplication([])
        w = Window()
        w.show()
        if w.native or w.disc:
            assert w.original and w.nav['arm'].isChecked()
            for i in range(320):
                if not w.job:
                    break
                wait(100)
            assert not w.job and w.original and len(w.score.notes)==1078
            assert (w.seed.value(), w.form, w.patch, w.bpm.value()) == (42, 2, 1, 100)
            print('C.P.U. Bach startup passed')
            w.switch('fugato')
        else:
            assert not w.original and w.nav['fugato'].isChecked()
        wait(100)
        assert not w.timer.isActive()
        measure('Idle')
        w.toggle()
        assert w.player and any(w.pcm[:1000000])
        measure('Studio playback')
        w.toggle()
        assert 0 < w.fraction < 1 and w.player is None
        for i in range(5):
            w.view.setCurrentIndex(i)
            w.seek(0.25)
            assert not w.grab().isNull()
        w.view.setCurrentIndex(0)
        mixer = Mixer(w,w.selected,w.bank[w.selected])
        mixer.pick.setCurrentIndex(4)
        mixer.reset()
        mixer.reject()
        pieces = [['minuet',45,2,1,112,0,'First'],['waltz',47,2,3,72,1,'Second']]
        w.load_saved(pieces,play=True)
        assert w.queue and w.mode=='minuet'
        w.seek(0.999)
        wait(1500)
        assert w.player and not w.queue and w.mode=='waltz'
        w.stop()
        if '--disc' in sys.argv or '--classic' in sys.argv:
            assert w.native if '--classic' in sys.argv else w.disc
            w.assign(w.seed,43)  # The startup fugue may already be cached.
            w.switch('arm')
            assert w.job
            w.switch('trio')
            assert not w.job
            w.load_saved([['arm',42,2,1,100,0,'Fugue',None]],play=True)
            for i in range(320):
                if not w.job:
                    break
                wait(100)
            assert w.player and len(w.score.notes)==1078
            measure('Classic score playback' if w.native else '3DO score playback')
            w.stop()
            w.use_preset()
            assert w.home is not None
            for i in range(320):
                if not w.job:
                    break
                wait(100)
            assert w.original and not w.job
        w.close()
        app.processEvents()
        print('Desktop checks passed')


if __name__ == '__main__':
    main()

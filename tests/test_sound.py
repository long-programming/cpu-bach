from array import array
from math import log2
from pathlib import Path
import tempfile
import unittest

from partita import midi, music, sound
from research.score import opening_bpm


class SoundTests(unittest.TestCase):
    def test_tuning(self):
        for which in range(3):
            freq = sound.cents(which, 415)
            self.assertAlmostEqual(freq[69], 6900 + 1200 * log2(415 / 440))
            for k in range(116):
                self.assertAlmostEqual(freq[k + 12] - freq[k], 1200)
        meantone = sound.cents(2, 440)
        self.assertAlmostEqual(meantone[64] - meantone[60], 1200 * log2(5 / 4))
        well = sound.cents(1, 440)
        self.assertAlmostEqual(well[64] - well[57], 1200 * log2(3 / 2))
        self.assertLess(well[67] - well[60], 700)

    def test_tempo(self):
        for pulse, width, bpm in [(7, 4, 129), (44, 4, 100), (59, 3, 100), (90, 4, 50)]:
            self.assertEqual(opening_bpm(pulse, width), bpm)

    def test_midi_readback(self):
        for mode in music.MODES:
            s = music.compose(mode, 42)
            self.assertEqual(
                s.messages(), list(midi.events(midi.encode(s, 100, (19,) * 4)))
            )

    def test_renderer(self):
        with tempfile.TemporaryDirectory() as tmp:

            def pcm(**options):
                events = [(0, 1, 0, 69, 96), (22, 0, 0, 69, 0)]
                cfg = sound.Sound(room=0, **options)
                self.assertEqual(sound.Sound.decode(cfg.encode()), cfg)
                return b"".join(
                    sound.blocks(events, 24, 60, (19,) * 4, cfg, tmp, tail=False)
                )

            data = pcm()
            self.assertEqual(len(data), 44100 * 4)
            self.assertEqual(len(pcm(speed=50)), 2 * len(data))
            self.assertGreater(max(array("h", data)), 50)
            self.assertLess(max(array("h", pcm(levels=(0, 100, 100, 100)))), 3)
            left = array("h", pcm(pan=(-100, 0, 0, 0)))
            self.assertGreater(max(left[::2]), 5 * max(left[1::2]))
            for kind, header in [
                ("WAV", b"RIFF"),
                ("FLAC", b"fLaC"),
                ("MP3", bytes([255])),
            ]:
                file = Path(tmp) / kind
                sound.encode(file, kind, [data])
                self.assertTrue(file.read_bytes().startswith(header))

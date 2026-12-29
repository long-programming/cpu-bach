import json
import unittest
from math import ceil
from partita import music, concert, video
from partita.sound import Sound


class VideoTest(unittest.TestCase):
    def compare(self, score, mode, name, bpm):
        title = music.title(name, score)
        notes = [[n.start, n.duration, n.pitch, n.voice] for n in score.notes]
        data = dict(request=[mode, score.seed], title=title, inst=1, total=score.total,
                    bars=score.decisions, notes=notes)
        mobile = video.phone(json.dumps(data), bpm, Sound(speed=85).encode())
        desktop = video.Movie(title, score.seed, 'Harpsichord', bpm, 85,
                              score.total, score.decisions, notes, score.mode == 'cellular')
        self.assertEqual(mobile.frames, ceil(30*score.total*6000/(24*bpm*85))+30)
        self.assertEqual(mobile.bar, score.bar)
        for f in (0, 17, mobile.frames//2, mobile.frames-1):
            self.assertEqual(json.loads(mobile.commands(f)), list(desktop.frame(f)))
        self.assertEqual(mobile.previous, len(score.decisions)-1)

    def test_catalogue(self):
        for i, name in enumerate(concert.FORMS):
            self.compare(concert.arrange(51949, i), 0, name, concert.TEMPOS[i])
        for mode, key in enumerate((*music.HISTORICAL, *music.SYSTEMS), 2):
            self.compare(music.compose(key, 51949), mode, music.MODES[key][0], 90)

    def test_reference(self):
        s = music.compose('cellular', 51949)
        m = video.Movie('Cellular automata · F minor', 51949, 'Harpsichord', 90, 100,
                        s.total, s.decisions, [(n.start,n.duration,n.pitch,n.voice) for n in s.notes], True)
        self.assertEqual(m.frames, 2590)
        self.assertEqual(m.grid[0], {0,2,3,4,7,10,11,14,15})
        self.assertEqual(len(m.grid[1]), 9)
        self.assertFalse(m.grid[-1])
        for i in range(32):
            self.assertIsNotNone(m.frame(i*80)[0])
            self.assertIsNone(m.frame(i*80+79)[0])
            self.assertEqual(m.previous, i)

    def test_classic_snapshot_and_sustain(self):
        data = dict(request=[1, 42], title='Prelude in F major', inst=3, total=480,
                    bars=['F']*5, notes=[[380, 20, 62, 7]])
        m = video.phone(json.dumps(data), 120, '{}')
        self.assertEqual([len(p) for p in m.pages], [1,1])
        self.assertEqual(m.pages[1][0][2], 60)
        self.assertEqual(m.pages[1][0][4], 40)
        self.assertEqual(m.frame(240)[1][-2][5], video.WHITE)

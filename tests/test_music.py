import unittest
from struct import unpack

from partita import concert, midi, music, planner
from research.harmony import chord_role, vertical, next_harmony, contour, diatonic


class Scores(unittest.TestCase):
    def valid(self, score):
        self.assertTrue(score.notes)
        self.assertEqual(score.notes, sorted(score.notes))
        self.assertEqual(len(score.messages()), 2*len(score.notes))
        for n in score.notes:
            self.assertTrue(0 <= n.voice < 8 and 0 < n.velocity <= 127 and 0 <= n.pitch <= 127)
            self.assertTrue(n.start >= 0 and n.duration > 0 and n.start+n.duration <= score.total)
        encoded = midi.encode(score, 100, (6,)*4)
        self.assertEqual(unpack('>4sIHHH4sI', encoded[:22]),
                         (b'MThd',6,0,1,music.PPQ,b'MTrk',len(encoded)-22))
        self.assertTrue(encoded.endswith(b'\xff\x2f\x00'))

    def test_forms(self):
        self.assertEqual(len(concert.FORMS),16)
        for form in range(16):
            for seed in (0,1,42,65535):
                score = concert.arrange(seed,form)
                self.valid(score)
                self.assertEqual(score, concert.arrange(seed, form))

    def test_games(self):
        for mode, count, length in [('einfall',54,12), ('minuet',96,32),
                                    ('trio',96,32), ('waltz',187,24)]:
            d = music.library(mode)
            self.assertEqual(len(d['bars']),count)
            for seed in range(32):
                score = music.compose(mode,seed)
                self.valid(score)
                self.assertEqual(score,music.compose(mode,seed))
                self.assertEqual(len(score.decisions),length)
                if mode == 'einfall':
                    self.assertEqual(score.decisions[:6],score.decisions[6:])
                else:
                    self.assertEqual(score.decisions[:7],score.decisions[8:15])
                    if mode == 'waltz':
                        self.assertEqual(score.decisions[7][:-1],score.decisions[15][:-1])
                        self.assertTrue(score.decisions[15].endswith('b'))
                    else:
                        self.assertEqual(score.decisions[16:24],score.decisions[24:])

    def test_every_fragment(self):
        for mode in list(music.MODES)[1:]:
            data = music.library(mode)
            ticks = music.compose(mode,42).bar
            for fragment in data['bars']:
                for line in fragment:
                    for start, size, pitch in line:
                        self.assertTrue(0 <= start < start+size <= ticks and 0 < pitch < 128)

    def test_presets(self):
        for preset in concert.defaults():
            for i in range(48):
                form, inst, key = concert.concert_choice(42+i, preset,index=i)
                self.assertGreater(preset[0][form],0)
                self.assertGreater(preset[form+1][inst],0)
                self.assertEqual(bool(key & 32),bool(i & 2))
                self.assertLess(key & 15,12)
        self.assertRaises(ValueError,concert.pick,planner.Stream(12),[0]*12)

    def test_route(self):
        p = planner.plan(42)
        self.assertEqual(p.keys,(7,43,2,7))
        self.assertEqual((p.width,p.length,p.mask,p.state,p.draws),(4,8,255,3946152089,283))
        for seed in range(256):
            plan = planner.plan(seed)
            self.assertEqual(plan.keys[0],plan.keys[-1])
            self.assertEqual(len(plan.rows),8)
            self.assertEqual(len(plan.values),32)
            self.assertEqual([r[0] for r in plan.rows[:4]],[r[0] for r in plan.rows[4:]])

    def test_diatonic_steps(self):
        self.assertEqual([diatonic(61,s,0) for s in (-1,0,1)],[59,61,62])
        self.assertEqual([diatonic(60,6,32,m) for m in range(3)],[71,71,70])

    def test_grouped_contour(self):
        entries = [(0,t,0) for t in range(4)]
        self.assertEqual(contour([[60,62,64,65]],entries,0,False),8)
        self.assertEqual(contour([[65,64,62,60]],entries,0,True),0)
        self.assertEqual(contour([[60]*4],entries,0,False),-18)

    def test_harmony(self):
        self.assertEqual([chord_role(x, 64) for x in [60,64,67,70,71]],[1,2,3,4,0])
        self.assertEqual(vertical(60, [48,53,54,57]), ((1,6,4),0))
        self.assertEqual(next_harmony(0,0,0,0,0,1,0,0,0,0),-9999)


if __name__ == '__main__':
    unittest.main()

import json
import struct
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch

from partita.planner import Stream
from research import now_playing, verify_opera
from research.performance import fingerprint, opening, start_player


class PerformanceTest(unittest.TestCase):
    def test_full_emulator_openings(self):
        path = Path(__file__).resolve().parents[1] / "research/opera-openings.json"
        for case in json.loads(path.read_text()):
            with self.subTest(seed=case["seed"]):
                rng = Stream(case["before_player"])
                flags, choice = start_player(rng)
                self.assertEqual(rng.draws, 17)
                self.assertEqual("".join(map(str, flags)), case["flags"])
                self.assertEqual(choice, case["choice"])
                r = opening(case["seed"], case["home"])
                self.assertEqual(r.part.width, case["width"])
                self.assertEqual(r.part.offset + r.part.span, case["units"])
                self.assertEqual(fingerprint(r.opening), case["sha256"])
                other = opening(case["seed"], case["home"], playback=False)
                self.assertNotEqual(fingerprint(other.opening), case["sha256"])

    def test_episode_in_opera(self):
        path = Path(__file__).resolve().parents[1] / "research/opera-openings.json"
        for case in json.loads(path.read_text()):
            with self.subTest(seed=case["seed"]):
                r = opening(case["seed"], case["home"], development=True)
                episode = case["development"]
                self.assertEqual(r.route, episode["route"])
                self.assertEqual(r.part.offset + r.part.span, episode["units"])
                self.assertEqual(fingerprint([row[:-1] for row in r.opening]), episode["sha256"])
                boundary = [row[-1] for row in r.opening]
                if case["seed"] == 14351:
                    # Opera had already entered the next phrase at this cursor.
                    self.assertEqual(boundary, [0, 43, 0, 36])
                    self.assertEqual(episode["boundary"], [48, 43, 0, 36])
                else:
                    self.assertEqual(boundary, episode["boundary"])

    def test_episode_checker_only_separates_the_shared_tick(self):
        seed = 14351
        model = opening(seed, 0, development=True)
        base = 0x80000
        ram = bytearray(base + 0x60000)
        for record in (0x548AC, 0x54890):
            struct.pack_into("<7i", ram, base + record, seed, 7, 0, 10, 0, 0, 7)
        struct.pack_into("<i", ram, base + 0x5247C, model.part.width)
        struct.pack_into("<i", ram, base + 0x52E08, 54)
        for voice, row in enumerate(model.opening):
            for tick, note in enumerate(row):
                ram[base + ((0x5C2BC + voice * 1840 + tick) ^ 3)] = note & 255
        with (
            patch.object(now_playing, "ENTRY", now_playing.hashlib.sha256(bytes(32)).hexdigest()),
            patch.object(verify_opera, "opening", return_value=model),
        ):
            self.assertTrue(verify_opera.compare(ram, development=True)["boundary_matches"])
            ram[base + ((0x5C2BC + 216) ^ 3)] = 48
            self.assertFalse(verify_opera.compare(ram, development=True)["boundary_matches"])
            ram[base + ((0x5C2BC + 215) ^ 3)] ^= 1
            with self.assertRaisesRegex(ValueError, "Pitch grid differs"):
                verify_opera.compare(ram, development=True)

    def test_playback_boundary_cases(self):
        # A gap permits an octave change at the first shared note.
        self.assertEqual(opening(598).part.rng.state, 725038736)
        # The first bass window failed. The next trial restores the tie.
        r = opening(1693)
        self.assertFalse(r.filled)
        self.assertEqual(r.masks[3][0], 1 << r.part.width)
        self.assertEqual(r.part.grid[3][:3], [7, -1, 0])
        self.assertEqual(r.part.rng.state, 2481479023)

    @staticmethod
    def state(cursor):
        def section(label, payload):
            return label + struct.pack("<I", len(payload)) + payload

        base = 0x80000
        ram = bytearray(base + 0x57318)
        struct.pack_into("<i", ram, base + 0x57314, cursor)
        struct.pack_into("<7i", ram, base + 0x54890, 26209, 11, 2, 8, 0, 2, 11)
        struct.pack_into("<7i", ram, base + 0x548AC, 41979, 5, 0, 3, 4, 0, 5)
        opera = section(b"3DO\x00", bytes(8)) + section(b"MEM2", bytes(5) + ram)
        return now_playing.STATE + section(b"MEM ", opera)

    def test_compressed_state_with_two_distinct_records(self):
        data = self.state(260)
        block = 131072
        buf = now_playing.RZIP + struct.pack("<IQ", block, len(data))
        for i in range(0, len(data), block):
            chunk = zlib.compress(data[i : i + block])
            buf += struct.pack("<I", len(chunk)) + chunk
        with patch.object(now_playing, "ENTRY", now_playing.hashlib.sha256(bytes(32)).hexdigest()):
            a, b = now_playing.identify(buf)
            self.assertEqual(a.seed, 41979)
            self.assertEqual(b.seed, 26209)
            self.assertIn("Allemande", str(b))
            self.assertEqual(now_playing.identify(data), (a, b))
            self.assertIsNone(now_playing.identify(self.state(-1))[0])
        with self.assertRaises(ValueError):
            now_playing.identify(buf[:-2])

    def test_unrecognized_states(self):
        for data in (self.state(0), b"not a state", now_playing.RZIP + b"x" * 15):
            with self.assertRaises(ValueError):
                now_playing.identify(data)

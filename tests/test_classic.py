"""The optional private Classic build needs neither a disc nor an ARM emulator."""

import ctypes as ct
import unittest
from concurrent.futures import ThreadPoolExecutor
from itertools import count

from partita import classic


@unittest.skipUnless(
    classic.LIBRARY.is_file(), "Build Classic with python3 native/build.py"
)
class ClassicTests(unittest.TestCase):
    def test_bounds(self):
        for args in [(-1, 0), (65536, 0), (1, -1), (1, 16), (1, 2, 12), (1, 2, 44)]:
            with self.assertRaises(ValueError):
                classic.workspace(classic.LIBRARY, *args)

    def test_worker_controls(self):
        with self.assertRaises(TimeoutError):
            classic.workspace(classic.LIBRARY, 42, 2, timeout=0)
        polls = count()
        with self.assertRaises(InterruptedError):
            classic.workspace(classic.LIBRARY, 42, 2, cancelled=lambda: next(polls) > 0)
        lib = classic.library_at(classic.LIBRARY)
        ram = (ct.c_ubyte * classic.SIZE)()
        stop = ct.c_uint32()
        lib.partita_cancel(ct.byref(stop))
        self.assertEqual(
            lib.partita_compose(ram, classic.SIZE, 42, 2, -1, ct.byref(stop)), 20
        )
        self.assertEqual(lib.partita_compose(ram, 1, 42, 2, -1, ct.byref(stop)), 11)
        self.assertEqual(len(classic.generate(42, 2)["score"]["notes"]), 1078)

    def test_independent_concurrent_movements(self):
        inputs = [(42, 0, 7), (17, 2, 34), (65535, 10, None)]
        expected = [classic.generate(*args) for args in inputs]
        with ThreadPoolExecutor(3) as pool:
            actual = list(pool.map(lambda args: classic.generate(*args), inputs))
        self.assertEqual(expected, actual)
        self.assertEqual([m["key"] for m in actual[0]["trace"]], [7, 7])
        self.assertEqual(actual[1]["trace"][0]["key"], 34)

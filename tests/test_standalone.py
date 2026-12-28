"""Disc-free checks for reconstruction and its recorded ARM comparisons."""

import json
import subprocess
import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from research.standalone import BASE_SHA256, HERE


def evidence(name):
    return json.loads((HERE / (name + ".json")).read_text())


class StandaloneTests(unittest.TestCase):
    def test_recorded_results(self):
        normal = evidence("standalone-arm")
        replacement = evidence("standalone-substitution")
        trace = evidence("standalone-access")
        self.assertEqual(BASE_SHA256, evidence("clean-arm")["source_sha256"])
        self.assertEqual(
            normal["executable_sha256"], evidence("clean-calls")["executable_sha256"]
        )
        self.assertEqual(normal["source_sha256"], trace["source_sha256"])
        self.assertNotEqual(normal.pop("comparison"), replacement.pop("comparison"))
        self.assertEqual(normal, replacement)
        self.assertEqual(normal["arm"]["movements"], 408)
        self.assertEqual(normal["arm"]["comparisons"], 384)
        self.assertEqual(len(set(normal["arm"]["seeds"])), 24)
        self.assertEqual(normal["workspace_bytes"], 0x73000 - 0x522F8)
        self.assertEqual(trace["grid_digest"], evidence("validation")["grid_digest"])
        self.assertEqual(trace["movements"], 2176)
        self.assertEqual(trace["omitted_bytes_accessed"], 0)
        self.assertEqual(
            trace["accessed_bytes"],
            trace["read_before_written"] + trace["only_written_first"],
        )

    def test_tables_without_disc_or_composer(self):
        runtime = (HERE / "clean_runtime.h").read_text()
        definitions = """#define WIDTH 0x5247c
#define GROUP 0x524b0
#define DEGREE_TABLE 0x524d4
#define METER_MASK 0x52e24
#define PLAYER_POSITION 0x57314
#define RANDOM_STATE 0x57ae0
#define FORM_TYPE 0x52474
#define PERIOD 0x52480
#define PREFERENCES 0x54584
#define PHASE_WEIGHTS 0x57760
"""
        program = (
            runtime
            + definitions
            + (HERE / "initial_state.h").read_text()
            + """
int main(void) {
    initialize_composition_defaults();
    return fwrite(mem+0x522f8,1,0x9ec4,stdout)!=0x9ec4;
}
"""
        )
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / "boot.c").write_text(program)
            subprocess.run(
                ["cc", "-std=c11", "boot.c", "-o", "boot"], cwd=tmp, check=True
            )
            data = subprocess.check_output([path / "boot"], cwd=tmp)
        normal = evidence("standalone-arm")
        self.assertEqual(sha256(data).hexdigest(), normal["startup_digest"])
        self.assertEqual(len(data), 40644)
        self.assertEqual(sum(map(bool, data)), 745)

        def word(a):
            i = a - 0x522F8
            return int.from_bytes(data[i : i + 4], "big", signed=True)

        for mode, expected in enumerate([0x9AD, 0xAAD, 0x5AD, 0xAB5]):
            self.assertEqual(word(0x55730 + 4 * mode), expected)
        for mode in range(2):
            base = 0x53554 + 680 * mode
            sources = {word(base + 40 * i) for i in range(17)}
            self.assertEqual(len(sources), 17)
            for row in range(17):
                choices = [word(base + 40 * row + 8 + 4 * i) for i in range(8)]
                stop = choices.index(-1)
                self.assertGreater(stop, 0)
                self.assertTrue(set(choices[:stop]) <= sources)
                self.assertFalse(any(choices[stop + 1 :]))
        self.assertEqual(
            [word(0x53074 + 4 * i) for i in range(12)],
            [0, -5, 2, -3, 4, -1, 6, 1, -4, 3, -2, 5],
        )

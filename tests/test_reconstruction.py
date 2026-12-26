"""Public checks on the reconstruction method, inventory and result files."""

import json
import re
import unittest
from pathlib import Path

from research.reconstruct import (
    catalog,
    invert,
    remove_dead_comparisons,
    simplify,
    structure,
)

HERE = Path(__file__).resolve().parents[1] / "research"


def read(name):
    return json.loads((HERE / name).read_text())


class ReconstructionTests(unittest.TestCase):
    def test_catalog_covers_original_graph(self):
        addresses = {
            key[-5:] for key in read("native-coverage.json")["movement_counts"]
        }
        self.assertEqual(set(catalog()), addresses)
        manual = re.findall(
            r"static void f_(\w+)\(void\)", (HERE / "engine_primitives.h").read_text()
        )
        self.assertEqual(len(set(manual)), 39)
        self.assertTrue(set(manual) <= addresses)

    def test_direct_results(self):
        evidence = read("engine-calls.json")
        calls = evidence["calls"]
        self.assertEqual(set(calls), set(catalog()))
        self.assertEqual(evidence["passed"], len(calls))
        self.assertFalse(any("errors" in row for row in calls.values()))
        rare = {
            key[-5:]
            for key, n in read("native-coverage.json")["movement_counts"].items()
            if not n
        }
        self.assertEqual(
            {key for key, row in calls.items() if row["origin"] == "synthetic"}, rare
        )
        self.assertEqual(
            evidence["helper_digest"], read("native-helpers.json")["sha256"]
        )

    def test_second_pass(self):
        first = read("engine-calls.json")
        again = read("engine-repeat.json")
        self.assertEqual(first["source_sha256"], again["source_sha256"])
        self.assertEqual(again["passed"], 167)
        self.assertEqual(set(first["calls"]), set(again["calls"]))
        self.assertFalse(any("errors" in row for row in again["calls"].values()))
        inputs = {
            (pc, result["input_sha256"])
            for run in (first, again)
            for pc, result in run["calls"].items()
        }
        self.assertEqual(len(inputs), 308)

    def test_common_source_and_full_results(self):
        corpus = read("engine-corpus.json")
        arm = read("engine-arm.json")
        for report in (arm, corpus):
            self.assertEqual(
                report["source_sha256"], read("engine-calls.json")["source_sha256"]
            )
            self.assertEqual(report["differences"], [])
        self.assertEqual(corpus["grid_digest"], read("validation.json")["grid_digest"])
        self.assertEqual((corpus["movements"], arm["movements"]), (2176, 85))
        self.assertEqual(arm["bytes_per_movement"], 0x73000 - 0x522F8)

    def test_guard_preserves_else(self):
        text = "\n".join(
            structure(
                [
                    "if (r0 < r1) goto L_b;",
                    "r2 = 1u;",
                    "goto L_c;",
                    "L_b:",
                    "r2 = 2u;",
                    "L_c:",
                    "return;",
                ]
            )
        )
        self.assertIn("if (r0 >= r1)", text)
        self.assertIn("} else {", text)
        self.assertNotIn("goto", text)
        for op in ("==", "!=", ">=", "<=", ">", "<"):
            case = f"r0 {op} r1"
            self.assertEqual(invert(invert(case)), case)

    def test_flags_can_reach_another_block(self):
        code = [
            "lhs = r0; rhs = 1u;",
            "if (lhs == rhs) goto L_a;",
            "r0 = 0u;",
            "L_a:",
            "if (lhs != rhs) goto L_b;",
            "L_b:",
            "return;",
        ]
        self.assertIn(code[0], remove_dead_comparisons(simplify(code)))

    def test_adjacent_register_folding_stops_at_label(self):
        self.assertEqual(
            simplify(["r0 = WIDTH;", "r0 = load(r0 + 0u);"]), ["r0 = load(WIDTH);"]
        )
        self.assertEqual(len(simplify(["r0 = WIDTH;", "L_x:", "r0 = load(r0);"])), 3)

    def test_increment_after_loop_body(self):
        source = [
            "L_head:",
            "if (r0 < r1) goto L_body;",
            "goto L_end;",
            "L_step:",
            "r0 = r0 + 1u;",
            "goto L_head;",
            "L_body:",
            "store(r0, r1);",
            "goto L_step;",
            "L_end:",
            "return;",
        ]
        text = "\n".join(structure(source))
        self.assertIn("for (; r0 < r1; r0 = r0 + 1u)", text)
        self.assertNotIn("goto", text)

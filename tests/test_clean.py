"""Test control flow and validate all published fingerprints without a disc."""

import copy
import json
import re
import unittest

from research.clean_c import ARG, NAME, layout
from research.clean_flow import combine, neg, structure
from research.clean_guide import validate
from research.clean_ir import HERE, Block


class FlowTests(unittest.TestCase):
    def test_short_circuit_truth_tables(self):
        for parent in (0, 1):
            for child in (0, 1):
                g = {
                    0: Block([], "x == 1", [1, 2] if parent == 0 else [2, 1]),
                    1: Block([], "y == 1", [3, 2] if child == 0 else [2, 3]),
                    2: Block(["return 0;"]),
                    3: Block(["return 1;"]),
                }
                combine(g, 0)
                self.assertEqual(set(g), {0, 2, 3})
                for x in (0, 1):
                    for y in (0, 1):
                        expected = x != parent and y != child
                        _left, op, right = re.fullmatch(
                            r"(x == 1) (&&|\|\|) (y [!=]= 1)", g[0].test
                        ).groups()
                        first = x == 1
                        second = y == 1 if right == "y == 1" else y != 1
                        choice = (first and second) if op == "&&" else (first or second)
                        actual = g[0].edges[0 if choice else 1] == 3
                        self.assertEqual(actual, expected)
                        self.assertEqual(g[0].edges, [3, 2] if parent == 0 else [2, 3])
                        self.assertEqual(
                            g[0].test,
                            "x == 1"
                            + (" && " if parent == 0 else " || ")
                            + ("y == 1" if child == parent else "y != 1"),
                        )

    def test_negation_and_effects(self):
        self.assertEqual(neg("x > 5 || y != 9"), "x <= 5 && y == 9")
        g = {
            0: Block([], "x", [1, 2]),
            1: Block(["draw();"], "y", [2, 3]),
            2: Block(),
            3: Block(),
        }
        combine(g, 0)
        self.assertIn(1, g)
        self.assertIn("draw();", "\n".join(structure(g, 0, [])))

    def test_loop(self):
        g = {
            0: Block([], "i < length", [1, 2]),
            1: Block(["i++;"], "", [0]),
            2: Block(["return i;"]),
        }
        self.assertEqual(
            structure(g, 0, []), ["while (i < length) {", "    i++;", "}", "return i;"]
        )

    def test_scopes(self):
        body = [
            "if (ok) {",
            "    key = 1;",
            "} else {",
            "    key = 2;",
            "}",
            "return key;",
        ]
        self.assertEqual(layout(body, ["key"], [])[0], "u32 key;")


class EvidenceTests(unittest.TestCase):
    def test_inventory(self):
        self.assertEqual(set(ARG), set(NAME))
        for params in ARG.values():
            self.assertEqual(len(set(params.values())), len(params))
            for arg in params.values():
                self.assertRegex(arg, r"^[a-z]\w*$")
        self.assertEqual(ARG[0x375A8][16], "initialVote")

    def test_evidence(self):
        reports = [
            json.loads((HERE / f"clean-{name}.json").read_text())
            for name in ("calls", "corpus", "arm")
        ]
        calls, corpus, arm = reports
        digest = calls["source_sha256"]
        validate(reports, digest)
        self.assertEqual(calls["distinct_inputs"], 308)
        self.assertEqual(calls["workspace_bytes"], arm["bytes_per_movement"])
        self.assertEqual(arm["bytes_per_movement"], 0x73000 - 0x522F8)
        self.assertTrue(
            {5, 8, 12, 16, 41, 73, 76, 78, 83, 87, 93, 115, 118} <= set(arm["seeds"])
        )
        previous = json.loads((HERE / "engine-corpus.json").read_text())
        self.assertEqual(corpus["state_digest"], previous["state_digest"])
        rare = {
            k[-5:]
            for k, count in json.loads((HERE / "native-coverage.json").read_text())[
                "movement_counts"
            ].items()
            if not count
        }
        for rows in calls["passes"].values():
            self.assertEqual(
                {k for k, r in rows.items() if r["origin"] == "synthetic"}, rare
            )
            for row in rows.values():
                for name in ("input", "actual", "reference"):
                    self.assertRegex(row[name], r"^[a-f0-9]{64}$")
        bad = copy.deepcopy(reports)
        bad[0]["passes"]["42"]["375a8"]["actual"] = "0" * 64
        with self.assertRaises(ValueError):
            validate(bad, digest)
        with self.assertRaises(ValueError):
            validate(reports, "another build")

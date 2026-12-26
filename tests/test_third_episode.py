import json
import unittest
from pathlib import Path

from research.development_sweep import generate
from research.performance import compose_through, fingerprint


class ThirdEpisodeTest(unittest.TestCase):
    def test_longer_subject_keeps_the_previous_score(self):
        run = compose_through(42, None, "third_episode", playback=False)
        self.assertEqual(run.last.opening, run.stages["closing_exchange"].opening)
        self.assertEqual(run.before, run.subject.rng.state)
        # First 569 ticks of lanes 0–3 from the completed seed 42 reference.
        self.assertEqual(
            fingerprint(run.last.opening),
            "cc517dd410d628284afb90f0b25c80c67575d7376d17e67803c626a16ce58824",
        )
        self.assertEqual(sum(x > 0 for row in run.last.opening for x in row), 797)

    def test_episode_routes(self):
        for seed, route, span, count, state in (
            (3, "exchange", 10, 9, 2511625183),
            (11, "chain + compressed", 16, 9, 2318371494),
            (229, "free", 6, 7, 634949204),
            (2516, "relay", 6, 19, 3190266584),
        ):
            with self.subTest(seed=seed):
                r = generate(seed, third_episode=True)
                self.assertEqual(
                    (r["route"], r["span"], len(r["trials"]), r["state"]),
                    (route, span, count, state),
                )

    def test_live_strings_at_unit_120(self):
        path = Path(__file__).resolve().parents[1] / "research" / "opera-third-episodes.json"
        (case,) = json.loads(path.read_text())
        run = compose_through(
            case["seed"], case["home"], "third_episode",
            playback=True, instrument=case["instrument"],
        )
        self.assertEqual(fingerprint(run.last.opening), case["sha256"])
        self.assertEqual([row[-1] for row in run.last.opening], case["boundary"])
        for _ in range(case["later_draws"]):
            run.subject.rng.draw(2)
        self.assertEqual(run.subject.rng.state, case["frame_state"])

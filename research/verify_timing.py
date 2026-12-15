"""Compare simulated playback positions with the ARM worker and Opera samples.

The late-path numbers are examples that reproduce the observed result.
A frame taken after the search does not identify the precise stopping path.
"""

import json
from pathlib import Path

from .performance import fingerprint
from .verify_development import verify


def check(case):
    checkpoint = case["connection"]
    late = checkpoint["example_late_at"]
    args = dict(home=case["home"], playback=True, connection=True)
    observation = {}
    result = verify(case["seed"], late_at=late, observation=observation, **args)
    if not observation["prior_unchanged"] or observation["next_boundary"] != checkpoint["boundary"]:
        raise AssertionError("The following ARM entry does not explain the observed boundary")
    rows = result["opening"]
    if (result["route"], result["start"] + result["span"]) != (
        checkpoint["route"],
        checkpoint["units"],
    ):
        raise AssertionError("Unexpected connection")
    if fingerprint([row[:-1] for row in rows]) != checkpoint["sha256"]:
        raise AssertionError("Completed ticks differ from Opera")
    if late is not None:
        if not observation["stopped"]:
            raise AssertionError("The worker did not stop early")
        unlimited = {}
        full = verify(case["seed"], observation=unlimited, **args)
        observation["unlimited_paths"] = unlimited["paths"]
        if full["opening"] == rows:
            raise AssertionError("The playback condition did not distinguish these scores")
    entry = verify(case["seed"], home=case["home"], playback=True, middle=True, late_at=late)
    if (
        entry["start"] != checkpoint["units"]
        or entry["start"] + entry["span"] != case["middle"]["units"]
    ):
        raise AssertionError("Unexpected middle entry")
    if fingerprint([row[:-1] for row in entry["opening"]]) != case["middle"]["sha256"]:
        raise AssertionError("Middle entry differs from Opera")
    if "continuation" in case:
        point = case["continuation"]
        after = verify(
            case["seed"],
            home=case["home"],
            playback=True,
            continuation=True,
            late_at=late,
            episode_late_at=point["example_late_at"],
        )
        lanes = after["opening"]
        if (
            after["start"] != case["middle"]["units"]
            or after["start"] + after["span"] != point["units"]
            or after["route"] != point["route"]
            or fingerprint([r[:-1] for r in lanes]) != point["sha256"]
            or [r[-1] for r in lanes] != point["boundary"]
        ):
            raise AssertionError("Following episode differs from Opera")
        observation["continuation_scores"] = after["scores"]
        if "cadence" in case:
            cadence = case["cadence"]
            close = verify(
                case["seed"],
                home=case["home"],
                playback=True,
                cadence=True,
                late_at=late,
                episode_late_at=point["example_late_at"],
            )
            rows = close["opening"]
            if (
                close["start"] != point["units"]
                or close["start"] + close["span"] != cadence["units"]
                or close["route"] != cadence["route"]
                or fingerprint([r[:-1] for r in rows]) != cadence["sha256"]
                or [r[-1] for r in rows] != cadence["boundary"]
            ):
                raise AssertionError("Cadence differs from Opera")
            observation["cadence"] = close["route"]
        if point["example_late_at"]:
            full = verify(
                case["seed"], home=case["home"], playback=True, continuation=True, late_at=late
            )
            if full["opening"] == lanes:
                raise AssertionError("The second cutoff did not change the episode")
            observation["full_continuation_scores"] = full["scores"]
    return dict(
        middle_entry_ticks_match=True,
        seed=case["seed"],
        example_late_at=late,
        scores=result["scores"],
        completed_ticks_match=True,
        shared_tick=[r[-1] for r in rows],
        opera_shared_tick=checkpoint["boundary"],
        **observation,
    )


if __name__ == "__main__":
    cases = json.loads(Path(__file__).with_name("opera-openings.json").read_text())
    print(json.dumps([check(case) for case in cases], indent=2))

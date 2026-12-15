"""Check the native worker against the ordered reference grid digest."""

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path

from .native import produce


def run(pair):
    seed, form = pair
    try:
        doc = produce(seed, form)
        return len(doc["score"]["notes"]), [m["grid_sha256"] for m in doc["trace"]]
    except Exception as exc:
        raise RuntimeError(f"Seed {seed}, form {form}") from exc


def sweep(jobs):
    expected = json.loads(Path(__file__).with_name("validation.json").read_text())
    pairs = [(s, f) for s in expected["seeds"] for f in expected["forms"]]
    digest = sha256()
    attacks = movements = 0
    with ProcessPoolExecutor(jobs) as pool:
        for i, ((seed, form), (count, hashes)) in enumerate(zip(pairs, pool.map(run, pairs)), 1):
            digest.update(f"{seed} {form} {' '.join(hashes)}\n".encode("ascii"))
            attacks += count
            movements += len(hashes)
            if i % 128 == 0:
                print(i, "computed", file=sys.stderr, flush=True)
    report = dict(
        comparisons=len(pairs), attacks=attacks, movements=movements, grid_digest=digest.hexdigest()
    )
    for k, v in report.items():
        ref = expected.get(k, expected["totals"].get(k))
        if v != ref:
            raise AssertionError((k, v, ref))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=1)
    args = parser.parse_args()
    print(json.dumps(sweep(args.jobs), indent=2, sort_keys=True))

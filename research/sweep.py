"""Repeat the guarded substitution experiment over every form and a seed set.

Workers open the user's local image once. Only counters and a digest over
the ordered (seed, form, grid hashes) records are included in the summary.
An exception or comparison failure prevents a successful summary.
"""

import argparse
import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from hashlib import sha256
from pathlib import Path

from .original import DISC, executable
from .substitute import compare


@lru_cache(maxsize=1)
def image():
    return executable(Path(DISC.read_text().strip()))


def run(pair):
    seed, form = pair
    try:
        return compare(image(), seed, form, verbose=False)
    except Exception as exc:
        raise RuntimeError(f"Comparison failed for seed {seed}, form {form}") from exc


def sweep(seeds, jobs):
    records = [(seed, form) for seed in seeds for form in range(16)]
    digest = sha256()
    total = Counter()
    coverage = Counter()
    with ProcessPoolExecutor(jobs) as pool:
        for i, ((seed, form), (counts, attacks, hashes)) in enumerate(
            zip(records, pool.map(run, records)), 1
        ):
            digest.update(f"{seed} {form} {' '.join(hashes)}\n".encode("ascii"))
            total.update(counts)
            total.update(attacks=attacks, movements=len(hashes))
            coverage.update(k for k in ("plans", "passages", "windows") if counts[k])
            if i % 16 == 0:
                print(f"{i}/{len(records)} matched", file=sys.stderr, flush=True)
    return dict(
        seeds=seeds,
        forms=list(range(16)),
        comparisons=len(records),
        cases_exercising_search=coverage,
        totals=total,
        grid_digest=digest.hexdigest(),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument(
        "--full", action="store_true", help="Use seeds 0–126 and 65535 instead of just 42"
    )
    args = parser.parse_args()
    seeds = [*range(127), 65535] if args.full else [42]
    print(json.dumps(sweep(seeds, args.jobs), sort_keys=True, indent=2))

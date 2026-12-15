"""Compare native C with the ARM worker directly on additional seeds."""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from hashlib import sha256
from pathlib import Path

from . import native, original


@lru_cache(maxsize=1)
def image():
    return original.executable(Path(original.DISC.read_text().strip()))


def check(pair):
    seed, form = pair
    native_doc = native.produce(seed, form)
    arm_doc = original.produce(image(), seed, form)
    for part in ("score", "trace"):
        if native_doc[part] != arm_doc[part]:
            if part == "trace":
                for i, (x, y) in enumerate(zip(native_doc[part], arm_doc[part])):
                    for k in y:
                        if x[k] != y[k]:
                            raise AssertionError(
                                (seed, form, i, k, str(x[k])[:150], str(y[k])[:150])
                            )
            raise AssertionError((seed, form, part))
    digest = sha256(
        json.dumps(native_doc, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return len(native_doc["score"]["notes"]), len(native_doc["trace"]), digest


def sweep(jobs):
    seeds = [128, 1090, 2026, 32768, 65534]
    pairs = [(s, f) for s in seeds for f in range(16)]
    digest = sha256()
    attacks = movements = 0
    with ProcessPoolExecutor(jobs) as pool:
        for n, m, h in pool.map(check, pairs):
            digest.update(h.encode())
            attacks += n
            movements += m
    return dict(
        seeds=seeds,
        comparisons=len(pairs),
        attacks=attacks,
        movements=movements,
        sha256=digest.hexdigest(),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=1)
    args = parser.parse_args()
    print(json.dumps(sweep(args.jobs), indent=2, sort_keys=True))

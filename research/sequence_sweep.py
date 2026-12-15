"""Generate fugue prefixes including the first modulation, with standard Python."""

import argparse
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256

from .bass import trio
from .fugue import exchange, subject
from .sequence import modulate


def generate(seed):
    f = subject(seed)
    x = exchange(f)
    t, d = trio(f, x)
    result = modulate(f, x, t, d)
    p = result.part
    return dict(
        seed=seed,
        start=p.offset,
        span=p.span,
        width=f.width,
        before=result.before,
        state=p.rng.state,
        attempts=result.attempts,
        fallback=result.fallback,
        bass_retry=result.bass_retry,
        filled=result.filled,
        trials=result.trials,
        opening=result.opening,
        chords=tuple(p.chords),
        marks=tuple(p.marks),
        keys=p.local_keys,
        rhythms=result.masks,
        indices=tuple(p.indices),
    )


def sweep(first, count, jobs, worker=generate):
    digest = sha256()
    totals = Counter()
    lengths = Counter()
    failed = 0
    with ProcessPoolExecutor(jobs) as pool:
        for r in pool.map(worker, range(first, first + count)):
            if not isinstance(r, dict):
                print(*r, flush=True)
                failed += 1
                continue
            totals.update(
                fallback=int(r["fallback"]),
                bass_retry=int(r["bass_retry"]),
                interrupted=int(not r["filled"]),
                attempts=r["attempts"],
                searches=len(r["trials"]),
            )
            lengths[r["span"]] += 1
            digest.update((json.dumps(r, separators=(",", ":")) + "\n").encode("ascii"))
    if failed:
        raise AssertionError(f"{failed} mismatches")
    return dict(
        first_seed=first, count=count, lengths=dict(lengths), sha256=digest.hexdigest(), **totals
    )


def main(worker, description):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--first", type=int, default=0)
    parser.add_argument("--count", type=int, default=128)
    parser.add_argument("--jobs", type=int, default=1)
    args = parser.parse_args()
    if args.first < 0 or args.count < 1 or args.first + args.count > 65536 or args.jobs < 1:
        parser.error("Use a positive worker count and seeds between 0 and 65535")
    print(json.dumps(sweep(args.first, args.count, args.jobs, worker), indent=2, sort_keys=True))


if __name__ == "__main__":
    main(generate, __doc__)

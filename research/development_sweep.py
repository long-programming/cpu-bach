"""Generate fugue prefixes through the episode after the transposed return, with standard Python."""

import argparse
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256

from .bass import trio
from .development import develop
from .fugue import exchange, subject
from .performance import start_player
from .restatement import resume_subject
from .sequence import modulate


def generate(seed, *, playback=False, home=None):
    f = subject(seed, home)
    x = exchange(f)
    t, d = trio(f, x)
    if playback:
        flags, choice = start_player(f.rng)
    q = modulate(f, x, t, d)
    h = resume_subject(f, x, t, d, q)
    before = f.rng.state
    result = develop(f, x, t, h)
    p = result.part
    report = dict(
        seed=seed,
        start=p.offset,
        span=p.span,
        width=f.width,
        before=before,
        state=p.rng.state,
        route=result.route,
        abandoned=result.abandoned,
        scores=result.scores,
        trials=result.trials,
        opening=result.opening,
        chords=tuple(p.chords),
        marks=tuple(p.marks),
        keys=p.local_keys,
        rhythms=tuple(tuple(min(m, 1 << f.width) for m in row) for row in result.masks),
        indices=tuple(p.indices[: p.span]),
    )
    if playback:
        report.update(flags=flags, choice=choice)
    return report


def sweep(first, count, jobs, worker=generate):
    digest = sha256()
    totals = Counter()
    routes = Counter()
    failed = 0
    with ProcessPoolExecutor(jobs) as pool:
        for r in pool.map(worker, range(first, first + count)):
            if not isinstance(r, dict):
                print(*r, flush=True)
                failed += 1
                continue
            totals.update(
                abandoned=int(r["abandoned"]),
                searches=len(r["trials"]),
                interrupted=sum(not trial[3] for trial in r["trials"]),
            )
            routes[r["route"]] += 1
            digest.update((json.dumps(r, separators=(",", ":")) + "\n").encode("ascii"))
    if failed:
        raise AssertionError(f"{failed} mismatches")
    return dict(
        first_seed=first, count=count, routes=dict(routes), sha256=digest.hexdigest(), **totals
    )


def main(worker, description):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--first", type=int, default=0)
    parser.add_argument("--count", type=int, default=128)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--playback", action="store_true", help="include the player startup draws")
    args = parser.parse_args()
    if args.playback:
        worker = partial(worker, playback=True)
    if args.first < 0 or args.count < 1 or args.first + args.count > 65536 or args.jobs < 1:
        parser.error("Use a positive worker count and seeds between 0 and 65535")
    print(json.dumps(sweep(args.first, args.count, args.jobs, worker), indent=2, sort_keys=True))


if __name__ == "__main__":
    main(generate, __doc__)

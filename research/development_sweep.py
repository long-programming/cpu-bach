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


def generate(seed, *, playback=False, home=None, connection=False, late_at=None, middle=False):
    f = subject(seed, home)
    x = exchange(f)
    t, d = trio(f, x)
    if playback:
        flags, choice = start_player(f.rng)
    q = modulate(f, x, t, d)
    h = resume_subject(f, x, t, d, q)
    before = f.rng.state
    result = develop(f, x, t, h)
    if connection or middle:
        from .connection import connect

        episode = result
        before = f.rng.state
        result = connect(f, x, t, episode, late_at=late_at)
    if middle:
        from .restatement import middle_entry

        previous = episode if result.part is None else result
        before = f.rng.state
        result = middle_entry(f, x, t, d, previous)
    direct = result.part is None
    p = episode.part if direct else result.part
    start = p.offset + p.span if direct else p.offset
    span = 0 if direct else p.span
    first = -1 if direct else 0
    masks = episode.masks if direct else result.masks
    report = dict(
        seed=seed,
        start=start,
        span=span,
        width=f.width,
        before=before,
        state=p.rng.state,
        route=str(f.span) if middle else result.route,
        abandoned=False if middle else result.route == "relay" if connection else result.abandoned,
        scores=() if middle else result.scores,
        trials=result.trials,
        opening=result.opening,
        chords=tuple(p.chords[first:]),
        marks=tuple(p.marks[first:]),
        keys=p.local_keys[first:],
        rhythms=tuple(tuple(min(m, 1 << f.width) for m in row[first:]) for row in masks),
        indices=tuple(p.indices[:span]),
    )
    if middle:
        report.update(transferred=result.transferred)
    elif connection:
        report.update(sources=result.sources)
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
    parser.add_argument(
        "--connection", action="store_true", help="check the link to the next tonic entry"
    )
    parser.add_argument(
        "--middle", action="store_true", help="check the next subject in the middle voice"
    )
    args = parser.parse_args()
    if args.middle:
        worker = partial(worker, middle=True)
    if args.connection:
        worker = partial(worker, connection=True)
    if args.playback:
        worker = partial(worker, playback=True)
    if args.first < 0 or args.count < 1 or args.first + args.count > 65536 or args.jobs < 1:
        parser.error("Use a positive worker count and seeds between 0 and 65535")
    print(json.dumps(sweep(args.first, args.count, args.jobs, worker), indent=2, sort_keys=True))


if __name__ == "__main__":
    main(generate, __doc__)

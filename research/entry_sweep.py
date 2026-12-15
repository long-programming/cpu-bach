"""Fingerprint subject and first-answer decisions with standard Python alone."""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import astuple
from hashlib import sha256

from partita.planner import plan

from .fugue import exchange, pulse, subject


def generate(seed, check=None):
    f = subject(seed)
    v = f.voice
    opening = (tuple(f.grid[v]), tuple(f.chords), tuple(f.rhythms), tuple(f.marks))
    record = dict(seed=seed, state=f.rng.state, pulse=pulse(f, plan(seed).mask), opening=opening)
    result = exchange(f)
    record.update(trial=result.trial, final=result.lines, filled=result.filled, end=f.rng.state)
    if result.link:
        link = result.link
        part = result.partner
        record.update(
            connected=result.connected,
            link=(
                result.link_state,
                tuple(link.grid[v]),
                tuple(link.chords),
                tuple(link.rhythms),
                tuple(link.marks),
            ),
            answer=astuple(result.entry),
            partner=(
                tuple(part.grid[v]),
                tuple(part.chords),
                tuple(part.rhythms),
                tuple(part.marks),
            ),
        )
    if check:
        check(f, record)
    return record


def sweep(first, count, jobs, worker=generate):
    digest = sha256()
    failures = links = unfinished = rejected = 0
    with ProcessPoolExecutor(jobs) as pool:
        for row in pool.map(worker, range(first, first + count)):
            if not isinstance(row, dict):
                print(*row, flush=True)
                failures += 1
                continue
            links += "link" in row
            rejected += bool(row["trial"] and not row["trial"][1])
            unfinished += not row["filled"]
            digest.update((json.dumps(row, separators=(",", ":")) + "\n").encode("ascii"))
    if failures:
        raise AssertionError(f"{failures} mismatches")
    return dict(
        first_seed=first,
        count=count,
        direct=links - rejected,
        imitations=count - links,
        rejected_imitations=rejected,
        aborted_fills=unfinished,
        sha256=digest.hexdigest(),
    )


def main(worker, description):
    cli = argparse.ArgumentParser(description=description)
    cli.add_argument("--first", type=int, default=0)
    cli.add_argument("--count", type=int, default=128)
    cli.add_argument("--jobs", type=int, default=1)
    args = cli.parse_args()
    if args.first < 0 or args.count < 1 or args.first + args.count > 65536 or args.jobs < 1:
        cli.error("Use a positive worker count and seeds between 0 and 65535")
    print(json.dumps(sweep(args.first, args.count, args.jobs, worker), indent=2, sort_keys=True))


if __name__ == "__main__":
    main(generate, __doc__)

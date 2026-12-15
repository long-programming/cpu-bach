"""Fingerprint subject and direct-answer decisions with standard Python alone."""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import astuple
from hashlib import sha256

from partita.planner import plan

from .fugue import accompany, answer, bridge, duet, pulse, subject


def generate(seed, check=None):
    f = subject(seed)
    n, v = f.span, f.voice
    tempo = pulse(f, plan(seed).mask)
    initial = f.rng.state
    line = tuple(f.grid[v])
    record = [seed, initial, tempo, line, tuple(f.chords), tuple(f.rhythms), tuple(f.marks)]
    if n == 8:
        link, decisions = bridge(f)
        entry = answer(f, link)
        record.extend(
            (
                link.rng.state,
                tuple(link.grid[v]),
                tuple(link.chords),
                tuple(link.rhythms),
                tuple(link.marks),
                astuple(entry),
            )
        )

        after_link = link.rng.state
        partner, filled = accompany(f, link, entry)
        record.extend(
            (
                partner.rng.state,
                filled,
                tuple(partner.grid[v]),
                tuple(partner.chords),
                tuple(partner.rhythms),
                tuple(partner.marks),
            )
        )

        final = duet(f, link, partner)
        record.append(final)

        if check:
            check(f, record, link, decisions, entry, after_link, partner, filled, final)
    elif check:
        check(f, record)
    return record


def sweep(first, count, jobs, worker=generate):
    digest = sha256()
    failures = links = unfinished = 0
    with ProcessPoolExecutor(jobs) as pool:
        for row in pool.map(worker, range(first, first + count)):
            if len(row) == 2:
                print(*row, flush=True)
                failures += 1
                continue
            links += len(row) > 7
            unfinished += len(row) > 7 and not row[-6]
            digest.update((json.dumps(row, separators=(",", ":")) + "\n").encode("ascii"))
    if failures:
        raise AssertionError(f"{failures} mismatches")
    return dict(
        first_seed=first,
        count=count,
        answers=links,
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

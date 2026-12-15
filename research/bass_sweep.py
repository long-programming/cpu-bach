"""Fingerprint the third fugue entry and its two upper parts without a disc."""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256

from .bass import assemble, trio
from .fugue import exchange, subject


def generate(seed):
    f = subject(seed)
    x = exchange(f)
    t, d = trio(f, x)
    a, p = d.variation, d.part
    rhythms = [None, None, (0,) * (f.span + 1), tuple(f.rhythms)]
    rhythms[a.voice] = tuple(a.rhythms)
    rhythms[p.voice] = tuple(p.rhythms)
    return dict(
        seed=seed,
        opening=assemble(f, x, t, d),
        route=t.route,
        width=f.width,
        span=f.span,
        start=p.offset,
        before=d.before,
        middle=d.middle,
        state=f.rng.state,
        strict=d.strict,
        filled=d.filled,
        variation=tuple(map(tuple, a.grid)),
        lines=tuple(map(tuple, p.grid)),
        chords=tuple(p.chords),
        keys=p.local_keys,
        marks=tuple(p.marks),
        rhythms=tuple(rhythms),
        indices=tuple(p.indices[: f.span]),
    )


def sweep(first, count, jobs, worker=generate):
    digest = sha256()
    strict = interrupted = rejected = 0
    with ProcessPoolExecutor(jobs) as pool:
        for result in pool.map(worker, range(first, first + count)):
            if not isinstance(result, dict):
                print(*result, flush=True)
                rejected += 1
                continue
            strict += result["strict"]
            interrupted += not result["filled"]
            digest.update((json.dumps(result, separators=(",", ":")) + "\n").encode("ascii"))
    if rejected:
        raise AssertionError(f"{rejected} mismatches")
    return dict(
        first_seed=first,
        count=count,
        strict=strict,
        interrupted=interrupted,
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

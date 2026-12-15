"""Check the return to the home key on each route of an explicit fugue."""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from hashlib import sha256

from .fugue import exchange, subject
from .transition import transition


def generate(seed):
    f = subject(seed)
    answer = exchange(f)
    start = 2 * f.span + 2 * bool(answer.link)
    before = f.rng.state
    passage = transition(f, answer)
    # Keep the original fingerprint stable when adding state for later sections.
    fields = asdict(passage)
    del fields["first_index"]
    return dict(seed=seed, start=start, width=f.width, before=before, state=f.rng.state, **fields)


def sweep(first, count, jobs, worker=generate):
    digest = sha256()
    relaxed = [0, 0, 0]
    rejected = 0
    seeds = range(first, first + count)
    routes = {"episode": 0, "link": 0, "variations": 0}
    with ProcessPoolExecutor(jobs) as pool:
        for result in pool.map(worker, seeds):
            if not isinstance(result, dict):
                print(*result, flush=True)
                rejected += 1
                continue
            routes[result["route"]] += 1
            if result["route"] == "episode":
                relaxed[result["relaxed"]] += 1
            digest.update((json.dumps(result, separators=(",", ":")) + "\n").encode("ascii"))
    if rejected:
        raise AssertionError(f"{rejected} mismatches")
    return dict(
        first_seed=first,
        count=count,
        routes=routes,
        episode_by_relaxed_parts=relaxed,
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

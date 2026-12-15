"""Reproduce the opening-subject digest with only standard Python.

Run from the repository root. Each seed contributes one ordered digest of
the random state, acceptance, penalty and reviewed line of every proposal.
Failed final searches contribute a null penalty and an empty line.
"""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256

from .short_subject import attempts


def fingerprint(drafts):
    digest = sha256()
    for draft in drafts:
        record = draft.state, draft.accepted, draft.penalty, draft.line
        digest.update((json.dumps(record, separators=(",", ":")) + "\n").encode("ascii"))
    return digest.hexdigest()


def generate(seed):
    return fingerprint(attempts(seed))


def combine(fingerprints):
    digest = sha256()
    for value in fingerprints:
        digest.update(bytes.fromhex(value))
    return digest.hexdigest()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--count", type=int, default=4096)
    cli.add_argument("--jobs", type=int, default=1)
    args = cli.parse_args()
    if not 1 <= args.count <= 65536 or args.jobs < 1:
        cli.error("Use a positive worker count and 1 to 65536 seeds")
    with ProcessPoolExecutor(args.jobs) as pool:
        print(combine(pool.map(generate, range(args.count))))

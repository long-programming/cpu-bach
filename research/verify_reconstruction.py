"""Compare full worker state across the regression corpus and recheck its grid digest."""

import argparse
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from hashlib import sha256
from pathlib import Path

from .native import LOCAL
from .reconstruct import DEST

BASE = 0x52000


def snapshot(path, seed, form, home):
    result = subprocess.run(
        [path / "compose", str(seed), str(form), str(home)],
        cwd=path,
        stdout=subprocess.PIPE,
        check=True,
        timeout=90,
    ).stdout
    if len(result) != 0x21000:
        raise ValueError("Truncated worker output")
    return result


def case(pair, dest=DEST):
    seed, form = pair
    hashes = []
    state = sha256()
    mismatch = []
    home = -1
    for selection in [0, 2] if form == 0 else [form]:
        expected = snapshot(LOCAL, seed, selection, home)
        actual = snapshot(dest, seed, selection, home)
        if expected != actual:
            indices = [i for i, (x, y) in enumerate(zip(expected, actual)) if x != y]
            mismatch.append(
                [seed, selection, home, len(indices), hex(BASE + indices[0])]
            )
        grid = actual[0x5C2BC - BASE : 0x5C2BC - BASE + 8 * 1840]
        hashes.append(sha256(grid).hexdigest())
        state.update(actual)
        home = int.from_bytes(expected[0x52E10 - BASE : 0x52E14 - BASE], "big")
    return hashes, state.digest(), mismatch


def sweep(jobs, dest=DEST):
    ref = json.loads(Path(__file__).with_name("validation.json").read_text())
    pairs = [(s, f) for s in ref["seeds"] for f in ref["forms"]]
    grids, workspace = sha256(), sha256()
    differences = []
    n = 0
    with ThreadPoolExecutor(jobs) as pool:
        for i, ((s, f), (hashes, digest, mismatch)) in enumerate(
            zip(pairs, pool.map(partial(case, dest=dest), pairs)), 1
        ):
            n += len(hashes)
            grids.update(f"{s} {f} {' '.join(hashes)}\n".encode())
            workspace.update(digest)
            differences.extend(mismatch)
            if i % 128 == 0:
                print(
                    i,
                    "selections,",
                    len(differences),
                    "differences",
                    file=sys.stderr,
                    flush=True,
                )
    return {
        "comparisons": len(pairs),
        "movements": n,
        "grid_digest": grids.hexdigest(),
        "matches_reference": grids.hexdigest() == ref["grid_digest"],
        "state_digest": workspace.hexdigest(),
        "differences": differences,
        "source_sha256": sha256((dest / "composer.c").read_bytes()).hexdigest(),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=4)
    result = sweep(parser.parse_args().jobs)
    print(json.dumps(result, indent=2))
    sys.exit(bool(result["differences"]) or not result["matches_reference"])

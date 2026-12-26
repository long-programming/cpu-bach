"""Check the movement director, section scheduling and three searches together."""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256

from .substitute import compare
from .sweep import image


def run(pair):
    seed, form = pair
    counts, attacks, hashes = compare(
        image(),
        seed,
        form,
        verbose=False,
        replace_controller=form in (0, 2),
        replace_sections=True,
        rebuild_weights=True,
    )
    return {
        "seed": seed,
        "form": form,
        "attacks": attacks,
        "constructed": counts["constructed"],
        "sections": counts["sections"],
        "grids": hashes,
    }


def sweep(jobs):
    cases = [(42, i) for i in range(16)] + [(i, 2) for i in range(20)]
    records = []
    digest = sha256()
    with ProcessPoolExecutor(jobs) as pool:
        for row in pool.map(run, cases):
            digest.update(
                f"{row['seed']} {row['form']} {' '.join(row.pop('grids'))}\n".encode()
            )
            records.append(row)
    return {"grid_digest": digest.hexdigest(), "comparisons": records}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--jobs", type=int, default=1)
    print(json.dumps(sweep(cli.parse_args().jobs), indent=2, sort_keys=True))

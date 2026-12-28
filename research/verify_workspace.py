"""Independent whole-workspace comparisons at the first movement boundary."""

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache, partial
from hashlib import sha256
from pathlib import Path

from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_R0

from . import original
from .verify_reconstruction import DEST, snapshot

START, END = 0x522F8, 0x73000


@lru_cache(maxsize=1)
def executable():
    return original.executable(Path(original.DISC.read_text().strip()))


def check(case, dest=DEST):
    seed, form = case
    digest = sha256()
    home = -1
    differences = []
    for selection in [0, 2] if form == 0 else [form]:
        arm = original.machine(executable(), seed, selection)
        kind = bytes(arm.mem_read(0x52474, 4))
        arm.reg_write(UC_ARM_REG_R0, home & 0xFFFFFFFF)
        arm.emu_start(0xF54C, 0xFC14, timeout=120_000_000)
        if arm.reg_read(UC_ARM_REG_PC) != 0xFC14:
            raise RuntimeError(f"ARM stopped before the movement boundary in {case}")
        # The worker returns the selected form in this field, even when the
        # working form changed. Capture it at the same menu boundary on ARM.
        arm.mem_write(0x52474, kind)
        reference = bytes(arm.mem_read(START, END - START))
        actual = snapshot(dest, seed, selection, home)[START - 0x52000 :]
        if actual != reference:
            bad = [i for i, (a, b) in enumerate(zip(reference, actual)) if a != b]
            differences.append([seed, selection, home, len(bad), hex(START + bad[0])])
        digest.update(reference)
        home = int.from_bytes(arm.mem_read(0x52E10, 4), "big")
    return digest.digest(), differences


def sweep(jobs, seeds, dest=DEST):
    pairs = [(s, f) for s in seeds for f in range(16)]
    digest = sha256()
    failed = []
    with ProcessPoolExecutor(jobs) as pool:
        for i, (state, errors) in enumerate(
            pool.map(partial(check, dest=dest), pairs), 1
        ):
            digest.update(state)
            failed.extend(errors)
            if i % 16 == 0:
                print(
                    i,
                    "form comparisons,",
                    len(failed),
                    "differences",
                    file=sys.stderr,
                    flush=True,
                )
    return {
        "seeds": seeds,
        "comparisons": len(pairs),
        "movements": len(pairs) + len(seeds),
        "bytes_per_movement": END - START,
        "state_digest": digest.hexdigest(),
        "source_sha256": sha256((dest / "composer.c").read_bytes()).hexdigest(),
        "differences": failed,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    result = sweep(args.jobs, [173, 7481, 31013, 48641, 62171])
    print(json.dumps(result, indent=2))
    sys.exit(bool(result["differences"]))

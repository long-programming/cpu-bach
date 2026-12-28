"""Compare the file-free C engine to fresh ARM runs and the archived corpus."""

import argparse
import json
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache, partial
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_R0

from . import original
from .standalone import HERE, OUT
from .verify_reconstruction import snapshot
from .verify_workspace import executable

START, END, LIMIT = 0x522F8, 0x5C1BC, 0x73000
MISMATCH = "unmatched bytes"
FLAGS = ["clang", "-std=c11", "-Wall", "-Wextra", "-Werror", "-O2"]


def compile_worker(directory):
    subprocess.run([*FLAGS, "composer.c", "-o", "compose"], cwd=directory, check=True)


@lru_cache(maxsize=1)
def defaults():
    """Inspect the production initializer before command-line setup or any calls."""
    with TemporaryDirectory(dir=OUT) as tmp:
        driver = Path(tmp) / "defaults.c"
        driver.write_text("""#define main compose_cli
#include "composer.c"
#undef main
int main(void) {
    initialize_composition_defaults();
    return fwrite(mem + 0x522f8, 1, 0x9ec4, stdout) != 0x9ec4;
}
""")
        subprocess.run(
            [*FLAGS, "-O0", "-I", OUT, driver, "-o", "defaults"], cwd=tmp, check=True
        )
        init = subprocess.check_output([Path(tmp) / "defaults"], cwd=tmp)
    reference = executable()[START:END]
    if len(init) != END - START or len(reference) != len(init):
        raise ValueError("Invalid workspace size")
    for i, (x, y) in enumerate(zip(init, reference)):
        if x != y and x:
            raise ValueError(f"Incorrect reconstructed byte at {START + i:#x}")
    return init, reference


@lru_cache(maxsize=1)
def excluded():
    """Build a mask solely from the two startup states, before any movement."""
    new, old = defaults()
    mask = bytes(255 if a != b else 0 for a, b in zip(new, old))
    delta = bytes(a ^ b for a, b in zip(new, old))
    return int.from_bytes(mask, "little"), int.from_bytes(delta, "little")


def compare(ref, actual):
    # Enforce both invariants independently. The C side cannot touch any
    # omitted nonzero byte, and the original must keep its exact initial value.
    if len(ref) != LIMIT - START or len(actual) != len(ref):
        raise ValueError("Length mismatch")
    mask, delta = excluded()
    left = int.from_bytes(ref, "little")
    right = int.from_bytes(actual, "little")
    bad = (right & mask) | (left ^ right ^ delta)
    if bad:
        n = 0
        first = START + ((bad & -bad).bit_length() - 1) // 8
        for i in bad.to_bytes(len(ref), "little"):
            n += bool(i)
        raise AssertionError((MISMATCH, n, hex(first)))


def movement(case, substitute=False):
    seed, form = case
    home = -1
    digest = sha256()
    for selection in [0, 2] if form == 0 else [form]:
        arm = original.machine(
            executable(),
            seed,
            selection,
            initial_workspace=defaults()[0] if substitute else None,
        )
        kind = bytes(arm.mem_read(0x52474, 4))
        arm.reg_write(UC_ARM_REG_R0, home & 0xFFFFFFFF)
        arm.emu_start(0xF54C, 0xFC14, timeout=120_000_000)
        if arm.reg_read(UC_ARM_REG_PC) != 0xFC14:
            raise RuntimeError(f"ARM did not finish {case}")
        arm.mem_write(0x52474, kind)
        reference = bytes(arm.mem_read(START, LIMIT - START))
        actual = snapshot(OUT, seed, selection, home)[START - 0x52000 :]
        if substitute:
            if reference != actual:
                raise AssertionError(("ARM substitution", case, selection, home))
        else:
            try:
                compare(reference, actual)
            except AssertionError as e:
                raise AssertionError((case, selection, home, e.args)) from e
        digest.update(actual)
        home = int.from_bytes(arm.mem_read(0x52E10, 4), "big")
    return digest.digest()


def verify_arm(jobs, substitute):
    seeds = json.loads((HERE / "clean-arm.json").read_text())["seeds"] + [
        0,
        1,
        42,
        15731,
        32768,
        65535,
    ]
    tasks = [(s, f) for s in seeds for f in range(16)]
    digest = sha256()
    with ProcessPoolExecutor(jobs) as pool:
        for i, result in enumerate(
            pool.map(partial(movement, substitute=substitute), tasks), 1
        ):
            digest.update(result)
            if i % 16 == 0:
                print(
                    i,
                    "of",
                    len(tasks),
                    "ARM cases matched",
                    file=sys.stderr,
                    flush=True,
                )
    return {
        "seeds": seeds,
        "comparisons": len(tasks),
        "movements": 17 * len(seeds),
        "state_digest": digest.hexdigest(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument(
        "--substitute",
        action="store_true",
        help="Load the rebuilt defaults into the ARM machine and compare all bytes directly",
    )
    args = parser.parse_args()
    compile_worker(OUT)
    new, old = defaults()
    excluded()
    result = {
        "comparison": "ARM with reconstructed defaults"
        if args.substitute
        else "ARM with original defaults",
        "source_sha256": sha256((OUT / "composer.c").read_bytes()).hexdigest(),
        "executable_sha256": original.DIGEST,
        "initialized_bytes": len(new),
        "startup_digest": sha256(new).hexdigest(),
        "nonzero_defaults": sum(map(bool, new)),
        "omitted_nonzero_bytes": sum(a != b for a, b in zip(old, new)),
        "workspace_bytes": LIMIT - START,
        "arm": verify_arm(args.jobs, args.substitute),
    }
    report = (
        "standalone-substitution.json" if args.substitute else "standalone-arm.json"
    )
    (OUT / report).write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()

"""Compare a seed-only prediction to the first type 7 phrase attempt.

The independent phrase is complete before the emulator is started. Check
inputs and outputs of every melodic window and the committed phrase, or the
failure decision when the controller abandons a window.
"""

import argparse
import json
import struct
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from hashlib import sha256
from pathlib import Path

from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_SP

from .original import DISC, executable, machine
from .subject import compose
from .verify_voicing import GRID, STRIDE, signed, words


@lru_cache(maxsize=1)
def image():
    return executable(Path(DISC.read_text().strip()))


def verify(seed):
    before = []

    def snapshot(c):
        before.append(
            (
                c.rng.state,
                c.upcoming,
                c.rhythms,
                c.reference,
                c.ignore,
                c.minor,
                c.target,
                c.transpose,
                tuple(c.grid[c.voice]),
                c.chords,
            )
        )

    phrase, choices = compose(seed, snapshot)
    m = machine(image(), seed, 2)
    v, w, n = phrase.voice, phrase.width, phrase.span
    i = 0
    base = GRID + STRIDE * v

    def read(a, count=1):
        return words(m.mem_read(a, 4 * count), 0, count)

    def row(a, count):
        return struct.unpack(f"{count}b", m.mem_read(a, count))

    def check(label, x, y):
        if x != y:
            raise AssertionError((seed, i, label, x, y))

    def rhythm():
        return read(0x60AA0 + 4 * v, 4 * n + 1)[::4]

    def state():
        return read(0x57AE0)[0] & 0xFFFFFFFF

    def trace(m, pc, size, _):
        nonlocal i, pointers
        choice = choices[i]
        if pc == 0x286A0:
            pointers = read(m.reg_read(UC_ARM_REG_SP), 3)
            check("voice", v, m.reg_read(UC_ARM_REG_R0))
            check(
                "input",
                before[i],
                (
                    state(),
                    read(0x54700, 12),
                    rhythm(),
                    read(0x546B0, 2),
                    read(0x546AC)[0],
                    read(0x524AC)[0],
                    read(0x524A8)[0],
                    read(0x54618)[0],
                    row(base, w * n + 1),
                    read(0x6010C, n + 1),
                ),
            )
        else:
            check("grade", choice.grade, signed(m.reg_read(UC_ARM_REG_R0)))
            check("random state", choice.state, state())
            if choice.accepted:
                for a, r in zip(pointers, (choice.notes, choice.steps, choice.history)):
                    check("result", r, row(a, len(r)))
            i += 1

    pointers = ()
    for pc in (0x286A0, 0x286A4):
        m.hook_add(UC_HOOK_CODE, trace, begin=pc, end=pc)
    m.reg_write(UC_ARM_REG_R0, 0xFFFFFFFF)
    m.emu_start(0xF54C, 0x28F00, timeout=10_000_000)
    check("stop", 0x28F00, m.reg_read(UC_ARM_REG_PC))
    check("windows", len(choices), i)
    complete = choices[-1].accepted
    check("failure", int(not complete), read(0x54554)[0])
    if complete:
        check("line", tuple(phrase.grid[v]), row(base, w * n + 1))
        check("rhythms", tuple(phrase.rhythms), rhythm())
        check("chords", tuple(phrase.chords), read(0x6010C, n + 1))
        check("marks", tuple(phrase.marks), read(0x630F0, n + 1))
    return (
        seed,
        v,
        w,
        n,
        phrase.home,
        phrase.goal,
        complete,
        [(c.grade, c.trials, c.state) for c in choices],
        phrase.grid[v] if complete else [],
        phrase.chords if complete else [],
    )


def attempt(seed):
    try:
        return verify(seed)
    except Exception as exc:
        return seed, repr(exc)


def sweep(first, count, jobs):
    totals = Counter()
    failures = 0
    digest = sha256()
    with ProcessPoolExecutor(jobs) as pool:
        for pos, record in enumerate(
            pool.map(attempt, range(first, first + count), chunksize=16), 1
        ):
            if len(record) == 2:
                failures += 1
                print("Mismatch", record[0], record[1][:280], file=sys.stderr, flush=True)
                continue
            seed, voice, width, span, key, goal, completed, choices, line, chords = record
            totals.update(
                windows=len(choices),
                trials=sum(c[1] for c in choices),
                completed=int(completed),
                rejected=int(not completed),
                attacks=sum(p > 0 for p in line),
            )
            totals[f"span_{span}"] += 1
            totals[f"width_{width}"] += 1
            digest.update((json.dumps(record, separators=(",", ":")) + "\n").encode("ascii"))
            if pos % 1024 == 0:
                print(pos, "checked,", failures, "mismatches", file=sys.stderr, flush=True)
    if failures:
        raise AssertionError(f"{failures} comparisons failed")
    return dict(first_seed=first, count=count, totals=totals, sha256=digest.hexdigest())


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--first", type=int, default=0)
    cli.add_argument("--count", type=int, default=128)
    cli.add_argument("--jobs", type=int, default=1)
    args = cli.parse_args()
    if args.first < 0 or args.count < 1 or args.first + args.count > 65536 or args.jobs < 1:
        cli.error("Use a positive worker count and seeds between 0 and 65535")
    print(json.dumps(sweep(args.first, args.count, args.jobs), indent=2, sort_keys=True))

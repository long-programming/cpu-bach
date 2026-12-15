"""Compare the two-candidate counterpoint search at each chord boundary."""

import argparse
import json
import struct
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256

from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1

from .counterpoint import Texture, arrange
from .original import machine
from .verify_subject import image
from .verify_voicing import words


def verify(case):
    seed, form = case
    m = machine(image(), seed, form)
    totals = Counter()
    digest = sha256()
    expected = []

    def read(a, n=1):
        return words(m.mem_read(a, n * 4), 0, n)

    def pitches():
        return [list(read(0x67938 + 68 * i, n + 1)) for i in range(parts)]

    def check(name, a, b):
        if a != b:
            raise AssertionError((case, totals, name, a, b))

    def trace(m, pc, size, _):
        nonlocal n, parts, success, rows, index
        if pc == 0x1F72C:
            totals["passages"] += 1
            n = m.reg_read(UC_ARM_REG_R1)
            parts = 1 + read(0x5322C)[0]
            check("start", m.reg_read(UC_ARM_REG_R0), 0)
            check("offset", read(0x53278)[0], 0)
            check("length", read(0x52478)[0], n)
            p = Texture(
                read(0x531C4, n + 1),
                struct.unpack(f"{n + 1}b", m.mem_read(0x5FEA4, n + 1)),
                read(0x52484, parts),
                read(0x53208)[0],
                read(0x524AC)[0],
            )
            rows = pitches()
            index = 0
            expected.clear()
            # An unfilled slot can retain a pitch vector from an earlier search.
            saved = [read(0x534B8, parts), read(0x534D8, parts)]
            success = arrange(p, rows, lambda trial, mode: expected.append((*trial, mode)), saved)
        elif pc == 0x1F980:
            observed = (
                read(0x534B0, 2),
                read(0x534B8, parts),
                read(0x534D8, parts),
                read(0x524AC)[0],
            )
            check("rank", observed, expected[index])
            digest.update(json.dumps(observed, separators=(",", ":")).encode("ascii"))
            index += 1
            totals["rankings"] += 1
        else:
            check("arrival count", index, len(expected))
            check("failed", bool(read(0x5316C)[0]), not success)
            check("grid", pitches(), rows)
            totals["failures"] += int(not success)
            digest.update(json.dumps([success, rows], separators=(",", ":")).encode("ascii"))

    n = parts = index = 0
    success = False
    rows = []
    for pc in (0x1F72C, 0x1F980, 0x1FB2C):
        m.hook_add(UC_HOOK_CODE, trace, begin=pc, end=pc)
    m.reg_write(UC_ARM_REG_R0, 0xFFFFFFFF)
    m.emu_start(0xF54C, 0xFC14, timeout=240_000_000)
    check("stop", m.reg_read(UC_ARM_REG_PC), 0xFC14)
    return totals, digest.digest()


def sweep(seeds, jobs):
    digest = sha256()
    total = Counter()
    cases = [(s, i) for s in seeds for i in range(16)]
    with ProcessPoolExecutor(jobs) as pool:
        for totals, value in pool.map(verify, cases):
            total.update(totals)
            digest.update(value)
    return dict(seeds=seeds, first_movements=len(cases), totals=total, sha256=digest.hexdigest())


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--seeds", nargs="+", type=int, default=[*range(8), 42, 65535])
    cli.add_argument("--jobs", type=int, default=1)
    args = cli.parse_args()
    if args.jobs < 1 or any(not 0 <= s <= 65535 for s in args.seeds):
        cli.error("Use a positive worker count and seeds between 0 and 65535")
    print(json.dumps(sweep(args.seeds, args.jobs), indent=2, sort_keys=True))

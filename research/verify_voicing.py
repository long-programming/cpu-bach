"""Compare every top-level voicing call of a movement with the independent search."""

import argparse
import struct
from collections import Counter
from hashlib import sha256
from pathlib import Path

from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R2

from .original import DISC, executable, machine
from .voicing import Best, Passage, search

GRID = 0x5C2BC
STRIDE = 1840


def words(buf, pos, count):
    return struct.unpack_from(f">{count}i", buf, pos)


def signed(x):
    return x if x < 2**31 else x - 2**32


def inputs(m):
    def read(a, n):
        return words(m.mem_read(a, 4 * n), 0, n)

    def chars(a, n):
        return struct.unpack(f"{n}b", m.mem_read(a, n))

    start = m.reg_read(UC_ARM_REG_R0)
    score = signed(m.reg_read(UC_ARM_REG_R2))
    key, _, _, width, _, *registers = read(0x52470, 9)
    minor, _, flags = read(0x524AC, 3)
    distance, doubling, weight, preserve = read(0x540D0, 4)
    last, *ranks, slot = read(0x541CC, 5)
    count = last + 1
    ids = tuple(chars(0x54188 + 17 * v, count) for v in range(4))
    opening = tuple(read(0x68358 + 76 * max(0, ids[v][0] // 2), 1)[0] for v in range(2))
    entries = []
    for i in range(16):
        entry = chars(0x54154 + 3 * i, 3)
        if entry[0] == -1:
            break
        entries.append(entry)
    p = Passage(
        width,
        key,
        minor,
        read(0x6010C + 4 * start, count),
        chars(0x5FEA4 + start, count),
        registers,
        chars(0x54184, 4),
        tuple(read(0x68790 + 68 * v, count) for v in range(4)),
        tuple(read(0x688A0 + 68 * v, count) for v in range(4)),
        ids,
        opening,
        entries,
        distance,
        doubling,
        weight,
        preserve & 1,
        flags & 1,
    )
    rows = [list(chars(GRID + STRIDE * v + start * width, width * count)) for v in range(4)]
    return start, p, rows, score, Best(ranks, slot)


def verify(data, seed, form):
    m = machine(data, seed, form)
    total = Counter()

    def before(m, pc, size, _):
        nonlocal state
        state = inputs(m)
        start, p, rows, score, best = state
        total["windows"] += 1
        try:
            search(p, rows, score, best)
        except Exception:
            print(total, state)
            raise
        total["visits"] += best.calls
        total["leaves"] += best.leaves
        total["slots"] += len(best.saved)

    def after(m, pc, size, _):
        start, p, rows, score, best = state

        def check(name, actual, expected):
            if actual != expected:
                raise AssertionError((seed, form, total, name, actual, expected, state))

        check("return", signed(m.reg_read(UC_ARM_REG_R0)), score)
        check("ranks", words(m.mem_read(0x541D0, 16), 0, 4), (*best.scores, best.weakest))

        def check_rows(origin, values, label):
            for v, row in enumerate(values):
                actual = m.mem_read(GRID + STRIDE * v + origin * p.width, len(row))
                expected = bytearray(n & 255 for n in row)
                if label != "final" and 0 < expected[0] < 128 and expected[1] == 0:
                    expected[1] = 255
                check((label, v), actual.hex(), expected.hex())

        check_rows(start, rows, "final")
        for slot, saved in best.saved.items():
            check_rows(1024 // p.width + (slot + 3) * 17, saved, slot)

    state = None
    for pc, fn in [(0x23460, before), (0x23464, after)]:
        m.hook_add(UC_HOOK_CODE, fn, begin=pc, end=pc)
    m.reg_write(UC_ARM_REG_R0, 0xFFFFFFFF)
    m.emu_start(0xF54C, 0xFC14, timeout=240_000_000)
    if m.reg_read(UC_ARM_REG_PC) != 0xFC14:
        raise RuntimeError("Trace timeout")
    print(seed, form, dict(total), sha256(m.mem_read(GRID, 8 * STRIDE)).hexdigest(), flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--seed", type=int, default=42)
    cli.add_argument("forms", nargs="*", type=int, default=[2])
    args = cli.parse_args()
    data = executable(Path(DISC.read_text().strip()))
    for form in args.forms:
        verify(data, args.seed, form)

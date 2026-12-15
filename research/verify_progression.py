"""Check every harmonic search, including the ordered voicing callbacks."""

import argparse
from collections import Counter
from pathlib import Path

from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_R0

from .original import DISC, executable, machine
from .progression import Plan, State, search
from .verify_voicing import signed, words

CALLS = (0x20DC0, 0x20E14, 0x21490)


def inputs(m):
    base = 0x52000
    mem = m.mem_read(base, 0x16000)

    def many(a, n):
        return words(mem, a - base, n)

    def get(a):
        return many(a, 1)[0]

    def vocab(table, weights):
        result = {}
        for i in range(17):
            row = many(table + 40 * i, 10)
            result.setdefault(row[0], (i, tuple(zip(row[2:], many(weights + 32 * i, 8)))))
        return result

    n = get(0x5334C) + 1
    offset = get(0x53278)
    fixed = tuple(zip(*(many(0x67938 + 68 * i + 4 * offset, n) for i in range(get(0x5322C) + 1))))
    callback = get(0x53168)
    if callback not in (0, 0x233E4):
        raise ValueError(f"Unmodelled callback {callback:x}")
    plan = Plan(
        get(0x52470),
        n - 1,
        get(0x532C0),
        get(0x52480),
        get(0x531C0),
        get(0x53B2C),
        get(0x524B4),
        many(0x53214, 6),
        fixed,
        (vocab(0x53554, 0x67AD0), vocab(0x537FC, 0x67CF0)),
        (many(0x53C38, 5), many(0x53C54, 5)),
        (many(0x53C70, 10), many(0x53C98, 10)),
        get(0x53B34),
        bool(callback),
    )
    if n > 17 or offset or get(0x526B0):
        raise ValueError((n, offset, get(0x526B0)))
    state = State(
        *(list(many(a, n)) for a in (0x531C4, 0x5327C, 0x532C4)),
        list(many(0x53AE8, n + 1)),
        list(many(0x53AA4, n + 1)),
        get(0x53170),
        tuple(list(many(a, n)) for a in (0x53234, 0x53174, 0x53308)),
        get(0x53B38),
        *(list(many(a, 9)) for a in (0x53B3C, 0x53B60, 0x53B84)),
        get(0x531B8),
        get(0x531BC),
    )
    args = tuple(signed(m.reg_read(UC_ARM_REG_R0 + i)) for i in range(3))
    return plan, state, args


def fields(s):
    return {
        0x531C4: s.chords,
        0x5327C: s.keys,
        0x532C4: s.edges,
        0x53AE8: s.grades,
        0x53AA4: s.floors,
        0x53170: [s.best],
        0x53234: s.winner[0],
        0x53174: s.winner[1],
        0x53308: s.winner[2],
        0x53B38: [s.slot],
        0x53B3C: s.values,
        0x53B60: s.options,
        0x53B84: s.tags,
        0x531B8: [s.leaves],
    }


def verify(data, seed, form):
    m = machine(data, seed, form)
    counts = Counter()

    def before(m, pc, size, _):
        nonlocal s, stream, initial
        p, s, args = inputs(m)
        initial = s.leaves
        stream = search(p, s, *args)
        counts["windows"] += 1

    def check(m, a, expected):
        actual = words(m.mem_read(a, len(expected) * 4), 0, len(expected))
        if tuple(expected) != actual:
            raise AssertionError((seed, form, counts, hex(a), expected, actual))

    def callback(m, pc, size, _):
        value = next(stream, None)
        if value is None:
            raise AssertionError((counts, s, "extra reference callback"))
        if signed(m.reg_read(UC_ARM_REG_R0)) != value:
            raise AssertionError((seed, form, counts, s, value))
        for a in (0x531C4, 0x5327C, 0x532C4, 0x531B8):
            check(m, a, fields(s)[a])
        counts["callbacks"] += 1

    def after(m, pc, size, _):
        s.stop = int.from_bytes(m.mem_read(0x531BC, 4), "big")
        if next(stream, None) is not None:
            raise AssertionError((seed, form, counts, "unexpected extra callback"))
        counts.update(visits=s.visits, leaves=s.leaves - initial)
        for a, row in fields(s).items():
            check(m, a, row)

    stream = s = initial = None
    for pc in CALLS:
        m.hook_add(UC_HOOK_CODE, before, begin=pc, end=pc)
        m.hook_add(UC_HOOK_CODE, after, begin=pc + 4, end=pc + 4)
    m.hook_add(UC_HOOK_CODE, callback, begin=0x21EB0, end=0x21EB0)
    m.reg_write(UC_ARM_REG_R0, 0xFFFFFFFF)
    m.emu_start(0xF54C, 0xFC14, timeout=240_000_000)
    if m.reg_read(UC_ARM_REG_PC) != 0xFC14:
        raise RuntimeError("Trace timeout")
    print(seed, form, dict(counts), flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--seed", type=int, default=42)
    cli.add_argument("forms", nargs="*", type=int, default=[2])
    args = cli.parse_args()
    data = executable(Path(DISC.read_text().strip()))
    for form in args.forms:
        verify(data, args.seed, form)

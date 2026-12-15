"""Trace the caller of the note search and replay each window independently."""

import argparse
import struct
from collections import Counter
from pathlib import Path

from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_SP

from partita.planner import Stream

from .melody import Context, search
from .original import DISC, executable, machine
from .verify_voicing import GRID, STRIDE, signed, words


def inputs(m):
    buf = m.mem_read(0x52000, 0x21000)

    def get(a):
        return struct.unpack_from(">i", buf, a - 0x52000)[0]

    def many(a, n):
        return words(buf, a - 0x52000, n)

    def chars(a, n):
        return struct.unpack_from(f"{n}b", buf, a - 0x52000)

    v, start, first, value = [signed(m.reg_read(UC_ARM_REG_R0 + i)) for i in range(4)]
    pointers = words(m.mem_read(m.reg_read(UC_ARM_REG_SP), 12), 0, 3)
    width = get(0x5247C)
    ref = many(0x546B0, 2)
    low = min([0] + [width * r - start for r in ref if r != -1])
    high = max([first - start + width] + [width * r - start + width for r in ref if r != -1])

    def moves(addr):
        return dict(enumerate(many(addr + 4 * low, high - low + 1), low))

    c = Context(
        v,
        start,
        first,
        width,
        get(0x52478),
        get(0x52470),
        get(0x524AC),
        many(0x52484, 4),
        get(0x524A8),
        get(0x54568),
        get(0x5460C),
        get(0x54580),
        get(0x54610),
        get(0x5461C),
        get(0x525DC),
        get(0x540D8),
        get(0x54618),
        get(0x54620),
        get(0x54624),
        many(0x5462C, 9),
        moves(0x724E0),
        many(0x54584, 32),
        many(0x57760, 8),
        chars(0x54670, 7),
        *many(0x54678, 3),
        get(0x546AC),
        ref,
        many(0x6010C, 460),
        chars(0x5FEA4, 460),
        many(0x630F0, 460),
        many(0x60AA0 + 4 * v, 1840)[::4],
        [list(chars(0x546B8 + 9 * i, 9)) for i in range(8)],
        [list(chars(GRID + STRIDE * i, STRIDE)) for i in range(4)],
        moves(0x69158),
        many(0x54700, 12),
        Stream(get(0x57AE0)),
        list(many(0x54684, 9)),
    )
    memory = [
        list(struct.unpack(f"{n}b", m.mem_read(a, n))) for a, n in zip(pointers, [width, width, 7])
    ]
    return c, memory, pointers, value


def verify(data, seed, form):
    m = machine(data, seed, form)
    total = Counter()
    state = None

    def before(m, pc, size, _):
        nonlocal state
        c, mem, ptr, initial = inputs(m)
        total["windows"] += 1
        result = search(c, *mem, initial)
        total.update(visits=c.visits, leaves=c.leaves, trials=c.rng.draws)
        state = c, mem, ptr, result

    def after(m, pc, size, _):
        c, mem, ptr, result = state

        def check(label, actual, expected):
            if actual != expected:
                raise AssertionError(
                    (
                        seed,
                        form,
                        total,
                        label,
                        actual,
                        expected,
                        c.voice,
                        c.start,
                        c.first,
                        c.width,
                        mem,
                        c.options,
                        c.rng.draws,
                    )
                )

        check("rng", words(m.mem_read(0x57AE0, 4), 0, 1)[0] & 0xFFFFFFFF, c.rng.state)
        check("return", signed(m.reg_read(UC_ARM_REG_R0)), result)
        check("maxima", words(m.mem_read(0x54684, 36), 0, 9), tuple(c.maxima))
        if result <= -9999:  # The rejected path may leave unused caller bytes uninitialized.
            return
        for a, expected in zip(ptr, mem):
            n = len(expected)
            check("outputs", struct.unpack(f"{n}b", m.mem_read(a, n)), tuple(expected))

    for pc, fn in [(0x286A0, before), (0x286A4, after)]:
        m.hook_add(UC_HOOK_CODE, fn, begin=pc, end=pc)
    m.reg_write(UC_ARM_REG_R0, 0xFFFFFFFF)
    m.emu_start(0xF54C, 0xFC14, timeout=240_000_000)
    if m.reg_read(UC_ARM_REG_PC) != 0xFC14:
        raise RuntimeError("Trace timeout")
    print(seed, form, dict(total), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("forms", type=int, nargs="*", default=[2])
    args = parser.parse_args()
    data = executable(Path(DISC.read_text().strip()))
    for form in args.forms:
        verify(data, args.seed, form)

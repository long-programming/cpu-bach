"""Compare intermediate harmonic tables against the unmodified composer."""

import argparse
from collections import Counter
from pathlib import Path

from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R2, UC_ARM_REG_SP

from partita.planner import Stream

from .original import DISC, executable, machine
from .progression import preferences, weight
from .substitute import boundary_inputs, draw_frames, get, projection_inputs
from .verify_voicing import words


def verify(data, seed, form):
    m = machine(data, seed, form)
    total = Counter()
    pending = {}

    def read(a, n):
        return words(m.mem_read(a, 4 * n), 0, n)

    def expect(label, addr, values):
        actual = read(addr, len(values))
        if tuple(values) != actual:
            raise AssertionError((seed, form, total, label, hex(addr), values, actual))

    def check(m, pc, size, _):
        if pc == 0x20F24:
            rng = Stream(get(m, 0x57AE0))
            pending["prefs"] = preferences(rng, m.reg_read(UC_ARM_REG_R2), get(m, 0x52474))
            pending["rng"] = rng.state
        elif pc == 0x20FD4:
            if pending["rng"] != get(m, 0x57AE0) & 0xFFFFFFFF:
                raise AssertionError("preference draw state")
        elif pc == 0x20FF8:
            frame = [x if x < 1 << 31 else x - (1 << 32) for x in draw_frames(m)]
            expect("stack", m.reg_read(UC_ARM_REG_SP) - 48, frame)
            expect("preferences", 0x5320C, pending["prefs"])
            total["preferences"] += 1
        elif pc == 0x211A0:
            pending["flags"] = m.reg_read(UC_ARM_REG_R0)
        elif pc == 0x213AC:
            flags = pending["flags"]
            p = read(0x5320C, 8)
            for table, out in ((0x53554, 0x67AD0), (0x537FC, 0x67CF0)):
                for i in range(17):
                    source = get(m, 0x53554 + 40 * i)
                    row = []
                    for j, option in enumerate(read(table + 40 * i + 8, 8)):
                        if option == -1:
                            break
                        row.append(weight(source, option, i, j, flags, p))
                    if row:
                        expect("weights", out + 32 * i, row)
                    total["weights"] += len(row)
        elif pc == 0x20E48:
            pending["projection"] = projection_inputs(m)
        elif pc == 0x20F1C:
            for a, row in zip((0x53BA8, 0x53BD8, 0x53C08), pending["projection"]):
                expect("projection", a, row)
            total["projections"] += 1
        elif pc in (0x2B988, 0x2BA24):
            pending["boundary"] = boundary_inputs(m, pc)
        elif pc == 0x2BCD8:
            grades, scale, minor, reset = pending["boundary"]
            expect("boundary", 0x54700, grades)
            expect("scale", 0x54550, [scale])
            expect("minor", 0x524AC, [minor])
            if reset:
                expect("preference 14", 0x545BC, [0])
            total["boundaries"] += 1

    for pc in (
        0x20F24,
        0x20FD4,
        0x20FF8,
        0x211A0,
        0x213AC,
        0x20E48,
        0x20F1C,
        0x2B988,
        0x2BA24,
        0x2BCD8,
    ):
        m.hook_add(UC_HOOK_CODE, check, begin=pc, end=pc)
    m.reg_write(UC_ARM_REG_R0, 0xFFFFFFFF)
    m.emu_start(0xF54C, 0xFC14, timeout=240_000_000)
    if m.reg_read(UC_ARM_REG_PC) != 0xFC14:
        raise RuntimeError("Trace timeout")
    print(seed, form, dict(total), flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--seed", type=int, default=42)
    cli.add_argument("forms", nargs="*", type=int, default=[2])
    args = cli.parse_args()
    data = executable(Path(DISC.read_text().strip()))
    for form in args.forms:
        verify(data, args.seed, form)

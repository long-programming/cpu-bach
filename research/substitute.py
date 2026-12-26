"""Run the original movement controller with Python replacing three searches.

The controller supplies musical inputs. The replaced entry points are guarded
against execution. Compare the result with a separate unmodified reference run.
"""

import argparse
import struct
from collections import Counter
from pathlib import Path

from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_FP,
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R4,
    UC_ARM_REG_R5,
    UC_ARM_REG_R6,
    UC_ARM_REG_R7,
    UC_ARM_REG_SP,
)

from partita.planner import Stream

from . import verify_melody as notes
from . import verify_progression as progress
from . import verify_voicing as voices
from .harmony import boundary, chord_role
from .original import DISC, executable, machine, produce
from .progression import preferences, project, weight
from .score import assemble, decode
from .voicing import movement_key


def put(m, address, *values):
    m.mem_write(address, struct.pack(f">{len(values)}I", *(x & 0xFFFFFFFF for x in values)))


def write(m, a, values):
    m.mem_write(a, bytes(x & 255 for x in values))


def skip(m, pc, value):
    m.reg_write(UC_ARM_REG_R0, value & 0xFFFFFFFF)
    m.reg_write(UC_ARM_REG_PC, pc + 4)


def voicing(m, pc, size, counts):
    start, passage, rows, value, best = voices.inputs(m)
    best, scale, minor = voices.search(passage, rows, value, best)
    counts.update(passages=1, voicings=best.calls, voiced=best.leaves)
    if scale is not None:
        put(m, 0x54550, scale)
    put(m, 0x524AC, minor)
    put(m, 0x541D0, *best.scores, best.weakest)
    w = passage.width
    # Each improved slot stores 16 harmonic units plus the next attack.
    for slot, snapshot in best.saved.items():
        dest = 1024 // w + 17 * (slot + 3)
        for v in range(8):
            base = voices.GRID + v * voices.STRIDE
            buf = m.mem_read(base + start * w, 16 * w + 1)
            if v < 4:
                row = snapshot[v]
                buf[: len(row)] = bytes(x & 255 for x in row)
            if 0 < buf[0] < 128 and not buf[1]:
                buf[1] = 255
            m.mem_write(base + dest * w, bytes(buf[: 16 * w + 1]))
        for base, stride in [
            (0x60AA0, 16),
            (0x6010C, 4),
            (0x5FC3C, 1),
            (0x5FEA4, 1),
            (0x63A84, 4),
            (0x630F0, 4),
            (0x64418, 1),
        ]:
            m.mem_write(base + stride * dest, bytes(m.mem_read(base + stride * start, 17 * stride)))
    for v, row in enumerate(rows):
        write(m, voices.GRID + v * voices.STRIDE + start * w, row)
    skip(m, pc, value)


def melody(m, pc, size, counts):
    c, mem, ptr, value = notes.inputs(m)
    result = notes.search(c, *mem, value)
    counts.update(windows=1, melodies=c.visits, trials=c.rng.draws, endpoints=c.leaves)
    for a, row in zip(ptr, mem):
        write(m, a, row)
    put(m, 0x57AE0, c.rng.state)
    for a, n in [(0x57ADC, c.rng.draws), (0x54548, c.leaves)]:
        put(m, a, int.from_bytes(m.mem_read(a, 4), "big") + n)
    put(m, 0x54684, *c.maxima, int(c.complete))
    put(m, 0x524AC, c.minor)
    v, t, w = c.voice, c.first, c.width
    write(m, voices.GRID + v * voices.STRIDE + t, c.grid[v][t : t + w])
    write(m, 0x546B8 + 9 * v, c.scratch[v])
    put(m, 0x69158 + 4 * (t - c.start), *(c.moves[j - c.start] for j in range(t, t + w)))
    skip(m, pc, result)


def get(m, addr):
    return int.from_bytes(m.mem_read(addr, 4), "big", signed=True)


def progress_hooks(m, counts):
    """Suspend a Python branch while the controller sets up a voicing."""

    def begin(m, pc, size, _):
        nonlocal s, stream, resume, initial
        p, s, args = progress.inputs(m)
        stream = progress.search(p, s, *args)
        initial = s.leaves
        resume = pc + 4
        counts.update(plans=1)
        advance(m, pc, size, _)

    def advance(m, pc, size, _):
        s.stop = get(m, 0x531BC)
        candidate = next(stream, None)
        for a, row in progress.fields(s).items():
            put(m, a, *row)
        if candidate is None:
            counts.update(branches=s.visits, progressions=s.leaves - initial)
            m.reg_write(UC_ARM_REG_PC, resume)
        else:
            counts.update(callbacks=1)
            m.reg_write(UC_ARM_REG_R0, candidate & 0xFFFFFFFF)
            m.reg_write(UC_ARM_REG_LR, 0x21EB4)
            m.reg_write(UC_ARM_REG_PC, 0x233E4)

    s = stream = resume = initial = None
    for pc in progress.CALLS:
        m.hook_add(UC_HOOK_CODE, begin, begin=pc, end=pc)
    m.hook_add(UC_HOOK_CODE, advance, begin=0x21EB4, end=0x21EB4)


def draw_frames(m):
    """Stack residue from the last bounded draw and its nested RNG update.

    The original caller later reuses part of this storage as rhythm data
    (0x28840). The two ARM stack frames matter even after both returns.
    """
    sp = m.reg_read(UC_ARM_REG_SP)
    return (
        sp - 4,
        sp - 32,
        0x4AD94,
        0x4ADFC,
        3,
        m.reg_read(UC_ARM_REG_R4),
        m.reg_read(UC_ARM_REG_R5),
        m.reg_read(UC_ARM_REG_R6),
        m.reg_read(UC_ARM_REG_FP),
        sp,
        0x20F5C,
        0x4AD78,
    )


def draw_preferences(m, pc, size, counts):
    rng = Stream(get(m, 0x57AE0))
    values = preferences(rng, m.reg_read(UC_ARM_REG_R5), get(m, 0x52474))
    put(m, 0x5320C, *values)
    put(m, 0x57ADC, get(m, 0x57ADC) + rng.draws, rng.state)
    put(m, m.reg_read(UC_ARM_REG_SP) - 48, *draw_frames(m))
    m.reg_write(UC_ARM_REG_R7, 8)
    counts.update(preferences=1)
    m.reg_write(UC_ARM_REG_PC, 0x20FF0)


def make_weights(m, pc, size, counts):
    flags = m.reg_read(UC_ARM_REG_R0)
    p = voices.words(m.mem_read(0x5320C, 32), 0, 8)
    for table, out in ((0x53554, 0x67AD0), (0x537FC, 0x67CF0)):
        for i in range(17):
            source = get(m, 0x53554 + 40 * i)
            row = []
            for j, option in enumerate(voices.words(m.mem_read(table + 40 * i + 8, 32), 0, 8)):
                if option == -1:
                    break
                row.append(weight(source, option, i, j, flags, p))
            if row:
                put(m, out + 32 * i, *row)
            counts.update(weights=len(row))
    m.reg_write(UC_ARM_REG_PC, m.reg_read(UC_ARM_REG_LR))


def projection_inputs(m):
    def many(a, n):
        return voices.words(m.mem_read(a, 4 * n), 0, n)

    grades, chords, tags = project(
        many(0x53B3C, 9), many(0x53B60, 9), many(0x53B84, 9), many(0x53BD8, 12), many(0x53C08, 12)
    )
    return grades, chords, tags


def projection(m, pc, size, counts):
    grades, chords, tags = projection_inputs(m)
    put(m, 0x53BA8, *grades, *chords, *tags)
    counts.update(projections=1)
    m.reg_write(UC_ARM_REG_PC, 0x20F1C)


def boundary_inputs(m, pc):
    def one(a):
        return get(m, a)

    def many(a, n):
        return voices.words(m.mem_read(a, 4 * n), 0, n)

    def char(a):
        return int.from_bytes(m.mem_read(a, 1), "big", signed=True)

    key, _, span, width = many(0x52470, 4)
    voice = one(0x54604)
    tick = m.reg_read(UC_ARM_REG_R4) + width
    start = m.reg_read(UC_ARM_REG_R5)
    unit = tick // width
    prior, chord = many(0x6010C + 4 * (unit - 1), 2)
    ref = one(0x546B4)
    reference = None
    if pc == 0x2B988:
        base, chords = many(0x53BA8, 12), many(0x53BD8, 12)
        scale, minor = one(0x54550), one(0x524AC)
    else:
        base, chords = (0,) * 12, (chord,) * 12
        scale, minor = movement_key(chord, char(0x5FEA4 + unit), one(0x524AC))
        if ref != -1:
            pitch = char(voices.GRID + voices.STRIDE * voice + ref * width)
            reference = chord_role(pitch, one(0x6010C + 4 * ref))
    grades = boundary(
        chords=chords,
        base=base,
        key=key,
        voice=voice,
        elapsed=(tick - start) // width,
        span=span,
        changed=prior != chord,
        flags=one(0x5460C),
        enabled=one(0x525DC),
        earlier=one(0x60AA0 + 16 * voice + 4 * (unit - 1)),
        reference=reference,
        match=one(0x545C4),
        fixed=one(0x5462C + 4 * width) if one(0x5461C) & 1 else 0,
        sounding=[char(voices.GRID + voices.STRIDE * v + tick) for v in range(8)],
        doubling=one(0x545C8),
        scale=scale,
    )
    return grades, scale, minor, max(base) > -9999


def boundary_table(m, pc, size, counts):
    grades, scale, minor, reset = boundary_inputs(m, pc)
    put(m, 0x54550, scale)
    put(m, 0x524AC, minor)
    if reset:
        put(m, 0x545BC, 0)
    put(m, 0x54700, *grades)
    counts.update(boundaries=1)
    m.reg_write(UC_ARM_REG_PC, 0x2BCD8)


def guard(m, pc, size, _):
    raise AssertionError(f"Replaced search executed at {pc:x}")


def compare(
    data,
    seed,
    form,
    home=None,
    *,
    include_harmony=True,
    rebuild_weights=False,
    verbose=True,
    replace_controller=False,
    replace_sections=False,
):
    if replace_controller and form not in (0, 2):
        raise ValueError("Select Fugue or Prelude & fugue for the controller check")
    counts = Counter()

    def movement(data, seed, form, home):
        m = machine(data, seed, form)
        hooks = [
            (0x23460, voicing),
            (0x286A0, melody),
            (0x234FC, guard),
            (0x293E0, guard),
        ]
        if include_harmony:
            progress_hooks(m, counts)
            hooks.extend(
                [
                    (0x20E48, projection),
                    (0x2B988, boundary_table),
                    (0x2BA24, boundary_table),
                    (0x214D4, guard),
                ]
            )
        if rebuild_weights:
            hooks.extend([(0x20F3C, draw_preferences), (0x211A0, make_weights)])
        for pc, fn in hooks:
            m.hook_add(UC_HOOK_CODE, fn, counts, begin=pc, end=pc)
        kind = int.from_bytes(m.mem_read(0x52474, 4), "big")
        m.reg_write(UC_ARM_REG_R0, 0xFFFFFFFF if home is None else home)
        if replace_sections:
            from .verify_section import install

            task_counts = install(m)
        if replace_controller and form == 2:
            from .verify_controller import direct

            direct(m)
        else:
            m.emu_start(0xF54C, 0xFC14, timeout=240_000_000)
        if m.reg_read(UC_ARM_REG_PC) != 0xFC14:
            raise RuntimeError("Substitution timeout")
        if replace_sections:
            counts.update(task_counts)
        return decode(m.mem_read, seed, kind)

    actual = assemble(movement, data, seed, form, home)
    expected = produce(data, seed, form, home)
    if actual != expected:
        for x, y in zip(actual["trace"], expected["trace"]):
            for k in x:
                if x[k] != y[k]:
                    print(k, str(x[k])[:100], str(y[k])[:100])
        raise AssertionError((seed, form, counts))
    attacks = len(actual["score"]["notes"])
    if verbose:
        print(seed, form, dict(counts), attacks, "attacks matched", flush=True)
    return counts, attacks, [r["grid_sha256"] for r in actual["trace"]]


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--seed", type=int, default=42)
    cli.add_argument(
        "--notes-only",
        action="store_true",
        help="Leave harmonic planning and boundary tables to the controller",
    )
    cli.add_argument(
        "--rebuild-weights",
        action="store_true",
        help="Also draw harmonic preferences and compute transition weights in Python",
    )
    cli.add_argument(
        "--sections",
        action="store_true",
        help="Schedule individual voice searches in Python",
    )
    cli.add_argument(
        "--controller",
        action="store_true",
        help="Also replace the fugue director and its coda in Python",
    )
    cli.add_argument("--all", action="store_true", help="Test all 16 menu selections")
    cli.add_argument("forms", nargs="*", type=int, metavar="FORM")
    args = cli.parse_args()
    if args.all and args.forms:
        cli.error("Choose either --all or individual forms")
    forms = range(16) if args.all else args.forms or (2,)
    if not all(0 <= f < 16 for f in forms):
        cli.error("Forms are numbered 0 to 15")
    data = executable(Path(DISC.read_text().strip()))
    for form in forms:
        compare(
            data,
            args.seed,
            form,
            include_harmony=not args.notes_only,
            rebuild_weights=args.rebuild_weights,
            replace_controller=args.controller,
            replace_sections=args.sections,
        )

"""Check the subject after inflection and the direct answer of long subjects."""

import struct

from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_SP

from .entry_sweep import generate, main
from .original import machine
from .verify_subject import image
from .verify_voicing import GRID, STRIDE, words


def verify(
    f,
    record,
    link=None,
    decisions=None,
    entry=None,
    after_link=None,
    partner=None,
    filled=None,
    final=None,
):
    seed, initial, tempo = record[:3]
    n, w, v = f.span, f.width, f.voice
    m = machine(image(), seed, 2)

    def read(a, count=1):
        return words(m.mem_read(a, 4 * count), 0, count)

    def check(name, actual, expected):
        if actual != expected:
            raise AssertionError((seed, name, actual, expected))

    def check_part(start, length, voice, notes, chords, rhythms, marks):
        size = length * w + 1
        addr = GRID + STRIDE * voice + start * w
        check("line", struct.unpack(f"{size}b", m.mem_read(addr, size)), notes)
        check("chords", read(0x6010C + start * 4, length + 1), chords)
        masks = read(0x60AA0 + start * 16 + voice * 4, length * 4 + 1)[::4]
        check("rhythm", tuple(min(x, 1 << w) for x in masks), rhythms)
        check("marks", read(0x630F0 + start * 4, length + 1), marks)

    seen = []

    def capture(m, pc, size, _):
        if pc == 0x13AFC and seen[-1:] != [0xE0C4]:
            return
        seen.append(pc)
        state = read(0x57AE0)[0] & 0xFFFFFFFF
        if pc == 0x11280:
            check("pulse", read(0x5246C)[0], tempo)
            check("stream", state, initial)
            check_part(0, n, v, *record[3:7])
            if n != 8:
                m.emu_stop()
        elif pc == 0x134CC:
            check("bridge stream", state, after_link)
            check("bridge failure", bool(read(0x54554)[0]), not decisions[-1].accepted)
            marks = link.marks[:-1] + [entry.marks[0]]
            check_part(
                n, 2, v, tuple(link.grid[v]), tuple(link.chords), tuple(link.rhythms), tuple(marks)
            )
        elif pc == 0x1365C:
            check("transfer", read(m.reg_read(UC_ARM_REG_SP), 3), (n, entry.shift, entry.key))
        elif pc == 0x13660:
            check("answer stream", state, after_link)
            check_part(n + 2, n, entry.voice, entry.notes, entry.chords, entry.rhythms, entry.marks)
        elif pc == 0xE0C4:
            check("partner stream", state, partner.rng.state)
            check("filled", bool(read(0x54554)[0]), not filled)
            check_part(n + 2, n, v, *record[-5:-1])
        elif pc == 0x13AFC:
            for i, notes in enumerate(final):
                addr = GRID + STRIDE * i + (n + 2) * w
                check(
                    "joint inflection",
                    struct.unpack(f"{len(notes)}b", m.mem_read(addr, len(notes))),
                    notes,
                )
            check("final stream", state, partner.rng.state)
            m.emu_stop()

    checkpoints = [0x11280]
    if n == 8:
        checkpoints.extend([0x134CC, 0x1365C, 0x13660, 0xE0C4, 0x13AFC])
    for pc in checkpoints:
        m.hook_add(UC_HOOK_CODE, capture, begin=pc, end=pc)
    m.reg_write(UC_ARM_REG_R0, 0xFFFFFFFF)
    m.emu_start(0xF54C, 0xFD28, timeout=30_000_000)
    check("checkpoints", seen, checkpoints)


def attempt(seed):
    try:
        return generate(seed, verify)
    except Exception as exc:
        return seed, repr(exc)


if __name__ == "__main__":
    main(attempt, __doc__)

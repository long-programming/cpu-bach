"""Check the subject after inflection and the first answering pair."""

import struct

from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_SP

from .entry_sweep import generate, main
from .original import machine
from .verify_subject import image
from .verify_voicing import GRID, STRIDE, words


def verify(f, record):
    seed = f.seed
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

    checkpoints = [0x11280]
    if record["trial"]:
        checkpoints.extend([0x24928, 0x11348 if not v else 0x11910])
    if "link" in record:
        checkpoints.extend([0x134CC, 0x1365C, 0x13660, 0xE0C4, 0x13AFC])
    seen = []

    def pair(start, lines):
        for i, notes in enumerate(lines):
            addr = GRID + STRIDE * i + start * w
            check("pair", struct.unpack(f"{len(notes)}b", m.mem_read(addr, len(notes))), notes)

    def capture(m, pc, size, _):
        if pc != checkpoints[len(seen)]:
            return
        seen.append(pc)
        state = read(0x57AE0)[0] & 0xFFFFFFFF
        if pc == 0x11280:
            check("pulse", read(0x5246C)[0], record["pulse"])
            check("stream", state, record["state"])
            check_part(0, n, v, *record["opening"])
        elif pc == 0x24928:
            stream, exact, lines, chords, keys, marks, partner, lead = record["trial"]
            check("trial stream", state, stream)
            check("trial status", read(0x540E0)[0], int(not exact))
            check("trial keys", struct.unpack(f"{n + 1}b", m.mem_read(0x5FEA4 + n, n + 1)), keys)
            check_part(n, n, v, lines[v], chords, partner, marks)
            check_part(n, n, 1 - v, lines[1 - v], chords, lead, marks)
        elif pc in (0x11348, 0x11910):
            check("acceptance", m.reg_read(UC_ARM_REG_R0), n * int(record["trial"][1]))
            if record["trial"][1]:
                pair(n, record["final"])
        elif pc == 0x134CC:
            stream, notes, chords, rhythms, marks = record["link"]
            check("bridge stream", state, stream)
            check("bridge failure", bool(read(0x54554)[0]), not record["connected"])
            check_part(n, 2, v, notes, chords, rhythms, marks[:-1] + record["answer"][-1][:1])
        elif pc == 0x1365C:
            voice, key, shift, *_ = record["answer"]
            check("transfer", read(m.reg_read(UC_ARM_REG_SP), 3), (n, shift, key))
        elif pc == 0x13660:
            check("answer stream", state, record["link"][0])
            check_part(n + 2, n, 1 - v, *record["answer"][3:])
        elif pc == 0xE0C4:
            check("partner stream", state, record["end"])
            check("filled", bool(read(0x54554)[0]), not record["filled"])
            check_part(n + 2, n, v, *record["partner"])
        elif pc == 0x13AFC:
            pair(n + 2, record["final"])
        if seen == checkpoints:
            check("final stream", state, record["end"])
            m.emu_stop()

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

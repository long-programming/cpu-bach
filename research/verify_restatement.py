"""Check the complete fugue prefix through the first transposed return against the US worker."""

import struct

from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_R4,
)

from .original import machine
from .restatement_sweep import generate, main
from .verify_subject import image
from .verify_voicing import GRID, STRIDE, words


def verify(seed, *, playback=False, home=None):
    result = generate(seed, playback=playback, home=home)
    m = machine(image(), seed, 2)
    w, start, n = result["width"], result["start"], result["span"]
    active = False
    flags = None
    strict = False
    done = False
    trials = []

    def read(address, count=1):
        return words(m.mem_read(address, count * 4), 0, count)

    def signed(address, n):
        return struct.unpack(f"{n}b", m.mem_read(address, n))

    def check(name, actual):
        if result[name] != actual:
            raise AssertionError((name, result[name], actual))

    def capture(m, pc, *_):
        nonlocal active, done, flags, voice, unit, strict
        if pc == 0xFDC4:
            active = True
            check("start", read(0x52E08)[0])
            check("before", read(0x57AE0)[0] & 0xFFFFFFFF)
        elif not active:
            return
        elif pc == 0xFDC8:
            check("duet", tuple(signed(GRID + STRIDE * i + start * w, n * w + 1) for i in range(4)))
        elif pc == 0x27688:
            if not trials:
                check(
                    "transferred",
                    (read(0x6010C + start * 4, n + 1), signed(GRID + start * w, n * w + 1)),
                )
            flags = read(0x54580)[0]
            voice = m.reg_read(UC_ARM_REG_R2)
            unit = m.reg_read(UC_ARM_REG_R3)
        elif pc == 0x28E98:
            length = read(0x52478)[0]
            trial = (
                voice,
                flags,
                read(0x57AE0)[0] & 0xFFFFFFFF,
                signed(GRID + STRIDE * voice + unit * w, length * w + 1),
            )
            if len(trials) >= len(result["trials"]):
                raise AssertionError(("extra", len(trials), trial))
            expected = result["trials"][len(trials)]
            if trial != expected:
                raise AssertionError(("trial", len(trials), expected, trial))
            if not trials:
                check("filled", not read(0x54554)[0])
            strict |= flags == 7 and not read(0x54554)[0]
            trials.append(trial)
        else:
            check("trials", tuple(trials))
            check("strict", strict)
            check("state", read(0x57AE0)[0] & 0xFFFFFFFF)
            check("span", read(0x52E08)[0] - start)
            check("keys", signed(0x5FEA4 + start, n + 1))
            check("marks", read(0x630F0 + start * 4, n + 1))
            check("chords", read(0x6010C + start * 4, n + 1))
            check("indices", signed(0x5FC3C + start, n))
            masks = tuple(
                tuple(min(x, 1 << w) for x in read(0x60AA0 + start * 16 + v * 4, 4 * n + 1)[::4])
                for v in range(4)
            )
            check("rhythms", masks)
            for i, line in enumerate(result["opening"]):
                actual = signed(GRID + STRIDE * i, (start + n) * w + 1)
                if actual != line:
                    diff = [
                        (j, x, y)
                        for j, (x, y) in enumerate(zip(line, actual, strict=True))
                        if x != y
                    ]
                    raise AssertionError(("opening", i, diff[:5]))
            done = True
            m.emu_stop()

    voice = unit = None
    for pc in (0xFDC4, 0xFDC8, 0x27688, 0x28E98, 0xFE18):
        m.hook_add(UC_HOOK_CODE, capture, begin=pc, end=pc)
    if playback:
        enable_startup(m)
    m.reg_write(UC_ARM_REG_R0, 0xFFFFFFFF if home is None else home)
    m.emu_start(0xF54C, 0xFC14, timeout=30_000_000)
    if not done:
        raise AssertionError("Missing end of restatement")
    if playback:
        check("flags", signed(0x5741C, 16))
        check("choice", read(0x57418)[0])
    return result


def enable_startup(m):
    """Run the original player's draw loop, leaving hardware services stubbed.

    The worker normally returns at 0x40470. Enter just the random choices
    and return via the saved caller address, bypassing the stack epilogue.
    """
    saved = None

    def redirect(m, pc, *_):
        nonlocal saved
        if pc == 0x40470:
            saved = m.reg_read(UC_ARM_REG_R4), m.reg_read(UC_ARM_REG_LR)
            m.reg_write(UC_ARM_REG_PC, 0x40704)
        else:
            register, caller = saved
            m.reg_write(UC_ARM_REG_R4, register)
            m.reg_write(UC_ARM_REG_LR, caller)
            m.reg_write(UC_ARM_REG_PC, caller)

    for pc in (0x40470, 0x40748):
        m.hook_add(UC_HOOK_CODE, redirect, begin=pc, end=pc)


def attempt(seed, *, playback=False):
    try:
        return verify(seed, playback=playback)
    except Exception as exc:
        return seed, repr(exc)


if __name__ == "__main__":
    main(attempt, __doc__)

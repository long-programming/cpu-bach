"""Check the complete fugue prefix through the episode after the transposed return against the US worker."""

import struct

from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R2, UC_ARM_REG_R3

from .development_sweep import generate, main
from .original import machine
from .verify_restatement import enable_startup
from .verify_subject import image
from .verify_voicing import GRID, STRIDE, words

ROUTES = {
    0xE114: "exchange",
    0x25BA4: "relay",
    0x44B18: "chain",
    0x24D24: "free",
    0x44258: "fifths",
    0x44768: "dominants",
}


def verify(seed, *, playback=False, home=None):
    result = generate(seed, playback=playback, home=home)
    m = machine(image(), seed, 2)
    w, start, n = result["width"], result["start"], result["span"]
    active = False
    routes = []
    scores = ()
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
        nonlocal active, done, scores, voice, unit
        if pc == 0xFE44:
            active = True
            check("start", read(0x52E08)[0])
            check("before", read(0x57AE0)[0] & 0xFFFFFFFF)
        elif not active:
            return
        elif pc in ROUTES:
            routes.append(ROUTES[pc])
        elif pc == 0x22C54:
            if not routes or routes[-1] not in ("free", "fifths", "dominants"):
                return
            scores = tuple(v for v in read(0x541D0, 3) if v != -9999)
        elif pc == 0x27688:
            voice = m.reg_read(UC_ARM_REG_R2)
            unit = m.reg_read(UC_ARM_REG_R3)
        elif pc == 0x28E98:
            length = read(0x52478)[0]
            trial = (
                voice,
                length,
                read(0x57AE0)[0] & 0xFFFFFFFF,
                not read(0x54554)[0],
                signed(GRID + STRIDE * voice + unit * w, length * w + 1),
            )
            if len(trials) >= len(result["trials"]):
                raise AssertionError(("extra", len(trials), trial))
            expected = result["trials"][len(trials)]
            if trial != expected:
                raise AssertionError(("trial", len(trials), expected, trial))
            trials.append(trial)
        else:
            check("trials", tuple(trials))
            check("route", routes[-1])
            check("abandoned", routes[0] == "chain" and len(routes) > 1)
            check("scores", scores)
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
                    raise AssertionError(("opening", routes, i, diff[:5]))
            done = True
            m.emu_stop()

    voice = unit = None
    for pc in (0xFE44, *ROUTES, 0x22C54, 0x27688, 0x28E98, 0xFE48):
        m.hook_add(UC_HOOK_CODE, capture, begin=pc, end=pc)
    if playback:
        enable_startup(m)
    m.reg_write(UC_ARM_REG_R0, 0xFFFFFFFF if home is None else home)
    m.emu_start(0xF54C, 0xFC14, timeout=30_000_000)
    if not done:
        raise AssertionError("Missing end of episode")
    if playback:
        check("flags", signed(0x5741C, 16))
        check("choice", read(0x57418)[0])
    return result


def attempt(seed, *, playback=False):
    try:
        return verify(seed, playback=playback)
    except Exception as exc:
        return seed, repr(exc)


if __name__ == "__main__":
    main(attempt, __doc__)

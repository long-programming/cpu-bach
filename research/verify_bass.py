"""Compare the third fugue entry with the US offline worker."""

import struct

from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R2

from .bass_sweep import generate, main
from .original import machine
from .verify_subject import image
from .verify_voicing import GRID, STRIDE, words


def verify(seed):
    result = generate(seed)
    m = machine(image(), seed, 2)
    start = result["start"]
    w = result["width"]
    seen = []
    n = result["span"]
    first = 0x11D30 if result["route"] == "episode" else 0x11858
    checkpoints = [first, 0x247C8, 0x13A80, 0x13AFC]

    def read(a, n=1):
        return words(m.mem_read(a, 4 * n), 0, n)

    def check(name, actual):
        if result[name] != actual:
            raise AssertionError((name, result[name], actual))

    def lines():
        count = n * w + 1
        return tuple(
            struct.unpack(f"{count}b", m.mem_read(GRID + v * STRIDE + w * start, count))
            for v in range(4)
        )

    def capture(m, pc, size, _):
        if not seen and pc != first:
            return
        seen.append(pc)
        state = read(0x57AE0)[0] & 0xFFFFFFFF
        if pc == first:
            check("before", state)
            check("start", read(0x52E08)[0])
            check("span", m.reg_read(UC_ARM_REG_R2))
            return
        if pc == 0x247C8:
            check("strict", not read(0x540E0)[0])
            check("middle", state)
            check("variation", lines())
            return
        if pc == 0x13A80:
            return
        check("lines", lines())
        check("indices", struct.unpack(f"{n}b", m.mem_read(0x5FC3C + start, n)))
        check("state", state)
        check("chords", read(0x6010C + 4 * start, n + 1))
        check("marks", read(0x630F0 + 4 * start, n + 1))
        check("keys", struct.unpack(f"{n + 1}b", m.mem_read(0x5FEA4 + start, n + 1)))
        masks = tuple(
            tuple(min(x, 1 << w) for x in read(0x60AA0 + start * 16 + v * 4, n * 4 + 1)[::4])
            for v in range(4)
        )
        check("rhythms", masks)
        length = (start + n) * w + 1
        for i, line in enumerate(result["opening"]):
            actual = struct.unpack(f"{length}b", m.mem_read(GRID + i * STRIDE, length))
            if actual != line:
                diff = [
                    (j // w, j % w, x, y) for j, (x, y) in enumerate(zip(line, actual)) if x != y
                ]
                raise AssertionError(("opening", result["route"], n, i, diff[:5]))
        m.emu_stop()

    def finish(m, pc, size, _):
        if not seen or seen[-1] != 0x13A80:
            return
        check("filled", not read(0x54554)[0])
        seen.append(pc)

    m.hook_add(UC_HOOK_CODE, finish, begin=0x28E98, end=0x28E98)
    for pc in checkpoints:
        m.hook_add(UC_HOOK_CODE, capture, begin=pc, end=pc)
    m.reg_write(UC_ARM_REG_R0, 0xFFFFFFFF)
    m.emu_start(0xF54C, 0xFD28, timeout=30_000_000)
    if seen != checkpoints[:3] + [0x28E98, 0x13AFC]:
        raise AssertionError(seen)
    return result


def attempt(seed):
    try:
        return verify(seed)
    except Exception as exc:
        return seed, repr(exc)


if __name__ == "__main__":
    main(attempt, __doc__)

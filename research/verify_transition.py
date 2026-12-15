"""Compare the first return on every route with the US offline worker."""

import struct

from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R2

from .original import machine
from .transition_sweep import generate, main
from .verify_subject import image
from .verify_voicing import GRID, STRIDE, words


def verify(seed):
    result = generate(seed)
    m = machine(image(), seed, 2)
    start = result["start"]
    w = result["width"]
    seen = []
    n = len(result["chords"]) - 1
    episode = result["route"] == "episode"
    first, last = (0x25BA4, 0x25D84) if episode else (0x11510 if n != 2 else 0x1175C, 0x13AFC)

    def read(a, n=1):
        return words(m.mem_read(a, 4 * n), 0, n)

    def check(name, actual):
        if result[name] != actual:
            raise AssertionError((name, result[name], actual))

    def capture(m, pc, size, _):
        if pc == 0x13AFC and not seen:
            return
        seen.append(pc)
        state = read(0x57AE0)[0] & 0xFFFFFFFF
        if pc == first:
            check("before", state)
            if episode:
                check("start", m.reg_read(UC_ARM_REG_R2))
                check("source", read(0x55658)[0])
            else:
                check("start", read(0x52E08)[0])
                if n != m.reg_read(UC_ARM_REG_R2):
                    raise AssertionError("Unexpected length")
            return
        if episode:
            check("relaxed", read(0x540E0)[0])
        check("state", state)
        check("chords", read(0x6010C + 4 * start, n + 1))
        check("marks", read(0x630F0 + 4 * start, n + 1))
        check("keys", struct.unpack(f"{n + 1}b", m.mem_read(0x5FEA4 + start, n + 1)))
        count = n * w + 1
        check(
            "lines",
            tuple(
                struct.unpack(f"{count}b", m.mem_read(GRID + v * STRIDE + w * start, count))
                for v in range(2)
            ),
        )
        check(
            "rhythms", tuple(read(0x60AA0 + start * 16 + v * 4, n * 4 + 1)[::4] for v in range(2))
        )
        m.emu_stop()

    for pc in (first, last):
        m.hook_add(UC_HOOK_CODE, capture, begin=pc, end=pc)
    m.reg_write(UC_ARM_REG_R0, 0xFFFFFFFF)
    m.emu_start(0xF54C, 0xFD28, timeout=30_000_000)
    if seen != [first, last]:
        raise AssertionError(seen)
    return result


def attempt(seed):
    try:
        return verify(seed)
    except Exception as exc:
        return seed, repr(exc)


if __name__ == "__main__":
    main(attempt, __doc__)

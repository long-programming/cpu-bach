"""Check rhythm patterns, copies and metrical adjustments with the US disc."""

from pathlib import Path

from unicorn.arm_const import UC_ARM_REG_R2

from partita.planner import Stream

from .check import Arm
from .original import DISC, executable
from .rhythm import bank, entrance, initial_mask, repetition, vary


def verify(data):
    arm = Arm(data)
    arm.m.mem_write(0, arm.image)
    arm.run(0x22360, 0)

    def check(label, actual, expected):
        if actual != expected:
            raise AssertionError((label, actual, expected))

    def state(rng):
        check("stream", arm.words(0x57ADC, 2), (rng.draws, rng.state))

    def reset(seed):
        arm.put(0x57ADC, 0)
        arm.put(0x57AE0, seed)
        return Stream(seed)

    for width in (3, 4, 6):
        for length in (4, 6):
            arm.put(0x5247C, width)
            arm.put(0x52E28, length)
            for bits in range(1 << width):
                check(("initial", bits), arm.run(0x27EA0, bits), initial_mask(bits, width, length))
    for v, reg in enumerate((48, 40, 32, 24)):
        arm.put(0x52484 + 4 * v, reg)
        for chord in [root + flag for root in range(12) for flag in (0, 32, 64, 112)]:
            arm.put(0x6010C, chord)
            for allow in range(2):
                arm.m.reg_write(UC_ARM_REG_R2, allow)
                check(
                    ("pitch", chord, v, allow),
                    arm.run(0x27DE0, v, 0),
                    entrance(reg, chord, v, allow),
                )
    print("176 entrance masks and 384 starting pitches matched")
    for seed in range(256):
        for depth in (2, 3, 4):
            rng = reset(seed)
            expected = repetition(rng, depth)
            arm.run(0x40184, depth)
            check((seed, depth), arm.words(0x72264, 1 << depth), tuple(expected))
            state(rng)
            if depth == 3:
                span, period = (6, 3) if seed % 2 else (8, 4)
                arm.put(0x52478, span)
                arm.put(0x52480, period)
                arm.run(0x3FFC8, 0)
                check(("meter", seed), arm.words(0x72264, 8), tuple(vary(expected, period, span)))
    print("768 repetition rows and 256 meter adjustments matched")
    for seed in range(256):
        for width in (3, 4, 6):
            rng = reset(seed)
            mask = (255, 5, 45, 25)[seed % 4]
            direction = (-2, -1, 0, 1)[(seed // 4) % 4]
            kind = 11 if seed % 5 == 0 else 7
            phases = (8, 2, 6, 4, 7, 3)
            for addr, value in [
                (0x52474, kind),
                (0x5247C, width),
                (0x52E24, mask),
                (0x54568, direction),
            ]:
                arm.put(addr, value)
            for i, w in enumerate(phases):
                arm.put(0x57760 + 4 * i, w)
            expected = bank(rng, width, mask, phases, direction, kind)
            arm.run(0x26D6C, 0)
            for i, row in enumerate(expected):
                check((seed, width, direction, i), arm.words(0x69018 + 40 * i, 9), row)
            state(rng)
    print("768 rhythm banks matched including generator state")


if __name__ == "__main__":
    verify(executable(Path(DISC.read_text().strip())))

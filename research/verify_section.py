"""Substitute the Python section scheduler while retaining task bodies on ARM."""

import struct
from collections import Counter

from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R4,
    UC_ARM_REG_R5,
    UC_ARM_REG_SP,
)

from .section import Section, schedule

# Each body returns at the end of its pass, before the original loop increment.
BODIES = {
    "theme": 0x12F2C,
    "borrow": 0x136A4,
    "lead": 0x13934,
    "line": 0x13A0C,
    "accompany": 0x13A48,
    "extend": 0x12E84,
}


def install(m):
    streams = {}
    counts = Counter()

    def construct(m, pc, size, _):
        # Enter after the calling convention has saved the first four arguments.
        # Preserve word 2, which neither constructor owns.
        short = pc == 0x12628
        sp = m.reg_read(UC_ARM_REG_SP)
        args = struct.unpack(">4i", m.mem_read(sp + 40, 16))
        extra = struct.unpack(
            ">2i" if short else ">3i", m.mem_read(sp + 56, 8 if short else 12)
        )
        cursor = int.from_bytes(m.mem_read(0x52E08, 4), "big", signed=True)
        item = Section.make(*args[:3], cursor, args[3], *extra)
        index = int.from_bytes(m.mem_read(0x52E3C, 4), "big")
        if index >= 64:
            m.mem_write(0x526B0, struct.pack(">I", 1))
            index = 63
        addr = 0x66A30 + 52 * index
        m.mem_write(0x52E08, struct.pack(">i", item.start))
        m.mem_write(addr, struct.pack(">2i", item.key, item.goal))
        m.mem_write(addr + 12, struct.pack(">10i", item.span, item.start, *item.voices))
        m.mem_write(0x52E3C, struct.pack(">i", index + 1))
        counts["constructed"] += 1
        m.reg_write(UC_ARM_REG_R0, index)
        m.reg_write(UC_ARM_REG_PC, 0x127B0 if short else 0x12964)

    for pc in (0x12628, 0x127C8):
        m.hook_add(UC_HOOK_CODE, construct, begin=pc, end=pc)

    def advance(m, pc, size, _):
        sp = m.reg_read(UC_ARM_REG_SP)
        if pc == 0x12E7C:
            number = m.reg_read(UC_ARM_REG_R4)
            voices = struct.unpack(">8i", m.mem_read(0x66A30 + 52 * number + 20, 32))
            active = max(
                (i + 1 for i, code in enumerate(voices) if code != -1), default=0
            )
            if voices[0] != 80:
                m.mem_write(sp + 4, struct.pack(">I", active))
            streams[sp] = schedule(voices)
            counts["sections"] += 1
        task = next(streams[sp], None)
        if task is None:
            del streams[sp]
            m.reg_write(UC_ARM_REG_PC, 0x13A8C)
            return
        counts[task.operation] += 1
        if task.operation == "extend":
            del streams[sp]
        else:
            m.reg_write(UC_ARM_REG_R5, task.voice)
            if task.operation in ("line", "accompany"):
                m.mem_write(sp, struct.pack(">I", task.instruction))
        m.reg_write(UC_ARM_REG_PC, BODIES[task.operation])

    for pc in (0x12E7C, 0x13668, 0x138D8, 0x13974, 0x13A88):
        m.hook_add(UC_HOOK_CODE, advance, begin=pc, end=pc)
    return counts

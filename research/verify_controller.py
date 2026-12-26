"""Replace the US fugue controller and coda with Python during a full run."""

import struct
from pathlib import Path

from unicorn import UC_HOOK_BLOCK
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_SP

from partita.planner import Stream

from .controller import fugue
from .original import DISC, executable, machine, movement
from .score import decode


def word(address):
    return property(lambda s: s.get(address), lambda s, x: s.put(address, x))


class Lane:
    def __init__(self, m, address, size=4):
        self.m, self.address, self.size = m, address, size

    def __getitem__(self, i):
        return int.from_bytes(
            self.m.mem_read(self.address + i * self.size, self.size),
            "big",
            signed=self.size == 4,
        )

    def __setitem__(self, i, value):
        self.m.mem_write(
            self.address + i * self.size,
            value.to_bytes(self.size, "big", signed=self.size == 4),
        )


def routine(address):
    def run(self, *args):
        return self.call(address, *args)

    return run


class Backend:
    """Only the leaf and passage operations may execute inside the guest."""

    at = word(0x52E08)
    home = word(0x52E10)
    length = word(0x52E04)
    borrow_offset = word(0x52E0C)
    subject_length = word(0x52E28)
    step = word(0x52E2C)
    fragment = word(0x52E30)
    second_material = word(0x52E54)
    key = word(0x52470)
    group = word(0x524B0)
    width = word(0x5247C)
    limit = word(0x5246C)
    span = word(0x52478)
    period = word(0x52480)
    upper_register = word(0x52484)
    flags = word(0x524B4)
    bass_bonus = word(0x525DC)
    preference = word(0x545B4)

    def notify(self, enabled=1):
        self.call(0xCE4, enabled)

    exposition = routine(0x11044)
    exchange = routine(0xE114)
    connect = routine(0x251DC)
    cadence = routine(0x419C)
    stretto = routine(0x25F74)
    final_stretto = routine(0x254E4)
    prepare = routine(0x20F24)
    relay = routine(0x25BA4)
    pedal = routine(0x167FC)
    extend_chord = routine(0x13B2C)

    def __init__(self, m):
        self.m = m
        self.stack = m.reg_read(UC_ARM_REG_SP) - 88
        self.keys = Lane(m, 0x52F18)
        self.alternate = Lane(m, 0x52F5C)
        self.goals = Lane(m, 0x52FA0)
        self.chords = Lane(m, 0x6010C)
        self.marks = Lane(m, 0x630F0)
        self.labels = Lane(m, 0x64418, 1)
        self.choices = []

    def get(self, address):
        return int.from_bytes(self.m.mem_read(address, 4), "big", signed=True)

    def put(self, address, value):
        self.m.mem_write(address, struct.pack(">I", value & 0xFFFFFFFF))

    def draw(self, bound):
        rng = Stream(self.get(0x57AE0))
        value = rng.draw(bound)
        self.put(0x57AE0, rng.state)
        self.put(0x57ADC, self.get(0x57ADC) + 1)
        if bound != 5:  # omit route proposals from the short report
            self.choices.append((self.at, bound, value))
        if bound == 6:
            self.stack -= 36
        return value

    def call(self, address, *args):
        m = self.m
        sp = self.stack - 4 * max(0, len(args) - 4)
        m.reg_write(UC_ARM_REG_SP, sp)
        for i, arg in enumerate(args[:4]):
            m.reg_write(UC_ARM_REG_R0 + i, arg & 0xFFFFFFFF)
        for i, arg in enumerate(args[4:]):
            self.put(sp + i * 4, arg)
        m.reg_write(UC_ARM_REG_LR, 0xF1000)
        m.emu_start(address, 0xF1000, timeout=30_000_000)
        if m.reg_read(UC_ARM_REG_PC) != 0xF1000:
            raise RuntimeError(f"Incomplete call at {address:#x}")
        return m.reg_read(UC_ARM_REG_R0)

    def initialize(self):
        self.notify(1)
        self.put(0x52474, 7)
        for voice in (0, 1, 3):
            self.m.mem_write(0x52464 + voice, b"\x01")
        self.put(0x52FF4, (self.get(0x5496C) + 4) & 8)

    def start_player(self):
        pass  # Standalone composition with playback disabled.

    def tonic(self, key):
        self.key = key
        self.put(0x54550, key)

    def episode(self, goal):
        self.call(0x43ED8, self.at, goal, self.get(0x52E4C), self.get(0x52E74))

    def section(self, key, goal, length, *parts):
        self.call(0x12618 if len(parts) == 3 else 0x127B8, key, goal, length, *parts)

    def reset_fragments(self):
        self.put(0x55654, 0)
        self.put(0x55634, self.get(0x55638))

    def clear_voices(self, start, length):
        for voice in range(4):
            self.m.mem_write(
                0x5C2BC + 1840 * voice + self.width * start, bytes(self.width * length)
            )


def direct(m):
    m.emu_start(0xF54C, 0xFC74, timeout=10_000_000)
    if m.reg_read(UC_ARM_REG_PC) != 0xFC74:
        raise RuntimeError("Expected a fugue")

    def reject(m, pc, size, data):
        raise AssertionError(f"Original controller entered at {pc:#x}")

    m.hook_add(UC_HOOK_BLOCK, reject, begin=0xFC74, end=0x11043)
    m.hook_add(UC_HOOK_BLOCK, reject, begin=0x159DC, end=0x15BF3)
    saved = m.context_save()
    s = Backend(m)
    choices = fugue(s)
    m.context_restore(saved)
    m.emu_start(m.reg_read(UC_ARM_REG_LR), 0xFC14, timeout=10_000_000)
    if m.reg_read(UC_ARM_REG_PC) != 0xFC14:
        raise RuntimeError("Incomplete finalization")
    return s.choices, choices


def compare(data, seed, home=None, *, sections=False):
    m = machine(data, seed, 2)
    m.reg_write(UC_ARM_REG_R0, 0xFFFFFFFF if home is None else home)
    if sections:
        from .verify_section import install

        install(m)
    choices = direct(m)
    actual = decode(m.mem_read, seed, 7)
    expected = movement(data, seed, 2, home)
    if actual != expected:
        diff = {
            k: (str(actual[1][k])[:70], str(v)[:70])
            for k, v in expected[1].items()
            if v != actual[1][k]
        }
        raise AssertionError((seed, home, choices, diff))
    return choices, actual[1]["notes"], actual[1]["grid_sha256"]


if __name__ == "__main__":
    import sys

    data = executable(Path(DISC.read_text().strip()))
    for seed in map(int, sys.argv[1:] or ["42"]):
        print(seed, compare(data, seed), flush=True)

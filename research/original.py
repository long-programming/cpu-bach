"""Offline score probe for the known US pressing. No host services exposed to ARM."""
from hashlib import sha256
from pathlib import Path
import json
import struct
import sys

from unicorn import Uc, UC_ARCH_ARM, UC_MODE_BIG_ENDIAN
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R6, UC_ARM_REG_R7, UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC

from partita.concert import BANK
from .score import decode, assemble
from .disc import executable, DIGEST

DISC = BANK.with_name('disc-path')
SKIP = {
    0x31c4c: 'read preferences',
    0x51738: 'print diagnostic',
    0x40470: 'start playback',
    0x32238: 'configure instruments',
    0x3529c: 'audio system calls',
    0x51d78: 'system string copy for dance titles',
}


def machine(data, seed, form, *, initial_workspace=None):
    if sha256(data).hexdigest() != DIGEST:
        raise ValueError('Unrecognized executable')
    m = Uc(UC_ARCH_ARM, UC_MODE_BIG_ENDIAN)
    m.mem_map(0, 0x100000)
    if initial_workspace is None:
        m.mem_write(0, data[:0x5c1bc])
    else:
        # A substitution test can supply the writable region only. Always
        # execute the verified disc's code with the usual service stubs.
        if len(initial_workspace) != 0x9ec4:
            raise ValueError('Unexpected initial workspace size')
        m.mem_write(0, data[:0x522f8])
        m.mem_write(0x522f8, initial_workspace)

    def put(address, value):
        m.mem_write(address, struct.pack('>I', value & 0xffffffff))

    for address in SKIP:
        put(address, 0xe1a0f00e)  # return immediately in this virtual machine
    put(0x57314, -1)  # playback idle
    put(0x57ae0, seed)
    put(0x524b0, 10)
    put(0x52e38, 1)   # use the given piece seed
    m.reg_write(UC_ARM_REG_SP, 0xf0000)
    m.reg_write(UC_ARM_REG_LR, 0xf1000)
    m.emu_start(0x26a54, 0xf1000, timeout=1_000_000)
    if m.reg_read(UC_ARM_REG_PC) != 0xf1000:
        raise RuntimeError('Music initialization timed out')
    m.reg_write(UC_ARM_REG_LR, 0xf1000)
    m.emu_start(0x26aa8, 0xf1000, timeout=1_000_000)
    if m.reg_read(UC_ARM_REG_PC) != 0xf1000:
        raise RuntimeError('Reset timed out')
    # Run the menu's switch, including dance and alternate movement selection.
    m.reg_write(UC_ARM_REG_R6, form)
    m.reg_write(UC_ARM_REG_R7, 0xffffffff)
    m.emu_start(0x31828, 0xf54c, count=10000)
    if m.reg_read(UC_ARM_REG_PC) != 0xf54c:
        raise RuntimeError('Form dispatch failed')
    put(0x57ae0, seed)  # separate the menu draw from the saved piece seed
    return m


def movement(data, seed, form, home=None):
    m = machine(data, seed, form)
    kind = int.from_bytes(m.mem_read(0x52474, 4), 'big')
    m.reg_write(UC_ARM_REG_R0, 0xffffffff if home is None else home)
    m.emu_start(0xf54c, 0xfc14, timeout=25_000_000)
    pc = m.reg_read(UC_ARM_REG_PC)
    if pc != 0xfc14:
        raise RuntimeError(f'Incomplete score at 0x{pc:x}')

    return decode(m.mem_read, seed, kind)


def produce(data, seed, form, home=None):
    return assemble(movement, data, seed, form, home)


if __name__ == '__main__':
    image = executable(Path(DISC.read_text().strip()))
    seed, form = map(int, sys.argv[1:3])
    if not 0 <= seed <= 65535 or not 0 <= form < 16:
        raise ValueError('Invalid seed or form')
    home = int(sys.argv[3]) if len(sys.argv) > 3 else None
    if home is not None and (home & ~47 or home & 15 >= 12):
        raise ValueError('Invalid tonic')
    print(json.dumps(produce(image, seed, form, home)))

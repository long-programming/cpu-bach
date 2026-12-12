"""Offline score probe for the known US pressing. No host services exposed to ARM."""
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
import json
import struct
import sys

from unicorn import Uc, UC_ARCH_ARM, UC_MODE_BIG_ENDIAN
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R6, UC_ARM_REG_R7, UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC

from partita.concert import BANK
from partita.music import Note, Score, PPQ
from partita.planner import key_name
from .check import executable, DIGEST

DISC = BANK.with_name('disc-path')
SKIP = {
    0x31c4c: 'read preferences',
    0x51738: 'print diagnostic',
    0x40470: 'start playback',
    0x32238: 'configure instruments',
    0x3529c: 'audio system calls',
    0x51d78: 'system string copy for dance titles',
}


def machine(data, seed, form):
    if sha256(data).hexdigest() != DIGEST:
        raise ValueError('Unrecognized executable')
    m = Uc(UC_ARCH_ARM, UC_MODE_BIG_ENDIAN)
    m.mem_map(0, 0x100000)
    m.mem_write(0, data[:0x5c1bc])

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

    def word(address):
        return int.from_bytes(m.mem_read(address, 4), 'big')

    if word(0x526b0):
        raise RuntimeError('The composer stopped before the end of the score')
    width, length = word(0x5247c), word(0x52e04)
    if width not in (2, 3, 4, 6, 8) or not 0 < length <= 460:
        raise ValueError(f'Unexpected grid {width} × {length}')
    limit = min(1840, (length+2)*width)
    key = word(0x52e10)
    unit = PPQ // width
    result = []
    for v in range(8):
        grid = m.mem_read(0x5c2bc+1840*v, limit)
        for i, n in enumerate(grid):
            if 0 < n < 128:
                j = i+1
                while j < limit and grid[j] == 255:
                    j += 1
                # Register, dynamics and bar lines are modern rendering choices.
                result.append(Note(i*unit, v, min(127, n+24), (j-i)*unit,
                                   73 + (i%width == 0)*7 - v*2))
    if not result:
        raise RuntimeError('This movement produced no notes')
    result.sort()
    bars = (length+5)//4
    keys = list(m.mem_read(0x5fea4, length))
    chords = [word(0x6010c+4*i) for i in range(length)]
    labels = []
    for i in range(bars):
        pos = min(i*4, length-1)
        local = keys[pos]
        label = key_name(local) if local & 15 < 12 and local != 255 else 'Coda'
        symbols = []
        for chord in chords[pos:pos+4]:
            if chord & 15 < 12 and chord != 0xffffffff:
                symbol = key_name(chord).replace(' major','').replace(' minor','m')
                if chord & 16:
                    symbol += '°'
                elif chord & 64:
                    symbol += '7'
                symbols.append(symbol)
        labels.append(label + '   ·   ' + '   '.join(symbols))
    score = Score('fugato', seed, result, labels, [(0, key_name(key))], key_name(key))
    meta = dict(type=kind, seed=seed, key=key, width=width, length=length,
                section_count=word(0x52e3c), draws_since_reset=word(0x57adc),
                sections=[struct.unpack('>13i', m.mem_read(0x66a30+52*i, 52))
                          for i in range(min(word(0x52e3c),64))],
                chords=chords, keys=keys, notes=len(result),
                grid_sha256=sha256(m.mem_read(0x5c2bc, 1840*8)).hexdigest())
    return score, meta


def produce(data, seed, form, home=None):
    score, meta = movement(data, seed, form, home)
    records = [meta]
    if form == 0:
        other, second = movement(data, seed, 2, home=meta['key'])
        offset = score.total
        score.sections.append((len(score.decisions), 'Fugue'))
        score.decisions.extend(other.decisions)
        score.notes.extend(Note(n.start+offset, n.voice, n.pitch, n.duration, n.velocity)
                           for n in other.notes)
        records.append(second)
    return dict(score=asdict(score), trace=records)


if __name__ == '__main__':
    image = executable(Path(DISC.read_text().strip()))
    seed, form = map(int, sys.argv[1:3])
    if not 0 <= seed <= 65535 or not 0 <= form < 16:
        raise ValueError('Invalid seed or form')
    home = int(sys.argv[3]) if len(sys.argv) > 3 else None
    if home is not None and (home & ~47 or home & 15 >= 12):
        raise ValueError('Invalid tonic')
    print(json.dumps(produce(image, seed, form, home)))

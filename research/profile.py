"""Count visits to selected program points in one standalone 3DO movement."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import argparse
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_PC

from .original import machine, executable, DISC

POINTS = {
    0x159dc: 'key route',
    0x11044: 'fugue opening',
    0x12d94: 'section processing',
    0x1e550: 'section helper',
    0x234fc: 'voicing search',
    0x243a4: 'grouped contour score',
    0x27688: 'figure helper',
    0x28098: 'reset ranked list',
    0x293e0: 'recursive note search',
    0x2b0d0: 'trial pitch path',
    0x2c204: 'interval evaluation',
    0x2bd78: 'terminal evaluation',
    0x2c04c: 'next-harmony grade',
    0x2c4a4: 'ranked insertion attempt',
    0x40470: 'playback request',
    0x129c0: 'finish',
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('form', type=int, choices=range(16))
    parser.add_argument('--seed', type=int, default=42)
    args = parser.parse_args()
    m = machine(executable(Path(DISC.read_text().strip())),args.seed,args.form)
    counts = Counter()

    def visit(arm, pc, size, arg):
        counts[pc] += 1

    for pc in POINTS:
        m.hook_add(UC_HOOK_CODE,visit,begin=pc,end=pc)
    m.reg_write(UC_ARM_REG_R0,0xffffffff)
    m.emu_start(0xf54c,0xfc14,timeout=120_000_000)
    if m.reg_read(UC_ARM_REG_PC) != 0xfc14:
        raise RuntimeError('Trace timeout')
    for pc, label in POINTS.items():
        print(f'{pc:05x}  {label:26} {counts[pc]:8}')
    print('Grid SHA-256', sha256(m.mem_read(0x5c2bc,8*1840)).hexdigest())


if __name__ == '__main__':
    main()

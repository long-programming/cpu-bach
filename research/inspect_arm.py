"""Read a range of ARM instructions from the recognized local executable."""
import argparse
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM, CS_MODE_BIG_ENDIAN

from .check import executable


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('disc', type=Path)
    parser.add_argument('offset',type=lambda x:int(x,0))
    parser.add_argument('length',type=lambda x:int(x,0),nargs='?',default=64)
    a = parser.parse_args()
    if a.offset % 4 or not 0 <= a.offset < a.offset+a.length <= 0x522f8:
        parser.error('Use a word-aligned start in the read-only image')
    image = executable(a.disc)
    arm = Cs(CS_ARCH_ARM,CS_MODE_BIG_ENDIAN)
    arm.skipdata = True
    for addr, size, op, args in arm.disasm_lite(image[a.offset:a.offset+a.length],a.offset):
        annotation = ''
        if op == 'ldr' and '[pc,' in args:
            word = int.from_bytes(image[addr:addr+4], 'big')
            if (word >> 25) & 7 == 2:
                pos = addr + 8 + (word & 4095)*(1 if word & (1<<23) else -1)
                if 0 <= pos < len(image)-3:
                    annotation = '    # literal 0x'+image[pos:pos+4].hex()
        print(f'{addr:05x}  {op:8} {args}{annotation}')


if __name__ == '__main__':
    main()

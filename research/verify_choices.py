"""Exercise the original weighted form and instrument loops for all seven concerts."""
from pathlib import Path
import sys
from unicorn.arm_const import UC_ARM_REG_R4, UC_ARM_REG_R6, UC_ARM_REG_R7, UC_ARM_REG_R8
from .check import Arm, executable
from .import_presets import unpack
from partita.concert import concert_choice

def check(path):
    arm = Arm(executable(path))
    data = executable(path, presets=True)
    arm.m.mem_write(0, arm.image)
    arm.m.mem_write(0x69804, data)
    for i, weights in enumerate(unpack(data)):
        for seed in range(256):
            arm.put(0x57ae0, seed)
            index = seed % 48
            previous = seed % 16 if seed >= 128 else -1
            arm.put(0xf0004, previous)
            arm.put(0xf0000, index)
            arm.m.reg_write(UC_ARM_REG_R4, i)
            arm.run(0x31588, 0, end=0x3177c)
            arm.run(0x317a0, 0, end=0x31828)
            pair = tuple(arm.m.reg_read(r) for r in (UC_ARM_REG_R6, UC_ARM_REG_R8, UC_ARM_REG_R7))
            if pair != concert_choice(seed, weights, previous, index=index):
                raise AssertionError((i, seed, pair))
    print('1,792 form, instrument and tonic choices matched.')


if __name__ == '__main__':
    check(Path(sys.argv[1]))

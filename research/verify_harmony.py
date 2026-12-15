"""Compare pitch classification and scoring with the local ARM oracle."""
from pathlib import Path
from random import Random
import sys
from unicorn.arm_const import UC_ARM_REG_R2, UC_ARM_REG_R3
from .check import Arm, executable
from .progression import distance
from .harmony import chord_role, vertical, terminal, next_harmony, contour, diatonic


def verify(path):
    arm = Arm(executable(path))
    arm.m.mem_write(0, arm.image)
    arm.run(0x22360, 0)
    rng = Random(1765)

    def check(label, actual, expected):
        if actual != expected:
            raise AssertionError((label, actual, expected))

    for case in range(1024):
        first, second = (rng.randrange(16)*16+rng.randrange(12) for _ in range(2))
        check(('distance',case,first,second),arm.run(0x22124,first,second),distance(first,second))
    print('1,024 chord distances matched')
    rng = Random(1765)
    for mode in range(4):
        arm.put(0x524ac, mode if mode < 3 else 0)
        for root in range(12):
            key = root | (32 if mode < 3 else 0)
            arm.put(0x54550,key)
            for pitch in (*range(1,13), *range(36,48)):
                for step in range(-7,8):
                    check(('diatonic',mode,key,pitch,step),
                          arm.run(0x36c44,pitch,step & 0xffffffff),
                          diatonic(pitch,step,key,mode) & 0xffffffff)
    print('17,280 diatonic steps matched')
    for flags in range(32):
        for root in range(12):
            chord = flags*16 + root
            for pitch in range(12,24):
                check(('role',pitch,chord), arm.run(0x36e34,pitch,chord), chord_role(pitch,chord))
    print('4,608 chord classifications matched')
    for case in range(1024):
        others = [rng.randrange(18,60) if rng.randrange(3) else 0 for _ in range(8)]
        x = rng.randrange(18,60)
        for i, n in enumerate(others):
            arm.m.mem_write(0x546b8+9*i+2,bytes([n]))
        value = arm.run(0x2c204,x,2)
        check(('intervals',case,x,others), (arm.words(0x55720,3),value), vertical(x,others))
    print('1,024 interval sets matched')
    for case in range(1024):
        v = rng.randrange(4)
        w = rng.choice([3,4,6])
        span = rng.randrange(2,10)
        start = w*3
        now = start + rng.randint(1,span*w)
        pitches = [rng.randint(12,60) for _ in range(4)]
        pitch = pitches[v]
        registers = [48,40,32,24]
        prior = rng.choice([pitch, 0])
        direction = rng.choice([-1,1])
        target = rng.choice([-1,rng.randrange(16,60)])
        key = rng.randrange(12)
        flags = rng.randrange(16)
        restrict = rng.randrange(2)
        for i in range(4):
            arm.put(0x52484+4*i,registers[i])
            arm.m.mem_write(0x5c2bc+1840*i+now,bytes([pitches[i]]))
        arm.m.mem_write(0x5c2bc+1840*v+now-w,bytes([prior]))
        for addr, n in [(0x52478,span),(0x5247c,w),(0x52470,key),(0x524a8,target),
                        (0x54568,direction),(0x54610,restrict),(0x54580,flags)]:
            arm.put(addr,n)
        arm.m.reg_write(UC_ARM_REG_R2,now)
        arm.m.reg_write(UC_ARM_REG_R3,pitch)
        expected = terminal(v,start,now,pitch,width=w,span=span,registers=registers,
                            key=key,prior=prior,simultaneous=pitches,direction=direction,
                            target=target,restricted=restrict,flags=flags)
        check(('terminal',case),arm.run(0x2bd78,v,start),expected & 0xffffffff)
    print('1,024 terminal scores matched')
    for case in range(2048):
        v = rng.choice([0,1,2,3,3,3])
        key = rng.choice([0,7,34])
        chord = rng.choice([key,36,128,3,43,2,10])
        role = rng.randrange(5)
        elapsed = rng.randint(1,6)
        flags = rng.choice([0,1,16])
        enabled, earlier, changed = (rng.randrange(2) for _ in range(3))
        for addr,n in [(0x52470,key),(0x52478,5),(0x5247c,4),(0x54604,v),(0x5460c,flags),
                       (0x525dc,enabled),(0x60aa0+16*v+4*7,earlier),
                       (0x6010c+4*7,changed),(0x6010c+4*8,0)]:
            arm.put(addr,n)
        arm.m.reg_write(UC_ARM_REG_R2,32)
        arm.m.reg_write(UC_ARM_REG_R3,32-4*elapsed)
        expected = next_harmony(role,chord,key,v,elapsed,5,changed,flags,enabled,earlier)
        check(('next',case,role,chord),arm.run(0x2c04c,role,chord),expected & 0xffffffff)
    print('2,048 next-harmony scores matched')
    for case in range(1024):
        key = rng.randrange(12) | (32 if case % 3 else 0)
        width = rng.choice([3,4,6])
        ascending = case % 2
        table = [(v, i, v) for v in range(4) for i in range(4)]
        grid = []
        for voice in range(4):
            p = rng.randrange(30,50)
            step = rng.choice([-4,-2,0,1,2,3,4])
            row = [p + i*step for i in range(4)]
            if case % 5 == 0:
                row[rng.randrange(4)] = rng.choice([0,-1])
            grid.append(row)
            for i, value in enumerate(row):
                arm.m.mem_write(0x5c2bc+voice*1840+(7+i)*width,bytes([value & 255]))
        arm.put(0x52470,key)
        arm.put(0x5247c,width)
        arm.put(0x524b4,ascending)
        arm.m.mem_write(0x54154,bytes(x for entry in table for x in entry)+bytes([255]))
        check(('contour',case),arm.run(0x243a4,7,3),
              contour(grid,table,key,ascending) & 0xffffffff)
    print('1,024 grouped contour scores matched')


if __name__ == '__main__':
    verify(Path(sys.argv[1]))

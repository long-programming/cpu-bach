"""Local-only differential checks. No disc extraction or game runtime needed."""
import argparse
from hashlib import sha256
from pathlib import Path
import struct
import zipfile

from unicorn import Uc, UC_ARCH_ARM, UC_MODE_BIG_ENDIAN, UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_SP

from partita.planner import plan, route, Stream

DIGEST = '58234ff010c7793e93e09d7fde90ea1e2e19a97e1972f40c54f4cc1ecb621b6b'


def executable(path, presets=False):
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            member, = [n for n in z.namelist() if n.lower().endswith('.bin')]
            with z.open(member) as f:
                return read_image(f, presets)
    with path.open('rb') as f:
        return read_image(f, presets)


def read_image(f, presets):
    def blocks(index, size):
        f.seek(index * 2352)
        return b''.join(f.read(2352)[16:2064] for _ in range((size+2047)//2048))[:size]

    def word(data, offset):
        return struct.unpack_from('>I', data, offset)[0]

    label = blocks(0, 2048)
    if label[:7] != b'\x01ZZZZZ\x01' or word(label, 76) != 2048:
        raise ValueError("Expected the US single-track MODE1/2352 disc")
    root = blocks(word(label, 100), 2048)
    pos = word(root, 16)
    if presets:
        payload = blocks(0x12bfa, 1517)
        if sha256(payload).hexdigest() != 'b8a71422a689897ddf04226033d98ad360efd1e250fcfc73a584fcba1527c895':
            raise ValueError('Unrecognized settings file')
        return payload[2:1090]
    while pos < word(root, 12):
        if root[pos+32:pos+64].split(b'\0')[0].lower() == b'launchme':
            size = word(root, pos+16)
            if size != 0x6645c:
                break
            data = blocks(word(root, pos+68), size)
            if sha256(data).hexdigest() == DIGEST:
                return data
            break
        pos += 72 + 4 * word(root, pos+64)
    raise ValueError("Unrecognized executable, skipping emulation")


class Arm:
    def __init__(self, data):
        self.m = m = Uc(UC_ARCH_ARM, UC_MODE_BIG_ENDIAN)
        m.mem_map(0, 0x100000)
        self.image = data[:0x5c1bc] + bytes(0x80000-0x5c1bc)
        # Omit only the diagnostic print. No file, OS or device services.
        def quiet(cpu, pc, size, context):
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))
        m.hook_add(UC_HOOK_CODE, quiet, begin=0x51738, end=0x51738)

    def words(self, address, n=1):
        return struct.unpack('>' + str(n) + 'I', self.m.mem_read(address, 4*n))

    def put(self, address, value):
        self.m.mem_write(address, struct.pack('>I', value & 0xffffffff))

    def run(self, start, arg, arg2=0, end=0xf1000):
        m = self.m
        m.reg_write(UC_ARM_REG_SP, 0xf0000)
        m.reg_write(UC_ARM_REG_LR, 0xf1000)
        m.reg_write(UC_ARM_REG_R0, arg)
        m.reg_write(UC_ARM_REG_R1, arg2)
        m.emu_start(start, end, count=2_000_000)
        if m.reg_read(UC_ARM_REG_PC) != end:
            raise RuntimeError("instruction budget reached")
        return m.reg_read(UC_ARM_REG_R0)

    def check(self, seed):
        self.m.mem_write(0, self.image)
        self.put(0x52474, 7)
        self.put(0x52e38, 1)
        self.put(0x57ae0, seed)
        self.run(0xf54c, 0xffffffff, end=0xfce4)
        p = plan(seed)
        for addr, expected in [(0x5247c, (p.width,)), (0x52e24, (p.mask, p.length)),
                               (0x54584, p.values), (0x52f18, p.keys),
                               (0x57ae0, (p.state,))] + [
                               (0x69018+40*i, row) for i, row in enumerate(p.rows)]:
            got = self.words(addr, len(expected))
            if got != expected:
                raise AssertionError((seed, hex(addr), got, expected))
        rng = Stream(seed)
        self.run(0x4ae38, seed)
        for bound in (2, 5, 8, 65535, 100, 3, 12):
            if self.run(0x4adac, bound) != rng.draw(bound) or self.words(0x57ae0) != (p.state,):
                raise AssertionError(("secondary stream", seed))
        self.run(0x4add8, seed)
        count = 4 + seed % 6
        home = seed % 12 + 32 * ((seed // 12) % 2)
        self.run(0x159dc, home, count)
        rng = Stream(seed)
        if self.words(0x52f18, count) != route(rng, home, count) or self.words(0x57ae0) != (rng.state,):
            raise AssertionError(("modulation", seed))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('image', type=Path)
    ap.add_argument('--seeds', type=int, default=256)
    opts = ap.parse_args()
    machine = Arm(executable(opts.image))
    for seed in range(opts.seeds):
        machine.check(seed)
    print(f"{opts.seeds} seeds matched for type 7 setup, key routing and secondary draws")

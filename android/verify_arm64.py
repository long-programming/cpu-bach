"""Exercise libpartita.so from a locally built APK on an x86-64 workstation.

This checks the compiled AArch64 interpreter inside Unicorn. It does not run
Android or estimate the speed or battery usage of a physical phone.
"""
import ctypes
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic
from unittest.mock import patch
from zipfile import ZipFile

import unicorn as uc
from unicorn.arm64_const import (UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2,
                                UC_ARM64_REG_X3, UC_ARM64_REG_SP, UC_ARM64_REG_X30,
                                UC_ARM64_REG_PC)

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE / 'src/main/python')]
import phonearm
from research.original import DISC, executable, produce


class Interpreter:
    """Provide the same four-argument execute call as the phone's ctypes library."""
    def __init__(self, apk):
        with ZipFile(apk) as z:
            code = z.read('lib/arm64-v8a/libpartita.so')
        with TemporaryDirectory() as folder:
            obj = Path(folder) / 'test.so'
            obj.write_bytes(code)
            symbols = subprocess.check_output(['readelf', '-sW', obj], text=True)
        offset = next(line.split()[1] for line in symbols.splitlines() if line.endswith(' execute'))
        self.entry = 0x100000 + int(offset, 16)
        self.vm = uc.Uc(uc.UC_ARCH_ARM64, uc.UC_MODE_ARM)
        # build-native emits a freestanding, relocation-free code segment at 0.
        self.vm.mem_map(0x100000, 0x400000)
        self.vm.mem_write(0x100000, code)
        self.execute = self

    def __call__(self, ram, regs, end, budget):
        vm = self.vm
        vm.mem_write(0x200000, bytes(ram))
        vm.mem_write(0x300000, bytes(regs))
        for reg, value in ((UC_ARM64_REG_X0, 0x200000), (UC_ARM64_REG_X1, 0x300000),
                           (UC_ARM64_REG_X2, end), (UC_ARM64_REG_X3, budget),
                           (UC_ARM64_REG_SP, 0x400000), (UC_ARM64_REG_X30, 0x180000)):
            vm.reg_write(reg, value)
        vm.emu_start(self.entry, 0x180000, timeout=15_000_000)
        if vm.reg_read(UC_ARM64_REG_PC) != 0x180000:
            raise TimeoutError('AArch64 test batch did not return')
        for buf, address in ((ram, 0x200000), (regs, 0x300000)):
            size = ctypes.sizeof(buf)
            ctypes.memmove(buf, bytes(vm.mem_read(address, size)), size)
        return ctypes.c_int(vm.reg_read(UC_ARM64_REG_X0)).value


def main(apk):
    data = executable(Path(DISC.read_text().strip()))
    interpreter = Interpreter(apk)
    # Emulating an interpreter inside a second emulator takes much longer.
    # Give only this test five times the wall-clock allowance per movement.
    with patch.object(phonearm, 'CDLL', return_value=interpreter), \
            patch.object(phonearm, 'monotonic', lambda: monotonic()/5):
        for form in (10, 2):
            actual = phonearm.generate(data, 42, form, None, '')
            if actual != produce(data, 42, form):
                raise AssertionError(form)
            print('AArch64 matched form', form, len(actual['score']['notes']), 'notes', flush=True)


if __name__ == '__main__':
    main(sys.argv[1])

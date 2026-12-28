"""Compare both packaged Android ABIs to the Linux Classic composer and archived ARM states."""

import argparse
import json
import struct
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from partita import classic


class Arm64:
    """Run the freestanding Android library directly, without an Android OS."""

    def __init__(self, path):
        import unicorn as uc
        from unicorn import arm64_const as reg

        self.reg = reg
        symbols = subprocess.check_output(["readelf", "-sW", path], text=True)
        offset = next(
            line.split()[1]
            for line in symbols.splitlines()
            if line.endswith(" partita_compose")
        )
        self.entry = 0x100000 + int(offset, 16)
        self.vm = uc.Uc(uc.UC_ARCH_ARM64, uc.UC_MODE_ARM)
        self.vm.mem_map(0x100000, 0x400000)
        code = path.read_bytes()
        (phoff,) = struct.unpack_from("<Q", code, 32)
        stride, count = struct.unpack_from("<HH", code, 54)
        for i in range(count):
            typ, _, off, vaddr, _, size, _, _ = struct.unpack_from(
                "<IIQQQQQQ", code, phoff + i * stride
            )
            if typ == 1:
                self.vm.mem_write(0x100000 + vaddr, code[off : off + size])

    def __call__(self, seed, form, home):
        reg = self.reg
        vm = self.vm
        for i, v in enumerate(
            [
                0x200000,
                classic.SIZE,
                seed,
                form,
                0xFFFFFFFF if home is None else home,
                0x310000,
            ]
        ):
            vm.reg_write(getattr(reg, f"UC_ARM64_REG_X{i}"), v)
        vm.reg_write(reg.UC_ARM64_REG_SP, 0x500000)
        vm.reg_write(reg.UC_ARM64_REG_X30, 0x1F0000)
        vm.emu_start(self.entry, 0x1F0000, timeout=90_000_000)
        if (
            vm.reg_read(reg.UC_ARM64_REG_PC) != 0x1F0000
            or vm.reg_read(reg.UC_ARM64_REG_X0) != 0
        ):
            raise RuntimeError((seed, form, home, "ARM64 failed"))
        return vm.mem_read(0x200000, classic.SIZE)


def compare(other, seed, form, home=None):
    digest = sha256()
    for movement in [0, 2] if form == 0 else [form]:
        linux = classic.workspace(classic.LIBRARY, seed, movement, home)
        phone = other(seed, movement, home)
        area = slice(0x522F8, 0x73000)
        if linux[area] != phone[area]:
            raise AssertionError((seed, form, movement, home))
        digest.update(linux[area])
        home = int.from_bytes(linux[0x52E10:0x52E14], "big")
    return digest.digest()


def verify(apk, folder, jobs, arm):
    report = json.loads((ROOT / "research/standalone-substitution.json").read_text())[
        "arm"
    ]
    abi = "arm64-v8a" if arm else "x86_64"
    with ZipFile(apk) as z:
        lib = Path(z.extract(f"lib/{abi}/libclassic.so", folder))
    if arm:
        # Unicorn instances own writable RAM and must stay on one thread.
        state = threading.local()

        def other(seed, form, home):
            if not hasattr(state, "machine"):
                state.machine = Arm64(lib)
            return state.machine(seed, form, home)
    else:

        def other(seed, form, home):
            return classic.workspace(lib, seed, form, home)

    seeds = report["seeds"]
    cases = [(s, f) for s in seeds for f in range(16)]
    digest = sha256()
    with ThreadPoolExecutor(jobs) as pool:
        for i, result in enumerate(
            pool.map(lambda case: compare(other, *case), cases), 1
        ):
            if i % 64 == 0:
                print(abi, i, len(cases), flush=True)
            digest.update(result)
    if digest.hexdigest() != report["state_digest"]:
        raise AssertionError("Archived ARM digest mismatch")
    print(
        abi,
        len(cases),
        "selections,",
        len(seeds) * 17,
        "movements matched KDE.",
        digest.hexdigest(),
        flush=True,
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("apk", type=Path)
    cli.add_argument("--jobs", type=int, default=4)
    cli.add_argument(
        "--arm64",
        action="store_true",
        help="Run the same matrix on ARM64 under Unicorn",
    )
    args = cli.parse_args()
    with TemporaryDirectory() as folder:
        verify(args.apk, folder, args.jobs, args.arm64)

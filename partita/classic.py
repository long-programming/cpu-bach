"""Shared KDE and Android binding to the private, disc-free C composer."""

import ctypes as ct
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
from time import monotonic

from research.score import assemble, decode

LIBRARY = Path(__file__).resolve().parents[1] / "local/standalone/libclassic.so"
SIZE = 0x100000


@lru_cache(maxsize=4)
def library_at(path):
    lib = ct.CDLL(str(path))
    lib.partita_compose.argtypes = [
        ct.POINTER(ct.c_ubyte),
        ct.c_uint32,
        ct.c_uint32,
        ct.c_uint32,
        ct.c_int,
        ct.POINTER(ct.c_uint32),
    ]
    lib.partita_compose.restype = ct.c_int
    lib.partita_cancel.argtypes = [ct.POINTER(ct.c_uint32)]
    lib.partita_cancel.restype = None
    return lib


def workspace(path, seed, form, home=None, cancelled=None, timeout=75):
    if not 0 <= seed <= 65535 or not 0 <= form < 16:
        raise ValueError("Invalid seed or form")
    if home is not None and home not in range(12) and home not in range(32, 44):
        raise ValueError("Invalid home key")
    lib = library_at(path)
    memory = bytearray(SIZE)
    ram = (ct.c_ubyte * SIZE).from_buffer(memory)
    stop = ct.c_uint32()
    limit = monotonic() + timeout

    def check():
        if cancelled and cancelled():
            raise InterruptedError("Composition cancelled")
        if monotonic() >= limit:
            raise TimeoutError("Composition timed out")

    # Keep the Java cancellation check on the calling thread. CDLL releases
    # the GIL while composing. Always join before releasing either buffer.
    check()
    with ThreadPoolExecutor(max_workers=1) as pool:
        task = pool.submit(
            lib.partita_compose,
            ram,
            SIZE,
            seed,
            form,
            -1 if home is None else home,
            ct.byref(stop),
        )
        try:
            while not task.done():
                check()
                try:
                    task.result(timeout=0.02)
                except TimeoutError:
                    continue
            status = task.result()
            check()
        finally:
            if not task.done():
                lib.partita_cancel(ct.byref(stop))
    if status:
        raise RuntimeError(f"Native composition failed (code {status})")
    return memory


def generate(seed, form, home=None, path=LIBRARY, cancelled=None):
    def movement(lib, seed, form, home=None):
        mem = workspace(lib, seed, form, home, cancelled)
        kind = int.from_bytes(mem[0x52474:0x52478], "big")
        return decode(lambda address, size: mem[address : address + size], seed, kind)

    return assemble(movement, path, seed, form, home)


if __name__ == "__main__":
    print(json.dumps(generate(*map(int, sys.argv[1:]))))

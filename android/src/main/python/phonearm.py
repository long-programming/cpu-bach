"""Run only the isolated music path of the supported, user-supplied 3DO image."""
from ctypes import CDLL, c_int, c_uint32, c_ubyte, POINTER
from hashlib import sha256
from time import monotonic
import struct

from research.disc import DIGEST
from research.score import decode, assemble


def generate(image, seed, form, home, library, cancelled=lambda: False):
    if sha256(image).hexdigest() != DIGEST:
        raise ValueError('Unsupported 3DO executable')
    execute = CDLL(library).execute
    execute.argtypes = [POINTER(c_ubyte), POINTER(c_uint32), c_uint32, c_uint32]
    execute.restype = c_int

    def movement(data, seed, form, home):
        mem = bytearray(0x100000)
        mem[:0x5c1bc] = data[:0x5c1bc]
        ram = (c_ubyte * len(mem)).from_buffer(mem)
        regs = (c_uint32 * 17)()
        regs[13] = 0xf0000

        def put(where, n):
            struct.pack_into('>I', mem, where, n & 0xffffffff)

        def run(start, end, batches):
            regs[15] = start
            until = monotonic() + 75
            for _ in range(batches):
                if cancelled():
                    raise InterruptedError('Composition cancelled')
                status = execute(ram, regs, end, 2000000)
                if status == 1:
                    return
                if status < 0:
                    raise RuntimeError(f'Unexpected ARM operation {status} near {regs[15]:x}')
                if monotonic() > until:
                    break
            raise RuntimeError(f'Composition timed out at {regs[15]:x}')

        for address in (0x31c4c,0x51738,0x40470,0x32238,0x3529c,0x51d78):
            put(address,0xe1a0f00e)
        put(0x57314,-1)
        put(0x57ae0,seed)
        put(0x524b0,10)
        put(0x52e38,1)
        for start in (0x26a54,0x26aa8):
            regs[14] = 0xf1000
            run(start,0xf1000,2)
        regs[6] = form
        regs[7] = 0xffffffff
        run(0x31828,0xf54c,1)
        kind = struct.unpack_from('>I',mem,0x52474)[0]
        put(0x57ae0,seed)
        regs[0] = 0xffffffff if home is None else home
        run(0xf54c,0xfc14,2500)
        return decode(lambda a,n: mem[a:a+n],seed,kind)

    return assemble(movement, image, seed, form, home)

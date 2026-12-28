"""Verify the opening timer on the checked US disc. No 3DO audio is loaded."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_R0
from partita import classic
from .disc import executable
from .original import DISC, machine
from .score import opening_bpm


def check(data, seed, form):
    m = machine(data, seed, form)

    def word(address):
        return int.from_bytes(m.mem_read(address, 4), "big")

    calls = []

    def before_play(*_):
        calls.append((word(0x5246C), word(0x5247C)))

    m.hook_add(UC_HOOK_CODE, before_play, begin=0x40470, end=0x40470)
    m.reg_write(UC_ARM_REG_R0, 0xFFFFFFFF)
    m.emu_start(0xF54C, 0xFC14, timeout=25000000)
    assert m.reg_read(UC_ARM_REG_PC) == 0xFC14, (seed, form)
    # Compare the two operands observed at playback entry with the C workspace.
    workspace = classic.workspace(classic.LIBRARY, seed, form)
    pulse, width = (
        int.from_bytes(workspace[k : k + 4], "big") for k in (0x5246C, 0x5247C)
    )
    assert calls == [(pulse, width)], (seed, form, calls, pulse, width)
    # Execute the original integer period conversion in isolation.
    m.emu_start(0x40658, 0x406B0, count=128)
    period = word(0x526A0)
    assert period > 0 and period == (pulse * 4 if pulse < 30 else pulse - pulse // 5)
    assert opening_bpm(pulse, width) == round(14400 / (width * period))
    return seed, form, pulse, width, period, opening_bpm(pulse, width)


if __name__ == "__main__":
    data = executable(Path(DISC.read_text().strip()))
    with ThreadPoolExecutor(4) as pool:
        jobs = [
            pool.submit(check, data, seed, form)
            for seed in (42, 17, 65535, 1001)
            for form in range(16)
        ]
        print("seed form pulse width period nominal_bpm")
        for job in jobs:
            print(*job.result())
        print(len(jobs), "opening timers matched")

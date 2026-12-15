"""Check the disc-free worked example against the first search of fugue 42."""

from pathlib import Path

from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_FP, UC_ARM_REG_R0, UC_ARM_REG_R4, UC_ARM_REG_SP

from partita.planner import plan

from .melody import search
from .original import DISC, executable, machine
from .subject import alternatives, prepare, window
from .verify_voicing import GRID, STRIDE, signed, words


def verify(data):
    setup = plan(42)
    f = prepare(42)
    state = alternatives(f, 1)
    expected = {k: v for k, v in zip(state.options, state.values) if v > -9999}
    context, _ = window(f, 0)
    notes, steps, history = [0] * 4, [0] * 4, [2, 0, 0, 0, 0, 0, -1]
    trials = []
    endpoints = []
    initial = context.rng.state
    result = search(
        context,
        notes,
        steps,
        history,
        trace=lambda *x: trials.append(x),
        endpoint=lambda *x: endpoints.append(x),
    )
    m = machine(data, 42, 2)
    at_plan = []
    actual_trials = []
    actual_endpoints = []

    def get(a):
        return words(m.mem_read(a, 4), 0, 1)[0]

    def check(label, actual, expected):
        if actual != expected:
            raise AssertionError((label, actual, expected))

    def record(m, pc, size, _):
        if pc == 0xFCE4:
            check("plan state", get(0x57AE0) & 0xFFFFFFFF, setup.state)
            at_plan.append(get(0x57ADC))
            return
        if pc == 0x26D6C:
            if at_plan:
                check("first pattern", words(m.mem_read(0x72264, 32), 0, 8), f.pair_pattern)
            return
        if pc == 0x286A0:
            check("draws", get(0x57ADC), at_plan[0] + f.rng.draws)
            check("second pattern", words(m.mem_read(0x72264, 32), 0, 8), tuple(f.indices))
            for i, row in enumerate(f.rows):
                check("rhythm row", words(m.mem_read(0x69018 + 40 * i, 36), 0, 9), row)
            check("harmonic preferences", words(m.mem_read(0x5320C, 32), 0, 8), tuple(f.weights))
            choices = dict(
                (get(0x53B60 + 4 * i), get(0x53B3C + 4 * i))
                for i in range(9)
                if get(0x53B3C + 4 * i) > -9999
            )
            check("alternatives", choices, expected)
            check("state", get(0x57AE0) & 0xFFFFFFFF, initial)
            check("boundary", words(m.mem_read(0x54700, 48), 0, 12), context.upcoming)
            check("voice", m.reg_read(UC_ARM_REG_R0), context.voice)
            return
        score = signed(m.reg_read(UC_ARM_REG_R4))
        if pc == 0x2B518:
            fp = m.reg_read(UC_ARM_REG_FP)
            sp = m.reg_read(UC_ARM_REG_SP)
            actual_trials.append((get(fp + 12), get(sp + 132), get(sp + 128), score))
        else:
            row = tuple(m.mem_read(GRID + context.voice * STRIDE + context.first, 4))
            actual_endpoints.append((row, score))

    for pc in (0xFCE4, 0x26D6C, 0x286A0, 0x2B518, 0x2B764):
        m.hook_add(UC_HOOK_CODE, record, begin=pc, end=pc)
    m.reg_write(UC_ARM_REG_R0, 0xFFFFFFFF)
    m.emu_start(0xF54C, 0x286A4, timeout=25_000_000)
    check("return", signed(m.reg_read(UC_ARM_REG_R0)), result)
    check("trials", actual_trials, trials)
    check("endpoints", actual_endpoints, endpoints)
    check("final state", get(0x57AE0) & 0xFFFFFFFF, context.rng.state)
    print(
        f"First window matched in order, {len(trials)} trials and {len(endpoints)} endpoints, score {result}"
    )


if __name__ == "__main__":
    verify(executable(Path(DISC.read_text().strip())))

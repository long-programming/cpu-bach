"""Synthetic comparisons of the helpers missed by the score corpus.

Exercise the same input on the two implementations. Save no snapshots.
This does not establish that a normal performance calls these functions.
"""

import json
import struct
import subprocess
from collections import Counter
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_SP

from .decompile import name
from .native import LOCAL
from .original import DISC, executable, machine

BASE, END = 0x522F8, 0x73000
GRID = 0x5C2BC
RANKS = 0x6925C


def build(path, targets):
    src = (LOCAL / "composer.c").read_text().split("static u32 selected_type;")[0]
    cases = []
    for i, pc in enumerate(targets):
        key = name(pc)
        header = f"static void {key}(void) {{"
        if src.count(header) != 1:
            raise ValueError(key)
        src = src.replace(header, header + f"\n    visited |= 1u << {i};")
        cases.append(f"case {pc}: {key}(); break;")
    src = "static unsigned visited;\n" + src
    src += (
        """
int main(int argc, char **argv) {
    if (argc != 6) return 1;
    if (setjmp(done)) return 1;
    if (fread(mem + 0x522f8, 1, 0x20d08, stdin) != 0x20d08) return 2;
    sp = 0xf0000;
    lr = 0xf1000;
    r0 = strtoul(argv[2], NULL, 10);
    r1 = strtoul(argv[3], NULL, 10);
    r2 = strtoul(argv[4], NULL, 10);
    r3 = strtoul(argv[5], NULL, 10);
    switch (strtoul(argv[1], NULL, 10)) {
"""
        + "\n".join(cases)
        + """
    default: return 3;
    }
    store(0x522f0, visited);
    store(0x522f4, r0);
    return fwrite(mem + 0x522f0, 1, 0x20d10, stdout) == 0x20d10 ? 0 : 4;
}
"""
    )
    (path / "probe.c").write_text(src)
    subprocess.run(["clang", "-std=c11", "-O2", "probe.c", "-o", "probe"], cwd=path, check=True)


def verify(path, targets):
    m = machine(executable(Path(DISC.read_text().strip())), 42, 2)
    visits = set()

    def record(m, pc, size, user):
        visits.add(pc)

    for pc in targets:
        m.hook_add(UC_HOOK_CODE, record, begin=pc, end=pc)
    checks = Counter()
    digest = sha256()

    def word(a, x):
        m.mem_write(a, struct.pack(">I", x & 0xFFFFFFFF))

    def get(a):
        return int.from_bytes(m.mem_read(a, 4), "big", signed=True)

    def compare(pc, *values):
        args = [x & 0xFFFFFFFF for x in values] + [0] * (4 - len(values))
        visits.clear()
        start = bytes(m.mem_read(BASE, END - BASE))
        result = subprocess.run(
            [path / "probe", str(pc), *map(str, args)],
            input=start,
            stdout=subprocess.PIPE,
            timeout=5,
            check=True,
        )
        bits, r0 = struct.unpack(">II", result.stdout[:8])
        for i in range(13):
            m.reg_write(UC_ARM_REG_R0 + i, args[i] if i < 4 else 0)
        m.reg_write(UC_ARM_REG_LR, 0xF1000)
        m.reg_write(UC_ARM_REG_SP, 0xF0000)
        m.emu_start(pc, 0xF1000, timeout=2_000_000)
        if m.reg_read(UC_ARM_REG_PC) != 0xF1000:
            raise RuntimeError(hex(pc))
        if {t for i, t in enumerate(targets) if bits >> i & 1} != visits:
            raise AssertionError((pc, visits, bits))
        if r0 != m.reg_read(UC_ARM_REG_R0):
            raise AssertionError((hex(pc), "return", r0, m.reg_read(UC_ARM_REG_R0)))
        actual = bytes(m.mem_read(BASE, END - BASE))
        if result.stdout[8:] != actual:
            first = next(i for i, (x, y) in enumerate(zip(result.stdout[8:], actual)) if x != y)
            raise AssertionError((hex(pc), hex(BASE + first)))
        digest.update(result.stdout)
        checks.update(visits)

    word(0x5247C, 4)
    word(0x57314, -1)
    word(0x572F0, 1)
    compare(0x1ADDC)
    compare(0x4C9B8)
    for seed in (0, 42, 65535):
        word(0x57AE0, seed)
        word(0x57AD0, 2)
        compare(0x32E84, 7, 0)
        expected = ((((seed * 0x15A4E35 + 1) >> 16) & 32767) * 65535) >> 15
        if get(0x57AE0) != expected:
            raise AssertionError("seed")
    for i in range(32):
        word(0x54584 + 4 * i, i)
    compare(0x270B4)
    if [get(0x54584 + 4 * i) for i in range(32)] != [0] + [64 // i for i in range(1, 32)]:
        raise AssertionError("preferences")
    word(0x6010C, 0)
    m.mem_write(0x5FEA4, bytes([0]))
    for pitch in (36, 40, 43):
        m.mem_write(GRID, bytes([pitch, 0, 0, 0]))
        compare(0x18F28, 0)
    for width in (3, 4, 6):
        word(0x5247C, width)
        word(0x54604, 0)
        compare(0x2C440)
        offered = []
        for i, (melody, bonus) in enumerate(
            [
                (4, 1),
                (2, 3),
                (8, -1),
                (6, 0),
                (3, 1),
                (1, 1),
                (0, 2),
                (7, -4),
                (1, 0),
                (0, 0),
                (10, 1),
            ]
        ):
            notes = bytes([32 + i] * width)
            m.mem_write(GRID + 1, notes)
            compare(0x2C4A4, 0, width, melody, bonus)
            offered.append((melody, bonus, notes))
        ranked = sorted(offered, key=lambda row: -sum(row[:2]))[:8]
        for i, (a, b, notes) in enumerate(ranked):
            row = RANKS + i * 40
            if (get(row), get(row + 4)) != (a, b):
                raise AssertionError("rank order")
            if [get(row + 8 + 4 * j) for j in range(width)] != list(notes):
                raise AssertionError("stored notes")
        compare(0x2C628, 0)
        for i, (a, b, notes) in enumerate(ranked):
            pos = 32 + 2 * i
            if m.mem_read(GRID + pos * width + 1, width) != notes:
                raise AssertionError("rank display")
    if set(checks) != set(targets):
        raise AssertionError(set(targets) - set(checks))
    return dict(sha256=digest.hexdigest(), checks_by_entry={name(k): checks[k] for k in targets})


if __name__ == "__main__":
    counts = json.loads(Path(__file__).with_name("native-coverage.json").read_text())[
        "movement_counts"
    ]
    targets = [int(key.rsplit("_", 1)[1], 16) for key, n in counts.items() if not n]
    with TemporaryDirectory(dir=LOCAL) as tmp:
        build(Path(tmp), targets)
        print(json.dumps(verify(Path(tmp), targets), indent=2))

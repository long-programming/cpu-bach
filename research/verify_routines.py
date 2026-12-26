"""Compare individual C calls to original ARM on identical entry states.

The existing low-level worker supplies test *inputs* only. All observable
results come from independent execution. No snapshots survive a run.
"""

import argparse
import json
import struct
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from unicorn import UC_ARCH_ARM, UC_MODE_BIG_ENDIAN, Uc
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_SP

from . import original, verify_helpers
from .native import LOCAL

HERE = Path(__file__).parent
BASE, END, TOP = 0x522F8, 0x73000, 0xF0000
SIZE = END - BASE
REGS = [UC_ARM_REG_R0 + i for i in range(13)] + [UC_ARM_REG_SP, UC_ARM_REG_LR]
FRAME = struct.Struct("=15I")
BOUNDARIES = {
    0x31828: 0xF54C,
    0xF54C: 0xFC14,
    0x1BBC0: 0xFC14,
    0x45644: 0xFC14,
    0x492EC: 0xFC14,
}
C_REGS = [
    "r0",
    "r1",
    "r2",
    "r3",
    "r4",
    "r5",
    "r6",
    "r7",
    "r8",
    "r9",
    "r10",
    "fp",
    "ip",
    "sp",
    "lr",
]

IO = r"""
#include <errno.h>
static u32 *const regs[] = {REGISTERS_HERE};
static void snapshot(FILE *file, u32 entry_sp) {
    if (entry_sp > 0xf0000 || entry_sp < 0x73000) exit(70);
    for (int i = 0; i < 15; i++)
        if (fwrite(regs[i], 4, 1, file) != 1) exit(71);
    if (fwrite(mem+0x522f8, 1, 0x20d08, file) != 0x20d08) exit(72);
    size_t size = 0xf0000 - entry_sp;
    if (fwrite(mem+entry_sp, 1, size, file) != size) exit(73);
}
""".replace("REGISTERS_HERE", ", ".join("&" + r for r in C_REGS))

CAPTURE = r"""
static unsigned seen[167], visited;
static void capture(unsigned index, unsigned pc) {
    if (seen[index]++) return;
    char path[32];
    snprintf(path, sizeof path, "%05x.entry", pc);
    FILE *f = fopen(path, "wbx");
    if (!f) {
        if (errno != EEXIST) exit(74);
        return;
    }
    snapshot(f, sp);
    if (fclose(f)) exit(75);
}
"""

DRIVER = r"""
static void invoke(unsigned pc) {
    switch (pc) {
        DISPATCH_HERE
        default: exit(76);
    }
}
int main(int argc, char **argv) {
    if (argc == 4) return offline_main(argc, argv);
    if (argc == 6) {
        if (setjmp(done)) return 77;
        if (fread(mem+0x522f8, 1, 0x20d08, stdin) != 0x20d08) return 78;
        sp = 0xf0000; lr = 0xf1000;
        for (int i=0; i<4; i++) *regs[i] = strtoul(argv[i+2], NULL, 10);
        invoke(strtoul(argv[1], NULL, 10));
        store(0x522f0, visited); store(0x522f4, r0);
        return fwrite(mem+0x522f0, 1, 0x20d10, stdout) == 0x20d10 ? 0 : 79;
    }
    if (argc != 2) return 80;
    for (int i=0; i<15; i++)
        if (fread(regs[i], 4, 1, stdin) != 1) return 81;
    u32 saved = sp;
    if (saved < 0x73000 || saved > 0xf0000) return 82;
    if (fread(mem+0x522f8, 1, 0x20d08, stdin) != 0x20d08) return 83;
    if (fread(mem+saved, 1, 0xf0000-saved, stdin) != 0xf0000-saved) return 84;
    switch (setjmp(done)) {
        case 0: invoke(strtoul(argv[1], NULL, 10)); break;
        case 1: break;
        default: return 86;
    }
    snapshot(stdout, saved);
    return 0;
}
"""


def compile_probe(directory, functions, rare, source, collect):
    cases = []
    header = IO + (CAPTURE if collect else "static unsigned visited;\n")
    for i, (pc, key) in enumerate(functions.items()):
        token = f"static void {key}(void) {{"
        if source.count(token) != 1:
            raise ValueError(key)
        if i == 0:
            source = source.replace(token, header + "\n" + token)
        if collect or pc in rare:
            code = f"capture({i},{pc});" if collect else ""
            if pc in rare:
                code += f" visited |= 1u << {rare.index(pc)};"
            source = source.replace(token, token + "\n    " + code)
        cases.append(f"case {pc}: {key}(); break;")
    source = source.replace("int main(", "int offline_main(")
    source += DRIVER.replace("DISPATCH_HERE", "\n        ".join(cases))
    binary = "probe" if collect else "replay"
    (directory / (binary + ".c")).write_text(source)
    subprocess.run(
        ["clang", "-std=c11", "-O2", binary + ".c", "-o", binary],
        cwd=directory,
        check=True,
    )


def collect_states(directory, rare, first):
    from contextlib import chdir

    (directory / "tables.dat").write_bytes((LOCAL / "tables.dat").read_bytes())
    keys = {}

    def remember(label):
        for path in directory.glob("*.entry"):
            keys.setdefault(int(path.stem, 16), label)

    # These cases added previously unseen functions on the reference build.
    extra = [(0, f) for f in (0, 2, 4, 8, 13, 14)] + [
        (2, 0),
        (2, 3),
        (33, 0),
        (5, 14),
        (13, 0),
    ]
    for seed, form in dict.fromkeys(
        [(s, f) for s in (first, 42) for f in range(16)] + extra
    ):
        subprocess.run(
            [directory / "probe", str(seed), str(form), "-1"],
            cwd=directory,
            stdout=subprocess.DEVNULL,
            check=True,
            timeout=30,
        )
        remember([seed, form])
        if len(keys) >= 167 - len(rare):
            break
    print(f"{len(keys)} offline entries captured", file=sys.stderr, flush=True)
    with chdir(directory):
        helpers = verify_helpers.verify(directory, rare)
    remember("synthetic")
    return keys, helpers


def compare(directory, data, pc):
    raw = (directory / f"{pc:05x}.entry").read_bytes()
    inputs = list(FRAME.unpack_from(raw))
    entry_sp = inputs[13]
    inputs[14] = 0xF1000
    raw = FRAME.pack(*inputs) + raw[FRAME.size :]
    if len(raw) != FRAME.size + SIZE + TOP - entry_sp:
        raise ValueError("Invalid state size")
    result = subprocess.run(
        [directory / "replay", str(pc)],
        input=raw,
        stdout=subprocess.PIPE,
        check=True,
        timeout=120,
    ).stdout
    if len(result) != len(raw):
        raise ValueError("Truncated result")
    m = Uc(UC_ARCH_ARM, UC_MODE_BIG_ENDIAN)
    m.mem_map(0, 0x100000)
    m.mem_write(0, data[:BASE])
    for a in original.SKIP:
        m.mem_write(a, bytes.fromhex("e1a0f00e"))
    m.mem_write(BASE, raw[FRAME.size : FRAME.size + SIZE])
    if entry_sp < TOP:
        m.mem_write(entry_sp, raw[FRAME.size + SIZE :])
    for reg, value in zip(REGS, inputs):
        m.reg_write(reg, value)
    stop = BOUNDARIES.get(pc, 0xF1000)
    m.emu_start(pc, stop, timeout=120_000_000)
    if m.reg_read(UC_ARM_REG_PC) != stop:
        raise RuntimeError(
            f"ARM did not return at {pc:x}, stopped at {m.reg_read(UC_ARM_REG_PC):x}"
        )
    arm = bytes(m.mem_read(BASE, SIZE))
    if entry_sp < TOP:
        arm += bytes(m.mem_read(entry_sp, TOP - entry_sp))
    actual = result[FRAME.size :]
    mismatches = []
    if arm != actual:
        offsets = [i for i, (a, b) in enumerate(zip(arm, actual)) if a != b]
        addresses = [
            hex(BASE + i if i < SIZE else entry_sp + i - SIZE) for i in offsets[:5]
        ]
        mismatches.append(f"{len(offsets)} memory bytes at {addresses}")
    values = FRAME.unpack_from(result)
    observed = [0, *range(4, 12), 13]
    checked = bytearray()
    for i in observed:
        v = m.reg_read(REGS[i])
        if v != values[i]:
            mismatches.append(f"{C_REGS[i]} ARM={v:x} C={values[i]:x}")
        checked.extend(v.to_bytes(4, "big"))
    record = {
        "input_sha256": sha256(raw).hexdigest(),
        "output_sha256": sha256(arm + checked).hexdigest(),
        "caller_bytes": TOP - entry_sp,
        "changed_bytes": sum(a != b for a, b in zip(arm, raw[FRAME.size :])),
    }
    if mismatches:
        record["errors"] = mismatches
    return record


def check(args):
    path, data, pc = args
    try:
        return compare(path, data, pc)
    except (RuntimeError, subprocess.SubprocessError) as exc:
        return {"errors": [str(exc)]}


def verify(source, functions, jobs=6, first=42):
    data = original.executable(Path(original.DISC.read_text().strip()))
    counts = json.loads((HERE / "native-coverage.json").read_text())["movement_counts"]
    baseline = {int(key[-5:], 16): key for key in counts}
    rare = [a for a, k in baseline.items() if not counts[k]]
    if set(functions) != set(baseline) or len(functions) != 167:
        raise ValueError("Unexpected inventory")
    with TemporaryDirectory(dir=LOCAL) as tmp:
        path = Path(tmp)
        original_c = (LOCAL / "composer.c").read_text()
        compile_probe(path, baseline, rare, original_c, True)
        compile_probe(path, functions, rare, source, False)
        cases, helpers = collect_states(path, rare, first)
        # Also run all the controlled helper sequences on the new implementation,
        # independently of the captured single-call comparisons.
        alternate = path / "controlled"
        alternate.mkdir()
        (alternate / "probe").symlink_to(path / "replay")
        if verify_helpers.verify(alternate, rare) != helpers:
            raise AssertionError("Controlled helper cases differed")
        if set(cases) != set(baseline):
            raise ValueError("Missing entries", set(baseline) - set(cases))
        rows = {}
        passed = 0
        with ProcessPoolExecutor(jobs) as pool:
            for pc, row in zip(
                baseline, pool.map(check, ((path, data, pc) for pc in baseline))
            ):
                rows[f"{pc:05x}"] = dict(origin=cases[pc], **row)
                if "errors" in row:
                    print(hex(pc), row["errors"], file=sys.stderr)
                else:
                    passed += 1
                if len(rows) % 20 == 0 or len(rows) == 167:
                    print(
                        f"{passed} passed, {167 - len(rows)} untested",
                        file=sys.stderr,
                        flush=True,
                    )
    return {
        "passed": passed,
        "first_seed": first,
        "source_sha256": sha256(source.encode()).hexdigest(),
        "image_sha256": sha256(data).hexdigest(),
        "helper_digest": helpers["sha256"],
        "calls": rows,
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path, nargs="?", default=LOCAL)
    cli.add_argument("--jobs", type=int, default=6)
    cli.add_argument("--seed", type=int, default=42)
    args = cli.parse_args()
    funcs = {
        int(k[-5:], 16): k
        for k in json.loads((args.directory / "calls.json").read_text())
    }
    report = verify(
        (args.directory / "composer.c").read_text(), funcs, args.jobs, args.seed
    )
    print(json.dumps(report, indent=2))
    sys.exit(report["passed"] != 167)

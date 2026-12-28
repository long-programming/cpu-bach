"""Direct replay of original ARM vs value-passing C, with private case inputs."""

import argparse
import json
import re
import struct
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from unicorn import UC_ARCH_ARM, UC_MODE_BIG_ENDIAN, Uc
from unicorn.arm_const import UC_ARM_REG_PC

from . import original, verify_helpers, verify_reconstruction, verify_workspace
from .clean_c import NAME
from .clean_ir import HERE, OUT
from .native import LOCAL
from .verify_routines import (
    BASE,
    BOUNDARIES,
    FRAME,
    REGS,
    SIZE,
    TOP,
    collect_states,
    compile_probe,
)


@lru_cache(maxsize=1)
def image():
    data = original.executable(Path(original.DISC.read_text().strip()))
    if sha256(data).hexdigest() != original.DIGEST:
        raise ValueError("Unexpected executable")
    return data


def replay_source(d, source, functions):
    # The adapter decodes the legacy call layout once. The engine sees C arguments.
    cases = []
    for key, item in functions.items():
        nums = []
        if item["scratch"] is not None:
            nums.append(f"caller - {item['scratch']}u")
        for n in item["params"]:
            if n == 16:
                nums.append("inputs[6]")
            elif n < 4 or key == "31828":
                nums.append(f"inputs[{n}]")
            else:
                nums.append(f"load(caller + {(n - 4) * 4})")
        cases.append(
            f"case 0x{key}: result = {item['name']}({', '.join(nums)}); break;"
        )
    src = (
        source.split("int main(int argc")[0]
        + """
int main(int argc,char **argv) {
    u32 inputs[15], result;
    if(argc!=2 || fread(inputs,4,15,stdin)!=15) return 20;
    u32 caller=inputs[13];
    if(caller<0x73000 || caller>0xf0000) return 21;
    size_t live=0xf0000-caller;
    if(fread(mem+0x522f8,1,0x20d08,stdin)!=0x20d08) return 22;
    if(fread(mem+caller,1,live,stdin)!=live) return 23;
    switch(strtoul(argv[1],NULL,16)){
"""
        + "\n".join(cases)
        + """
    default: return 24;
    }
    if(fwrite(&result,4,1,stdout)!=1) return 25;
    if(fwrite(mem+0x522f8,1,0x20d08,stdout)!=0x20d08) return 26;
    return fwrite(mem+caller,1,live,stdout)!=live;
}
"""
    )
    (d / "check.c").write_text(src)
    subprocess.run(
        ["clang", "-O2", "-std=c11", "check.c", "-o", "check"], cwd=d, check=True
    )


def exercise_helpers(d, functions, rare):
    """Run the separate sequence tests, recording visits within nested calls."""
    src = (d / "check.c").read_text()
    switch = src.split("switch(strtoul(argv[1],NULL,16)){")[1].split("default:")[0]
    src = "static unsigned visited;\n" + src.split("int main(int argc")[0]
    for i, pc in enumerate(rare):
        name = functions[f"{pc:05x}"]["name"]
        src, n = re.subn(
            r"(u32 " + name + r"\([^\n]+\) \{)", r"\1" + f" visited |= 1u << {i};", src
        )
        if n != 1:
            raise ValueError(name)
    src += (
        """
int main(int argc, char **argv) {
    u32 inputs[15]={0}, result, caller=0xf0000;
    if (argc!=6) return 1;
    for (int i=0;i<4;i++) inputs[i]=strtoul(argv[i+2],NULL,10);
    if (fread(mem+0x522f8,1,0x20d08,stdin)!=0x20d08) return 2;
    switch(strtoul(argv[1],NULL,10)){
"""
        + switch
        + """
    default: return 3;
    }
    store(0x522f0,visited);
    store(0x522f4,result);
    return fwrite(mem+0x522f0,1,0x20d10,stdout)!=0x20d10;
}
"""
    )
    path = d / "sequences"
    path.mkdir()
    (path / "probe.c").write_text(src)
    subprocess.run(
        ["clang", "-O2", "-std=c11", "probe.c", "-o", "probe"], cwd=path, check=True
    )
    return verify_helpers.verify(path, rare)


def arm(raw, pc):
    inputs = FRAME.unpack_from(raw)
    m = Uc(UC_ARCH_ARM, UC_MODE_BIG_ENDIAN)
    m.mem_map(0, 0x100000)
    m.mem_write(0, image()[:BASE])
    for address in original.SKIP:
        m.mem_write(address, bytes.fromhex("e1a0f00e"))
    m.mem_write(BASE, raw[FRAME.size : FRAME.size + SIZE])
    caller = inputs[13]
    if caller < TOP:
        m.mem_write(caller, raw[FRAME.size + SIZE :])
    for reg, value in zip(REGS, inputs):
        m.reg_write(reg, value)
    stop = BOUNDARIES.get(pc, 0xF1000)
    m.emu_start(pc, stop, timeout=120000000)
    if m.reg_read(UC_ARM_REG_PC) != stop:
        raise RuntimeError(f"ARM stopped before boundary {pc:x}")
    state = bytes(m.mem_read(BASE, SIZE))
    if caller < TOP:
        state += bytes(m.mem_read(caller, TOP - caller))
    return struct.pack("=I", m.reg_read(REGS[0])) + state


def check(task):
    d, captures, key = task
    pc = int(key, 16)
    raw = (captures / (key + ".entry")).read_bytes()
    raw = raw[:56] + struct.pack("=I", 0xF1000) + raw[60:]
    expected = arm(raw, pc)
    if len(expected) != 4 + len(raw) - FRAME.size:
        raise ValueError("bad entry length")
    report = {
        "input": sha256(raw).hexdigest(),
        "reference": sha256(expected).hexdigest(),
    }
    report["changed_bytes"] = sum(
        a != b for a, b in zip(raw[FRAME.size :], expected[4:])
    )
    try:
        run = subprocess.run(
            [d / "check", key], input=raw, capture_output=True, timeout=12, check=False
        )
        report["actual"] = sha256(run.stdout).hexdigest()
        if run.returncode:
            report["error"] = f"exit {run.returncode}"
        elif run.stdout != expected:
            actual = run.stdout
            bad = [i for i, (a, b) in enumerate(zip(expected, actual)) if a != b]
            report["error"] = [
                len(bad),
                [hex(BASE + i - 4) if i >= 4 else "result" for i in bad[:5]],
            ]

    except subprocess.TimeoutExpired:
        report["error"] = "timeout"
    return key, report


def sweep(d, captures, jobs):
    ordinary = 0
    rows = {}
    with ProcessPoolExecutor(jobs) as pool:
        tasks = [
            (d, captures, k)
            for k in sorted(json.loads((OUT / "functions.json").read_text()))
        ]
        for k, r in pool.map(check, tasks):
            rows[k] = r
            if "error" in r:
                print(k, r["error"], file=sys.stderr, flush=True)
            else:
                ordinary += 1
            if len(rows) % 25 == 0:
                print(ordinary, "passed of", len(rows), file=sys.stderr, flush=True)
    print(ordinary, "of 167", file=sys.stderr, flush=True)
    return rows


def audit(source, functions):
    plain = re.sub(r"/\*.*?\*/", "", source, flags=re.DOTALL)
    forbidden = r"\b(?:r\d+|sp|fp|ip|lr|pc|lhs|rhs|goto|longjmp|setjmp|asm|__asm__|L_[a-f0-9]+|UNDEFINED)\b|^\s*[a-zA-Z_]\w*\s*:"
    bad = re.search(forbidden, plain, re.MULTILINE)
    if bad:
        raise ValueError("Unexpected low-level operation " + bad[0])
    keys = {f"{k:05x}" for k in NAME}
    if set(functions) != keys or len(keys) != 167:
        raise ValueError("Inventory mismatch")
    for key, info in functions.items():
        name = NAME[int(key, 16)]
        if (
            name != info["name"]
            or len(
                re.findall(
                    r"^(?:static )?u32 " + name + r"\([^\n]+\) \{", plain, re.MULTILINE
                )
            )
            != 1
        ):
            raise ValueError(key)
    return sorted(
        keys
        - set(
            re.findall(
                r"static void f_(\w+)\(void\)",
                (HERE / "engine_primitives.h").read_text(),
            )
        )
    )


def verify(jobs):
    if sys.byteorder != "little":
        raise RuntimeError("Entry snapshots require a little-endian host")
    source = (OUT / "composer.c").read_text()
    functions = json.loads((OUT / "functions.json").read_text())
    targets = audit(source, functions)
    if len(targets) != 128:
        raise ValueError("Unexpected rewrite set")
    counts = json.loads((HERE / "native-coverage.json").read_text())["movement_counts"]
    baseline = {int(k[-5:], 16): k for k in counts}
    rare = [pc for pc, k in baseline.items() if not counts[k]]
    passes = {}
    with TemporaryDirectory(dir=OUT) as temp:
        d = Path(temp)
        replay_source(d, source, functions)
        helpers = exercise_helpers(d, functions, rare)
        if helpers != json.loads((HERE / "native-helpers.json").read_text()):
            raise ValueError("Helper sequence mismatch")
        compile_probe(d, baseline, rare, (LOCAL / "composer.c").read_text(), True)
        for seed in (42, 15731):
            path = d / str(seed)
            path.mkdir()
            (path / "probe").symlink_to(d / "probe")
            origins, _ = collect_states(path, rare, seed)
            if set(origins) != set(baseline):
                raise ValueError("Incomplete input set")
            rows = sweep(d, path, jobs)
            for k, r in rows.items():
                r["origin"] = origins[int(k, 16)]
            passes[str(seed)] = rows
    pairs = {(k, r["input"]) for rows in passes.values() for k, r in rows.items()}
    failures = sorted(
        {k for rows in passes.values() for k, row in rows.items() if "error" in row}
    )
    return {
        "helpers": helpers,
        "source_sha256": sha256(source.encode()).hexdigest(),
        "executable_sha256": original.DIGEST,
        "workspace_bytes": SIZE,
        "targets": targets,
        "distinct_inputs": len(pairs),
        "passed": len(functions) - len(failures),
        "rewrites_passed": len(set(targets) - set(failures)),
        "failures": failures,
        "passes": passes,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--only", choices=["calls", "corpus", "arm"])
    args = parser.parse_args()
    subprocess.run(
        [
            "clang",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-std=c11",
            "-O2",
            "composer.c",
            "-o",
            "compose",
        ],
        cwd=OUT,
        check=True,
    )
    checks = {
        "calls": lambda: verify(args.jobs),
        "corpus": lambda: verify_reconstruction.sweep(args.jobs, OUT),
        "arm": lambda: verify_workspace.sweep(
            args.jobs,
            [
                173,
                7481,
                31013,
                48641,
                62171,
                5,
                8,
                12,
                16,
                41,
                73,
                76,
                78,
                83,
                87,
                93,
                115,
                118,
            ],
            OUT,
        ),
    }
    for name, run in checks.items():
        if args.only and name != args.only:
            continue
        result = run()
        (OUT / f"clean-{name}.json").write_text(json.dumps(result, indent=2) + "\n")
        if (
            result.get("failures")
            or result.get("differences")
            or not result.get("matches_reference", True)
        ):
            sys.exit(f"Failed {name}, see local/clean/clean-{name}.json")
        print(
            name, "matched", result.get("passed", result.get("movements")), flush=True
        )

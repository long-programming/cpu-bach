"""Adapt the verified standalone worker for concurrent, cancellable library calls."""

import argparse
import json
import os
import re
import subprocess
import tempfile
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
LOCAL = ROOT / "local/standalone"
SOURCE = LOCAL / "composer.c"
LIBRARY = LOCAL / "libclassic.so"
SIGNATURE = re.compile(r"^(?:static )?(u32|void) (\w+)\(([^\n]*)\)(;| \{)$")


def adapt(source):
    expected = json.loads((ROOT / "research/standalone-arm.json").read_text())[
        "source_sha256"
    ]
    if sha256(source.encode()).hexdigest() != expected:
        raise ValueError(
            "Use the verified standalone composer.c. Unexpected source digest."
        )
    # Only the verified single-file edition is supported. Preserve the CLI's
    # initialization and movement boundary, replacing just its I/O.
    body, driver = source.split("int main(int argc")
    body = body[body.index("static u32 load8(") :]
    driver = driver[
        driver.index("    initialize_composition_defaults();") : driver.index(
            "    return fwrite("
        )
    ]
    lines = body.splitlines()
    names = {m[2] for s in lines if (m := SIGNATURE.match(s))}
    # These helpers have no memory effects or calls requiring the context.
    names.difference_update({"signed_byte", "shl", "sar", "return_zero"})
    calls = re.compile(r"\b(" + "|".join(sorted(names)) + r")\((\)?)")

    def context(line):
        return calls.sub(lambda m: m[1] + "(ctx" + (")" if m[2] else ", "), line)

    out = [(HERE / "adapter.h").read_text()]
    for line in lines:
        m = SIGNATURE.match(line)
        if m and m[2] in names:
            result, name, args, end = m.groups()
            args = "" if args == "void" else ", " + args
            out.append(f"static {result} {name}(Composer *ctx{args}){end}")
            leave = "return;" if result == "void" else "return 0;"
            if end == " {" and (
                name
                not in {
                    "load",
                    "load8",
                    "store",
                    "store8",
                    "quotient",
                    "remainder_of",
                    "check_callback",
                }
            ):
                out.append("    if (stopped(ctx)) " + leave)
            continue
        line = context(line).replace("sizeof mem", "WORKSPACE_BYTES")
        line = re.sub(r"\bmem\b", "ctx->memory", line)
        if "fail(" in line:
            line = re.sub(
                r"fail\((\d+)\);",
                r"{ if (!ctx->error) ctx->error = \1; " + leave + " }",
                line,
            )
        out.append(line)
        if re.match(r"^\s*(while|for) \(.*\) \{$", line):
            out.append(
                " " * (len(line) - len(line.lstrip()) + 4)
                + "if (stopped(ctx)) "
                + leave
            )
    out.append(
        """
API int partita_compose(unsigned char *memory, u32 size, u32 seed,
                        u32 selection, int home, const u32 *stop) {
    if (!memory || size != WORKSPACE_BYTES || !stop || seed > 65535 || selection >= 16 ||
        !(home == -1 || (home >= 0 && home <= 11) || (home >= 32 && home <= 43))) return 11;
    if (__atomic_load_n(stop, __ATOMIC_ACQUIRE)) return CANCELLED;
    Composer instance = {memory, stop, 0, 0};
    Composer *ctx = &instance;
    for (u32 i = 0; i < size; ++i) memory[i] = 0;
"""
        + context(driver)
        + """    return ctx->error;
}
"""
    )
    return "\n".join(out)


def build(target=LIBRARY, arch=None):
    target.parent.mkdir(parents=True, exist_ok=True)
    args = [
        "clang",
        "-std=c11",
        "-O2",
        "-fPIC",
        "-ffreestanding",
        "-fvisibility=hidden",
        "-Wall",
        "-Wextra",
        "-Werror",
        "-shared",
        "-Wl,-z,defs,-z,now,-z,relro,-soname,libclassic.so",
    ]
    if arch:
        args.extend(
            [
                "--target=" + arch + "-linux-android26",
                "-fuse-ld=lld",
                "-nostdlib",
                "-Wl,-z,max-page-size=16384",
            ]
        )
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        source = Path(tmp) / "classic.c"
        source.write_text(adapt(SOURCE.read_text()))
        output = Path(tmp) / "libclassic.so"
        subprocess.run([*args, source, "-o", output], check=True)
        os.replace(output, target)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--arch", choices=["x86_64", "aarch64"])
    cli.add_argument("--output", type=Path, default=LIBRARY)
    args = cli.parse_args()
    build(args.output, args.arch)

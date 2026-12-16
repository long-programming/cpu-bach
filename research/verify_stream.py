"""Check the Lean draw model against the independent code and optional local references."""

import argparse
import ast
import inspect
import json
import struct
import subprocess
import tempfile
import textwrap
from pathlib import Path

from partita.planner import Stream

HERE = Path(__file__).resolve().parent
LEAN = HERE / "lean"


def arithmetic(node, names):
    """Translate only side-effect-free, nonnegative expressions in Stream.draw."""
    if isinstance(node, ast.Constant) and type(node.value) is int and node.value >= 0:
        return str(node.value)
    if isinstance(node, (ast.Attribute, ast.Name)) and ast.unparse(node) in names:
        return names[ast.unparse(node)]
    if isinstance(node, ast.BinOp):
        op = {ast.Add: "+", ast.Mult: "*", ast.BitAnd: "&&&", ast.RShift: ">>>"}[type(node.op)]
        return f"({arithmetic(node.left, names)} {op} {arithmetic(node.right, names)})"
    raise ValueError("Unsupported expression in Stream.draw")


def python_obligations():
    """Make changes to the actual arithmetic fail replay until the model agrees."""
    (method,) = ast.parse(textwrap.dedent(inspect.getsource(Stream.draw))).body
    guard, update, count, result = method.body
    if (
        not isinstance(guard, ast.If)
        or ast.unparse(guard.test) != "not 1 <= bound <= 65535"
        or guard.orelse
        or not isinstance(update, ast.Assign)
        or [ast.unparse(t) for t in update.targets] != ["self.state"]
        or ast.unparse(count) != "self.draws += 1"
        or not isinstance(result, ast.Return)
    ):
        raise ValueError("Revisit Stream.draw control flow")
    state = arithmetic(update.value, {"self.state": "s"})
    value = arithmetic(result.value, {"self.state": "x", "bound": "b"})
    return f"""
open Partita
example (s : Nat) : {state} = pythonNext s := by rfl
example (x b : Nat) : {value} = pythonValue x b := by rfl
"""


def prove(lean):
    source = (LEAN / "Stream.lean").read_text() + python_obligations()
    run = subprocess.run([lean, "--stdin"], input=source, text=True, cwd=LEAN, capture_output=True)
    if run.returncode or "sorryAx" in run.stdout or "_native" in run.stdout:
        raise RuntimeError(run.stdout + run.stderr)
    print(run.stdout.strip())


def native_probe(directory):
    """Run the actual translated subroutine with a fresh stack and explicit state."""
    from .native import LOCAL

    source = (LOCAL / "composer.c").read_text()
    if source.count("int main(int argc, char **argv)") != 1:
        raise ValueError("Unrecognized C worker")
    source = source.replace(
        "int main(int argc, char **argv)", "int unused_main(int argc, char **argv)"
    )
    source += r"""
int main(void) {
    unsigned state, count, bound;
    while (scanf("%u%u%u", &state, &count, &bound) == 3) {
        sp = 0xf0000;
        store(0x57ae0, state);
        store(0x57adc, count);
        r0 = bound;
        draw_4ad6c();
        printf("%u %u %u\n", load(0x57ae0), load(0x57adc), r0);
    }
    return 0;
}
"""
    binary = directory / "probe"
    subprocess.run(
        ["clang", "-std=c11", "-O1", "-x", "c", "-", "-o", binary],
        text=True,
        input=source,
        check=True,
    )
    return binary


def cases():
    # Invert the odd multiplier to make the next state hit both sign boundaries.
    inv = pow(0x015A4E35, -1, 2**32)
    for high in (0, 1, 16383, 16384, 32766, 32767, 32768, 32769, 65534, 65535):
        for low in (0, 65535):
            state = (((high << 16) + low - 1) * inv) % 2**32
            for count in (0, 0x7FFFFFFF, 0xFFFFFFFF):
                for bound in (1, 2, 3, 5, 7, 8, 12, 16, 32767, 32768, 65534, 65535):
                    yield state, count, bound


def compare():
    from unicorn.arm_const import (
        UC_ARM_REG_LR,
        UC_ARM_REG_PC,
        UC_ARM_REG_R0,
        UC_ARM_REG_SP,
    )

    from .original import machine
    from .verify_subject import image

    inputs = list(cases())
    with tempfile.TemporaryDirectory() as folder:
        output = subprocess.check_output(
            [native_probe(Path(folder))],
            input="".join(f"{s} {n} {b}\n" for s, n, b in inputs),
            text=True,
        )
    m = machine(image(), 0, 2)
    for (state, count, bound), line in zip(inputs, output.splitlines(), strict=True):
        m.mem_write(0x57ADC, struct.pack(">II", count, state))
        m.reg_write(UC_ARM_REG_SP, 0xF0000)
        m.reg_write(UC_ARM_REG_LR, 0xF1000)
        m.reg_write(UC_ARM_REG_R0, bound)
        m.emu_start(0x4AD6C, 0xF1000, count=64)
        if m.reg_read(UC_ARM_REG_PC) != 0xF1000:
            raise AssertionError("Bounded draw did not return")
        counter, after = struct.unpack(">II", m.mem_read(0x57ADC, 8))
        arm = after, counter, m.reg_read(UC_ARM_REG_R0)
        native = tuple(map(int, line.split()))
        rng = Stream(state)
        rng.draws = count
        value = rng.draw(bound)
        actual = rng.state, rng.draws % 2**32, value
        if not arm == native == actual:
            raise AssertionError((state, count, bound, arm, native, actual))
    print(json.dumps({"matched": len(inputs), "implementations": ["ARM", "C", "Python"]}))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--lean", default="lean", help="Lean executable or Elan shim")
    cli.add_argument(
        "--references", action="store_true", help="also check the local C and ARM workers"
    )
    args = cli.parse_args()
    prove(args.lean)
    if args.references:
        compare()

"""Lift verified worker operations to basic blocks and C parameters."""

import re
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from .decompile import ROOT, Composer, branch, executable
from .reconstruct import EXTRA, catalog

OUT = ROOT / "local/clean"
HERE = Path(__file__).parent
ATLAS = {int(k, 16): v for k, v in catalog().items()}
TOKEN = re.compile(r"\b(?:r\d+|ip|lr|lhs|rhs|base|saved\d+|out\d+|slot\d+|local\d+)\b")
CALLEE = re.compile(r"@([0-9a-f]+):(-?\d+)")
MEM = {f"0x{a:x}u": k for k, a in EXTRA.items()}
SYMBOL = re.compile(r"\b(?:" + "|".join(MEM) + r")\b")


@dataclass
class Block:
    ops: list = field(default_factory=list)
    test: str = ""
    edges: list = field(default_factory=list)


@dataclass
class Function:
    pc: int
    start: int
    graph: dict
    storage: int
    params: tuple = ()
    need_work: bool = False


def num(s):
    return int(s.removesuffix("u"), 0)


def decode(c, pc):
    code = {}
    for a in sorted(c.parts[pc]):
        s = c.translate(pc, a).replace("HOME_KEY", "LOCAL_KEY")
        code[a] = SYMBOL.sub(lambda m: MEM[m[0]], s)
    if 0xFC14 in code:
        code[0xFC14] = "return;"
    start = pc
    offset = frame = 0
    slots = {}
    if pc != 0x31828:
        assert code[start] == "ip = sp;"
        start += 4
        while code[start].startswith("base = sp;"):
            s = code[start]
            for pos, arg in re.findall(r"store\(base \+ \((-\d+)\), r([0-3])\)", s):
                slots[offset + int(pos)] = int(arg)
            offset -= int(s.split("base - ")[-1][:-1])
            start += 4
        frame = -num(code[start].split()[-1][:-1])
        start += 4
    args = set()
    for a, s in code.items():
        if a < start:
            continue
        if s.endswith("return;"):
            code[a] = "return;"
            continue
        if s.startswith("base = fp;"):
            s = s.replace("base = fp; ", "").replace("base + (", "fp + (")
        ref = re.match(r"(\w+) = fp \+ (\d+)u;", s)
        if ref:
            arg, n = ref.groups()
            nxt = code[a + 4]
            assert nxt.startswith("base = " + arg + ";")
            code[a + 4] = re.sub(
                r"base \+ \((\d+)\)",
                lambda m, n=n: f"fp + {int(n) + int(m[1])}u",
                nxt.split("; ", 1)[1],
            )
            code[a] = ""
            continue

        def param(m):
            pos = frame + (1 if m[1] == "+" else -1) * int(m[2])
            i = 4 + pos // 4 if pos >= 0 else slots[pos]
            args.add(i)
            return f"saved{i}"

        s = re.sub(r"fp \+ \((\d+)\)", r"fp + \1u", s)
        s = re.sub(r"fp ([-+]) (\d+)u", param, s)
        s = re.sub(r"load\((saved\d+)\)", r"\1", s)
        code[a] = re.sub(r"store\((saved\d+), (\w+)\)", r"\1 = \2", s)
    depths = {start: offset}
    pending = [start]
    rows = {}
    while pending:
        a = pending.pop()
        depth = depths[a]
        s = code[a]
        node = Block(edges=[a + 4])
        rows[a] = node
        b = re.fullmatch(r"(?:if \((.*)\) )?goto L_(\w+);", s)
        if a == 0x19B88:
            # This load reuses a word just pushed as an outgoing argument.
            node.ops = [("r1", f"out{-depth}")]
        elif a == 0x252A8:
            # The first capture leaves a nonzero material-table address as
            # the upper bound. The optional draw preserves it.
            node.ops = [("r0", "0x68310u")]
        elif a in (0x143C0, 0x1F104):
            node.ops = [("r0" if a == 0x143C0 else "r1", f"load(WORK({depth}))")]
            depth += 16 if a == 0x143C0 else 4
        elif s in ("return;", "fail(2);", "fail(3);"):
            if s != "return;":
                node.ops.append(("", s[:-1]))
            node.test = "r0"
            node.edges = []
        elif b:
            node.edges = [int(b[2], 16)]
            if b[1]:
                node.test = b[1]
                node.edges.append(a + 4)
        elif s.startswith("switch"):
            node.test = s.split("(")[1].split(")")[0]
            node.edges = c.cases(a) + [a + 4]
        elif s.startswith("lr = ") and ("();" in s or "/*" in s) or a == 0x21EB0:
            if "divide_signed" in s:
                node.ops.extend(
                    [
                        ("base", "r0"),
                        ("r0", "quotient(r1, base)"),
                        ("r1", "remainder_of(r1, base)"),
                    ]
                )
            elif "/*" not in s:
                target = 0x233E4 if a == 0x21EB0 else branch(a, c.word(a))
                if a == 0x21EB0:
                    node.ops.append(("", "check_callback(load(r1 + 12))"))
                node.ops.append(("r0", f"@{target:x}:{depth}"))
                for k in ["r1", "r2", "r3", "ip", "lr", "lhs", "rhs"]:
                    node.ops.append((k, "UNDEFINED"))
                if (
                    target == 0xF54C
                    or pc == 0xF54C
                    and target in (0x1BBC0, 0x45644, 0x492EC)
                ):
                    node.test = "r0"
                    node.edges = []
        elif s.startswith("base = sp; sp = sp +"):
            node.ops.append((s.split("; ")[-1].split()[0], f"out{-depth}"))
            depth += 4
        elif s.startswith("base = sp;"):
            for pos, arg in re.findall(r"store\(base \+ \((-\d+)\), (\w+)\)", s):
                node.ops.append((f"out{-depth - int(pos)}", arg))
            depth -= int(s.split("base - ")[-1][:-1])
        elif s.startswith("sp = sp "):
            depth += num(s.split(";")[0].split()[-1]) * (1 if s[8] == "+" else -1)
            if "store(" in s:
                node.ops.append((f"out{-depth}", s.split("store(sp, ")[1][:-2]))
        elif s.startswith("if ((int32_t)lhs"):
            extra = s.split("{ lhs = ")[1].split(";")[0]
            node.ops = [
                ("lhs", f"((int32_t)lhs <= (int32_t)rhs ? {extra} : lhs)"),
                ("rhs", "0"),
            ]
        else:
            assert "fp" not in s, (hex(a), s)
            for op in s.strip("{} ").split(";"):
                op = op.strip()
                if not op:
                    continue
                k, v = op.split(" = ", 1) if " = " in op else ("", op)
                assert k != "sp", (hex(a), s)
                v = re.sub(r"\bsp\b", f"WORK({depth})", v)
                node.ops.append((k, v))
        for t in node.edges:
            if t not in depths:
                depths[t] = depth
                pending.append(t)
            elif depths[t] != depth:
                assert code[t] == "return;", (hex(a), hex(t), depth, depths[t])
    # Match a sign-extension pair only when the second instruction
    # cannot also be reached independently.
    from collections import Counter

    incoming = Counter(t for b in rows.values() for t in b.edges)
    for a, b in rows.items():
        if len(b.ops) != 1 or b.edges != [a + 4] or incoming[a + 4] != 1:
            continue
        k, v = b.ops[0]
        if v == f"({k} << 24)" and rows[a + 4].ops == [
            (k, f"((u32)((int32_t){k} >> 24))")
        ]:
            b.ops = []
            rows[a + 4].ops = [(k, f"signed_byte({k})")]
    storage = max(-d for d in depths.values())

    def adjust(m):
        diff = storage + int(m[1]) + (num(m[2]) if m[2] else 0)
        return f"(work + {diff})" if diff else "work"

    for node in rows.values():
        node.ops = [
            (k, re.sub(r"WORK\((-?\d+)\)(?: \+ (\w+u)\b)?", adjust, v))
            for k, v in node.ops
        ]
    # The carried minor-key vote can be inherited through intermediate
    # calls. Give it its own parameter distinct from stack argument six.
    if pc != 0x31828:
        rows[start].ops = (
            [(f"r{i}", "0u") for i in range(4, 10) if i != 6]
            + [("r6", "r16")]
            + rows[start].ops
        )
    rows[start].ops = [(f"saved{i}", f"r{i}") for i in sorted(args)] + rows[start].ops
    return Function(pc, start, rows, storage)


def actual(i, depth):
    if i == 16:
        return "r6"
    return f"r{i}" if i < 4 else f"out{-depth - 4 * (i - 4)}"


def inputs(expr, funcs):
    call = CALLEE.fullmatch(expr)
    if call:
        return {actual(i, int(call[2])) for i in funcs[int(call[1], 16)].params}
    return set(TOKEN.findall(expr))


def liveness(f, funcs, trim=False, all_ops=False):
    graph = f.graph
    need = {k: set() for k in graph}
    pred = defaultdict(set)
    uses = {}
    for a, node in graph.items():
        for t in node.edges:
            pred[t].add(a)
        uses[a] = [
            (k, inputs(v, funcs), all_ops or not k or v.startswith("@"))
            for k, v in node.ops
        ]
    todo = sorted(graph)
    while todo:
        a = todo.pop()
        node = graph[a]
        live = set(TOKEN.findall(node.test))
        for t in node.edges:
            live.update(need[t])
        for k, refs, effect in reversed(uses[a]):
            if effect or k in live:
                live.discard(k)
                live.update(refs)
        if need[a] != live:
            need[a] = live
            todo.extend(pred[a])
    if trim:
        for a, node in graph.items():
            live = set(TOKEN.findall(node.test))
            for t in node.edges:
                live.update(need[t])
            keep = []
            for (k, v), (_, refs, effect) in reversed(list(zip(node.ops, uses[a]))):
                if effect or k in live:
                    keep.append((k if k in live else "", v))
                    live.discard(k)
                    live.update(refs)
            node.ops = keep[::-1]
    return need


def promote(f, fs):
    """Use C locals for word slots if every access is known and definite.
    Keep byte arrays, escaped addresses and reused scratch as memory."""
    if f.pc in (0x27F24, 0x293E0, 0x4DC54, 0x4AD6C):
        return
    updates = {}
    for a, node in f.graph.items():
        ops = []
        for k, v in node.ops:
            if "work" in v:
                store = re.fullmatch(r"store\((?:\(work \+ (\d+)\)|work), (.*)\)", v)
                if store:
                    k = "local" + (store[1] or "0")
                    v = store[2]
                v = re.sub(
                    r"load\((?:\(work \+ (\d+)\)|work)\)",
                    lambda m: "local" + (m[1] or "0"),
                    v,
                )
                if "work" in v:
                    return
            ops.append((k, v))
        updates[a] = Block(ops, node.test, node.edges)
    trial = Function(f.pc, f.start, updates, f.storage)
    live = liveness(trial, fs)[trial.start]
    if any(k.startswith("local") for k in live):
        return
    f.graph = updates


def lift():
    data = executable(Path((ROOT / "local/disc-path").read_text().strip()))
    c = Composer(data)
    fs = {pc: decode(c, pc) for pc in sorted(c.parts)}
    for _ in range(len(fs)):
        changed = False
        for f in reversed(list(fs.values())):
            need = liveness(f, fs)[f.start]
            ps = tuple(sorted(int(x[1:]) for x in need if re.fullmatch(r"r\d+", x)))
            if ps != f.params:
                f.params = ps
                changed = True

        if not changed:
            break
    for f in fs.values():
        promote(f, fs)
        f.need_work = f.pc == 0x4AD6C or (
            f.pc != 0x375A8
            and any("work" in v for b in f.graph.values() for k, v in b.ops)
        )
    for _ in range(len(fs)):
        updated = False
        for f in fs.values():
            if not f.need_work and any(
                fs[t].need_work for t in c.calls[f.pc] if t in fs
            ):
                f.need_work = True
                updated = True
        if not updated:
            break
    for f in fs.values():
        ns = liveness(f, fs, True)[f.start]
        assert ns == {f"r{i}" for i in f.params}, (hex(f.pc), ns)
        for a, b in f.graph.items():
            for k, v in b.ops:
                assert "UNDEFINED" not in v, (hex(f.pc), hex(a), k)
    return fs


if __name__ == "__main__":
    fs = lift()
    for pc, f in fs.items():
        print(f"{pc:05x}", f.storage, "args", *f.params)

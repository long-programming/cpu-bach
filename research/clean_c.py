"""Emit standalone C with value parameters and structured control flow."""

import json
import re
import textwrap
from collections import Counter, defaultdict

from . import clean_ir as ir
from .clean_flow import combine, indent, simplify, structure
from .clean_ir import ATLAS, CALLEE, HERE, OUT, TOKEN
from .decompile import GLOBALS
from .native import LOCAL

NAME = {k: v["name"] for k, v in ATLAS.items()}
V = re.compile(r"\bV\d+\b")
ARG = {}
for row in (HERE / "clean_parameters.txt").read_text().splitlines():
    address, *names = row.split()
    ARG[int(address, 16)] = {int(k): v for k, v in (term.split("=") for term in names)}


def parameter(pc, i):
    return ARG[pc][i]


def proto(f):
    args = (["work"] if f.need_work else []) + [parameter(f.pc, i) for i in f.params]
    return (
        ("u32 " if f.pc == 0x4C9B8 else "static u32 ")
        + NAME[f.pc]
        + "("
        + (", ".join("u32 " + x for x in args) or "void")
        + ")"
    )


def explicit(f, fs):
    for node in f.graph.values():
        ops = []
        for k, v in node.ops:
            call = CALLEE.fullmatch(v)
            if call:
                pc = int(call[1], 16)
                target = fs[pc]
                depth = int(call[2])
                args = [ir.actual(i, depth) for i in target.params]
                if target.need_work:
                    shift = f.storage + depth - target.storage
                    args.insert(
                        0,
                        "work"
                        if not shift
                        else f"work {'+' if shift > 0 else '-'} {abs(shift)}",
                    )
                v = NAME[pc] + "(" + ", ".join(args) + ")"
            ops.append((k, v))
        node.ops = ops


def webs(f, g, e, fs):
    """Unify definitions only at shared live uses. Separate reuse of a temporary
    across unrelated calculations becomes independent C variables."""
    parent = {}

    def new():
        sym = "V" + str(len(parent))
        parent[sym] = sym
        return sym

    def root(v):
        while parent[v] != v:
            parent[v] = parent[parent[v]]
            v = parent[v]
        return v

    def join(a, b):
        a, b = root(a), root(b)
        if a != b:
            parent[b] = a

    f.graph = g
    f.start = e
    live = ir.liveness(f, fs, all_ops=True)
    entry = {a: {k: new() for k in sorted(live[a])} for a in sorted(g)}
    for a in sorted(g):
        node = g[a]
        current = entry[a].copy()

        def resolve(m, current=current):
            return current[m[0]]

        ops = []
        for k, v in node.ops:
            val = TOKEN.sub(resolve, v)
            if k:
                current[k] = new()
            ops.append((current[k] if k else "", val))
        node.ops = ops
        node.test = TOKEN.sub(resolve, node.test)
        for t in node.edges:
            for k, v in entry[t].items():
                join(current[k], v)
    names = {root(entry[e][f"r{i}"]): parameter(f.pc, i) for i in f.params}
    for node in g.values():
        node.ops = [
            (root(k) if k else "", V.sub(lambda m: root(m[0]), v)) for k, v in node.ops
        ]
        node.test = V.sub(lambda m: root(m[0]), node.test)
    return names


def atom(v):
    if re.match(r"\w+\(", v):
        depth = 0
        for i, c in enumerate(v):
            if c == "(":
                depth += 1
            if c == ")":
                depth -= 1
                if not depth and i == len(v) - 1:
                    return v
                if not depth:
                    break
    return v if re.fullmatch(r"~?\w+", v) else "(" + v + ")"


def fold(g, names):
    # Inlining never moves a read across a store or a call.
    for _ in range(12):
        defs = Counter(names.keys())
        uses = Counter()
        for b in g.values():
            for k, v in b.ops:
                if k:
                    defs[k] += 1
                uses.update(V.findall(v))
            uses.update(V.findall(b.test))
        alias = {}
        for b in g.values():
            for k, v in b.ops:
                if (
                    defs[k] == 1
                    and re.fullmatch(r"~?\w+", v)
                    and (not V.fullmatch(v) or defs[v] == 1)
                ):
                    alias[k] = v

        def replace(m, alias=alias):
            x = m[0]
            while x in alias:
                x = alias[x]
            return x

        if alias:
            uses = Counter()
            for b in g.values():
                for k, v in b.ops:
                    if k not in alias:
                        uses.update(V.findall(V.sub(replace, v)))
                uses.update(V.findall(V.sub(replace, b.test)))
        changed = bool(alias)
        for b in g.values():
            ops = [(k, V.sub(replace, v)) for k, v in b.ops if k not in alias]
            ops.append(("", V.sub(replace, b.test)))
            last = {}
            consumed = set()
            for i, (k, v) in enumerate(ops):
                for var in V.findall(v):
                    if var not in last or defs[var] != 1 or uses[var] != 1:
                        continue
                    j = last[var]
                    val = ops[j][1]
                    if len(val) + len(v) > 125:
                        continue
                    refs = set(V.findall(val))
                    if any(ops[n][0] in refs for n in range(j + 1, i)):
                        continue
                    if "(" in val and any(
                        n not in consumed and (CALL.search(ops[n][1]) or not ops[n][0])
                        for n in range(j + 1, i)
                    ):
                        continue
                    if CALL.search(val) and any(
                        n not in consumed for n in range(j + 1, i)
                    ):
                        continue
                    if CALL.search(val) and (
                        i == len(ops) - 1 and b.edges or "(" in v or "?" in v
                    ):
                        continue
                    v = re.sub(r"\b" + var + r"\b", val if v == var else atom(val), v)
                    consumed.add(j)
                    changed = True
                ops[i] = (k, v)
                if k:
                    last[k] = i
            b.test = ops.pop()[1]
            b.ops = [op for j, op in enumerate(ops) if j not in consumed]
        if not changed:
            break


EFFECT = set(NAME.values())
CALL = re.compile(r"\b(?:" + "|".join(sorted(EFFECT)) + r")\(")

ADDRESSES = {
    f"0x{a:x}u + {i}u": ("LOCAL_KEY" if addr == 0x52470 else k)
    for k, addr in [(v, k) for k, v in GLOBALS.items()] + list(ir.EXTRA.items())
    for a in (0x52DF8, 0x57AD4)
    if 0 < (i := addr - a) < 256
}


def readable(s):
    s = re.sub(r"\b([A-Z_]+|0x[\da-f]+u|\w+) \+ 0u(?=[,)])", r"\1", s)
    s = re.sub(r"\(int32_t\)(\d+)u\b", r"\1", s)
    s = re.sub(r"\(\(\((\w+) \+ \(\1 << 2\)\) \+ \(\1 << 3\)\) << 2\)", r"52u * \1", s)

    s = re.sub(r"\b(load|store)\(\((\w+ \+ \w+)\)(?=[,)])", r"\1(\2", s)

    s = re.sub(r"\(\(\((\w+) \+ \(\1 << 1\)\) \+ \(\1 << 4\)\) << 2\)", r"76u * \1", s)
    s = s.replace("0x52fa0u", "ROUTE_GOALS").replace("0x68310u", "MATERIAL_WEIGHTS")
    for src, dst in ADDRESSES.items():
        s = s.replace(src, dst)

    s = re.sub(r"\(\(work \+ (\d+)\)\)", r"(work + \1)", s)
    s = re.sub(
        r"\(\((\w+) << 7\) - \(\1 \+ \(\1 << 4\)\)\) \+ \(\1 << 2\)", r"115u * \1", s
    )
    s = re.sub(r"\(\(115u \* (\w+)\) << 4\)", r"1840u * \1", s)
    return s


def infer_uses(g, fs, hints):
    """Prefer the name of a known field or a matching formal parameter."""
    by_name = {NAME[a]: f for a, f in fs.items()}
    for b in g.values():
        for k, v in b.ops:
            field = re.match(r"load8?\(\(?([A-Z_]+)\b", v)
            if field:
                fields = {
                    "ROUTE": "routeKey",
                    "KEYS": "key",
                    "CHORDS": "chord",
                    "PITCH_GRID": "pitch",
                    "REGISTERS": "registerTarget",
                    "MARKS": "mark",
                    "RHYTHM_MASKS": "rhythmMask",
                    "PITCH_CLASSES": "pitchClass",
                    "SECTIONS": "sectionField",
                    "INSTRUCTIONS": "instruction",
                }
                hints[k].append(fields.get(field[1], field[1].lower()))
            if "load(0x52fa0u +" in v:
                hints[k].append("goal")
            call = CALL.match(v)
            if not call:
                continue
            func = by_name[call[0][:-1]]
            args = v[call.end() : -1]
            start = depth = 0
            words = []
            for i, c in enumerate(args + ","):
                if c == "(":
                    depth += 1
                elif c == ")":
                    depth -= 1
                elif c == "," and not depth:
                    words.append(args[start:i].strip())
                    start = i + 1
            for word, i in zip(words[int(func.need_work) :], func.params):
                arg = parameter(func.pc, i)
                if V.fullmatch(word) and arg not in (
                    "value",
                    "initialValue",
                    "unused",
                    "initialVote",
                ):
                    hints[word].append(arg)
            if k:
                suffix = NAME[func.pc].split("_")[-1]
                hints[k].append(suffix + "Result")


def variable_names(g, names, fs):
    used = set(names.values())
    hints = defaultdict(list)
    for a, b in sorted(g.items()):
        for k, v in b.ops:
            if not k:
                continue
            match = re.fullmatch(r"load\(([A-Z_]+)\)", v)
            if match:
                hints[k].append(match[1].lower())
            if v.startswith("load8(") and not re.search("[A-Z_]{2}", v):
                hints[k].append("cell")
            if v.startswith("draw_bounded_random("):
                hints[k].append("draw")
            if v.startswith("classify_chord_tone("):
                hints[k].append("role")
            if v.startswith("move_by_scale_steps("):
                hints[k].append("pitch")
            if v.startswith(("load((work", "load(work")):
                hints[k].append("saved")
            if v.startswith(k + " + 1u"):
                hints[k].append("index")
            if v.startswith(k + " - 1u"):
                hints[k].append("remaining")
            if v.startswith(("PITCH_GRID", "KEYS", "CHORDS", "REGISTERS")):
                hints[k].append("address")
            if v in names:
                hints[k].append(names[v] + "Copy")
            if v.startswith("quotient("):
                hints[k].append("ratio")
            if v.startswith("remainder_of("):
                hints[k].append("residue")
    infer_uses(g, fs, hints)
    decl = []
    for a, b in sorted(g.items()):
        for k, v in b.ops:
            if not k or k in names:
                continue
            base = (hints[k] or ["value"])[0]
            candidate = base
            i = 1
            while candidate in used:
                i += 1
                candidate = base + str(i)
            names[k] = candidate
            used.add(candidate)
            decl.append(candidate)
    return decl


def layout(body, decl, flags):
    # Collapse else-if ladders. An else scope must contain just a single if.
    changed = True
    while changed:
        changed = False
        for n in range(len(body) - 3, -1, -1):
            if body[n].strip() != "} else {" or not body[n + 1].lstrip().startswith(
                "if ("
            ):
                continue
            pad = body[n][:-8]
            end = n + 2
            while (
                end < len(body)
                and body[end].startswith(pad + "        ")
                or (end < len(body) and body[end].startswith(pad + "    } else"))
            ):
                end += 1
            if body[end : end + 2] != [pad + "    }", pad + "}"]:
                continue
            body[n : end + 2] = [pad + "} else " + body[n + 1].lstrip()] + [
                x[4:] for x in body[n + 2 : end + 1]
            ]
            changed = True
            break
    # Declare temporaries at first assignment if that block owns every use.
    indices = defaultdict(list)
    for i, line in enumerate(body):
        for w in set(re.findall(r"\b\w+\b", line)):
            indices[w].append(i)
    outer = []
    for name in decl + flags:
        if not indices[name]:
            continue
        a, z = indices[name][0], indices[name][-1]
        line = body[a].lstrip()
        depth = len(body[a]) - len(line)
        if line.startswith(name + " = ") and all(
            len(x) - len(x.lstrip()) >= depth for x in body[a : z + 1]
        ):
            body[a] = " " * depth + ("unsigned " if name in flags else "u32 ") + line
        else:
            outer.append(name)
    declarations = [
        "u32 " + ", ".join(outer[i : i + 6]) + ";" for i in range(0, len(outer), 6)
    ]
    body = [
        re.sub(
            r"^(\s*)(\w+) = \2 ([+-]) 1u;$", lambda m: m[1] + m[2] + m[3] * 2 + ";", s
        )
        for s in body
    ]
    return declarations + ([""] if outer else []) + body


def routine(f, fs):
    f.graph, f.start = simplify(f.graph, f.start)
    ir.liveness(f, fs, trim=True)
    explicit(f, fs)
    g, e = simplify(f.graph, f.start)
    names = webs(f, g, e, fs)
    fold(g, names)
    decl = variable_names(g, names, fs)

    def render(v):
        return readable(V.sub(lambda m: names[m[0]], v))

    for b in g.values():
        b.ops = [(names[k] + " = " if k else "") + render(v) + ";" for k, v in b.ops]
        b.test = render(b.test)
        if not b.edges:
            b.ops.append("return " + b.test + ";")
        # The subject-entry draw is overwritten by zero, and a material
        # table address tested as a flag is nonzero on the supported image.
        if b.test in (
            "0u == 0u",
            "0u != 0u",
            "MATERIAL_WEIGHTS == 0u",
            "MATERIAL_WEIGHTS != 0u",
        ):
            truth = b.test in ("0u == 0u", "MATERIAL_WEIGHTS != 0u")
            b.edges = [b.edges[0 if truth else 1]]
            b.test = ""
    combine(g, e)
    flags = []
    body = structure(g, e, flags)
    if flags and body[-1] == "}":
        body.append("fail(14);")

    if f.pc == 0x4AD6C:
        body = [
            "/* A failed voice window can reuse these five scratch words. */",
            "store(work - 16, work + 28);",
            "store(work - 12, work);",
            "store(work - 8, 0x4ad94u);",
            "store(work - 4, 0x4adfcu);",
            "store(work, bound);",
        ] + body
    result = layout(body, decl, flags)
    if f.pc == 0xD04:
        aliases = {
            "value": "regionCount",
            "value2": "routeIndex",
            "index": "region",
            "index2": "repetition",
        }
        result = [
            re.sub(r"\b(value2?|index2?)\b", lambda m: aliases[m[0]], s) for s in result
        ]
    return result


MAIN = """
int main(int argc, char **argv) {
    if (argc != 4) return 10;
    unsigned long seed = strtoul(argv[1], NULL, 10);
    unsigned long selection = strtoul(argv[2], NULL, 10);
    long home = strtol(argv[3], NULL, 10);
    if (seed > 65535 || selection >= 16 || home < -1 || home > 43) return 11;
    FILE *tables = fopen("tables.dat", "rb");
    if (!tables || fread(mem + 0x522f8, 1, 0x9ec4, tables) != 0x9ec4) return 12;
    fclose(tables);
    store(PLAYER_POSITION, ~0u);
    store(RANDOM_STATE, seed);
    store(GROUP, 10);
    store(PIECE_SEED_SET, 1);
    initialize_composer(0);
    u32 initial = reset_composition_state();
    select_form_settings(0xf0000, initial, selection, ~0u);
    u32 type = load(FORM_TYPE);
    store(RANDOM_STATE, seed);
    dispatch_piece_composition(0xf0000 - 40, (u32)home, selection);
    store(FORM_TYPE, type);
    return fwrite(mem + 0x52000, 1, 0x21000, stdout) == 0x21000 ? 0 : 13;
}
"""


def build():
    fs = ir.lift()
    OUT.mkdir(exist_ok=True, mode=0o700)
    code = [(HERE / "clean_runtime.h").read_text()]
    assert set(fs) == set(ARG) == set(NAME)
    assert all(set(f.params) == set(ARG[f.pc]) for f in fs.values())
    defines = [(k if k != "HOME_KEY" else "LOCAL_KEY", a) for a, k in GLOBALS.items()]
    code.extend(
        f"#define {name} 0x{a:x}u" for name, a in defines + list(ir.EXTRA.items())
    )
    code.append("#define MATERIAL_WEIGHTS 0x68310u")
    code.append("#define ROUTE_GOALS 0x52fa0u")
    code.append("#define DEGREE_TABLE 0x524d4u")
    code.append("")
    code.extend(proto(f) + ";" for f in fs.values())
    data = {}
    for f in fs.values():
        desc = ATLAS[f.pc]["description"]
        code.append(
            "\n/* " + f"{f.pc:05x}  " + "\n   ".join(textwrap.wrap(desc, 84)) + " */"
        )
        if f.pc == 0x375A8:
            minor = (HERE / "clean_minor.h").read_text()
            assert proto(f) + " {" in minor
            code.append(minor.rstrip())
        else:
            code.append(proto(f) + " {")
            body = routine(f, fs)
            code.extend(indent(body))
            code.append("}")
        data[f"{f.pc:05x}"] = {
            "name": NAME[f.pc],
            "params": f.params,
            "scratch": f.storage if f.need_work else None,
        }
    code.append(MAIN)
    (OUT / "composer.c").write_text("\n".join(line.rstrip() for line in code))
    (OUT / "functions.json").write_text(json.dumps(data, indent=2))
    (OUT / "tables.dat").write_bytes((LOCAL / "tables.dat").read_bytes())


if __name__ == "__main__":
    build()

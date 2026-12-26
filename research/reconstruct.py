"""Build the private, annotated C edition from the local verified translation."""

import json
import re
import subprocess
import textwrap
from collections import Counter
from pathlib import Path

from . import source_reader
from .native import LOCAL

HERE = Path(__file__).parent
DEST = LOCAL.parent / "reconstruction"
EXTRA = {
    "HOME_KEY": 0x52E10,
    "GROUP": 0x524B0,
    "HARMONY_MASKS": 0x67F10,
    "ROUTE": 0x52F18,
    "PHASE_WEIGHTS": 0x57760,
    "ENTRY_FLAGS": 0x64418,
    "PITCH_CLASSES": 0x6518C,
    "SAVED_WEIGHTS": 0x68BB0,
    "RANKED_LINES": 0x6925C,
    "DANCE_SELECTOR": 0x57AD0,
    "PLAYER_POSITION": 0x57314,
    "PLAYER_PENDING": 0x572F0,
    "PATH_OFFSET": 0x53278,
    "PATH_KEYS": 0x5327C,
    "INSTRUCTIONS": 0x689B0,
    "INSTRUCTION_COUNT": 0x5414C,
    "CURRENT_KEY": 0x54550,
    "RANKING_ENABLED": 0x54574,
    "BEST_PHASE": 0x54684,
    "COMPLETED_PATH": 0x546A8,
    "PIECE_SEED_SET": 0x52E38,
}
START = re.compile(r"^static void (\w+_([0-9a-f]{5}))\(void\) \{$", re.MULTILINE)
BRANCH = re.compile(r"if \((.+)\) goto (L_\w+);")
TARGET = re.compile(r"goto (L_\w+);")
REG = r"(?:r\d+|ip|lr|fp|sp)"
ASSIGN = re.compile(rf"({REG}) = ([^;]+);")
NEGATE = {"==": "!=", "!=": "==", ">=": "<", "<=": ">", ">": "<=", "<": ">="}


def catalog():
    out = {}
    for path in sorted(HERE.glob("atlas_*.tsv")):
        for line in path.read_text().splitlines():
            address, name, detail, level = line.split("\t")
            if (
                not re.fullmatch("[a-f0-9]{5}", address)
                or address in out
                or not re.fullmatch("[a-z][a-z0-9_]*", name)
                or len(detail) < 45
                or level not in ("high", "medium", "low")
                or "*/" in detail
            ):
                raise ValueError(line)
            out[address] = {"name": name, "description": detail, "confidence": level}
    if len(out) != 167 or len({r["name"] for r in out.values()}) != 167:
        raise ValueError("Expected 167 distinct functions")
    return dict(sorted(out.items()))


def invert(test):
    for op, inverse in NEGATE.items():
        if f" {op} " in test:
            return test.replace(f" {op} ", f" {inverse} ", 1)
    return f"!({test})"


def structure(lines):
    """Recover natural loops and single-exit forward guards, preserving side entries."""
    labels = {s[:-1]: i for i, s in enumerate(lines) if s.endswith(":")}
    refs = Counter(t for row in lines for t in TARGET.findall(row))
    loops = {}
    for i, row in enumerate(lines):
        test = BRANCH.fullmatch(row)
        if not test or i + 1 >= len(lines):
            continue
        skip = TARGET.fullmatch(lines[i + 1])
        if not skip:
            continue
        body, end = labels[test[2]], labels[skip[1]]
        if not (i + 2 < body < end and body + 1 < end):
            continue
        back = TARGET.fullmatch(lines[body - 1])
        if not back:
            continue
        head = labels[back[1]]
        if (
            head >= i
            or i - head > 10
            or lines[end - 1] != "goto " + lines[i + 2][:-1] + ";"
        ):
            continue
        if not lines[i + 2].endswith(":") or any(
            "goto " in x or x.endswith(":") for x in lines[head + 1 : i]
        ):
            continue
        loops[head] = (i, body, end, test[1])

    def walk(lo, hi, depth):
        pad = "    " * depth
        while lo < hi:
            s = lines[lo]
            if lo in loops and loops[lo][2] <= hi:
                i, body, end, test = loops[lo]
                yield pad + s
                step = lines[i + 2][:-1]
                if (
                    i == lo + 1
                    and body == i + 5
                    and refs[step] == 1
                    and ASSIGN.fullmatch(lines[i + 3])
                ):
                    yield pad + f"for (; {test}; {lines[i + 3][:-1]}) {{"
                    yield from walk(body, end - 1, depth + 1)
                else:
                    yield pad + "for (;;) {"
                    yield from walk(lo + 1, i, depth + 1)
                    yield pad + "    if (" + invert(test) + ") break;"
                    yield from walk(body, end - 1, depth + 1)
                    yield from walk(i + 2, body - 1, depth + 1)
                yield pad + "}"
                lo = end
                continue
            cond = BRANCH.fullmatch(s)
            if cond and lo + 1 < labels[cond[2]] <= min(hi, lo + 100) and depth < 9:
                end = labels[cond[2]]
                jump = TARGET.fullmatch(lines[end - 1])
                alt = labels[jump[1]] if jump else 0
                has_else = end + 1 < alt <= hi and alt - end <= 80
                yield pad + "if (" + invert(cond[1]) + ") {"
                yield from walk(lo + 1, end - int(has_else), depth + 1)
                if has_else:
                    yield pad + "} else {"
                    yield from walk(end, alt, depth + 1)
                yield pad + "}"
                lo = alt if has_else else end
                continue
            if (
                s.startswith("goto ")
                and lo + 1 < len(lines)
                and lines[lo + 1] == s[5:-1] + ":"
                and lo + 1 < hi
            ):
                lo += 1
                continue
            yield pad + s
            lo += 1

    result = list(walk(0, len(lines), 1))
    needed = {t for s in result for t in TARGET.findall(s)}
    return [
        s if not s.strip().endswith(":") else s + " ;"
        for s in result
        if not s.strip().endswith(":") or s.strip()[:-1] in needed
    ]


def simplify(lines):
    """Fold single-use register chains and compare/branch pairs within a block."""
    out = []
    for row in lines:
        row = re.sub(r"\b(r\d+|ip|fp|sp|lr) \+ 0u\b", r"\1", row)
        a = ASSIGN.fullmatch(row)
        prev = ASSIGN.fullmatch(out[-1]) if out else None
        if a and prev and a[1] == prev[1] and len(prev[2]) + len(a[2]) < 92:
            reg = re.compile(r"\b" + a[1] + r"\b")
            if len(reg.findall(a[2])) == 1:
                expr = prev[2]
                if not re.fullmatch(r"\w+|load8?\([^()]*\)", expr):
                    expr = "(" + expr + ")"
                row = f"{a[1]} = " + reg.sub(expr, a[2]) + ";"
                out.pop()
        if out and BRANCH.fullmatch(row):
            cmp = re.fullmatch(r"lhs = (\w+); rhs = (\w+);", out[-1])
            if cmp:
                # Some compare results are read by two consecutive branches.
                # Keep a separate copy if the flags outlive the first branch.
                row = row.replace("lhs", cmp[1]).replace("rhs", cmp[2])
        out.append(row)
    return out


def remove_dead_comparisons(lines):
    # An assignment to flags is dead when neither successor can read them
    # before they are redefined. Preserve conditional flag updates.
    labels = {x[:-1]: i for i, x in enumerate(lines) if x.endswith(":")}
    live = set()
    changed = True
    while changed:
        changed = False
        for i in reversed(range(len(lines))):
            s = lines[i]
            if i in live or s.startswith("lhs = "):
                continue
            fall = not (TARGET.fullmatch(s) or s == "return;")
            if (
                "lhs" in s
                or "rhs" in s
                or (fall and i + 1 in live)
                or any(labels[t] in live for t in TARGET.findall(s))
            ):
                live.add(i)
                changed = True
    return [
        s for i, s in enumerate(lines) if not s.startswith("lhs = ") or i + 1 in live
    ]


def build():
    atlas = catalog()
    graph = json.loads((LOCAL / "calls.json").read_text())
    if [k[-5:] for k in graph] != list(atlas):
        raise ValueError("Translated graph and catalog disagree")
    keys = {a: row["name"] + "_" + a for a, row in atlas.items()}
    names = {k: keys[k[-5:]] for k in graph}
    word = re.compile(r"\b(?:" + "|".join(names) + r")\b")
    source = word.sub(lambda m: names[m[0]], (LOCAL / "composer.c").read_text())
    source = source.replace("HOME_KEY", "LOCAL_KEY")
    source, driver = source.split("static u32 selected_type;")
    methods = list(START.finditer(source))
    if len(methods) != 167:
        raise ValueError("Wrong number of translated definitions")
    manual = (HERE / "engine_primitives.h").read_text()
    manual = re.sub(r"CALL\(([a-f0-9]{5})\)", lambda m: keys[m[1]] + "()", manual)
    recipes = dict(
        re.findall(r"static void f_(\w+)\(void\) \{\n(.*?)\n\}", manual, re.DOTALL)
    )
    if not recipes or recipes.keys() - atlas.keys():
        raise ValueError("Unknown replacement")
    header = [
        source[: methods[0].start()],
        """
/* The guest uses signed 32-bit quotients. The width must be nonzero. */
static u32 units_in(int32_t ticks) {
    int32_t width = (int32_t)load(WIDTH);
    if (!width) fail(9);
    return ticks / width;
}
""",
    ]
    header.extend(f"#define {k} 0x{a:x}u" for k, a in EXTRA.items())
    symbols = {f"0x{a:x}u": k for k, a in EXTRA.items()}
    symbol = re.compile(r"\b(?:" + "|".join(symbols) + r")\b")
    frames = {}
    bodies = []
    annotated = {}
    for i, m in enumerate(methods):
        key, pc = m.groups()
        original = graph[list(graph)[i]]
        block = source[
            m.end() : methods[i + 1].start() if i + 1 < len(methods) else len(source)
        ].strip()
        assert block.endswith("}")
        row = atlas[pc]
        doc = textwrap.wrap(row["description"], width=91)
        body = [
            "static void " + key + "(void) {",
            "    /* " + "\n       ".join(doc) + " */",
        ]
        if pc in ("4ad6c", "4adf0"):
            # Some scoring paths read residual words left in inactive stack
            # slots. Preserve both nested frames and the saved return address.
            prologue = block[: block.index("fp = ip - 4u;") + len("fp = ip - 4u;")]
            epilogue = block[block.rindex("    base = fp;") :].rstrip("}\n ")
            body.append("    " + prologue)
            body.append(recipes[pc])
            body.append(epilogue)
        elif pc in recipes:
            body.append(recipes[pc])
        else:

            def frame(match):
                instructions = match[0].strip()
                instructions = re.sub(r"0x[0-9a-f]+u\);", "return_pc);", instructions)
                entering = instructions.startswith("ip = sp;")
                if instructions not in frames:
                    label = (
                        ("enter" if entering else "leave")
                        + "_frame_"
                        + str(len(frames) + 1)
                    )
                    frames[instructions] = label
                    arg = "u32 return_pc" if entering else "void"
                    header.append(
                        f"static inline void {label}({arg}) {{\n    {instructions}\n}}"
                    )
                param = re.search(r"0x[0-9a-f]+u", match[0])[0] if entering else ""
                return f"{frames[instructions]}({param});"

            block = re.sub(
                r"\Aip = sp;\n(?:    (?:base = sp|store\(base [^;]+|sp = base - \d+);\n)+    fp = ip - (?:4|20)u;",
                frame,
                block,
            )
            block = re.sub(
                r"base = fp;\n(?:    \w+ = load\(base [^;]+;\n)+(?=    return;)",
                lambda m: frame(m) + "\n",
                block,
            )
            seq = [
                symbol.sub(lambda m: symbols[m[0]], s.strip())
                for s in block[:-1].splitlines()
                if s.strip()
            ]
            body.extend(structure(remove_dead_comparisons(simplify(seq))))
        body.append("}")
        bodies.append("\n".join(body))
        annotated[key] = dict(
            **row,
            instructions=original["instructions"],
            implementation="handwritten" if pc in recipes else "translated",
            calls=[names[k] for k in original["calls"]],
        )
    DEST.mkdir(mode=0o700, parents=True, exist_ok=True)
    DEST.chmod(0o700)
    text = "\n\n".join(header + bodies + ["static u32 selected_type;" + driver])
    (DEST / "composer.c").write_text(text)
    (DEST / "tables.dat").write_bytes((LOCAL / "tables.dat").read_bytes())
    (DEST / "calls.json").write_text(
        json.dumps(annotated, indent=2, ensure_ascii=False)
    )
    source_reader.generate(DEST, annotated)
    subprocess.run(
        ["clang", "-std=c11", "-O2", "composer.c", "-o", "compose"],
        cwd=DEST,
        check=True,
    )
    print(
        len(bodies),
        "functions,",
        len(recipes),
        "handwritten,",
        text.count("for ("),
        "loops",
    )


if __name__ == "__main__":
    build()

"""Generate local low-level C for the standalone composition worker.

Input is restricted to the known US pressing. Only follow reachable branches
from setup, form selection, and composition. Never export the game image.
The generated files include recovered code and data. Keep them private.
"""

import json
from hashlib import sha256
from pathlib import Path

from .disc import DIGEST, executable

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / "local" / "composition"
ENTRIES = (0x26A54, 0x26AA8, 0x31828, 0xF54C, 0x233E4)
SKIP = {0x31C4C, 0x51738, 0x40470, 0x32238, 0x3529C, 0x51D78}
DIVIDE, SERVICE = 0x2E4, 0x31490
STUBS = SKIP | {DIVIDE, SERVICE}
NAMES = {
    0x129C0: "finalize_score",
    0x22360: "build_harmony_tables",
    0x22408: "chord_member",
    0x211A0: "transition_weight",
    0x22124: "chord_distance",
    0x243A4: "contour_grade",
    0x24660: "degree",
    0x28F0C: "window_context",
    0x2B938: "boundary_grades",
    0x2C04C: "next_harmony",
    0x36B68: "movement_key",
    0x37128: "adjust_attacks",
    0x3FFC8: "vary_pattern",
    0x4AEF4: "sign_of",
    0x4AEC8: "magnitude",
    0x4ADD8: "set_seed",
    0x4AE38: "set_second_seed",
    0x4AE50: "second_word",
    0x4ADAC: "secondary_draw",
    0x23F84: "capture_material",
    0x24284: "reset_instructions",
    0x242F8: "voice_instruction",
    0x150FC: "transform_line",
    0x26A54: "initialize",
    0x26AA8: "reset_score",
    0x31828: "choose_form",
    0xF54C: "compose",
    0xFC74: "fugue",
    0x1ADF0: "prelude",
    0x18FE4: "fantasia",
    0x492EC: "dance_suite",
    0x494F8: "dance",
    0x16E94: "chaconne",
    0x45644: "sonata",
    0x458DC: "sonatina",
    0x11DA4: "chorale",
    0x1BBC0: "concerto",
    0x1BD84: "allegro",
    0x17B54: "slow_a",
    0x1DFD8: "slow_b",
    0x1CDCC: "fast_movement",
    0x11044: "fugue_material",
    0x12D94: "section",
    0x143D0: "subject_penalty",
    0x159DC: "key_route",
    0x25908: "patterned_subject",
    0x26C7C: "renew_preferences",
    0x26CC8: "draw_preferences",
    0x26D6C: "rhythm_bank",
    0x27688: "phrase",
    0x27DE0: "entrance",
    0x27EA0: "delay_entrance",
    0x27F24: "fill_voice",
    0x293E0: "melody_search",
    0x2BD78: "terminal_grade",
    0x2C204: "vertical_intervals",
    0x209F8: "prepare_harmony",
    0x20AD0: "choose_progression",
    0x20F24: "harmony_preferences",
    0x214D4: "progression_search",
    0x225B0: "arrange_voices",
    0x233E4: "score_path",
    0x234FC: "voicing_search",
    0x36C44: "diatonic_step",
    0x36E34: "chord_role",
    0x36F94: "relative_chord",
    0x36FD8: "absolute_chord",
    0x375A8: "minor_inflection",
    0x37CCC: "save_segment",
    0x37D0C: "restore_segment",
    0x40184: "repeat_pattern",
    0x4AD6C: "draw",
    0x4ADF0: "random_word",
    0x4DC54: "melodic_steps",
}
GLOBALS = {
    0x52470: "HOME_KEY",
    0x52474: "FORM_TYPE",
    0x52478: "SPAN",
    0x5247C: "WIDTH",
    0x52480: "PERIOD",
    0x52484: "REGISTERS",
    0x524A8: "TARGET",
    0x524AC: "MINOR_MODE",
    0x526B0: "ABORT_FLAG",
    0x52E04: "SCORE_LENGTH",
    0x52E08: "SECTION_START",
    0x52E24: "METER_MASK",
    0x52E28: "SUBJECT_LENGTH",
    0x52E3C: "SECTION_COUNT",
    0x531C4: "PATH_CHORDS",
    0x5320C: "HARMONIC_PREFERENCES",
    0x541D0: "VOICING_RANKS",
    0x54554: "FAILED",
    0x54584: "PREFERENCES",
    0x5462C: "FIXED_PITCHES",
    0x54700: "UPCOMING",
    0x57ADC: "DRAW_COUNT",
    0x57AE0: "RANDOM_STATE",
    0x5C2BC: "PITCH_GRID",
    0x5FEA4: "KEYS",
    0x6010C: "CHORDS",
    0x60AA0: "RHYTHM_MASKS",
    0x630F0: "MARKS",
    0x63A84: "UNIT_GRADES",
    0x66A30: "SECTIONS",
    0x69018: "RHYTHM_BANK",
    0x69158: "MOTIONS",
    0x72264: "PATTERN",
    0x724E0: "EXPECTED_STEPS",
}


def name(a):
    return NAMES.get(a, "routine") + f"_{a:05x}"


def immediate(x):
    bits = x & 255
    n = (x >> 7) & 30
    return ((bits >> n) | (bits << (32 - n))) & 0xFFFFFFFF


def branch(a, x):
    return a + 8 + ((x & 0x7FFFFF) - (x & 0x800000)) * 4


def number(x):
    return str(x) + "u" if x < 256 else f"0x{x:x}u"


def reg(n, a):
    return [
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
        number(a + 8),
    ][n]


def operand(x, a):
    base = reg(x & 15, a)
    n = reg((x >> 8) & 15, a) if x & 16 else (x >> 7) & 31
    op = (x >> 5) & 3
    if n == 0 and not op:
        return base
    assert n and op != 3, (hex(a), hex(x))
    if isinstance(n, str):
        return f"{['shl', 'shr', 'sar'][op]}({base}, {n})"
    if op == 2:
        return f"((u32)((int32_t){base} >> {n}))"
    return f"({base} {'<<' if op == 0 else '>>'} {n})"


def label(a):
    return f"L_{a:05x}"


class Composer:
    def __init__(self, data):
        if sha256(data).hexdigest() != DIGEST:
            raise ValueError("Unknown pressing")
        self.data = data
        self.parts = {}
        self.labels = set()
        self.calls = {}
        self.literals = set()
        self.discover()

    def word(self, a):
        if not 0 <= a <= len(self.data) - 4 or a % 4:
            raise ValueError(hex(a))
        return int.from_bytes(self.data[a : a + 4], "big")

    def cases(self, a):
        test = self.word(a - 4)
        assert test & 0xFFF0F000 == 0xE3500000 and test >> 16 & 15 == self.word(a) & 15
        return [a + 8 + i * 4 for i in range(immediate(test) + 1)]

    def discover(self):
        todo = list(ENTRIES)
        while todo:
            start = todo.pop()
            if start in self.parts or start in STUBS:
                continue
            self.parts[start] = seen = set()
            self.calls[start] = calls = set()
            pending = [start]
            while pending:
                a = pending.pop()
                if a in seen:
                    continue
                seen.add(a)
                if a in (0xFC14, 0x31BF0):
                    continue
                x = self.word(a)
                if x >> 25 & 7 == 5:
                    target = branch(a, x)
                    if x & 1 << 24:
                        if target == 0xF54C and start == 0x31828:
                            continue
                        todo.append(target)
                        calls.add(target)
                    else:
                        self.labels.add(target)
                        pending.append(target)
                        if x >> 28 == 14:
                            continue
                elif x >> 25 & 7 == 4 and x & 0x108000 == 0x108000:
                    assert x >> 28 == 14
                    continue
                elif x & 0xFFFFFFF0 == 0x908FF100:
                    cases = self.cases(a)
                    self.labels.update(cases)
                    pending.extend(cases)
                elif a == 0x21EB0:
                    calls.add(0x233E4)
                pending.append(a + 4)

    def translate(self, start, a):
        if a == 0xFC14:
            return "longjmp(done, 1);"
        if a == 0x31BF0:
            return "fail(2);"
        x = self.word(a)
        kind = (x >> 25) & 7
        cond = x >> 28
        rd = (x >> 12) & 15
        rn = (x >> 16) & 15
        d, b = reg(rd, a), reg(rn, a)
        if kind == 5:
            target = branch(a, x)
            if x & 1 << 24:
                assert cond == 14
                save = f"lr = {number(a + 4)}; "
                if target == 0xF54C and start == 0x31828:
                    return save + "return;"
                if target in SKIP:
                    return save + f"/* omitted service {target:05x} */"
                if target == SERVICE:
                    return "fail(3);"
                if target == DIVIDE:
                    return save + "divide_signed();"
                return save + name(target) + "();"
            test = {
                0: "lhs == rhs",
                1: "lhs != rhs",
                5: "(int32_t)lhs >= 0",
                10: "(int32_t)lhs >= (int32_t)rhs",
                11: "(int32_t)lhs < (int32_t)rhs",
                12: "(int32_t)lhs > (int32_t)rhs",
                13: "(int32_t)lhs <= (int32_t)rhs",
                14: "",
            }[cond]
            return (f"if ({test}) " if test else "") + "goto " + label(target) + ";"
        if x & 0xFFFFFFF0 == 0x908FF100:
            cases = self.cases(a)
            return (
                "switch ("
                + reg(x & 15, a)
                + ") {\n"
                + "".join(f"    case {i}: goto {label(t)};\n" for i, t in enumerate(cases))
                + "    }"
            )
        if a == 0x21EB0:
            return "if (load(r1 + 12) != 0x233e4u) fail(4); score_path_233e4();"
        assert cond == 14 or (cond == 13 and x >> 21 & 15 == 11), hex(a)
        load = bool(x & 0x100000)
        up = bool(x & 0x800000)
        pre = bool(x & 0x1000000)
        write = bool(x & 0x200000)
        if kind == 4:
            regs = [i for i in range(16) if x >> i & 1]
            n = len(regs) * 4
            begin = (4 if pre == up else 0) - (0 if up else n)
            code = [f"base = {b};"]
            for i, k in enumerate(regs):
                addr = f"base + ({begin + 4 * i})"
                if k == 15 and load:
                    continue
                code.append(
                    f"{reg(k, a)} = load({addr});" if load else f"store({addr}, {reg(k, a)});"
                )
            if write:
                code.append(f"{b} = base {'+' if up else '-'} {n};")
            if load and 15 in regs:
                code.append("return;")
            return " ".join(code)
        if kind in (2, 3):
            byte = bool(x & 0x400000)
            assert rd != 15
            if rn == 15:
                assert load and not write and kind == 2 and pre and not byte
                lit = a + 8 + (1 if up else -1) * (x & 4095)
                self.literals.add(lit)
                value = self.word(lit)
                return f"{d} = {GLOBALS.get(value, number(value))};"
            offset = operand(x, a) if kind == 3 else number(x & 4095)
            addr = f"{b} {'+' if up else '-'} {offset}"
            code = ""
            if write or not pre:
                assert rd != rn
                if pre:
                    code = f"{b} = {addr}; "
                    addr = b
                else:
                    code = f"base = {b}; {b} = {addr}; "
                    addr = "base"
            suffix = "8" if byte else ""
            return code + (
                f"{d} = load{suffix}({addr});" if load else f"store{suffix}({addr}, {d});"
            )
        assert kind in (0, 1), hex(a)
        op = x >> 21 & 15
        if x & 0xFC000F0 == 0x90:
            product = f"{reg(x & 15, a)} * {reg(x >> 8 & 15, a)}"
            value = product + (f" + {d}" if write else "")
            d = b
        else:
            arg = number(immediate(x)) if kind else operand(x, a)
            if op in (8, 10, 11):
                if op == 8:
                    return f"lhs = {b} & {arg}; rhs = 0;"
                if op == 10:
                    return f"lhs = {b}; rhs = {arg};"
                test = "if ((int32_t)lhs <= (int32_t)rhs) " if cond == 13 else ""
                return test + "{ lhs = " + b + " + " + arg + "; rhs = 0; }"
            assert rd != 15
            value = {
                0: f"{b} & {arg}",
                1: f"{b} ^ {arg}",
                2: f"{b} - {arg}",
                3: f"{arg} - {b}",
                4: f"{b} + {arg}",
                12: f"{b} | {arg}",
                13: arg,
                14: f"{b} & ~{arg}",
                15: f"~{arg}",
            }[op]
        return f"{d} = {value};" + (f" lhs = {d}; rhs = 0;" if x & 0x100000 else "")

    def generate(self, dest):
        funcs = sorted(self.parts)
        out = [
            "/* Private study copy. Generated from the owner’s US disc. */",
            Path(__file__).with_name("worker.h").read_text(),
        ]
        out.extend(f"#define {key} {number(a)}" for a, key in GLOBALS.items())
        out.extend(f"static void {name(a)}(void);" for a in funcs)
        for start in funcs:
            out.append(f"\nstatic void {name(start)}(void) {{")
            # Keep the original branch destinations linkable in the local reader.
            for a in sorted(self.parts[start]):
                if a in self.labels:
                    out.append(label(a) + ":")
                code = self.translate(start, a)
                if code.startswith("base = "):
                    code = code.replace("; ", ";\n    ")
                out.append("    " + code)

            out.append("}")
        out.append(Path(__file__).with_name("worker_main.h").read_text())
        dest.mkdir(parents=True, exist_ok=True, mode=0o700)
        (dest / "composer.c").write_text("\n".join(out))
        (dest / "tables.dat").write_bytes(self.data[0x522F8:0x5C1BC])
        graph = {
            name(a): dict(
                instructions=len(self.parts[a]),
                calls=[name(b) for b in sorted(self.calls[a]) if b in self.parts],
            )
            for a in funcs
        }
        (dest / "calls.json").write_text(json.dumps(graph, indent=2))
        from .source_reader import generate

        generate(dest, graph)
        print(
            len(funcs),
            "functions,",
            len(set.union(*self.parts.values())),
            "locations,",
            len(self.literals),
            "literal words",
        )


if __name__ == "__main__":
    source = executable(Path((ROOT / "local/disc-path").read_text().strip()))
    Composer(source).generate(LOCAL)

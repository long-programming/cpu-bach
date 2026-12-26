"""Cross-check live Opera fingerprints against independent notes and local C.

Run after generating the private C worker. Build a temporary diagnostic
variant in which the original random function supplies the startup draws.
The default translation and its data stay untouched.
"""

import argparse
import json
import os
import struct
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from .native import LOCAL
from .performance import compose_through, fingerprint


def compile_probe(directory, *, stage="cadence"):
    source = (LOCAL / "composer.c").read_text()
    # Re-enable only the random choices of the omitted player service.
    # At the next checkpoint the normal worker exit exports the score.
    hooks = {
        "    compose_0f54c();": '    store(0x5496c, atoi(getenv("SCORING")));\n    compose_0f54c();',
        "lr = 0xfd2cu; /* omitted service 40470 */": """
        for (u32 i = 0; i < 16; ++i) {
            r0 = 2;
            draw_4ad6c();
            store8(0x5741c + i, r0);
        }
        r0 = 3;
        draw_4ad6c();
        store(0x57418, r0);""",
        "L_0ff5c:": "L_0ff5c: longjmp(done, 1);",
    }
    if stage != "cadence":
        hooks["L_0ff5c:"] = "L_0ff5c: observing = 1;"
        source = "static int observing;\n" + source
        stop = " if (observing) longjmp(done, 1);"
        exits = {
            "response": ("116e0", "11c24"),
            "reprise": ("1127c",),
            "resolution": ("11778", "11c9c"),
            "bass_return": (),
            "modulation": (),
            "stretto": (),
            "third_exposition": (),
            "third_episode": ("101b0",),
            "closing_exchange": ("10154",),
        }
        for label in exits[stage]:
            anchor = f"L_{label}:"
            hooks[anchor] = anchor + stop
    if stage == "third_exposition":
        anchor = "lr = 0x10188u; fugue_material_11044();"
        hooks[anchor] = anchor + stop
    if stage == "stretto":
        anchor = "lr = 0x10094u; routine_25f74();"
        hooks[anchor] = anchor + stop
    if stage == "modulation":
        anchor = "lr = 0x10000u; routine_43ed8();"
        hooks[anchor] = anchor + stop
    if stage == "bass_return":
        anchor = "lr = 0xffc0u; fugue_material_11044();"
        hooks[anchor] = anchor + " longjmp(done, 1);"
    if stage == "response":
        # The direct paths advance the cursor inside a basic block.
        for label in ("1143c", "11a04"):
            start = source.index(f"L_{label}:")
            end = source.index("store(", start)
            anchor = source[start : source.index(";", end) + 1]
            hooks[anchor] = anchor + stop
    for anchor, code in hooks.items():
        if source.count(anchor) != 1:
            raise ValueError("Unexpected worker version. Regenerate with research.decompile.")
        source = source.replace(anchor, code)
    program = directory / "audition"
    subprocess.run(
        ["clang", "-std=c11", "-O1", "-x", "c", "-", "-o", program],
        input=source,
        text=True,
        check=True,
    )
    return program


def translated(program, seed, home, instrument):
    if not 0 <= instrument < 12:
        raise ValueError("Expected a concert instrument")
    data = subprocess.check_output(
        [program, str(seed), "2", str(home if home is not None else -1)],
        env=dict(os.environ, SCORING=str(instrument)),
        cwd=LOCAL,
        timeout=30,
    )
    if len(data) != 0x21000:
        raise ValueError("Incomplete worker output")

    def word(address):
        return struct.unpack_from(">I", data, address - 0x52000)[0]

    units, width = word(0x52E08), word(0x5247C)
    count = units * width + 1
    if count > 1840:
        raise ValueError("Unexpected pitch row size")
    rows = tuple(
        struct.unpack_from(f"{count}b", data, 0x5C2BC - 0x52000 + 1840 * v) for v in range(4)
    )
    flags = struct.unpack_from("16b", data, 0x5741C - 0x52000)
    return units, width, rows, word(0x57AE0), flags, word(0x57418)


def next_attack(case, rows, state, *, stage):
    """Advance past the worker checkpoint to the observed player frame."""
    from unicorn.arm_const import UC_ARM_REG_R0

    from partita.planner import Stream

    from .original import machine
    from .verify_restatement import enable_startup
    from .verify_subject import image

    m = machine(image(), case["seed"], 2)
    enable_startup(m)
    m.reg_write(UC_ARM_REG_R0, case["home"])
    m.mem_write(0x5496C, struct.pack(">i", case["instrument"]))

    def check(points, expected_state):
        score = tuple(
            struct.unpack(f">{len(row)}b", m.mem_read(0x5C2BC + 1840 * i, len(row)))
            for i, row in enumerate(points)
        )
        if score != points or m.mem_read(0x57AE0, 4) != struct.pack(">I", expected_state):
            raise AssertionError("Unexpected ARM pitches or random state")

    def advance(start, end):
        # This code ran during the first exposition. Rebuild translated
        # blocks so that a new stop inside an old block is honored.
        from unicorn.arm_const import UC_ARM_REG_PC

        m.ctl_flush_tb()
        m.emu_start(start, end, timeout=30_000_000)
        if m.reg_read(UC_ARM_REG_PC) != end:
            raise AssertionError("Missing worker checkpoint")

    advance(0xF54C, 0xFF5C)
    advance(0xFF5C, 0x1127C)
    if "later_draws" in case:
        from unicorn import UC_HOOK_CODE

        # Both recorded performances begin the reprise in the upper part.
        end = 0x11458 if case["route"] == "direct" else 0x116E0
        if stage == "bass_return":
            end = 0xFFC4
        if stage == "modulation":
            end = 0x10000
        if stage == "stretto":
            end = 0x10094
        if stage == "third_episode":
            end = 0x101B0
        if stage == "closing_exchange":
            end = 0x10154
        advance(0x1127C, end)
        check(rows, state)
        draws = 0

        def count(m, pc, *_):
            nonlocal draws
            if draws == case["later_draws"]:
                m.emu_stop()
            draws += 1

        m.hook_add(UC_HOOK_CODE, count, begin=0x4AD6C, end=0x4AD6C)
        m.ctl_flush_tb()
        m.emu_start(
            end,
            {
                0xFFC4: 0x10000,
                0x10000: 0x10154,
                0x10094: 0x10154,
                0x10154: 0x10210,
                0x101B0: 0x10280,
            }.get(end, 0xFFC4),
            timeout=30_000_000,
        )
        if draws != case["later_draws"] + 1:
            raise AssertionError("Missing random call")
        if end in (0xFFC4, 0x10000, 0x10094, 0x10154):
            rows = tuple(
                row[:-1] + (note,) for row, note in zip(rows, case["boundary"], strict=True)
            )
        check(rows, case["frame_state"])
        return
    check(rows, state)
    advance(0x1127C, 0x27688)
    rng = Stream(state)
    for _ in range(8):
        rng.draw(3)
    if rng.state != case["frame_state"]:
        raise AssertionError("Unexpected frame timing")
    check(
        tuple(row[:-1] + (note,) for row, note in zip(rows, case["boundary"], strict=True)),
        rng.state,
    )


def compare(program, seed, home, instrument, case=None, *, stage="cadence"):
    units, width, rows, state, flags, choice = translated(program, seed, home, instrument)
    run = compose_through(
        seed,
        home,
        stage,
        playback=True,
        instrument=instrument,
    )
    expected = run.last.opening
    if (width, rows, state, flags, choice) != (
        run.subject.width,
        expected,
        run.subject.rng.state,
        run.flags,
        run.choice,
    ):
        raise AssertionError(("Independent and local C workers disagree", seed, home, instrument))
    summary = dict(
        seed=seed,
        home=home,
        instrument=instrument,
        units=units,
        width=width,
        sha256=fingerprint([r[:-1] for r in rows] if stage in ("reprise", "bass_return") else rows),
        player_flags="".join(map(str, flags)),
        choice=choice,
    )
    if stage in (
        "response",
        "resolution",
        "bass_return",
        "modulation",
        "stretto",
        "closing_exchange",
        "third_exposition",
        "third_episode",
    ):
        summary["route"] = run.last.route
    if case is not None:
        for name, value in summary.items():
            if case[name] != value:
                raise AssertionError(("Opera", name, case[name], value))
        # The player may be inside the next call when the frame is sampled.
        # Its later random state is evidence, not an input to either worker.
        summary["frame_state"] = case["frame_state"]
        if stage in ("resolution", "third_exposition"):
            if state != case["frame_state"]:
                raise AssertionError("The worker and the frame stopped at different draws")
            from .verify_development import verify

            verify(seed, home=home, playback=True, instrument=instrument, **{stage: True})
        elif stage in ("bass_return", "modulation", "stretto", "closing_exchange", "third_episode"):
            from .verify_development import verify

            verify(seed, home=home, playback=True, instrument=instrument, **{stage: True})
            next_attack(case, rows, state, stage=stage)
            summary.update(
                worker_boundary=[row[-1] for row in rows],
                frame_boundary=case["boundary"],
                later_draws=case["later_draws"],
            )
        elif stage == "response":
            next_attack(case, rows, state, stage=stage)
            summary["later_draws"] = case["later_draws"]
        elif stage == "reprise":
            next_attack(case, rows, state, stage=stage)
            summary.update(
                worker_boundary=[row[-1] for row in rows], frame_boundary=case["boundary"]
            )
    summary["worker_state"] = state
    return summary


def check_instruments():
    """Test both subject placements and two explicit concert tonics."""
    from partita.concert import INSTRUMENTS

    from .verify_development import verify

    report = []
    for seed, home in ((52127, 3), (42, None), (0, None), (48595, 2)):
        sample = {}
        for instrument in range(len(INSTRUMENTS)):
            result = verify(seed, home=home, playback=True, cadence=True, instrument=instrument)
            group = "0-3" if instrument < 4 else "4-11"
            observed = dict(
                units=result["start"] + result["span"],
                state=result["state"],
                sha256=fingerprint(result["opening"]),
            )
            if sample.setdefault(group, observed) != observed:
                raise AssertionError(("Unexpected instrument split", seed, instrument))
        if sample["0-3"]["sha256"] == sample["4-11"]["sha256"]:
            raise AssertionError(("Indistinguishable pitch rows", seed))
        report.append(dict(seed=seed, home=home, groups=sample))
    return report


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument(
        "--reprise",
        action="store_const",
        const="reprise",
        dest="stage",
        help="also check the next ARM attack against Opera at unit 62",
    )
    mode.add_argument(
        "--response",
        action="store_const",
        const="response",
        dest="stage",
        help="compare direct and delayed answers at units 66 and 68",
    )
    mode.add_argument(
        "--resolution",
        action="store_const",
        const="resolution",
        dest="stage",
        help="compare pitches and random state at unit 70",
    )
    mode.add_argument(
        "--instruments",
        action="store_true",
        help="run the twelve-setting comparison using the original ARM worker instead",
    )
    mode.add_argument(
        "--bass-return",
        action="store_const",
        const="bass_return",
        dest="stage",
        help="compare the bass and the next attack in the strings frame at unit 74",
    )
    mode.add_argument(
        "--modulation",
        action="store_const",
        const="modulation",
        dest="stage",
        help="check the strings frame after the key change at unit 84",
    )
    mode.add_argument(
        "--stretto",
        action="store_const",
        const="stretto",
        dest="stage",
        help="check the overlapping entries against the strings frame at unit 90",
    )
    mode.add_argument(
        "--closing-exchange",
        action="store_const",
        const="closing_exchange",
        dest="stage",
        help="check the cadence in the strings frame at unit 98",
    )
    mode.add_argument(
        "--third-exposition",
        action="store_const",
        const="third_exposition",
        dest="stage",
        help="check the inverted subject and its answer at unit 114",
    )
    mode.add_argument(
        "--third-episode",
        action="store_const",
        const="third_episode",
        dest="stage",
        help="check the episode at unit 120",
    )
    args = cli.parse_args()
    if args.instruments:
        print(json.dumps(check_instruments(), indent=2))
        return
    stage = args.stage or "cadence"
    filename = f"opera-{stage.replace('_', '-')}s.json"
    cases = json.loads(Path(__file__).with_name(filename).read_text())
    with TemporaryDirectory() as folder:
        probe = compile_probe(Path(folder), stage=stage)
        results = [
            compare(probe, c["seed"], c["home"], c["instrument"], c, stage=stage) for c in cases
        ]
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()

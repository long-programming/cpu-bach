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


def compile_probe(directory):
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


def compare(program, seed, home, instrument, case=None):
    units, width, rows, state, flags, choice = translated(program, seed, home, instrument)
    run = compose_through(seed, home, "cadence", playback=True, instrument=instrument)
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
        sha256=fingerprint(rows),
        player_flags="".join(map(str, flags)),
        choice=choice,
    )
    if case is not None:
        for name, value in summary.items():
            if case[name] != value:
                raise AssertionError(("Opera", name, case[name], value))
        # The player may be inside the next call when the frame is sampled.
        # Its later random state is evidence, not an input to either worker.
        summary["frame_state"] = case["frame_state"]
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
    cli.add_argument(
        "--instruments",
        action="store_true",
        help="run the twelve-setting comparison using the original ARM worker instead",
    )
    args = cli.parse_args()
    if args.instruments:
        print(json.dumps(check_instruments(), indent=2))
        return
    cases = json.loads(Path(__file__).with_name("opera-cadences.json").read_text())
    with TemporaryDirectory() as folder:
        probe = compile_probe(Path(folder))
        results = [compare(probe, c["seed"], c["home"], c["instrument"], c) for c in cases]
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()

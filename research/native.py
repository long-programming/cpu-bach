"""Run the privately generated C worker. No emulator or disc access at runtime."""

import subprocess
from pathlib import Path

from .score import assemble, decode

LOCAL = Path(__file__).resolve().parents[1] / "local" / "composition"


def movement(directory, seed, form, home=None):
    directory = directory.resolve()
    if not 0 <= seed <= 65535 or not 0 <= form < 16:
        raise ValueError("Invalid seed or form")
    result = subprocess.run(
        [directory / "compose", str(seed), str(form), str(-1 if home is None else home)],
        cwd=directory,
        stdout=subprocess.PIPE,
        timeout=30,
        check=True,
    )
    snapshot = result.stdout
    if len(snapshot) != 0x21000:
        raise RuntimeError("Incomplete score snapshot")

    def read(a, n):
        i = a - 0x52000
        if i < 0 or i + n > len(snapshot):
            raise ValueError("Score address outside output")
        return snapshot[i : i + n]

    return decode(read, seed, int.from_bytes(read(0x52474, 4), "big"))


def produce(seed, form):
    return assemble(movement, LOCAL, seed, form)


def main():
    import argparse

    from partita import midi
    from partita.concert import FORMS
    from partita.music import Note, Score

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("seed", type=int, nargs="?", default=42)
    parser.add_argument("form", type=int, nargs="?", default=2, choices=range(16))
    parser.add_argument(
        "--midi", type=Path, help="write the complete score with a harpsichord sound"
    )
    args = parser.parse_args()
    if not 0 <= args.seed <= 65535:
        parser.error("Seed must be in 0–65535")
    if not all((LOCAL / name).is_file() for name in ("compose", "tables.dat")):
        parser.error("Generate and compile the private worker first. See research/algorithm.md.")
    doc = produce(args.seed, args.form)
    raw = doc["score"]
    print(FORMS[args.form], args.seed, len(raw["notes"]), "attacks")
    for trace in doc["trace"]:
        print("Grid SHA-256", trace["grid_sha256"])
    if args.midi:
        raw["notes"] = [Note(**note) for note in raw["notes"]]
        args.midi.write_bytes(midi.encode(Score(**raw), 90, [6] * 4))


if __name__ == "__main__":
    main()

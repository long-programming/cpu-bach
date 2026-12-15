"""Play back a fugue research example by exporting a short MIDI file.

The default shows the first attempt. Use --accepted on four- or six-unit subjects
to include the whole review loop. No original game files are required.
"""

import argparse
from pathlib import Path

from partita import midi
from partita.music import PPQ, Note, Score
from partita.planner import key_name, plan

from .short_subject import attempts
from .subject import compose, prepare


def example(seed, accepted=False):
    if accepted:
        f = prepare(seed)
        proposals = list(attempts(seed))
        values = ["failed" if x.penalty is None else str(x.penalty) for x in proposals]
        print("Review penalties in order", ", ".join(values))
        print(f"Accepted proposal {len(values)}")
        f.span = plan(seed).length
        return f, proposals[-1].line
    f, choices = compose(seed)
    for i, d in enumerate(choices, 1):
        print(f"Window {i}   {d.trials} trials   score {d.grade}")
    if not choices[-1].accepted:
        print("The first attempt failed. There is no complete phrase to play.")
        return f, ()
    return f, tuple(f.grid[f.voice])


def score(f, line):
    """Render only this voice, including the attack on the far boundary."""
    tick = PPQ // f.width
    notes = []
    for i, pitch in enumerate(line):
        if pitch <= 0:
            continue
        j = i + 1
        while j < len(line) and line[j] == -1:
            j += 1
        notes.append(Note(i * tick, f.voice, pitch + 24, (j - i) * tick, 80))
    return Score(
        "fugato", f.seed, notes, ["Opening"], [], key_name(f.home), bar_ticks=len(line) * tick
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("seed", nargs="?", type=int, default=42)
    cli.add_argument("--accepted", action="store_true", help="include retries, e.g. seed 34")
    cli.add_argument("--midi", type=Path, help="write a harpsichord sketch at 90 BPM")
    args = cli.parse_args()
    if not 0 <= args.seed <= 65535:
        cli.error("Use a seed between 0 and 65535")
    if args.accepted and plan(args.seed).length == 8:
        cli.error("Four- and six-unit subjects support --accepted. Try seed 34.")
    f, line = example(args.seed, args.accepted)
    if line:
        music = score(f, line)
        print(f"Seed {args.seed}   {music.tonic}   voice {f.voice}   {f.span} units")
        print("Pitch grid", list(line))
        if args.midi:
            args.midi.write_bytes(midi.encode(music, 90, [6] * 4))
    elif args.midi:
        cli.error("No MIDI written for an incomplete attempt")


if __name__ == "__main__":
    main()

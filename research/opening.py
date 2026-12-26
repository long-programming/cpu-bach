"""Play back a fugue research example by exporting a short MIDI file.

The default shows the first attempt. Use --accepted
to include the whole review loop. No original game files are required.
"""

import argparse
from pathlib import Path

from partita import midi
from partita.music import PPQ, Note, Score
from partita.planner import key_name, plan

from .fugue import opening_pair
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
    return render(f, {f.voice: line})


def render(f, lines):
    tick = PPQ // f.width
    notes = []
    for voice, line in lines.items():
        for i, pitch in enumerate(line):
            if pitch <= 0:
                continue
            j = i + 1
            while j < len(line) and line[j] == -1:
                j += 1
            notes.append(Note(i * tick, voice, pitch + 24, (j - i) * tick, 80))
    return Score(
        "fugato",
        f.seed,
        notes,
        ["Opening"],
        [],
        key_name(f.home),
        bar_ticks=max(map(len, lines.values())) * tick,
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("seed", nargs="?", type=int, default=42)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument(
        "--answer",
        action="store_true",
        help="include the second voice and any connecting passage",
    )
    mode.add_argument(
        "--episode",
        action="store_true",
        help="continue through the return to the home key, just before the bass entry",
    )
    mode.add_argument(
        "--bass", action="store_true", help="include the third entry and both upper parts"
    )
    mode.add_argument(
        "--sequence", action="store_true", help="continue through the first planned change of key"
    )
    mode.add_argument(
        "--restatement",
        action="store_true",
        help="include the return of the subject in the new key",
    )
    mode.add_argument(
        "--development",
        action="store_true",
        help="include the first episode after the transposed return",
    )
    mode.add_argument(
        "--connection", action="store_true", help="resolve the episode before the next tonic entry"
    )
    mode.add_argument(
        "--middle",
        action="store_true",
        help="include the subject in the middle voice and the new bass",
    )
    mode.add_argument(
        "--continuation",
        action="store_true",
        help="include the episode following the middle subject",
    )
    mode.add_argument(
        "--cadence", action="store_true", help="include the optional two-unit cadence"
    )
    mode.add_argument(
        "--reprise",
        action="store_true",
        help="start the next exposition, including possible inversion",
    )
    mode.add_argument(
        "--response", action="store_true", help="include the answer in the second exposition"
    )
    mode.add_argument(
        "--resolution",
        action="store_true",
        help="include the return to the local tonic before the next bass entry",
    )
    mode.add_argument(
        "--bass-return",
        action="store_true",
        help="include the bass subject in the second exposition",
    )
    mode.add_argument(
        "--modulation",
        action="store_true",
        help="include the change of key after the second exposition",
    )
    mode.add_argument(
        "--arrival",
        action="store_true",
        help="include the connection to the next tonic after the second exposition",
    )
    mode.add_argument(
        "--stretto", action="store_true", help="include the overlapping entries at the third tonic"
    )
    mode.add_argument(
        "--closing-exchange",
        action="store_true",
        help="include the exchange after the stretto and its optional cadence",
    )
    mode.add_argument(
        "--third-exposition",
        action="store_true",
        help="include the additional exposition for four-unit subjects",
    )
    mode.add_argument(
        "--third-episode",
        action="store_true",
        help="continue through the episode after the third exposition",
    )
    cli.add_argument(
        "--episode-late-at",
        type=int,
        metavar="N",
        help="first late path of the open search after the middle subject",
    )
    cli.add_argument(
        "--late-at",
        type=int,
        metavar="N",
        help="simulate playback catching up on harmonic path N of the alternating connection",
    )
    mode.add_argument("--accepted", action="store_true", help="include retries, e.g. seed 34")
    cli.add_argument(
        "--home",
        type=int,
        help="concert tonic (0–11 major or 32–43 minor) from --sequence onward",
    )
    cli.add_argument(
        "--playback",
        action="store_true",
        help="include the original player's startup draws from --sequence onward",
    )
    cli.add_argument("--midi", type=Path, help="write a harpsichord sketch at 90 BPM")
    from partita.concert import INSTRUMENTS

    names = [name.lower() for name in INSTRUMENTS]
    cli.add_argument(
        "--scoring",
        type=str.lower,
        choices=names,
        help="concert instrument used when writing the parts. The MIDI sketch stays on harpsichord",
    )
    args = cli.parse_args()
    instrument = names.index(args.scoring) if args.scoring else None
    if not 0 <= args.seed <= 65535:
        cli.error("Use a seed between 0 and 65535")
    from .performance import STAGES, compose_through

    stage = next((name for name in STAGES if getattr(args, name)), None)
    if instrument is not None and not (args.bass or stage):
        cli.error("--scoring needs the bass entry or a later checkpoint")
    if args.late_at is not None and (
        stage not in STAGES[3:] or not args.playback or args.late_at < 1
    ):
        cli.error(
            "--late-at needs --playback, a positive number and a checkpoint at or after --connection"
        )
    if args.episode_late_at is not None and (
        stage not in STAGES[5:] or not args.playback or args.episode_late_at < 1
    ):
        cli.error(
            "--episode-late-at needs --playback, a positive number and a checkpoint at or after --continuation"
        )
    if (args.playback or args.home is not None) and not stage:
        cli.error("--home and --playback need a checkpoint at or after --sequence")
    if args.home is not None and (args.home & ~47 or args.home & 15 > 11):
        cli.error("Use 0–11 for major or 32–43 for minor")
    if args.answer or args.episode or args.bass or stage:
        if stage:
            run = compose_through(
                args.seed,
                args.home,
                stage,
                playback=args.playback,
                instrument=instrument,
                late_at=args.late_at,
                episode_late_at=args.episode_late_at,
            )
            f, lines, filled = run.subject, run.last.opening, run.filled
            for name, item in run.stages.items():
                stop = (len(item.opening[0]) - 1) // f.width
                if name == "sequence":
                    route = "six-unit fallback" if item.fallback else "sequence"
                    print(f"First modulation to {key_name(item.part.home)} via {route}")
                elif name == "restatement":
                    print(f"Subject returns in the upper part at unit {item.part.offset}")
                elif name == "third_exposition" and item.part is None:
                    print("No additional exposition for this subject length")
                elif name == "third_episode" and item.part is None:
                    continue
                elif name == "stretto":
                    print(f"Overlapping entries at unit {item.part.offset}, through unit {stop}")
                elif name == "arrival":
                    print(f"Arrival via {item.route}, through unit {stop}")
                elif name == "connection":
                    print(f"Connection via {item.route}, through unit {stop}")
                    if args.late_at and item.route != "alternating":
                        print("No alternating connection here. The playback cutoff had no effect.")
                elif name == "cadence":
                    print(f"Cadence {item.route}, through unit {stop}")
                elif name == "middle":
                    print(f"Middle entry at unit {item.part.offset}, through unit {stop}")
                else:
                    print(
                        f"{name.replace('_', ' ').title()} at unit {item.part.offset} via {item.route}, through unit {stop}"
                    )
                    if name == "continuation" and args.episode_late_at and item.route != "free":
                        print("No open search here. The second cutoff had no effect.")
        elif args.bass:
            from .bass import assemble, trio
            from .fugue import exchange, subject

            f = subject(args.seed)
            x = exchange(f)
            t, d = trio(f, x, instrument=instrument)
            lines = assemble(f, x, t, d)
            filled = x.filled and d.filled
        else:
            f, lines, filled = opening_pair(args.seed, include_episode=args.episode)
        music = render(f, dict(enumerate(lines)))
        print(f"Seed {args.seed}   {music.tonic}   answering voice {1 - f.voice}")
        if not filled:
            print("The accompaniment search stopped early. The remaining grid is partial.")
        for v, line in enumerate(lines):
            if any(p > 0 for p in line):
                print(f"Voice {v}", list(line))
    else:
        f, line = example(args.seed, args.accepted)
        if not line:
            if args.midi:
                cli.error("No MIDI written for an incomplete attempt")
            return
        music = score(f, line)
        print(f"Seed {args.seed}   {music.tonic}   voice {f.voice}   {f.span} units")
        print("Pitch grid", list(line))
    if args.midi:
        args.midi.write_bytes(midi.encode(music, 90, [6] * 4))


if __name__ == "__main__":
    main()

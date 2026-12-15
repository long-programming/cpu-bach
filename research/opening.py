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
        help="concert tonic (0–11 major or 32–43 minor) for --sequence, --restatement, --development, --connection or --middle",
    )
    cli.add_argument(
        "--playback",
        action="store_true",
        help="include the original player's startup draws for --sequence, --restatement, --development, --connection or --middle",
    )
    cli.add_argument("--midi", type=Path, help="write a harpsichord sketch at 90 BPM")
    args = cli.parse_args()
    if not 0 <= args.seed <= 65535:
        cli.error("Use a seed between 0 and 65535")
    through_connection = args.connection or args.middle
    if args.late_at is not None and (
        not through_connection or not args.playback or args.late_at < 1
    ):
        cli.error(
            "--late-at needs --playback, a positive number and either --connection or --middle"
        )
    through_return = args.restatement or args.development or through_connection
    through_sequence = args.sequence or through_return
    if (args.playback or args.home is not None) and not through_sequence:
        cli.error(
            "Use --sequence, --restatement, --development, --connection or --middle with --home or --playback"
        )
    if args.home is not None and (args.home & ~47 or args.home & 15 > 11):
        cli.error("Use 0–11 for major or 32–43 for minor")
    if args.answer or args.episode or args.bass or through_sequence:
        if args.bass or through_sequence:
            from .bass import assemble, trio
            from .fugue import exchange, subject

            f = subject(args.seed, args.home)
            x = exchange(f)
            t, d = trio(f, x)
            filled = x.filled and d.filled
            if through_sequence:
                from .sequence import modulate

                if args.playback:
                    from .performance import start_player

                    start_player(f.rng)
                passage = modulate(f, x, t, d)
                lines = passage.opening
                filled = filled and passage.filled
                route = "six-unit fallback" if passage.fallback else "sequence"
                print(f"First modulation to {key_name(passage.part.home)} via {route}")
                if through_return:
                    from .restatement import resume_subject

                    result = resume_subject(f, x, t, d, passage)
                    lines = result.opening
                    filled = filled and result.filled
                    print(f"Subject returns in the upper part at unit {result.part.offset}")
                    if args.development or through_connection:
                        from .development import develop

                        episode = develop(f, x, t, result)
                        lines = episode.opening
                        filled = filled and episode.filled
                        print(
                            f"Development at unit {episode.part.offset} via {episode.route}, through unit {episode.part.offset + episode.part.span}"
                        )
                        if through_connection:
                            from .connection import connect

                            link = connect(f, x, t, episode, late_at=args.late_at)
                            lines = link.opening
                            filled = filled and link.filled
                            print(
                                f"Connection via {link.route}, through unit {(len(lines[0]) - 1) // f.width}"
                            )
                            if args.late_at and link.route != "alternating":
                                print(
                                    "No alternating connection here. The playback cutoff had no effect."
                                )
                            if args.middle:
                                from .restatement import middle_entry

                                previous = episode if link.part is None else link
                                entry = middle_entry(f, x, t, d, previous)
                                lines = entry.opening
                                filled = filled and entry.filled
                                print(
                                    f"Middle entry at unit {entry.part.offset}, through unit {entry.part.offset + f.span}"
                                )
            else:
                lines = assemble(f, x, t, d)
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

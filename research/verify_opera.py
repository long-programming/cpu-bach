"""Compare an independent opening with the same construction boundary in Opera.

Take a state while the first standalone type 7 fugue is being composed.
A later state may already contain changes to earlier bars, or another piece.
"""

import argparse
import json
import struct
import zlib
from pathlib import Path

from .now_playing import LIMIT, inspect_ram, memory
from .performance import fingerprint, opening


def compare(
    ram,
    *,
    development=False,
    connection=False,
    late_at=None,
    middle=False,
    continuation=False,
    cadence=False,
    reprise=False,
    response=False,
    resolution=False,
    bass_return=False,
    modulation=False,
    arrival=False,
    stretto=False,
    closing_exchange=False,
    third_exposition=False,
    third_episode=False,
    episode_late_at=None,
):
    playing, pending = inspect_ram(ram)
    if not playing or playing.kind != 7 or playing.display != 7 or playing.group != 10:
        raise ValueError("Expected a standalone fugue in the first concert slot")
    if not pending or (playing.seed, playing.key) != (pending.seed, pending.key):
        raise ValueError("The score workspace is already being reused")
    seed, home = playing.seed, playing.key
    if home < 0:
        raise ValueError("Expected an explicit concert tonic")
    instrument = struct.unpack_from("<i", ram, 0x80000 + 0x5496C)[0]
    model = opening(
        seed,
        home,
        instrument=None if instrument == -1 else instrument,
        development=development,
        connection=connection,
        late_at=late_at,
        middle=middle,
        continuation=continuation,
        cadence=cadence,
        reprise=reprise,
        response=response,
        resolution=resolution,
        bass_return=bass_return,
        modulation=modulation,
        arrival=arrival,
        stretto=stretto,
        closing_exchange=closing_exchange,
        third_exposition=third_exposition,
        third_episode=third_episode,
        episode_late_at=episode_late_at,
    )
    if cadence and model.part is None:
        raise ValueError("This cadence is skipped. Compare the continuation checkpoint instead.")
    if (third_exposition or third_episode) and model.part is None:
        raise ValueError("No third exposition. Compare the closing exchange instead.")
    if arrival and model.part is None:
        raise ValueError("Already on the tonic. Compare the modulation checkpoint instead.")
    if model.part is None:
        raise ValueError("Already on the tonic. Compare the development checkpoint instead.")
    units = model.part.offset + model.part.span
    width = model.part.width
    base = 0x80000

    def word(at):
        return struct.unpack_from("<i", ram, base + at)[0]

    cursor = word(0x52E08)
    if cursor != units or word(0x5247C) != width:
        raise ValueError(
            f"Expected construction cursor {units} at width {width}, got {cursor} at width {word(0x5247C)}"
        )

    def byte(at):
        # ARM bytes appear in reverse order within each little-endian host word.
        return ram[base + (at ^ 3)]

    if len(ram) < base + 0x5C2BC + 4 * 1840:
        raise ValueError("Truncated pitch grid")
    lanes = tuple(
        bytes(byte(0x5C2BC + v * 1840 + i) for i in range(units * width + 1)) for v in range(4)
    )
    expected = model.opening
    detail = {}
    if (
        development
        or connection
        or middle
        or continuation
        or cadence
        or reprise
        or response
        or resolution
        or bass_return
        or modulation
        or arrival
        or stretto
        or closing_exchange
        or third_exposition
        or third_episode
    ):
        # The next passage can already have changed this shared attack
        # while the construction cursor still points to the end of the episode.
        boundary = [struct.unpack("b", row[-1:])[0] for row in lanes]
        predicted = [row[-1] for row in expected]
        detail = dict(
            route="middle" if middle else model.route,
            boundary=boundary,
            predicted_boundary=predicted,
            boundary_matches=boundary == predicted,
        )
        lanes = [row[:-1] for row in lanes]
        expected = [row[:-1] for row in expected]
    digest = fingerprint(lanes)
    if digest != fingerprint(expected):
        raise ValueError("Pitch grid differs at this frame")
    return dict(
        seed=seed,
        home=home,
        units=units,
        width=width,
        sha256=digest,
        flags="".join(str(byte(0x5741C + j)) for j in range(16)),
        choice=word(0x57418),
        **detail,
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("state", type=Path)
    cli.add_argument(
        "--development",
        action="store_true",
        help="check through the next episode, reporting the shared endpoint separately",
    )
    cli.add_argument(
        "--connection",
        action="store_true",
        help="check at the end of the connection to the next tonic entry",
    )
    cli.add_argument("--middle", action="store_true", help="check the middle entry and its bass")
    cli.add_argument(
        "--late-at",
        type=int,
        help="simulate the first late harmonic path of the alternating connection",
    )
    cli.add_argument(
        "--continuation",
        action="store_true",
        help="check through the episode after the middle entry",
    )
    cli.add_argument(
        "--episode-late-at", type=int, help="first late harmonic path after the middle entry"
    )
    cli.add_argument(
        "--cadence", action="store_true", help="compare a frame at the end of a short cadence"
    )
    cli.add_argument(
        "--resolution", action="store_true", help="check the return to the local tonic"
    )
    cli.add_argument("--response", action="store_true", help="check the second exposition answer")
    cli.add_argument("--reprise", action="store_true", help="check the subject after the cadence")
    cli.add_argument(
        "--bass-return",
        action="store_true",
        help="include the bass subject in the second exposition",
    )
    cli.add_argument(
        "--modulation",
        action="store_true",
        help="include the change of key after the second exposition",
    )
    cli.add_argument(
        "--arrival",
        action="store_true",
        help="include the connection to the next tonic after the second exposition",
    )
    cli.add_argument(
        "--stretto", action="store_true", help="include the overlapping entries at the third tonic"
    )
    cli.add_argument(
        "--closing-exchange",
        action="store_true",
        help="include the exchange after the stretto and its optional cadence",
    )
    cli.add_argument(
        "--third-exposition",
        action="store_true",
        help="include the additional exposition for four-unit subjects",
    )
    cli.add_argument(
        "--third-episode",
        action="store_true",
        help="continue through the episode after the third exposition",
    )
    args = cli.parse_args()
    if args.episode_late_at is not None and (
        not (
            args.continuation
            or args.cadence
            or args.reprise
            or args.response
            or args.resolution
            or args.bass_return
            or args.modulation
            or args.arrival
            or args.stretto
            or args.closing_exchange
            or args.third_exposition
            or args.third_episode
        )
        or args.episode_late_at < 1
    ):
        cli.error(
            "--episode-late-at requires a checkpoint at or after --continuation and a positive number"
        )
    if sum(
        [
            args.development,
            args.connection,
            args.middle,
            args.continuation,
            args.cadence,
            args.reprise,
            args.response,
            args.resolution,
            args.bass_return,
            args.modulation,
            args.arrival,
            args.stretto,
            args.closing_exchange,
            args.third_exposition,
            args.third_episode,
        ]
    ) > 1 or (
        args.late_at is not None
        and not (
            args.connection
            or args.middle
            or args.continuation
            or args.cadence
            or args.reprise
            or args.response
            or args.resolution
            or args.bass_return
            or args.modulation
            or args.arrival
            or args.stretto
            or args.closing_exchange
            or args.third_exposition
            or args.third_episode
        )
    ):
        cli.error("Choose a single checkpoint. Use --late-at at or after --connection")
    try:
        with args.state.open("rb") as f:
            result = compare(
                memory(f.read(LIMIT + 1)),
                development=args.development,
                connection=args.connection,
                middle=args.middle,
                continuation=args.continuation,
                cadence=args.cadence,
                reprise=args.reprise,
                response=args.response,
                resolution=args.resolution,
                bass_return=args.bass_return,
                modulation=args.modulation,
                arrival=args.arrival,
                stretto=args.stretto,
                closing_exchange=args.closing_exchange,
                third_exposition=args.third_exposition,
                third_episode=args.third_episode,
                episode_late_at=args.episode_late_at,
                late_at=args.late_at,
            )
    except (ValueError, OSError, zlib.error) as e:
        cli.error(str(e))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

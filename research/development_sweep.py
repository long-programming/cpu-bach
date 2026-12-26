"""Generate fugue prefixes through the episode after the third exposition, with standard Python."""

import argparse
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256

from .performance import compose_through


def generate(
    seed,
    *,
    playback=False,
    home=None,
    instrument=None,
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
    if third_episode:
        stage = "third_episode"
        middle = connection = False
    elif third_exposition:
        stage = "third_exposition"
        middle = connection = False
    elif closing_exchange:
        stage = "closing_exchange"
        middle = connection = False
    elif stretto:
        stage = "stretto"
        middle = connection = False
    elif arrival:
        stage = "arrival"
        middle = False
        connection = True
    elif modulation:
        stage = "modulation"
        middle = connection = False
    elif bass_return:
        stage = "bass_return"
        middle = connection = False
    elif resolution:
        stage = "resolution"
        middle = connection = False
    elif response:
        stage = "response"
        middle = connection = False
    elif reprise:
        stage = "reprise"
        middle = connection = False
    elif cadence:
        stage = "cadence"
        middle = connection = False
    elif continuation:
        stage = "continuation"
        middle = connection = False
    elif middle:
        stage = "middle"
    elif connection:
        stage = "connection"
    else:
        stage = "development"
    run = compose_through(
        seed,
        home,
        stage,
        playback=playback,
        instrument=instrument,
        late_at=late_at,
        episode_late_at=episode_late_at,
    )
    f = run.subject
    result = run.last
    episode = run.stages["modulation" if arrival else "continuation" if cadence else "development"]
    if third_exposition or third_episode:
        episode = run.stages["closing_exchange"]
    before = run.before
    direct = result.part is None
    p = episode.part if direct else result.part
    start = p.offset + p.span if direct else p.offset
    span = 0 if direct else p.span
    first = -1 if direct else 0
    masks = episode.masks if direct else result.masks
    report = dict(
        seed=seed,
        start=start,
        span=span,
        width=f.width,
        before=before,
        state=p.rng.state,
        route=str(f.span) if middle else result.route,
        abandoned=False if middle else result.route == "relay" if connection else result.abandoned,
        scores=() if middle else result.scores,
        trials=result.trials,
        opening=result.opening,
        chords=tuple(p.chords[first:]),
        marks=tuple(p.marks[first:]),
        keys=p.local_keys[first:],
        rhythms=tuple(tuple(min(m, 1 << f.width) for m in row[first:]) for row in masks),
        indices=tuple(p.indices[:span]),
    )
    if (
        cadence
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
        report.update(suggestions=f.projection.chords, suggestion_keys=f.projection.keys)
    elif middle:
        report.update(transferred=result.transferred)
    if connection:
        report.update(sources=result.sources)
    if playback:
        report.update(flags=run.flags, choice=run.choice)
    return report


def sweep(first, count, jobs, worker=generate):
    digest = sha256()
    totals = Counter()
    routes = Counter()
    failed = 0
    with ProcessPoolExecutor(jobs) as pool:
        for r in pool.map(worker, range(first, first + count)):
            if not isinstance(r, dict):
                print(*r, flush=True)
                failed += 1
                continue
            totals.update(
                abandoned=int(r["abandoned"]),
                searches=len(r["trials"]),
                interrupted=sum(not trial[3] for trial in r["trials"]),
            )
            routes[r["route"]] += 1
            digest.update((json.dumps(r, separators=(",", ":")) + "\n").encode("ascii"))
    if failed:
        raise AssertionError(f"{failed} mismatches")
    return dict(
        first_seed=first, count=count, routes=dict(routes), sha256=digest.hexdigest(), **totals
    )


def main(worker, description):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--first", type=int, default=0)
    parser.add_argument("--count", type=int, default=128)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--playback", action="store_true", help="include the player startup draws")
    parser.add_argument(
        "--connection", action="store_true", help="check the link to the next tonic entry"
    )
    parser.add_argument(
        "--middle", action="store_true", help="check the next subject in the middle voice"
    )
    parser.add_argument(
        "--continuation", action="store_true", help="check the episode after the middle entry"
    )
    parser.add_argument(
        "--cadence", action="store_true", help="check the optional two-unit cadence"
    )
    parser.add_argument(
        "--reprise", action="store_true", help="check the subject after the optional cadence"
    )
    parser.add_argument(
        "--response", action="store_true", help="check the answer in the second exposition"
    )
    parser.add_argument(
        "--resolution", action="store_true", help="check the return to the local tonic"
    )
    parser.add_argument(
        "--bass-return",
        action="store_true",
        help="include the bass subject in the second exposition",
    )
    parser.add_argument(
        "--modulation",
        action="store_true",
        help="include the change of key after the second exposition",
    )
    parser.add_argument(
        "--arrival",
        action="store_true",
        help="include the connection to the next tonic after the second exposition",
    )
    parser.add_argument(
        "--stretto", action="store_true", help="include the overlapping entries at the third tonic"
    )
    parser.add_argument(
        "--closing-exchange",
        action="store_true",
        help="include the exchange after the stretto and its optional cadence",
    )
    parser.add_argument(
        "--third-exposition",
        action="store_true",
        help="include the additional exposition for four-unit subjects",
    )
    parser.add_argument(
        "--third-episode",
        action="store_true",
        help="continue through the episode after the third exposition",
    )
    args = parser.parse_args()
    if (
        sum(
            (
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
            )
        )
        > 1
    ):
        parser.error("Choose a single checkpoint")
    if args.third_episode:
        worker = partial(worker, third_episode=True)
    if args.third_exposition:
        worker = partial(worker, third_exposition=True)
    if args.closing_exchange:
        worker = partial(worker, closing_exchange=True)
    if args.stretto:
        worker = partial(worker, stretto=True)
    if args.arrival:
        worker = partial(worker, arrival=True)
    if args.modulation:
        worker = partial(worker, modulation=True)
    if args.bass_return:
        worker = partial(worker, bass_return=True)
    if args.resolution:
        worker = partial(worker, resolution=True)
    if args.response:
        worker = partial(worker, response=True)
    if args.reprise:
        worker = partial(worker, reprise=True)
    if args.cadence:
        worker = partial(worker, cadence=True)
    if args.continuation:
        worker = partial(worker, continuation=True)
    if args.middle:
        worker = partial(worker, middle=True)
    if args.connection:
        worker = partial(worker, connection=True)
    if args.playback:
        worker = partial(worker, playback=True)
    if args.first < 0 or args.count < 1 or args.first + args.count > 65536 or args.jobs < 1:
        parser.error("Use a positive worker count and seeds between 0 and 65535")
    print(json.dumps(sweep(args.first, args.count, args.jobs, worker), indent=2, sort_keys=True))


if __name__ == "__main__":
    main(generate, __doc__)

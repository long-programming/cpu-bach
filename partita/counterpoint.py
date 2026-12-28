"""Diatonic canons and minimum-cost first-species voice leading.

Degrees are zero-based and relative to the tonic. Optimize only the voices
that have entered. No hypothetical lower parts influence the fugue opening.
"""

from functools import lru_cache
from itertools import combinations, product
from .planner import key_name

MAJOR = (0, 2, 4, 5, 7, 9, 11)
RANGES = ((5, 12), (1, 9), (-4, 5), (-10, 1))
NAMES = ("Soprano", "Alto", "Tenor", "Bass")


def semitone(degree):
    return 12 * (degree // 7) + MAJOR[degree % 7]


def major(p):
    p.scale = MAJOR
    p.score.tonic = key_name(p.root % 12)


def canon(p):
    """One-bar imitation at the octave. Each new attack must be consonant
    with the delayed line. A final response closes the canon by itself."""
    major(p)
    rhythm = p.rng.choice(
        ((24, 12, 12, 24, 24), (12, 12, 24, 24, 12, 12), (36, 12, 24, 12, 12))
    )
    previous = []
    last = 7
    for bar in range(17):
        line = []
        tick = 0
        p.bar(
            "Canon at the octave · one bar apart",
            {0: "Leader", 1: "Answer", 16: "Close"}.get(bar),
        )
        for i, length in enumerate(rhythm):
            if previous:
                p.note(1, tick, length - 1, p.pitch(previous[i] - 7), 72)
            if bar < 16:
                choices = [
                    d
                    for d in range(4, 12)
                    if not previous
                    or (semitone(d) - semitone(previous[i] - 7)) in (3, 4, 8, 9, 15, 16)
                ]
                d = p.rng.choices(
                    choices,
                    weights=[
                        1 / (1 + abs(a - last)) ** 2 if a != last else 0.14
                        for a in choices
                    ],
                )[0]
                if bar == 0 and i == 0:
                    d = 7
                line.append(d)
                p.note(0, tick, length - 1, p.pitch(d), 85 if not tick else 76)
                last = d
            tick += length
        previous = line


@lru_cache(None)
def chords():
    """All complete major-key triads within the four overlapping ranges."""
    result = set()
    for root in range(6):
        tones = {(root + d) % 7 for d in (0, 2, 4)}
        choices = [
            [n for n in range(lo, hi + 1) if n % 7 in tones] for lo, hi in RANGES
        ]
        for s, a, t, b in product(*choices):
            if not (0 < s - a <= 7 and 0 < a - t <= 7 and 0 < t - b <= 11):
                continue
            chord = (s, a, t, b)
            if {d % 7 for d in chord} == tones and sum(d % 7 == 6 for d in chord) < 2:
                result.add(chord)
    return sorted(result)


@lru_cache(None)
def layer(voice, degree, count=4, cadence=None):
    states = set()
    for chord in chords():
        if chord[voice] != degree:
            continue
        if cadence is not None and (
            chord[-1] % 7 != cadence
            or {x % 7 for x in chord} != {(cadence + d) % 7 for d in (0, 2, 4)}
        ):
            continue
        states.add(chord[:count])
    return tuple(sorted(states))


@lru_cache(50000)
def cost(old, new):
    """Forbid parallel perfect fifths and octaves. Penalize large leaps,
    static lines and similar motion in the outer parts. Smaller is better."""
    moves = [semitone(y) - semitone(x) for x, y in zip(old, new)]
    for i, j in combinations(range(len(moves)), 2):
        if moves[i] * moves[j] <= 0:
            continue
        before = (semitone(old[i]) - semitone(old[j])) % 12
        if before in (0, 7) and (semitone(new[i]) - semitone(new[j])) % 12 == before:
            return None
    return sum(2 if x == 0 else 1 + max(0, abs(x) - 2) ** 2 for x in moves) + 3 * (
        moves[0] * moves[-1] > 0
    )


def optimize(layers):
    """Backward shortest paths. Discard dead ends so a greedy walk can be
    compared on exactly the same feasible transitions and starting chord."""
    paths = [{state: (0, None) for state in layers[-1]}]
    for states in reversed(layers[:-1]):
        future = paths[-1]
        row = {}
        for old in states:
            options = [
                (c + rest, new)
                for new, (rest, _) in future.items()
                if (c := cost(old, new)) is not None
            ]
            if options:
                row[old] = min(options)
        paths.append(row)
    if not paths[-1]:
        raise ValueError("No feasible counterpoint")
    best, start = min((price, state) for state, (price, _) in paths[-1].items())
    line = [start]
    greedy = start
    baseline = 0
    for i in range(len(paths) - 1, 0, -1):
        line.append(paths[i][line[-1]][1])
        delta, greedy = min(
            (c, new) for new in paths[i - 1] if (c := cost(greedy, new)) is not None
        )
        baseline += delta
    return line, best, baseline


def plan(p, fugue):
    """Each eight-beat entry fixes one part. Other parts are free."""
    layers = []
    labels = []
    subject = [
        0,
        p.rng.choice([1, 2, 4]),
        p.rng.choice([1, 2, 3]),
        4,
        3,
        p.rng.choice([1, 2]),
        1,
        0,
    ]
    for entry in range(8):
        if fugue:
            voice = (0, 1, 2, 3, 1, 2, 0, 3)[entry]
            base = (7, 4, 0, -3)[voice]
            count = min(4, entry + 1)
            motif = subject
            name = "Answer" if voice % 2 else "Subject"
            if entry in (4, 5):
                motif = [4 - x for x in subject]
                name = "Inversion"
        else:
            voice = 0
            count = 4
            base = 7
            motif = [0]
            for _ in range(7):
                motif.append(
                    p.rng.choice(
                        [d for d in range(-2, 6) if 1 <= abs(d - motif[-1]) <= 2]
                    )
                )
            name = "Cantus"
        labels.append((name, voice))
        layers.extend(layer(voice, base + d, count) for d in motif)
    layers.extend([layer(0, 9), layer(0, 8), layer(0, 6, 4, 4), layer(0, 7, 4, 0)])
    labels.append(("Cadence", 0))
    return layers, labels


def write(p, fugue=False):
    major(p)
    layers, labels = plan(p, fugue)
    line, best, baseline = optimize(layers)
    for i, chord in enumerate(line):
        name, lead = labels[i // 8]
        if i % 4 == 0:
            label = f"{NAMES[lead]} · {name}"
            p.bar(
                f"{label} · cost {best} vs greedy {baseline}",
                name if i % 8 == 0 else None,
            )
        for voice, d in enumerate(chord):
            # Tie common tones in the accompaniment within each measure.
            if voice != lead and i % 4 and line[i - 1][voice] == d:
                continue
            beats = 1
            while voice != lead and (i + beats) % 4 and line[i + beats][voice] == d:
                beats += 1
            p.note(
                voice,
                24 * (i % 4),
                beats * 24 - 1,
                p.pitch(d),
                (88 if voice == lead else 68) + (4 if i % 4 == 0 else 0),
            )


def fugue(p):
    write(p, True)

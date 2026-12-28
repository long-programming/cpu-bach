"""Four-part mathematical counterpoint in a major key.

A vertex is a complete SATB voicing on beat one or three. An edge includes
the notes between vertices, so the search can account for the cost of a
turn, passing note or suspension when it chooses the harmony.
All pitches here are diatonic degrees relative to the tonic.
"""

from functools import lru_cache
from itertools import combinations
from typing import NamedTuple

from .counterpoint import NAMES, RANGES, chords, major, semitone

VOICES = range(4)
PAIRS = tuple(combinations(VOICES, 2))
ROMAN = ("I", "ii", "iii", "IV", "V", "vi")
SECTIONS = ("Imitation", "Inversion", "Exchange", "Return")

# Each phrase spans eight bars. Alternatives admit a different harmonic route.
# The last tonic occupies a whole bar. Indices are zero-based scale degrees.
PHRASE = (
    (0,),
    (5, 3),
    (1, 3),
    (4,),
    (0, 5),
    (2, 0),
    (3, 1),
    (4, 2),
    (5, 0),
    (3, 1),
    (0, 5),
    (1, 3),
    (3, 1),
    (4,),
    (0,),
    (4, 2),
)


class Step(NamedTuple):
    roots: tuple
    preferred: int
    figure: str
    voice: int
    direction: int


class Move(NamedTuple):
    cost: int
    kind: str
    voice: int = -1
    # Intermediate (tick, voicing) pairs relative to the departing anchor.
    changes: tuple = ()


def plan(rng):
    """Pass a five-note turn between voices. Reverse its contour and entry order."""
    # The common tone of ii and root-position V is the second degree.
    # Only soprano and tenor can surround it with both neighbours here.
    last = rng.choice((0, 2))
    first = 2 - last
    middle = [1, 3]
    rng.shuffle(middle)
    order = [first, *middle, last]
    sign = rng.choice((-1, 1))
    steps = []
    for section in range(4):
        entries = (order, order[::-1], [*middle, last, first], order)[section]
        direction = sign if section in (0, 3) else -sign
        for i, roots in enumerate(PHRASE):
            if section == 3 and i == 15:
                break
            if section == 1 and i == 14:
                roots = (5,)  # Interrupt the expected V–I with a deceptive cadence.
            voice = entries[i // 4]
            if i % 4 == 0:
                figure = "turn"
            elif i in (1, 9):
                figure = "suspend"
            elif i in (2, 10, 13):
                figure = "plain"
            else:
                figure = "flow"
                voice = rng.randrange(4)
            steps.append(Step(roots, rng.choice(roots), figure, voice, direction))
    return steps


@lru_cache(None)
def voicings(root, grounded=False, close=False):
    """Root position or first inversion. Never double the leading tone."""
    tones = {(root + k) % 7 for k in (0, 2, 4)}
    bass = {root} if grounded else {root, (root + 2) % 7}
    return tuple(
        c
        for c in chords()
        if c[-1] % 7 in bass
        and (not close or c[0] % 7 == 0)
        and {x % 7 for x in c} == tones
    )


def layers(steps):
    return [
        tuple(
            (c, root)
            for root in step.roots
            for c in voicings(root, i % 16 in (0, 13, 14), i == len(steps) - 1)
        )
        for i, step in enumerate(steps)
    ]


def replace(chord, voice, degree):
    """Return a legal single-line variation or None for a crossing/range error."""
    lo, hi = RANGES[voice]
    if not lo <= degree <= hi:
        return None
    if voice > 0 and chord[voice - 1] <= degree:
        return None
    if voice < 3 and chord[voice + 1] >= degree:
        return None
    return chord[:voice] + (degree,) + chord[voice + 1 :]


def parallel(a, b):
    for i, j in PAIRS:
        if (b[i] - a[i]) * (b[j] - a[j]) > 0:
            interval = (semitone(a[i]) - semitone(a[j])) % 12
            if (
                interval in (0, 7)
                and (semitone(b[i]) - semitone(b[j])) % 12 == interval
            ):
                return True
    return False


@lru_cache(None)
def motion(a, b):
    """Reject overlaps, exposed outer perfects, tritone leaps and parallels."""
    if any(a[i] < b[i + 1] or b[i] < a[i + 1] for i in range(3)):
        return None
    jumps = [semitone(y) - semitone(x) for x, y in zip(a, b)]
    if any(abs(d) == 6 or abs(d) > (7 if v < 3 else 12) for v, d in enumerate(jumps)):
        return None
    similar = jumps[0] * jumps[3] > 0
    if (
        similar
        and abs(jumps[0]) > 2
        and (semitone(b[0]) - semitone(b[3])) % 12 in (0, 7)
    ):
        return None
    if parallel(a, b):
        return None
    # Bass leaps of fourths and fifths supply harmonic direction.
    return 4 * similar + sum(
        3 if d == 0 else max(0, abs(d) - (5 if v == 3 else 2)) ** 2
        for v, d in enumerate(jumps)
    )


def suspensions(a, b):
    """Hold a prepared upper voice over the bass, then resolve down one step."""
    result = []
    for v in range(3):
        if a[v] != b[v] + 1:
            continue
        held = replace(b, v, a[v])
        if not held or parallel(a, held):
            continue
        before = (semitone(a[v]) - semitone(a[3])) % 12
        tension = (semitone(a[v]) - semitone(b[3])) % 12
        after = (semitone(b[v]) - semitone(b[3])) % 12
        if before in (0, 3, 4, 7, 8, 9) and (tension, after) in (
            (5, 4),
            (5, 3),
            (11, 9),
            (10, 9),
            (10, 8),
            (2, 0),
            (1, 0),
        ):
            result.append((v, held))
    return result


def options(a, b, price, figure, direction):
    if figure == "turn":
        # Upper neighbour, return, lower neighbour, return (or its inversion).
        turns = []
        for v in VOICES:
            if a[v] != b[v]:
                continue
            first = replace(a, v, a[v] + direction)
            last = replace(a, v, a[v] - direction)
            if first and last and not parallel(last, b):
                turns.append(Move(price, "Turn", v, ((12, first), (24, a), (36, last))))
        return tuple(turns)
    if figure == "suspend":
        # The next edge is plain. Its first beat belongs to this resolution.
        return tuple(
            Move(price, "Suspension", v, ((48, held), (72, b)))
            for v, held in suspensions(a, b)
        )
    if figure == "plain":
        return (Move(price, "Chord"),)
    moves = []
    for v in VOICES:
        delta = b[v] - a[v]
        if abs(delta) == 2:
            middle = replace(a, v, a[v] + delta // 2)
            if middle and not parallel(middle, b):
                moves.append(Move(price, "Passing", v, ((24, middle),)))
        elif delta == 0:
            for sign in (direction, -direction):
                middle = replace(a, v, a[v] + sign)
                if middle and not parallel(middle, b):
                    moves.append(Move(price + 2, "Neighbour", v, ((24, middle),)))
    return tuple(moves) or (Move(price + 6, "Chord"),)


@lru_cache(96)
def transitions(left, right, figure, direction):
    """Cache the sparse legal transitions for repeated phrases and new seeds."""
    edges = []
    for state in right:
        b, root = state
        for old in left:
            a, prior = old
            if prior == root:
                continue
            if prior == 4 and root == 0 and a[0] % 7 == 6 and b[0] != a[0] + 1:
                continue
            price = motion(a, b)
            if price is None:
                continue
            for move in options(a, b, price, figure, direction):
                edges.append((old, state, move))
    return tuple(edges)


def solve(steps, rows):
    """Exact shortest path. Ties retain the first candidate in stable order.

    A preferred root is worth five points, a featured voice three. Turns
    must be in the specified voice. A suspension reserves the next beat,
    guaranteed available because the following edge is plain.
    """
    costs = {state: 0 for state in rows[0]}
    links = []
    for i, step in enumerate(steps[:-1]):
        future = {}
        parent = {}
        direction = step.direction if step.figure in ("turn", "flow") else 0
        edges = transitions(rows[i], rows[i + 1], step.figure, direction)
        for old, state, move in edges:
            if step.figure == "turn" and move.voice != step.voice:
                continue
            subtotal = costs.get(old)
            if subtotal is None:
                continue
            miss = move.voice >= 0 and move.voice != step.voice
            arrival = 5 * (state[1] != steps[i + 1].preferred)
            value = subtotal + arrival + move.cost + 3 * miss
            if state not in future or value < future[state]:
                future[state] = value
                parent[state] = (old, move)
        if not future:
            raise ValueError(f"No legal counterpoint at half-bar {i + 1}")
        costs = future
        links.append(parent)
    state = min(costs, key=costs.get)
    total = costs[state]
    path, moves = [state], []
    for parent in reversed(links):
        state, move = parent[state]
        path.append(state)
        moves.append(move)
    return path[::-1], moves[::-1], total


def realize(path, moves):
    """Expand the optimized moves and tie common pitches across the bar line."""
    events = {48 * i: c for i, (c, _) in enumerate(path)}
    for i, move in enumerate(moves):
        for tick, chord in move.changes:
            # Shorten the first pair of notes in the exchange.
            if move.kind == "Turn" and i // 16 == 2:
                tick = {12: 6, 24: 12, 36: 24}[tick]
            events[i * 48 + tick] = chord

    attacks = [[] for _ in VOICES]
    for tick, chord in sorted(events.items()):
        for v, d in enumerate(chord):
            if not attacks[v] or attacks[v][-1][1] != d:
                attacks[v].append((tick, d))
    return attacks


def write(p):
    major(p)
    steps = plan(p.rng)
    path, moves, total = solve(steps, layers(steps))
    attacks = realize(path, moves)
    bars = [[] for _ in range((len(path) + 1) // 2)]
    for v, line in enumerate(attacks):
        for j, (tick, d) in enumerate(line):
            stop = line[j + 1][0] if j + 1 < len(line) else len(bars) * 96
            i = tick // 48
            lead = i < len(moves) and moves[i].voice == v
            if i and moves[i - 1].kind == "Suspension":
                lead = moves[i - 1].voice == v
            accent = 6 if tick % 96 == 0 else 3 if tick % 24 == 0 else 0
            bars[tick // 96].append(
                (v, tick % 96, stop - tick - 1, p.pitch(d), 70 + accent + 12 * lead)
            )
    for bar, notes in enumerate(bars):
        i = 2 * bar
        harmony = " → ".join(ROMAN[r] for _, r in path[i : i + 2])
        features = []
        if i and moves[i - 1].kind == "Suspension":
            features.append(moves[i - 1])
        features.extend(
            m for m in moves[i : i + 2] if m.voice >= 0 and m.kind != "Suspension"
        )
        detail = " · ".join(f"{NAMES[m.voice]} {m.kind.lower()}" for m in features)
        if bar == len(bars) - 1:
            detail = f"Cadence · cost {total}"
        p.bar(
            harmony + (" · " + detail if detail else ""),
            SECTIONS[bar // 8] if bar % 8 == 0 else None,
        )
        for note in notes:
            p.note(*note)

"""Choose simultaneous pitches against one or more established parts.

This search considers two ways into each harmony. Each way gets two new
continuations. Retain both continuations of the better parent, committing
that parent to the score. Only one harmony of lookahead is needed.
"""

from dataclasses import dataclass

from .harmony import chord_role, diatonic
from .melody import DEGREES, sign
from .voicing import movement_key


@dataclass
class Texture:
    chords: tuple
    keys: tuple
    registers: tuple
    flags: int
    minor: int = 0


def intervals(pitch, column):
    """Which parts form unisons, fourths and fifths with this pitch?

    Compound intervals count too. A tritone belongs to both perfect
    interval tests here, and the direction is measured from the outer part.
    """
    unison = fourth = fifth = 0
    if pitch > 0:
        for v, n in enumerate(column):
            if n <= 0:
                continue
            gap = max(0, 48 + pitch - n) % 12
            if gap == 0:
                unison |= 1 << v
            if gap in (5, 6):
                fourth |= 1 << v
            if gap in (6, 7):
                fifth |= 1 << v
    return unison, fourth, fifth


def vertical_cost(column, previous, chord, key):
    """Parallel intervals, doublings, missing tones and bass placement."""
    cost = 0
    for part, mask in ((0, 14), (-1, ~(1 << (len(column) - 1)))):
        current = intervals(column[part], column)
        cost += 64 * sum(bool(a & b & mask) for a, b in zip(previous[part], current))
    roles = [chord_role(n, chord) for n in column]
    bass = roles[-1]
    if bass == 3:
        cost += 8
    elif bass == 2 and not chord & 16:
        cost += 4
    doubled = {role for role in roles if roles.count(role) > 1}
    leading = chord_role((key & 15) + 11, chord)
    if leading and leading in doubled:
        cost += 64
    if 4 in doubled:
        cost += 64
    if bass == 2 and roles[0] in doubled:
        cost -= 4
    seventh = bool(chord & 64)
    required = {2, 4} if seventh else {1, 2}
    if not required.issubset(roles):
        cost += 32
    if 3 not in roles:
        cost += 4
    complete = {1, 2, 3, 4} if seventh else {1, 2, 3}
    if bass != 1 and set(roles) != complete:
        cost += 4
    return cost


def motion_score(row, d, pitch, key, voice):
    """Patterns in the last three diatonic movements.

    Descending differences reach the zero padding of the pitch table.
    """
    root = key & 15
    a, b, c, t = (DEGREES[(n - root) % 12] for n in row[d - 3 : d] + [pitch])
    last = max(0, t - c)
    score = 8 if last == max(0, b - a) else 0
    if c - b == last == 1:
        score += 8
    if pitch == row[d - 2]:
        score -= 8 if voice in (0, 3) else 4
    return score


def continuations(p, rows, d, fixed, saved):
    """Rank simultaneous arrivals at boundary d (0x1fb34)."""
    low = len(rows) - 1
    prior = [row[d - 1] for row in rows]
    previous = [intervals(n, prior) for n in (prior[0], prior[-1])]
    chord = p.chords[d]
    old_chord = p.chords[d - 1]
    spacing = (32 if p.flags & 64 else 48) // len(rows)
    scores = [-999, -999]
    steps = [0] * len(rows)
    column = [0] * len(rows)

    def visit(v, total):
        key, p.minor = movement_key(chord, p.keys[d], p.minor)
        before, p.minor = movement_key(old_chord, p.keys[d - 1], p.minor)
        scale = (0x9AD, 0xAAD, 0x5AD)[p.minor] if key & 32 else 0xAB5
        old = prior[v]
        locked = fixed[v] if p.flags & 2 and fixed[v] > 0 else None
        limit, degree = 12, -8
        if not p.flags & 2 and v < low and low >= 4:
            limit, degree = old - diatonic(old, -5, key, p.minor), -6
        if locked and abs(locked - old) > 12:
            limit, degree = 24, -15
        outer = v in (0, low)
        prev_degree = DEGREES[(old - (before & 15)) % 12]
        seventh = (old - (old_chord & 15)) % 12 == (6 if old_chord & 16 else 10)
        for delta in range(-limit, limit + 1):
            pitch = old + delta
            step = degree
            if scale & (1 << (max(0, 12 + pitch - (key & 15)) % 12)):
                degree += 1
                step += 1
            elif degree > 0:
                step += 1
            if not 12 <= pitch <= 60:
                continue
            if locked:
                if pitch != locked:
                    continue
            elif not chord_role(pitch, chord):
                continue
            score = total
            if v:
                gap = column[v - 1] - pitch
                if gap <= 0:
                    if not locked:
                        continue
                    score -= 64
                if v < low and delta < 0 and gap > spacing:
                    if not locked:
                        continue
                    score -= 64
            if v < low and not p.flags & 2 and prior[v + 1] > pitch:
                continue
            if not locked and not delta and (chord == old_chord or outer and not p.flags & 1):
                continue
            if prev_degree == 6 and step != 1:
                score -= 36 if outer else 4
            if prev_degree == 3 and step != -1:
                score -= 8 if outer else 4
            if seventh and step != -1:
                score -= 16
            if d > 2:
                score += motion_score(rows[v], d, pitch, key, v)
            if abs(delta) == 6:
                score -= 16
            score -= abs(delta) * (1 if v else 2)
            score -= max(0, abs(pitch - p.registers[v]) - 6)
            rows[v][d] = column[v] = pitch
            # Unfilled inner voices are silent until the recursive call.
            # The bass retains its prepared boundary even on a dead end.
            for lower in rows[v + 1 : low]:
                lower[d] = 0
            steps[v] = step
            if v < low:
                visit(v + 1, score)
                continue
            if d >= len(p.chords) - 2 and not locked and chord_role(pitch, chord) != 1:
                continue
            score -= vertical_cost(column, previous, chord, key)
            if sign(steps[0]) == -sign(steps[low]):
                score += 2
            if score > scores[0]:
                scores[1], saved[1] = scores[0], saved[0]
                scores[0], saved[0] = score, tuple(column)
            elif score > scores[1]:
                scores[1], saved[1] = score, tuple(column)

    visit(0, 0)
    return tuple(scores), saved[0], saved[1]


def arrange(p, rows, observe=None, saved=None):
    """0x1f72c. Mutate the working rows and report whether the last chord was reached."""
    if saved is None:
        saved = [(0,) * len(rows)] * 2
    parents = [tuple(row[0] for row in rows)] * 2
    scores = (0, 0)
    for d in range(1, len(p.chords)):
        fixed = [row[d] for row in rows]
        paths = []
        for pitches in parents:
            for row, n in zip(rows, pitches):
                row[d - 1] = n
            trial = continuations(p, rows, d, fixed, saved)
            if observe:
                observe(trial, p.minor)
            paths.append(trial)
        winner = 0 if scores[0] + paths[0][0][0] > scores[1] + paths[1][0][0] else 1
        for row, n in zip(rows, parents[winner]):
            row[d - 1] = n
        scores, *parents = paths[winner]
        if scores[0] == -999:
            return False
    for row, n in zip(rows, parents[0]):
        row[-1] = n
    return True

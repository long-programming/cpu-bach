"""Depth-first harmonic planning independent of the ARM representation.

The caller supplies its vocabulary, edge weights, musical constraints and
incumbents. At a voicing boundary the generator yields the current grade
with the candidate path in the mutable state.
"""

from dataclasses import dataclass

from .harmony import chord_role
from .voicing import half


def relative(chord, key):
    return (chord & 0xFFF0) | (((chord & 15) - (key & 15)) % 12)


def absolute(chord, key):
    return (chord & 0xFFF0) | (((chord & 15) + (key & 15)) % 12)


def fifths(key):
    root = (key & 15) + (3 if key & 32 else 0)
    return (7 * root) % 12


def motion(a, b, key):
    # The pitch-class lookup has zero padding on the negative side.
    degrees = (0, 0, 1, 2, 2, 3, 3, 4, 5, 5, 6, 6)
    return max(0, degrees[relative(b, key) & 15] - degrees[relative(a, key) & 15])


@dataclass
class Plan:
    home: int
    end: int
    goal: int
    period: int
    mask: int
    flags: int
    style: int
    costs: tuple
    fixed: tuple
    vocabulary: tuple
    destinations: tuple
    pivots: tuple
    focus: int
    callback: bool


@dataclass
class State:
    chords: list
    keys: list
    edges: list
    grades: list
    floors: list
    best: int
    winner: tuple
    slot: int
    values: list
    options: list
    tags: list
    leaves: int
    stop: bool
    visits: int = 0

    def accept(self, p, score):
        if score > self.best:
            self.best = score
            self.winner = tuple(row.copy() for row in (self.chords, self.keys, self.edges))
            for i in range(p.end + 1):
                self.floors[i] = max(self.floors[i], self.grades[i] - 32)
        if p.focus != -1 and score > self.values[self.slot]:
            self.values[self.slot] = score
            self.tags[self.slot] = self.keys[p.focus]


def search(p, s, depth, initial, established):
    """0x214d4. Iterate to exhaustion, handling optional voicing callbacks."""
    end = p.end
    cadence = p.goal & 15 == 0
    restricted = (p.flags | p.style) & 2048
    hold, change, _, _, adjacent, alternate = p.costs

    def visit(d, score, settled):
        s.visits += 1
        if s.stop:
            return
        exhaustive = p.callback or (p.flags & 2 and end <= 8 and s.leaves <= 100)
        if not exhaustive and s.floors[d] > score:
            return
        s.grades[d] = score
        key, chord = s.keys[d - 1], s.chords[d - 1]
        mode = int(bool(key & 32))
        rel = relative(chord, key)
        entry = p.vocabulary[mode].get(rel)
        if entry is None:
            return
        index, routes = entry
        if cadence and d >= end:
            if key != p.home or (d == end and rel & 15 != 7) or (d > end and index):
                return
        if d > end:
            if key != p.home or (p.goal > 0 and rel != p.goal):
                return
            s.leaves += 1
            if p.callback:
                yield score
            s.accept(p, score)
            return
        if d > end - 2 and key != p.home:
            if d > 2 and (p.goal != -1 or end > 3):
                return
            if (fifths(key) - fifths(p.home)) % 12 not in (0, 1, 11):
                return
        if index == 0 and (d < 2 or s.keys[d - 2] == key):
            settled = True

        if p.mask & (1 << (d % p.period)) or (cadence and d >= end - 1):
            for slot, (move, weight) in enumerate(routes):
                if move == -1 or (move & 80 == 80 and not p.style & 2):
                    break
                if move == 71 and (d < end - 2 or not cadence):
                    move = 7
                candidate = absolute(move, key)
                if p.flags & 256 and candidate & 80 == 80:
                    continue
                if d == p.focus:
                    s.slot = slot
                    s.options[slot] = candidate
                if p.flags & 2 and any(n > 0 and not chord_role(n, candidate) for n in p.fixed[d]):
                    continue
                if not (settled and d < end - 1 and not restricted):
                    if candidate & 64 and move not in (71, 123) and candidate & 48 != 32:
                        continue
                if weight < -900:
                    continue
                value = score + weight
                if d > 1 and s.chords[d - 2] == candidate:
                    value -= 128
                if d > 2:
                    a, b = s.chords[d - 3 : d - 1]
                    last = motion(chord, candidate, key)
                    if last == motion(a, b, key):
                        value += 6 * alternate
                    if last == motion(b, chord, key):
                        value += 2 * adjacent

                s.chords[d], s.keys[d], s.edges[d] = candidate, key, index * 16 + slot
                yield from visit(d + 1, value, settled)
                if not settled or (restricted and key == p.home):
                    continue
                for offset in p.destinations[mode]:
                    dest = absolute(offset, key)
                    pivot = relative(candidate, dest)
                    if pivot not in p.pivots[int(bool(dest & 32))]:
                        continue
                    if restricted and dest != p.home:
                        continue
                    s.keys[d] = dest
                    if pivot == 0:
                        value -= 100
                    yield from visit(d + 1, value + 4 * (change - 4), False)

        if d < end:
            if d == p.focus:
                s.slot = 8
                s.options[8], s.tags[8] = chord, key
            s.chords[d], s.keys[d], s.edges[d] = chord, key, -1
            yield from visit(d + 1, score - 4 * (hold - 4), settled)

    yield from visit(depth, initial, established)


def project(values, options, tags, previous, keys):
    """Reduce nine candidate branches to a best chord per pitch class."""
    grades = [-9999] * 12
    chords, labels = list(previous), list(keys)
    for score, chord, key in zip(values, options, tags):
        for pc in range(12):
            if score > grades[pc] and chord_role(pc + 12, chord):
                grades[pc], chords[pc], labels[pc] = score, chord, key
    return grades, chords, labels


def preferences(rng, flags, kind):
    """0x20f24. Always consume eight draws, even for overwritten entries."""
    p = [8 * rng.draw(3) for _ in range(8)]
    if flags & 256:
        p[4:6] = [-999, -16]
    if kind == 3:
        p[2] = 0
    return p


def distance(first, second):
    """0x22124. Sum nearest distances for tones missing on either side."""
    a, b = ({pc for pc in range(12) if chord_role(pc + 12, chord)} for chord in (first, second))
    total = 0
    for source, target in ((a, b), (b, a)):
        for pc in source - target:
            for gap in range(1, 6):
                if (pc + gap) % 12 in target or max(0, pc - gap) in target:
                    total += gap
                    break
    return total


def weight(source, target, row, column, flags, p):
    """0x211a0. The source is from the major row even for a minor target."""
    value = row * (p[0] - 4) - half(column * (p[1] - 8))
    if target & 16:
        value += p[4]
    if target & 64:
        value += p[5]
        if flags & 256 and target != 71:
            value = -999
    if flags & 128:
        value -= 16 * distance(source, target)
    return value

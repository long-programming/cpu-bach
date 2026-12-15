"""Independent four-part voicing search. No ARM or image dependencies.

A passage has already been assigned harmony, motion instructions and groups.
Rows are signed pitches, one byte per tick. The search updates them in place.
"""

from dataclasses import dataclass, field
from functools import lru_cache

from .harmony import chord_role, contour, diatonic


def movement_key(chord, key, minor):
    """Scale for movement out of the preceding harmony (0x36b68)."""
    root = chord & 15
    # Add one octave on underflow. With a missing key (-1) that can
    # still leave a negative interval, which is not a secondary dominant.
    interval = root - (key & 15)
    rel = (chord & 0xFFF0) | (interval + 12 if interval < 0 else interval)
    if not chord & 64 or rel in (0x47, 0x7B) or chord & 48 == 32:
        return key, minor
    destination = (root + (1 if rel & 16 else 5)) % 12
    if rel in (0x44, 0x49, 0x4B, 0x78, 0x71, 0x73):
        return destination | 32, 1
    return destination, minor


@lru_cache(maxsize=512)
def members(chord):
    # Ordered 1..12, with C last. Order matters when two paths tie.
    return tuple(p for p in range(1, 13) if chord_role(p, chord))


def snap(pitch, chord):
    """Nearest chord tone, attempting the lower pitch first on ties."""
    if not 0 <= chord < 256:
        raise ValueError(f"No mask for {chord}")
    choices = members(chord)
    for distance in range(7):
        for p in (pitch - distance, pitch + distance):
            if p >= 0 and (min(127, p) - 1) % 12 + 1 in choices:
                return p, distance
    raise ValueError(f"No chord tone near {pitch} in {chord}")


def half(n):
    return n // 2 if n >= 0 else -((-n) // 2)


@dataclass
class Passage:
    width: int
    key: int
    minor: int
    chords: tuple
    keys: tuple
    registers: tuple
    offsets: tuple
    steps: tuple
    second: tuple
    groups: tuple
    opening: tuple
    entries: tuple
    distance_cost: int
    doubling_cost: int
    contour_weight: int
    preserve: bool
    ascending: bool


@dataclass
class Best:
    scores: list = field(default_factory=lambda: [-9999] * 3)
    weakest: int = 0
    saved: dict = field(default_factory=dict)
    calls: int = 0
    leaves: int = 0

    def consider(self, score, rows):
        self.leaves += 1
        slot = self.weakest
        if score > self.scores[slot]:
            self.scores[slot] = score
            self.saved[slot] = tuple(tuple(row) for row in rows)
            self.weakest = self.scores.index(min(self.scores))


def search(p, rows, score=0, best=None):
    """0x234fc. Chords and local keys start at the first unit of the window.

    Depth zero retains its prepared notes. Each branch advances one whole
    harmonic unit. The workspace intentionally survives sibling branches.
    """
    if best is None:
        best = Best()
    width = p.width
    minor = p.minor
    scale = None

    def visit(d, value):
        nonlocal minor, scale
        best.calls += 1
        if d == len(p.chords):
            if p.contour_weight:
                grid = [row[::width] for row in rows]
                value += p.contour_weight * contour(grid, p.entries, p.key, p.ascending)
            best.consider(value, rows)
            return
        chord = p.chords[d]
        t = d * width
        if d:
            scale, minor = movement_key(p.chords[d - 1], p.keys[d - 1], minor)
            if chord == -1:
                return
            for v, row in enumerate(rows):
                step = p.steps[v][d]
                if abs(step) < 98:
                    i = t - 1
                    while i >= 0 and row[i] <= 0:
                        i -= 1
                    if i < 0:
                        raise ValueError(f"Missing earlier pitch for voice {v}")
                    pitch = diatonic(row[i], step, scale, minor)
                    row[t], delta = snap(pitch, chord)
                    value -= 4 * p.distance_cost * delta
                    for earlier in rows[:v]:
                        # A tie (-1) passes the nonzero test at 0x237f8.
                        # Its signed index reads the zero before the pitch
                        # class map, so it doubles C even if another note is held.
                        if earlier[t] and max(0, earlier[t]) % 12 == row[t] % 12:
                            value -= 4 * p.doubling_cost
                elif not p.preserve:
                    row[t] = 0
                extra = p.second[v][d]
                if abs(extra) < 98:
                    initial = next((x for x in row[t : t + width] if x > 0), row[t + width - 1])
                    pitch = diatonic(initial, extra, scale, minor)
                    row[t + 1], delta = snap(pitch, chord)
                    value -= 4 * p.distance_cost * delta

        original = [row[t] for row in rows]
        advanced = False
        for v, row in enumerate(rows):
            step = p.steps[v][d]
            if step == 99 and d and not p.preserve:
                row[t] = 0
            if step != -99:
                continue
            if original[v] > 0 and (d or v > 1 or abs(p.opening[v]) <= 1):
                continue
            for pc in members(chord):
                if d or chord_role(pc, chord) != 1:
                    if any(
                        i != v and other[t] > 0 and (other[t] - pc) % 12 == 0
                        for i, other in enumerate(rows)
                    ):
                        continue
                target = p.registers[v] - p.offsets[v]
                if d >= 2 and p.groups[v][d - 2] == p.groups[v][d]:
                    previous = row[t - 2 * width]
                    if previous > 0:
                        target += half(previous - p.registers[v])
                pitch = pc
                while pitch < 12 or (pitch < target and pitch <= 48):
                    pitch += 12
                row[t] = pitch
                visit(d + 1, value)
                advanced = True
        if not advanced:
            visit(d + 1, value)

    visit(0, score)
    return best, scale, minor

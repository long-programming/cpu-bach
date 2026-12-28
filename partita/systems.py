"""Original, deterministic composition systems. All scheduling uses integer ticks."""

from random import Random

from . import counterpoint, invention
from .music import Note, Score
from .planner import MINOR, NAMES, key_name

MAJOR = (0, 2, 4, 5, 7, 9, 11)
MINOR_SCALE = (0, 2, 3, 5, 7, 8, 10)


def degree(root, scale, step):
    octave, slot = divmod(step, len(scale))
    return root + 12 * octave + scale[slot]


class Piece:
    """Each bar has its own explanation. Voices are monophonic MIDI channels."""

    def __init__(self, mode, seed):
        self.rng = Random(seed)
        self.root = self.rng.randrange(57, 66)
        self.scale = self.rng.choice((MAJOR, MINOR_SCALE))
        tonic = key_name(self.root % 12 + (MINOR if self.scale == MINOR_SCALE else 0))
        self.score = Score(mode, seed, [], [], [], tonic)

    def pitch(self, step):
        return degree(self.root, self.scale, step)

    def bar(self, explanation, section=None):
        self.offset = self.score.total
        if section:
            self.score.sections.append((len(self.score.decisions), section))
        self.score.decisions.append(explanation)

    def note(self, voice, tick, length, pitch, velocity):
        self.score.notes.append(
            Note(self.offset + tick, voice, pitch, length, velocity)
        )


# A cadence is imposed at each phrase end. Elsewhere repeated
# entries in each row are integer transition weights for the next state.
HARMONY = (
    (3, 3, 4, 5, 5, 1),
    (4, 4, 4, 6),
    (5, 5, 3),
    (0, 1, 4, 4),
    (0, 0, 0, 5, 2),
    (1, 1, 3, 4),
    (0, 2),
)
MOTION = {
    -2: (1, 1, 2, 0),
    -1: (-1, -1, 1, 1, -2, 0),
    0: (-1, 1, 2, -2),
    1: (1, 1, -1, -1, 2, 0),
    2: (-1, -1, -2, 0),
}


def markov(p):
    """Two chains couple harmonic transitions to a contour with short memory."""
    rng = p.rng
    chord, motion, lead = 0, rng.choice((-1, 1)), rng.randrange(5, 10)
    for bar in range(32):
        measure = bar % 8
        old = chord
        chord = (
            0
            if measure in (0, 7)
            else 4
            if measure == 6
            else rng.choice(HARMONY[chord])
        )
        roots = [NAMES[p.pitch(d) % 12] for d in (old, chord)]
        p.bar(
            f"{roots[0]} → {roots[1]} · "
            + ("Cadence" if measure >= 6 else "Weighted step"),
            f"Phrase {bar // 8 + 1}" if not measure else None,
        )
        if bar == 31:
            for v, d in enumerate((7, 2, -7)):
                p.note(v, 0, 94, p.pitch(d), 76 - 7 * v)
            break
        # Strong beats seek the closest chord member. Weak beats walk freely.
        for beat in range(4):
            pulse = rng.choice(((24,), (12, 12), (12, 12), (18, 6)))
            t = 24 * beat
            for length in pulse:
                motion = rng.choice(MOTION[motion])
                lead = max(3, min(13, lead + motion))
                if t % 48 == 0:
                    lead = min(
                        (d for d in range(3, 14) if (d - chord) % 7 in (0, 2, 4)),
                        key=lambda d: abs(d - lead),
                    )
                p.note(0, t, length - 1, p.pitch(lead), 84 if t % 24 == 0 else 69)
                t += length
            p.note(
                1,
                beat * 24 + 12,
                10,
                p.pitch(chord + (2, 4, 2, 4)[beat] - 7 * int(chord >= 3)),
                54,
            )
        for t, d in ((0, chord - 7), (48, chord - 10)):
            p.note(2, t, 44, p.pitch(d), 65)


def evolve(row, rule):
    """Elementary binary cellular automaton on a ring."""
    return tuple(
        (rule >> (4 * row[i - 1] + 2 * x + row[(i + 1) % len(row)])) & 1
        for i, x in enumerate(row)
    )


def cellular(p):
    rng = p.rng
    rule = rng.choice((30, 54, 90, 110, 150))
    initial = tuple(rng.randrange(2) for _ in range(15)) + (1,)
    row = initial
    for bar in range(32):
        if not any(row):
            row = initial
        root = (0, 5, 3, 4, 0, 3, 4, 0)[bar // 4]
        detail = "Closing chord" if bar == 31 else f"{sum(row)} live cells"
        p.bar(f"Rule {rule} · {detail}", f"Rule {rule}" if bar == 0 else None)
        if bar == 31:
            for v, d in enumerate((7, 2, -7)):
                p.note(v, 0, 93, p.pitch(d), 64 - v * 4)
            break
        # Each live cell gates a pulse. Adjacent cells determine register and accent.
        for i, x in enumerate(row):
            if x:
                shape = 2 * row[i - 1] + row[(i + 1) % 16]
                p.note(
                    0,
                    i * 6,
                    5,
                    p.pitch(root + (4, 7, 9, 11)[shape]),
                    82 if i % 4 == 0 else 64,
                )
        for beat in range(4):
            count = sum(row[4 * beat : 4 * beat + 4])
            if count:
                p.note(
                    1,
                    24 * beat,
                    19,
                    p.pitch(root + (0, 2, 4, 2, 0)[count]),
                    48 + 4 * count,
                )
        p.note(2, 0, 90, p.pitch(root - 7), 58)
        row = evolve(row, rule)


def pulses(hits, steps, phase):
    """Distribute hits as evenly as possible around a rotated cycle."""
    return [i for i in range(steps) if ((i - phase) * hits) % steps < hits]


def euclidean(p):
    patterns = [
        p.rng.choice(options) for options in ((5, 7, 9), (3, 5), (3, 4), (2, 3))
    ]
    phases = [p.rng.randrange(16) for _ in range(3)] + [0]
    for bar in range(32):
        section = bar // 8
        chord = (0, 5, 3, 4, 0, 3, 4, 0)[bar // 4]
        counts = patterns[:]
        counts[0] += (0, 2, 1, 0)[section]
        p.bar(
            "16 steps · " + " / ".join(map(str, counts)) + " hits",
            ("Pulse", "Rotation", "Overlap", "Return")[section]
            if bar % 8 == 0
            else None,
        )
        for v, hits in enumerate(counts):
            phase = (
                phases[v] + (bar // 2) * (1, -1, 2, 0)[v]
                if section in (1, 2)
                else phases[v]
            )
            offsets = pulses(hits, 16, phase)
            for j, i in enumerate(offsets):
                contour = (
                    (7, 9, 11, 9),
                    (4, 2, 4, 0),
                    (0, -3, 0, 2),
                    (-7, -7, -10, -7),
                )[v]
                pitch = p.pitch(chord + contour[(j + bar // 4) % 4])
                gap = (offsets[j + 1] if j + 1 < hits else 16) - i
                p.note(
                    v,
                    6 * i,
                    min(6 * gap - 1, (7, 10, 15, 22)[v]),
                    pitch,
                    79 - 6 * v + (8 if i % 4 == 0 else 0),
                )


def subdivide(left, right, depth, bends):
    """Return 2**depth points, excluding the right boundary shared with the next span."""
    if not depth:
        return [left]
    bend = bends[depth - 1]
    mid = (left + right) // 2 + bend
    return subdivide(left, mid, depth - 1, bends) + subdivide(
        mid, right, depth - 1, bends
    )


def fractal(p):
    bends = [p.rng.choice((-1, 0, 1)) for _ in range(5)] + [p.rng.choice((-3, 3))]
    line = subdivide(0, 0, 6, bends)
    # Displace the slower echo by one bar, keeping the outer line intact.
    echo = p.rng.choice((-8, 8))
    # The two inner parts play the same construction at coarser resolutions.
    for bar in range(32):
        section, measure = divmod(bar, 8)
        shape = ("Original", "Inversion", "Mirror", "Return")[section]
        p.bar(f"{shape} · subdivisions 8 / 4 / 2", shape if not measure else None)
        for v, rate in enumerate((8, 4, 2)):
            step = 96 // rate
            for i in range(rate):
                pos = (8 * measure + i * (8 // rate) + (echo if v == 1 else 0)) % 64
                value = line[-pos if section == 2 else pos]
                if section == 1:
                    value = -value
                d = (7, 2, -3)[v] + value
                if bar == 31 and i >= rate // 2:
                    if i == rate // 2:
                        p.note(v, 48, 46, p.pitch((7, 2, -7)[v]), 68 - 6 * v)
                    break
                p.note(
                    v, i * step, step - 1, p.pitch(d), 73 - v * 7 + (7 if i == 0 else 0)
                )
        if bar % 2 == 0:
            bass = -14 if bar == 30 else -14 + line[8 * measure] // 2
            p.note(3, 0, 180, p.pitch(bass), 49)


def stochastic(p):
    """Independent random events in four moving bands, with a density envelope."""
    rng = p.rng
    p.score.tonic = "Axis " + NAMES[p.root % 12]
    direction = rng.choice((-1, 1))
    for bar in range(32):
        # A widening, then contracting distribution of pitch, duration and intensity.
        rise = min(bar, 31 - bar)
        width = 1 + rise // 3
        chance = 16 + rise * 5
        center = p.root + direction * (rise - 7)
        p.bar(
            f"Density {chance}% · spread ±{width}",
            {0: "Gathering", 8: "Expansion", 16: "Contraction", 24: "Dissolving"}.get(
                bar
            ),
        )
        for v in range(4):
            t = 0
            while t < 96:
                if rng.randrange(100) >= chance and (t or v != 3):
                    t += 6
                    continue
                # Two uniform draws give a triangular pitch distribution.
                shift = rng.randrange(width + 1) - rng.randrange(width + 1)
                pitch = center + (16, 6, -4, -14)[v] + shift
                steps = min((96 - t) // 6, 1 + rng.randrange(1 + (16 - rise) // 3))
                p.note(v, t, 6 * steps - 1, pitch, 39 + rise * 3 + rng.randrange(16))
                t += 6 * steps


def bell(step, side, rank):
    """First or second tonic-triad degree strictly above or below the moving voice."""
    while rank:
        step += side
        if step % 7 in (0, 2, 4):
            rank -= 1
    return step


def tintinnabuli(p):
    rng = p.rng
    for phrase in range(6):
        side = rng.choice((-1, 1))
        height = rng.randrange(3, 8)
        rank = rng.choice((1, 1, 2))
        sign = 1 if phrase % 2 == 0 else -1
        for measure in range(4):
            label = ("Above" if side > 0 else "Below") + f" · triad position {rank}"
            p.bar(label, f"Arc {phrase + 1}" if measure == 0 else None)
            for beat in range(3):
                pos = measure * 3 + beat
                step = sign * (height * min(pos, 11 - pos) // 5)
                if phrase == 5 and pos >= 9:
                    if pos == 9:
                        p.note(0, 0, 70, p.root, 60)
                        p.note(1, 0, 70, p.pitch(bell(0, side, rank)), 50)
                    break
                p.note(0, 24 * beat, 23, p.pitch(step), 65 + int(beat == 0) * 6)
                p.note(
                    1,
                    24 * beat,
                    22,
                    p.pitch(bell(step, side, rank)),
                    52 + int(beat == 0) * 5,
                )
            p.note(2, 0, 70, p.root - 24, 42)


def row_form(row, kind, transpose):
    """The first pitch class anchors inversion. Retrograde reverses the result."""
    values = [(transpose + (2 * row[0] - n if "I" in kind else n)) % 12 for n in row]
    return values[::-1] if "R" in kind else values


def serial(p):
    rng = p.rng
    row = list(range(12))
    rng.shuffle(row)
    p.score.tonic = "Row on " + NAMES[row[0]]
    for cycle in range(8):
        kind = ("P", "I", "R", "RI")[cycle % 4]
        shift = 0 if cycle in (0, 7) else rng.randrange(12)
        pitches = row_form(row, kind, shift)
        widths = rng.choice(((24, 12, 24, 12), (12, 12, 12, 36), (18, 18, 18, 18)))
        for measure in range(3):
            part = pitches[4 * measure : 4 * measure + 4]
            p.bar(
                f"{kind} +{shift} · " + " ".join(NAMES[x] for x in part),
                {
                    "P": "Prime",
                    "I": "Inversion",
                    "R": "Retrograde",
                    "RI": "Retrograde inversion",
                }[kind]
                if measure == 0
                else None,
            )
            t = 0
            for i, (pc, duration) in enumerate(zip(part, widths)):
                v = (cycle + measure + i) % 3
                center = (73, 60, 47)[v]
                pitch = center + (pc - center + 6) % 12 - 6
                # Let each attack ring until another voice has entered.
                length = min(72 - t, duration + 10)
                p.note(v, t, length - 1, pitch, 82 - 6 * v if not i else 69 - 4 * v)
                t += duration


GENERATORS = {
    "markov": markov,
    "cellular": cellular,
    "euclidean": euclidean,
    "fractal": fractal,
    "stochastic": stochastic,
    "tintinnabuli": tintinnabuli,
    "serial": serial,
    "canon": counterpoint.canon,
    "counterpoint": counterpoint.write,
    "fugue": counterpoint.fugue,
    "invention": invention.write,
}


def generate(mode, seed):
    piece = Piece(mode, seed)
    GENERATORS[mode](piece)
    piece.score.notes.sort()
    return piece.score

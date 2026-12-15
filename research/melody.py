"""Independent reconstruction of the single-voice continuation search.

The caller chooses the rhythm and the voice. A search runs from a unit's
first subdivision through the attack on the next boundary (inclusive).
"""

from dataclasses import dataclass

from partita.planner import Stream

from .harmony import chord_role, diatonic, terminal, vertical
from .voicing import half, movement_key

DEGREES = (0, 0, 1, 2, 2, 3, 3, 4, 5, 5, 6, 6)
FAIL = -9999


def degree(pitch, key):
    octave, pc = divmod(pitch - (key & 15), 12)
    return 7 * octave + DEGREES[pc]


def sign(x):
    return (x > 0) - (x < 0)


@dataclass
class Context:
    voice: int
    start: int
    first: int
    width: int
    span: int
    key: int
    minor: int
    registers: tuple
    target: int
    direction: int
    flags: int
    terminal_flags: int
    restricted: int
    options: int
    enabled: int
    contour_weight: int
    transpose: int
    density: int
    pattern: int
    fixed: tuple
    expected: dict
    preferences: tuple
    phases: tuple
    degrees: tuple
    reuse: int
    neighbour: int
    limit: int
    ignore: int
    reference: tuple
    chords: tuple
    keys: tuple
    marks: tuple
    rhythms: tuple
    scratch: list
    grid: list
    moves: dict
    upcoming: tuple
    rng: Stream
    maxima: list
    complete: bool = False
    visits: int = 0
    leaves: int = 0


def repetitions(c, tick, phase, age, length, pitch, hint):
    """Return the adjustment and tag for a repeated pitch, or reject it."""
    w, v = c.width, c.voice
    u = (tick - 1) // w
    gain = tag = 0
    allowed = False
    if (
        not phase
        and (tick - c.start) // w == c.span
        and not c.flags & 15
        and c.rhythms[u] >> (w - 2) in (1, 2)
        and not c.restricted
        and v != 3
    ):
        allowed = True
        gain -= 24
    if (
        not phase
        and v != 3
        and age >= 2 * length
        and (c.restricted or c.direction < 0)
        and not c.marks[u + 1] & 8
    ):
        tag, allowed = 4, True
    if phase == age and c.reuse and c.limit >= age and c.limit > 1 and v != 3:
        role = chord_role(c.grid[v][tick - age], c.chords[u])
        if role in (1, 2) or (role == 3 and c.moves[tick - c.start - age] == -1):
            allowed, tag = True, 1
            if role != 3:
                gain += 192 if phase < 2 else 64
            others = sum(c.grid[i][tick - age] > 0 for i in range(4) if i != v)
            gain -= 8 * (c.phases[0] - 4 + c.transpose - 2 * others * c.density)
    if (
        not tag
        and phase == age
        and age > 1
        and length >= age
        and c.neighbour
        and v != 3
        and not c.restricted
        and (0x9AD if hint & 32 else 0xAB5) & (1 << ((pitch + 1 - (hint & 15)) % 12))
    ):
        allowed, tag = True, 2
        gain += 32
    if not allowed and c.options & 1 and c.fixed[phase or w] > 0:
        allowed = True
        gain -= 256
    if not allowed and v != 3 and age >= 2 and age == length and phase:
        allowed = True
        gain -= 48 if c.restricted else 64
    return (gain, tag) if allowed else None


def trials(c, tick, phase, age, length, old, prior, key, minor, value, history):
    """0x29b18–0x2b0cc. Pitch limits, gates, horizontal score and history."""
    v, w, p = c.voice, c.width, c.preferences
    pos = phase or w
    u = (tick - 1) // w
    elapsed = tick - c.start
    chord = c.chords[tick // w]
    prev_role = chord_role(old, c.chords[u])
    locked = c.options & 1 and c.fixed[pos] > 0
    radius = 12
    if c.rhythms[u] == c.pattern or (phase > 1 and w > 4) or not c.options & 3:
        n = 4 if phase & 1 else 3
        if p[12] > 8 or phase == age:
            n = 5
        radius = old - diatonic(old, -n, key, minor)
    if locked:
        n = abs(old - c.fixed[pos]) * 2 // 3
        radius = 12
        if n > 8:
            radius = old + 25 - diatonic(old + 24, -n, key, minor)
    original_bias = history[4]
    for delta in range(-radius, radius + 1):
        pitch = old + delta
        if not 6 <= pitch <= 66:
            continue
        c.minor = 0
        scale = 0x9AD if key & 32 else 0xAB5
        if not scale & (1 << ((pitch - (key & 15)) % 12)):
            if not phase:
                if (abs(delta) <= 1 or sign(delta) == -sign(prior)) and not c.options & 1:
                    continue
            elif not locked and not chord_role(pitch, chord):
                continue
        step = degree(pitch, key) - degree(old, key)
        dist = abs(step)
        if not c.options & 1 and not 12 <= pitch <= 60:
            continue
        if locked and c.fixed[pos] != pitch:
            continue
        if not phase and c.upcoming[pitch % 12] <= FAIL:
            continue
        score = value
        bias = original_bias + (step + 2 if step > 0 else -step // 2)
        if not phase:
            bias += pitch - c.registers[v]
        misses, resolve = history[5:7]
        constrained = c.options & 4 and abs(c.expected[elapsed]) < 90
        if constrained:
            expected = c.expected[elapsed]
            err = abs(step - expected)
            if abs(expected) <= 1:
                if err > 1 or (err and not step):
                    continue
                if err:
                    score -= p[29] * 16
                    misses += 1
            else:
                if sign(step) != sign(expected):
                    continue
                score -= p[29] * err * 8
                misses += err > 1
        role = chord_role(pitch, chord) if phase else 3
        if not role and not c.grid[v][tick - 1]:
            continue
        if not role and c.options & 4 and c.contour_weight:
            role = 3
        tag = 0
        if not delta and not constrained:
            repeat = repetitions(c, tick, phase, age, length, pitch, key)
            if repeat is None:
                continue
            gain, tag = repeat
            score += gain
        if (
            not phase
            and dist == 1
            and c.restricted
            and age > 1
            and age >= length
            and v != 3
            and not c.marks[u + 1] & 8
        ):
            if chord == -1 or step == 1:
                score += 32
            else:
                score += {1: 96, 2: 64}.get(chord_role(pitch, chord), 0)
        if dist > 1 and not (dist == 2 and -sign(step) == prior and length <= 1):
            if not role and (phase or length > 1):
                continue
            if prior and not prev_role and (phase & 1 or age > 1):
                continue
        if length > age and (not role or (age == 1 and dist > 2)):
            continue
        if prior and phase & 1 and age == 1 and dist > 2 and abs(prior) < 2:
            continue
        if abs(prior) > 1 and -sign(prior) != step and not prev_role:
            continue
        if not c.options & 4 and age <= 2:
            if (prior > 4 and delta > 1) or (prior <= -4 and delta < 0):
                continue
        if sign(prior) == sign(step) and dist > 1:
            if phase and abs(prior) > 1 and not role:
                continue
            if abs(prior) == 1:
                if age <= 1:
                    continue
                score -= 2 * p[13]
        if abs(prior) > 1 and -sign(prior) != step:
            score -= 8
        if abs(delta) == 6:
            score -= 24
        gap = abs(pitch - c.registers[v])
        if gap > 6:
            score -= gap * (gap - 6) // 8
        score -= p[1] * dist // 2 if age > 1 or pos == age else p[0] * dist
        if c.restricted and dist > 1 and age:
            score -= 64 // age
        if dist > 1 and not phase:
            score -= 2 * p[2]
        if step == prior:
            score += p[4]
        if elapsed >= 2 and c.moves[elapsed - 2] == step and c.grid[v][tick - 2] != pitch:
            score += p[5]
        if elapsed >= w and c.moves[elapsed - w] == step:
            score += p[6]
        if dist > 1 and step == -prior and (length == 1 or age == 1):
            score -= 2 * p[7]
        ref = c.reference[0 if phase else 1]
        if ref != -1:
            j = w * ref + phase
            gap = abs(pitch - c.grid[v][j])
            if gap:
                score += p[8] * (4 // gap if phase else 8 // (gap + 1))
                diff = abs(c.moves[j - c.start] - step)
                score += p[8] * (6 if not diff else 2 if diff == 1 else 0)
        if length > 1:
            score += half(p[9] * c.degrees[degree(pitch, key) % 7])
        if phase and role:
            factor = 2 if chord & 64 else 1
            if length > 1:
                score += p[10] * factor * (5 if chord & 16 else 3)
            else:
                score += p[12] ** 2 * factor // (2 if chord & 16 else 3)
        if (
            phase
            and length > 1
            and v == 3
            and role == 1
            and elapsed // w == c.span - 1
            and c.enabled
        ):
            score += 192
        if (
            not c.restricted
            and not c.flags & 15
            and elapsed // w == c.span - 1
            and phase + length == w
            and not role
        ):
            score -= 128
        if prev_role == 4 and step != -1:
            score -= p[11] * (16 if key != c.keys[u] else 4)
        old_degree = degree(old, key) % 7
        if old_degree == 6 and prior != -1:
            resolve = diatonic(old, 1, key)
        if old_degree == 3 and prior != 1:
            resolve = diatonic(old, -1, key)
        if resolve == pitch:
            resolve = -1
        yield pitch, step, score, tag, bias, misses, resolve


def byte(x):
    return (x + 128) % 256 - 128


def search(c, notes, steps, history, initial=0, trace=None, endpoint=None):
    """Search one rhythmic unit. Mutate the three caller-owned result lists."""
    v, w, p = c.voice, c.width, c.preferences
    line = c.grid[v]

    def visit(t, value, output, motion, history):
        c.visits += 1
        phase = t % w
        pos = phase or w
        u = (t - 1) // w
        elapsed = t - c.start
        key, c.minor = movement_key(c.chords[u], c.keys[u], c.minor)
        rhythm = c.rhythms[t // w]
        ref = c.reference[0]
        if phase and ref != -1:
            same = not ((c.rhythms[u] ^ c.rhythms[ref]) & (1 << phase))
            value += (2 if same else -2) * p[8]
        age = 1
        while age < t and line[t - age] <= 0:
            age += 1
        old = line[t - age]
        saved = history.copy()
        child = output.copy()
        child_motion = motion.copy()
        if old <= 0 or not rhythm & (1 << phase):
            if not phase:
                return 0
            if old <= 0:
                if rhythm & (1 << phase):
                    factor = 2 if c.chords[u] & 64 else 1
                    value += factor * p[12] ** 2 // 4 if phase & 1 else 3 * factor * p[10] // 2
            else:
                if phase == 1:
                    value += 3 * p[10]
                line[t], c.moves[elapsed] = -1, 0
            output[pos - 1], motion[pos - 1] = line[t], byte(c.moves[elapsed])
            score = visit(t + 1, value, child, child_motion, saved)
            output[phase:] = child[phase:]
            motion[phase:] = child_motion[phase:]
            history[3:7] = saved[3:7]
            return score
        prior = c.moves[elapsed - age] if elapsed >= age else 0
        if t % (2 * w) == 1 and rhythm & 10 != 2:
            prior = 0
        if not line[t - pos] and not rhythm & ((1 << pos) - 1):
            prior = 0
        if ref != -1 and phase == 1:
            prior = c.moves[ref * w - c.start]
        length = 1
        while phase + length < w and not rhythm & (1 << (phase + length)):
            length += 1
        best = FAIL

        for pitch, step, score, tag, bias, misses, resolve in trials(
            c, t, phase, age, length, old, prior, key, c.minor, value, history
        ):
            c.scratch[v][pos] = line[t] = 0
            masks, grade = vertical(pitch, [row[pos] for row in c.scratch])
            if not phase & 1:
                score -= p[30] * grade * (1 if phase & 2 else 2)
            if history[0] & masks[0] or history[2] & masks[1]:
                score -= 256 if phase & 1 else 128
            for i, mask in enumerate((masks[0], masks[2], masks[1])):
                saved[i] = byte(mask if not phase & 1 or length > 1 else saved[i] | mask)
            if length > 1 and phase:
                extra, _ = vertical(pitch, [row[pos + 1] for row in c.scratch])
                for i, mask in enumerate((extra[0], extra[2], extra[1])):
                    saved[i] = byte(saved[i] | mask)
            others = sum(c.grid[i][t] > 0 for i in range(4) if i != v)
            for j in range(pos, pos + length):
                for i in range(4):
                    if i == v or j >= len(c.scratch[i]):
                        continue
                    other = c.scratch[i][j]
                    if other <= 0:
                        continue
                    gap = c.registers[i] - c.registers[v]
                    if abs(gap) > 4 and sign(other - pitch) != sign(gap):
                        score -= 128
                    if other == pitch:
                        score -= 16
            score += c.rng.draw(4) + 8 * (
                c.phases[phase] - 4 + c.transpose - 2 * others * c.density
            )
            if trace:
                trace(t, pitch, step, score)
            if phase:
                if c.complete and score <= c.maxima[phase] - 200:
                    continue
                c.maxima[phase] = max(c.maxima[phase], score)
            else:
                c.leaves += 1
            line[t] = pitch
            c.moves[elapsed] = 0 if pos == c.ignore else step
            saved[4:7] = [byte(bias), byte(misses), byte(resolve)]
            if phase:
                score = visit(t + 1, score, child, child_motion, saved)
            else:
                score += c.upcoming[pitch % 12] * (2 if v == 3 else 1)
                score += terminal(
                    v,
                    c.start,
                    t,
                    pitch,
                    width=w,
                    span=c.span,
                    registers=c.registers,
                    key=c.key,
                    prior=line[t - w],
                    simultaneous=[r[t] for r in c.grid],
                    direction=c.direction,
                    target=c.target,
                    restricted=c.restricted,
                    flags=c.terminal_flags,
                )
                if resolve != -1:
                    score -= 4 * p[11]
                if endpoint:
                    endpoint(tuple(line[c.first : t + 1]), score)
            if score > best:
                best = score
                best_pitch, best_step = pitch, step
                if phase:
                    output[phase:] = child[phase:]
                    motion[phase:] = child_motion[phase:]
                    history[3] = tag
                else:
                    c.complete = True
                    history[3] = saved[3] | tag
                history[4:6] = saved[4:6]
        if best > FAIL:
            line[t] = output[pos - 1] = best_pitch
            motion[pos - 1] = best_step
            c.moves[elapsed] = 0 if phase and pos == c.ignore else best_step
        return best

    return visit(c.first, initial, notes, steps, history)

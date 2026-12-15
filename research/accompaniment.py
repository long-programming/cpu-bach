"""Choose a rhythm for each window against already sounding voices."""

from .harmony import vertical
from .melody import FAIL
from .subject import advance, finish, melody, reference, window


def patterns(f, u, mask):
    ref = reference(f, u)
    if ref >= 0 and f.rhythms[ref] > 1:
        f.options |= 2
        yield f.rhythms[ref]
        return
    f.options &= ~2
    for bits in range(1, 1 << f.width, 2):
        if bits & ~mask:
            continue
        if not bits & 4 and bits & 10:
            continue
        if (
            u == f.span - 1
            and not f.goal & 15
            and (bits == 1 or (bits & 2 and f.bias + 4 * f.direction < 6))
        ):
            continue
        yield bits


def choose(f, u, mask, inspect):
    v, w = f.voice, f.width
    tick = u * w
    part = f.grid[v]
    original = part[tick : tick + w + 1]
    same, a, b = vertical(original[0], [r[tick] for r in f.grid])[0]
    best = FAIL
    winner = None
    minor = None
    for rhythm in patterns(f, u, mask):
        f.rhythms[u] = rhythm
        part[tick : tick + w + 1] = original
        c, chords = window(f, u)
        if minor is not None:
            c.minor = minor
        if inspect:
            inspect(c)
        notes, steps = [0] * w, [0] * w
        history = [same, b, a, 0, 0, 0, -1]
        grade = melody(c, notes, steps, history)
        minor = 0
        f.rng.state = c.rng.state
        f.rng.draws += c.rng.draws
        if grade > best:
            winner = (rhythm, c, chords, notes, steps, history)
            best = grade
    if best < -7500 or not winner:
        if f.last_mask & 1:
            part[tick] = original[0]
        part[tick + 1 : tick + w + 1] = [0] * w
        f.rhythms[u] = f.last_mask
        return False
    rhythm, c, chords, notes, steps, history = winner
    f.rhythms[u] = rhythm
    c.rng.state = f.rng.state
    c.rng.draws = 0
    advance(f, u, c, chords, notes, steps, history)
    return True


def fill_line(f, mask, inspect=None):
    ok = all(choose(f, u, mask, inspect) for u in range(f.span))
    finish(f)
    return f, ok

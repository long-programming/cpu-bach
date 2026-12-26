"""Rank three ways of developing a subject fragment after the first return."""

from copy import deepcopy
from dataclasses import replace

from .episode import Carry, Draft, motif, ranked_fragments, trade
from .imitation import Path, fit_paths
from .patterned import outline
from .progression import absolute, preferences, relative
from .relay import weave
from .subject import REGISTERS
from .voicing import Best, Passage
from .voicing import search as voice


def modulation(rng, origin, key):
    """Try the remaining progressions in order when the first chord permits.

    The previous tonic might lie partway along a familiar progression.
    Join it there. If neither prescribed pattern fits, search for chords.
    A rejected pattern restores the notes but leaves preferences in place.
    """
    choice = rng.draw(3)
    first = relative(origin, key)

    def expand(tail):
        return tuple(absolute(c, key) for c in tail for _ in range(2)) + (key,)

    if choice == 1:
        # Approach ii and V through their dominants in major. In
        # minor, descend from III by fifths into the final dominant.
        if first == 3:
            return "fifths", 2, expand((3, 8, 50, 7)), 1, False
        if first in (41, 34):
            steps = (41, 73, 34, 66, 7, 123)
            return "fifths", 2, expand(steps[steps.index(first) :]), 1, False
    if choice:
        if first == 7:
            return "dominants", 2, expand((7, 71)), 1, choice == 1
        if first == 3:
            return "dominants", 2, expand((3, 64, 37, 66, 7, 71)), 1, False
    return "free", 2, (), 1 if rng.draw(3) else -1, bool(choice)


def route(rng, key):
    """Choose an open search, a circle of fifths, or a series of dominants.

    Chord numbers combine a relative root with quality bits. The sharp
    leading seventh at the end of a longer major route is code 123.
    """
    minor = key & 32
    choice = rng.draw(3)
    if choice == 0:
        return "free", 2, (), 1 if rng.draw(3) else -1
    if choice == 1:
        # Each longer descent adds a preceding fifth. In major the
        # extended cadence can also approach ii and V by their dominants.
        j = rng.draw(2 if minor else 4)
        if minor:
            descent = (3, 8, 50, 7)[j:]
        elif j < 2:
            descent = (36, 41, 34, 7)[j:]
        else:
            descent = (73, 34, 66, 7, 123)[2 * (j - 2) :]
        progression = (minor,) + descent
        n = 2
        name = "fifths"
    else:
        # V7 of IV and V7 of V. The faster variant also visits iii.
        fast = rng.draw(3) and not minor
        n = 1 if fast else 2
        progression = (0, 75, 36, 64, 5, 66, 7, 71) if fast else (minor, 64, minor + 5, 66, 7, 71)
        name = "dominants"
    chords = tuple(absolute(c, key) for c in progression for _ in range(n)) + (key,)
    return name, n, chords, 1


def singles(f):
    """Rank one-unit fragments of the original subject."""
    return ranked_fragments(f, 1, f.original_line or f.grid[f.voice])


def context(f, h, source, n, chords, sign, minor, destination=None):
    """Place a repeated melodic outline over the planned harmonic rhythm."""
    w, key = f.width, h.part.home if destination is None else destination
    span = len(chords) - 1 if chords else 6
    order = tuple(k % 2 if chords else 0 for k in range(span // n))
    seq, extra, opening = outline(h.opening[f.voice][source * w :], f.chords[source:], w, f.home, n)
    delta = sign * sum(x for x in seq + extra if abs(x) < 99)
    opening *= sign
    seq, extra = [[sign * x if abs(x) < 99 else x for x in row] for row in (seq, extra)]
    if not chords:
        seq[-1] = 99
    entries = []
    groups = [[-1] * (span + 1) for _ in range(4)]
    steps = [[99] * (span + 1) for _ in range(4)]
    second = [[99] * (span + 1) for _ in range(4)]
    for k, v in enumerate(order):
        a = k * n
        entries.extend(((v, a, 2 * v), (v, a + n, 2 * v + 1)))
        groups[v][a] = 0
        groups[v][a + n] = 1
        for i in range(n + 1):
            for src, target in ((seq, steps), (extra, second)):
                if abs(target[v][a + i]) == 99:
                    target[v][a + i] = src[i]
    for k, v in enumerate(order):
        a = k * n
        if (a or not h.masks[v][-2]) and steps[1 - v][a] != 99 and abs(opening) > 1:
            steps[v][a + 1] -= opening
    offsets = [6, 6, 0, 6]
    offsets[order[-1]] += int(3 * delta / 4)
    if n == 1:
        offsets[0] = -1
    passage = Passage(
        width=w,
        key=key,
        minor=minor,
        chords=chords,
        keys=(key,) * (span + 1),
        registers=REGISTERS,
        offsets=tuple(offsets),
        steps=tuple(map(tuple, steps)),
        second=tuple(map(tuple, second)),
        groups=tuple(map(tuple, groups)),
        opening=(opening, opening),
        entries=tuple(entries),
        distance_cost=8,
        doubling_cost=8,
        contour_weight=32,
        preserve=bool(chords),
        ascending=False,
    )
    return passage, order


def rank(f, p, grid, fixed, late_at=None, *, origin=None, closing=False):
    """With a prescribed progression only the placement of notes is open."""
    if origin is None:
        origin = p.key
    if not p.preserve:
        g = replace(
            f,
            weights=preferences(f.rng, 258, 7),
            home=p.key,
            span=6,
            goal=p.key & 32 if closing else -1,
            grid=fixed,
            constrain_harmony=True,
            chords=[origin] + [-1] * 6,
        )
        return fit_paths(g, p, grid, origin, late_at=late_at)
    best = Best()
    voice(p, grid, 0, best)
    return [Path(best.scores[i], p.chords, p.keys, best.saved[i][:2]) for i in sorted(best.saved)]


def recover(h):
    """When all three slots are empty, retrieve the previous unfinished bass entry."""
    g = h.saved
    w, n = g.width, g.span
    marks = g.marks[: min(7, n)] + [0] * (7 - n)
    indices = list(g.indices[:6]) + [-1] * (6 - len(g.indices))
    rows = []
    for row in g.grid:
        data = row[: 7 * w]
        if n < 6:
            data.extend([-1 if row[-1] > 0 else 0] * (w - 1))
            data.extend([0] * (w + 1))
        rows.append(data)
    chords = tuple(g.chords[:7]) + (-1,) * (6 - n)
    keys = (g.home,) * min(n + 1, 7) + (-1,) * (6 - n)
    rhythm = [[], []]
    rhythm[g.voice] = g.rhythms[:7] + [0] * (6 - n)
    rhythm[1 - g.voice] = [int(rows[1 - g.voice][0] > 0)] + [0] * 6
    path = Path(0, chords, keys[1:] + (keys[-1],), ())
    return Draft(path, 0, rows, marks, rhythm, indices, 0)


def compose(f, x, t, h, abandoned, record, *, late_at=None, destination=None, closing=False):
    """0x225b0. Fit three voicings and prefer the fewest relaxed imitations."""
    cleared = False
    if destination is None:
        name, n, chords, sign = route(f.rng, h.part.home)
    else:
        name, n, chords, sign, cleared = modulation(f.rng, h.part.home, destination)
    w = f.width
    source = singles(f)[0] if n == 1 else t.source if t.source is not None else motif(f)
    p, order = context(
        f,
        h,
        source,
        n,
        chords,
        sign,
        0 if abandoned or destination is not None else h.part.minor,
        destination,
    )
    span = n * len(order)
    mark = 32 if name == "dominants" else 35
    pattern = [i % 4 for i in range(span)] if chords else [0] + [-1] * (span - 1)

    # The controller does not roll back every field after a failed sequence.
    # The open search tests its fixed pitches. A prescribed progression
    # clears interior pitches but keeps the first unit and the adjoining one.
    start = h.part.offset + h.part.span
    extent = max(span + 1, 12)
    fixed = [[r[-1]] + [0] * (w * extent) for r in h.opening]
    marks = [mark] + [0] * extent
    harmonies = [-1] * (extent + 1)
    top_rhythms = [0] * (extent + 1)
    for g in [] if cleared else abandoned:
        u = g.offset - start
        for target, row in zip(fixed, g.grid, strict=True):
            target[u * w : u * w + len(row)] = row
        harmonies[u : u + g.span + 1] = g.chords
        top_rhythms[u : u + g.span + 1] = g.rhythms[: g.span + 1]
        if chords:
            marks[u : u + g.span + 1] = g.marks
    marks[0] |= mark
    grid = [[r[-1]] + [0] * (w * (span + 1) - 1) for r in h.opening]
    if chords:
        # The voicing search can still see the interior of the first
        # unit, even if the abandoned chain predates the middle entry.
        if abandoned:
            grid[0][1:w] = fixed[0][1:w]
        elif h.carry:
            grid[0][1:w] = h.carry.tails[0][: w - 1]
    # A prescribed progression clears the top attack after a rest.
    # An open search inherits the first attack of the failed chain.
    if chords and not h.opening[0][-2]:
        grid[0][0] = 0
    elif not chords:
        grid[0][0] = fixed[0][0]
    attack = grid[0][0]
    paths = rank(f, p, grid, fixed, late_at, origin=h.part.home, closing=closing)

    def observe(stage, g, ok):
        if stage in ("post", "filled"):
            record(g, ok)

    drafts = []
    for path in paths:
        draft = trade(
            f,
            path,
            sign,
            source,
            p.opening[0],
            order,
            h.opening,
            h.masks[0][-2],
            mark,
            pattern=pattern,
            prior_marks=marks[: span + 1],
            length=n,
            contour_weight=32,
            destination=p.key,
            inspect=observe,
            initial_preferences=abandoned[-1].preferences if abandoned and not drafts else None,
        )
        drafts.append(draft)
    winner = max(drafts, key=lambda d: d.merit) if drafts else recover(h)
    # A rejected chain may extend beyond this passage. The next
    # search sees these notes and can restore the winning draft as
    # it stood before the counterpoint and bass were filled.
    carry = None
    if not drafts and h.saved.span > span:
        # The restored eight-unit draft leaves two units beyond the
        # six-unit passage. They are still present during the connection.
        g = h.saved
        carry = Carry(
            tuple(tuple(row[span * w + 1 :]) for row in g.grid),
            tuple(g.chords[span + 1 :]),
            indices=tuple(g.indices[span:]),
            middle_rhythms=tuple(g.rhythms[span:]) if g.voice == 1 else (),
        )
    if drafts and abandoned and span < extent:
        future = tuple(tuple(row[span * w + 1 :]) for row in fixed)
        if any(any(r) for r in future):
            carry = Carry(
                future,
                tuple(harmonies[span + 1 :]),
                deepcopy(winner),
                tuple(top_rhythms[span + 1 :]),
            )
    extra = fixed[0][span * w + 1 : (span + 1) * w] if chords else ()
    # Weaving restores an incoming pitch at the shared boundary. Keep
    # the earlier checkpoint intact while passing the updated arrival.
    prior_grid = [row.copy() for row in h.part.grid]
    prior_grid[0][-1] = attack
    h = replace(h, part=replace(h.part, grid=prior_grid))
    part, rhythm, filled = weave(
        f,
        x,
        h,
        winner,
        observe,
        length=n if chords else 0,
        new_key=destination,
        closing=closing,
        restored=not drafts,
        extra=extra,
        following=tuple(harmonies[span + 1 :]),
    )
    return (
        part,
        tuple(map(tuple, rhythm)),
        filled,
        name,
        tuple(path.score for path in paths),
        source,
        n,
        carry,
    )

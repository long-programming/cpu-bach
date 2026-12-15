"""Six-unit fallback when the three-voice sequence cannot reach its goal."""

from dataclasses import replace

from partita.planner import plan

from .bass import assemble
from .episode import motif, trade
from .imitation import fit_paths
from .patterned import outline
from .progression import preferences
from .subject import REGISTERS
from .voicing import Passage


def rank(f, x, t, rows, src, sign, destination, minor):
    """Fit the same two-unit outline three times across a modulation."""
    n, w = f.span, f.width
    line = rows[f.voice][src * w :]
    cs = (
        f.chords[:-1]
        + (x.link.chords[:-1] if x.link else [])
        + x.partner.chords[:-1]
        + list(t.chords)
    )
    ks = (
        [f.home] * n
        + ([x.link.home] * 2 if x.link else [])
        + list((x.partner.local_keys or (x.partner.home,) * (n + 1))[:-1])
        + list(t.keys)
    )
    seq, extra, opening = outline(line, cs[src:], w, ks[src + 7], 8)
    steps, leaps = [tuple(x * sign if abs(x) < 99 else x for x in ls) for ls in (seq, extra)]
    delta = sum(x for x in steps + leaps if abs(x) < 99)
    opening *= sign
    nil = (99,) * 7

    def pattern(values, adjust=False):
        a, b, c = values[:3]
        if adjust and abs(opening) > 1:
            b -= opening
        return values[:3] + (99, a, b, c), (99, 99, a, b, c, 99, 99), nil, nil

    context = Passage(
        width=w,
        key=destination,
        minor=minor,
        chords=(),
        keys=(),
        registers=REGISTERS,
        offsets=(6 + int(3 * delta / 4), 6, 0, 6),
        steps=pattern(steps, True),
        second=pattern(leaps),
        groups=((0, -1, 1, -1, 0, -1, 1), (-1, -1, 0, -1, 1, -1, -1), (-1,) * 7, (-1,) * 7),
        opening=(opening, opening),
        entries=((0, 0, 0), (0, 2, 1), (1, 2, 2), (1, 4, 3), (0, 4, 0), (0, 6, 1)),
        distance_cost=8,
        doubling_cost=8,
        contour_weight=8,
        preserve=False,
        ascending=False,
    )
    g = replace(
        f,
        home=destination,
        weights=preferences(f.rng, 258, 7),
        span=6,
        goal=destination & 32,
        chords=[f.home] + [-1] * 6,
    )
    grid = [[x[-1]] + [0] * (7 * w - 1) for x in rows]
    return fit_paths(g, context, grid, f.home, secondary=True), opening


def choose(f, x, t, d, minor, inspect=None, *, initial_preferences=None):
    """Rank variations by how many strict imitations survive, then by score."""
    rows = assemble(f, x, t, d)
    destination = plan(f.seed, f.home).keys[1]
    src = motif(f) if t.source is None else t.source
    sign = f.rng.draw(2) * 2 - 1
    f.rng.draw(2)
    paths, opening = rank(f, x, t, rows, src, sign, destination, minor)
    index = -1
    if x.link:
        index = x.partner.indices[f.span - 2] if f.voice else t.first_index
    previous = d.variation if f.voice else d.part
    drafts = [
        trade(
            f,
            path,
            sign,
            src,
            opening,
            (0, 1, 0),
            rows,
            previous.rhythms[-2],
            d.part.marks[-1],
            first_index=index,
            destination=destination,
            inspect=inspect,
            initial_preferences=initial_preferences if i == 0 else None,
        )
        for i, path in enumerate(paths)
    ]
    winner = max(drafts, key=lambda d: d.merit)
    winner.readings = 3 * len(paths)
    return winner


def weave(f, x, d, draft, inspect=None):
    """Complete the two later upper entries, then fill the bass across all six units."""
    from .accompaniment import fill_line
    from .counterpoint import Texture, arrange
    from .harmony import chord_role
    from .review import inflect_parts
    from .sequence import near_register

    setup = plan(f.seed, f.home)
    dest = setup.keys[1]
    grid = draft.grid
    path = draft.path
    w = f.width
    keys = path.labels
    marks = draft.marks
    rhythm = draft.rhythms + [[0] * 7, [1] + [0] * 6]
    # The simultaneous search uses the keys at the beginning of the score.
    initial_keys = [f.home] * f.span
    if x.link:
        initial_keys.extend([x.link.home] * 2)
    initial_keys.extend(x.partner.local_keys or [x.partner.home] * (f.span + 1))
    minor = draft.minor
    for v, u, n in ((0, 2, 2), (1, 4, 2), (3, 0, 6)):
        lo = u * w
        hi = lo + n * w
        chords = path.chords[u : u + n + 1]
        saved = grid[v][hi]
        voices = []
        for i in (0, 1, 3):
            pitches = []
            for tick in range(lo, hi + 1, w):
                pitches.append(next((a for a in grid[i][tick : tick + w] if a > 0), grid[i][tick]))
            if pitches[0] <= 0:
                if i == 1:
                    top = voices[0][0]
                    pitches[0] = next(a for a in range(top - 1, 0, -1) if chord_role(a, chords[0]))
                else:
                    pitches[0] = near_register(dest & 15, i)
            voices.append(pitches)
        preferences(f.rng, 11, 7)
        texture = Texture(chords, tuple(initial_keys[: n + 1]), (48, 40, 24), 11, minor)
        if inspect:
            inspect("arrange", texture, voices)
        placed = arrange(texture, voices)
        if placed:
            for j, pitch in enumerate(voices[min(v, 2)]):
                if pitch > 0 and grid[v][lo + j * w] <= 0:
                    grid[v][lo + j * w] = pitch
            for i, row in enumerate(grid):
                for tick in range(lo, hi + 1):
                    if row[tick] > 0:
                        rhythm[i][tick // w] |= 1 << (tick % w)
        h = replace(
            f,
            voice=v,
            span=n,
            offset=0,
            goal=-1,
            grid=[row[lo : hi + 1] for row in grid],
            home=dest,
            chords=list(chords),
            local_keys=keys[u : u + n + 1],
            indices=draft.indices[u : u + n],
            rhythms=rhythm[v][u : u + n] + [1],
            weights=preferences(f.rng, 2, 7),
            marks=marks[u : u + n + 1],
            target=-1,
            limit=0,
            reuse=0,
            neighbour=0,
            options=1,
            terminal_flags=1,
            last_mask=0,
            moves=dict.fromkeys(range(n * w + 1), 0),
            recenter=True,
            contour_weight=8,
            restricted=2,
            density=6,
            bias=4,
        )
        if inspect:
            inspect("fill", h, None)
        h, ok = fill_line(h, setup.mask)
        if inspect:
            inspect("filled", h, ok)
        if v == 0:
            h.grid[v][-1] = saved
        minor = 0
        grid[v][lo : hi + 1] = h.grid[v]
        marks[u : u + n + 1] = h.marks
        rhythm[v][u : u + n + 1] = h.rhythms
    for i, row in enumerate(grid):
        if d.part.grid[i][-1] > 0:
            row[0] = d.part.grid[i][-1]
    if any(k & 32 for k in keys):
        grid = [
            list(row)
            for row in inflect_parts(
                grid,
                path.chords,
                w,
                dest,
                (2,) * 4,
                tuple(z[-2] for z in d.part.grid),
                keys=keys,
                prior_vote=6,
            )
        ]
    marks[0] |= 2
    marks[-1] |= 32
    result = replace(h, offset=d.part.offset + f.span, grid=grid, marks=marks)
    return result, rhythm, ok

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


def subject_outline(f, x, t, rows, src):
    """Read eight units from the opening, including the early answer when needed."""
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
    return outline(line, cs[src:], w, ks[src + 7], 8)


def rank(
    f,
    x,
    t,
    rows,
    src,
    sign,
    destination,
    minor,
    *,
    same_key=False,
    closing=None,
    origin=None,
    short=False,
):
    """Fit a two-unit outline twice or three times across a modulation."""
    w = f.width
    seq, extra, opening = subject_outline(f, x, t, rows, src)
    steps, leaps = [tuple(x * sign if abs(x) < 99 else x for x in ls) for ls in (seq, extra)]
    delta = sum(x for x in steps + leaps if abs(x) < 99)
    opening *= sign
    span = 4 if short else 6
    nil = (99,) * (span + 1)

    def pattern(values, adjust=False):
        a, b, c = values[:3]
        if adjust and abs(opening) > 1:
            b -= opening
        if short:
            return values[:3] + (99, 99), (99, 99, a, b, c), nil, nil
        return values[:3] + (99, a, b, c), (99, 99, a, b, c, 99, 99), nil, nil

    offset = 6 + int(3 * delta / 4)
    groups = ((0, -1, 1, -1, 0, -1, 1), (-1, -1, 0, -1, 1, -1, -1), (-1,) * 7, (-1,) * 7)
    entries = ((0, 0, 0), (0, 2, 1), (1, 2, 2), (1, 4, 3))
    if short:
        groups = ((0, -1, 1, -1, -1), (-1, -1, 0, -1, 1), (-1,) * 5, (-1,) * 5)
    else:
        entries += ((0, 4, 0), (0, 6, 1))
    context = Passage(
        width=w,
        key=destination,
        minor=minor,
        chords=(),
        keys=(),
        registers=REGISTERS,
        offsets=(6, offset, 0, 6) if short else (offset, 6, 0, 6),
        steps=pattern(steps, True),
        second=pattern(leaps),
        groups=groups,
        opening=(opening, opening),
        entries=entries,
        distance_cost=8,
        doubling_cost=8,
        contour_weight=8,
        preserve=False,
        ascending=False,
    )
    if origin is None:
        origin = destination if same_key else f.home
    g = replace(
        f,
        home=destination,
        weights=preferences(f.rng, 258, 7),
        span=span,
        goal=-1 if same_key and not closing else destination & 32,
        chords=[closing.part.chords[-1] if closing else origin] + [-1] * span,
    )
    grid = [[x[-1]] + [0] * ((span + 1) * w - 1) for x in rows]
    if closing and closing.carry:
        from .connection import constraints

        g.grid = constraints(closing)
        g.constrain_harmony = True
    return fit_paths(g, context, grid, origin, secondary=True), opening


def choose(
    f,
    x,
    t,
    d,
    minor,
    inspect=None,
    *,
    initial_preferences=None,
    same_key=False,
    closing=False,
    short=False,
    new_key=None,
):
    """Rank variations by how many strict imitations survive, then by score."""
    rows = d.opening if same_key or new_key is not None else assemble(f, x, t, d)
    destination = plan(f.seed, f.home).keys[1] if new_key is None else new_key
    src = motif(f) if t.source is None else t.source
    sign = f.rng.draw(2) * 2 - 1
    f.rng.draw(2)
    paths, opening = rank(
        f,
        x,
        t,
        rows,
        src,
        sign,
        destination,
        minor,
        same_key=same_key,
        closing=d if closing else None,
        short=short,
        origin=d.part.local_keys[-1] if new_key is not None else None,
    )
    if not paths and closing and d.carry:
        from copy import deepcopy

        return deepcopy(d.carry.draft)
    index = -1
    if x.link and same_key and not closing:
        index = x.link.indices[0]
    if x.link and not same_key:
        index = x.partner.indices[f.span - 2] if f.voice else t.first_index
    if new_key is not None and not closing and not short:
        index = d.part.indices[f.span] if len(d.part.indices) > f.span else -1
    if closing and getattr(d, "saved", None) and len(d.saved.indices) > f.span:
        # The last bass variation copied one more motif index than it played.
        index = d.saved.indices[f.span]
    if short:
        index = -1
    previous = d.part if same_key or new_key is not None or not f.voice else d.variation
    drafts = [
        trade(
            f,
            path,
            sign,
            src,
            opening,
            (0, 1) if short else (0, 1, 0),
            rows,
            d.masks[0][-2] if same_key or new_key is not None else previous.rhythms[-2],
            d.part.marks[-1],
            first_index=index,
            destination=destination,
            inspect=inspect,
            initial_preferences=initial_preferences if i == 0 else None,
        )
        for i, path in enumerate(paths)
    ]
    winner = max(drafts, key=lambda d: d.merit)
    winner.readings = (2 if short else 3) * len(paths)
    return winner


def weave(
    f,
    x,
    d,
    draft,
    inspect=None,
    *,
    same_key=False,
    length=None,
    extra=(),
    following=(),
    bass_only=False,
    returning=False,
    restored=False,
    overlap=False,
    new_key=None,
    closing=False,
):
    """Complete the counterpoint, then write the bass.

    The six-unit relay leaves two holes between entrances. The later
    sequences alternate at a fixed length, or carry a single line all
    the way through (length zero). Their bass has a regular pulse.
    """
    from .accompaniment import fill_line
    from .counterpoint import Texture, arrange
    from .harmony import chord_role
    from .review import inflect_parts
    from .sequence import near_register
    from .subject import run_phrase

    setup = plan(f.seed, f.home)
    dest = (draft.path.keys[-1] if returning else setup.keys[1]) if new_key is None else new_key
    if closing:
        dest = d.part.home
    grid = draft.grid
    path = draft.path
    w = f.width
    keys = tuple(dest if k < 0 else k for k in path.labels)
    incomplete = -1 in path.chords
    marks = draft.marks
    span = len(keys) - 1
    rhythm = draft.rhythms + [[0] * (span + 1), [1] + [0] * span]
    if overlap:
        # The bass takes the last entry, so write its lead-in first.
        # The middle part resumes after its four-unit statement.
        rhythm = draft.rhythms
        parts = [(3, 0, 4), (1, 4, 2)]
    elif returning:
        # In the second exposition the top voice rests until its own entry.
        # Only the middle voice needs a complementary line.
        parts = [(1, 2, 2)]
    elif length is not None:
        if length:
            parts = [(1 - (i // length) % 2, i, length) for i in range(0, span, length)]
        else:
            parts = [(1, 0, span)]
    else:
        parts = [] if bass_only else [(0, 2, 2)] if span == 4 else [(0, 2, 2), (1, 4, 2)]
    # The simultaneous search uses the keys at the beginning of the score.
    initial_keys = [f.home] * f.span
    if x.link:
        initial_keys.extend([x.link.home] * 2)
    initial_keys.extend(x.partner.local_keys or [x.partner.home] * (f.span + 1))

    for i, row in enumerate(grid if length is not None else ()):
        if extra and i == 0:
            row.extend(extra)
        if row[0] > 0 and not row[1]:
            row[1] = -1
        if not row[0] and i == 1:
            row[1:w] = [-1] * (w - 1)
    minor = draft.minor
    if not overlap:
        parts.append((3, 0, span))
    for v, u, n in parts:
        lo = u * w
        hi = lo + n * w
        chords = path.chords[u : u + n + 1]
        saved = grid[v][hi]
        bass = (length is not None or returning and not f.enabled) and v == 3
        if not bass:
            voices = []
            for i in (0, 1, 3):
                pitches = []
                for tick in range(lo, hi + 1, w):
                    pitches.append(
                        next(
                            (a for a in grid[i][tick : tick + w] if a > 0),
                            grid[i][min(tick + w - 1, len(grid[i]) - 1)]
                            if length is not None
                            else grid[i][tick],
                        )
                    )
                if pitches[0] <= 0:
                    if i == 1:
                        top = voices[0][0]
                        pitches[0] = next(
                            a for a in range(top - 1, 0, -1) if chord_role(a, chords[0])
                        )
                    else:
                        pitches[0] = near_register(dest & 15, i)
                voices.append(pitches)
            preferences(f.rng, 11, 7)
            texture = Texture(chords, tuple(initial_keys[: n + 1]), (48, 40, 24), 11, minor)
            if inspect:
                inspect("arrange", texture, voices)
            placed = not incomplete and arrange(texture, voices)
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
            last_mask=(1 << w) if length is not None else 0,
            moves=dict.fromkeys(range(n * w + 1), 0),
            recenter=True,
            include_start=not grid[v][lo - 1]
            if u
            else new_key is not None and not d.opening[v][-2],
            contour_weight=0 if overlap else 32 if length is not None else 8,
            restricted=2,
            density=6,
            bias=4,
        )
        if incomplete:
            h.offset = d.part.offset + d.part.span
            h.constrain_harmony = h.expanded = True
        if bass:
            h.options = 3 if restored and not incomplete else 2
            if incomplete:
                h.grid[v][1:] = [0] * hi
            if restored and h.grid[v][0] <= 0:
                from .sequence import close_tone

                h.grid[v][0] = close_tone(v, h.chords[0])
            h.restricted = 14
            h.density = h.bias = 0
            h.rhythms = [17 if setup.mask == 25 else 5] * n + [1]
        if inspect:
            inspect("fill", h, None)
        if bass:
            h, decs = run_phrase(h)
            ok = decs[-1].accepted
        else:
            if length is not None and h.grid[v][0] <= 0:
                from .sequence import close_tone

                h.grid[v][0] = close_tone(v, h.chords[0])
            h, ok = fill_line(h, setup.mask)
        if incomplete and not ok:
            j = h.chords.index(-1)
            h.chords[j] = h.projection.chords[0]
            local = list(h.local_keys)
            local[j] = h.projection.keys[0]
            keys = h.local_keys = tuple(local)
        if incomplete and (not ok or closing):
            # When the search restores a four-unit bass variation, the
            # middle part supplies the missing chords before the bass sings.
            keys = h.local_keys
            path = replace(path, chords=tuple(h.chords))
        if inspect:
            inspect("filled", h, ok)
        if u + n < span:
            h.grid[v][-1] = saved
        minor = 0
        grid[v][lo : hi + 1] = h.grid[v]
        if length is not None and u + n < span and grid[v][hi] > 0:
            for i in range(hi + 1, hi + w):
                if grid[v][i]:
                    break
                grid[v][i] = -1
        marks[u : u + n + 1] = h.marks
        rhythm[v][u : u + n + 1] = h.rhythms
    grid = [row[: span * w + 1] for row in grid]
    for i, row in enumerate(grid):
        if d.part.grid[i][-1] > 0:
            row[0] = d.part.grid[i][-1]

    if any(k & 32 for k in keys):
        # The development controller repeats the minor-key pass after
        # the inner routine. Its first pass can change the next vote.
        for _ in range(1 if length is None else 2):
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
                    prior_vote=span if new_key is None or length is None else 0,
                    following_chords=following,
                )
            ]
    marks[0] |= 1 if overlap else 2
    if length is not None:
        marks[0] |= 3
    if closing or length or (length is None and not same_key):
        marks[-1] |= 32
    result = replace(h, offset=d.part.offset + d.part.span, grid=grid, marks=marks)
    return result, rhythm, ok

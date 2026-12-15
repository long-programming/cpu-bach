"""Reharmonize a theme in a continuing voice, optionally preserving an existing part."""

from dataclasses import replace

from .imitation import Path, fit_paths
from .patterned import motions, outline
from .progression import preferences
from .review import inflect_parts
from .subject import REGISTERS, run_phrase
from .voicing import Best, Passage
from .voicing import search as voice_path


def rank(f, source, grid, known=False, inspect=None):
    n, w, v = f.span, f.width, f.voice
    steps, extra, opening = outline(source.grid[source.voice], source.chords, w, source.home, n)
    # Two written pitches can straddle a delayed entry. Only two
    # successive attacks in the rhythm count as an opening interval.
    if source.rhythms[0] & 3 != 3:
        opening = 0
    delta = sum(d for d in steps + extra if abs(d) < 98)

    def rows(value, other):
        return tuple(value if i == v else other for i in range(4))

    context = Passage(
        width=w,
        key=f.home,
        minor=f.minor,
        chords=tuple(f.chords),
        keys=f.local_keys,
        registers=REGISTERS,
        offsets=rows(6 + int(3 * delta / 4), 0),
        steps=rows(steps, (99,) * (n + 1)),
        second=rows(extra, (99,) * (n + 1)),
        groups=rows((0,) + (-1,) * (n - 1) + (1,), (-1,) * (n + 1)),
        opening=(opening, opening),
        entries=((v, 0, 2 * v), (v, n, 2 * v + 1)),
        distance_cost=8,
        doubling_cost=8,
        contour_weight=0,
        preserve=known,
        ascending=False,
    )
    if not known:
        f.weights = preferences(f.rng, 258, 7)
        return fit_paths(f, context, grid, f.local_keys[0], inspect, secondary=True)
    best = Best()
    if inspect:
        inspect(context, 0)
    voice_path(context, grid, 0, best)
    return [
        Path(best.scores[i], context.chords, context.keys, best.saved[i][:2])
        for i in sorted(best.saved)
    ]


def adapt(f, source, known=False, inspect=None, *, previous, record=None, ranks=None):
    """Try fixed motion and rhythm, then fixed anchors, then rhythm alone.

    The source key at the beginning of the passage governs the individual
    motions. The outline used for ranking refers to the last source unit.
    """
    n, w, v = f.span, f.width, f.voice
    grid = [row.copy() + [-1] * (w - 1) for row in f.grid]
    paths = rank(f, source, grid, known)
    if ranks is not None:
        ranks.append(tuple(p.score for p in paths))
    best = None
    for path in paths:
        expected = list(
            motions(
                source.grid[source.voice],
                source.local_keys[0] if source.local_keys else source.home,
            )
        )
        masks = list(source.rhythms)
        if masks[0] & 3 == 3 and 1 < abs(expected[1]) < 99:
            masks[0] -= 1
        if previous.rhythms[-2]:
            masks[0] |= 1
        if not masks[0] & 1:
            expected[1] = 99
        indices = f.indices.copy()
        for flags in (7, 3, 2):
            values = list(f.preferences)
            trial = [row.copy() for row in f.grid]
            trial[v] = [a if i % w == 0 else 0 for i, a in enumerate(path.rows[v][: n * w + 1])]
            if flags == 7:
                values[29:31] = 16, 4
            else:
                trial[v][1] = -1
            if flags == 2:
                trial[v][1:] = [0] * (n * w)
            part = replace(
                f,
                grid=trial,
                chords=list(path.chords),
                local_keys=path.labels,
                marks=f.marks.copy(),
                goal=-1,
                rhythms=masks.copy(),
                indices=indices,
                preferences=tuple(values),
                weights=preferences(f.rng, 2, 7),
                moves=dict.fromkeys(range(n * w + 1), 0),
                options=flags | 2,
                terminal_flags=flags,
                expected=tuple(expected),
                recenter=True,
                include_start=previous.grid[v][-2] == 0,
            )
            if not masks[0] & 1:
                part.prefix = tuple(previous.grid[v][:-1])
                part.offset = len(part.prefix) // w
            if inspect:
                inspect("mel", part)
            part, decisions = run_phrase(part, (lambda c: inspect("ctx", c)) if inspect else None)
            if inspect:
                inspect("post", part)
            if record:
                record("post", part, decisions[-1].accepted)
            if decisions[-1].accepted:
                break
        merit = (flags == 7, path.score)
        if best is None or merit > best:
            best = merit
            winner = part
    if inspect:
        inspect("saved", winner)
    winner.minor = decisions[-1].history[3] & 2
    if f.grid[v][0] > 0:
        winner.grid[v][0] = f.grid[v][0]
    winner.marks[-1] |= 32
    if any(k & 32 for k in winner.local_keys):
        count = len(previous.grid)
        lines = inflect_parts(
            winner.grid[:count],
            tuple(winner.chords),
            w,
            f.home,
            (2,) * count,
            tuple(row[-2] for row in previous.grid),
            keys=winner.local_keys,
            skip_first=range(count)
            if previous.local_keys and previous.local_keys[-2] != winner.local_keys[0]
            else (),
        )
        winner.grid[:count] = [list(line) for line in lines]
    if inspect:
        inspect("endadapt", winner)
    winner.offset = f.offset
    return winner, best[0]


def double(f, x, inspect=None):
    w, n = f.width, f.span
    grid = [[0] * (n * w + 1) for _ in range(4)]
    for v in (0, 1):
        grid[v][:w] = [x.lines[v][-1]] + [-1] * (w - 1)
    initial = replace(
        f,
        voice=0,
        goal=f.home & 32,
        offset=2 * n,
        grid=grid,
        marks=[x.partner.marks[-1] | 4] + [0] * n,
        chords=[x.partner.chords[-1]] + [-1] * n,
        local_keys=(x.partner.local_keys[-1],),
        minor=0,
        target=-1,
        indices=[-1] * n,
        prefix=(),
        limit=0,
        reuse=0,
        neighbour=0,
        last_mask=0,
        contour_weight=0,
    )
    source = replace(x.partner, grid=x.lines)
    a, exact1 = adapt(initial, f, False, inspect, previous=source)
    a.rhythms[0] |= 1
    second = replace(
        initial,
        voice=1,
        grid=a.grid,
        marks=a.marks,
        chords=a.chords,
        local_keys=a.local_keys,
        minor=a.minor,
        indices=a.indices,
    )
    b, exact2 = adapt(
        second, source, True, inspect, previous=replace(source, rhythms=x.trial.imitation)
    )
    lines = tuple(map(tuple, b.grid[:2]))
    if any(k & 32 for k in b.local_keys):
        lines = inflect_parts(
            lines,
            tuple(b.chords),
            w,
            f.home,
            (2, 2),
            tuple(row[-2] for row in x.lines),
            keys=b.local_keys,
        )
    return lines, a, b, (exact1, exact2)

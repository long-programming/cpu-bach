"""A four-unit episode after the first exchange of the type 7 fugue.

This route starts with voice 1. It trades a subject fragment back and
forth in two-unit spans, with the other voice writing counterpoint.
"""

from dataclasses import dataclass, replace

from partita.planner import plan

from .accompaniment import fill_line
from .counterpoint import Texture, arrange
from .imitation import Path, fit_paths
from .patterned import motions, outline
from .progression import preferences
from .review import inflect_parts
from .rhythm import repetition, vary
from .subject import REGISTERS, finish, run_phrase
from .voicing import Passage


def ranked_fragments(f, length, *lines):
    """Replay the ranked insertions at 0x364ac in order of examination.

    A new grade wins a tie. Only an identical fragment at the insertion
    point with an identical grade is skipped. Revisiting a changed subject
    can therefore put the same fragment into two places on the list.
    """
    w = f.width
    ranked = []
    for row in lines:
        # The one-unit scan sees the final pitch from the preceding
        # two-unit scan. The pair scan measures against zero.
        anchor = max(0, row[f.span * w]) if length == 1 else 0
        for j in range(0, f.span, length):
            a = row[j * w : (j + length) * w + 1]
            notes = [n for n in a if n > 0]
            jumps = sum(abs(x - y) > 2 for x, y in zip(notes, notes[1:]))
            distant = abs(max(0, a[-1]) - anchor) > 7
            grade = 2 * (sum(n > 0 for n in a[:-1]) + jumps) - 64 * distant
            at = next((i for i, (score, _) in enumerate(ranked) if score <= grade), len(ranked))
            if at == len(ranked) or ranked[at] != (grade, j):
                ranked.insert(at, (grade, j))
    return [j for _, j in ranked]


def motif(f):
    """Prefer busy two-unit fragments, breaking ties in favor of later pairs."""
    return ranked_fragments(f, 2, f.grid[f.voice])[0]


def reprise_fragments(f, entry, length):
    """0x1116c and 0x11184 re-examine the opening only on the ordinary return."""
    lines = [f.original_line]
    if not entry.scores:
        lines.append(entry.opening[f.voice])
    return ranked_fragments(f, length, *lines)


def exchange_context(w, destination, seq, extra, first_step, direction, *, bass_offset=0):
    """Score the same fragment in the middle voice and then in the upper voice."""
    steps, leaps = [tuple(x * direction if abs(x) < 99 else x for x in a) for a in (seq, extra)]
    delta = sum(x for x in steps + leaps if abs(x) < 99)
    opening = first_step * direction
    alt = steps[1] - (opening if abs(opening) > 1 else 0)
    nil = (99,) * 5
    ctx = Passage(
        width=w,
        key=destination,
        minor=0,
        chords=(),
        keys=(),
        registers=REGISTERS,
        offsets=(6 + int(3 * delta / 4), 6, 0, bass_offset),
        steps=((99, 99, steps[0], alt, steps[2]), steps[:3] + (99, 99), nil, nil),
        second=((99, 99) + leaps[:3], leaps[:3] + (99, 99), nil, nil),
        groups=((-1, -1, 0, -1, 1), (0, -1, 1, -1, -1), (-1,) * 5, (-1,) * 5),
        opening=(opening, opening),
        entries=((1, 0, 2), (1, 2, 3), (0, 2, 0), (0, 4, 1)),
        distance_cost=8,
        doubling_cost=8,
        contour_weight=8,
        preserve=False,
        ascending=False,
    )
    return ctx, opening


def rank_episode(f, x, src, direction, inspect=None):
    """Fit a four-unit exchange using the outline of eight source units.

    A long horizon sets the target octave even though only two units of
    the outline are played. The source can extend into the answer.
    """
    w = f.width
    line = f.grid[1][:-1]
    cs = f.chords[:-1]
    keys = [f.home] * f.span
    if x.link:
        keys.extend([x.link.home] * 2)
        cs.extend(x.link.chords[:-1])
        line.extend(x.link.grid[1][:-1])
    line.extend(x.lines[1])
    cs.extend(x.partner.chords)
    keys.extend(x.partner.local_keys or [x.partner.home] * (f.span + 1))
    if x.link:
        keys[-1] = f.home
    key = keys[src + 7] if src + 7 < len(keys) else -1
    first = cs[-1]
    line.extend([0] * (9 * w))
    cs.extend([-1] * 9)
    seq, extra, first_step = outline(line[src * w :], cs[src:], w, key, 8)
    ctx, opening = exchange_context(w, f.home, seq, extra, first_step, direction)
    g = replace(
        f, weights=preferences(f.rng, 258, 7), span=4, goal=f.home & 32, chords=[first] + [-1] * 4
    )
    grid = [[0] * (5 * w) for _ in range(4)]
    for i in range(2):
        grid[i][0] = x.lines[i][-1]
    return fit_paths(g, ctx, grid, keys[-1], inspect, secondary=True), opening


@dataclass
class Draft:
    path: Path
    relaxed: int
    grid: list
    marks: list
    rhythms: list
    indices: list
    minor: int
    readings: int = 0

    @property
    def merit(self):
        return (-self.relaxed, self.path.score)


@dataclass
class Carry:
    """Notes and harmonies left after a longer phrase was discarded."""

    tails: tuple
    chords: tuple = ()
    draft: Draft | None = None
    top_rhythms: tuple = ()
    indices: tuple = ()
    middle_rhythms: tuple = ()


def episode_path(f, x, path, sign, src, opening):
    """First the lower part imitates the fragment, then the upper."""

    return trade(
        f, path, sign, src, opening, (1, 0), x.lines, x.partner.rhythms[-2], x.partner.marks[-1]
    )


def trade(
    f,
    path,
    sign,
    src,
    opening,
    order,
    previous,
    prior_mask,
    mark,
    *,
    first_index=-1,
    destination=None,
    inspect=None,
    initial_preferences=None,
    length=2,
    contour_weight=8,
    pattern=None,
    prior_marks=None,
    alternating=None,
    center_strict=False,
    overlap=False,
):
    """Pass a fragment between voices over one of the ranked chord paths."""
    w = f.width
    stride = 2 if overlap else length
    span = stride * len(order)
    keys = path.labels
    grid = [list(line[: span * w + 1]) for line in path.rows] + [
        [0] * (span * w + 1) for _ in range(4 - len(path.rows))
    ]
    if not overlap and len(previous) > 3:
        grid[3][0] = previous[3][-1]
    for row in grid:
        if row[0] > 0:
            row[1:w] = [-1] * (w - 1)
    marks = prior_marks.copy() if prior_marks else [mark] + [0] * span
    rhythms = [[1] + [0] * span for _ in path.rows]
    if overlap:
        rhythms[2][0] = 0
        if not grid[0][0]:
            grid[0][1:w] = [-1] * (w - 1)
    indices = pattern.copy() if pattern else [first_index] + [-1] * (span - 1)
    failed = 0
    minor = 0
    source = f.grid[f.voice][src * w : (src + length) * w + 1]
    for index, v in enumerate(order):
        if alternating:
            src, opening = alternating[index % 2]
            source = previous[f.voice][src * w : (src + length) * w + 1]
        u = stride * index
        # The bass has time for just the first half of the subject.
        length = min(length, span - u)
        lo = u * w
        hi = lo + length * w
        part = [row[lo : hi + 1] for row in grid]
        part[v] = [n if i % w == 0 else 0 for i, n in enumerate(part[v])]
        expected = [sign * x for x in motions(source, f.home)]
        masks = f.rhythms[src : src + length] + [1]
        if v < 2 and part[1 - v][0] > 0 and abs(opening) > 1:
            masks[0] -= 1
        if not u and prior_mask:
            masks[0] |= 1
        if not masks[0] & 1:
            expected[1] = 99
        for flags in (7, 3, 1):
            values = list(initial_preferences or f.preferences)
            initial_preferences = None
            if overlap and flags != 7:
                # A retry inserts ties for the other sounding voices too.
                # A partially written line can affect the very next trial.
                for i, row in enumerate(part):
                    if i != v and row[0] > 0 and not row[1]:
                        row[1] = grid[i][lo + 1] = -1
            segment = [row.copy() for row in part]
            if flags == 7:
                values[29:31] = 16, 4
            elif segment[v][0] > 0:
                segment[v][1] = -1
            if flags == 1:
                ids = vary(repetition(f.rng, 3), 2, length)[:length]
                indices[u : u + length] = ids
                masks = [f.rows[i][0] for i in ids] + [1]
                if masks[-2] == 1:
                    masks[-2] |= 1 << (w - 1)
            prefix = tuple(grid[v][:lo])
            if not masks[0] & 1 and not any(note > 0 for note in prefix):
                prefix = tuple(previous[v][:-1]) + prefix
            pair = replace(
                f,
                span=length,
                voice=v,
                prefix=prefix,
                offset=len(prefix) // w,
                home=f.home if destination is None else destination,
                goal=-1,
                grid=segment,
                chords=list(path.chords[u : u + length + 1]),
                local_keys=keys[u : u + length + 1],
                indices=indices[u : u + length],
                rhythms=masks.copy(),
                weights=preferences(f.rng, 2, 7),
                preferences=tuple(values),
                marks=marks[u : u + length + 1],
                target=-1,
                limit=0,
                reuse=0,
                neighbour=0,
                options=flags | 2,
                terminal_flags=flags,
                moves=dict.fromkeys(range(w * length + 1), 0),
                last_mask=0,
                expected=tuple(expected),
                recenter=flags != 7 or center_strict,
                # After a gap the very first attack can move an octave too.
                include_start=lo == 0 and previous[v][-2] == 0,
                contour_weight=contour_weight,
            )
            if inspect:
                inspect("mel", pair, None)
            if pattern is not None and segment[v][0] <= 0:
                from .rhythm import entrance, initial_mask

                pair.rhythms[0] = initial_mask(pair.rhythms[0], w, f.span)
                segment[v][0] = entrance(REGISTERS[v], pair.chords[0], v, False)
            if masks[0] >= 1 << w:
                pair.rhythms[0] = 1 << w
                pair.grid[v][1 : w + 1] = [0] * w
                finish(pair)
                if inspect:
                    inspect("post", pair, False)
                continue
            pair, choices = run_phrase(pair)
            if inspect:
                inspect("post", pair, choices[-1].accepted)
            minor = choices[-1].history[3] & 2
            if choices[-1].accepted:
                break
        failed += flags != 7
        grid[v][lo : hi + 1] = pair.grid[v]
        if u + length < span and (grid[v][hi] > 0 or span == 6 or pattern is not None):
            for i in range(hi + 1, hi + w):
                if not grid[v][i]:
                    grid[v][i] = -1
        marks[u : u + length + 1] = pair.marks
        rhythms[v][u : u + length + 1] = pair.rhythms
    return Draft(path, failed, grid, marks, rhythms, indices, minor)


def select(f, x):
    src = motif(f)
    sign = 2 * f.rng.draw(2) - 1
    # A second direction is drawn for the unused alternative outline.
    f.rng.draw(2)
    paths, opening = rank_episode(f, x, src, sign)
    trials = (episode_path(f, x, p, sign, src, opening) for p in paths)
    winner = max(trials, key=lambda draft: draft.merit)
    winner.readings = 2 * len(paths)
    return winner


def episode(f, x):
    """Write the complementary parts and reconcile the shared boundary."""
    if f.voice != 1:
        raise ValueError("Voice 0 takes a different route after the answer")
    draft = select(f, x)
    path, grid, marks, rhythms, indices, minor = (
        draft.path,
        draft.grid,
        draft.marks,
        draft.rhythms,
        draft.indices,
        draft.minor,
    )
    w = f.width
    keys = path.labels
    for v, u in [(0, 0), (1, 2)]:
        lo = u * w
        hi = lo + 2 * w
        chords = path.chords[u : u + 3]
        saved = grid[v][hi]
        voices = [[0] * 3 for i in range(3)]
        for i in (0, 1):
            for j in range(3):
                tick = lo + j * w
                segment = grid[i][tick : tick + w]
                voices[i][j] = next((n for n in segment if n > 0), 0)
        voices[2][0] = f.home & 15
        while voices[2][0] < 18:
            voices[2][0] += 12
        preferences(f.rng, 11, 7)
        texture = Texture(chords, (f.home,) * 3, (48, 40, 24), 11, minor)
        placed = arrange(texture, voices)
        if placed:
            for j in range(3):
                if voices[v][j] > 0 and grid[v][lo + j * w] <= 0:
                    grid[v][lo + j * w] = voices[v][j]
                    rhythms[v][u + j] |= 1
        # The first fill leaves just an attack at its boundary. Successful
        # placement of the second pair adds back the sounding subdivisions.
        if placed:
            for i, row in enumerate(grid[:2]):
                for t in range(lo, hi + 1):
                    if row[t] > 0:
                        rhythms[i][t // w] |= 1 << (t % w)
        rhythms[v][u + 2] |= 1
        pair = replace(
            f,
            span=2,
            voice=v,
            offset=0,
            goal=-1,
            grid=[row[lo : hi + 1] for row in grid],
            chords=list(chords),
            local_keys=keys[u : u + 3],
            indices=indices[u : u + 2],
            rhythms=rhythms[v][u : u + 3],
            weights=preferences(f.rng, 2, 7),
            marks=marks[u : u + 3],
            target=-1,
            limit=0,
            reuse=0,
            neighbour=0,
            options=1,
            terminal_flags=1,
            moves=dict.fromkeys(range(w * 2 + 1), 0),
            last_mask=0,
            recenter=True,
            contour_weight=8,
            restricted=2,
            density=6,
            bias=4,
        )
        pair.rhythms[-1] = 1
        pair, ok = fill_line(pair, plan(f.seed).mask)
        if not u:
            pair.grid[v][-1] = saved
        minor = 0
        grid[v][lo : hi + 1] = pair.grid[v]
        marks[u : u + 3] = pair.marks
        rhythms[v][u : u + 3] = pair.rhythms
    for i in (0, 1):
        if x.lines[i][-1] > 0:
            grid[i][0] = x.lines[i][-1]
    if any(k & 32 for k in keys):
        grid[:2] = list(
            map(
                list,
                inflect_parts(
                    grid[:2],
                    path.chords,
                    w,
                    f.home,
                    (2, 2),
                    tuple(z[-2] for z in x.lines),
                    keys=keys,
                ),
            )
        )
    marks[-1] |= 32
    marks[0] |= 2
    return draft


def revisit_fragment(f, u, readings):
    """Carry forward edits made by reading the same fragment for both voices.

    The first and last harmonies can acquire ties. Inflection is repeated
    because a changed pitch at the next boundary can reverse an earlier vote.
    """
    from .review import inflect

    row = f.grid[f.voice]
    w = f.width
    start, end = u * w, (u + 2) * w
    if row[start] > 0 and row[start + 1] <= 0:
        row[start + 1] = -1
    for tick in range(end + 1, min(end + w, len(row))):
        if not row[tick]:
            row[tick] = -1
    if f.home & 32:
        if f.span < 8:
            row[:] = inflect(row, tuple(f.chords), w, f.home, strength=4)
        for _ in range(readings):
            new = inflect(
                row[start : end + 1],
                tuple(f.chords[u : u + 3]),
                w,
                f.home,
                strength=2 if u else 4,
                preceding=row[start - 1] if u else -1,
                following_chords=tuple(f.chords[u + 3 :]),
            )
            if tuple(row[start : end + 1]) == new:
                break
            row[start : end + 1] = new

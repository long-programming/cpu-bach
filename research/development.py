"""Develop the returned subject in the first destination key of a fugue.

One route uses the same exchange as the first modulation. Another keeps
the figure in the top voice, taking it up or down one degree at a time.
"""

from dataclasses import dataclass, replace

from partita.planner import plan

from .accompaniment import fill_line
from .episode import Carry, motif
from .harmony import diatonic
from .patterned import motions
from .progression import preferences, relative
from .review import inflect_parts
from .rhythm import repetition, vary
from .sequence import (
    close_tone,
    complete,
    minor_mode,
    modulate,
    profile,
    retry_bass,
    shifted,
    triads,
)
from .subject import REGISTERS, Phrase, run_phrase, window


@dataclass
class Development:
    part: Phrase
    masks: tuple
    opening: tuple
    route: str
    trials: tuple
    filled: bool
    scores: tuple = ()
    abandoned: bool = False
    carry: Carry | None = None
    saved: Phrase | None = None


def sketch(previous, n, direction, repeat, destination=None):
    """Place outer anchors one degree away and leave space for the inner notes."""
    key, w = previous.home, previous.width
    grid = [[0] * (n * w + 1) for _ in range(4)]
    chord = previous.chords[-1]
    for v in (0, 1, 3):
        note = previous.grid[v][-1]
        if note > 0:
            grid[v][:w] = [note] + [-1] * (w - 1)
        elif v != 1:
            grid[v][0] = close_tone(v, chord)
    if repeat:
        grid[3][1:w] = [0] * (w - 1)
    end = shifted(chord, key, direction)
    chords = [chord] + [-1] * (n - 1) + [end]
    for v in (0, 3):
        grid[v][-1] = diatonic(grid[v][0], direction, key, minor_mode(end, key, direction))
    if repeat:
        # Switch on the first common triad. The outer pitches use the
        # new scale and the mode of the original endpoint chord.
        if (
            destination is not None
            and key != destination
            and relative(chord, destination) in triads(destination)
        ):
            key = destination
            for v in (0, 3):
                grid[v][-1] = diatonic(
                    grid[v][0], direction, key, minor_mode(end, previous.home, direction)
                )
        for i, c in enumerate(previous.chords):
            moved = shifted(c, key, direction)
            if moved != -1:
                chords[i] = moved
    return grid, chords, key


def top_line(
    f, previous, n, direction, masks, expected, mask, record, carry=None, destination=None
):
    """Try up to four models, then use a single trial for each imitation."""
    key, w, rng = previous.home, f.width, f.rng
    grid, chords, key = sketch(previous, n, direction, bool(expected), destination)
    flags = 7 if expected else (3 if n == 2 else 1)
    if carry:
        # Fixed harmonies and upper pitches from a longer discarded chain
        # survive. Preserve bass ties wherever there is no residual pitch.
        for j, chord in enumerate(carry.chords[: n - 1], 1):
            chords[j] = chord
        for v in (0, 3):
            tail = carry.tails[v][: n * f.width - 1]
            for j, note in enumerate(tail, 1):
                if note or v == 0:
                    grid[v][j] = note
        end = len(carry.chords)
        if end < n:
            grid[0][end * f.width + 1 : (end + 1) * f.width] = [-1] * (f.width - 1)
    values = list(previous.preferences if carry else f.preferences)
    for trial in range(4):
        ids = [-1] * n
        if not flags & 2:
            ids = vary(repetition(rng, 3), 2, n)[:n]
            masks = [f.rows[i][0] for i in ids] + [1]
            if masks[-2] == 1:
                masks[-2] |= 1 << (w - 1)
        values[14] = 0
        p = replace(
            f,
            voice=0,
            span=n,
            offset=previous.offset + previous.span,
            grid=[r.copy() for r in grid],
            home=key,
            chords=chords.copy(),
            local_keys=(key,) * (n + 1),
            indices=ids,
            rhythms=masks.copy(),
            marks=[previous.marks[-1]] + [0] * n,
            weights=preferences(rng, 2, 7),
            preferences=tuple(values),
            goal=-1,
            target=-1,
            limit=0,
            reuse=0,
            neighbour=0,
            last_mask=0,
            options=flags | 2,
            terminal_flags=flags,
            recenter=True,
            moves=dict.fromkeys(range(n * w + 1), 0),
            constrain_harmony=True,
            direction=0,
            expected=expected,
            harmonic_mask=mask,
            expanded=n == 4,
            include_start=previous.grid[0][-2] == 0,
            search_history=(),
        )
        if p.rhythms[0] >= 1 << w:
            # Even an unplayable rhythm refreshes the chord suggestions.
            window(p, 0)
            p.grid[0][1 : w + 1] = [0] * w
            ok = False
        else:
            p, choices = run_phrase(p)
            ok = choices[-1].accepted
            if not ok and p.chords[len(choices)] == -1:
                p.chords[len(choices)] = p.projection.chords[0]
        record(p, ok)
        if not ok:
            return None
        if expected or trial == 3:
            break
        _, span, jumps = profile(p.grid[0])
        wide = jumps >= n and span >= 2 * (n + 1)
        # Compare with the incoming note before substituting for a rest.
        if wide and (n == 2 or p.grid[0][2 * w] not in (previous.grid[0][-1], p.grid[0][-1])):
            break
        values = [(4, 6, 8, 11, 16)[rng.draw(5)] for _ in range(32)]
        if wide:
            # A repeated endpoint halfway through the four-unit model
            # lifts the restriction to changing harmony on alternate beats.
            mask = 15
        else:
            values[12] *= 2
    return p


def chain(f, h, source, record, *, destination=None):
    """0x44b18. Shift a model by one scale degree per repetition."""
    rng, key = f.rng, h.part.home
    n = 2 if rng.draw(2) else 4
    direction = -1 if rng.draw(3) else 1
    top = h.part.grid[0][-1]
    if top > REGISTERS[0]:
        direction = -1
    elif 0 < top < REGISTERS[0] - 5:
        direction = 1
    cycles = 4 if rng.draw(3) and n == 2 else 3
    if destination is not None and key != destination:
        # The three preliminary draws are still consumed.
        n, cycles = 2, 4
    mask = 1 if n == 4 else 15
    previous = h.part
    blocks = []
    for k in range(cycles):
        key = previous.home
        if k >= 3 and relative(previous.chords[-1], key) in (key & 32, 7):
            break
        masks = f.rhythms[source : source + 2] + [1]
        expected = ()
        if k:
            masks = previous.rhythms.copy()
            if key & 32:
                # Reading the previous model again can change its minor inflections.
                before = blocks[-2] if k > 1 else h.part
                _, chords, _ = sketch(previous, n, direction, True, destination)
                lines = inflect_parts(
                    previous.grid,
                    tuple(previous.chords),
                    f.width,
                    key,
                    (2,) * 4,
                    tuple(row[-2] for row in before.grid),
                    tuple(chords[1:]),
                    keys=previous.local_keys,
                    skip_first=range(4) if before.home != key else (),
                )
                previous.grid = [list(r) for r in lines]
            expected = tuple(motions(previous.grid[0], key))
        masks[0] |= 1
        carry = h.carry if not k else None
        p = top_line(f, previous, n, direction, masks, expected, mask, record, carry, destination)
        if p is None:
            return None
        blocks.append(p)
        mask = p.harmonic_mask
        previous = p
    return blocks if destination is None or blocks[-1].home == destination else None


def harmonize(f, h, blocks, record):
    """Write the bass across the whole sequence, then add the middle voice."""

    def join(get):
        return [x for p in blocks for x in get(p)[:-1]] + [get(blocks[-1])[-1]]

    n, w = blocks[0].span, f.width
    length = n * len(blocks)
    grid = [join(lambda p: p.grid[v]) for v in range(4)]
    key = blocks[-1].home
    g = replace(
        f,
        home=key,
        span=length,
        offset=blocks[0].offset,
        grid=grid,
        chords=join(lambda p: p.chords),
        local_keys=tuple(join(lambda p: p.local_keys)),
        marks=join(lambda p: p.marks),
        indices=list(range(n)) * len(blocks),
    )
    masks = [join(lambda p: p.rhythms), [], [0] * (length + 1), []]
    pulse = plan(f.seed, f.home).mask
    filled = True
    for v in (3, 1):
        if v == 1:
            g.grid[v][1:w] = [0] * (w - 1)
            if g.grid[v][0] <= 0:
                g.grid[v][0] = close_tone(1, h.part.home)
        g = replace(
            g,
            voice=v,
            goal=-1,
            options=int(v == 3),
            target=-1,
            limit=0,
            neighbour=0,
            reuse=0,
            last_mask=0,
            weights=preferences(f.rng, 2, 7),
            terminal_flags=1,
            bias=4,
            density=6,
            restricted=2,
            recenter=True,
            direction=0,
            include_start=h.opening[v][-2] == 0,
            free_anchor=h.part.grid[v][-1] if v == 1 else None,
            rhythms=[1] + [0] * (length - 1) + [1],
            moves=dict.fromkeys(range(length * w + 1), 0),
        )
        g, ok = fill_line(g, pulse)
        record(g, ok)
        if not ok and v == 3:
            g, ok = retry_bass(g)
            record(g, ok)
        masks[v] = g.rhythms
        filled &= ok
    complete(g, tuple(r[-2] for r in h.part.grid), prior_vote=0)
    if g.chords[-1] == key:
        g.marks[-1] |= 32
    g.marks[0] |= 3
    return g, tuple(map(tuple, masks)), filled


def develop(f, x, t, h, *, late_at=None, destination=None, earlier_mask=None):
    """Select the next episode, keeping the draws from every abandoned trial."""
    trials = []

    def record(g, ok):
        trials.append((g.voice, g.span, g.rng.state, ok, tuple(g.grid[g.voice])))

    closing = earlier_mask is not None
    if not f.rng.draw(2):
        q = modulate(
            f,
            x,
            t,
            h,
            same_key=True,
            closing=closing,
            new_key=h.part.home if closing else destination,
            earlier_mask=earlier_mask,
        )
        route = "relay" if q.fallback else "exchange"
        return Development(q.part, q.masks, q.opening, route, q.trials, q.filled, carry=q.carry)
    tried = []

    def remember(g, ok):
        tried.append(g)
        record(g, ok)

    if f.rng.draw(3):
        source = t.source if t.source is not None else motif(f)
        blocks = chain(f, h, source, remember, destination=destination)
        if blocks:
            part, masks, filled = harmonize(f, h, blocks, record)
            rows = tuple(
                row[:-1] + tuple(tail) for row, tail in zip(h.opening, part.grid, strict=True)
            )
            return Development(part, masks, rows, "chain", tuple(trials), filled)
    from .cycles import compose

    part, masks, filled, name, scores, source, n, carry = compose(
        f, x, t, h, tried, record, late_at=late_at, destination=destination, closing=closing
    )
    from .bass import reread_subject

    earlier = reread_subject(f, h.opening, source, n, len(scores) * part.span // n)
    rows = tuple(row[:-1] + tuple(tail) for row, tail in zip(earlier, part.grid, strict=True))
    return Development(part, masks, rows, name, tuple(trials), filled, scores, bool(tried), carry)

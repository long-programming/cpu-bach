"""Variation by pairs in the eight-unit fugue subject."""

from dataclasses import dataclass, replace

from .harmony import chord_role
from .melody import degree
from .progression import preferences, project
from .progression import search as progress
from .review import inflect
from .rhythm import bank, repetition, vary
from .subject import REGISTERS, continuation, harmonic_search, run_phrase, start_phrase
from .voicing import Best, Passage
from .voicing import search as voice_path


def outline(line, chords, width, key, span=2):
    """Describe first attacks and optional leaps within interior harmonies."""
    last = None
    steps = []
    leaps = [99] * (span + 1)
    for unit in range(span + 1):
        notes = line[unit * width : (unit + 1) * width]
        first = next((n for n in notes if n > 0), None)
        if first is None:
            steps.append(0 if unit and notes and notes[0] == -1 else 99)
            continue
        here = degree(first, key)
        steps.append(-99 if last is None else here - last)
        last = here
        if 0 < unit < span:
            previous = first
            for pitch in notes:
                if pitch <= 0:
                    continue
                if abs(pitch - previous) > 2 and chord_role(pitch, chords[unit]):
                    leaps[unit] = degree(pitch, key) - last
                    last += leaps[unit]
                    break
                previous = pitch
    opening = degree(line[1], key) - degree(line[0], key) if min(line[:2]) > 0 else 0
    return tuple(steps), tuple(leaps), opening


def motions(line, key):
    """Step targets measured between attacks, ignoring held notes."""
    last = None
    for note in line:
        if note <= 0:
            yield 99
        else:
            here = degree(note, key)
            yield 99 if last is None else here - last
            last = here


def rank(f, shape, minor):
    """Keep three complete combinations of chord path and boundary pitches."""
    v, w = f.voice, f.width
    steps, extra, opening = shape
    delta = sum(d for d in steps + extra if abs(d) < 98)

    def rows(item, other):
        return tuple(item if i == v else other for i in range(4))

    context = Passage(
        width=w,
        key=f.home,
        minor=minor,
        chords=(),
        keys=(f.home,) * 3,
        registers=REGISTERS,
        offsets=rows(6 + int(3 * delta / 4), 0),
        steps=rows(steps, (99,) * 3),
        second=rows(extra, (99,) * 3),
        groups=rows((0, -1, 1), (-1,) * 3),
        opening=rows(opening, 0)[:2],
        entries=(),
        distance_cost=8,
        doubling_cost=8,
        contour_weight=0,
        preserve=False,
        ascending=False,
    )
    p, state = harmonic_search(f, 1, voicing=True)
    best = Best()
    paths = {}
    # The next harmony uses the preceding voicing workspace, even when
    # the entering note was initially silent.
    grid = [row.copy() for row in f.grid]
    for cost in progress(p, state, 1, 0, False):
        chords = tuple(state.chords)
        old = best.scores.copy()
        voice_path(replace(context, chords=chords), grid, int(cost / 8), best)
        for i, score in enumerate(best.scores):
            if old[i] != score:
                paths[i] = chords
    f.projected = tuple(project(state.values, state.options, state.tags, f.projected, [0] * 12)[1])
    return [(i, best.scores[i], paths[i], best.saved[i][v][::w]) for i in sorted(paths)]


@dataclass
class Memory:
    """A failed path search can resurrect a winner from an earlier proposal."""

    saved: tuple | None = None
    minor: int = 0
    failed: bool = False
    projected: tuple = (0,) * 12


def record(memory, decisions):
    last = decisions[-1]
    memory.failed = not last.accepted
    memory.minor = last.history[3] & 2
    return ([d.history[4] if d.accepted else 0 for d in decisions] + [0])[:2]


def source_motion(f, source, chords, entry):
    """Preparing an imitation can also change the source.

    Its last attack may be the new entry pitch. A held note fills any
    empty subdivisions immediately after the far boundary.
    """
    line, w = f.grid[f.voice], f.width
    start, end = source * w, (source + 2) * w
    if line[start] > 0 and line[start + 1] == 0:
        line[start + 1] = -1
    if line[end] > 0 and f.rhythms[source + 2] < 1 << w:
        f.rhythms[source + 2] |= 1
    for i in range(end + 1, min(len(line), end + w)):
        if line[i] == 0:
            line[i] = -1
    original = line[start : end + 1]
    if source + 2 == f.span:
        original[-1] = entry
    if f.home & 32:
        original = inflect(
            original,
            tuple(f.chords[source : source + 3]),
            w,
            f.home,
            strength=2 if source else 4,
            preceding=line[start - 1] if start else -1,
            following_chords=tuple(f.chords[source + 3 :]) or chords[1:],
        )
        line[start:end] = original[:-1]
    return tuple(motions(original, f.home))


def fill(f, template, source, chords, pitches, memory):
    """Try exact motion, then free motion, then a different rhythm.

    Both fallbacks count as one relaxation when comparing candidates.
    The last attempt draws indices from the most recent rhythm bank.
    """
    rng, w, v = f.rng, f.width, f.voice
    expected = source_motion(f, source, chords, pitches[0])
    for attempt, flags in enumerate((7, 3, 1)):
        values = list(f.preferences)
        indices = []
        masks = f.rhythms[source : source + 2] + [1]
        masks[0] |= 1
        if flags == 7:
            values[29:31] = 16, 4
        if flags == 1:
            indices = vary(repetition(rng, 3), 2, 2)
            masks = [f.rows[i][0] for i in indices[:2]] + [1]
            if masks[1] == 1:
                masks[1] |= 1 << (w - 1)
        draft = [[0] * (2 * w + 1) for _ in range(4)]
        draft[v][::w] = pitches
        if attempt and pitches[0] > 0:
            draft[v][1] = -1
        pair = replace(
            template,
            goal=-1,
            grid=draft,
            chords=list(chords),
            rhythms=masks,
            marks=[f.marks[-1], 0, 0],
            indices=indices,
            preferences=tuple(values),
            weights=preferences(rng, 2, 7),
            options=flags | 2,
            expected=expected,
            terminal_flags=flags,
            moves=dict.fromkeys(range(2 * w + 1), 0),
        )
        # An unusable mask from a failed pair has no feasible first window.
        if masks[0] >= (1 << w):
            memory.failed = True
            grades = [0, 0]
            continue
        pair, choices = run_phrase(pair)
        grades = record(memory, choices)
        if not memory.failed:
            break
    return pair, grades, attempt == 0


def adapt(f, source, goal, memory):
    """Revoice an earlier pair from the current boundary, then fill between notes."""
    rng, w, v = f.rng, f.width, f.voice
    line = f.grid[v]
    start = source * w
    shape = outline(line[start:], f.chords[source:], w, f.home)
    grid = [[0] * (2 * w + 1) for _ in range(4)]
    grid[v][0] = line[-1]
    template = replace(
        f,
        span=2,
        goal=goal,
        offset=f.span,
        prefix=(),
        recenter=True,
        weights=preferences(rng, 258, 7),
        grid=grid,
        chords=[f.chords[-1], -1, -1],
        target=-1,
        indices=[],
        limit=0,
        reuse=0,
        neighbour=0,
    )
    best = None
    for _, score, chords, pitches in rank(template, shape, memory.minor):
        pair, grades, matched = fill(f, template, source, chords, pitches, memory)
        priority = (matched, score)
        if best is None or priority > best:
            best = priority
            memory.saved = (
                pair.grid[v][:],
                pair.chords,
                pair.rhythms,
                pair.marks,
                grades,
                pair.indices[:2] or [-1, -1],
            )
    f.projected = memory.projected = template.projected
    # Restore the winning music but leave the last search's failure flag
    # and random stream intact. The choice can affect the next review.
    if memory.saved is None:
        memory.saved = ([0] * (2 * w + 1), [0] * 3, [0] * 3, [0] * 3, [0] * 2, [-1, -1])
    notes, chords, masks, marks, grades, indices = map(list, memory.saved)
    if notes[0] > 0 and notes[1] == 0:
        notes[1] = -1
    if line[-1] > 0:
        notes[0] = line[-1]
    if f.home & 32:
        notes = list(inflect(notes, tuple(chords), w, f.home, preceding=line[-2]))
    if goal & 15 == 0:
        marks[-1] |= 32
    grid[v] = notes
    return replace(
        template, grid=grid, chords=chords, rhythms=masks, marks=marks, indices=indices
    ), grades


def patterned(seed, setup, rng, voice, memory, observe=None):
    """Construct four pairs. A pass without a single variation is discarded."""
    while True:
        f, choices = run_phrase(
            replace(start_phrase(seed, setup, rng, voice), projected=memory.projected)
        )
        memory.projected = f.projected
        grades = record(memory, choices)
        slots = [i & 3 for i in f.pair_pattern[:4]]
        sources = {slots[0]: 0}
        copied = False
        if observe:
            observe(f, grades, memory)
        for slot, goal in zip(slots[1:], (-1, 7, f.home & 32)):
            src = sources.get(slot)
            line = f.grid[voice]
            if src is not None and line[-1] != line[src * f.width]:
                pair, more = adapt(f, src, goal, memory)
                copied = True
            else:
                sources[slot] = f.span
                f.rows = bank(rng, f.width, setup.mask, f.phases)
                pair, choices = run_phrase(continuation(f, replace(setup, rows=f.rows), goal))
                more = record(memory, choices)
                memory.projected = f.projected = pair.projected
            line[-1:] = pair.grid[voice]
            f.chords[-1:] = pair.chords
            f.rhythms[-1:] = pair.rhythms
            f.marks[-1:] = pair.marks
            f.indices[f.span : f.span + 2] = pair.indices[:2]
            f.span += 2
            grades.extend(more)
            if observe:
                observe(f, grades, memory)
        if copied:
            return f, grades

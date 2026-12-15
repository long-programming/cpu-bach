"""Adapt a short subject while moving to the dominant."""

from dataclasses import dataclass, replace

from .harmony import chord_role
from .patterned import outline
from .progression import absolute, preferences
from .progression import search as progress
from .subject import REGISTERS, harmonic_search, vocabulary
from .voicing import Best, Passage
from .voicing import search as voice_path


def close_keys(minor):
    """Build neighboring keys from the five other non-diminished scale triads."""
    scale = (0, 2, 3, 5, 7, 8, 10) if minor else (0, 2, 4, 5, 7, 9, 11)
    for i, root in enumerate(scale):
        if i and (scale[(i + 4) % 7] - root) % 12 == 7:
            yield root | (32 if (scale[(i + 2) % 7] - root) % 12 == 3 else 0)


def common_chords(minor):
    """Triads shared with a nearby key, plus the dominant seventh."""
    triads = set(close_keys(minor))
    if minor:
        triads.remove(39)
        triads.update((32, 50, 7))
    else:
        triads.update((0, 59))
    return triads | {71}


@dataclass(frozen=True)
class Path:
    score: int
    chords: tuple
    keys: tuple
    rows: tuple

    @property
    def labels(self):
        """A pivot changes the key of the following unit."""
        return self.keys[:2] + self.keys[1:-1]


def entry_pitch(f):
    """Answer a tonic with its fifth, and a third or fifth with the tonic."""
    voice = 1 - f.voice
    line = f.grid[f.voice]
    first = next(t for t in line if t > 0)
    pitch = ((f.home & 15) + (7 if chord_role(first, f.home) == 1 else 0)) % 12
    while pitch <= REGISTERS[voice] - 6:
        pitch += 12

    return pitch


def rank_paths(f, inspect=None):
    """Find up to three realizations of the subject's contour in changing keys.

    Modulation can occur at an intermediate common chord. Both the imitation
    and prospective accompaniment are scored against each passage. Only
    the imitation's boundary notes are retained for interpolation.
    """
    n, w = f.span, f.width
    voice = 1 - f.voice
    line = f.grid[f.voice]
    key = absolute(7 | (f.home & 32), f.home)
    pitch = entry_pitch(f)

    g = replace(
        f,
        weights=preferences(f.rng, 258, 7),
        home=key,
        goal=key & 32,
        chords=[f.chords[-1]] + [-1] * n,
    )
    steps, extra, opening = outline(line, f.chords, w, f.home, n)
    delta = sum(d for d in steps + extra if abs(d) < 98)

    def part(value, default):
        return tuple(value if i == voice else default for i in range(4))

    offsets = [6, 6, 0, 0]
    offsets[voice] += int(3 * delta / 4)
    context = Passage(
        width=w,
        key=key,
        minor=f.minor,
        chords=(),
        keys=(),
        registers=REGISTERS,
        offsets=tuple(offsets),
        steps=part(steps, (99,) * (n + 1)),
        second=part(extra, (99,) * (n + 1)),
        groups=part((0,) + (-1,) * (n - 1) + (1,), (-1,) * (n + 1)),
        opening=(opening, opening),
        entries=((voice, 0, 2 * voice), (voice, n, 2 * voice + 1)),
        distance_cost=8,
        doubling_cost=8,
        contour_weight=8,
        preserve=False,
        ascending=False,
    )
    grid = [[0] * (n * w + 1) for _ in range(4)]
    grid[voice][0] = pitch
    grid[1 - voice][0] = line[-1]
    return fit_paths(g, context, grid, f.home, inspect)


def fit_paths(
    g,
    context,
    grid,
    origin,
    inspect=None,
    *,
    secondary=False,
    late_at=None,
    established=None,
    include_bass=False,
):
    """Use the same voicing workspace across successive harmonic paths."""
    p, state = harmonic_search(g, 1, voicing=True)
    p.style = 2048 if origin == g.home else 0
    p.vocabulary = tuple(vocabulary(mode, g.weights) for mode in (False, True))
    p.pivots = tuple(common_chords(mode) for mode in (False, True))
    p.destinations = tuple(tuple(close_keys(mode)) for mode in (False, True))
    state.keys[0] = origin
    if secondary:
        # A dominant seventh can become V7 of IV or V7 of V across a pivot.
        from .progression import weight

        for mode, rules in enumerate(p.vocabulary):
            p.pivots[mode].update((64, 66))
            for source, target, index in (
                (64, 5 | 32 * mode, 9 + 2 * mode),
                (66, 71, 10 + 2 * mode),
            ):
                score = weight(source, target, index, 0, p.flags, g.weights)
                rules[source] = (index, [(target, score)])
    best = Best()
    paths = {}
    if established is None:
        established = origin != g.home
    # The three overlapping entrances use a four-unit theme and keep
    # the bass placement. The other controllers use the eight-unit scale.
    divisor = 144 // (5 if include_bass else 9)
    for grade in progress(p, state, 1, 0, established):
        passage = replace(context, chords=tuple(state.chords), keys=tuple(state.keys))
        if inspect:
            inspect(passage, grade)
        old = best.scores.copy()
        voice_path(passage, grid, int(grade / divisor), best)
        for i, value in enumerate(best.scores):
            if old[i] != value:
                paths[i] = Path(
                    value,
                    passage.chords,
                    passage.keys,
                    best.saved[i] if include_bass else best.saved[i][:2],
                )
        # At 0x23478 the player can stop the *next* harmonic search.
        # Retain the just-completed voicing, including any change of leader.
        if late_at is not None and state.leaves >= max(8, late_at) and best.scores[0] > -9999:
            break
    # The projection is also updated after a full voicing search.
    # An unplayable bass later reads the entry for pitch class zero.
    g.projection.update(state)
    return [paths[i] for i in sorted(paths)]


def imitate(f, path, flags, inspect=None):
    """Fit a ranked path using motion and rhythm (7), rhythm (3), or new draws (1)."""
    from .patterned import motions
    from .rhythm import repetition, vary
    from .subject import run_phrase

    n, w, voice = f.span, f.width, 1 - f.voice
    grid = [[0] * (w * n + 1) for _ in range(4)]
    grid[f.voice][:w] = [f.grid[f.voice][-1]] + [-1] * (w - 1)
    grid[voice][::w] = path.rows[voice][::w]
    if flags != 7:
        grid[voice][1] = -1
    values = list(f.preferences)
    indices = []
    masks = f.rhythms.copy()
    if flags == 7:
        values[29:31] = 16, 4
    if flags == 1:
        indices = vary(repetition(f.rng, 3), 2, n)
        masks = [f.rows[i][0] for i in indices[:n]] + [1]
        if masks[-2] == 1:
            masks[-2] |= 1 << (w - 1)
    expected = list(motions(f.grid[f.voice], f.home))
    if flags != 1 and abs(expected[1]) > 1 and expected[1] != 99 and masks[0] & 1:
        masks[0] -= 1
    if not masks[0] & 1:
        expected[1] = 99
    # The first key label stays in place. Subsequent changes take effect
    # one unit after the corresponding harmonic pivot.
    part = replace(
        f,
        voice=voice,
        home=path.keys[-1],
        goal=-1,
        grid=grid,
        chords=list(path.chords),
        local_keys=path.labels,
        indices=indices,
        rhythms=masks,
        weights=preferences(f.rng, 2, 7),
        preferences=tuple(values),
        offset=n,
        marks=[f.marks[-1]] + [0] * n,
        target=-1,
        limit=0,
        reuse=0,
        neighbour=0,
        options=flags | 2,
        terminal_flags=flags,
        moves=dict.fromkeys(range(n * w + 1), 0),
        last_mask=0,
        expected=tuple(expected),
        recenter=flags != 7,
        include_start=True,
        contour_weight=8,
    )
    return run_phrase(part, inspect)


def compete(f, inspect=None):
    """Keep the imitation that needs the least relaxation, then the highest path grade."""
    best = None
    winner = None
    for path in rank_paths(f):
        for flags in (7, 3, 1):
            candidate, decisions = imitate(f, path, flags, inspect)
            if decisions[-1].accepted:
                break
        merit = (flags == 7, path.score)
        if best is None or merit > best:
            best = merit
            winner = candidate
    if winner is None:
        raise ValueError("No harmonic path for this imitation")
    # The last search sets the minor scale even if an earlier candidate wins.
    winner.minor = decisions[-1].history[3] & 2
    return winner, best[0]


def overlap(f, inspect=None):
    """First exchange of a four- or six-unit subject."""
    from .fugue import Entry, accompany

    winner, exact = compete(f)
    v = winner.voice
    entry = Entry(
        v,
        winner.home,
        0,
        tuple(winner.grid[v]),
        tuple(winner.chords),
        tuple(winner.rhythms),
        tuple(winner.marks),
    )
    partner, filled = accompany(
        f,
        f,
        entry,
        inspect,
        local_keys=winner.local_keys,
        indices=winner.indices,
        minor=winner.minor,
    )
    return partner, winner, exact, filled


def reconcile(f, part, winner):
    """Restore the entrances and resolve shared alterations at each key change."""
    from .review import inflect_parts

    v = winner.voice
    part.grid[v][0] = entry_pitch(f)
    part.grid[1 - v][0] = f.grid[1 - v][-1]
    if any(k & 32 for k in part.local_keys):
        previous = tuple(row[-2] for row in f.grid[:2])
        lines = inflect_parts(
            part.grid[:2],
            tuple(part.chords),
            part.width,
            part.home,
            (2, 2),
            previous,
            keys=part.local_keys,
        )
        part.grid[:2] = [list(row) for row in lines]
    part.marks[-1] |= 32
    return part

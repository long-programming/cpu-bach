"""Seed-driven first phrase of a type 7 fugue. No disc or emulator inputs.

The harmonic grammar describes the observed successful transitions in this
short horizon. It intentionally omits branches that cannot finish here.
"""

from dataclasses import dataclass, field, replace

from partita.planner import Stream, plan

from .harmony import boundary, chord_role, diatonic, vertical
from .melody import FAIL, Context
from .melody import search as melody
from .progression import Plan, State, absolute, preferences, project, relative, weight
from .progression import search as progress
from .rhythm import bank, entrance, initial_mask, repetition, vary
from .voicing import movement_key


def vocabulary(minor, p, flags=258, *, expanded=False):
    """Home-key pathways grouped by harmonic function.

    Each rule has a source weight index and ordered (cost index, destination)
    pairs. Locations omitted from a cost sequence still affect the next cost.
    The general search handles dominant-seventh simplification and holds.
    """
    tonic, subdominant, dominant, seventh = (32 if minor else 0), (37 if minor else 5), 7, 71
    rules = {}

    def add(source, index, *moves):
        routes = []
        for column, target in moves:
            routes.append((target, weight(source, target, index, column, flags, p)))
        rules[source] = (index, routes)

    leading, submediant = 59, 8 if minor else 41
    add(seventh, 2, (0, tonic), (1, submediant))
    add(dominant, 1, (0, tonic), (1, seventh), (2, submediant))
    if minor:
        add(seventh, 2, (0, tonic), (1, submediant), (2, leading))
        add(tonic, 0, (0, subdominant), (1, seventh), (2, 50))
        add(subdominant, 6, (0, seventh), (1, 50), (2, leading), (3, 10))
        mediant, subtonic, minor_dominant, supertonic = 3, 10, 39, 50
        add(leading, 3, (0, tonic), (1, dominant), (2, submediant))
        add(supertonic, 5, (0, seventh), (1, mediant))
        add(submediant, 7, (0, supertonic), (1, mediant), (2, subtonic))
        add(mediant, 8, (0, submediant), (1, subtonic), (2, minor_dominant))
        add(subtonic, 9, (0, mediant), (1, tonic))
        add(minor_dominant, 10, (0, subdominant), (1, submediant))
    else:
        supertonic, mediant, suspended = 34, 36, 135
        add(leading, 3, (0, mediant), (1, tonic), (2, seventh), (3, submediant))
        add(mediant, 8, (0, submediant))
        add(tonic, 0, (0, subdominant), (1, seventh), (2, submediant), (3, supertonic))
        add(subdominant, 6, (0, leading), (1, seventh), (2, supertonic), (3, suspended))
        add(supertonic, 5, (0, seventh), (1, leading), (2, suspended))
        add(submediant, 7, (0, supertonic), (1, subdominant))
        add(suspended, 4, (0, seventh))
    if expanded:
        # A longer sequence can reach the dominants of IV and V. In
        # major it can also visit V of vi and V of ii, in that order.
        def extend(source, *targets):
            index, routes = rules[source]
            for target in targets:
                routes.append((target, weight(source, target, index, len(routes), flags, p)))

        of_iv, of_v = 64, 66
        extend(tonic, of_iv)
        add(of_iv, 11 if minor else 9, (0, subdominant))
        add(of_v, 12 if minor else 10, (0, seventh))
        extend(submediant, of_v)
        if not minor:
            of_vi, of_ii = 68, 73
            extend(dominant, of_vi, of_iv)
            extend(seventh, of_vi, of_iv)
            extend(subdominant, of_v)
            extend(mediant, of_ii)
            add(of_ii, 11, (0, supertonic), (1, of_v))
            add(of_vi, 12, (0, submediant), (1, of_ii))
    return rules


@dataclass
class Projection:
    """Keep the last recommended chord and its key for each pitch class.

    All passages and retries of one piece share this state. A zero chord
    can mean C major, so a separate key must survive even in that slot.
    """

    chords: tuple = (0,) * 12
    keys: tuple = (0,) * 12

    def update(self, state):
        grades, chords, keys = project(
            state.values, state.options, state.tags, self.chords, self.keys
        )
        self.chords = tuple(chords)
        self.keys = tuple(keys)
        return grades, chords


@dataclass
class Phrase:
    seed: int
    voice: int
    home: int
    goal: int
    span: int
    width: int
    phases: tuple
    rows: tuple
    indices: list
    weights: list
    preferences: tuple
    rhythms: list
    chords: list
    grid: list
    marks: list
    moves: dict
    rng: Stream
    target: int
    pair_pattern: tuple = ()
    offset: int = 0
    prefix: tuple = ()
    projection: Projection = field(default_factory=Projection)
    last_mask: int = 0
    reuse: int = 0
    neighbour: int = 0
    limit: int = 0
    options: int = 2
    expected: tuple = ()
    terminal_flags: int = 0
    recenter: bool = False
    include_start: bool = False
    direction: int = 0
    restricted: int = 0
    density: int = 0
    bias: int = 2
    local_keys: tuple = ()
    contour_weight: int = 0
    minor: int = 0
    constrain_harmony: bool = False
    enabled: int = 0
    earlier: int = 0
    harmonic_mask: int = 15
    expanded: bool = False
    search_history: tuple = ()
    free_anchor: int | None = None
    original_line: tuple = ()
    stay_in_key: bool = False


REGISTERS = (48, 40, 32, 24)


def prepare(seed):
    setup = plan(seed)
    rng = Stream(setup.state)
    voice = rng.draw(2)
    return start_phrase(seed, setup, rng, voice)


def phase_weights(setup):
    if setup.width == 6 and setup.mask == 45:
        return (8, 2, 4, 6, 7, 3, 5, 3)
    return (8, 4 if setup.width == 3 else 2, 6, 4, 7, 3, 5, 3)


def start_phrase(seed, setup, rng, voice):
    width = setup.width
    home = setup.keys[0]
    goal = home & 32
    phases = phase_weights(setup)
    span = 4
    rows = setup.rows
    pair_pattern = ()
    if setup.length == 8:
        span = 2
        goal = -1
        pair_pattern = tuple(repetition(rng, 3))
        rows = bank(rng, width, setup.mask, phases)
    elif setup.length == 6:
        if not rng.draw(2):
            goal = 7
    indices = vary(repetition(rng, 3), 2, span)
    rhythms = [rows[index][0] for index in indices[:span]]
    if rhythms[-1] == 1:
        rhythms[-1] |= 1 << (width - 1)
    rhythms[0] = initial_mask(rhythms[0], width, setup.length)
    rhythms.append(1)
    chords = [home] + [-1] * (span - 1) + [absolute(goal, home) if goal >= 0 else -1]
    if rhythms[0] == 4:
        chords[1] = home
    pitch = entrance(REGISTERS[voice], home, voice, False)
    if not voice and not rhythms[0] & 1 and rng.draw(2):
        pitch -= 5
        chords[1] = home
    weights = preferences(rng, 258, 7)
    target = -1
    if not voice and not goal & 15:
        target = home & 15
        while target < REGISTERS[voice] - 6:
            target += 12
    grid = [[0] * (span * width + 1) for _ in range(4)]
    grid[voice][0] = pitch
    values = list(setup.values)
    values[14] = 0
    return Phrase(
        seed,
        voice,
        home,
        goal,
        span,
        width,
        phases,
        rows,
        indices,
        weights,
        tuple(values),
        rhythms,
        chords,
        grid,
        [voice + 4] + [0] * span,
        dict.fromkeys(range(span * width + 1), 0),
        rng,
        target,
        pair_pattern,
    )


def harmonic_search(f, u, *, voicing=False):
    """Set up either a boundary projection or a full phrase for voicing."""
    n = f.span + 1
    flags = 2 if f.offset and not voicing else 258
    rules = vocabulary(f.home & 32, f.weights, flags)
    p = Plan(
        home=f.home,
        end=f.span,
        goal=f.goal,
        period=2,
        mask=f.harmonic_mask,
        flags=flags,
        style=2048 if voicing or f.stay_in_key else 0,
        costs=f.weights[2:],
        fixed=(
            tuple(zip(*(row[:: f.width] for row in f.grid))) if f.constrain_harmony else [()] * n
        ),
        vocabulary=(rules, rules),
        destinations=((), ()),
        pivots=((), ()),
        focus=u,
        callback=voicing,
    )
    s = State(
        chords=f.chords.copy(),
        keys=[f.home] * n,
        edges=[0] * n,
        grades=[0] * (n + 1),
        floors=[FAIL] * (n + 1),
        best=-999,
        winner=(),
        slot=0,
        values=[FAIL] * 9,
        options=[0] * 9,
        tags=[0] * 9,
        leaves=0,
        stop=False,
    )
    if f.expanded and not voicing:
        from .imitation import close_keys, common_chords

        p.vocabulary = tuple(vocabulary(mode, f.weights, flags, expanded=True) for mode in (0, 1))
        p.destinations = tuple(tuple(close_keys(mode)) for mode in (0, 1))
        p.pivots = tuple(common_chords(mode) | {64, 66} for mode in (0, 1))
        # The 100-leaf threshold spans successive decisions within a
        # single trial. The running best and leaf count survive each window.
        if u > 1 and f.search_history:
            s.best, s.leaves = f.search_history
    return p, s


def alternatives(f, u):
    """One unresolved boundary, indexed by the next harmonic unit."""
    p, s = harmonic_search(f, u)
    established = True
    if f.expanded:
        established = f.chords[0] == f.home
        if f.local_keys:
            s.keys = list(f.local_keys)
            established = f.chords[0] == s.keys[0]
    for _ in progress(p, s, u, 0, established):
        raise AssertionError("Unexpected voicing callback")
    if f.expanded:
        f.search_history = s.best, s.leaves
    return s


def reference(f, j):
    if f.indices and j < f.span and f.indices[j] != -1:
        for gap in (1, 2, 4):
            if j >= gap and f.indices[j - gap] == f.indices[j]:
                return j - gap
    return -1


def window(f, u):
    v, w = f.voice, f.width
    line = f.grid[v]
    tick = u * w
    start = line[tick]
    fixed = tuple(line[tick : tick + w + 1])
    scratch = [[0] * 9 for _ in range(8)]
    scratch[v][0] = start
    for i, row in enumerate(f.grid):
        if i != v:
            held = -1
            for j, n in enumerate(row[tick : tick + w + 1]):
                if n > 0:
                    held = n
                scratch[i][j] = held if n == -1 else n
    refs = reference(f, u), reference(f, u + 1)
    known = f.chords[u + 1]
    match = None
    if known == -1:
        s = alternatives(f, u + 1)
        grades, chords = f.projection.update(s)
    else:
        grades, chords = [0] * 12, [known] * 12
        if refs[1] != -1:
            match = chord_role(line[refs[1] * w], f.chords[refs[1]])
    scale = f.local_keys[u + 1] if f.local_keys else f.home
    if known >= 0:
        scale, _ = movement_key(known, scale, 0)
    upcoming = boundary(
        chords=chords,
        base=grades,
        key=f.home,
        voice=v,
        elapsed=u + 1,
        span=f.span,
        changed=known != f.chords[u],
        flags=f.goal,
        enabled=f.enabled,
        earlier=f.earlier,
        reference=match,
        match=f.preferences[16],
        fixed=fixed[-1] if f.options & 1 else 0,
        sounding=tuple(row[tick + w] for row in f.grid),
        doubling=f.preferences[17],
        scale=scale,
    )
    rhythm = f.rhythms[u]
    ignore = max(0, (rhythm & -rhythm).bit_length() - 1)
    line[tick : tick + ignore] = [-1 if u else 0] * ignore
    line[tick + ignore] = start
    # A completely tied unit keeps its anchor for scoring, but the search
    # must look back to the previous sounding pitch.
    if not rhythm:
        line[tick : tick + w] = [-1] * w
    if ignore and f.options & 1:
        fixed = fixed[:ignore] + (start,) + fixed[ignore + 1 :]
    masks = f.rhythms.copy()
    masks[u + 1] = 5
    local = f.local_keys[u] if f.local_keys else f.home
    minor = 2 if relative(f.chords[u], local) in (37, 3, 8, 50, 39, 10) else 1
    bias = f.bias
    if not f.goal & 15:
        bias -= {1: 6, 2: 2}.get(f.span - u, 0)
    c = Context(
        voice=v,
        start=0,
        first=tick + 1,
        width=w,
        span=f.span,
        key=f.home,
        minor=minor,
        registers=REGISTERS,
        target=f.target,
        direction=f.direction,
        flags=f.goal,
        terminal_flags=f.terminal_flags,
        restricted=f.restricted,
        options=f.options,
        enabled=f.enabled,
        contour_weight=f.contour_weight,
        transpose=bias + 4 * f.direction,
        density=f.density,
        pattern=(1 << w) - 1,
        fixed=fixed,
        expected=dict(enumerate(f.expected)),
        preferences=f.preferences,
        phases=f.phases,
        degrees=(3, 0, 0, 1, 2, 0, 0),
        reuse=f.reuse,
        neighbour=f.neighbour,
        limit=f.limit,
        ignore=ignore,
        reference=refs,
        chords=tuple(f.chords),
        keys=f.local_keys or (f.home,) * (f.span + 1),
        marks=tuple(f.marks),
        rhythms=tuple(masks),
        scratch=scratch,
        grid=f.grid,
        moves=f.moves,
        upcoming=tuple(upcoming),
        rng=Stream(f.rng.state),
        maxima=[FAIL] * (w + 1),
    )
    if f.prefix:
        # A fresh entry after an aborted phrase may still reach backwards
        # across the silent gap when finding the last sounding pitch.
        c.start = len(f.prefix)
        c.first += c.start
        c.grid = [
            ([0] * c.start if i != v else list(f.prefix)) + row for i, row in enumerate(f.grid)
        ]
        c.chords = (f.home,) * f.offset + c.chords
        c.keys = (f.home,) * f.offset + c.keys
        c.marks = (0,) * f.offset + c.marks
        c.rhythms = (0,) * f.offset + c.rhythms
        c.reference = tuple(x + f.offset if x >= 0 else -1 for x in refs)
    return c, chords


def advance(f, u, c, chords, notes, steps, history):
    w = f.width
    t = u * w
    line = f.grid[f.voice]
    line[t] = c.fixed[0] if f.rhythms[u] & 1 else (-1 if u and f.options & 1 else 0)
    # Rhythm-only retries use the initial pitch at a delayed boundary.
    if (f.terminal_flags == 2 or f.free_anchor is not None) and not f.rhythms[u] & 1:
        anchor = f.free_anchor if f.free_anchor is not None else line[0]
        line[t] = anchor if u else c.fixed[0]
    tag = history[3]
    f.last_mask = f.rhythms[u]
    if tag & 4:
        f.marks[u + 1] |= 8
    if tag & 1:
        line[t] = -1
        f.rhythms[u] &= ~1
        f.marks[u] |= 8
    elif tag & 2:
        line[t] = diatonic(line[t], 1, f.home, 2)
    line[t + 1 : t + w + 1] = notes
    f.moves.update(enumerate(steps, t + 1))
    last = line[t]
    f.limit = 1
    for pitch in notes[:-1]:
        if pitch > 0:
            last = pitch
            f.limit = 1
        else:
            f.limit += 1
    f.reuse = int(
        abs(steps[-1]) <= 1 and bool(chord_role(last, f.chords[u])) and not f.marks[u + 1] & 8
    )
    f.neighbour = int(notes[-1] > last + 2)
    if f.chords[u + 1] == -1:
        f.chords[u + 1] = chords[notes[-1] % 12]
        if u == 0 and not f.offset and not f.rhythms[0] & 1 and chord_role(notes[-1], f.home):
            f.chords[1] = f.home
    f.rng.state = c.rng.state
    f.rng.draws += c.rng.draws


@dataclass
class Decision:
    grade: int
    notes: tuple
    steps: tuple
    history: tuple
    trials: int
    state: int
    accepted: bool


def decide(f, u, inspect=None):
    """Run one window and commit its winner. Stop the phrase on failure."""
    c, chords = window(f, u)
    if inspect:
        inspect(c)
    notes, steps = [0] * f.width, [0] * f.width
    history = [1 << f.voice, 0, 0, 0, 0, 0, -1]
    if f.local_keys:
        col = [r[u * f.width] for r in f.grid]
        col[f.voice] = c.fixed[0]
        same, a, b = vertical(c.fixed[0], col)[0]
        history[:3] = [same, b, a]
    grade = melody(c, notes, steps, history)
    accepted = grade >= -7500 and notes[-1] > 0
    if accepted:
        advance(f, u, c, chords, notes, steps, history)
    else:
        # 0x287e8 zeros the notes and steps, but the previous winning
        # mask remains in the caller's frame.
        if f.local_keys:
            t = u * f.width
            f.rhythms[u] = f.last_mask if u else 1 << f.width
            if f.rhythms[u] & 1:
                f.grid[f.voice][t] = c.fixed[0]
            elif f.terminal_flags == 2:
                f.grid[f.voice][t] = f.grid[f.voice][0] if t else c.fixed[0]
            f.grid[f.voice][t + 1 : t + f.width + 1] = [0] * f.width
            f.rng.state = c.rng.state
            f.rng.draws += c.rng.draws
        elif u:
            f.rhythms[u] = f.last_mask
            advance(f, u, c, chords, [0] * f.width, [0] * f.width, history)
        else:
            f.grid[f.voice][1 : f.width + 1] = [0] * f.width
            if f.span == 2:
                if f.prefix or not f.rhythms[0] & 1:
                    f.grid[f.voice][0] = 0
                if f.chords[1] == -1:
                    f.chords[1] = chords[0]
                f.rhythms[0] = 1 << f.width
            f.rng.state = c.rng.state
            f.rng.draws += c.rng.draws
    return Decision(
        grade, tuple(notes), tuple(steps), tuple(history), c.rng.draws, c.rng.state, accepted
    )


def finish(f):
    """0x37128, ordinary upper voice at unit zero, followed by 0x28e98."""
    line = f.grid[f.voice]
    pitches = [n for n in line if n > 0]
    if f.restricted:
        last = None
        for t, n in enumerate(line[:-1]):
            if n <= 0:
                continue
            if n == last:
                line[t] = -1
                f.rhythms[t // f.width] &= ~1
            last = n
    else:
        for t in range(1, len(line) - 1, f.width):
            if line[t] > 0 and line[t - 1] == line[t]:
                line[t - 1] = -1
                f.rhythms[t // f.width] &= ~1
    if f.voice == 3 and not f.goal & 15:
        # Before a tonic landing, change the last non-dominant attack
        # of the previous unit to the fifth in the bass register.
        fifth = ((f.chords[-1] & 15) + 7) % 12
        for i in range(len(line) - 2, len(line) - f.width - 2, -1):
            if line[i] > 0 and line[i] % 12 != fifth:
                line[i] = 18 + (fifth - 18) % 12
                break
    if f.recenter and pitches:
        distance = sum(pitches) // len(pitches) - REGISTERS[f.voice]
        if abs(distance) > 9:
            for i in range(
                0
                if (f.prefix and (not f.local_keys or not f.prefix[-1])) or f.include_start
                else 1,
                len(line),
            ):
                if line[i] > 0:
                    line[i] += 12 if distance < 0 else -12
    if not f.goal & 15:
        f.marks[-1] |= 32


def compose(seed, inspect=None):
    """First attempt up to the first phrase boundary, before subject review."""
    return run_phrase(prepare(seed), inspect)


def run_phrase(f, inspect=None):
    decisions = []
    for u in range(f.span):
        choice = decide(f, u, inspect)
        decisions.append(choice)
        if not choice.accepted:
            break
    finish(f)
    return f, decisions


def continuation(f, setup, goal):
    """Start a new two-unit segment, inheriting the preceding boundary."""
    rng = f.rng
    indices = vary(repetition(rng, 3), 2, 2)
    rhythms = [setup.rows[index][0] for index in indices[:2]]
    if rhythms[-1] == 1:
        rhythms[-1] |= 1 << (f.width - 1)
    rhythms.append(1)
    grid = [[0] * (2 * f.width + 1) for _ in range(4)]
    grid[f.voice][0] = f.grid[f.voice][-1]
    prefix = ()
    if not grid[f.voice][0]:
        prefix = tuple(f.grid[f.voice][:-1])
        grid[f.voice][0] = entrance(REGISTERS[f.voice], f.chords[-1], f.voice, False)
        rhythms[0] = initial_mask(rhythms[0], f.width, setup.length)
    chords = [f.chords[-1], -1, absolute(goal, f.home) if goal >= 0 else -1]
    values = list(setup.values)
    values[14] = 0
    target = -1
    if not f.voice and not goal & 15:
        target = f.home & 15
        while target < REGISTERS[f.voice] - 6:
            target += 12
    return replace(
        f,
        span=2,
        offset=f.offset + f.span,
        prefix=prefix,
        goal=goal,
        rows=setup.rows,
        indices=indices,
        weights=preferences(rng, 2, 7),
        preferences=tuple(values),
        rhythms=rhythms,
        chords=chords,
        grid=grid,
        marks=[f.marks[-1], 0, 0],
        moves=dict.fromkeys(range(2 * f.width + 1), 0),
        target=target,
        reuse=0,
        neighbour=0,
        limit=0,
        last_mask=0,
        options=2,
        expected=(),
        terminal_flags=0,
        recenter=setup.length == 8,
    )

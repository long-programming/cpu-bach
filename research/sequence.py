"""Sequence after the bass statement of the explicit fugue.

The controller at 0xe114 alternates an imitated two-unit model between
voices 0 and 1. The bass gets anchor pitches while the upper parts are
being written. Its rhythm and intervening notes are chosen last.
"""

from dataclasses import dataclass, replace

from partita.planner import plan

from .accompaniment import fill_line
from .episode import Carry, motif, revisit_fragment
from .harmony import chord_role, diatonic
from .patterned import motions
from .progression import absolute, preferences, relative
from .review import inflect_parts
from .subject import REGISTERS, Phrase, run_phrase, window


def near_register(pitch, voice):
    return REGISTERS[voice] - 6 + (pitch - REGISTERS[voice] + 6) % 12


def outline_pair(f, third, destination, src, *, closing=False, carry=None):
    """Sketch a two-unit move toward another key, leaving space for a tune."""
    key, w = f.home, f.width
    current = third.chords[-1] if closing else key
    grid = [[0] * (2 * w + 1) for _ in range(4)]
    for voice in (0, 1, 3):
        grid[voice][:w] = [third.grid[voice][-1]] + [-1] * (w - 1)
    for v in (0, 3):
        if grid[v][0] <= 0:
            grid[v][0] = close_tone(v, current)
    # Both initial choices are overridden on a change of key.
    f.rng.draw(3)
    f.rng.draw(3)
    if destination & 32 or destination == key == current:
        direction = 1 if grid[0][0] < REGISTERS[0] else -1
        middle = -1
        end = landing(current, key, direction)
        for v in (0, 3):
            grid[v][-1] = diatonic(grid[v][0], direction, key, minor_mode(end, key, direction))
    else:
        direction = -1
        middle = current
        end = landing(current, key, 3)
        grid[3][-1] = near_register(end & 15, 3)
    if carry:
        stop = 2 * w - int(middle == -1)
        # A restored variation can supply all three parts. Only the
        # middle part can retain its pitch at the final boundary.
        voices = (
            (0, 1, 3)
            if carry.indices or f.enabled and len(carry.tails) > 3 and any(carry.tails[3])
            else (0,)
        )
        for v in voices:
            for i, pitch in enumerate(carry.tails[v][: 2 * w if v == 1 else stop], 1):
                if pitch or (carry.indices and third.grid[v][-1] <= 0):
                    grid[v][i] = pitch
        if middle == -1 and carry.chords:
            middle = carry.chords[0]
    masks = f.rhythms[src : src + 2] + [1]
    masks[0] |= 1
    return direction, replace(
        f,
        voice=0,
        span=2,
        grid=grid,
        marks=[third.marks[-1] if closing else 32, 0, 0],
        chords=[current, middle, end],
        indices=[-1, -1],
        rhythms=masks,
        goal=-1,
        offset=third.offset + third.span,
        # A gap before the entrance lets octave correction move its first note.
        include_start=third.grid[0][-2] == 0,
        target=-1,
        reuse=0,
        neighbour=0,
        limit=0,
        last_mask=0,
        options=3,
        terminal_flags=3,
        recenter=True,
        local_keys=(key,) * 3,
        moves=dict.fromkeys(range(2 * w + 1), 0),
        constrain_harmony=True,
    )


def profile(line):
    """Count attacks, ambitus and non-step motions, including repetitions."""
    notes = [n for n in line if n > 0]
    jumps = sum(a == b or abs(a - b) > 2 for a, b in zip(notes, notes[1:]))
    return len(notes), max(notes) - min(notes), jumps


def first_pair(f, third, inspect=None, *, source=None, destination=None, closing=False, carry=None):
    """Compose the model to be sequenced. A fourth playable attempt is final."""
    setup = plan(f.seed, f.home)
    direction, initial = outline_pair(
        f,
        third,
        setup.keys[1] if destination is None else destination,
        motif(f) if source is None else source,
        closing=closing,
        carry=carry,
    )
    values = list(f.preferences)
    for attempt in range(1, 5):
        values[14] = 0
        part = replace(
            initial,
            grid=[row.copy() for row in initial.grid],
            chords=initial.chords.copy(),
            rhythms=initial.rhythms.copy(),
            marks=initial.marks.copy(),
            moves=initial.moves.copy(),
            preferences=tuple(values),
            weights=preferences(f.rng, 2, 7),
        )
        if part.rhythms[0] >= 1 << f.width:
            # Even an unplayable rhythm refreshes the chord suggestions.
            window(part, 0)
            part.grid[0][1 : f.width + 1] = [0] * f.width
            part.rhythms[0] = 1 << f.width
            ok = False
        else:
            part, decisions = run_phrase(part)
            ok = decisions[-1].accepted
        if inspect:
            inspect(part, ok)
        if attempt == 4:
            break
        if ok:
            attacks, span, jumps = profile(part.grid[0])
            if attacks <= f.width and setup.mask == 15:
                initial.direction += 1
                initial.terminal_flags &= ~2
                initial.options &= ~2
                continue
            if jumps >= 2 and span >= 6:
                break
        values = [(4, 6, 8, 11, 16)[f.rng.draw(5)] for _ in range(32)]
        if ok:
            values[12] *= 2
    return direction, part, ok


def triads(key):
    """Diatonic triads, with a major dominant in minor."""
    return (32, 50, 3, 37, 7, 8, 10) if key & 32 else (0, 34, 36, 5, 7, 41, 59)


def shifted(chord, key, stride):
    """Move the chord by diatonic steps, leaving other harmonies unresolved."""
    scale = triads(key)
    code = relative(chord, key)
    # A cadential six-four counts as the tonic when moving by degree.
    if code & 128:
        code = scale[0]
    if code not in scale:
        return -1
    return absolute(scale[(scale.index(code) + stride) % 7], key)


def landing(chord, key, stride):
    """At a block endpoint even a missing degree participates in the step.

    The degree lookup returns −1 outside the seven triads. For the new
    endpoint the controller still adds the stride and reduces modulo seven.
    When copying individual interior chords it leaves them unresolved.
    """
    moved = shifted(chord, key, stride)
    if moved < 0:
        return absolute(triads(key)[(stride - 1) % 7], key)
    return moved


def minor_mode(chord, key, direction):
    code = relative(chord, key)
    return 2 if code in (37, 3, 8, 50, 39, 10) or (code == 32 and direction < 0) else 1


def close_tone(voice, chord):
    """Use the closest root or third. The bass asks for a root only."""
    for distance in range(1, 13):
        pitch = REGISTERS[voice] + (1 if distance % 2 else -1) * (distance // 2)
        role = chord_role(pitch, chord)
        if role == 1 or (voice != 3 and role == 2):
            return pitch
    raise ValueError("no chord tone")


def by_step(first, destination):
    """In major, move by fourths when the chain starts away from the tonic."""
    return bool(destination & 32 or destination == first.home == first.chords[0])


def new_attack(blocks, direction, destination):
    """Find the next entry when a previous fill left no shared pitch."""
    n = len(blocks)
    first = blocks[0]
    prev = blocks[-1]
    key = prev.home
    v = n % 2
    if prev.grid[v][-1] > 0:
        return prev.grid[v][-1]
    chord = prev.chords[-1]
    if prev.grid[v][0] <= 0:
        return close_tone(v, chord)
    if not by_step(first, destination) and n == 1:
        role = chord_role(first.grid[0][0], first.chords[0])
        offset = (0, 0, 3 if chord & 32 else 4, 6 if chord & 16 else 7, 10)[role]
        return near_register((chord & 15) + offset, v)
    if n == 1:
        source = first.grid[0][0]
    elif by_step(first, destination):
        source = prev.grid[v][0]
    else:
        source = next((pitch for pitch in blocks[-2].grid[v] if pitch > 0), prev.grid[v][0])
    note = diatonic(source, direction, key, minor_mode(chord, key, direction))
    return near_register(note, v) if n == 1 else note


def next_pair(blocks, direction, destination, cadence, carry=None):
    """Advance by step or fourth and switch key at the first common triad.

    Choose the scale for the ending pitches before testing for a pivot.
    Shift the preceding harmonies in the new scale after that test.
    """
    prev = blocks[-1]
    first = blocks[0]
    n = len(blocks)
    key, w = prev.home, prev.width
    v = n % 2
    grid = [[0] * (2 * w + 1) for _ in range(4)]
    for i in (0, 1, 3):
        grid[i][0] = prev.grid[i][-1]
    if carry:
        if n == 1 and carry.indices:
            grid[3][1:w] = [-1] * (w - 1)
        for row, tail in zip(grid, carry.tails, strict=True):
            for i, note in enumerate(tail[n * 2 * w : (n + 1) * 2 * w], 1):
                if note:
                    row[i] = note
    grid[v][0] = new_attack(blocks, direction, destination)
    for i in (0, 1):
        if prev.grid[i][-1] > 0:
            grid[i][1:w] = [-1] * (w - 1)
    stepwise = by_step(first, destination)
    stride = direction if stepwise else 3
    current = prev.chords[-1]
    if grid[3][0] <= 0:
        grid[3][0] = close_tone(3, current)
    end = landing(current, key, stride)
    chords = [current, -1 if stepwise else current, end]
    mode = minor_mode(end, key, direction)
    if relative(current, destination) in triads(destination):
        key = destination
    if stepwise:
        for i in (v, 3):
            grid[i][-1] = diatonic(grid[i][0], direction, key, mode)
    for i, c in enumerate(prev.chords):
        move = shifted(c, key, stride)
        if move >= 0:
            chords[i] = move
    if not stepwise:
        grid[3][-1] = near_register(chords[-1] & 15, 3)
    goal = -1
    if cadence or (n >= 2 and chords[-1] == destination):
        goal = destination & 32
        chords[1:] = [absolute(71, key), absolute(goal, key)]
        grid[v][-1] = grid[3][-1] = 0
    for i in (v, 3):
        if grid[i][-1] > 0 and chords[-1] != -1 and not chord_role(grid[i][-1], chords[-1]):
            grid[i][-1] = 0
    masks = first.rhythms.copy()
    masks[0] |= 1
    return replace(
        first,
        voice=v,
        home=key,
        local_keys=(key,) * 3,
        grid=grid,
        offset=prev.offset + 2,
        goal=goal,
        marks=[prev.marks[-1], 0, 0],
        chords=chords,
        target=near_register(key & 15, v) if v == 0 and goal >= 0 else -1,
        rhythms=masks,
        expected=tuple(motions(first.grid[0], first.home)),
        include_start=prev.grid[v][-2] == 0,
    )


def play_pair(pair, inspect=None):
    """Keep the model's motion on the first try, then release that constraint."""
    for flags in (7, 3):
        g = replace(
            pair,
            grid=[row.copy() for row in pair.grid],
            marks=pair.marks.copy(),
            chords=pair.chords.copy(),
            rhythms=pair.rhythms.copy(),
            options=flags,
            terminal_flags=flags,
            weights=preferences(pair.rng, 2, 7),
            moves=dict.fromkeys(range(2 * pair.width + 1), 0),
            limit=0,
            last_mask=0,
            neighbour=0,
            reuse=0,
        )
        if flags == 3:
            for i in (0, 1, 3):
                if g.grid[i][0] > 0:
                    g.grid[i][1] = -1
        if inspect:
            inspect("mel", g, None)
        g, d = run_phrase(g)
        if g.goal >= 0:
            g.chords[-1] = absolute(g.goal, g.home)
            g.marks[-1] |= 32
        ok = d[-1].accepted
        if inspect:
            inspect("post", g, ok)
        if ok:
            return g, True
    return g, False


def support(g, mask, inspect=None):
    """Write the middle line below an upper statement on the same grid."""
    h = replace(
        g,
        voice=1,
        options=0,
        restricted=2,
        bias=4,
        density=6,
        target=-1,
        include_start=False,
        weights=preferences(g.rng, 2, 7),
        rhythms=[1, 0, 1],
        moves=dict.fromkeys(range(2 * g.width + 1), 0),
        limit=0,
        last_mask=0,
        neighbour=0,
        reuse=0,
    )
    if inspect:
        inspect("mel", h, None)
    h, ok = fill_line(h, mask)
    if inspect:
        inspect("post", h, ok)
    return h


def alternate(
    f,
    direction,
    first,
    inspect=None,
    *,
    fills=None,
    destination=None,
    preceding=None,
    carry=None,
    open_end=False,
):
    """Trade phrases until a dominant or tonic in the new key allows a cadence."""
    setup = plan(f.seed, f.home)
    dst = setup.keys[1] if destination is None else destination
    first.preferences = f.preferences
    blocks = [first]
    cadence = False
    for n in range(1, 99):
        pair = next_pair(blocks, direction, dst, cadence, carry)
        if first.home & 32:
            # Each imitation analyses the two-unit model again, in place.
            lines = inflect_parts(
                first.grid,
                tuple(first.chords),
                first.width,
                first.home,
                (2,) * 4,
                preceding or (-1,) * 4,
                # The same two units follow the original model even
                # while a later pair is being prepared.
                tuple((blocks[1] if n > 1 and preceding is not None else pair).chords[1:]),
                keys=first.local_keys,
            )
            first.grid = [list(row) for row in lines]
            pair.expected = tuple(motions(first.grid[0], first.home))
        g, ok = play_pair(pair, inspect)
        if not ok:
            return blocks, False
        if not g.voice:
            lower = support(g, setup.mask, inspect)
            if fills is not None:
                fills[n] = lower.rhythms
        blocks.append(g)
        if g.goal >= 0:
            return blocks, g.home == dst
        ending = relative(g.chords[-1], dst)
        if n >= 2 and g.home == dst and ending in (7, 59, dst & 32):
            if open_end or first.home == dst and preceding is None:
                return blocks, True
            if ending == dst & 32 and relative(g.chords[-2], dst) & 31 == 7:
                return blocks, True
            cadence = True
    return blocks, False


def join_pairs(blocks, fills):
    """Join the successive two-unit phrases at the shared boundary."""
    first, last = blocks[0], blocks[-1]
    n, w = 2 * len(blocks), first.width
    grid = [[] for _ in range(4)]
    chords, marks, keys = [], [], []
    masks = [[], []]
    for i, block in enumerate(blocks):
        stop = None if block is last else -1
        for v in range(4):
            grid[v].extend(block.grid[v][:stop])
        chords.extend(block.chords[:stop])
        marks.extend(block.marks[:stop])
        keys.extend(block.local_keys[:stop])
        for v, row in enumerate(masks):
            if v == block.voice:
                row.extend(block.rhythms[:2])
            elif i in fills:
                row.extend(fills[i][:2])
            else:
                row.extend([1, int(block.grid[v][w] > 0)])
    for v, row in enumerate(masks):
        row.append(int(grid[v][-1] > 0))
    p = replace(
        first,
        voice=3,
        include_start=False,
        home=last.home,
        local_keys=tuple(keys),
        grid=grid,
        chords=chords,
        marks=marks,
        indices=[0, 1] * (n // 2),
        span=n,
        goal=last.home & 32,
        options=1,
        terminal_flags=1,
        target=near_register(last.home & 15, 3),
        bias=4,
        restricted=2,
        density=6,
        moves=dict.fromkeys(range(n * w + 1), 0),
        last_mask=0,
        neighbour=0,
        reuse=0,
        limit=0,
        rhythms=[1] + [0] * (n - 1) + [1],
        weights=preferences(first.rng, 2, 7),
    )
    return p, masks


def bass_line(p, mask, inspect=None):
    return fill_line(p, mask, inspect)


def retry_bass(p, inspect=None):
    """Discard the unsuccessful bass and use a regular two-attack pulse."""
    p.grid[3][1:] = [0] * (p.span * p.width)
    q = replace(
        p,
        restricted=14,
        options=2,
        density=0,
        bias=0,
        weights=preferences(p.rng, 2, 7),
        rhythms=[17 if plan(p.seed, p.home).mask == 25 else 5] * p.span + [1],
        last_mask=0,
        neighbour=0,
        reuse=0,
        limit=0,
        moves=dict.fromkeys(range(p.span * p.width + 1), 0),
    )
    q, d = run_phrase(q, inspect)
    return q, d[-1].accepted


def complete(p, preceding, *, prior_vote=None):
    """Mark the sequence and resolve minor sixths and sevenths across all parts.

    The first minor unit can inherit a positive vote when a chord is
    held through a pivot. The caller leaves the length in the register
    used for this vote before the loop processes its first minor chord.
    """
    p.marks[0] |= 2
    if any(key & 32 for key in p.local_keys):
        parts = inflect_parts(
            p.grid,
            tuple(p.chords),
            p.width,
            p.home,
            (2,) * 4,
            preceding,
            keys=p.local_keys,
            prior_vote=p.span if prior_vote is None else prior_vote,
        )
        p.grid = [list(row) for row in parts]
    return p


@dataclass
class Modulation:
    """A complete passage and its trial history, including discarded lines."""

    part: Phrase
    masks: tuple
    opening: tuple
    attempts: int
    fallback: bool
    bass_retry: bool
    filled: bool
    before: int
    trials: tuple
    carry: Carry | None = None


def modulate(f, x, t, d, *, same_key=False, closing=False, new_key=None, earlier_mask=None):
    """Trade phrases into the new key, or stay there after the return."""
    from .bass import assemble
    from .relay import choose, weave

    before = f.rng.state
    trials = []

    def record(g, ok):
        trials.append((g.voice, g.span, g.rng.state, ok, tuple(g.grid[g.voice])))

    cadence_attempt = False

    def observe(stage, g, ok):
        nonlocal cadence_attempt
        if stage == "post":
            cadence_attempt = g.goal >= 0
        if stage in ("post", "filled"):
            record(g, ok)

    same_key = same_key or closing
    source = motif(f) if t.source is None else t.source
    model = replace(f, home=d.part.home) if same_key else f
    if closing and new_key is not None:
        model = replace(model, home=d.part.local_keys[-1])
    destination = model.home if same_key else plan(f.seed, f.home).keys[1]
    if new_key is not None:
        destination = new_key
    # A restored draft can leave preferences for the first model.
    # Subsequent imitations go back to the ordinary subject weights.
    carry = d.carry if same_key else None
    first_model = replace(model, preferences=d.part.preferences) if carry and not closing else model
    direction, first, ok = first_pair(
        first_model,
        d.part,
        record,
        source=source,
        destination=destination,
        closing=closing,
        carry=carry,
    )
    if earlier_mask:
        first.marks[0] |= d.part.marks[-1]
    attempts = len(trials)
    fills = {}
    if ok:
        blocks, ok = alternate(
            model,
            direction,
            first,
            observe,
            fills=fills,
            destination=destination,
            preceding=tuple(r[-2] for r in d.opening) if closing or new_key is not None else None,
            open_end=new_key is not None and not closing,
            carry=d.carry if closing else None,
        )
    fallback = not ok
    retry = False
    carry = None
    if fallback:
        # Failed imitations discard the new music but keep every draw.
        # An unusable rhythm skips the note search, preserving its scale.
        minor = int(f.rhythms[source] >= 1 << f.width)
        if minor and closing and new_key is not None:
            minor = minor_mode(first.chords[0], first.home, 1)
        open_ending = same_key and not (new_key is not None and not closing and cadence_attempt)
        draft = choose(
            f,
            x,
            t,
            d,
            minor,
            observe,
            initial_preferences=first.preferences,
            same_key=open_ending,
            closing=closing,
            new_key=new_key,
            short=earlier_mask is not None and not closing,
        )
        # Without a fresh voicing the last failed model supplied the weights.
        fill_model = (
            replace(f, preferences=first.preferences) if closing and not draft.readings else f
        )
        p, masks, filled = weave(
            fill_model, x, d, draft, observe, same_key=open_ending and not closing, new_key=new_key
        )
        if closing and not draft.readings:
            # Reusing the old draft also copies its unfinished continuation.
            carry = d.carry
        # A terminal leap may leave a pitch just beyond the shared tick.
        if same_key and carry is None:
            tails = tuple(tuple(row[6 * f.width + 1 :]) for row in draft.path.rows) + ((), ())
            if any(any(note > 0 for note in row) for row in tails):
                carry = Carry(tails)
        # Each trial reads the old fragment in place, even when discarded.
        if not same_key:
            f = replace(f, grid=[list(row) for row in f.grid])
            revisit_fragment(f, source, draft.readings)
    else:
        p, masks = join_pairs(blocks, fills)
        if closing and d.carry and d.carry.middle_rhythms:
            masks[1][1] = d.carry.middle_rhythms[1]
        if same_key and not closing and (new_key is None or p.chords[-1] != destination):
            p.goal = p.target = -1
        if earlier_mask:
            p.earlier = earlier_mask(p.offset + p.span)
        p, filled = bass_line(p, plan(f.seed, f.home).mask)
        record(p, filled)
        if not filled:
            retry = True
            p, filled = retry_bass(p)
            record(p, filled)
        masks.extend([[0] * (p.span + 1), p.rhythms])
        complete(p, tuple(row[-2] for row in d.part.grid))
    start = d.opening if same_key else assemble(f, x, t, d)
    if same_key and fallback:
        from .bass import reread_subject

        start = reread_subject(f, start, source, 2, draft.readings)
    rows = tuple(row[:-1] + tuple(tail) for row, tail in zip(start, p.grid, strict=True))
    return Modulation(
        p,
        tuple(map(tuple, masks)),
        rows,
        attempts,
        fallback,
        retry,
        filled,
        before,
        tuple(trials),
        carry,
    )

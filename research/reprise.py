"""Begin the second exposition of a type 7 fugue, through 0x1127c."""

from dataclasses import replace

from partita.planner import plan

from .bass import reread_subject
from .connection import constraints
from .development import Development
from .episode import Carry, trade
from .imitation import fit_paths
from .patterned import outline
from .progression import preferences
from .restatement import strengths, transfer
from .review import inflect_parts
from .sequence import near_register
from .subject import REGISTERS, run_phrase
from .voicing import Passage


def inverted_paths(f, previous, voice):
    """Reflect the entire subject in scale degrees and rank new harmonies."""
    n, w = f.span, f.width
    key = previous.part.home
    line = previous.opening[f.voice]
    steps, leaps, opening = outline(line, f.chords, w, f.home, n)

    # The signs on the two kinds of missing interval are significant.
    def reverse(row):
        return tuple(-x if abs(x) < 99 else x for x in row)

    displacement = -sum(x for x in steps + leaps if abs(x) < 99)

    def active(value, default):
        return tuple(value if i == voice else default for i in range(4))

    blank = (99,) * (n + 1)
    context = Passage(
        width=w,
        key=key,
        minor=0,
        chords=(),
        keys=(),
        registers=REGISTERS,
        offsets=active(6 + int(3 * displacement / 4), 0),
        steps=active(reverse(steps), blank),
        second=active(reverse(leaps), blank),
        groups=active((0,) + (-1,) * (n - 1) + (1,), (-1,) * (n + 1)),
        opening=(-opening,) * 2,
        entries=((voice, 0, 2 * voice), (voice, n, 2 * voice + 1)),
        distance_cost=8,
        doubling_cost=8,
        contour_weight=0,
        preserve=False,
        ascending=False,
    )
    # An abandoned episode can constrain the chord search. The voicing
    # search itself starts from just the notes at the shared boundary.
    grid = [[row[-1]] + [0] * ((n + 1) * w - 1) for row in previous.opening]
    for row in grid:
        if row[0] > 0:
            row[1:w] = [-1] * (w - 1)
    proposal = replace(
        f,
        weights=preferences(f.rng, 258, 7),
        home=key,
        goal=key & 32,
        grid=constraints(previous),
        constrain_harmony=True,
        chords=[key] + [-1] * n,
    )
    return fit_paths(proposal, context, grid, key), -opening


def invert(f, previous, voice, record):
    """Try each ranked path, relaxing motion before relaxing the rhythm."""
    paths, opening = inverted_paths(f, previous, voice)
    drafts = [
        trade(
            f,
            path,
            -1,
            0,
            opening,
            (voice,),
            previous.opening,
            previous.masks[voice][-2],
            previous.part.marks[-1],
            destination=previous.part.home,
            inspect=record,
            length=f.span,
            contour_weight=0,
            center_strict=True,
            alternating=((0, opening),),
        )
        for path in paths
    ]
    winner = max(drafts, key=lambda d: d.merit)
    incoming = previous.opening[voice][-1]
    if incoming > 0:
        winner.grid[voice][0] = incoming
    earlier = reread_subject(f, previous.opening, 0, f.span, len(paths))
    return winner, tuple(path.score for path in paths), earlier


def leftovers(episode, cadence, grid, voice, n, w):
    """What survives in the unoccupied part after a short cadence?"""
    offset = 0 if cadence.part is None else cadence.part.span
    compressed = cadence.route == "compressed"
    if compressed:
        grid[1 - voice][2 * w + 1 : 3 * w] = [-1] * (w - 1)
    masks = [0] * n
    if not voice or not episode.carry:
        return masks
    tail = episode.carry
    for j, mask in enumerate(tail.top_rhythms[offset : offset + n]):
        if not compressed or j >= offset:
            masks[j] = mask
    # With no cadence, transfer has already carried the old passage over.
    if offset:
        for j, pitch in enumerate(tail.tails[0][offset * w : (offset + n) * w], 1):
            if pitch and (not compressed or j > offset * w):
                grid[0][j] = pitch
        end = len(tail.top_rhythms) - offset
        if 0 < end < n and grid[0][end * w] > 0:
            grid[0][end * w + 1 : (end + 1) * w] = [-1] * (w - 1)
    return masks


def inflect(grid, chords, previous, mark):
    key = previous.part.home
    if not key & 32:
        return grid
    weights = strengths(mark)
    changed = previous.part.local_keys[-2] != key
    rows = inflect_parts(
        grid,
        tuple(chords),
        previous.part.width,
        key,
        weights,
        tuple(row[-2] for row in previous.opening),
        skip_first=tuple(i for i, value in enumerate(weights) if changed and value < 4),
    )
    return list(map(list, rows))


def reprise(f, episode, cadence=None, *, earlier_mask=None):
    """Pick a leading voice, give it a subject, then add the regular bass."""
    previous = cadence if cadence and cadence.part else episode
    key = previous.part.home
    n, w = f.span, f.width
    voice = f.rng.draw(2)
    inverted = earlier_mask is not None or n == 6 and not (key ^ f.home) & 32
    trials = []
    flags = 1
    scores = ()

    def record(stage, part, ok):
        nonlocal flags
        if stage == "post":
            flags = part.terminal_flags
            trials.append((part.voice, part.span, part.rng.state, ok, tuple(part.grid[part.voice])))

    if inverted:
        if episode.carry and cadence and cadence.part:
            # The cadence only erased its own draft. Later fixed pitches
            # still constrain the inversion, even after compression.
            skip = 2 * w if cadence.route == "compressed" else 0
            tails = tuple((0,) * skip + row[2 * w + skip :] for row in episode.carry.tails)
            previous = replace(previous, carry=Carry(tails))
        draft, scores, earlier = invert(f, previous, voice, record)
        marks, indices = draft.marks, draft.indices
        chords = list(draft.path.chords)
        active = tuple(draft.rhythms[voice])
        marks[-1] |= 32
        grid = inflect(draft.grid, chords, previous, marks[0])
        marks[0] |= voice + 4
        idle = [0] * n
    else:
        grid, chords, marks = transfer(f, previous, voice)
        earlier = previous.opening
        indices = f.indices[:n]
        active = tuple(f.rhythms[:n]) + (1,)
        idle = leftovers(episode, cadence, grid, voice, n, w)
        if voice and episode.carry and cadence.part:
            grid = inflect(grid, chords, previous, marks[0])

    # The last trial (even a losing one) sets the terminal flags for the bass.
    target = near_register(key & 15, 3)
    if grid[3][0] <= 0:
        grid[3][0] = target
    grid[3][1:w] = [0] * (w - 1)
    chords[-1] = key
    pulse = 17 if plan(f.seed).mask == 25 else 5
    g = replace(
        f,
        home=key,
        goal=key & 32,
        voice=3,
        grid=grid,
        chords=chords,
        indices=indices,
        local_keys=(key,) * (n + 1),
        marks=marks,
        offset=previous.part.offset + previous.part.span,
        target=target,
        moves=dict.fromkeys(range(w * n + 1), 0),
        recenter=True,
        limit=0,
        reuse=0,
        neighbour=0,
        last_mask=1 << w,
        weights=preferences(f.rng, 2, 7),
        enabled=0,
        bias=0,
        restricted=14,
        density=0,
        options=2,
        terminal_flags=flags,
        preferences=previous.part.preferences,
        rhythms=[pulse] * n + [1],
    )
    if earlier_mask:
        from .response import moving_bass

        g, filled = moving_bass(g, earlier_mask)
    else:
        g, decisions = run_phrase(g)
        filled = decisions[-1].accepted
    record("post", g, filled)
    g.marks[-1] |= 32
    g.grid = inflect(g.grid, g.chords, previous, g.marks[0])
    masks = [(), (), (0,) * (n + 1), tuple(g.rhythms)]
    # A discarded chain can extend beyond even the *next* subject.
    # Preserve the boundary rhythm and the pitches beyond it separately.
    carry = None
    if episode.carry and not inverted:
        end = n + (cadence.part.span if cadence.part else 0)
        tail = episode.carry
        if end <= len(tail.top_rhythms) and not voice:
            active = active[:-1] + (active[-1] | tail.top_rhythms[end - 1],)
        future = tuple(row[end * w :] for row in tail.tails)
        if any(any(row) for row in future):
            carry = Carry(future)
    masks[voice] = active
    masks[1 - voice] = (previous.masks[1 - voice][-1], *idle)
    rows = tuple(row[:-1] + tuple(tail) for row, tail in zip(earlier, g.grid, strict=True))
    route = ("inverted " if inverted else "") + ("middle" if voice else "upper")
    return Development(g, tuple(masks), rows, route, tuple(trials), filled, scores, carry=carry)

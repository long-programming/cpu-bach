"""Connect the first development episode to a new tonic entry (0x251dc)."""

from copy import deepcopy
from dataclasses import dataclass, replace

from .bass import revisit
from .cycles import singles
from .episode import Carry, trade
from .imitation import fit_paths
from .patterned import outline
from .progression import preferences
from .relay import weave
from .sequence import modulate
from .subject import REGISTERS, Phrase
from .voicing import Passage

ORDER = (1, 0) * 3


@dataclass
class Connection:
    part: Phrase | None
    opening: tuple
    masks: tuple
    route: str
    trials: tuple = ()
    scores: tuple = ()
    sources: tuple = ()
    filled: bool = True
    carry: Carry | None = None


def constraints(episode):
    """Preserve pitches written beyond the end of a discarded longer episode."""
    width = episode.part.width
    grid = [[row[-1]] + [0] * (7 * width - 1) for row in episode.opening]
    if episode.carry:
        for row, tail in zip(grid, episode.carry.tails, strict=True):
            row[1 : len(tail) + 1] = tail
    return grid


def outline_pair(f, episode, sources, sign):
    """Alternate two one-unit motifs, beginning with the middle voice.

    Each voice follows its own contour and has its own target register.
    When a later entrance suppresses the opening leap, subtract that leap
    from the remaining movement. Both voices use the first motif's
    initial interval for the separate voicing score.
    """
    groups = [[-1] * 7 for _ in range(4)]
    steps = [[99] * 7 for _ in range(4)]
    leaps = [[99] * 7 for _ in range(4)]
    offsets = [6, 6, 0, 6]
    openings = []
    for index, source in enumerate(sources):
        voice = 1 - index
        notes = episode.opening[f.voice][source * f.width :]
        movement, extra, opening = outline(notes, f.chords[source:], f.width, f.home, 1)
        opening *= sign
        openings.append(opening)
        delta = sign * sum(x for x in movement + extra if abs(x) < 99)
        offsets[voice] += int(3 * delta / 4)
        for start in range(index, 6, 2):
            groups[voice][start : start + 2] = (2 * index, 2 * index + 1)
            for values, target in ((movement, steps), (extra, leaps)):
                target[voice][start : start + 2] = [x * sign if abs(x) < 99 else x for x in values]
            if start and abs(opening) > 1:
                steps[voice][start + 1] -= opening
    entries = []
    for start, voice in enumerate(ORDER):
        entries.extend(((voice, start, 2 * voice), (voice, start + 1, 2 * voice + 1)))
    passage = Passage(
        width=f.width,
        key=episode.part.home,
        minor=0,
        chords=(),
        keys=(),
        registers=REGISTERS,
        offsets=tuple(offsets),
        steps=tuple(map(tuple, steps)),
        second=tuple(map(tuple, leaps)),
        groups=tuple(map(tuple, groups)),
        opening=(openings[0],) * 2,
        entries=tuple(entries),
        distance_cost=8,
        doubling_cost=8,
        contour_weight=16,
        preserve=False,
        ascending=False,
    )
    return passage, tuple(zip(sources, openings, strict=True))


def paths(f, episode, passage, late_at):
    """Constrain harmony by earlier work, then start a fresh pitch grid."""
    key, w = passage.key, f.width
    grid = [[row[-1]] + [0] * (7 * w - 1) for row in episode.opening]
    for row in grid:
        if row[0] > 0:
            row[1:w] = [-1] * (w - 1)
    proposal = replace(
        f,
        weights=preferences(f.rng, 258, 7),
        home=key,
        span=6,
        goal=key & 32,
        grid=constraints(episode),
        constrain_harmony=True,
        chords=[episode.part.chords[-1]] + [-1] * 6,
    )
    # A restored bass draft can end in its old key, even though the
    # global destination has already changed.
    origin = episode.part.local_keys[-1]
    return fit_paths(
        proposal,
        passage,
        grid,
        origin,
        secondary=origin != key,
        late_at=late_at,
        established=origin != key and origin == episode.part.chords[-1],
    )


def player_late(tick, start, width, *, long_lead=False):
    """Test the 3DO player's position at one completed harmonic path."""
    lead = 20 if long_lead else 12
    return tick != -1 and tick > (start - lead) * width


def connect(f, x, t, episode, *, late_at=None, fragments=None):
    """Resolve the harmony only when the last chord differs from the tonic."""
    if late_at is not None and late_at < 1:
        raise ValueError("The first late path must be positive")
    key = episode.part.home
    if episode.part.chords[-1] == key:
        return Connection(None, episode.opening, (), "direct")
    if not f.rng.draw(3):
        q = modulate(f, x, t, episode, closing=True, new_key=key if fragments else None)
        route = "relay" if q.fallback else "exchange"
        return Connection(
            q.part, q.opening, q.masks, route, q.trials, filled=q.filled, carry=q.carry
        )

    sign = f.rng.draw(2) * 2 - 1
    ranked = fragments or singles(f)
    sources = tuple(ranked[f.rng.draw(2)] for _ in range(2))
    passage, motifs = outline_pair(f, episode, sources, sign)
    choices = paths(f, episode, passage, late_at)
    trials = []

    def record(stage, part, ok):
        if stage in ("post", "filled"):
            trials.append((part.voice, part.span, part.rng.state, ok, tuple(part.grid[part.voice])))

    drafts = [
        trade(
            f,
            path,
            sign,
            sources[0],
            motifs[0][1],
            ORDER,
            episode.opening,
            episode.masks[1][-2],
            episode.part.marks[-1],
            destination=key,
            inspect=record,
            length=1,
            contour_weight=16,
            alternating=motifs,
            first_index=episode.carry.indices[0] if episode.carry and episode.carry.indices else -1,
        )
        for path in choices
    ]
    if drafts:
        winner = max(drafts, key=lambda draft: draft.merit)
        winner.rhythms[0][0] = episode.masks[0][-1]
    elif episode.carry:
        # The saved draft survives a search that produced no voicing.
        winner = deepcopy(episode.carry.draft)
    else:
        raise ValueError("Missing saved voicing for the connection")
    part, masks, filled = weave(
        f, x, episode, winner, record, bass_only=True, new_key=key if fragments else None
    )
    earlier = list(map(list, episode.opening))
    for _ in drafts:
        for index in range(6):
            source = sources[index % 2]
            revisit(
                earlier,
                f.voice,
                source,
                1,
                f.width,
                f.chords[source:],
                (f.home,) * 2,
                f.marks[source],
                f.home,
            )
    rows = tuple(tuple(row[:-1] + tail) for row, tail in zip(earlier, part.grid, strict=True))
    return Connection(
        part,
        rows,
        tuple(map(tuple, masks)),
        "alternating",
        tuple(trials),
        tuple(path.score for path in choices),
        sources,
        filled,
        None if drafts else episode.carry,
    )

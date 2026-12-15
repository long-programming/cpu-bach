"""Stretto at the third tonic. Three entrances fit into six units (0x25f74)."""

from dataclasses import replace

from .bass import reread_subject
from .connection import constraints
from .development import Development
from .episode import Carry, trade
from .imitation import fit_paths
from .patterned import outline
from .progression import preferences
from .relay import weave
from .subject import REGISTERS
from .voicing import Passage


def rank(f, previous):
    """Fit the middle, upper and bass entries together before writing any notes."""
    w = f.width
    key = previous.part.home
    row = previous.opening[f.voice]
    steps, leaps, opening = outline(row, f.chords, w, f.home, 4)
    motion = sum(v for v in steps + leaps if abs(v) < 99)
    offset = 6 + int(3 * motion / 4)

    def pattern(values, adjust=False):
        upper = list(values)
        if adjust and abs(opening) > 1:
            upper[1] -= opening
        return (99, 99, *upper), (*values, 99, 99), (99,) * 7, (99,) * 4 + tuple(values[:3])

    passage = Passage(
        width=w,
        key=key,
        minor=0,
        chords=(),
        keys=(),
        registers=REGISTERS,
        offsets=(offset, 6, 0, offset),
        steps=pattern(steps, True),
        second=pattern(leaps),
        groups=(
            (-1, -1, 0, -1, -1, -1, 1),
            (0, -1, -1, -1, 1, -1, -1),
            (-1,) * 7,
            (-1, -1, -1, -1, 0, -1, 1),
        ),
        opening=(opening, opening),
        entries=((1, 0, 2), (1, 4, 3), (0, 2, 0), (0, 6, 1), (3, 4, 6), (3, 6, 7)),
        distance_cost=16,
        doubling_cost=4,
        contour_weight=0,
        preserve=False,
        ascending=False,
    )
    g = replace(
        f,
        weights=preferences(f.rng, 258, 7),
        home=key,
        span=6,
        goal=key & 32,
        grid=constraints(previous),
        constrain_harmony=True,
        chords=[previous.part.chords[-1]] + [-1] * 6,
    )
    grid = [[r[-1]] + [0] * (7 * w - 1) for r in previous.opening]
    for line in grid:
        if line[0] > 0:
            line[1:w] = [-1] * (w - 1)
    return fit_paths(g, passage, grid, key, established=True, include_bass=True), opening


def stretto(f, x, previous):
    """Overlap four-unit statements two units apart and finish with a half statement."""
    paths, opening = rank(f, previous)
    trials = []

    def record(stage, part, ok):
        if stage in ("post", "filled"):
            trials.append((part.voice, part.span, part.rng.state, ok, tuple(part.grid[part.voice])))

    key = previous.part.home
    earlier = previous.opening
    drafts = []
    for path in paths:
        draft = trade(
            f,
            path,
            1,
            0,
            opening,
            (1, 0, 3),
            earlier,
            previous.masks[1][-2],
            previous.part.marks[-1] | 1,
            destination=key,
            inspect=record,
            length=4,
            contour_weight=0,
            center_strict=True,
            overlap=True,
        )
        drafts.append(draft)
        # Even a discarded draft revisits the opening. The shortened bass
        # entry can change minor degrees that a four-unit reading leaves alone.
        earlier = reread_subject(f, earlier, 0, 4, 2)
        earlier = reread_subject(f, earlier, 0, 2, 1)

    winner = max(drafts, key=lambda draft: draft.merit)
    winner.rhythms[0][0] = previous.masks[0][-1]
    part, masks, ok = weave(f, x, previous, winner, record, new_key=key, overlap=True)
    part = replace(
        part,
        span=6,
        indices=winner.indices,
        chords=list(winner.path.chords),
        local_keys=winner.path.labels,
    )
    rows = tuple(row[:-1] + tuple(tail) for row, tail in zip(earlier, part.grid, strict=True))
    return Development(
        part,
        tuple(map(tuple, masks)),
        rows,
        "stretto",
        tuple(trials),
        ok,
        tuple(path.score for path in paths),
        # A final leap can place one more bass note beyond the shared attack.
        carry=Carry(
            tuple(tuple(max(0, n) for n in row[6 * f.width + 1 :]) for row in winner.path.rows)
        ),
    )

"""Return from the second answer to the local tonic before the bass enters."""

from dataclasses import replace

from partita.planner import plan

from .accompaniment import fill_line
from .bass import reread_subject
from .counterpoint import Texture, arrange
from .development import Development
from .episode import Carry, exchange_context, motif, trade
from .imitation import fit_paths
from .progression import preferences
from .relay import subject_outline, weave
from .response import bass, source
from .review import inflect_parts
from .sequence import near_register
from .subject import continuation, run_phrase
from .variation import adapt


def short_link(f, key, answer, record, earlier_mask=None):
    """Write two units in the middle voice and bass before fitting the top line."""
    g = answer.part
    w = f.width
    setup = replace(plan(f.seed), rows=f.rows, values=g.preferences)
    base = replace(
        f,
        home=key,
        voice=1,
        grid=g.grid,
        chords=g.chords,
        marks=g.marks,
        offset=g.offset,
        span=g.span,
        direction=1,
    )
    lead = continuation(base, setup, key & 32)
    for i in (0, 3):
        lead.grid[i][:w] = [g.grid[i][-1]] + [-1] * (w - 1)
    lead.grid[3][-1] = (key & 15) + 12
    lead.local_keys = (key,) * 3
    lead.terminal_flags = 1
    lead.recenter = True
    lead.include_start = g.grid[1][-2] == 0
    lead, decisions = run_phrase(lead)
    record("post", lead, decisions[-1].accepted)
    low, filled = bass(lead, key & 32, near_register(key & 15, 3), 4, record, earlier_mask)
    grid = low.grid
    voices = [
        [next((v for v in grid[i][j : j + w] if v > 0), 0) for j in range(0, 2 * w + 1, w)]
        for i in (0, 1, 3)
    ]
    preferences(f.rng, 11, 7)
    placed = arrange(Texture(tuple(low.chords), (f.home,) * 3, (48, 40, 24), 11, 0), voices)
    if placed:
        grid[0][::w] = voices[0]
    top = replace(
        lead,
        include_start=g.grid[0][-2] == 0,
        moves=dict.fromkeys(range(2 * w + 1), 0),
        reuse=0,
        limit=0,
        neighbour=0,
        last_mask=0,
        voice=0,
        goal=key & 32,
        target=near_register(key & 15, 0),
        grid=grid,
        chords=low.chords,
        marks=low.marks,
        rhythms=[1, int(placed), 1],
        weights=preferences(f.rng, 2, 7),
        options=1,
        restricted=2,
        density=6,
        bias=4,
        contour_weight=0,
    )
    top, ok = fill_line(top, setup.mask)
    record("post", top, ok)
    top.marks[-1] |= 32
    top.grid = list(
        map(
            list,
            inflect_parts(
                top.grid,
                tuple(top.chords),
                w,
                key,
                (2,) * 4,
                tuple(row[-2] for row in g.grid),
                skip_first=range(4),
            ),
        )
    )
    return (
        top,
        (top.rhythms, lead.rhythms, [0] * 3, low.rhythms),
        filled and ok and decisions[-1].accepted,
    )


def variations(f, x, entry, answer, record, ranks, earlier_mask=None):
    """Vary the subject and the first accompaniment over a common progression."""
    g = answer.part
    w, n, key = f.width, f.span, entry.part.home
    grid = [
        [row[-1]] + [-1 if row[-1] > 0 else 0] * (w - 1) + [0] * ((n - 1) * w + 1)
        for row in answer.opening
    ]
    initial = replace(
        f,
        voice=0,
        home=key,
        goal=key & 32,
        offset=g.offset + g.span,
        grid=grid,
        marks=[g.marks[-1] | 4] + [0] * n,
        chords=[g.chords[-1]] + [-1] * n,
        local_keys=(g.local_keys[-1],),
        minor=0,
        target=-1,
        indices=[-1] * n,
        prefix=(),
        limit=0,
        reuse=0,
        neighbour=0,
        last_mask=0,
        contour_weight=0,
        preferences=g.preferences,
    )
    # Trying the answer can change the earlier subject, even in a different key.
    first = source(f, replace(entry, opening=answer.opening))
    at = n + 2 * bool(x.link)
    second = replace(
        x.partner,
        grid=[list(row[at * w : (at + n + 1) * w]) for row in answer.opening],
        rhythms=list(x.partner.rhythms),
    )
    if f.voice and x.link and second.grid[f.voice][(n - 2) * w] > 0:
        second.rhythms[n - 2] |= 1
    upper, _ = adapt(
        initial, first, previous=replace(g, rhythms=answer.masks[0]), record=record, ranks=ranks
    )
    fixed = replace(
        initial,
        voice=1,
        grid=upper.grid,
        marks=upper.marks,
        chords=upper.chords,
        local_keys=upper.local_keys,
        minor=upper.minor,
        indices=upper.indices,
    )
    middle, _ = adapt(
        fixed,
        second,
        True,
        previous=replace(g, rhythms=answer.masks[1]),
        record=record,
        ranks=ranks,
    )
    # The stricter melodic preferences apply only during the imitation.
    low, ok = bass(
        replace(middle, preferences=g.preferences),
        key & 32,
        near_register(key & 15, 3),
        0,
        record,
        earlier_mask,
    )
    low.grid = list(
        map(
            list,
            inflect_parts(
                low.grid,
                tuple(low.chords),
                w,
                key,
                (2,) * 4,
                tuple(row[-2] for row in g.grid),
                keys=low.local_keys,
            ),
        )
    )
    return low, (upper.rhythms, middle.rhythms, [0] * (n + 1), low.rhythms), ok


def exchange(f, x, t, key, answer, record, ranks):
    """Reassess the busiest two units, then trade them over four units."""
    w = f.width
    g = answer.part
    rows = answer.opening
    model = replace(f, grid=[list(row) for row in rows], preferences=g.preferences)
    src = motif(model)
    sign = f.rng.draw(2) * 2 - 1
    f.rng.draw(2)
    origin = g.local_keys[-1] if answer.route == "direct" else key
    shape = subject_outline(f, x, t, rows, src)
    ctx, opening = exchange_context(w, key, *shape, sign, bass_offset=6)
    proposal = replace(
        f,
        home=key,
        weights=preferences(f.rng, 258, 7),
        span=4,
        goal=key & 32,
        chords=[g.chords[-1]] + [-1] * 4,
    )
    grid = [[row[-1]] + [-1 if row[-1] > 0 else 0] * (w - 1) + [0] * (4 * w) for row in rows]
    paths = fit_paths(proposal, ctx, grid, origin, secondary=True)
    ranks.append(tuple(path.score for path in paths))
    index = t.first_index if x.link and answer.route != "direct" else -1
    drafts = [
        trade(
            model,
            path,
            sign,
            src,
            opening,
            (1, 0),
            rows,
            answer.masks[1][-2],
            g.marks[-1],
            first_index=index,
            destination=key,
            inspect=record,
        )
        for path in paths
    ]
    winner = max(drafts, key=lambda d: d.merit)
    if winner.grid[1][0] > 0 and not winner.grid[1][1]:
        winner.grid[1][1] = -1
    part, masks, ok = weave(
        replace(f, preferences=g.preferences), x, answer, winner, record, returning=True
    )
    earlier = reread_subject(f, rows, src, 2, 2 * len(paths))
    # The winning voicing may specify another attack after the shared
    # boundary. Keep it for ranking the next variation, outside the score.
    carry = Carry(tuple(tuple(row[4 * w + 1 :]) for row in winner.path.rows))
    return part, masks, ok, earlier, carry


def resolve(f, x, t, entry, answer, *, earlier_mask=None):
    """The leading voice selects the route. Only a direct upper entry varies both parts."""
    trials = []
    ranks = []
    key = entry.part.home
    earlier = answer.opening
    carry = None

    def record(stage, part, ok):
        if stage in ("post", "filled"):
            trials.append((part.voice, part.span, part.rng.state, ok, tuple(part.grid[part.voice])))

    if entry.part.marks[0] & 1:
        route = "exchange"
        part, masks, filled, earlier, carry = exchange(f, x, t, key, answer, record, ranks)
    elif answer.route == "direct":
        route = "variations"
        part, masks, filled = variations(f, x, entry, answer, record, ranks, earlier_mask)
    else:
        route = "link"
        part, masks, filled = short_link(f, key, answer, record, earlier_mask)
    rows = tuple(row[:-1] + tuple(tail) for row, tail in zip(earlier, part.grid, strict=True))
    return Development(
        part,
        tuple(map(tuple, masks)),
        rows,
        route,
        tuple(trials),
        filled,
        tuple(ranks),
        carry=carry,
    )

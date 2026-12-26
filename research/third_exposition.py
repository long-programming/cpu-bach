"""Additional exposition for a short subject (0x10154–0x10188)."""

from dataclasses import replace

from .after_stretto import earlier_rhythm, with_cadence
from .bass_return import bass_return
from .cadence import cadence
from .development import Development, develop
from .reprise import reprise
from .resolution import resolve
from .response import respond


def third_exposition(f, x, t, d, previous, history):
    """Invert the four-unit subject, answer it and move the inversion to the bass."""
    if f.span >= 6 or f.width > 6:
        return Development(None, previous.masks, previous.opening, "skip", (), True)

    def earlier(end):
        return earlier_rhythm(f, x, t, d, history, end)

    # The controller enables the bass bonus before the preceding exchange.
    # In this exposition the bass searches for a rhythm against both voices.
    model = replace(f, enabled=1)
    entry = reprise(model, previous, earlier_mask=earlier)
    answer = respond(model, x, entry, earlier_mask=earlier)
    link = resolve(model, x, t, entry, answer, earlier_mask=earlier)
    low = bass_return(model, x, t, entry, answer, link, omit_upper=d.omit_upper)
    parts = (entry, answer, link, low)

    # Each subsequent passage owns the attack shared with its predecessor.
    def join(lines):
        return tuple(
            x for p, line in zip(parts, lines, strict=True) for x in line[: p.part.span]
        ) + (lines[-1][-1],)

    start = entry.part.offset
    part = replace(
        low.part,
        offset=start,
        span=sum(p.part.span for p in parts),
        grid=[list(row[start * f.width :]) for row in low.opening],
        chords=list(join([p.part.chords for p in parts])),
        marks=list(join([p.part.marks for p in parts])),
        local_keys=join([p.part.local_keys for p in parts]),
        indices=[i for p in parts for i in p.part.indices[: p.part.span]],
    )
    masks = tuple(join([p.masks[v] for p in parts]) for v in range(4))
    # Re-reading the countertheme for the bass also marks its far
    # boundary. The middle voice starts at the subject or its bridge,
    # the upper voice at the answer proper.
    v = entry.part.marks[0] & 1
    if v:
        unit = f.span if answer.route == "direct" else 2 * f.span
    else:
        unit = f.span + answer.part.span
    if (v or not d.omit_upper) and part.grid[v][unit * f.width] > 0:
        rhythm = list(masks[v])
        rhythm[unit] |= 1
        masks = (*masks[:v], tuple(rhythm), *masks[v + 1 :])
    route = " / ".join(p.route for p in parts[:3])
    grades = (entry.scores, answer.scores, *link.scores, low.scores)
    return Development(
        part,
        masks,
        low.opening,
        route,
        tuple(trial for p in parts for trial in p.trials),
        all(p.filled for p in parts),
        tuple(group for group in grades for _ in group),
        saved=low.saved,
    )


def third_episode(f, x, t, d, previous, history):
    """Develop the inverted entry, closing the episode in its own key."""
    if previous.part is None:
        return previous

    def earlier(end):
        return earlier_rhythm(f, x, t, d, history, end)

    model = replace(f, enabled=1)
    passage = develop(model, x, t, previous, earlier_mask=earlier)
    if passage.route != "chain":
        return passage
    # Match the length of the repeated model, even when the cadence
    # itself is first written at twice the final length.
    units = passage.trials[0][1]
    close = cadence(model, x, t, d, history[0], passage, earlier_mask=earlier, units=units)
    return with_cadence(passage, close, passage.route)

"""Return to the tonic after the first fugue answer."""

from dataclasses import dataclass, replace

from partita.planner import plan

from .fugue import Entry, accompany, duet
from .subject import continuation, run_phrase


def return_link(f, x, inspect=None):
    """After a transposed answer, lead the lower voice back to the home key."""
    w = f.width
    previous = replace(
        f,
        voice=1,
        grid=x.lines,
        offset=f.span + 2,
        chords=x.partner.chords,
        marks=x.partner.marks,
        direction=1,
    )
    setup = replace(plan(f.seed), rows=f.rows, values=f.preferences)
    lead = continuation(previous, setup, f.home & 32)
    lead.grid[0][:w] = [x.lines[0][-1]] + [-1] * (w - 1)
    lead.grid[3][-1] = (f.home & 15) + 12
    lead.local_keys = (f.home,) * 3
    lead.terminal_flags = 1
    lead.recenter = True
    lead.include_start = x.lines[1][-2] == 0
    lead, decisions = run_phrase(lead, inspect)
    entry = Entry(
        1,
        f.home,
        0,
        tuple(lead.grid[1]),
        tuple(lead.chords),
        tuple(lead.rhythms),
        tuple(lead.marks),
    )
    partner, ok = accompany(
        replace(f, span=2, direction=1),
        previous,
        entry,
        inspect,
        indices=lead.indices,
        returning=True,
        minor=decisions[-1].history[3] & 2,
    )
    lines = duet(f, previous, partner)
    return lines, lead, partner, ok


@dataclass(frozen=True)
class Transition:
    route: str
    lines: tuple
    chords: tuple
    keys: tuple
    marks: tuple
    rhythms: tuple
    source: int | None = None
    relaxed: int | None = None
    first_index: int = -1


def transition(f, x, *, workspace=None):
    """Carry the first two voices up to the entry of the bass."""
    if f.voice == 1:
        from .episode import episode, motif

        src = motif(f)
        draft = episode(f, x)
        if workspace is not None:
            from .episode import revisit_fragment

            revisit_fragment(f, src, draft.readings)
            # The final chord can carry a second pitch into the next search.
            workspace[0][1] = draft.path.rows[0][4 * f.width + 1] or -1
        return Transition(
            "episode",
            tuple(tuple(row) for row in draft.grid[:2]),
            draft.path.chords,
            draft.path.labels,
            tuple(draft.marks),
            tuple(map(tuple, draft.rhythms)),
            src,
            draft.relaxed,
            first_index=(
                draft.indices[0] if draft.indices[0] != -1 or not x.link else x.link.indices[0]
            ),
        )
    if x.link:
        lines, lead, last, _ = return_link(f, x)
        parts = (last, lead)
        keys = (f.home,) * 3
        route = "link"
    else:
        from .variation import double

        lines, a, last, _ = double(f, x)
        parts = (a, last)
        keys = last.local_keys
        route = "variations"
    return Transition(
        route,
        lines,
        tuple(last.chords),
        keys,
        tuple(last.marks),
        tuple(tuple(p.rhythms) for p in parts),
        first_index=lead.indices[0] if x.link else -1,
    )

"""Bring the subject back in the bass at the end of the second exposition."""

from dataclasses import replace

from .bass import counterpoint, revisit
from .development import Development
from .fugue import entry_shift
from .response import copy_chord, copy_line, source
from .restatement import strengths
from .review import inflect_parts
from .variation import adapt


def statement(f, entry, resolution):
    """Copy the original subject or its inversion, retaining the two upper arrivals."""
    n, w = f.span, f.width
    g = resolution.part
    key = entry.part.home
    v = entry.part.marks[0] & 1
    rows = resolution.opening
    model = source(f, replace(entry, opening=rows))
    line = model.grid[model.voice]
    chords = [copy_chord(c, model.home, key) for c in model.chords]
    marks = [(32 if v and entry.scores else 39) | (g.marks[-1] & 8)] + [0] * n
    if not v:
        marks[1] |= 4096
    for j in range(n):
        if line[j * w] == -1:
            marks[j] |= model.marks[j] & 8
        marks[j] |= model.marks[j] & 32

    grid = [
        [row[-1]] + [-1 if row[-1] > 0 else 0] * (w - 1) + [0] * ((n - 1) * w + 1) for row in rows
    ]
    if resolution.carry:
        attack = resolution.carry.tails[0][0]
        if attack > 0:
            grid[0][1] = attack
    # The original compares a signed remainder of shift + 12 against
    # the positive tonic interval. A drop beyond an octave can therefore
    # invoke the scale conversion even between two minor keys.
    shift = entry_shift(model, 3, key, line=line)
    remap = shift < -12 and shift % 12 != 0
    grid[3] = copy_line(f, line, model.voice, 3, model.home, key, chords, remap)
    minor = 0
    if key & 32:
        if not model.home & 32 or remap:
            notes = rows[model.voice]
            minor = 1 + int(notes[(n + 1) * w] < notes[n * w])
        grid = list(
            map(
                list,
                inflect_parts(
                    grid, tuple(chords), w, key, strengths(marks[0]), tuple(row[-2] for row in rows)
                ),
            )
        )
    return replace(
        f,
        home=key,
        voice=1 - v,
        goal=key & 32,
        offset=g.offset + g.span,
        grid=grid,
        marks=marks,
        chords=chords,
        local_keys=(key,) * (n + 1),
        minor=minor,
        target=-1,
        indices=entry.part.indices[:n],
        prefix=(),
        limit=0,
        reuse=0,
        neighbour=0,
        last_mask=0,
        contour_weight=0,
        preferences=g.preferences,
    )


def countertheme(f, entry, answer, resolution):
    """Choose the source before revisiting it in the earlier score.

    A direct middle entry varies the subject. A delayed one begins at
    the bridge. An upper entry starts at the answer proper in either case.
    """
    v = entry.part.marks[0] & 1
    n, w = f.span, f.width
    first = v and answer.route == "direct"
    original, following = (entry, answer) if first else (answer, resolution)
    g = original.part
    j = 2 if not v and answer.route != "direct" else 0
    keys = g.local_keys[j : j + n + 1]
    start = g.offset + j
    at = start * w
    rows = resolution.opening
    theme = replace(
        g,
        voice=v,
        span=n,
        home=keys[n - 1],
        local_keys=keys,
        chords=g.chords[j : j + n + 1],
        grid=[list(row[at : at + (n + 1) * w]) for row in rows],
        rhythms=list(original.masks[v][j : j + n]) + [1],
        indices=g.indices[j : j + n],
    )
    prior = (
        entry.part.local_keys[-2]
        if not first and not j
        else keys[0]
        if not j
        else g.local_keys[j - 1]
    )
    earlier = list(map(list, rows))
    revisit(
        earlier,
        v,
        start,
        n,
        w,
        g.chords[j:-1] + following.part.chords,
        keys,
        g.marks[j],
        prior,
        parts=4,
    )
    return theme, tuple(map(tuple, earlier))


def bass_return(f, x, t, entry, answer, resolution, *, omit_upper=False):
    """Vary one line above the subject and then fill the remaining voice."""
    initial = statement(f, entry, resolution)
    v = 1 - initial.voice
    n = f.span
    trials = []
    ranks = []

    saved = None

    def remember(stage, part):
        nonlocal saved
        if stage == "saved":
            # Preserve the winning variation before the minor-key pass.
            saved = replace(
                part,
                grid=[row.copy() for row in part.grid],
                marks=part.marks.copy(),
                rhythms=part.rhythms.copy(),
            )

    def record(stage, part, ok):
        trials.append((part.voice, part.span, part.rng.state, ok, tuple(part.grid[part.voice])))

    silent = [int(initial.grid[0][0] > 0) | (int(initial.grid[0][1] > 0) << 1)] + [0] * n
    if omit_upper and v:
        earlier = resolution.opening
        variation = replace(initial, rhythms=silent)
    else:
        theme, earlier = countertheme(f, entry, answer, resolution)
        # The variation also copies the index at the shared boundary.
        # A later failed sequence can expose that untouched byte.
        if not v:
            next_index = resolution.part.indices[0]
        elif answer.route == "direct":
            next_index = answer.part.indices[0]
        else:
            next_index = answer.part.indices[n]
        initial.indices = list(theme.indices) + [next_index]
        previous = replace(resolution.part, rhythms=resolution.masks[1 - v])
        variation, _ = adapt(
            initial, theme, True, remember, previous=previous, record=record, ranks=ranks
        )
    # The variation is saved before the third line is filled in.
    # It can be read back if no later voicing wins the next search.
    if saved is None:
        saved = variation
    if omit_upper and not v:
        part = replace(variation, voice=0, rhythms=silent)
        filled = True
    else:
        free = replace(
            f,
            voice=v,
            home=initial.home,
            chords=variation.chords,
            preferences=resolution.part.preferences,
        )
        part, filled = counterpoint(
            free, x, t, variation, previous=resolution, opening_key=f.home, record=record
        )
    masks = [(), (), (0,) * (n + 1), entry.masks[v][:n] + (1,)]
    masks[v] = part.rhythms
    masks[1 - v] = variation.rhythms
    rows = tuple(row[:-1] + tuple(tail) for row, tail in zip(earlier, part.grid, strict=True))
    route = "inversion" if entry.scores else "subject"
    return Development(
        part,
        tuple(map(tuple, masks)),
        rows,
        route,
        tuple(trials),
        filled,
        ranks[0] if ranks else (),
        saved=saved,
    )

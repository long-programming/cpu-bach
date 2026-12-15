"""Build the opening of an explicit fugue from a seed."""

from dataclasses import dataclass, replace

from partita.planner import plan

from .progression import absolute
from .review import inflect
from .short_subject import attempts
from .subject import REGISTERS, continuation, run_phrase
from .voicing import half


def pulse(f, mask):
    """0x14e6c. Estimate movement from occupied subdivisions in the subject."""
    width = f.width
    # An aborted pair can retain an invalid mask. The surviving bit in
    # the US worker contributes one pulse even when the window is silent.
    count = sum(bits.bit_count() for bits in f.rhythms[:-1])
    if width <= 4 and mask == 255:
        value = min(65, max(50, 24 * count // f.span))
    else:
        value = 5 * min(52 // width, 20 * count // (f.span * width))
    value -= 5 if f.home & 32 else 10
    floor = 45 if width == 3 else 40
    return floor if value <= floor - 5 else value


def subject(seed):
    draft = next(a for a in attempts(seed) if a.accepted)
    f = draft.material
    notes = draft.line
    if f.home & 32:
        notes = inflect(notes, tuple(f.chords), f.width, f.home, strength=4)
    f.grid[f.voice] = list(notes)
    return f


def bridge(f, inspect=None):
    """A two-unit link to the dominant, immediately before the answer."""
    if f.span != 8:
        raise ValueError("Shorter subjects first try an overlapping answer")
    setup = replace(plan(f.seed), rows=f.rows, values=f.preferences)
    key = absolute(7 | (f.home & 32), f.home)
    next_voice = 1 - f.voice
    link = continuation(replace(f, home=key, direction=1), setup, key & 32)
    link.grid[next_voice][-1] = (f.home & 15) + (31 if next_voice else 43)
    link, decisions = run_phrase(link, inspect)
    link.grid[next_voice][-1] = 0
    if key & 32:
        link.grid[f.voice] = list(
            inflect(link.grid[f.voice], tuple(link.chords), f.width, key, key_change=True)
        )
    return link, decisions


@dataclass(frozen=True)
class Entry:
    voice: int
    key: int
    shift: int
    notes: tuple
    chords: tuple
    rhythms: tuple
    marks: tuple


def answer(f, link):
    """Return the transposed subject at the entry of the answering voice.

    Its register depends on the first two ticks and the next strong beat.
    A delayed entrance may use the register itself as the reference pitch.
    """
    v, w = f.voice, f.width
    part = 1 - v
    line = f.grid[v]
    anchor = next((n for n in line[:2] if n > 0), REGISTERS[v])
    direction = half(line[w] - anchor) if line[w] > 0 else 0
    interval = ((link.home & 15) - (f.home & 15)) % 12
    pitch = (anchor + interval) % 12
    while pitch < REGISTERS[part] - 5 - direction:
        pitch += 12
    shift = pitch - anchor
    chords = (link.chords[-1],) + tuple(absolute(chord, interval) for chord in f.chords[1:])
    notes = tuple(n + shift if n > 0 else n for n in line)
    marks = [0] * (f.span + 1)
    marks[0] = link.marks[-1] | (4 + part)
    for j in range(f.span):
        if line[j * w] == -1:
            marks[j] |= f.marks[j] & 8
        marks[j] |= f.marks[j] & 32
    if link.home & 32:
        notes = inflect(notes, chords, w, link.home, strength=4 if marks[0] == part + 4 else 2)
    return Entry(
        part,
        link.home,
        shift,
        notes,
        chords,
        tuple(f.rhythms[:-1]) + (int(notes[-1] > 0),),
        tuple(marks),
    )


def accompany(f, link, entry, inspect=None):
    """Prepare pitches against the answer and interpolate a moving line."""
    from .accompaniment import fill_line
    from .counterpoint import Texture, arrange
    from .progression import preferences

    v, w = f.voice, f.width
    voices = [[0] * (f.span + 1) for _ in range(2)]
    voices[v][0] = link.grid[v][-1]
    for j in range(f.span + 1):
        part = entry.notes[j * w : j * w + w]
        voices[1 - v][j] = next((n for n in part if n > 0), -1)
    for i, row in enumerate(voices):
        if row[0] <= 0:
            row[0] = entry.key & 15
            while row[0] < REGISTERS[i] - 6:
                row[0] += 12
    # The simultaneous search reads key labels from the beginning of the
    # piece, even though its chords belong to the new section.
    p = Texture(entry.chords, (f.home,) * f.span + (entry.key,), REGISTERS[:2], 11)
    preferences(f.rng, 11, 7)
    placed = arrange(p, voices)
    grid = [[0] * (f.span * w + 1) for _ in range(4)]
    grid[1 - v] = list(entry.notes)
    grid[v][0] = link.grid[v][-1]
    grid[v][1:w] = [-1] * (w - 1)
    if placed:
        grid[v][::w] = voices[v]
    masks = [1] + [int(placed)] * f.span
    masks[-1] = 1
    target = -1
    if v == 0:
        target = entry.key & 15
        while target < REGISTERS[0] - 6:
            target += 12
    part = replace(
        f,
        offset=f.span + 2,
        grid=grid,
        home=entry.key,
        goal=0,
        marks=list(entry.marks),
        rhythms=masks,
        chords=list(entry.chords),
        target=target,
        limit=0,
        reuse=0,
        neighbour=0,
        moves=dict.fromkeys(range(f.span * w + 1), 0),
        last_mask=0,
        weights=preferences(f.rng, 2, 7),
        options=1,
        terminal_flags=1,
        restricted=2,
        density=6,
        bias=4,
        recenter=True,
    )
    part.chords[-1] = entry.key & 15
    return fill_line(part, plan(f.seed).mask, inspect)


def duet(f, link, part):
    """Reconcile the minor alterations of the answering pair."""
    from .review import inflect_parts

    lines = tuple(tuple(line) for line in part.grid[:2])
    if not part.home & 32:
        return lines
    lead = part.marks[0] - 4 if part.marks[0] & 244 == 4 else -1
    strengths = tuple(4 if i == lead else 2 for i in range(2))
    preceding = tuple(line[-2] for line in link.grid[:2])
    return inflect_parts(lines, tuple(part.chords), f.width, part.home, strengths, preceding)


def opening_pair(seed):
    """Join the three segments without doubling their shared boundaries."""
    f = subject(seed)
    link, _ = bridge(f)
    entry = answer(f, link)
    partner, filled = accompany(f, link, entry)
    lines = duet(f, link, partner)
    prefix = tuple(f.grid[f.voice][:-1] + link.grid[f.voice][:-1])
    return (
        f,
        tuple(
            (prefix if v == f.voice else (0,) * len(prefix)) + line for v, line in enumerate(lines)
        ),
        filled,
    )

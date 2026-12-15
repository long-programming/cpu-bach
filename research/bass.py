"""The third entry of the explicit fugue, with a transposed subject in the bass."""

from dataclasses import dataclass, replace

from partita.planner import plan

from .accompaniment import fill_line
from .counterpoint import Texture, arrange
from .fugue import entry_shift
from .progression import preferences
from .review import inflect, inflect_parts
from .subject import Phrase
from .transition import transition
from .variation import adapt


def theme(f, x, t):
    """Choose the earlier material for the part that varies against the bass.

    A lower-voice opening with a bridge uses the *start* of the bridge,
    two units before the answer. Without a bridge it uses the subject.
    The upper-voice route varies the original accompaniment in either case.
    Include a whole unit at the far end to catch a delayed boundary pitch.
    """
    v, n, w = f.voice, f.span, f.width
    if v and not x.link:
        return f
    g = replace(x.partner, grid=list(x.lines), indices=x.partner.indices or [-1] * n)
    if v:
        g.grid[v] = x.link.grid[v][:-1] + list(x.lines[v][: (n - 1) * w])
        g.chords = x.link.chords[:-1] + g.chords[: n - 1]
        g.rhythms = x.link.rhythms[:2] + g.rhythms[: n - 2] + [1]
        g.indices = x.link.indices[:2] + g.indices[: n - 2]
    else:
        g.grid[v] = list(x.lines[v][:-1]) + list(t.lines[v][:w])
        g.rhythms = g.rhythms[:n] + [1]
        if g.grid[v][0] > 0:
            g.rhythms[0] |= 1
    return g


def statement(f, x, t, grid, inspect=None, *, omit_upper=False):
    """Enter the subject in voice 3 and adapt the other theme above it."""
    w, n, v = f.width, f.span, f.voice
    other = 1 - v
    source = theme(f, x, t)
    line = f.grid[v]
    shift = entry_shift(f, 3, f.home)
    for i in (0, 1):
        grid[i][0] = t.lines[i][-1]
    grid[3] = [a + shift if a > 0 else a for a in line]
    marks = [t.marks[-1] | 7] + [0] * n
    if v == 0:
        marks[1] |= 4096
    for j in range(n):
        if line[j * w] == -1:
            marks[j] |= f.marks[j] & 8
        marks[j] |= f.marks[j] & 32
    if f.home & 32:
        grid[3] = list(
            inflect(
                grid[3], tuple(f.chords), w, f.home, strength=2, key_change=t.keys[-2] != f.home
            )
        )
    start = 2 * n + 2 * bool(x.link) + len(t.chords) - 1
    initial = replace(
        f,
        voice=other,
        goal=f.home & 32,
        offset=start,
        grid=grid,
        marks=marks,
        chords=f.chords.copy(),
        local_keys=(f.home,) * (n + 1),
        minor=0,
        target=-1,
        indices=source.indices[:n],
        prefix=(),
        limit=0,
        reuse=0,
        neighbour=0,
        last_mask=0,
        contour_weight=0,
    )
    previous = replace(
        f, grid=list(t.lines) + [(0, 0), (0, 0)], rhythms=t.rhythms[other], local_keys=t.keys
    )
    if inspect:
        inspect("begin", initial)
    if omit_upper and other == 0:
        # 0x11d08 selects an empty slot in place of the upper variation.
        initial.indices = f.indices[:n]
        initial.rhythms = [int(grid[0][0] > 0)] + [0] * n
        return initial, True
    return adapt(initial, source, True, inspect, previous=previous)


def counterpoint(f, x, t, variation, inspect=None, *, previous=None, opening_key=None, record=None):
    """Choose a third line while keeping the bass and variation in place."""
    w, n, v = f.width, f.span, f.voice
    grid = [row.copy() for row in variation.grid]
    voices = []
    registers = (48, 40, 24)
    for i, reg in zip((0, 1, 3), registers):
        row = grid[i]
        pitches = [
            next((pitch for pitch in row[u * w : (u + 1) * w] if pitch > 0), row[u * w])
            for u in range(n + 1)
        ]
        if pitches[0] <= 0:
            pitch = f.home & 15
            while pitch < reg - 6:
                pitch += 12
            pitches[0] = pitch
        voices.append(pitches)
    preferences(f.rng, 11, 7)
    # Even at the second bass entry the three-part search reads the
    # keys at the very start of the score, alongside the current chords.
    home = f.home if opening_key is None else opening_key
    keys = (home,) * n + ((x.link.home if x.link else home),)
    lines, prior = (previous.opening, previous.part.local_keys) if previous else (t.lines, t.keys)
    texture = Texture(tuple(f.chords), keys, registers, 11, variation.minor)
    placed = arrange(texture, voices)
    if placed:
        grid[v][::w] = voices[v]
        for j, pitch in enumerate(grid[1 - v][::w]):
            if pitch > 0:
                variation.rhythms[j] |= 1
    target = -1
    if v == 0:
        target = f.home & 15
        while target < 42:
            target += 12
    masks = [1] + [int(placed)] * (n - 1) + [1]
    part = replace(
        f,
        offset=variation.offset,
        indices=variation.indices,
        local_keys=variation.local_keys,
        grid=grid,
        goal=f.home & 32,
        marks=variation.marks.copy(),
        rhythms=masks,
        chords=variation.chords.copy(),
        target=target,
        limit=0,
        reuse=0,
        neighbour=0,
        moves=dict.fromkeys(range(n * w + 1), 0),
        last_mask=0,
        weights=preferences(f.rng, 2, 7),
        options=1,
        terminal_flags=1,
        restricted=2,
        density=6,
        bias=4,
        recenter=True,
        include_start=lines[v][-2] == 0,
        prefix=(),
    )
    part.chords[-1] = f.home
    part, ok = fill_line(part, plan(f.seed).mask, inspect)
    if record:
        record("filled", part, ok)
    if f.home & 32:
        lines = inflect_parts(
            part.grid,
            tuple(part.chords),
            w,
            f.home,
            (2,) * 4,
            tuple(row[-2] for row in lines) + (0,) * (4 - len(lines)),
            keys=part.local_keys,
            skip_first=range(4) if prior[-2] != f.home else (),
        )
        part.grid = [list(row) for row in lines]
    return part, ok


@dataclass
class Trio:
    variation: Phrase
    part: Phrase
    strict: bool
    filled: bool
    before: int
    middle: int
    omit_upper: bool = False


def trio(f, x, *, instrument=None):
    """The concert instrument controls the scoring of the third entry.

    At 0xfcc8 the composer tests bit 3 of instrument + 4. Menu positions
    4 through 11 omit the upper line. The isolated worker starts at -1.
    """
    if instrument is not None and not 0 <= instrument < 12:
        raise ValueError("Use a concert instrument in the range 0–11")
    omit_upper = instrument is not None and instrument >= 4
    grid = [[0] * (f.span * f.width + 1) for _ in range(4)]
    for row in grid[:2]:
        row[1 : f.width] = [-1] * (f.width - 1)
    t = transition(f, x, workspace=grid)
    before = f.rng.state
    variation, strict = statement(f, x, t, grid, omit_upper=omit_upper)
    middle = f.rng.state
    if omit_upper and f.voice == 0:
        # The other subject placement (0x1182c) omits the free line.
        part = replace(
            variation,
            voice=0,
            grid=[row.copy() for row in variation.grid],
            rhythms=[int(variation.grid[0][0] > 0)] + [0] * f.span,
        )
        filled = True
    else:
        part, filled = counterpoint(f, x, t, variation)
    return t, Trio(variation, part, strict, filled, before, middle, omit_upper)


def reread_subject(f, opening, source, n, readings):
    """Ranked imitations can respell the subject and extend ties beyond it."""
    earlier = list(map(list, opening))
    for _ in range(readings):
        initial = tuple(
            tuple(row[source * f.width : (source + n) * f.width + 1]) for row in earlier[:2]
        )
        revisit(
            earlier,
            f.voice,
            source,
            n,
            f.width,
            f.chords[source:],
            (f.home,) * (n + 1),
            f.marks[source],
            f.home,
        )
        if initial == tuple(
            tuple(row[source * f.width : (source + n) * f.width + 1]) for row in earlier[:2]
        ):
            break
    return tuple(map(tuple, earlier))


def revisit(rows, voice, start, n, w, chords, keys, marks, prior, *, parts=2):
    """Re-read the motif in place (0x4dc54), including its last partial unit.

    A change of mode can rewrite pitches in the source itself. The opening
    key supplies the scale. Local chords determine the minor degrees, then
    all sounding parts vote on inflections over the borrowed span only.
    """
    from .melody import DEGREES
    from .progression import relative

    row = rows[voice]
    key = keys[0]
    lo = start * w
    hi = lo + n * w
    if row[lo] > 0 and row[lo + 1] <= 0:
        row[lo + 1] = -1
    for tick in range(hi + 1, hi + w):
        if not row[tick]:
            row[tick] = -1
    for tick in range(lo + 1, hi + 1):
        u = min((tick - lo) // w, n - 1)
        if row[tick] <= 0 or not (key ^ keys[u]) & 32:
            continue
        intervals = (0, 2, 4, 5, 7, 9, 11)
        if key & 32:
            chord = relative(chords[(tick - lo) // w], key)
            if chord & 64 and chord not in (71, 123):
                continue
            falling = chord == 32 and row[lo + (u + 1) * w] < row[lo + u * w]
            low = falling or chord in (37, 3, 8, 50)
            intervals = (0, 2, 3, 5, 7, 8, 10) if low else (0, 2, 3, 5, 7, 9, 11)
        root = key & 15
        octave, pc = divmod(row[tick] - root, 12)
        row[tick] = root + 12 * octave + intervals[DEGREES[pc]]
    if any(k & 32 for k in keys):
        strengths = tuple(4 if marks == 4 + i else 2 for i in range(parts))
        revised = inflect_parts(
            [r[lo : hi + 1] for r in rows[:parts]],
            tuple(chords[: n + 1]),
            w,
            key,
            strengths,
            tuple(r[lo - 1] if lo else -1 for r in rows[:parts]),
            tuple(chords[n + 1 :]),
            keys=keys,
            skip_first=tuple(i for i in range(parts) if key != prior and strengths[i] < 4),
        )
        for r, notes in zip(rows, revised):
            r[lo : hi + 1] = notes


def assemble(f, x, t, trio):
    """Join score segments, then account for analysis of the earlier themes.

    Each later passage owns the shared boundary. In-place analysis can
    alter sixths and sevenths and extend a tie just past a borrowed theme.
    """
    n, w = f.span, f.width
    before = [[], [], [], []]
    for v, row in enumerate(before):
        row.extend(f.grid[v][:-1] if v == f.voice else [0] * (w * n))
        if x.link:
            row.extend(x.link.grid[v][:-1])
        row.extend(x.lines[v][:-1] if v < 2 else [0] * (w * n))
        row.extend(t.lines[v][:-1] if v < 2 else [0] * (w * (len(t.chords) - 1)))
        row.extend(trio.part.grid[v])
    v = f.voice
    if n < 8 and f.home & 32 and (not v or (not x.link and not trio.omit_upper)):
        end = n * w
        before[v][:end] = inflect(before[v][: end + 1], tuple(f.chords), w, f.home, strength=4)[:-1]
    if not v or (x.link and not trio.omit_upper):
        keys = list(x.partner.local_keys or (x.partner.home,) * (n + 1))
        chords = x.partner.chords[:-1] + list(t.chords)
        start = n
        mark = x.partner.marks[0]
        prior = f.home
        if x.link:
            if v:
                chords = x.link.chords[:-1] + chords
                keys = [x.link.home] * 2 + keys
                mark = x.link.marks[0]
            else:
                start += 2
                prior = x.link.home
        revisit(before, v, start, n, w, chords, keys[: n + 1], mark, prior)
    return tuple(map(tuple, before))

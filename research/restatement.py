"""Return of the subject in the first destination key."""

from dataclasses import dataclass, replace

from partita.planner import plan

from .accompaniment import fill_line
from .bass import revisit
from .episode import Carry
from .fugue import entry_shift
from .melody import DEGREES
from .progression import absolute, preferences, relative
from .review import inflect_parts
from .sequence import near_register
from .subject import Phrase
from .variation import adapt


def transpose(chord, src, dest):
    """Map the diatonic triads by degree when the destination changes mode."""
    code = relative(chord, src)
    if (src ^ dest) & 32:
        major = (0, 34, 36, 5, 41, 59)
        minor = (32, 50, 3, 37, 8, 10)
        before, after = (minor, major) if src & 32 else (major, minor)
        if code in before:
            code = after[before.index(code)]
        if code == 39:
            code = 7
    return absolute(code, dest)


def prior_mask(f, x, t, d, u, v):
    """Look up the rhythm of an earlier unit, including an optional two-unit link."""
    n = f.span
    if u < n:
        return f.rhythms[u] if v == f.voice else 0
    u -= n
    if x.link:
        if u < 2:
            return x.link.rhythms[u] if v == f.voice else 0
        u -= 2
    if u < n:
        if v == f.voice:
            return x.partner.rhythms[u]
        if v >= 2:
            return 0
        return x.entry.rhythms[u] if x.link else x.trial.imitation[u]
    u -= n
    if u < len(t.chords) - 1:
        return t.rhythms[v][u] if v < 2 else 0
    u -= len(t.chords) - 1
    if v == 3:
        return f.rhythms[u]
    if v >= 2:
        return 0
    return d.part.rhythms[u] if v == f.voice else d.variation.rhythms[u]


def strengths(mark):
    """An unqualified subject mark counts twice in the minor-mode vote."""
    lead = mark - 4 if mark & 244 == 4 else -1
    return tuple(4 if i == lead else 2 for i in range(4))


def transfer(f, q, voice):
    """Bring the subject back in the selected part over a copy of its harmony.

    Retain the arrival note from the modulation. If the mode changes,
    preserve scale degrees and use the local harmony to select sixths
    and sevenths. The pitch source includes all earlier revisions.
    """
    n, w = f.span, f.width
    key = q.part.home
    grid = [[0] * (n * w + 1) for _ in range(4)]
    for i in (0, 1, 3):
        note = q.opening[i][-1]
        if not voice or note > 0:
            grid[i][:w] = [note] + [-1] * (w - 1)
    if voice and q.carry:
        # An abandoned chain may still be audible over the new duet.
        for i in (0, 3):
            tail = q.carry.tails[i]
            for j, note in enumerate(tail[: n * w], 1):
                if note:
                    grid[i][j] = note
        # The discarded model ends with a held boundary. The tie
        # markers can survive even when the last search cleared its pitch.
        end = max((j for j, mask in enumerate(q.carry.top_rhythms, 1) if mask), default=0)
        if 0 < end < n:
            grid[0][end * w + 1 : (end + 1) * w] = [-1] * (w - 1)
    chords = [transpose(c, f.home, key) for c in f.chords]
    if voice:
        chords[0] = q.part.chords[-1]
    shift = entry_shift(f, voice, key)
    source = q.opening[f.voice]
    root = key & 15
    for tick, note in enumerate(source[: w * n + 1]):
        if not tick and grid[voice][0] > 0:
            continue
        if note <= 0:
            grid[voice][tick] = -1 if tick == 1 and grid[voice][0] > 0 else note
            continue
        pitch = note + shift
        if (f.home ^ key) & 32:
            octave, pc = divmod(pitch - root, 12)
            if key & 32:
                u = tick // w
                code = relative(chords[u], key)
                low = code in (37, 3, 8, 50) or (code == 32 and source[u * w] > source[(u + 1) * w])
                scale = (0, 2, 3, 5, 7, 8, 10) if low else (0, 2, 3, 5, 7, 9, 11)
            else:
                scale = (0, 2, 4, 5, 7, 9, 11)
            pitch = root + 12 * octave + scale[DEGREES[pc]]
        grid[voice][tick] = pitch
    marks = [q.part.marks[-1] | 4 | voice] + [0] * n
    for j in range(n):
        if source[j * w] == -1:
            marks[j] |= f.marks[j] & 8
        marks[j] |= f.marks[j] & 32
    if key & 32:
        grid = [
            list(row)
            for row in inflect_parts(
                grid,
                tuple(chords),
                w,
                key,
                strengths(marks[0]),
                tuple(row[-2] for row in q.opening),
            )
        ]
    return grid, chords, marks


def restate(f, x, t, d, q, *, voice=0):
    """Prepare the free bass search under either statement in the new key."""
    n, w = f.span, f.width
    key = q.part.home
    root = key & 15
    start = q.part.offset + q.part.span
    grid, chords, marks = transfer(f, q, voice)
    # The bass cadence test at 0x2c04c indexes the four-column rhythm
    # grid as voice * 4 + unit. Only the penultimate grade depends on it.
    # The middle entry bypasses the bass cadence bonus entirely.
    earlier = 0 if voice else prior_mask(f, x, t, d, *divmod(start + n - 2 + 12, 4))
    g = replace(
        f,
        voice=3,
        home=key,
        goal=key & 32,
        offset=start,
        grid=grid,
        marks=marks,
        chords=chords,
        local_keys=(key,) * (n + 1),
        target=near_register(root, 3),
        limit=0,
        neighbour=0,
        reuse=0,
        # Before any successful bass window, a failed search leaves an invalid mask.
        last_mask=1 << w,
        weights=preferences(f.rng, 2, 7),
        options=0,
        terminal_flags=1,
        restricted=2,
        density=6,
        bias=4,
        recenter=True,
        enabled=int(voice == 0),
        earlier=earlier,
        rhythms=[1] + [0] * (n - 1) + [1],
        moves=dict.fromkeys(range(n * w + 1), 0),
    )
    return g


def add_bass(g, inspect=None):
    """Resolve the copied harmony to the new tonic before choosing bass notes."""
    g.chords[-1] = g.home
    g.grid[3][1 : g.width] = [0] * (g.width - 1)
    g, ok = fill_line(g, plan(g.seed).mask, inspect)
    return g, ok


def inflection(g, q):
    if g.home & 32:
        g.grid = [
            list(row)
            for row in inflect_parts(
                g.grid,
                tuple(g.chords),
                g.width,
                g.home,
                strengths(g.marks[0]),
                tuple(row[-2] for row in q.opening),
            )
        ]
    return g


def countertheme(f, x, q, bass, inspect=None):
    n, w = f.span, f.width
    # The varied line comes from the accompaniment to the first answer.
    at = n + 2 * bool(x.link)
    source = replace(x.partner, grid=[list(r[at * w : (at + n + 1) * w]) for r in q.opening])
    # The previous bass statement borrowed a span starting at the bridge.
    # Its last unit acquired an attack bit if a pitch sounded there.
    if f.voice and x.link and source.grid[f.voice][(n - 2) * w] > 0:
        source.rhythms = source.rhythms.copy()
        source.rhythms[n - 2] |= 1
    prior = replace(q.part, rhythms=q.masks[1])
    g = replace(
        bass,
        voice=1,
        goal=-1,
        options=0,
        restricted=0,
        density=0,
        bias=2,
        target=-1,
        last_mask=0,
        limit=0,
        reuse=0,
        neighbour=0,
        minor=0,
    )
    p, strict = adapt(g, source, True, inspect, previous=prior)
    return inflection(p, q), strict


@dataclass
class Restatement:
    part: Phrase
    masks: tuple
    opening: tuple
    before: int
    transferred: tuple
    duet: tuple
    trials: tuple
    filled: bool
    strict: bool
    carry: Carry | None = None


def resume_subject(f, x, t, d, q):
    """Reprise the subject in the new key, then fit two accompanying parts."""
    before = f.rng.state
    g = restate(f, x, t, d, q)
    transferred = tuple(g.chords), tuple(g.grid[0])
    g, filled = add_bass(g)
    trials = []

    def record(stage, part):
        if stage == "post":
            trials.append(
                (part.voice, part.terminal_flags, part.rng.state, tuple(part.grid[part.voice]))
            )

    record("post", g)
    g.marks[-1] |= 32
    inflection(g, q)
    duet = tuple(map(tuple, g.grid))
    h, strict = countertheme(f, x, q, g, record)
    # Restoring a trial at 0x37f2c extends the first attack over a blank
    # tick. This can happen when the bass search stopped immediately.
    if h.grid[3][0] > 0 and not h.grid[3][1]:
        h.grid[3][1] = -1
    masks = tuple(map(tuple, (f.rhythms, h.rhythms, [0] * (f.span + 1), g.rhythms)))
    # Rereading the answer can change its pitches, even after the trial
    # that used it has finished. Preserve the earlier checkpoint for comparison.
    rows = list(map(list, q.opening))
    at = f.span + 2 * bool(x.link)
    revisit(
        rows,
        f.voice,
        at,
        f.span,
        f.width,
        x.partner.chords[:-1] + list(t.chords),
        x.partner.local_keys or (x.partner.home,) * (f.span + 1),
        x.partner.marks[0],
        x.link.home if x.link else f.home,
    )
    opening = tuple(tuple(row[:-1] + tail) for row, tail in zip(rows, h.grid, strict=True))
    return Restatement(h, masks, opening, before, transferred, duet, tuple(trials), filled, strict)


@dataclass
class Duet:
    part: Phrase
    masks: tuple
    opening: tuple
    before: int
    transferred: tuple
    trials: tuple
    filled: bool
    carry: Carry | None = None


def middle_entry(f, x, t, d, previous):
    """Move the subject to the inner voice and write one new bass (0xfed4).

    The top part keeps its arrival note for one unit if present, then
    usually rests. A discarded chain can leave additional notes here.
    The cadence bonus used for the high entry is now off. The
    middle voice gets the actual subject, with no countertheme search.
    """
    before = f.rng.state
    g = restate(replace(f, preferences=previous.part.preferences), x, t, d, previous, voice=1)
    transferred = tuple(g.chords), tuple(g.grid[1])
    g, filled = add_bass(g)
    trials = ((3, g.span, g.rng.state, filled, tuple(g.grid[3])),)
    g.marks[-1] |= 32
    inflection(g, previous)
    rows = tuple(
        tuple(row[:-1]) + tuple(tail) for row, tail in zip(previous.opening, g.grid, strict=True)
    )
    tail = previous.carry.top_rhythms if previous.carry else ()
    top = (int(g.grid[0][0] > 0),) + (tail + (0,) * f.span)[: f.span]
    masks = (top, tuple(f.rhythms[: f.span]) + (1,), (0,) * (f.span + 1), tuple(g.rhythms))
    carry = None
    # The six-unit connection can restore an old draft, including
    # a discarded chain longer than both the draft and this entry.
    if previous.carry and len(previous.carry.chords) > f.span:
        tails = tuple(row[f.span * f.width :] for row in previous.carry.tails)
        carry = Carry(tails, previous.carry.chords[f.span :])
    # The last bass window resets the temporary minor-scale selection.
    g.minor = 0
    return Duet(g, masks, rows, before, transferred, trials, filled, carry)

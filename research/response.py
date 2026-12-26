"""Answer the opening of the second exposition in the dominant (0x1127c)."""

from dataclasses import replace

from partita.planner import plan

from .accompaniment import fill_line
from .bass import reread_subject
from .counterpoint import Texture, arrange
from .development import Development
from .episode import trade
from .fugue import entry_shift
from .harmony import chord_role
from .imitation import fit_paths
from .melody import DEGREES
from .patterned import outline
from .progression import absolute, preferences, relative
from .restatement import strengths, transpose
from .review import inflect_parts
from .sequence import near_register
from .subject import REGISTERS, continuation, run_phrase
from .voicing import Passage


def source(f, entry):
    """An inversion becomes the model in place of the opening subject."""
    g = entry.part
    start = 0
    if entry.scores:
        v = g.marks[0] & 1
        start = g.offset * f.width
        f = replace(
            f, home=g.home, voice=v, rhythms=list(entry.masks[v]), chords=g.chords, marks=g.marks
        )
    grid = [list(row[start : start + f.span * f.width + 1]) for row in entry.opening]
    return replace(f, grid=grid)


def rank(f, entry, model, voice, key):
    """Try a direct answer with two parts and a prospective bass."""
    origin = entry.part.home
    w, n = f.width, f.span
    line = model.grid[model.voice]
    steps, leaps, opening = outline(line, model.chords, w, model.home, n)
    delta = sum(x for x in steps + leaps if abs(x) < 99)

    def active(item, empty):
        return tuple(item if i == voice else empty for i in range(4))

    offsets = [6, 6, 0, 0]
    offsets[voice] += int(3 * delta / 4)
    blank = (99,) * (n + 1)
    context = Passage(
        width=w,
        key=key,
        minor=0,
        chords=(),
        keys=(),
        registers=REGISTERS,
        offsets=tuple(offsets),
        steps=active(steps, blank),
        second=active(leaps, blank),
        groups=active((0,) + (-1,) * (n - 1) + (1,), (-1,) * (n + 1)),
        opening=(opening, opening),
        entries=((voice, 0, 2 * voice), (voice, n, 2 * voice + 1)),
        distance_cost=8,
        doubling_cost=8,
        contour_weight=8,
        preserve=False,
        ascending=False,
    )
    grid = [[row[-1]] + [0] * ((n + 1) * w - 1) for row in entry.opening]
    first = next(t for t in line if t > 0)
    pitch = ((origin & 15) + (7 if chord_role(first, model.home) == 1 else 0)) % 12
    while pitch <= REGISTERS[voice] - 6:
        pitch += 12
    grid[voice][0] = pitch
    for row in grid:
        if row[0] > 0:
            row[1:w] = [-1] * (w - 1)
    proposal = replace(
        f, weights=preferences(f.rng, 258, 7), home=key, goal=key & 32, chords=[origin] + [-1] * n
    )
    if entry.carry:
        # Only harmonic membership sees the old notes. Voicing starts
        # with the clean grid above, after the controller clears them.
        from .connection import constraints

        proposal = replace(proposal, grid=constraints(entry), constrain_harmony=True)
    return fit_paths(proposal, context, grid, origin), opening


def accompany(f, x, entry, draft, minor):
    """Fill the old leading voice even when the new answer will be rejected."""
    g = entry.part
    v = g.marks[0] & 1
    w, n = f.width, f.span
    grid = draft.grid
    if grid[1 - v][0] > 0 and not grid[1 - v][1]:
        grid[1 - v][1] = -1
    chords = draft.path.chords
    voices = [
        [
            next((note for note in grid[i][j : j + w] if note > 0), -1)
            for j in range(0, n * w + 1, w)
        ]
        for i in (0, 1, 3)
    ]
    registers = (48, 40, 24)
    for i, row in enumerate(voices):
        if row[0] <= 0:
            # The late inverted subject may have stopped short of its
            # boundary. Use the tonic in effect during the answer.
            if f.enabled and i == 1:
                row[0] = next(a for a in range(voices[0][0] - 1, 0, -1) if chord_role(a, chords[0]))
                continue
            row[0] = (draft.path.keys[-1] if f.enabled else g.home) & 15
            while row[0] < registers[i] - 6:
                row[0] += 12
    # As in the original answer, the simultaneous search reads keys from
    # the very start of the score. Its last one depends on the first bridge.
    boundary = x.link.home if x.link else x.partner.local_keys[0]
    texture = Texture(chords, (f.home,) * n + (boundary,), registers, 11, minor)
    preferences(f.rng, 11, 7)
    placed = arrange(texture, voices)
    if placed:
        grid[v][::w] = voices[v]
    p = replace(
        f,
        voice=v,
        grid=grid,
        home=draft.path.keys[-1],
        chords=list(chords),
        local_keys=draft.path.labels,
        marks=draft.marks,
        offset=g.offset + n,
        indices=draft.indices,
        rhythms=[1] + [int(placed)] * (n - 1) + [1],
        weights=preferences(f.rng, 2, 7),
        preferences=g.preferences,
        goal=-1,
        target=-1,
        limit=0,
        reuse=0,
        neighbour=0,
        moves=dict.fromkeys(range(n * w + 1), 0),
        last_mask=1 << w,
        options=1,
        terminal_flags=1,
        restricted=2,
        include_start=False,
        density=6,
        bias=4,
        recenter=True,
        contour_weight=8,
    )
    return fill_line(p, plan(f.seed).mask)


def moving_bass(g, earlier_mask):
    """The additional exposition tests several bass rhythms per unit."""
    n = g.span
    g = replace(
        g,
        restricted=2,
        options=0,
        enabled=1,
        bias=4,
        density=6,
        direction=int(n == 2),
        rhythms=[1] + [0] * (n - 1) + [1],
        last_mask=0,
        earlier=earlier_mask(g.offset + n),
    )
    return fill_line(g, plan(g.seed).mask)


def bass(part, goal, target, bias, record, earlier_mask=None):
    """Use the regular bass pulse under the complete pair of voices."""
    w, n = part.width, part.span
    part.grid[3][1:w] = [0] * (w - 1)
    pulse = 17 if plan(part.seed).mask == 25 else 5
    g = replace(
        part,
        voice=3,
        goal=goal,
        target=target,
        weights=preferences(part.rng, 2, 7),
        options=2,
        terminal_flags=part.terminal_flags,
        expected=(),
        density=0,
        bias=bias,
        direction=0,
        restricted=14,
        contour_weight=0,
        last_mask=1 << w,
        rhythms=[pulse] * n + [1],
        moves=dict.fromkeys(range(w * n + 1), 0),
        limit=0,
        reuse=0,
        neighbour=0,
        recenter=True,
        enabled=0,
    )
    if earlier_mask:
        g, ok = moving_bass(g, earlier_mask)
    else:
        g, dec = run_phrase(g)
        ok = dec[-1].accepted
    record("post", g, ok)
    return g, ok


def fit(f, x, entry, model, key, record, earlier_mask=None):
    g = entry.part
    v = g.marks[0] & 1
    paths, opening = rank(f, entry, model, 1 - v, key)
    index = x.link.indices[0] if x.link and not entry.scores else -1
    drafts = [
        trade(
            model,
            path,
            1,
            0,
            opening,
            (1 - v,),
            entry.opening,
            entry.masks[1 - v][-2],
            g.marks[-1],
            destination=key,
            inspect=record,
            length=f.span,
            contour_weight=8,
            first_index=index,
        )
        for path in paths
    ]
    winner = max(drafts, key=lambda d: d.merit)
    scores = tuple(path.score for path in paths)
    p, ok = accompany(f, x, entry, winner, drafts[-1].minor)
    record("post", p, ok)
    if winner.relaxed:
        return scores, None, None, False
    p.marks[-1] |= 32
    active = winner.rhythms[1 - v]
    p.grid[1 - v][0] = winner.path.rows[1 - v][0] if active[0] & 1 else 0
    if g.grid[v][-1] > 0 or earlier_mask is None:
        p.grid[v][0] = g.grid[v][-1]
    if any(k & 32 for k in p.local_keys):
        p.grid = list(
            map(
                list,
                inflect_parts(
                    p.grid,
                    tuple(p.chords),
                    f.width,
                    key,
                    (2,) * 4,
                    tuple(row[-2] for row in g.grid),
                    keys=p.local_keys,
                ),
            )
        )
    part, filled = bass(p, -1, -1, 4, record, earlier_mask)
    masks = [(), (), (0,) * (f.span + 1), tuple(part.rhythms)]
    if earlier_mask:
        p.rhythms[0] |= int(p.grid[v][0] > 0)
    masks[v] = tuple(p.rhythms)
    masks[1 - v] = tuple(active)
    return scores, part, tuple(masks), ok and filled


def bridge(f, entry, key, record, earlier_mask=None):
    """A provisional attack in the answering voice constrains both searches."""
    g = entry.part
    v, w = g.marks[0] & 1, f.width
    setup = replace(plan(f.seed), rows=f.rows, values=g.preferences)
    base = replace(
        f,
        home=key,
        voice=v,
        grid=g.grid,
        chords=g.chords,
        marks=g.marks,
        offset=g.offset,
        direction=1,
    )
    p = continuation(base, setup, key & 32)
    for i in (3, 1 - v):
        if g.grid[i][-1] > 0:
            p.grid[i][:w] = [g.grid[i][-1]] + [-1] * (w - 1)
    p.grid[1 - v][-1] = (g.home & 15) + (43 if v else 31)
    p.local_keys = (key,) * 3
    p.terminal_flags = 1
    p.recenter = True
    p, dec = run_phrase(p)
    record("post", p, dec[-1].accepted)
    first = tuple(p.rhythms[:2])
    part, ok = bass(p, key & 32, near_register(key & 15, 3), 4, record, earlier_mask)
    if key & 32:
        part.grid = list(
            map(
                list,
                inflect_parts(
                    part.grid,
                    tuple(part.chords),
                    w,
                    key,
                    (2,) * 4,
                    tuple(row[-2] for row in g.grid),
                    skip_first=range(4),
                ),
            )
        )
    part.grid[1 - v][-1] = 0
    return part, first, ok and dec[-1].accepted


def copy_line(f, line, sv, voice, home, key, chords, remap=False):
    """Fit one of two borrowed lines to the new register and mode."""
    w, n = f.width, f.span
    shift = entry_shift(replace(f, voice=sv, home=home), voice, key, line=line)
    root = key & 15
    row = list(line)
    for tick, note in enumerate(line):
        if note <= 0:
            continue
        pitch = note + shift
        if (home ^ key) & 32 or remap:
            octave, pc = divmod(pitch - root, 12)
            if key & 32:
                u = tick // w
                code = relative(chords[u], key)
                if code & 64 and code not in (71, 123):
                    row[tick] = pitch
                    continue
                low = code in (37, 3, 8, 50) or (
                    code == 32 and u < n and line[u * w] > line[(u + 1) * w]
                )
                scale = (0, 2, 3, 5, 7, 8, 10) if low else (0, 2, 3, 5, 7, 9, 11)
            else:
                scale = (0, 2, 4, 5, 7, 9, 11)
            pitch = root + 12 * octave + scale[DEGREES[pc]]
        row[tick] = pitch
    return row


def copy_chord(chord, home, key):
    code = relative(chord, home)
    if (home ^ key) & 32:
        if home & 32 and code == 41:
            return absolute(5, key)
        if not home & 32 and code == 39:
            return absolute(39, key)
    return transpose(chord, home, key)


def borrow(f, x, entry, model, earlier, link, record, earlier_mask=None):
    """The last of the two copies determines the harmonies and motif indices."""
    g = entry.part
    v = g.marks[0] & 1
    n, w = f.span, f.width
    key = link.home
    start = g.offset if entry.scores else 0
    subject = earlier[model.voice][start * w : (start + n) * w + 1]
    a = n + 2 * bool(x.link)
    partner = earlier[f.voice][a * w : (a + n) * w + 1]
    other = x.partner
    keys = other.local_keys or (other.home,) * (n + 1)
    partner_chords = [
        copy_chord(c, (other.home & 15) | (local & 32), key)
        for c, local in zip(other.chords, keys, strict=True)
    ]
    partner_chords[0] = key
    if v:
        chords = partner_chords
        indices = other.indices[:n] or [-1] * n
    else:
        chords = [copy_chord(c, model.home, key) for c in model.chords]
        indices = g.indices[:n]
    marks = [32 | (5 - v)] + [0] * n
    grid = [[0] * (w * n + 1) for _ in range(4)]
    grid[3][0] = link.grid[3][-1]

    # As at the bass entry, a downward move of more than an octave can
    # trigger scale conversion through a negative signed remainder.
    def borrowed(line, source_voice, target_voice, home, harmony, remap=False):
        shift = entry_shift(replace(f, voice=source_voice, home=home), target_voice, key, line=line)
        remap |= earlier_mask is not None and shift < -12 and shift % 12 != 0
        return copy_line(f, line, source_voice, target_voice, home, key, harmony, remap)

    # During the extra exposition the accompaniment is copied and
    # inflected against its own harmony before the subject replaces it.
    harmony = partner_chords if earlier_mask else chords
    grid[v] = borrowed(partner, f.voice, v, x.partner.home, harmony, not x.link)
    grid[v][0] = link.grid[v][-1]
    for j in range(n):
        if partner[j * w] == -1:
            marks[j] |= x.partner.marks[j] & 8
        if subject[j * w] == -1:
            marks[j] |= model.marks[j] & 8
        marks[j] |= (model.marks[j] | x.partner.marks[j]) & 32

    def inflect(grid, harmony=chords):
        if not key & 32:
            return grid
        return list(
            map(
                list,
                inflect_parts(
                    grid,
                    tuple(harmony),
                    w,
                    key,
                    strengths(marks[0]),
                    tuple(row[-2] for row in link.grid),
                ),
            )
        )

    if earlier_mask and not v:
        grid = inflect(grid, partner_chords)
    grid[1 - v] = borrowed(subject, model.voice, 1 - v, model.home, chords)
    grid = inflect(grid)
    chords[-1] = key & 15
    p = replace(
        f,
        home=key,
        grid=grid,
        offset=link.offset + 2,
        chords=chords,
        marks=marks,
        indices=indices,
        local_keys=(key,) * (n + 1),
        preferences=g.preferences,
    )
    p, ok = bass(p, 0, near_register(key & 15, 3), 0, record, earlier_mask)
    p.marks[-1] |= 32
    p.grid = inflect(p.grid)
    return p, ok


def respond(f, x, entry, *, earlier_mask=None):
    """Try a strict answer for short subjects. Keep all draws after rejection."""
    g = entry.part
    v = g.marks[0] & 1
    n = f.span
    key = absolute(7 | (g.home & 32), g.home)
    model = source(f, entry)
    trials = []

    def record(stage, p, ok):
        if stage == "post":
            trials.append((p.voice, p.span, p.rng.state, ok, tuple(p.grid[p.voice])))

    earlier = entry.opening
    scores = ()
    part = None
    if n < 8:
        scores, part, masks, ok = fit(f, x, entry, model, key, record, earlier_mask)
        if not entry.scores:
            earlier = reread_subject(f, earlier, 0, n, len(scores))
        elif g.home & 32:
            rows = g.grid
            preceding = tuple(row[g.offset * f.width - 1] for row in earlier)
            for _ in scores:
                rows = inflect_parts(
                    rows, tuple(g.chords), f.width, g.home, strengths(g.marks[0]), preceding
                )
            earlier = tuple(
                row[: g.offset * f.width] + tail for row, tail in zip(earlier, rows, strict=True)
            )
    route = "direct"
    if part is None:
        route = "retry" if scores else "bridge"
        link, lead, filled = bridge(f, entry, key, record, earlier_mask)
        later, ok = borrow(f, x, entry, model, earlier, link, record, earlier_mask)
        ok = ok and filled
        masks = [(), (), (0,) * (n + 3), tuple(link.rhythms[:2] + later.rhythms)]
        # Earlier analysis may have marked an attack at the shared
        # endpoint of the subject or of the theme used over the first bass.
        partner = list(x.partner.rhythms[:n])
        if earlier_mask and not x.link:
            partner[0] |= int(x.lines[f.voice][0] > 0)
        if bool(f.voice) == bool(x.link):
            j = n - 2 if x.link else 0
            partner[j] |= int(x.lines[f.voice][j * f.width] > 0)
        masks[v] = lead + tuple(partner) + (1,)
        masks[1 - v] = (entry.masks[1 - v][-1], 0) + tuple(entry.masks[v])

        def joined(attr):
            return getattr(link, attr)[:2] + getattr(later, attr)

        grid = [a[:-1] + b for a, b in zip(link.grid, later.grid, strict=True)]
        part = replace(
            later,
            grid=grid,
            offset=link.offset,
            span=n + 2,
            chords=joined("chords"),
            marks=joined("marks"),
            local_keys=joined("local_keys"),
            indices=joined("indices"),
            rhythms=joined("rhythms"),
        )
    rows = tuple(row[:-1] + tuple(tail) for row, tail in zip(earlier, part.grid, strict=True))
    return Development(part, tuple(masks), rows, route, tuple(trials), ok, scores, route == "retry")

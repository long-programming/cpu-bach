"""Cadences after development episodes (0x419c)."""

from dataclasses import replace

from partita.planner import plan

from .counterpoint import Texture, arrange
from .development import Development
from .harmony import chord_role
from .progression import preferences
from .restatement import prior_mask
from .review import inflect_parts
from .sequence import near_register
from .subject import run_phrase


def cadence(f, x, t, d, first, episode, inspect=None, *, earlier_mask=None, units=2):
    """Close in the local key, writing the bass first, then middle and top."""
    last = episode.part
    home, w, rng = last.home, f.width, f.rng
    if earlier_mask is None and last.chords[-1] == home:
        return Development(None, episode.masks, episode.opening, "skip", (), True)
    mask = plan(f.seed).mask
    rapid = w == 4 and mask & 8
    n = units * 2 if rapid else units
    start = last.offset + last.span
    # The bass bonus at 0x2c04c reads an earlier rhythm with the two
    # indices transposed. Longer openings can reach the first modulation.
    unit, voice = divmod(start + n - 2 + 12, 4)
    earlier = (
        earlier_mask(start + n)
        if earlier_mask
        else (
            prior_mask(f, x, t, d, unit, voice)
            if unit < first.part.offset
            else first.masks[voice][unit - first.part.offset]
        )
    )
    grid = [[row[-1]] + [0] * (w * n) for row in episode.opening]
    for row in grid:
        if row[0] > 0:
            row[1:w] = [-1] * (w - 1)
    chords = [last.chords[-1]] + [-1] * (n - 1) + [home]
    if episode.carry:
        c = episode.carry
        for i, tail in enumerate(c.tails):
            for j, note in enumerate(tail[: n * w], 1):
                if note:
                    grid[i][j] = note
        for j, chord in enumerate(c.chords[: n - 1], 1):
            chords[j] = chord
        end = max((j for j, mask in enumerate(c.top_rhythms, 1) if mask), default=0)
        if 0 < end < n:
            grid[0][end * w + 1 : (end + 1) * w] = [-1] * (w - 1)
    grid[3][1:w] = [0] * (w - 1)
    g = replace(
        f,
        span=n,
        home=home,
        goal=home & 32,
        offset=start,
        grid=grid,
        marks=[last.marks[-1]] + [0] * n,
        chords=chords,
        local_keys=(home,) * (n + 1),
        indices=[-1] * n,
        limit=0,
        neighbour=0,
        reuse=0,
        last_mask=1 << w,
        terminal_flags=1,
        density=0,
        recenter=True,
        enabled=1,
        earlier=earlier,
        direction=9 if rapid else 0,
        harmonic_mask=255 if rapid else 15,
        stay_in_key=True,
        constrain_harmony=True,
        expanded=True,
        search_history=(),
    )
    # Counterpoint is keyed from the beginning of the entire score.
    initial = (f.home,) * f.span
    if x.link:
        initial += (x.link.home,) * 2
    initial += tuple(x.partner.local_keys or [x.partner.home] * (f.span + 1))
    minor = 0
    trials = []
    rhythms = [[0] * (n + 1) for _ in range(4)]
    for v in (3, 1, 0):
        bass = v == 3
        if not bass:
            voices = []
            for i in (0, 1, 3):
                row = g.grid[i]
                voices.append(
                    [
                        next((a for a in row[j : j + w] if a > 0), row[min(j + w - 1, n * w)])
                        for j in range(0, n * w + 1, w)
                    ]
                )
            for i, notes in enumerate(voices):
                if notes[0] <= 0:
                    if i == 1:
                        notes[0] = next(
                            a for a in range(voices[0][0] - 1, 0, -1) if chord_role(a, g.chords[0])
                        )
                    else:
                        notes[0] = near_register(home & 15, i)
            preferences(rng, 11, 7)
            tex = Texture(g.chords, initial[: n + 1], (48, 40, 24), 11, minor)
            if inspect:
                inspect("texture", tex, voices)
            if arrange(tex, voices):
                for j, note in enumerate(voices[v]):
                    if note > 0 and g.grid[v][j * w] <= 0:
                        g.grid[v][j * w] = note
                # The second placement refreshes the attack bits of the
                # completed middle voice, including ties with a held onset.
                if v == 0:
                    for tick, note in enumerate(g.grid[1]):
                        if note > 0:
                            rhythms[1][tick // w] |= 1 << (tick % w)
        p = replace(
            g,
            voice=v,
            options=2 if bass else 3,
            restricted=15 if bass else 14,
            bias=-8 if bass else 0,
            target=-1 if v == 1 else near_register(home & 15, v),
            weights=preferences(rng, 2, 7),
            rhythms=[1 if bass else 17 if mask == 25 else 5] * n + [1],
            moves=dict.fromkeys(range(n * w + 1), 0),
        )
        if inspect:
            inspect("start", p, None)
        p, dec = run_phrase(p, (lambda c: inspect("ctx", c, None)) if inspect else None)
        trials.append((v, n, p.rng.state, dec[-1].accepted, tuple(p.grid[v])))
        rhythms[v] = p.rhythms
        # On failure the zeroed last note selects pitch class zero.
        # An older projection can still supply its harmony.
        if bass and not dec[-1].accepted:
            if g.chords[len(dec)] == -1:
                g.chords[len(dec)] = p.projection.chords[0]
                labels = list(g.local_keys)
                labels[len(dec)] = p.projection.keys[0]
                g.local_keys = tuple(labels)
        minor = dec[-1].history[3] & 2
        if inspect:
            inspect("end", p, dec[-1].accepted)
    if home & 32:
        g.grid = [
            list(row)
            for row in inflect_parts(
                g.grid,
                tuple(g.chords),
                w,
                home,
                (2,) * 4,
                tuple(row[-2] for row in episode.opening),
                keys=g.local_keys,
            )
        ]
    if rapid:
        # Keep the even ticks. Each unit's last assignment of a chord
        # or mark wins, so these labels come from the second of each pair.
        g.local_keys = g.local_keys[1::2] + g.local_keys[-1:]
        g.indices = g.indices[:units]
        g.grid = [r[::2] for r in g.grid]
        g.span = units
        g.marks = g.marks[1::2] + g.marks[-1:]
        g.chords = g.chords[1::2] + g.chords[-1:]
    opening = tuple(
        row[:-1] + tuple(tail) for row, tail in zip(episode.opening, g.grid, strict=True)
    )
    return Development(
        g,
        tuple(tuple(m[: units + 1]) for m in rhythms),
        opening,
        "compressed" if rapid else "ordinary",
        tuple(trials),
        all(trial[3] for trial in trials),
    )

"""Assess a complete proposed subject, independently of note search."""

from dataclasses import dataclass, replace

from .harmony import chord_role
from .melody import degree
from .progression import relative


@dataclass
class Proposal:
    start: int
    width: int
    period: int
    kind: int
    key: int
    local: int
    register: int
    mask: int
    direction: int
    failed: bool
    line: tuple
    rhythms: tuple
    chords: tuple
    grades: tuple


def minor_line(p):
    """Apply the stronger inflection vote of the opening subject."""
    return inflect(p.line, p.chords, p.width, p.local, strength=4)


def inflect(
    notes, chords, w, key, *, strength=2, preceding=-1, following_chords=(), key_change=False
):
    """Vote on the sixth and seventh degrees in minor (0x375a8).

    A phrase ending on a held chord may look into the next phrase for
    its resolution. Only pitches inside the phrase are changed.
    """
    return inflect_parts(
        (notes,),
        chords,
        w,
        key,
        (strength,),
        (preceding,),
        following_chords,
        skip_first=(0,) if key_change else (),
    )[0]


def inflect_parts(
    parts,
    chords,
    w,
    key,
    strengths,
    preceding,
    following_chords=(),
    *,
    skip_first=(),
    keys=(),
    prior_vote=0,
):
    """All parts vote on the same alteration. One descending sixth can be exempt."""
    lines = [list(notes) for notes in parts]
    previous = prior_vote
    for u, chord in enumerate(chords[:-1]):
        if keys:
            key = keys[u]
        if not key & 32:
            continue
        root = key & 15
        here = relative(chord, key)
        ahead = (chords[u + 1 :] + following_chords)[: len(chords) - 1]
        following = next((x for x in ahead if x != chord), ahead[-1])
        there = relative(following, key)
        vote = -99
        if here in (7, 71, 59) and there == 32 or here == 66:
            vote = 99
        elif here == 7 and there == 8 or here == 32:
            vote = -1
        elif here == 37:
            vote = -3
        start = u * w
        exception = None
        for voice, (line, strength) in enumerate(zip(lines, strengths, strict=True)):
            if not u and voice in skip_first or keys and u and key != keys[u - 1] and strength < 4:
                continue
            last = line[start - 1] if u else preceding[voice]
            index = start
            for i in range(start, start + w + 1):
                pitch = line[i]
                if pitch <= 0:
                    continue
                pc = (pitch - root) % 12
                now = degree(pitch, key) % 7
                if last > 0 and abs(last - pitch) <= 3:
                    before = degree(last, key) % 7
                    step = (now - before) % 7
                    if step == 1 and (
                        (i > start and before == 6) or pc == 11 or (i < start + w and now == 6)
                    ):
                        vote += strength
                    if step == 6:
                        if (i > start and before == 5) or pc == 8 or (i < start + w and now == 5):
                            vote -= strength
                        if exception is None and i > start and before == 5:
                            exception = (voice, index)
                if now == 5 and i < start + w and exception != (voice, index):
                    exception = -2
                last, index = pitch, i
        if u and chord == chords[u - 1] and chord != key and previous and abs(vote) < 50:
            vote = previous
        previous = vote
        for voice, line in enumerate(lines):
            for i in range(start, start + w):
                # A pitch below the root reads the zero padding before the pitch-class map.
                pc = max(0, line[i] - root) % 12
                if line[i] > 0 and pc >= 8 and vote:
                    line[i] += int(vote > 0 and (voice, i) != exception) - (pc & 1)
    return tuple(tuple(line) for line in lines)


def paired(p):
    return (
        not p.start
        and p.kind == 7
        and len(p.rhythms) == 4
        and p.period == 2
        and (p.rhythms[0] | 1, p.rhythms[1]) == p.rhythms[2:]
    )


def repeated_halves(p):
    """Opening type 7 subject, with matched rhythms two units apart."""
    previous = None
    moves = []
    for pitch in p.line:
        move = 99
        if pitch > 0:
            now = degree(pitch, p.local)
            if previous is not None:
                move = now - previous
            previous = now
        moves.append(move)
    half = 2 * p.width
    return sum(abs(x - y) for x, y in zip(moves[1 : half + 1], moves[half + 1 :])) < 4


def review(p):
    """0x143d0. Smaller penalties are better. 99 can be followed by surcharges."""
    span = len(p.rhythms)
    ticks = span * p.width
    cost = 2 if abs(p.line[-1] - p.line[-1 - p.width]) > 3 else 0
    if paired(p):
        if repeated_halves(p):
            return 99
        if p.local & 32:
            p = replace(p, line=minor_line(p))
    active = (p.mask & ((1 << p.width) - 1)).bit_count()
    peak = -1
    threshold = -999
    skips = 0
    for j, (mask, chord, grade) in enumerate(zip(p.rhythms, p.chords, p.grades)):
        if grade > threshold:
            peak = j
            threshold = grade - 3
        if p.width == 4 and mask & 6 == 2:
            skips += j + 1
        if chord & 64 and (chord & 16 or relative(chord, p.key) == 66):
            cost += 1
    if span > 2 and all(x == p.rhythms[0] | 1 for x in p.rhythms[1:]):
        cost += 99

    occupancy = [0] * 12
    occupancy[p.key & 15] = -1
    highest, lowest = 0, 999
    high_at = low_at = -1
    last = first = -1
    attacks = even = leaps = 0
    for t, pitch in enumerate(p.line):
        if pitch > 0:
            if pitch == highest and pitch != last:
                high_at = -1
            if pitch == lowest:
                low_at = -1
            if pitch > highest:
                highest, high_at = pitch, t
            if pitch < lowest:
                lowest, low_at = pitch, t
            if last != -1:
                gap = abs(pitch - last)
                leaps += gap > 2 or gap == 0
                if gap >= 12:
                    cost = 99
            if first < 0:
                first = pitch
            last = pitch
            occupancy[last % 12] += 1
            attacks += 1
            even += t % 2 == 0
        if last != -1:
            occupancy[last % 12] += 1
    extent = highest - lowest
    scale = span if p.direction >= 0 else 2 * span // (2 - p.direction)
    if p.failed or extent <= min(11, scale + 2) or leaps < scale // 2 or extent > span + 9:
        cost = 99
    if max(high_at, low_at) < ticks // 2:
        cost += 1
    if p.chords[-1] == p.key and chord_role(last, p.key) not in (1, 2):
        cost += 1
    if abs(first - last) >= 12 and abs(last - p.register) > 6:
        cost += 2
    if skips >= span:
        cost += 2
    if p.direction >= 0:
        minimum = 2 * active + 1 if span == 6 else active * span // 2
        if attacks > ticks or attacks < minimum:
            cost += 2
        if peak < span // 2:
            cost += 1
    else:
        if even > 2 * active * span // (4 - p.direction) + 1 and p.mask == 255:
            cost += 2
        if attacks <= active * span // 3:
            cost += 2
    if span > 2:
        cost += 2 * sum(x > (ticks + attacks) // 3 for x in occupancy)
    return cost


def retry(penalty, attempt, span, opening):
    """0x132c4. Attempt numbers begin at one."""
    return penalty > (attempt + 1) * span // (64 if opening else 16)


def reviewed_line(p):
    """The duplicate check itself can change the eventual sounding line."""
    return minor_line(p) if paired(p) and p.local & 32 else p.line

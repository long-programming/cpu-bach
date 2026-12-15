"""Independent semantic models for individual big-endian ARM routines."""


def chord_role(pitch, chord):
    """0x36e34. Returns position within a coded harmony, 0 for a nonmember."""
    if pitch <= 0:
        return 0
    d = (pitch - (chord & 15)) % 12
    if d == 0:
        return 1
    if d == (5 if chord & 128 else 3 if chord & 32 else 4):
        return 2
    if chord & 256 and d == 11:
        return 4
    if chord & 16:
        if d == 6:
            return 3
        if chord & 64 and d == 9:
            return 4
    elif chord & 128:
        if d == 9:
            return 3
    else:
        if d == 7:
            return 3
        if chord & 64 and d == 10:
            return 4
    return 0


def vertical(pitch, others):
    """0x2c204. Three voice bitsets and a scalar interval grade."""
    same = a = b = 0
    grade = 8
    if pitch > 0:
        for v, other in enumerate(others):
            if other <= 0:
                continue
            # The original indexes its pitch-class table at 48 + pitch - other.
            # Negative indices reach zero-filled bytes before the table.
            d = max(0, 48 + pitch - other) % 12
            if d == 0:
                same |= 1 << v
            if d == 6 or d == (5 if other > pitch else 7):
                a |= 1 << v
            if d == 6 or d == (7 if other > pitch else 5):
                b |= 1 << v
            g = (2,39,39,0,0,3,4,3,0,0,39,39)[d]
            grade = 39 if 39 in (g,grade) else min(g,grade)
    return (same, a, b), 0 if grade == 8 else grade


def terminal(voice, start, now, pitch, *, width, span, registers, key, prior,
             simultaneous, direction, target, restricted=False, flags=0):
    """0x2bd78. Segment-end score contribution, given an established context."""
    age = now-start
    score = 0
    if voice == 3 or not restricted or flags & 8:
        if voice == 3:
            center = registers[3] + ((key & 15)+7)%12 - (8*age)//(span*width)
        else:
            center = registers[voice] + span - abs(age - span*2)//2
        score -= abs(pitch-center)*((4*age)//(span*width))
    if prior == pitch:
        score += 16 if direction < 0 else -16
    for i, other in enumerate(simultaneous):
        gap = registers[i]-registers[voice]
        if i != voice and other > 0 and abs(gap) > 4 and gap*(other-pitch) <= 0:
            score -= 128
    if target != -1:
        score -= 32*abs(pitch-target)//(span*width-age+4)
    return score


def next_harmony(role, chord, key, voice, elapsed, span, changed, flags, enabled, earlier):
    """0x2c04c. Contribution to the next-chord pitch class table."""
    if not role:
        return -9999
    if voice != 3:
        return 0
    score = 0
    if role == 1:
        if chord == key and elapsed != span:
            score -= 48
        if chord & 128:
            score += 128
        if flags & 15 == 0 and elapsed >= span-1 and enabled:
            score += 128 if earlier == 1 or elapsed == span else 64
    if role == 2:
        relative = (chord & 0xfff0) | (((chord & 15) - (key & 15)) % 12)
        if relative in (36, 3):
            score -= 96
    if role == 3 and changed:
        score -= 64
    return score


def contour(grid, entries, key, ascending_only):
    """0x243a4 and 0x24660. Compare grouped diatonic motion at unit boundaries."""
    last = [None]*8
    delta = [None]*8
    points = 0
    scale = (0,0,1,2,2,3,3,4,5,5,6,6)
    for voice, tick, group in entries:
        p = grid[voice][tick]
        octave, pc = divmod(p - (key & 15) + 12, 12)
        degree = 7*octave + scale[pc] if p > 0 else 0
        prev, last[group] = last[group], degree
        if prev is None:
            continue
        step = degree-prev
        weight = 2 if voice == 0 else 1
        if step == 0:
            points -= 3*weight
        if delta[group] is None:
            delta[group] = step
        elif step != delta[group] or step == 0:
            delta[group] = None
        elif abs(step) <= 2 and (not ascending_only or step > 0):
            points += (3-abs(step))*weight
    return points


def diatonic(pitch, steps, key, minor_mode=0):
    """0x36c44. Snap off-scale pitches, then count scale members along the path."""
    if not steps:
        return pitch
    root = key & 15
    mask = (0x9ad, 0xaad, 0x5ad)[minor_mode] if key & 32 else 0xab5
    scale = [i for i in range(12) if mask & (1 << i)]
    # Membership adds 12 before the table lookup, but the initial correction
    # omits that offset. At a very low pitch its negative index reads zero.
    if pitch < root or pitch-root < 2*abs(steps):
        def member(n):
            return mask & (1 << (max(0, n-root+12) % 12))
        if not member(pitch):
            pc = max(0, pitch-root) % 12
            pitch += scale[(0,0,1,2,2,3,3,4,5,5,6,6)[pc]] - pc
        direction = 1 if steps>0 else -1
        for _ in range(abs(steps)):
            pitch += direction
            while not member(pitch):
                pitch += direction
        return pitch
    octave, pc = divmod(pitch-root,12)
    degree = (0,0,1,2,2,3,3,4,5,5,6,6)[pc]
    octaves, index = divmod(degree+steps,7)
    return root + 12*(octave+octaves) + scale[index]


def boundary(*, chords, base, key, voice, elapsed, span, changed, flags,
             enabled, earlier, reference, match, fixed, sounding, doubling, scale):
    """Build all twelve upcoming pitch grades, after harmony selection."""
    grades = []
    for pc,(chord,score) in enumerate(zip(chords,base)):
        if score > -9999:
            role = chord_role(pc+12,chord)
            score += next_harmony(role,chord,key,voice,elapsed,span,changed,flags,enabled,earlier)
            if role and role == reference:
                score += match
        grades.append(score)
    if fixed > 0:
        grades[fixed%12] = 99
    for i,pitch in enumerate(sounding):
        if i != voice and pitch > 0:
            pc = pitch%12
            grades[pc] -= 2*doubling
            if pc-scale == 11:
                grades[pc] -= 99
    return grades

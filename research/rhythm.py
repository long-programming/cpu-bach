"""Independent models of rhythm generation and patterned repetition."""


def repetition(rng, depth):
    """0x40184 / 0x4036c. Construct a row by copying sibling subtrees."""
    if depth not in (2, 3, 4):
        raise ValueError("Expected two to four levels")
    size = 1 << depth
    for _ in range(4096):
        flags = [rng.draw(2) for _ in range(size - 1)]
        if sum(flags) != size // 2 - 1:
            continue
        row = list(range(size))
        for level in reversed(range(depth)):
            count = 1 << level
            half = size // (2 * count)
            for i in range(count):
                if flags[count - 1 + i]:
                    left = 2 * i * half
                    right = left + half
                    if rng.draw(2):
                        row[right : right + half] = row[left:right]
                    else:
                        row[left:right] = row[right : right + half]
        odd = sum(x % 2 for x in row)
        if size // 4 <= odd <= 3 * size // 4:
            return row
    raise RuntimeError("Repetition search exhausted")


def vary(row, period, span):
    """0x3ffc8. Break long repeats, then adapt the eight indices to meter."""
    seq = list(row)
    run = pairs = 0
    for i in range(8):
        run = run + 1 if i and seq[i] == seq[i - 1] else 0
        if run == 3:
            seq[i] = (seq[i] + 1) % 8
            run = 0
        if i > 1 and seq[i] == seq[i - 2]:
            pairs += 1
    if pairs == 6:
        for i in (6, 7):
            seq[i] = (seq[i] + 2) % 8
    if period == 3:
        seq[:span] = [seq[i - (i + 1) // 3] for i in range(span)]
    return seq


def bank(rng, width, mask, weights, direction=0, kind=7):
    """0x26d6c / 0x43d3c. Rebuild the eight rows, including later redraws."""
    phases = list(weights)
    if kind != 11 and width in (3, 4):
        phases[1] = 4 if width == 3 else 2

    def sample(offset):
        for _ in range(2048):
            if direction > -2:
                offset += direction
            elif offset <= 0:
                return 1
            bits = 1
            for j in range(width):
                if rng.draw(8) < phases[j] + offset:
                    bits |= 1 << j
            if bits != 3 and not (bits == 7 and width == 4 and rng.draw(2)):
                return bits & mask
        raise RuntimeError("Rhythm sampling exhausted")

    rows = []
    full = (1 << width) - 1
    for i, offset in enumerate((-2, 0, -1, 1, -3, -1, -2, 0)):
        first = sample(rng.draw(5) - 2)
        if i >= 4:
            first = rows[i - 4][0]
        fill = full if (first & 15).bit_count() <= (width + 1) // 2 else full & 85
        rows.append((first, fill, fill, sample(-3), sample(offset), sample(2), full, full & 85, 1))
    return tuple(rows)


def first_fugue(seed_plan):
    """Worked short-subject route, with one bank redraw and two index rows.

    This route is observed at seed 42. The form controller determines the
    number of regeneration attempts. Other seeds can have different routes.
    """
    from partita.planner import Stream

    from .progression import preferences

    rng = Stream(seed_plan.state)
    voice = rng.draw(2)

    def indices():
        return vary(repetition(rng, 3), 2, 2)

    first = repetition(rng, 3)
    rows = bank(rng, seed_plan.width, seed_plan.mask, (8, 2, 6, 4, 7, 3))
    second = indices()
    weights = preferences(rng, 258, 7)
    return rng, voice, rows, (first, second), weights


def initial_mask(bits, width, length):
    """0x27ea0. Delay the entrance of a longer subject."""
    if length <= 4:
        return bits
    if width == 3:
        return bits & ~1 if bits & 4 else bits
    if bits in (15, 5):
        return bits - 1
    return 8 if bits & 12 == 8 else bits


def entrance(register, chord, voice, allow_third):
    """0x27de0. Alternate below and above the target, starting on it."""
    from .harmony import chord_role

    for n in range(1, 13):
        pitch = register + (n // 2 if n % 2 else -(n // 2))
        role = chord_role(pitch, chord)
        if role == 1 or (role == 2 and voice != 3 and allow_third):
            return pitch
    return pitch

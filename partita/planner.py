"""Reconstructed choices up through the first key plan in the type 7 path."""
from dataclasses import dataclass

MINOR = 32
NAMES = "C C♯ D E♭ E F F♯ G A♭ A B♭ B".split()


def key_name(key):
    return NAMES[key & 15] + (" minor" if key & MINOR else " major")


class Stream:
    def __init__(self, seed):
        self.state = seed & 0xffffffff
        self.draws = 0

    def draw(self, bound):
        if not 1 <= bound <= 65535:
            raise ValueError("bound outside supported range")
        self.state = (0x015A4E35 * self.state + 1) & 0xffffffff
        self.draws += 1
        return ((self.state >> 16 & 32767) * bound) >> 15


def signature(key):
    # Circle of fifths, with the tritone represented as six sharps.
    major = ((key & 15) + (3 if key & MINOR else 0)) % 12
    return (major * 7 + 5) % 12 - 5


def route(rng, home, count):
    """Walk through related keys. A rejected proposal still advances the stream."""
    if not 3 <= count <= 16:
        raise ValueError("expected 3–16 key slots")
    for _ in range(1024):  # defensive limit on the original unbounded restart
        path = [home]
        for left in range(count - 1, 0, -1):
            here = path[-1]
            steps = (37, 3, 39, 3, 10) if here & MINOR else (7, 5, 41, 36, 5)
            for _ in range(99):
                step = steps[rng.draw(5)]
                key = (step & MINOR) | (((here & 15) + (step & 15)) % 12)
                distance = abs(signature(home) - signature(key))
                cost = distance + bool((key ^ home) & MINOR)
                if left > cost and (distance <= 1 or count > 6):
                    break
            path.append(key)
        if path[-1] == home:
            return tuple(path)
    raise RuntimeError("key search exhausted")


def _patterns(rng, width, mask, weights):
    def sample(offset):
        for _ in range(2048):
            bits = 1
            for i in range(width):
                if rng.draw(8) < weights[i] + offset:
                    bits |= 1 << i
            if bits == 3 or (bits == 7 and width == 4 and rng.draw(2)):
                continue
            return bits & mask
        raise RuntimeError("mask search exhausted")

    rows = []
    full = (1 << width) - 1
    for i, offset in enumerate((-2, 0, -1, 1, -3, -1, -2, 0)):
        first = sample(rng.draw(5) - 2)
        if i >= 4:
            first = rows[i - 4][0]  # overwritten draw matters for later choices
        fill = full if (first & 15).bit_count() <= (width+1)//2 else full & 85
        rows.append((first, fill, fill, sample(-3), sample(offset),
                     sample(2), full, full & 85, 1))
    return tuple(rows)


@dataclass(frozen=True)
class Plan:
    width: int
    length: int
    mask: int
    values: tuple
    rows: tuple
    keys: tuple
    state: int
    draws: int


def plan(seed, override=None):
    """Fixed-seed entry, unmodified globals, optional explicit tonic."""
    rng = Stream(seed)
    for bound in (10, 10, 10, 4):
        rng.draw(bound)
    width = 4 if rng.draw(4) else 3
    length, mask = 4, 255
    weights = [8, 4 if width == 3 else 2, 6, 4, 7, 3]
    choice = rng.draw(16)
    if choice < 3:
        length = 6
    elif choice < 6:
        length = 8 if width == 3 else 6
    elif choice < 9:
        length = 8
    elif choice == 9:
        width, weights[1] = 6, 2
        if rng.draw(2):
            mask = 25
        else:
            mask = 45
            weights[2:4] = [4, 6]
    elif choice == 11:
        width, length, mask, weights[1] = 4, 8, 5, 2
    values = tuple((4, 6, 8, 11, 16)[rng.draw(5)] for _ in range(32))
    rows = _patterns(rng, width, mask, weights)
    home = (0, 41, 7, 5, 34)[rng.draw(5)]
    if override is not None:
        home = override
    keys = route(rng, home, 4)
    return Plan(width, length, mask, values, rows, keys, rng.state, rng.draws)

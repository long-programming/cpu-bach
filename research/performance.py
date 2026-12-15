"""Model the musical effect of starting the US player. No emulator required."""

from hashlib import sha256

from .bass import trio
from .fugue import exchange, subject
from .restatement import resume_subject
from .sequence import modulate


def start_player(rng):
    """Perform the primary-stream draws in 0x40470.

    At 0x40724 the player makes sixteen binary choices for an array of
    flags. At 0x4073c it makes one choice from three. The timing draws at
    0x404f4 and 0x40520 use a separate stream and cannot replace these.
    """
    flags = tuple(rng.draw(2) for _ in range(16))
    return flags, rng.draw(3)


def opening(seed, home=None, *, playback=True):
    """Follow a stand-alone type 7 fugue through the first transposed return."""
    f = subject(seed, home)
    x = exchange(f)
    t, d = trio(f, x)
    if playback:
        start_player(f.rng)
    q = modulate(f, x, t, d)
    return resume_subject(f, x, t, d, q)


def fingerprint(rows):
    """Four pitch lanes, including rests, ties and the shared final tick."""
    return sha256(b"".join(bytes(n & 255 for n in row) for row in rows)).hexdigest()

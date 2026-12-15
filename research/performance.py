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


def opening(
    seed,
    home=None,
    *,
    playback=True,
    development=False,
    connection=False,
    late_at=None,
    middle=False,
):
    """Follow a stand-alone type 7 fugue through the return or the following episode."""
    f = subject(seed, home)
    x = exchange(f)
    t, d = trio(f, x)
    if playback:
        start_player(f.rng)
    q = modulate(f, x, t, d)
    h = resume_subject(f, x, t, d, q)
    if development or connection or middle:
        from .development import develop

        episode = develop(f, x, t, h)
        if connection or middle:
            from .connection import connect

            link = connect(f, x, t, episode, late_at=late_at)
            if middle:
                from .restatement import middle_entry

                return middle_entry(f, x, t, d, episode if link.part is None else link)
            return link
        return episode
    return h


def fingerprint(rows):
    """Hash the supplied pitch lanes in voice order, preserving ties and rests."""
    return sha256(b"".join(bytes(n & 255 for n in row) for row in rows)).hexdigest()

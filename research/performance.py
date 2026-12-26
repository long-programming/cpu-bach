"""Model the musical effect of starting the US player. No emulator required."""

from dataclasses import dataclass, replace
from hashlib import sha256

from .bass import trio
from .fugue import exchange, subject
from .restatement import resume_subject
from .sequence import modulate
from .subject import Phrase


def start_player(rng):
    """Perform the primary-stream draws in 0x40470.

    At 0x40724 the player makes sixteen binary choices for an array of
    flags. At 0x4073c it makes one choice from three. The timing draws at
    0x404f4 and 0x40520 use a separate stream and cannot replace these.
    """
    flags = tuple(rng.draw(2) for _ in range(16))
    return flags, rng.draw(3)


STAGES = (
    "sequence",
    "restatement",
    "development",
    "connection",
    "middle",
    "continuation",
    "cadence",
    "reprise",
    "response",
    "resolution",
    "bass_return",
    "modulation",
    "arrival",
    "stretto",
    "closing_exchange",
    "third_exposition",
    "third_episode",
)


@dataclass
class Performance:
    """Material composed so far. All passages share the same random stream."""

    subject: Phrase
    stages: dict
    before: int
    filled: bool
    flags: tuple
    choice: int | None

    @property
    def last(self):
        return next(reversed(self.stages.values()))


def passages(f, x, t, d, late_at, episode_late_at):
    """Advance lazily so the caller can stop at an exact musical boundary."""
    q = modulate(f, x, t, d)
    yield q
    h = resume_subject(f, x, t, d, q)
    yield h
    from .development import develop

    episode = develop(f, x, t, h)
    yield episode
    from .connection import connect

    link = connect(f, x, t, episode, late_at=late_at)
    yield link
    from .restatement import middle_entry

    entry = middle_entry(f, x, t, d, episode if link.part is None else link)
    yield entry
    continuation = develop(f, x, t, entry, late_at=episode_late_at)
    yield continuation
    from .cadence import cadence

    close = cadence(f, x, t, d, q, continuation)
    yield close
    from .reprise import reprise

    second = reprise(f, continuation, close)
    yield second
    from .response import respond

    answer = respond(f, x, second)
    yield answer
    from .resolution import resolve

    resolution = resolve(f, x, t, second, answer)
    yield resolution
    from .bass_return import bass_return

    low = bass_return(f, x, t, second, answer, resolution, omit_upper=d.omit_upper)
    yield low
    from partita.planner import plan

    from .episode import reprise_fragments

    t = replace(t, source=reprise_fragments(f, second, 2)[0])
    modulation = develop(f, x, t, low, destination=plan(f.seed, f.home).keys[2])
    yield modulation
    arrival = connect(f, x, t, modulation, fragments=reprise_fragments(f, second, 1))
    yield arrival
    from .stretto import stretto

    overlap = stretto(f, x, modulation if arrival.part is None else arrival)
    yield overlap
    from .after_stretto import after_stretto

    history = (q, h, episode, link, entry, continuation, close, second)
    closing = after_stretto(f, x, t, d, overlap, history)
    yield closing
    from .third_exposition import third_episode, third_exposition

    third = third_exposition(f, x, t, d, closing, history)
    yield third
    yield third_episode(f, x, t, d, third, history)


def compose_through(
    seed, home, stage, *, playback, late_at=None, episode_late_at=None, instrument=None
):
    """Build the score once, retaining earlier checkpoints for inspection."""
    if stage not in STAGES:
        raise ValueError("Unknown fugue checkpoint")
    f = subject(seed, home)
    x = exchange(f)
    t, d = trio(f, x, instrument=instrument)
    flags, choice = start_player(f.rng) if playback else ((), None)
    result = Performance(f, {}, f.rng.state, x.filled and d.filled, flags, choice)
    stream = passages(f, x, t, d, late_at, episode_late_at)
    for name in STAGES:
        result.before = f.rng.state
        part = next(stream)
        result.stages[name] = part
        result.filled &= part.filled
        if name == stage:
            break
    return result


def opening(
    seed,
    home=None,
    *,
    playback=True,
    development=False,
    connection=False,
    late_at=None,
    middle=False,
    continuation=False,
    cadence=False,
    reprise=False,
    response=False,
    resolution=False,
    bass_return=False,
    modulation=False,
    arrival=False,
    stretto=False,
    closing_exchange=False,
    third_exposition=False,
    third_episode=False,
    instrument=None,
    episode_late_at=None,
):
    """Return the requested stand-alone type 7 checkpoint."""
    stage = "restatement"
    for requested, name in zip(
        (
            development,
            connection,
            middle,
            continuation,
            cadence,
            reprise,
            response,
            resolution,
            bass_return,
            modulation,
            arrival,
            stretto,
            closing_exchange,
            third_exposition,
            third_episode,
        ),
        STAGES[2:],
        strict=True,
    ):
        if requested:
            stage = name
    return compose_through(
        seed,
        home,
        stage,
        playback=playback,
        instrument=instrument,
        late_at=late_at,
        episode_late_at=episode_late_at,
    ).last


def fingerprint(rows):
    """Hash the supplied pitch lanes in voice order, preserving ties and rests."""
    return sha256(b"".join(bytes(n & 255 for n in row) for row in rows)).hexdigest()

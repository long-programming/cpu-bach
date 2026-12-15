"""Generate and review successive four-unit fugue subjects without a disc."""

from dataclasses import dataclass, replace

from partita.planner import Stream, plan

from .review import Proposal, retry, review, reviewed_line
from .rhythm import bank
from .subject import REGISTERS, phase_weights, run_phrase, start_phrase


@dataclass
class Attempt:
    state: int
    proposal: Proposal | None
    penalty: int | None
    accepted: bool

    @property
    def line(self):
        return reviewed_line(self.proposal) if self.proposal else ()


def attempts(seed):
    """0x12ff4. The caller must select a seed with a four-unit subject.

    A failed melodic call has no playable line. Its disposable workspace
    can affect the numerical penalty, so predict only the retry in that case.
    """
    setup = plan(seed)
    if setup.length != 4:
        raise ValueError(f"Seed {seed} needs a {setup.length}-unit subject")
    rng = Stream(setup.state)
    voice = rng.draw(2)
    phases = phase_weights(setup)
    for number in range(1, 1025):
        if number > 1:
            if number % 4 == 0:
                values = tuple((4, 6, 8, 11, 16)[rng.draw(5)] for _ in range(32))
                setup = replace(setup, values=values)
                bank(rng, setup.width, setup.mask, phases)
            rows = bank(rng, setup.width, setup.mask, phases)
            setup = replace(setup, rows=rows)
        f, choices = run_phrase(start_phrase(seed, setup, rng, voice))
        if not choices[-1].accepted:
            yield Attempt(rng.state, None, None, False)
            continue
        p = Proposal(
            0,
            f.width,
            2,
            7,
            f.home,
            f.home,
            REGISTERS[voice],
            setup.mask,
            0,
            False,
            tuple(f.grid[voice]),
            tuple(f.rhythms[:-1]),
            tuple(f.chords),
            tuple(c.history[4] for c in choices),
        )
        penalty = review(p)
        accepted = not retry(penalty, number, 4, True)
        yield Attempt(rng.state, p, penalty, accepted)
        if accepted:
            return
    raise RuntimeError("No accepted subject within the research safety limit")

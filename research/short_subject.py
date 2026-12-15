"""Generate and review successive type 7 fugue subjects without a disc."""

from dataclasses import dataclass, replace

from partita.planner import Stream, plan

from .patterned import Memory, patterned
from .review import Proposal, retry, review, reviewed_line
from .rhythm import bank
from .subject import (
    REGISTERS,
    Phrase,
    continuation,
    phase_weights,
    run_phrase,
    start_phrase,
)


@dataclass
class Attempt:
    state: int
    proposal: Proposal | None
    penalty: int | None
    accepted: bool
    recovered: bool = False
    material: Phrase | None = None

    @property
    def line(self):
        return reviewed_line(self.proposal) if self.proposal else ()


def renew(setup, rng, phases):
    values = tuple((4, 6, 8, 11, 16)[rng.draw(5)] for _ in range(32))
    return replace(setup, values=values, rows=bank(rng, setup.width, setup.mask, phases))


def attempts(seed, home=None):
    """0x12ff4.

    A failed final phrase has no playable line. Its disposable workspace
    can affect the numerical penalty, so predict only the retry in that case.
    """
    setup = plan(seed, home)
    memory = Memory()
    rng = Stream(setup.state)
    voice = rng.draw(2)
    phases = phase_weights(setup)
    for number in range(1, 1025):
        if number > 1:
            if number % 4 == 0:
                setup = renew(setup, rng, phases)
            rows = bank(rng, setup.width, setup.mask, phases)
            setup = replace(setup, rows=rows)
        if setup.length == 8:
            f, grades = patterned(seed, setup, rng, voice, memory)
            recovered = False
            failed = memory.failed
        else:
            draft = start_phrase(seed, setup, rng, voice)
            draft.projection = memory.projection
            f, choices = run_phrase(draft)
            grades = [d.history[4] if d.accepted else 0 for d in choices]
            recovered = setup.length == 6 and not choices[-1].accepted
            if setup.length == 6:
                grades += [0] * (4 - len(grades))
                setup = renew(setup, rng, phases)
                tail, ending = run_phrase(continuation(f, setup, f.home & 32))
                f.grid[voice][-1:] = tail.grid[voice]
                f.indices[4:6] = tail.indices[:2]
                f.chords[-1:] = tail.chords
                f.rhythms[-1:] = tail.rhythms
                f.marks[-1:] = tail.marks
                f.rows, f.preferences = tail.rows, tail.preferences
                f.span = setup.length
                grades.extend(d.history[4] for d in ending)
                choices = ending
            failed = not choices[-1].accepted
            f.minor = choices[-1].history[3] & 2
        if failed:
            yield Attempt(rng.state, None, None, False, recovered)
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
            tuple(grades),
        )
        penalty = review(p)
        accepted = not retry(penalty, number, setup.length, True)
        yield Attempt(rng.state, p, penalty, accepted, recovered, f if accepted else None)
        if accepted:
            return
    raise RuntimeError("No accepted subject within the research safety limit")

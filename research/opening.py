"""Work through the first melodic decision of the seed-42 fugue without a disc.

Inputs include the observed form route, controller flags, and labels of the
14 completed harmonic branches. No random state, grades or melody are supplied.
"""

from partita.planner import plan

from .melody import FAIL, Context, search
from .progression import project, weight
from .rhythm import entrance, first_fugue, initial_mask


def alternatives(p):
    """Re-score the 14 observed paths. These are witnesses for one window.

    Each first move is followed by its surviving (row, column, chord)
    outcomes. The seventh flag contributes to the edge cost even when
    the chord actually sounded is simplified to D major.
    """
    choices = (
        (0, 0, ((6, 1, 66), (6, 2, 41), (6, 3, 130))),
        (2, 1, ((1, 0, 7), (1, 1, 66), (1, 2, 36))),
        (36, 2, ((7, 0, 41), (7, 1, 0))),
        (41, 3, ((5, 0, 66), (5, 2, 130))),
        (7, None, ((0, 0, 0), (0, 1, 66), (0, 2, 36), (0, 3, 41))),
    )

    def edge(row, column, chord):
        # The observed flag set disables the distance term.
        return weight(0, 71 if chord == 66 else chord, row, column, 258, p)

    for first, slot, paths in choices:
        start = -4 * (p[2] - 4) if slot is None else edge(0, slot, 66 if first == 2 else first)
        scores = [
            start + edge(row, col, target) - (128 if target == 7 else 0)
            for row, col, target in paths
        ]
        yield first, max(scores)


def opening():
    setup = plan(42)
    rng, voice, rows, indices, weights = first_fugue(setup)
    rng.draws = 0
    first = initial_mask(rows[indices[1][0]][0], setup.width, setup.length)
    registers = (48, 40, 32, 24)
    pitch = entrance(registers[voice], setup.keys[0], voice, False)
    preferences = list(setup.values)
    preferences[14] = 0
    # Voice 1 has no bass adjustment, doubling, fixed boundary or reference bonus.
    chords, values = zip(*alternatives(weights))
    upcoming, _, _ = project(values, chords, [7] * 5, [0] * 12, [0] * 12)
    grid = [[0] * 6 for _ in range(4)]
    grid[voice][1] = pitch
    scratch = [[0] * 9 for _ in range(8)]
    scratch[voice][0] = pitch
    return Context(
        voice=voice,
        start=0,
        first=1,
        width=setup.width,
        span=2,
        key=setup.keys[0],
        minor=1,
        registers=registers,
        target=-1,
        direction=0,
        flags=-1,
        terminal_flags=0,
        restricted=0,
        options=2,
        enabled=0,
        contour_weight=0,
        transpose=2,
        density=0,
        pattern=15,
        fixed=(pitch, 0, 0, 0, 0),
        expected={},
        preferences=tuple(preferences),
        phases=(8, 2, 6, 4),
        degrees=(3, 0, 0, 1, 2, 0, 0),
        reuse=0,
        neighbour=0,
        limit=0,
        ignore=1,
        reference=(-1, -1),
        chords=(7, -1),
        keys=(7, 7),
        marks=(5, 0),
        rhythms=(first, 5),
        scratch=scratch,
        grid=grid,
        moves=dict.fromkeys(range(6), 0),
        upcoming=tuple(upcoming),
        rng=rng,
        maxima=[FAIL] * 5,
    )


def demo():
    context = opening()
    notes, steps, history = [0] * 4, [0] * 4, [2, 0, 0, 0, 0, 0, -1]

    def show(tick, pitch, step, score):
        if tick == 2:
            print(f"Pitch {pitch:2d}   motion {step:+d}   partial score {score:3d}")

    value = search(context, notes, steps, history, trace=show)
    print(f"{context.rng.draws} trials, {context.leaves} endpoints")
    print(f"Winner {notes}   motion {steps}   final score {value}")


if __name__ == "__main__":
    demo()

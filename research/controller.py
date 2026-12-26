"""Independent type 7 movement director and shared coda chooser.

The score backend supplies the musical operations. No addresses, machine state,
disc or recorded decisions are needed here. Positions count harmonic units.
Voice instructions follow the section format (upper, middle, optional, bass).
The three-instruction shorthand omits voice 2, leaving the bass in slot 3.
"""

from partita.planner import MINOR, route

from .progression import absolute

OPEN = -1


def fugue(s):
    """Direct the whole fugue. Return the two closing choices for inspection."""
    s.initialize()
    for i, tonic in enumerate(route(s, s.home, 4)):
        s.keys[i] = tonic
        s.goals[i] = tonic & MINOR
        s.alternate[i] = tonic & MINOR
    s.bass_bonus = 0
    s.exposition(s.keys[0], 3 if s.group == 18 else OPEN, 0)
    s.start_player()
    length = s.subject_length
    step, fragment = s.step, s.fragment
    span = step + fragment

    # The first exchange changes key before the following entries.
    s.tonic(s.keys[1])
    key, goal = s.keys[1], s.goals[1]
    s.exchange(0, 1, s.at, goal, span, 1, 2)
    s.bass_bonus = 1
    s.section(key, goal, length, 16, -1, 2)
    s.borrow_offset = 0
    s.at -= length
    s.section(key, OPEN, length, -1, 18, -1)
    s.bass_bonus = 0
    s.episode(OPEN)
    if s.chords[s.at] != s.key:
        s.connect(0, 1, s.at, goal, span, 1, 2)
    s.section(key, goal, length, -1, 16, 2)
    s.episode(OPEN)
    if s.chords[s.at] != s.key:
        s.bass_bonus = 1
        s.cadence(step, 14, 14, -1, 15)
        s.bass_bonus = 0

    same_mode = (key ^ s.home) & MINOR == 0
    s.exposition(key, 14, int(length >= 6 and same_mode))
    s.tonic(s.keys[2])
    key, goal = s.keys[2], s.goals[2]
    s.episode(OPEN)
    if s.chords[s.at] != s.key:
        s.connect(0, 1, s.at, goal, span, 1, 2)
    s.stretto(s.at, goal, 1, 0, 0, fragment, 2)
    s.bass_bonus = 1
    if s.draw(2):
        s.exchange(0, 1, s.at, goal, span, 1, 2)
    else:
        s.exchange(0, 1, s.at, OPEN, fragment, 1, 2)
        s.cadence(step, 14, 14, -1, 15)

    if length < 6 and s.width <= 6:
        s.exposition(key, 2, 1)
        s.episode(goal)
    if s.chords[s.at] != s.key:
        s.connect(0, 1, s.at, goal, span, 1, 2)

    key, goal = s.keys[3], s.goals[3]
    s.tonic(s.keys[3])
    s.flags |= 1
    s.connect(1, 0, s.at, goal, span, 1, 13)
    s.flags = 0
    s.marks[s.at] = (s.marks[s.at] | 1024) & ~32
    s.upper_register += 6
    overlap = s.final_stretto(s.at, goal, fragment)
    s.at += overlap
    s.upper_register -= 6
    s.marks[s.at] |= 4096

    closing = s.draw(3)
    if closing:
        dominant_pedal(s, key, goal)
    else:
        s.span = 2 * step
        s.prepare(s.at, goal, 256)
        s.labels[s.at] = 91
        s.section(key, OPEN, step, 13, 2, 2)
        s.section(key, goal, step, -1, -1040, 2)

    s.reset_fragments()
    s.exchange(0, 1, s.at, goal, fragment, 0, 1)
    ending = coda(s, 3)
    s.marks[s.at - 3] |= 16
    s.marks[s.at] |= 32
    return closing, ending


def dominant_pedal(s, key, goal):
    """Link into a dominant pedal with a lower neighbor in the bass."""
    p = s.period
    s.connect(0, 1, s.at, 7, s.fragment + s.step, 1, 2)
    target = 8 if s.key & MINOR else 135
    n = s.relay(0, 1, s.at, target, s.fragment, 1, -1)
    dominant = (s.key & 15) + 7
    s.pedal(3, s.at - n, n, dominant)
    s.chords[s.at + 1] = s.chords[s.at]
    s.section(key, 118, p, 32, 2, 15)
    s.pedal(3, s.at - p, p - 1, dominant)
    s.chords[s.at + 1] = s.chords[s.at]
    s.section(key, 7, p, 13, 1, 15)
    s.pedal(3, s.at - p, p - 1, dominant - 1)
    s.section(key, goal, p, 13, 1, 2)
    s.pedal(3, s.at - p, p - 1, dominant)
    s.marks[s.at] = (s.marks[s.at] & ~32) | 1024


def choose_coda(draw, limit):
    """The two thresholds are strict. A fallback spends no extra draw."""
    if (draw == 2 and limit > 65) or (draw == 5 and limit > 60):
        return 4
    return draw


def coda(s, index):
    """Select a close. Outcomes 2 and 5 can fall back to the tonic pedal."""
    start = s.at
    key, goal = s.keys[index], s.goals[index]
    length, n = s.subject_length, s.fragment
    choice = choose_coda(s.draw(6), s.limit)

    if choice == 0:
        s.borrow_offset = 0
        s.section(key, OPEN, length, 16, 14, 14, 14)
        s.cadence(s.step, 14, 14, 14, 15)
    elif choice == 1:
        s.section(key, goal, length, 16, 1, 14)
        s.labels[s.at] = 175
        s.section(key, goal, n, 14, 14, 14, 14)
    elif choice == 2:
        s.section(key, goal, length, 16, 1, 14)
        s.labels[s.at] = 111
        s.extend_chord()
        s.at += 4
        s.clear_voices(s.at + 1, 3)
        s.length = s.at
        s.notify()
    elif choice == 3:
        if s.second_material != -1:
            s.section(key, goal, length, 16, -1, 14)
            s.borrow_offset = 0
            s.at -= length
            s.section(key, s.alternate[index], length, -1, 18, -1)
        else:
            s.section(key, goal, length, 16, 1, 14)
        subdominant = absolute(5 | (s.key & MINOR), s.home)
        for tonic, parts in ((subdominant, (-1, 32, 14)), (s.home, (32, 1, 14))):
            s.tonic(tonic)
            s.span = n
            s.prepare(s.at, tonic & MINOR, 256)
            s.section(tonic, tonic & MINOR, n, *parts)
    elif choice == 4:
        s.section(key, goal, length, 16, 1, 14)
        s.flags |= 2048
        size = s.relay(0, 1, s.at, goal, n, 1, -1)
        s.flags = 0
        s.pedal(3, s.at - size, size, s.key & 15)
    else:
        extended_coda(s, key, goal)
    if not s.labels[start]:
        s.labels[start] = 111
    return choice


def extended_coda(s, key, goal):
    p = s.period
    s.borrow_offset = 0
    s.section(key, 7, s.subject_length, 16, 2, 14)
    s.marks[s.at - 2] |= 16
    # Preference 12 changes twice, first restoring its old scale, then
    # doubling it again. A negative starting value rounds toward zero.
    s.preference = (s.preference + int(s.preference < 0)) // 2
    s.marks[s.at] |= 320
    s.labels[s.at] = 113
    s.section(key, 7, p, 13, -1, 15)
    s.preference *= 2
    s.section(key, 118, p, 13, -1, 15)
    s.pedal(3, s.at - 2 * p, 2 * p, (s.key & 15) + 7)
    s.preference *= 2
    for i in range(1, 4):
        s.chords[s.at + i] = s.chords[s.at]
    s.section(key, 7, 2 * p, 13, -1, 15)
    s.pedal(3, s.at - 2 * p, 2 * p - 1, (s.key & 15) + 6)
    s.labels[s.at] = 175
    s.section(key, 50 if s.key & MINOR else 34, p, 13, 13, 14)
    s.section(key, goal, p, 13, 14, 15)
    s.marks[s.at - 2 * p] |= 512
    s.marks[s.at - 3 * p] |= 16

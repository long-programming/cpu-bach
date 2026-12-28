"""All engines emit the same integer-tick, multivoice score."""
from dataclasses import dataclass
from functools import lru_cache
import json
from pathlib import Path
from random import Random

from .planner import MINOR, Stream, key_name, plan

PPQ = 24
MODES = {
    'fugato': ('Fugato', 'C.P.U. Bach study', '1994', (4, 4), 100,
               'The 3DO fugue planner chooses four keys. A new three-part arrangement develops a subject across them.'),
    'einfall': ('Einfall', 'C. P. E. Bach', '1757', (2, 2), 88,
                'Choose one of nine fragments independently for each hand in each bar. The final bass is fixed.'),
    'minuet': ('Minuet', 'J. P. Kirnberger', '1757', (3, 4), 108,
               'One die per bar chooses a pair of treble and bass fragments in D major. Each half repeats.'),
    'trio': ('Trio', 'J. P. Kirnberger', '1757', (3, 4), 96,
             'One die per bar selects a three-part texture in F major. Both eight-bar strains repeat.'),
    'waltz': ('Dice waltz', 'Attributed to Mozart', '1790s', (3, 8), 78,
              'Sum two dice per bar. The middle rows occur more often. The first strain repeats with a second ending.'),
}
HISTORICAL = ('einfall', 'minuet', 'trio', 'waltz')
# Append only. Android stores composer indices in selections and charging queues.
SYSTEMS = {
    'markov': ('Markov chains', 'Weighted transitions', 'Mathematical', (4, 4), 106,
               'Two Markov chains choose chords and melodic steps. Strong beats gravitate to chord tones.'),
    'cellular': ('Cellular automata', 'Binary cells', 'Mathematical', (4, 4), 90,
                 'Each live cell plays a pulse. Its neighbors determine the pitch and the next generation.'),
    'euclidean': ('Euclidean rhythms', 'Interlocking pulses', 'Mathematical', (4, 4), 116,
                  'Four voices distribute different numbers of attacks evenly over sixteen steps and rotate against one another.'),
    'fractal': ('Fractal variations', 'Recursive subdivision', 'Mathematical', (4, 4), 96,
                'A line built by recursive midpoint displacement sounds at three resolutions, then turns upside down and backwards.'),
    'stochastic': ('Stochastic clouds', 'Xenakis-inspired', 'Experimental', (4, 4), 82,
                   'Four moving pitch bands expand and contract while the density of independent attacks rises and falls.'),
    'tintinnabuli': ('Tintinnabuli', 'Triad and scale', 'Experimental', (3, 4), 62,
                     'A bell voice follows a stepwise melody using only the first or second tonic-triad note above or below it.'),
    'serial': ('Twelve-tone serialism', 'Row transformations', 'Experimental', (3, 4), 86,
               'A shuffled row of twelve pitch classes passes between three voices in prime, inverted and reversed forms.'),
    'canon': ('Canon at the octave', 'Delayed imitation', 'Historical technique', (4, 4), 84,
              'The second voice follows the leader one bar later and one octave lower. Each new note fits its echo.'),
    'counterpoint': ('Four-part counterpoint', 'Optimal voice leading', 'Mathematical', (4, 4), 76,
                     'Three voices harmonize a cantus. The search avoids crossing and parallel perfect intervals and minimizes leaps.'),
    'fugue': ('Mathematical fugue', 'Subject and answer', 'Mathematical', (4, 4), 88,
              'Four entries alternate tonic and dominant. Inversion and a final return lead to a dominant–tonic cadence.'),
    'invention': ('Four-part invention', 'Four independent lines', 'Mathematical', (4, 4), 80,
                  'A turn passes through all four voices. The search chooses harmonies, passing notes and suspensions together.'),
}
MODES.update(SYSTEMS)

# Shared family order and labels. The desktop uses 'fugato' for Studio.
GROUPS = (
    ('Bach and Studio', ('arm', 'fugato')),
    ('Historical', HISTORICAL),
    ('Mathematical', ('markov', 'cellular', 'euclidean', 'fractal')),
    ('Counterpoint', ('canon', 'counterpoint', 'fugue', 'invention')),
    ('Experimental', ('stochastic', 'tintinnabuli', 'serial')),
)
LABELS = dict(zip(('fugato', 'arm', *HISTORICAL),
                  ('Studio variations', 'C.P.U. Bach · Classic (3DO)', 'C. P. E. Bach · Einfall',
                   'Kirnberger · Minuet', 'Kirnberger · Trio', 'Dice waltz · attr. Mozart')))
LABELS.update({key: info[0] for key, info in SYSTEMS.items()})
LABELS["invention"] = "Mathematical counterpoint"


def title(name, score):
    return name + (' · ' if score.mode in SYSTEMS else ' in ') + score.tonic


@dataclass(frozen=True, order=True)
class Note:
    start: int
    voice: int
    pitch: int
    duration: int
    velocity: int


@dataclass
class Score:
    mode: str
    seed: int
    notes: list
    decisions: list
    sections: list
    tonic: str
    bar_ticks: int = 0
    original_bpm: int = 0

    @property
    def bar(self):
        n, d = MODES[self.mode][3]
        return self.bar_ticks or n * 4 * PPQ // d

    @property
    def total(self):
        return len(self.decisions) * self.bar

    def messages(self):
        events = []
        for n in self.notes:
            events.append((n.start, 1, n.voice, n.pitch, n.velocity))
            events.append((n.start+n.duration, 0, n.voice, n.pitch, 0))
        return sorted(events)


@lru_cache
def library(mode):
    return json.loads((Path(__file__).parent / 'data' / (mode+'.json')).read_text())


def historical(mode, seed):
    data = library(mode)
    table, bars = data['table'], data['bars']
    rng = Random(seed)
    key = {'minuet': 'D', 'trio': 'F'}.get(mode, 'C')
    score = Score(mode, seed, [], [], [], key+' major')
    if mode == 'einfall':
        selections = []
        for i in range(6):
            a, b = rng.randrange(9), rng.randrange(9) if i < 5 else 0
            high, low = table[a][i], table[b][i]
            selections.append(([bars[high-1][0], bars[low-1][1]], f'Treble {high}   ·   Bass {low}'))
        phrases = [('Theme', selections), ('Repeat', selections)]
    else:
        pairs = mode == 'waltz'
        rolls = [(rng.randint(1, 6), rng.randint(1, 6) if pairs else 0) for _ in range(16)]
        endings = [row[7] for row in table]

        def select(i, alternate=False):
            a, b = rolls[i]
            number = table[a+b-1-int(pairs)][i]
            index = number-1
            if pairs:
                index += sum(x < number for x in endings) + int(alternate)
            dice = f'{a} + {b} = {a+b}' if pairs else str(a)
            label = f'Roll {dice}   ·   Fragment {number}'
            if pairs and i == 7:
                label += 'b' if alternate else 'a'
            return bars[index], label

        first = [select(i) for i in range(8)]
        second = [select(i) for i in range(8, 16)]
        phrases = [('A', first), ('A′' if pairs else 'A', first[:-1]+[select(7, pairs)]), ('B', second)]
        if not pairs:
            phrases.append(('B', second))

    for label, measures in phrases:
        score.sections.append((len(score.decisions), label))
        for bar, detail in measures:
            offset = score.total
            score.decisions.append(detail)
            for v, voice in enumerate(bar):
                for t, duration, pitch in voice:
                    vel = 79 - 6*v + (7 if t == 0 else 0)
                    score.notes.append(Note(offset+t, v, pitch, duration, vel))
    score.notes.sort()
    return score


def fugato(seed):
    """Original realization. The reproduced 3DO path ends at the key plan."""
    p = plan(seed)
    rng = Stream(p.state)
    score = Score('fugato', seed, [], [], [], key_name(p.keys[0]))
    # Diatonic steps measured from a local chord root, in eighth notes.
    subject = ((0, 2, 1, 0, 4, 3, 2, 1), (0, 1, 2, 4, 3, 2, 1, 2),
               (0, 4, 3, 2, 1, 0, -1, 0), (0, 1, 2, 3, 4, 2, 1, 0))[rng.draw(4)]
    prev = [73, 62, 47]
    for section, key in enumerate(p.keys):
        score.sections.append((section*4, key_name(key)))
        tonic = key & 15
        scale = (0, 2, 3, 5, 7, 8, 10) if key & MINOR else (0, 2, 4, 5, 7, 9, 11)
        changes = ((0, 4, 5, 4), (0, 3, 1, 4), (0, 5, 3, 4), (0, 3, 4, 0))[section]
        for j, root in enumerate(changes):
            bar = section*4+j
            lead = (j + section) % 3
            final = bar == 15
            score.decisions.append(f'{key_name(key)}   ·   ' + ('Cadence' if final else
                                   ('Upper', 'Middle', 'Lower')[lead]+' voice leads'))

            def tone(degree):
                octaves, i = divmod(degree, 7)
                raised = int(i == 6 and root == 4 and bool(key & MINOR))
                return tonic + 12*octaves + scale[i] + raised

            for v, center in enumerate((73, 62, 47)):
                if v > bar:
                    continue
                if final:
                    pattern = [(0, (0, 2, 0)[v], 8)]
                elif v == lead:
                    shape = subject
                    if section == 2:
                        shape = tuple(4-x for x in subject)
                    pattern = [(t, x, 1) for t, x in enumerate(shape)]
                elif v == 2:
                    pattern = [(0, 0, 2), (2, 4, 2), (4, 2, 2), (6, 4, 2)]
                else:
                    shape = (2, 4, 2, 0) if v == 1 else (4, 2, 4, 2)
                    pattern = [(2*t, x, 2) for t, x in enumerate(shape)]
                # Keep the figure intact and choose an octave close to the last note.
                raw = [tone(root+x) for _, x, _ in pattern]
                mean = sum(raw)/len(raw)
                shift = min(range(24, 97, 12),
                            key=lambda n: 2*abs(n+mean-center)+abs(n+raw[0]-prev[v]))
                for (t, _, span), pitch in zip(pattern, raw):
                    prev[v] = pitch + shift
                    velocity = 72 + (v == lead)*9 + (t % 4 == 0)*6 + rng.draw(6)
                    score.notes.append(Note(bar*96+t*12, v, prev[v], span*12-1, velocity))
    score.notes.sort()
    return score


def compose(mode, seed):
    if mode in SYSTEMS:
        from .systems import generate
        return generate(mode, seed)
    return fugato(seed) if mode == 'fugato' else historical(mode, seed)

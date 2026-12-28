"""Menu order, weighted programming and new arrangements of the 16 forms."""
from pathlib import Path
import json

from .planner import Stream, key_name, plan, MINOR
from .music import Score, Note, fugato

PRESETS = ('Concert', 'Sunrise', 'Literary', 'Soirée', 'Party', 'Reverie', 'Sandman')
MENU = (0, 1, 6, 4, 3, 2, 5)
FORMS = ('Prelude & fugue', 'Prelude', 'Fugue', 'Fantasia',
         'Dance suite', 'Allemande', 'Gigue', 'Chaconne',
         'Sonata', 'Sonatina', 'Chorale', 'Chorale prelude',
         'Concerto', 'Allegro', 'Adagio', 'Vivace')
INSTRUMENTS = ('Piano', 'Harpsichord', 'Organ', 'Synthesizer', 'Oboe', 'Flute',
               'Recorder', 'Violin', 'Strings', 'Woodwinds', 'Chorus', 'Trumpet')
PATCHES = (0, 6, 19, 80, 68, 73, 74, 40, 48, 71, 52, 56)
BANK = Path(__file__).resolve().parents[1] / 'local/presets.json'
TEMPOS = (98, 100, 100, 84, 110, 94, 140, 88, 112, 122, 72, 78, 118, 132, 62, 152)


def defaults():
    if BANK.exists():
        return json.loads(BANK.read_text())
    return standard_bank()


def standard_bank():
    # Independently designed starting points on machines without a disc.
    bank = []
    for forms, instruments in [('02ac', '0128'), ('169f', '157'), ('125a', '016'),
                               ('459c', '178'), ('6cdf', '378b'), ('37be', '025'),
                               ('aeb', '05a')]:
        row = [6 if format(i,'x') in forms else 1 for i in range(16)]
        bank.append([row]+[[5 if format(i,'x') in instruments else 1 for i in range(12)]
                           for _ in range(16)])
    return bank


def pick(rng, weights):
    total = sum(weights)
    if not total:
        raise ValueError('Select at least one nonzero weight.')
    ticket = rng.draw(total)
    for i, w in enumerate(weights):
        if ticket < w:
            return i
        ticket -= w


def choose(seed, weights, previous=-1, fixed=None):
    return concert_choice(seed, weights, previous, fixed)[:2]


def concert_choice(seed, weights, previous=-1, fixed=None, index=0):
    stream = Stream(seed)
    form = fixed if fixed is not None else pick(stream, weights[0])
    if fixed is None and sum(weights[0]) >= 9:
        for _ in range(256):
            if form != previous:
                break
            form = pick(stream, weights[0])
    instrument = pick(stream, weights[form+1])
    minor = bool(index & 2)
    tonic = (7*(stream.draw(9)-4) + (57 if minor else 48)) % 12
    return form, instrument, tonic | (MINOR if minor else 0)


def programs(instrument, form):
    p = PATCHES[instrument]
    if instrument == 9:
        return (73, 68, 71, 70)
    if instrument == 8:
        return (40, 41, 42, 43)
    if form in (12, 13, 14, 15) or instrument in (4, 5, 6, 7, 11):
        return (p, 48, 42, 43)
    return (p,)*4


def arrange(seed, form):
    if form == 2:
        return fugato(seed)
    p = plan(seed)
    rng = Stream(p.state)
    meter = 72 if form in (6, 7) else 96
    score = Score('fugato', seed, [], [], [], key_name(p.keys[0]), meter)
    layouts = {
        0: [1, 1], 4: [5, 14, 6, 6], 8: [13, 14, 13, 15], 9: [13, 15],
        12: [13, 14, 15, 13],
    }
    styles = layouts.get(form, [form]*4)
    ground = (0, 4, 5, 3, 1, 4, 0, 4)
    theme = [rng.draw(3)*2 for _ in range(4)]
    for section, style in enumerate(styles):
        key = p.keys[0] if form == 7 or section == len(styles)-1 else p.keys[section]
        root = key & 15
        scale = (0, 2, 3, 5, 7, 8, 10) if key & MINOR else (0, 2, 4, 5, 7, 9, 11)
        score.sections.append((4*section, FORMS[style] if form in layouts else key_name(key)))
        for j in range(4):
            bar = section*4+j
            final = bar == len(styles)*4-1
            solo = form >= 12 and j in (1, 2)
            desc = ('Solo' if solo else 'Tutti') if form >= 12 else FORMS[style]
            score.decisions.append(f'{key_name(key)}   ·   {desc}')
            roots = list(ground) if style == 7 else [0, 4, 5, 2, 3, 1, 4, 0]
            if final or j == 3:
                roots[-2:] = [4, 0]
            voices = 4 if style in (10, 11) else 3
            for v in range(voices):
                if solo and v == 1:
                    continue
                bass = v == voices-1
                center = 46 if bass else 73 - 9*v
                # Each movement has its own rhythmic surface.
                units = {1: 6, 3: (6, 8, 12, 24)[rng.draw(4)], 5: 12,
                         6: 8, 7: (24, 12, 8, 6)[section], 10: 24, 11: 48,
                         13: 12, 14: 24, 15: 6}
                span = units[style]
                if bass and style != 10:
                    span = meter//2 if style == 7 else 24
                elif v and style != 10:
                    span = 12 if style == 11 or (v == 1 and style == 14) else 24
                if style == 10 and j == 3:
                    span = 48
                if final:
                    span = meter
                for t in range(0, meter, span):
                    half = int(t >= meter//2)
                    degree = roots[j*2+half]
                    if bass:
                        step = 0
                    elif v:
                        step = 2 if v == 1 else 4
                    elif style in (10, 11):
                        step = (4, 2, 4, 0, 2, 4, 2, 0)[2*j+half]
                    elif style == 1:
                        step = (0, 2, 4, 7, 4, 2, 4, 2)[(t//span)%8]
                    elif style == 3:
                        step = rng.draw(5)
                    elif style == 6:
                        step = (0, 2, 4, 2, 4, 2, 0, 2, 4)[(t//span)%9]
                    else:
                        step = theme[(t//span+j)%4] if t % 24 == 0 else (t//span+section)%5
                    if final:
                        degree, step = 0, (0, 2, 4, 0)[v] if not bass else 0
                    octave, i = divmod(degree+step, 7)
                    pitch = root + scale[i] + 12*octave
                    pitch += 12*round((center-(root+scale[degree]+3 if not bass else pitch))/12)
                    if degree == 4 and i == 6 and key & MINOR:
                        pitch += 1
                    vel = 78 - 5*v + 7*(t == 0) + 6*solo + rng.draw(5)
                    score.notes.append(Note(bar*meter+t, v, pitch, span-1, vel))
    if form == 0:
        follow = fugato(seed)
        offset = score.total
        score.sections.append((len(score.decisions), 'Fugue'))
        score.decisions.extend(follow.decisions)
        score.notes.extend(Note(n.start+offset, n.voice, n.pitch, n.duration, n.velocity)
                           for n in follow.notes)
    score.notes.sort()
    return score

"""Shared 3DO score extraction from an isolated ARM memory snapshot."""
from dataclasses import asdict
from hashlib import sha256
import struct

from partita.music import Note, Score, PPQ
from partita.planner import key_name


def opening_bpm(pulse, width):
    """Nominal opening tempo. The US player scales the grid period at 0x40658."""
    if pulse < 30:
        pulse *= 5
    period = pulse - pulse // 5
    return round(60 * 240 / (period * width)) if period > 0 else 0


def decode(read, seed, kind):
    def word(address):
        return int.from_bytes(read(address, 4), 'big')

    if word(0x526b0):
        raise RuntimeError('The composer stopped before the end of the score')
    width, length = word(0x5247c), word(0x52e04)
    if width not in (2, 3, 4, 6, 8) or not 0 < length <= 460:
        raise ValueError(f'Unexpected grid {width} × {length}')
    limit = min(1840, (length+2)*width)
    key = word(0x52e10)
    unit = PPQ // width
    result = []
    for v in range(8):
        grid = read(0x5c2bc+1840*v, limit)
        for i, n in enumerate(grid):
            if 0 < n < 128:
                j = i+1
                while j < limit and grid[j] == 255:
                    j += 1
                # Register, dynamics and bar lines are modern rendering choices.
                result.append(Note(i*unit, v, min(127, n+24), (j-i)*unit,
                                   73 + (i%width == 0)*7 - v*2))
    if not result:
        raise RuntimeError('This movement produced no notes')
    result.sort()
    bars = (length+5)//4
    keys = list(read(0x5fea4, length))
    chords = [word(0x6010c+4*i) for i in range(length)]
    labels = []
    for i in range(bars):
        pos = min(i*4, length-1)
        local = keys[pos]
        label = key_name(local) if local & 15 < 12 and local != 255 else 'Coda'
        symbols = []
        for chord in chords[pos:pos+4]:
            if chord & 15 < 12 and chord != 0xffffffff:
                symbol = key_name(chord).replace(' major','').replace(' minor','m')
                if chord & 16:
                    symbol += '°'
                elif chord & 64:
                    symbol += '7'
                symbols.append(symbol)
        labels.append(label + '   ·   ' + '   '.join(symbols))
    score = Score('fugato', seed, result, labels, [(0, key_name(key))], key_name(key))
    score.original_bpm = opening_bpm(word(0x5246c), width)
    meta = dict(type=kind, seed=seed, key=key, width=width, length=length,
                section_count=word(0x52e3c), draws_since_reset=word(0x57adc),
                sections=[struct.unpack('>13i', read(0x66a30+52*i, 52))
                          for i in range(min(word(0x52e3c),64))],
                chords=chords, keys=keys, notes=len(result),
                grid_sha256=sha256(read(0x5c2bc, 1840*8)).hexdigest())
    return score, meta


def assemble(movement, data, seed, form, home=None):
    score, meta = movement(data, seed, form, home)
    records = [meta]
    if form == 0:
        other, second = movement(data, seed, 2, home=meta['key'])
        offset = score.total
        score.sections.append((len(score.decisions), 'Fugue'))
        score.decisions.extend(other.decisions)
        score.notes.extend(Note(n.start+offset, n.voice, n.pitch, n.duration, n.velocity)
                           for n in other.notes)
        records.append(second)
    return dict(score=asdict(score), trace=records)

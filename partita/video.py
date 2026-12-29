"""Score-driven display lists shared by Qt and Android. No playback clock or RNG."""
import json
from math import ceil
from .music import PPQ
from .concert import INSTRUMENTS

FPS = 30
SIZE = 1080
GOLD, MINT, WHITE, MUTED = 'ffcf79', '83e3c5', 'fff9eb', 'a3c7bf'
COLORS = (GOLD, MINT, 'ff9379', 'acaaff', 'efacd5', '89cfff', 'c2dc85', 'ffc1a1')


def rect(x, y, w, h, color, radius=4):
    return [0, x, y, w, h, color, radius]


def text(x, y, value, size, color=WHITE, style=0, width=960, right=False):
    return [1, x, y, str(value), size, color, style, width, right]


class Movie:
    def __init__(self, title, seed, instrument, bpm, speed, total, bars, notes, cellular):
        self.bars = bars
        self.total = total
        self.bar, extra = divmod(total, len(bars))
        if extra or not self.bar:
            raise ValueError("Invalid bar length")
        self.rate = PPQ * bpm * speed
        self.frames = ceil(total * FPS * 6000 / self.rate) + FPS
        self.cellular = cellular
        self.pages = [[] for _ in range(ceil(len(bars) / 4))]
        self.grid = [set() for _ in bars]
        pitches = [n[2] for n in notes] or [60]
        low, high = min(pitches), max(pitches)
        scale = 218 / max(24, high - low)
        span = 4 * self.bar
        for start, duration, pitch, voice in notes:
            if not 0 <= start < total:
                continue
            index, offset = divmod(start, self.bar)
            if not cellular or (voice == 0 and index < len(bars)-1):
                self.grid[index].add(offset * 16 // self.bar)
            end = min(total, start + duration)
            for page in range(start // span, (end - 1) // span + 1):
                x = 60 + max(0, start-page*span) * 960 / span
                stop = 60 + min(span, end-page*span) * 960 / span
                y = 853 - (pitch - (low+high)/2) * scale
                self.pages[page].append((start, end, x, y, max(3, stop-x), COLORS[voice % 8]))
        name, sep, tonic = title.partition(' · ')
        if not sep:
            name, sep, tonic = title.rpartition(' in ')
            if not sep:
                name, tonic = title, ''
        meta = '   /   '.join(filter(None, (instrument, tonic, f'{bpm*speed/100:g} BPM')))
        self.heading = [rect(62+i*8, 68-h//2, 5, h, GOLD, 2)
                        for i, h in enumerate((13, 27, 39, 23, 11))]
        self.heading += [text(117, 68, 'P A R T I T A', 24, MINT, 1),
                         text(1020, 68, f'SEED   {seed}', 23, MUTED, right=True),
                         text(56, 146, name, 84, WHITE, 2), text(62, 234, meta, 30, MUTED),
                         rect(60, 282, 960, 2, '38605a', 0)]
        self.previous = None

    def layer(self, b):
        ops = self.heading.copy()
        label, detail = 'Attack grid', self.bars[b]
        if self.cellular:
            label, _, detail = detail.partition(' · ')
        ops += [text(60, 331, label, 32, WHITE, 1, 220),
                text(1020, 331, detail, 29, GOLD, 0, 718, True)]
        active = not self.cellular or b != len(self.bars)-1
        for j in range(8):
            row = b//8*8+j
            selected = row == b and active
            if selected:
                for x in (44, 1030):
                    ops.append(rect(x, 377+j*39, 6, 31, GOLD, 3))
            for i in range(16):
                live = row < len(self.grid) and i in self.grid[row]
                color = (GOLD if live else '47665c') if selected else ('427e72' if live else '193b39')
                ops.append(rect(64+i*60, 377+j*39, 52, 31, color, 6))
        for i in range(17):
            ops.append(rect(60+i*60, 733, 2, 241, '183634' if i%4 else '375754', 0))
        for i in range(4):
            ops.append(rect(60, 760+i*67, 960, 1, '23423f', 0))
        for _, _, x, y, w, color in self.pages[b//4]:
            ops.append(rect(x, y-5, w, 11, color, 5))
        count = len(self.bars)
        ops.append(text(60, 1021, f'Bar  {b+1:02} / {count}', 26, WHITE, 1, 204))
        for i in range(min(count, 64)):
            step = 735/min(count, 64)
            ops.append(rect(285+i*step, 1017, step-4, 8, '34524e', 3))
        return ops

    def frame(self, f):
        tick = min(self.total, f*self.rate/(FPS*6000))
        b = min(len(self.bars)-1, int(tick//self.bar))
        background = self.layer(b) if b != self.previous else None
        self.previous = b
        ops = []
        if tick < self.total and not (self.cellular and b == len(self.bars)-1):
            i = int((tick-b*self.bar)*16/self.bar)
            for j in range(8):
                color = '38afffe1' if j != b%8 else (WHITE if i in self.grid[b] else '89b6ad')
                ops.append(rect(64+i*60, 377+j*39, 52, 31, color, 6))
        x = 60 + (tick/self.bar - 4*(b//4))*240
        for r in (4, 12, 20):
            ops.append(rect(x-r, 733, 2*r, 241, '0ce0ffef'))
        ops += [rect(x-1, 731, 3, 244, WHITE), rect(x-6, 721, 13, 13, WHITE, 6)]
        for start, end, x, y, w, color in self.pages[b//4]:
            if start <= tick < end:
                for k in (13, 8, 4):
                    ops.append(rect(x-k, y-5-k, w+2*k, 11+2*k, '25'+color, k+5))
                ops.append(rect(x, y-5, w, 11, WHITE, 5))
        ops.append(rect(285, 1017, max(2, 731*tick/self.total), 8, MINT, 3))
        return background, ops

    def commands(self, f):
        return json.dumps(self.frame(f), separators=(',', ':'))


def phone(snapshot, bpm, settings):
    from .sound import Sound
    data = json.loads(snapshot)
    mode, seed = data['request'][:2]
    return Movie(data['title'], seed, INSTRUMENTS[data['inst']], bpm,
                 Sound.decode(settings).speed, data['total'], data['bars'], data['notes'], mode == 7)


def level(path, stop):
    """Apply up to 14 dB of gain to a temporary PCM WAV, keeping stereo balance."""
    from array import array
    # Both platforms write the same little-endian 16-bit stereo wave header.
    with open(path, 'r+b') as wav:
        wav.seek(44)
        peak = 0
        while chunk := wav.read(262144):
            if stop():
                raise InterruptedError
            values = array('h', chunk)
            peak = max(peak, max(values), -min(values))
        if peak == 0:
            return
        gain = min(10**0.7, 24576/peak)
        table = array('h', (max(-32768, min(32767, round(i*gain)))
                            for i in range(-32768, 32768)))
        wav.seek(44)
        while chunk := wav.read(262144):
            if stop():
                raise InterruptedError
            scaled = array('h', (table[x+32768] for x in array('h', chunk)))
            wav.seek(-len(chunk), 1)
            wav.write(scaled)


def phone_level(path, cancel):
    level(path, cancel.get)

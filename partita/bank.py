"""Small SoundFont 2 writer and original, looped instrument spectra.

One preset per General MIDI program, with independently pitched key zones.
No external samples or instrument files are needed for the built-in bank.
"""

from dataclasses import dataclass
from functools import lru_cache
import math
from struct import pack


@dataclass
class Zone:
    key: int
    rate: int
    samples: bytes
    loop: tuple
    attack: float
    release: float
    decay: float = 0
    correction: int = 0


def chunk(tag, data):
    return tag + pack("<I", len(data)) + data + bytes(len(data) % 2)


def group(tag, *items):
    return chunk(b"LIST", tag + b"".join(items))


def timecents(seconds):
    return round(1200 * math.log2(max(0.001, seconds)))


def build(programs, title):
    tables = {
        k: bytearray() for k in ("phdr", "pbag", "pgen", "inst", "ibag", "igen", "shdr")
    }

    def put(table, fmt, *fields):
        tables[table].extend(pack("<" + fmt, *fields))

    samples = bytearray()
    slot = 0
    for index, (patch, (name, zones)) in enumerate(sorted(programs.items())):
        label = name.encode("ascii")[:19]
        put("phdr", "20sHHHIII", label, patch, 0, index, 0, 0, 0)
        put("pbag", "HH", index, 0)
        put("pgen", "HH", 41, index)
        put("inst", "20sH", label, slot)
        keys = sorted({z.key for z in zones})
        ranges = {}
        low = 0
        for i, k in enumerate(keys):
            high = 127 if i + 1 == len(keys) else (k + keys[i + 1]) // 2
            ranges[k] = low + 256 * high
            low = high + 1
        for z in zones:
            put("ibag", "HH", len(tables["igen"]) // 4, 0)

            def gen(op, value):
                put("igen", "HH", op, value & 65535)

            gen(43, ranges[z.key])
            gen(34, timecents(z.attack))
            if z.decay:
                gen(36, timecents(z.decay))
                gen(37, 1000)
            gen(38, timecents(z.release))
            gen(54, 1 if z.loop else 0)
            gen(53, slot)
            offset = len(samples) // 2
            length = len(z.samples) // 2
            a, b = z.loop or (8, length - 8)
            put(
                "shdr",
                "20sIIIIIBbHH",
                label,
                offset,
                offset + length,
                offset + a,
                offset + b,
                z.rate,
                z.key,
                z.correction,
                0,
                1,
            )
            samples.extend(z.samples)
            samples.extend(bytes(92))
            slot += 1
    count = len(programs)
    put("phdr", "20sHHHIII", b"EOP", 0, 0, count, 0, 0, 0)
    put("pbag", "HH", count, 0)
    put("pgen", "HH", 0, 0)
    put("inst", "20sH", b"EOI", slot)
    put("ibag", "HH", len(tables["igen"]) // 4, 0)
    put("igen", "HH", 0, 0)
    tables["shdr"].extend(b"EOS" + bytes(43))

    def section(tag):
        return chunk(tag.encode(), tables.get(tag, bytes(10)))

    info = group(
        b"INFO",
        chunk(b"ifil", pack("<HH", 2, 1)),
        chunk(b"isng", b"EMU8000\0"),
        chunk(b"INAM", title.encode("ascii") + b"\0" * (2 - len(title) % 2)),
    )
    pdta = group(
        b"pdta",
        *(section(t) for t in "phdr pbag pmod pgen inst ibag imod igen shdr".split()),
    )
    return chunk(
        b"RIFF", b"sfbk" + info + group(b"sdta", chunk(b"smpl", samples)) + pdta
    )


# First partial, upper partials, then the envelope for each registration.
STOPS = {
    0: ("Piano", [1, 0.55, 0.28, 0.1, 0.09, 0.06, 0.04], 0.003, 0.42, 6),
    6: (
        "Harpsichord",
        [1, 0.68, 0.16, 0.39, 0.21, 0.07, 0.17, 0.15, 0.02, 0.09, 0.1, 0.05],
        0.001,
        0.2,
        3.7,
    ),
    19: ("Pipe organ", [1, 0.53, 0.18, 0.29, 0.05, 0.08, 0, 0.08], 0.026, 0.28, 0),
    40: ("Violin", [0.63, 1, 0.69, 0.49, 0.15, 0.25, 0.28, 0.08, 0.09], 0.038, 0.26, 0),
    41: ("Viola", [0.9, 1, 0.38, 0.55, 0.27, 0.22, 0.12, 0.06], 0.042, 0.31, 0),
    42: ("Cello", [1, 0.9, 0.48, 0.32, 0.07, 0.16, 0.14, 0.03], 0.044, 0.34, 0),
    43: ("Double bass", [1, 0.65, 0.33, 0.11, 0.2, 0.09], 0.055, 0.39, 0),
    48: ("Strings", [1, 0.65, 0.49, 0.19, 0.24, 0.08, 0.1], 0.07, 0.44, 0),
    52: ("Choir", [1, 0.18, 0.5, 0.09, 0.16, 0.03], 0.09, 0.58, 0),
    56: ("Trumpet", [1, 0.84, 0.59, 0.4, 0.31, 0.2, 0.14, 0.09], 0.021, 0.23, 0),
    68: ("Oboe", [0.4, 1, 0.85, 0.27, 0.2, 0.14, 0.06], 0.025, 0.2, 0),
    70: ("Bassoon", [0.68, 1, 0.52, 0.22, 0.37, 0.07], 0.037, 0.24, 0),
    71: ("Clarinet", [1, 0.08, 0.58, 0.05, 0.26, 0.04, 0.11], 0.029, 0.19, 0),
    73: ("Traverso", [1, 0.14, 0.08, 0.015], 0.045, 0.24, 0),
    74: ("Recorder", [1, 0.08, 0.16, 0.02, 0.025], 0.017, 0.15, 0),
    80: ("Synthesizer", [1, 0, 0.3, 0, 0.19, 0, 0.12], 0.01, 0.28, 0),
}


def stops():
    patches = {}
    for patch, (name, partials, attack, release, decay) in STOPS.items():
        zones = []
        for key in range(24, 109, 12):
            fundamental = 440 * 2 ** ((key - 69) / 12)
            # Integer sample periods keep the loop exact. Adjust the sample
            # rate to retain the intended fundamental in each octave.
            period = max(12, round(40000 / fundamental))
            rate = round(period * fundamental)
            amps = [
                (i, a) for i, a in enumerate(partials, 1) if i * fundamental < 14400
            ]
            cycle = [
                sum(
                    a * math.sin(2 * math.pi * i * j / period + i * i * 0.52)
                    for i, a in amps
                )
                for j in range(period)
            ]
            scale = 24000 / max(map(abs, cycle))
            pcm = pack("<" + "h" * period, *(round(v * scale) for v in cycle)) * 10
            zones.append(
                Zone(key, rate, pcm, (period, 9 * period), attack, release, decay)
            )
        patches[patch] = (name, zones)
    return patches


@lru_cache(maxsize=1)
def builtin():
    return build(stops(), "Partita chamber")

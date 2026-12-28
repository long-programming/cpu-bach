"""Build a local SoundFont from groups of mono, 16-bit AIFF instrument samples.

No synth or other third-party packages are needed for conversion. Original
AIFFs remain the authoritative source for tuning, ranges and loop markers.
"""

import math
import struct
from dataclasses import dataclass
from itertools import groupby
from struct import pack


@dataclass(frozen=True)
class Sample:
    name: str
    root: int
    low: int
    high: int
    rate: int
    loop_start: int
    loop_end: int
    pcm: bytes  # little-endian signed 16-bit


def read_sample(name, data):
    """Read sample metadata without assuming a particular chunk order."""
    tag, size, kind = struct.unpack_from(">4sI4s", data)
    if tag != b"FORM" or kind != b"AIFF" or size + 8 != len(data):
        raise ValueError(f"Bad AIFF header in {name}")
    chunks = {}
    pos = 12
    while pos < len(data):
        key, length = struct.unpack_from(">4sI", data, pos)
        pos += 8
        if pos + length > len(data):
            raise ValueError(f"Truncated chunk in {name}")
        chunks[key] = data[pos : pos + length]
        pos += length + length % 2
    channels, frames, bits, exp, mantissa = struct.unpack(">HIHHQ", chunks[b"COMM"])
    rate = math.ldexp(mantissa, exp - 16383 - 63)
    if (channels, bits) != (1, 16) or not 400 <= rate <= 50000:
        raise ValueError(f"Unsupported sample format in {name}")
    root, detune, low, high, _, _, gain, mode, start, end, *_ = struct.unpack(
        ">BbBBBBhHHHHHH", chunks[b"INST"]
    )
    if mode != 1 or gain or detune or high > 127 or low > high or root > 127:
        raise ValueError(f"Unsupported instrument settings in {name}")
    marks = chunks[b"MARK"]
    pos = 2
    locations = {}
    for _ in range(int.from_bytes(marks[:2], "big")):
        number, frame, length = struct.unpack_from(">HIB", marks, pos)
        locations[number] = frame
        pos += 6 + ((length + 2) & ~1)
    a, b = locations[start], locations[end]
    if not 0 <= a < b <= frames:
        raise ValueError(f"Invalid loop in {name}")
    sound = chunks[b"SSND"]
    offset = int.from_bytes(sound[:4], "big")
    pcm = sound[8 + offset :]
    if len(pcm) != 2 * frames:
        raise ValueError(f"Incorrect sample length in {name}")
    little = bytearray(len(pcm))
    little[::2], little[1::2] = pcm[1::2], pcm[::2]
    return Sample(name, root, low, high, round(rate), a, b, bytes(little))


def zones(samples):
    """Choose one recording per key and avoid silence outside the recorded range.

    Minimize distance to the declared range first, then to the recorded pitch.
    Ties retain the order in the source. This is a playback convention.
    """
    def closest(key):
        return min(
            range(len(samples)),
            key=lambda i: (
                max(samples[i].low - key, key - samples[i].high, 0),
                abs(samples[i].root - key),
            ),
        )

    for index, keys in groupby(range(128), closest):
        notes = list(keys)
        yield notes[0], notes[-1], index


def chunk(tag, payload):
    return tag + pack("<I", len(payload)) + payload + bytes(len(payload) % 2)


def soundfont(patches):
    """Encode (program number, label, samples) triples as a bank-zero SF2."""
    info = chunk(b"ifil", pack("<HH", 2, 1))
    info += chunk(b"isng", b"EMU8000\0") + chunk(b"INAM", b"Partita local\0")
    tables = {tag: bytearray() for tag in (b"phdr", b"pbag", b"pmod", b"pgen", b"inst",
                                           b"ibag", b"imod", b"igen", b"shdr")}
    wave = bytearray()
    used = set()
    sample_ids = {}
    for i, (program, label, samples) in enumerate(patches):
        if not samples or program in used or not 0 <= program <= 127:
            raise ValueError(f"Invalid or duplicate preset {program}")
        used.add(program)
        name = label.encode("ascii")[:19]
        tables[b"phdr"] += pack("<20sHHHIII", name, program, 0, i, 0, 0, 0)
        tables[b"pbag"] += pack("<HH", i, 0)
        tables[b"pgen"] += pack("<HH", 41, i)
        tables[b"inst"] += pack("<20sH", name, len(tables[b"ibag"]) // 4)
        for low, high, index in zones(samples):
            s = samples[index]
            if s not in sample_ids:
                sample_ids[s] = len(sample_ids)
                start = len(wave) // 2
                end = start + len(s.pcm) // 2
                wave.extend(s.pcm)
                wave.extend(bytes(46 * 2))
                tables[b"shdr"] += pack(
                    "<20sIIIIIBbHH", s.name.encode("ascii")[:19], start, end,
                    start+s.loop_start, start+s.loop_end, s.rate, s.root, 0, 0, 1,
                )
            tables[b"ibag"] += pack("<HH", len(tables[b"igen"]) // 4, 0)
            # Key range first, sample ID last. Repeat the sustain loop during a
            # short release too, as some recordings end exactly at the loop.
            tables[b"igen"] += pack("<HBB", 43, low, high)
            tables[b"igen"] += pack("<Hh", 38, -3100)
            tables[b"igen"] += pack("<HHHH", 54, 1, 53, sample_ids[s])
    n = len(used)
    tables[b"phdr"] += pack("<20sHHHIII", b"EOP", 0, 0, n, 0, 0, 0)
    tables[b"inst"] += pack("<20sH", b"EOI", len(tables[b"ibag"]) // 4)
    for prefix in (b"p", b"i"):
        gen = tables[prefix+b"gen"]
        tables[prefix+b"bag"] += pack("<HH", len(gen) // 4, 0)
        tables[prefix+b"mod"] += bytes(10)
        gen += bytes(4)
    tables[b"shdr"] += b"EOS" + bytes(43)
    pdta = b"".join(chunk(tag, data) for tag, data in tables.items())
    return chunk(b"RIFF", b"sfbk" + chunk(b"LIST", b"INFO" + info)
                 + chunk(b"LIST", b"sdta" + chunk(b"smpl", wave))
                 + chunk(b"LIST", b"pdta" + pdta))

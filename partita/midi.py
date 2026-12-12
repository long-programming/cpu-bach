"""Standard MIDI file, format 0. All voices use separate channels."""
from struct import pack
from .music import MODES, PPQ


def vlq(value):
    b = [value & 127]
    while value > 127:
        value >>= 7
        b.insert(0, 128 | (value & 127))
    return bytes(b)


def encode(score, bpm, program):
    n, d = (3, 4) if score.bar_ticks == 72 else MODES[score.mode][3]
    data = bytearray(b'\x00\xff\x51\x03' + round(60_000_000/bpm).to_bytes(3, 'big'))
    data += bytes([0, 255, 88, 4, n, d.bit_length()-1, 24, 8])
    for v in sorted({note.voice for note in score.notes}):
        data += bytes([0, 192+v, program[v%4]])
    last = 0
    for tick, on, v, note, velocity in score.messages():
        data += vlq(tick-last) + bytes([128+16*on+v, note, velocity])
        last = tick
    data += vlq(score.total-last) + b'\xff\x2f\x00'
    return pack('>4sIHHH4sI', b'MThd', 6, 0, 1, PPQ, b'MTrk', len(data)) + data

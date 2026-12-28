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


def events(data):
    """Read Partita's own format-0 messages, including pre-0.4 snapshots."""
    if data[:4] != b'MThd' or data[14:18]!=b'MTrk':
        raise ValueError("Invalid saved MIDI")
    pos=22
    def number():
        nonlocal pos
        value=0
        for _ in range(4):
            b=data[pos]
            pos+=1
            value=value*128+(b&127)
            if b<128:return value
        raise ValueError("Invalid MIDI length")
    tick=0
    while pos<len(data):
        tick+=number()
        op=data[pos]
        pos+=1
        if op==255:
            pos+=1
            length=number()
            pos+=length
        elif op>>4==12:
            pos+=1
        elif op>>4 in (8,9):
            yield tick,int(op>>4==9),op&15,data[pos],data[pos+1]
            pos+=2
        else:
            raise ValueError("Unsupported saved MIDI event")

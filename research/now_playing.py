"""Identify the playing and pending compositions in an Opera save state.

This read-only tool uses the US game's two records and needs no game files.
"""

import argparse
import hashlib
import struct
import zlib
from dataclasses import dataclass
from pathlib import Path

from partita.planner import key_name

LIMIT = 32 << 20
RZIP = b"#RZIPv\x01#"
STATE = b"RASTATE\x01"
ENTRY = "14189593117830094e9fe2f0551723441865159d56ce560adb88c42af078a14c"
TYPES = {
    2: "Vivace",
    3: "Concerto",
    4: "Chorale",
    5: "Allegro",
    6: "Prelude",
    7: "Fugue",
    8: "Dance suite",
    11: "Dance",
    12: "Chaconne",
    13: "Adagio",
    14: "Adagio",
    15: "Fantasia",
    18: "Sonata",
    20: "Sonatina",
    23: "Chorale prelude",
}


@dataclass(frozen=True)
class Piece:
    seed: int
    kind: int
    key: int
    group: int
    instrument: int
    dance: int
    display: int

    def __str__(self):
        name = TYPES.get(self.kind, f"Type {self.kind}")
        if self.kind == 11:
            name = {1: "Gigue", 2: "Allemande"}.get(self.dance, name)
        key = "automatic key" if self.key == -1 else key_name(self.key)
        return f"Seed {self.seed}   {name}   {key}   group {self.group}"


def unpack(data):
    """Accept raw states or a bounded series of independent zlib chunks."""
    if len(data) > LIMIT:
        raise ValueError("State too large")
    if not data.startswith(RZIP):
        return data
    if len(data) < 20:
        raise ValueError("Truncated RZIP header")
    block, total = struct.unpack_from("<IQ", data, 8)
    if not 0 < block <= LIMIT or not 0 < total <= LIMIT:
        raise ValueError("Unsupported RZIP size")
    out = bytearray()
    pos = 20
    while pos + 4 <= len(data):
        n = struct.unpack_from("<I", data, pos)[0]
        pos += 4
        if not n or pos + n > len(data) or len(out) >= total:
            raise ValueError("Invalid RZIP block")
        dec = zlib.decompressobj()
        size = min(block, total - len(out))
        chunk = dec.decompress(data[pos : pos + n], size + 1)
        if not dec.eof or dec.unused_data or len(chunk) != size:
            raise ValueError("Incomplete RZIP block")
        out.extend(chunk)
        pos += n
    if len(out) != total or pos != len(data):
        raise ValueError("Incomplete state")
    return out


def section(data, tag, alignment):
    pos = 0
    while pos + 8 <= len(data):
        label, n = struct.unpack_from("<4sI", data, pos)
        pos += 8
        if pos + n > len(data):
            raise ValueError("Truncated save state")
        if label == tag:
            return data[pos : pos + n]
        pos += (n + alignment - 1) // alignment * alignment
    raise ValueError(f"Missing {tag!r} section")


def inspect_ram(ram):
    """Read little-endian words from the US executable's workspace in Opera."""
    base = 0x80000
    entry = base + 0xF54C
    if len(ram) < base + 0x57318 or hashlib.sha256(ram[entry : entry + 32]).hexdigest() != ENTRY:
        raise ValueError("US C.P.U. Bach program not found in Opera RAM")

    def record(offset):
        part = Piece(*struct.unpack_from("<7i", ram, base + offset))
        if part.kind <= 0 or not 0 <= part.seed <= 65535:
            return None
        if part.key != -1 and (part.key & ~47 or part.key & 15 > 11):
            raise ValueError("Unexpected home key")
        return part

    cursor = struct.unpack_from("<i", ram, base + 0x57314)[0]
    playing = record(0x548AC) if cursor >= 0 else None
    pending = record(0x54890)
    return playing, pending


def memory(data):
    raw = memoryview(unpack(data))
    if raw[:8] == STATE:
        raw = section(raw[8:], b"MEM ", 8)
    if raw[:4] != b"3DO\0":
        raise ValueError("Expected a RetroArch or raw Opera save state")
    memory = section(raw, b"MEM2", 1)
    if len(memory) < 5:
        raise ValueError("Truncated memory header")
    return memory[5:]


def identify(data):
    return inspect_ram(memory(data))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("state", type=Path, help="RetroArch .state, .stateN or .state.auto file")
    args = cli.parse_args()
    try:
        with args.state.open("rb") as f:
            playing, pending = identify(f.read(LIMIT + 1))
    except (ValueError, OSError, zlib.error) as e:
        cli.error(str(e))
    print("Playing   ", playing or "No active piece")
    if pending and (
        not playing
        or (playing.seed, playing.kind, playing.key) != (pending.seed, pending.kind, pending.key)
    ):
        print("Composer  ", pending)


if __name__ == "__main__":
    main()

"""Decode concert preferences locally. The original data stays outside Git."""
import json
from pathlib import Path
import sys
from .check import executable
from partita.concert import BANK


def unpack(data):
    result = []
    for i in range(7):
        rows = []
        for j in range(17):
            offset = i*136 + j*8
            nibbles = [w for b in data[offset:offset+8] for w in (b & 15, b >> 4)]
            rows.append(nibbles[:12] if j else nibbles)
        result.append(rows)
    return result


if __name__ == '__main__':
    bank = unpack(executable(Path(sys.argv[1]), presets=True))
    BANK.parent.mkdir(exist_ok=True)
    BANK.write_text(json.dumps(bank))
    BANK.with_name('disc-path').write_text(str(Path(sys.argv[1]).resolve()))
    print('Imported seven local presets.')

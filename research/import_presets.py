"""Decode concert preferences locally. The original data stays outside Git."""
import json
from pathlib import Path
import sys
from .disc import executable, unpack
from partita.concert import BANK


if __name__ == '__main__':
    bank = unpack(executable(Path(sys.argv[1]), presets=True))
    BANK.parent.mkdir(exist_ok=True)
    BANK.write_text(json.dumps(bank))
    BANK.with_name('disc-path').write_text(str(Path(sys.argv[1]).resolve()))
    print('Imported seven local presets.')

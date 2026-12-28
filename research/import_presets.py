"""Import concert settings and the instrument bank from a verified local disc."""

import json
import sys
from pathlib import Path

from partita.concert import BANK

from .disc import resources, save_import, unpack


def import_disc(path, bank=BANK):
    _, presets, font = resources(path)
    weights = unpack(presets)
    save_import(
        bank.parent,
        {
            bank.name: json.dumps(weights).encode(),
            "disc-path": str(path.resolve()).encode(),
        },
        font,
    )
    return weights


if __name__ == "__main__":
    import_disc(Path(sys.argv[1]))
    print("Imported seven local presets and the C.P.U. Bach instrument bank.")

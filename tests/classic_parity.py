"""Check KDE's actual worker output against Android's bridge or captured app JSON."""

import argparse
import base64
import json
import os
import sys
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep

from PyQt6.QtWidgets import QApplication

from partita import concert, midi
from partita.__main__ import Window

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "android/src/main/python"))
import bridge


def verify(folder, library, captures):
    os.environ.update(
        XDG_CONFIG_HOME=folder, SDL_AUDIODRIVER="dummy", QT_QPA_PLATFORM="offscreen"
    )
    app = QApplication([])
    w = Window()
    assert w.native
    w.bank = concert.standard_bank()
    digest = sha256()
    try:
        selections = [(42, f, 1, 0, 0, -1) for f in range(16)]
        if not captures:
            selections.extend(
                [
                    (42, -1, -1, 0, 0, -1),
                    (17, -1, -1, 3, 2, 2),
                    (65535, 2, -1, 1, 0, -1),
                ]
            )
        for seed, form, inst, preset, index, previous in selections:
            request = [1, seed, form, inst, preset, 0, index, previous]
            if captures:
                d = json.loads((captures / f"device-{form}.json").read_text())
            else:
                d = json.loads(
                    bridge.render(folder, library, json.dumps(request), EventStop())
                )
            assert request == d["request"]
            w.assign(w.seed, seed)
            w.assign(w.forms, form + 1)
            w.assign(w.instrument, inst + 1)
            w.assign(w.preset, concert.MENU.index(preset))
            w.switch("arm")
            if index or previous != -1:
                w.index = index
                w.generate(tempo=True, previous=previous)
            until = monotonic() + 150
            while w.job:
                app.processEvents()
                sleep(0.005)
                if monotonic() > until:
                    raise TimeoutError(request)
            assert w.title.text() == d["title"], request
            assert (w.form, w.patch, w.bpm.value()) == (
                d["form"],
                d["inst"],
                d["bpm"],
            ), request
            assert w.score.total == d["total"] and w.score.decisions == d["bars"], (
                request
            )
            assert [
                [n.start, n.duration, n.pitch, n.voice] for n in w.score.notes
            ] == d["notes"], request
            audio = midi.encode(w.score, w.bpm.value(), w.programs)
            assert audio == base64.b64decode(d["midi"]), request
            digest.update(sha256(audio).digest())
        print(
            len(selections),
            "KDE and Android scores and MIDI files matched.",
            digest.hexdigest(),
        )
    finally:
        w.close()
        app.processEvents()


class EventStop:
    def get(self):
        return False


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--captures",
        type=Path,
        help="Folder of decompressed Android current.gz files named device-0.json to device-15.json",
    )
    cli.add_argument(
        "--library",
        type=Path,
        default=Path("android/build/native/x86_64/libclassic.so"),
    )
    args = cli.parse_args()
    with TemporaryDirectory() as folder:
        verify(folder, args.library.resolve(), args.captures)

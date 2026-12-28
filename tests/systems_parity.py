"""Exercise the KDE controls and compare Android bridge or captured debug-app scores."""

import argparse
import base64
import json
import os
import sys
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from PyQt6.QtWidgets import QApplication

from partita import midi, music
from partita.__main__ import Window

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "android/src/main/python"))
import bridge


class Stop:
    def get(self):
        return False


def requests():
    # Include both ends of the seed range and every instrument, including Auto.
    for seed in [*range(126), 32768, 65535]:
        for key in music.SYSTEMS:
            yield [
                bridge.MODES.index(key),
                seed,
                2,
                seed % 13 - 1,
                0,
                0 if seed % 2 else 36 + seed % 165,
                0,
                -1,
            ]


def mobile_scores(captures, folder):
    if captures and captures.is_file():
        with ZipFile(captures) as archive:
            for entry, req in zip(archive.namelist(), requests(), strict=True):
                score = json.loads(archive.read(entry))
                assert score["request"] == req, entry
                yield score
        return
    if captures:
        for path in sorted(captures.glob("*.json")):
            yield json.loads(path.read_text())
        return
    for req in requests():
        yield json.loads(bridge.render(folder, "", json.dumps(req), Stop()))


def verify(folder, captures):
    os.environ.update(
        XDG_CONFIG_HOME=folder, SDL_AUDIODRIVER="dummy", QT_QPA_PLATFORM="offscreen"
    )
    app = QApplication([])
    w = Window()
    w.show()
    menu = json.loads(bridge.catalogue())
    assert bridge.MODES[:6] == ("studio", "arm", "einfall", "minuet", "trio", "waltz")
    assert [ids for name, ids in menu["groups"]] == [
        [1, 0],
        [2, 3, 4, 5],
        [6, 7, 8, 9],
        [13, 14, 15, 16],
        [10, 11, 12],
    ]
    digests = {key: sha256() for key in music.SYSTEMS}
    counts = dict.fromkeys(music.SYSTEMS, 0)
    try:
        for d in mobile_scores(captures, folder):
            idx, seed, _form, inst, _preset, tempo, _, _ = d["request"]
            key = bridge.MODES[idx]
            assert menu["modes"][idx] == w.nav[key].text()
            assert menu["descriptions"][idx] == music.MODES[key][5]
            w.families[w.family_of[key]][0].click()
            assert sum(group.isVisible() for _, group in w.families.values()) == 1
            assert w.nav[key].isVisible()
            w.assign(w.seed, seed)
            w.assign(w.instrument, inst + 1)
            w.nav[key].click()
            if tempo:
                w.bpm.setValue(tempo)
            s = w.score
            assert (w.mode, s.mode, s.seed) == (key, key, seed)
            assert (w.title.text(), w.bpm.value(), w.patch) == (
                d["title"],
                d["bpm"],
                d["inst"],
            )
            assert s.decisions == d["bars"] and s.total == d["total"]
            assert [[n.start, n.duration, n.pitch, n.voice] for n in s.notes] == d[
                "notes"
            ]
            data = midi.encode(s, w.bpm.value(), w.programs)
            assert data == base64.b64decode(d["midi"]), (key, seed)
            digests[key].update(sha256(data).digest())
            counts[key] += 1
        assert min(counts.values()) > 0
        for key in counts:
            print(key, counts[key], digests[key].hexdigest())
        print(sum(counts.values()), "scores and MIDI files matched")
    finally:
        w.close()
        app.processEvents()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--captures",
        type=Path,
        help="SystemCheck ZIP or a directory of decompressed current.gz JSON files",
    )
    args = cli.parse_args()
    with TemporaryDirectory() as folder:
        verify(folder, args.captures)

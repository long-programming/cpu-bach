"""Compare the mobile interpreter to the desktop worker on x86_64 Linux.

Run from the repository root after android/build-native and the desktop disc
setup. Uses no Android device. The private image is never written to the tree.
"""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Event

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE / 'src/main/python')]
from research.original import DISC, executable, produce
from phonearm import generate
from bridge import render, import_disc

LIB = str(HERE / 'build/native/x86_64/libpartita.so')


class Stop:
    def __init__(self):
        self.get = Event().is_set


def main():
    path = Path(DISC.read_text().strip())
    data = executable(path)

    def check(case):
        seed, form, home = case
        phone = generate(data, seed, form, home, LIB)
        if phone != produce(data, seed, form, home):
            raise AssertionError(case)
        print('Matched', case, len(phone['score']['notes']), 'notes', flush=True)

    cases = [(42, form, None) for form in range(16)] + [(63, 2, 34), (0, 10, 7)]
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(check, cases))
    with TemporaryDirectory() as private:
        import_disc(private, path)
        for mode in range(6):
            for form in (-1, 2):
                request = [mode, 42, form, 1, 0, 0, 0, -1]
                doc = json.loads(render(private, LIB, json.dumps(request), Stop()))
                assert doc['midi'].startswith('TVRo') and doc['notes'] and doc['ms'] > 0
                if mode == 1 and form == 2:
                    from base64 import b64decode
                    assert b64decode(doc['midi']) == (HERE.parent/'examples/Fugue-42.mid').read_bytes()
    try:
        generate(data, 42, 2, None, LIB, lambda: True)
    except InterruptedError:
        print('Cancellation, six composers and published MIDI passed.')
    else:
        raise AssertionError('Expected cancellation')


if __name__ == '__main__':
    main()

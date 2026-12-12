"""End-to-end regression tests of the local worker. Run with the imported disc."""
from pathlib import Path

from partita.concert import FORMS
from .original import DISC, executable, produce

# Counts are attacks inside the playback window, in visible form order.
EXPECTED = (1450,372,1078,1208,609,592,1098,628,1019,1211,182,660,803,1349,932,1364)


def main():
    data = executable(Path(DISC.read_text().strip()))
    for index, expected in enumerate(EXPECTED):
        doc = produce(data,42,index)
        score = doc['score']
        n = len(score['notes'])
        if n != expected:
            raise AssertionError((FORMS[index],n,expected))
        if index in (0,2) and doc['trace'][-1]['grid_sha256'] != (
                'ab09b7023d65ddceb79d0a8f904a778447c24b622b030320aaa9cfb6c64e3da0'):
            raise AssertionError('Fugue grid changed')
        print(f'{index:2}  {FORMS[index]:18} {n:4} attacks', flush=True)


if __name__ == '__main__':
    main()

"""Import the pinned transcriptions listed in research/sources.md, using no shell code."""
import ast
import json
from pathlib import Path
import re
import shlex
import sys
import xml.etree.ElementTree as ET
import zipfile

OUT = Path(__file__).resolve().parents[1] / 'partita/data'
CHROMATIC = dict(zip('CDEFGAB', [0, 2, 4, 5, 7, 9, 11]))


def abc(text, key):
    # Only the monophonic ABC subset used by these two transcriptions.
    clean = re.sub(r'!.*?!|\{.*?\}|\s|\)|\((?!3)|\.', '', text)
    bar = []
    elapsed = triple = 0
    accidentals = {}
    while clean:
        m = re.match(r"(\(3)?([_=^]?)([a-gA-Gz])([,']*)(\d*)(/?)(\d*)", clean)
        if not m:
            raise ValueError(clean)
        triplet, acc, name, octave, num, slash, den = m.groups()
        clean = clean[m.end():]
        if triplet:
            triple = 3
        duration = (16 if triple else 24) * int(num or 1) // int(den or (2 if slash else 1))
        triple = max(triple-1, 0)
        if name != 'z':
            letter = name.upper()
            if acc:
                accidentals[name, octave] = {'_': -1, '^': 1, '=': 0}[acc]
            default = int(key == 'D' and letter in 'FC') - int(key == 'F' and letter == 'B')
            pitch = 60 + CHROMATIC[letter] + 12 * (name.islower() + octave.count("'") - octave.count(','))
            bar.append([elapsed, duration, pitch + accidentals.get((name, octave), default)])
        elapsed += duration
    if elapsed != (96 if key == 'C' else 72):
        raise ValueError((text, elapsed))
    return bar


def tables(source, name, key, index=0):
    contents = next(source.glob('mdg?2mid+svg.sh')).read_text()
    table = [list(map(int, row.split())) for row in re.findall(r'measNR=\(([^)]+)\)', contents)]
    if key != 'C':
        table = table[6*index:6*index+6]
    bars = []
    for hand in 'GF':
        expr = '^notes' + hand + ('T' if index else '') + r'=\((.*)\)$'
        parts = shlex.split(re.search(expr, contents, re.M)[1])
        bars.append([[abc(part, key) for part in fragment.split('&')] for fragment in parts])
    records = [a+b for a,b in zip(*bars, strict=True)]
    save(name, table, records)


def mozart(source):
    nb = json.loads(next(source.glob('*.ipynb')).read_text())
    code = next(''.join(c['source']) for c in nb['cells'] if 'number_table = np.array' in ''.join(c['source']))
    table = ast.literal_eval(code.split('np.array(')[1].split(')')[0])
    with zipfile.ZipFile(next(source.glob('*.mxl'))) as z:
        tree = ET.fromstring(z.read(z.namelist()[1]))
    records = []
    for measure in tree.findall('./part/measure'):
        t = prev = 0
        bar = [[], []]
        for e in measure:
            if e.tag not in ('backup', 'forward', 'note'):
                continue
            dur = int(e.findtext('duration')) * 6
            if e.tag == 'backup':
                t -= dur
            elif e.tag == 'forward':
                t += dur
            else:
                if e.find('chord') is not None:
                    t = prev
                prev = t
                p = e.find('pitch')
                if p is not None:
                    pitch = 12 * (int(p.findtext('octave'))+1) + CHROMATIC[p.findtext('step')]
                    bar[int(e.findtext('staff'))-1].append([t, dur, pitch+int(p.findtext('alter','0'))])
                t += dur
        assert t == 36
        records.append(bar)
    assert len(records) == 187
    save('waltz', table, records)


def save(name, table, records):
    print(name, len(table), len(records))
    (OUT / (name+'.json')).write_text(json.dumps(dict(table=table, bars=records), separators=(',', ':'))+'\n')


if __name__ == '__main__':
    bach, kirn, moz = map(Path, sys.argv[1:])
    tables(bach, 'einfall', 'C')
    tables(kirn, 'minuet', 'D')
    tables(kirn, 'trio', 'F', 1)
    mozart(moz)

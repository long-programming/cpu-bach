"""Phone interface. Only the app's private directory holds imported data."""
import base64
import json
import os
from pathlib import Path
import zipfile

from partita import classic, concert, midi, music
from research.disc import executable, unpack
from phonearm import generate

# Stable IDs stored by Selection. Grouping and display order are independent.
MODES = ('studio', 'arm', 'einfall', 'minuet', 'trio', 'waltz',
         'markov', 'cellular', 'euclidean', 'fractal', 'stochastic', 'tintinnabuli', 'serial',
         'canon', 'counterpoint', 'fugue')


def catalogue():
    keys = ('fugato', *MODES[1:])
    groups = [(name, [keys.index(mode) for mode in modes]) for name, modes in music.GROUPS]
    return json.dumps(dict(modes=[music.LABELS[m] for m in keys], groups=groups,
                           descriptions=[music.SYSTEMS[m][5] if m in music.SYSTEMS else '' for m in keys],
                           forms=concert.FORMS, instruments=concert.INSTRUMENTS,
                           presets=concert.PRESETS))


def import_disc(root, source, presets_only=False):
    path = Path(source)
    # Only read the two individually SHA-256 checked resources from a bounded
    # image. Never unpack arbitrary archive paths into the filesystem.
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            member, = [m for m in z.infolist() if m.filename.lower().endswith('.bin')]
            if member.file_size > 320 * 1024**2:
                raise ValueError('Unexpected disc size')
    image = b"" if presets_only else executable(path)
    presets = executable(path, presets=True)
    target = Path(root) / 'music.dat'
    temp = target.with_suffix('.tmp')
    temp.write_bytes(image + presets)
    os.replace(temp, target)


def score_for(mode, seed, form, home, root, library, cancel):
    if mode == 'studio':
        return concert.arrange(seed, form)
    if mode != 'arm':
        return music.compose(mode, seed)
    if Path(library).name == 'libclassic.so':
        data = classic.generate(seed, form, home, library, cancel)['score']
    else:
        image = (Path(root) / 'music.dat').read_bytes()[:-1088]
        data = generate(image, seed, form, home, library, cancel)['score']
    data['notes'] = [music.Note(**n) for n in data['notes']]
    return music.Score(**data)


def render(root, library, request, stop):
    mode_id, seed, form, inst, preset, bpm, index, previous = json.loads(request)
    mode = MODES[mode_id]
    home = None
    if mode_id < 2:
        bank = concert.standard_bank()
        imported = Path(root) / 'music.dat'
        if mode == 'arm' and imported.is_file():
            # Old imports contain an executable before the preset block.
            with imported.open('rb') as f:
                f.seek(-1088, os.SEEK_END)
                bank = unpack(f.read(1088))
        weighted = form < 0
        form, patch, tonic = concert.concert_choice(
            seed, bank[preset], previous, None if weighted else form, index)
        if weighted and mode == 'arm':
            home = tonic
        if inst < 0:
            inst = patch
        name = concert.FORMS[form]
        bpm = bpm or concert.TEMPOS[form]
    else:
        name = music.MODES[mode][0]
        bpm = bpm or music.MODES[mode][4]
        form = 2
        if inst < 0:
            inst = 1
    score = score_for(mode, seed, form, home, root, library, stop.get)
    if score.original_bpm and not json.loads(request)[5]:
        bpm=score.original_bpm
    audio = midi.encode(score, bpm, concert.programs(inst, form))
    return json.dumps(dict(request=json.loads(request), form=form, inst=inst, bpm=bpm, original_bpm=score.original_bpm,
                           title=music.title(name, score), bars=score.decisions,
                           total=score.total, ms=round(score.total*60000/(music.PPQ*bpm)),
                           notes=[[n.start,n.duration,n.pitch,n.voice] for n in score.notes],
                           midi=base64.b64encode(audio).decode('ascii')), separators=(',', ':'))


def performance(cache, value, preferences, path, kind, stop):
    """Render on a worker, also accepting existing 0.3 history snapshots."""
    from partita import sound
    data = json.loads(value)
    cfg = sound.Sound.decode(preferences)
    programs = concert.programs(data['inst'], data['form'])
    bpm = data['bpm']
    if data.get('original_bpm') and not data['request'][5]:
        bpm = data['original_bpm'] if cfg.original else concert.TEMPOS[data['form']]
    events = midi.events(base64.b64decode(data['midi']))
    chunks = sound.blocks(events, data['total'], bpm, programs, cfg, cache, stop.get,
                          tail=kind != 'PLAY')
    sound.encode(path, 'WAV' if kind == 'PLAY' else kind, chunks)
    return bpm


def validate_font(path):
    from partita.sound import validate
    validate(path)

"""Shared FluidSynth renderer. All times come from Partita's integer-tick score."""

import ctypes as c
import json
import os
import tempfile
import wave
from dataclasses import asdict, dataclass
from math import log2
from pathlib import Path

from .bank import builtin
from .music import PPQ

RATE = 44100
FRAME = 4
ROOMS = ("Dry", "Chamber", "Concert hall", "Cathedral")
TUNINGS = ("Equal temperament", "Werckmeister III", "Quarter-comma meantone")
# Room size, high frequency damping and stereo width.
ROOM = ((0.0, 0.0, 0.0), (0.28, 0.56, 0.54), (0.62, 0.42, 0.76), (0.89, 0.24, 0.96))
ANDROID = hasattr(__import__("sys"), "getandroidapilevel")


# Chaquopy extracts the partita package to app-private storage. Desktop
# installations read original recordings only from the private local folder.
PACKAGE = Path(__file__).resolve().parent
FONTS = PACKAGE / "fonts"
PRIVATE = FONTS if ANDROID else PACKAGE.parent / "local/instruments"
ORIGINAL = "bank:3do"
CHAMBER = "bank:chamber"
BANKS = {
    ORIGINAL: ("C.P.U. Bach · Original", PRIVATE / "Partita.sf2"),
    CHAMBER: ("Partita Chamber", FONTS / "Partita-Chamber.sf2"),
}


def bank_choices(root=None):
    """Stable preference keys shared by KDE and Android, independent of paths."""
    choices = [("", "Partita · built-in")]
    for key, (name, _) in BANKS.items():
        if font_path(key, root):
            choices.append((key, name))
    return choices


def font_path(font, root=None):
    """Resolve a packaged key or a legacy/custom path, tolerating an absent bank."""
    if not font:
        return None
    if font == ORIGINAL and root is not None:
        imported = Path(root) / "instruments/Partita.sf2"
        if imported.is_file():
            return imported
    path = BANKS[font][1] if font in BANKS else Path(font)
    return path if path.is_file() else None


def bank_programs(font, programs):
    """Map Partita's GM ensembles to the original bank's multi-sampled patches.

    This affects the synth only. Scores, exported MIDI and custom banks keep GM
    numbers. The 3DO bank uses section recordings for the lower strings and
    the woodwind ensemble.
    """
    if font == ORIGINAL:
        if tuple(programs) == (40, 41, 42, 43):
            return (49,) * 4  # strings
        if tuple(programs) == (73, 68, 71, 70):
            return (71,) * 4  # woodwinds
        return tuple(49 if p in (41, 42, 43) else p for p in programs)
    return programs


@dataclass(frozen=True)
class Sound:
    font: str = ""
    speed: int = 100
    original: bool = True
    room: int = 1
    wet: int = 28
    tuning: int = 0
    hz: int = 440
    levels: tuple = (100, 100, 100, 100)
    pan: tuple = (-18, 14, -8, 10)

    def __post_init__(self):
        if not (
            50 <= self.speed <= 125
            and 0 <= self.room < 4
            and 0 <= self.tuning < 3
            and 380 <= self.hz <= 480
            and 0 <= self.wet <= 100
            and len(self.levels) == len(self.pan) == 4
            and all(0 <= v <= 100 for v in self.levels)
            and all(-100 <= v <= 100 for v in self.pan)
        ):
            raise ValueError("Invalid sound settings")

    def encode(self):
        return json.dumps(asdict(self), separators=(",", ":"))

    @classmethod
    def decode(cls, settings):
        args = json.loads(settings or "{}")
        for name in ("levels", "pan"):
            if name in args:
                args[name] = tuple(args[name])
        return cls(**args)


def cents(tuning, hz):
    """Absolute pitch in cents above MIDI 0, anchored at the chosen A4."""
    pure = 1200 * log2(1.5)
    relative = [0.0] * 12
    # Traverse Eb, Bb, F, C, G, D, A, E, B, F#, C#, G#. Meantone's wolf
    # is the closing G# to Eb. Werckmeister tempers four fifths.
    for i in range(11):
        pc = (3 + 7 * i) % 12
        if tuning == 1:
            fifth = pure - (12 * pure - 8400) / 4 if pc in (0, 7, 2, 11) else pure
        elif tuning == 2:
            fifth = pure - 300 * log2(81 / 80)
        else:
            fifth = 700
        relative[(pc + 7) % 12] = relative[pc] + fifth - 700
    anchor = 1200 * log2(hz / 440) - relative[9]
    return [100 * k + relative[k % 12] + anchor for k in range(128)]


def bind(lib, name, result, *params):
    f = getattr(lib, name)
    f.argtypes = params
    f.restype = result
    return f


def bank_file(folder):
    path = Path(folder) / "partita-04.sf2"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=folder, delete=False) as f:
            f.write(builtin())
        os.replace(f.name, path)
    return path


P, I, S, D = c.c_void_p, c.c_int, c.c_char_p, c.c_double


def library(name, linux_version):
    return c.CDLL("lib" + name + ".so" + ("" if ANDROID else "." + linux_version))


def validate(path):
    """Exercise the actual loader before switching banks."""
    lib = library("fluidsynth", "3")
    settings = bind(lib, "new_fluid_settings", P)()
    synth = None
    try:
        synth = bind(lib, "new_fluid_synth", P, P)(settings)
        if (
            not synth
            or bind(lib, "fluid_synth_sfload", I, P, S, I)(synth, os.fsencode(path), 0)
            < 0
        ):
            raise ValueError(
                "Unable to load this SoundFont. Choose an uncompressed SF2 bank."
            )
    finally:
        if synth:
            bind(lib, "delete_fluid_synth", None, P)(synth)
        bind(lib, "delete_fluid_settings", None, P)(settings)


def blocks(
    events,
    total,
    bpm,
    programs,
    sound,
    folder,
    stop=lambda: False,
    tail=True,
    root=None,
):
    lib = library("fluidsynth", "3")
    settings = bind(lib, "new_fluid_settings", P)()
    synth = None
    try:
        number = bind(lib, "fluid_settings_setnum", I, P, S, D)
        integer = bind(lib, "fluid_settings_setint", I, P, S, I)
        number(settings, b"synth.sample-rate", RATE)
        number(settings, b"synth.gain", 0.52)
        integer(settings, b"synth.chorus.active", 0)
        integer(settings, b"synth.polyphony", 128)
        integer(settings, b"synth.reverb.active", int(bool(sound.room and sound.wet)))
        synth = bind(lib, "new_fluid_synth", P, P)(settings)
        if not synth:
            raise RuntimeError("Could not start FluidSynth")

        def fn(name, *types):
            return bind(lib, "fluid_synth_" + name, I, P, *types)

        load = fn("sfload", S, I)
        files = [bank_file(folder)]
        selected = font_path(sound.font, root)
        if selected:
            files.append(selected)
            programs = bank_programs(sound.font, programs)
        for file in files:
            if load(synth, os.fsencode(file), 0) < 0:
                raise RuntimeError(f"Cannot load SoundFont {file}")
        if sound.room and sound.wet:
            for key, value in zip(
                ("roomsize", "damp", "width", "level"),
                (*ROOM[sound.room], sound.wet * 0.009),
            ):
                if fn("set_reverb_group_" + key, I, D)(synth, -1, value):
                    raise RuntimeError("Unable to configure reverb")
        pitch = (D * 128)(*cents(sound.tuning, sound.hz))
        if fn("activate_key_tuning", I, I, S, P, I)(synth, 0, 0, b"Partita", pitch, 0):
            raise RuntimeError("Unable to set temperament")
        cc = fn("cc", I, I, I)
        for channel, program in enumerate(programs * 2):
            if fn("program_change", I, I)(synth, channel, program):
                raise RuntimeError("Unavailable instrument")
            if fn("activate_tuning", I, I, I, I)(synth, channel, 0, 0, 0):
                raise RuntimeError("Unable to activate temperament")
            cc(synth, channel, 7, sound.levels[channel % 4])
            cc(synth, channel, 10, round(63.5 + sound.pan[channel % 4] * 0.635))
            cc(synth, channel, 91, 90 if sound.room else 0)
        on = fn("noteon", I, I, I)
        off = fn("noteoff", I, I)
        write = fn("write_s16", I, P, I, I, P, I, I)
        buf = c.create_string_buffer(16384 * FRAME)
        pos = 0
        for tick, active, voice, note, velocity in [*events, (total, -1, 0, 0, 0)]:
            target = round(tick * RATE * 6000 / (PPQ * bpm * sound.speed)) + (
                RATE if active == -1 and tail else 0
            )
            while target > pos:
                if stop():
                    raise InterruptedError
                count = min(16384, target - pos)
                if write(synth, count, buf, 0, 2, buf, 1, 2):
                    raise RuntimeError("Synthesis failed")
                yield buf[: count * FRAME]
                pos += count
            if active == -1:
                break
            if sound.levels[voice % 4]:
                if active:
                    on(synth, voice, note, velocity)
                else:
                    off(synth, voice, note)
    finally:
        if synth:
            bind(lib, "delete_fluid_synth", None, P)(synth)
        bind(lib, "delete_fluid_settings", None, P)(settings)


def encode(path, kind, chunks):
    if kind == "WAV":
        with wave.open(str(path), "wb") as out:
            out.setparams((2, 2, RATE, 0, "NONE", ""))
            for pcm in chunks:
                out.writeframesraw(pcm)
    elif kind == "FLAC":

        class Info(c.Structure):
            _fields_ = [("frames", c.c_int64)] + [
                (field, I)
                for field in ("rate", "channels", "format", "sections", "seekable")
            ]

        lib = library("sndfile", "1")
        info = Info(0, RATE, 2, 0x170002)
        file = bind(lib, "sf_open", P, S, I, P)(os.fsencode(path), 0x20, c.byref(info))
        if not file:
            raise OSError("Cannot open FLAC output")
        try:
            write = bind(lib, "sf_writef_short", c.c_int64, P, P, c.c_int64)
            for pcm in chunks:
                n = len(pcm) // FRAME
                if write(file, pcm, n) != n:
                    raise OSError("FLAC write failed")
        finally:
            if bind(lib, "sf_close", I, P)(file):
                raise OSError("FLAC close failed")
    elif kind == "MP3":
        lib = library("mp3lame", "0")
        encoder = bind(lib, "lame_init", P)()
        if not encoder:
            raise RuntimeError("Unable to start MP3 encoder")
        try:
            for key, value in [
                ("num_channels", 2),
                ("in_samplerate", RATE),
                ("brate", 192),
                ("bWriteVbrTag", 0),
            ]:
                if bind(lib, "lame_set_" + key, I, P, I)(encoder, value) < 0:
                    raise RuntimeError("MP3 setup failed")
            if bind(lib, "lame_init_params", I, P)(encoder) < 0:
                raise RuntimeError("MP3 setup failed")
            run = bind(lib, "lame_encode_buffer_interleaved", I, P, P, I, P, I)
            buf = c.create_string_buffer(32768)
            with open(path, "wb") as out:

                def emit(n):
                    if n < 0:
                        raise OSError("MP3 encoding failed")
                    out.write(buf[:n])

                for pcm in chunks:
                    for i in range(0, len(pcm), 16384 * FRAME):
                        part = pcm[i : i + 16384 * FRAME]
                        emit(run(encoder, part, len(part) // FRAME, buf, len(buf)))
                emit(bind(lib, "lame_encode_flush", I, P, P, I)(encoder, buf, len(buf)))
        finally:
            bind(lib, "lame_close", I, P)(encoder)
    else:
        raise ValueError("Unknown audio format")

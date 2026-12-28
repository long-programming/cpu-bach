"""Offline FluidSynth synthesis and SDL2 queued playback, no Python audio callback."""
import ctypes as c
import os
from pathlib import Path
import wave

from .music import PPQ

RATE = 32000
FRAME = 4  # stereo signed 16 bit
SOUNDFONT = '/usr/share/sounds/sf2/default-GM.sf2'


def bind(lib, name, result, *params):
    f = getattr(lib, name)
    f.argtypes = params
    f.restype = result
    return f


def render(score, bpm, program):
    font = Path(os.environ.get('PARTITA_SF2', SOUNDFONT))
    if not font.is_file():
        raise RuntimeError(f'No SoundFont at {font}. Set PARTITA_SF2 to a GM .sf2 file.')
    lib = c.CDLL('libfluidsynth.so.3')
    ptr, num, string = c.c_void_p, c.c_int, c.c_char_p
    settings = bind(lib, 'new_fluid_settings', ptr)()
    synth = None
    try:
        number = bind(lib, 'fluid_settings_setnum', num, ptr, string, c.c_double)
        setting = bind(lib, 'fluid_settings_setint', num, ptr, string, num)
        number(settings, b'synth.sample-rate', RATE)
        number(settings, b'synth.gain', 0.56)
        setting(settings, b'synth.chorus.active', 0)
        setting(settings, b'synth.polyphony', 48)
        synth = bind(lib, 'new_fluid_synth', ptr, ptr)(settings)
        load = bind(lib, 'fluid_synth_sfload', num, ptr, string, num)
        if not synth or load(synth, os.fsencode(font), 1) < 0:
            raise RuntimeError(f'Cannot load {font}')
        change = bind(lib, 'fluid_synth_program_change', num, ptr, num, num)
        on = bind(lib, 'fluid_synth_noteon', num, ptr, num, num, num)
        off = bind(lib, 'fluid_synth_noteoff', num, ptr, num, num)
        write = bind(lib, 'fluid_synth_write_s16', num, ptr, num, ptr, num, num, ptr, num, num)
        for v in {n.voice for n in score.notes}:
            change(synth, v, program[v%4])
        frames = RATE * 60 / (PPQ * bpm)
        total = round(score.total*frames) + RATE
        pcm = c.create_string_buffer(total*FRAME)
        pos = 0

        def advance(target):
            nonlocal pos
            if target > pos:
                p = c.byref(pcm, pos*FRAME)
                if write(synth, target-pos, p, 0, 2, p, 1, 2) != 0:
                    raise RuntimeError('Audio synthesis failed')
                pos = target

        for tick, active, v, pitch, velocity in score.messages():
            advance(round(tick*frames))
            if active:
                on(synth, v, pitch, velocity)
            else:
                off(synth, v, pitch)
        advance(total)
        return pcm.raw
    finally:
        if synth:
            bind(lib, 'delete_fluid_synth', None, ptr)(synth)
        bind(lib, 'delete_fluid_settings', None, ptr)(settings)


def save_wave(path, pcm):
    with wave.open(str(path), 'wb') as f:
        f.setparams((2, 2, RATE, 0, 'NONE', ''))
        f.writeframes(pcm)


class Spec(c.Structure):
    _fields_ = [('freq', c.c_int), ('format', c.c_uint16), ('channels', c.c_uint8),
                ('silence', c.c_uint8), ('samples', c.c_uint16), ('padding', c.c_uint16),
                ('size', c.c_uint32), ('callback', c.c_void_p), ('userdata', c.c_void_p)]


class Player:
    def __init__(self):
        lib = c.CDLL('libSDL2-2.0.so.0')
        uint = c.c_uint32
        self.error = bind(lib, 'SDL_GetError', c.c_char_p)
        self._close = bind(lib, 'SDL_CloseAudioDevice', None, uint)
        self._quit = bind(lib, 'SDL_QuitSubSystem', None, uint)
        self._pause = bind(lib, 'SDL_PauseAudioDevice', None, uint, c.c_int)
        self._clear = bind(lib, 'SDL_ClearQueuedAudio', None, uint)
        self._queue = bind(lib, 'SDL_QueueAudio', c.c_int, uint, c.c_char_p, uint)
        self._size = bind(lib, 'SDL_GetQueuedAudioSize', uint, uint)
        if bind(lib, 'SDL_InitSubSystem', c.c_int, uint)(16):
            raise RuntimeError(self.error().decode())
        spec = Spec(RATE, 0x8010, 2, 0, 1024)
        start = bind(lib, 'SDL_OpenAudioDevice', uint, c.c_char_p, c.c_int,
                     c.POINTER(Spec), c.c_void_p, c.c_int)
        self.device = start(None, 0, c.byref(spec), None, 0)
        if not self.device:
            error = self.error().decode()
            self._quit(16)
            raise RuntimeError(error)

    def play(self, pcm, seconds):
        self._pause(self.device, 1)
        self._clear(self.device)
        self.total = len(pcm)
        self.following = 0
        chunk = pcm[round(seconds*RATE)*FRAME:]
        if self._queue(self.device, chunk, len(chunk)):
            raise RuntimeError(self.error().decode())
        self._pause(self.device, 0)

    def append(self, pcm):
        # SDL owns a copy. Keep the playhead relative to the current score
        # until its last frame leaves the same continuous audio queue.
        if self._queue(self.device, pcm, len(pcm)):
            raise RuntimeError(self.error().decode())
        self.following = len(pcm)

    def advance(self):
        self.total,self.following = self.following,0

    def elapsed(self):
        return (self.total+self.following-self._size(self.device))/(RATE*FRAME)

    def close(self):
        if self.device:
            self._close(self.device)
            self._quit(16)
            self.device = 0

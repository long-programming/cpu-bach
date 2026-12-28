"""Offline FluidSynth synthesis and SDL2 queued playback, no Python audio callback."""
import ctypes as c
import os
from pathlib import Path
from .sound import FRAME, RATE, Sound, bind, blocks, encode


def render(score,bpm,program,settings=None,stop=lambda:False):
    settings = settings or Sound(font=os.environ.get('PARTITA_SF2',''))
    folder = Path(os.environ.get('XDG_CACHE_HOME',Path.home()/'.cache'))/'partita'
    return b''.join(blocks(score.messages(),score.total,bpm,program,settings,folder,stop))


def save_wave(path, pcm):
    encode(path,'WAV',[pcm])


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

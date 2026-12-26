"""Decode a section's eight voice instructions in musical dependency order."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Task:
    operation: str
    voice: int
    instruction: int

    @property
    def source(self):
        """For a borrowed voice, return sections back, source lane and flags."""
        if self.operation != "borrow":
            raise ValueError("No source section")
        packed = -self.instruction
        return (packed >> 4) & 15, packed & 15, packed >> 8


def schedule(voices):
    """Yield tasks in the order they can consume the shared random stream.

    A section can have holes. The backing texture includes all lanes through
    its last occupied index. Bit 5 is an extra pass, independent of bit 4.
    """
    if len(voices) != 8:
        raise ValueError("Expected eight instruction slots")
    if voices[0] == 80:
        yield Task("extend", 0, 80)
        return

    for voice, code in enumerate(voices):
        if code >= 0 and code & 16:
            yield Task("theme", voice, code)
    for voice, code in enumerate(voices):
        if code < -1:
            yield Task("borrow", voice, code)
    for voice, code in enumerate(voices):
        if code >= 0 and code & 32:
            yield Task("lead", voice, code)
    # Place the bass and lower parts before their upper neighbors.
    for voice in reversed(range(8)):
        code = voices[voice]
        if 0 <= code < 16:
            direct = voice == 3 or code in (0, 13)
            yield Task("line" if direct else "accompany", voice, code)


@dataclass(frozen=True)
class Section:
    key: int
    goal: int
    span: int
    start: int
    voices: tuple

    @classmethod
    def make(cls, key, goal, span, cursor, *parts):
        if len(parts) == 3:
            upper, middle, bass = parts
            parts = upper, middle, -1, bass
        if len(parts) != 4:
            raise ValueError("Expected three or four parts")
        return cls(key, goal, span, max(0, cursor), (*parts, -1, -1, -1, -1))

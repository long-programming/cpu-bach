"""Reader for the checked US pressing shared by desktop and mobile."""

import struct
import zipfile
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

DIGEST = "58234ff010c7793e93e09d7fde90ea1e2e19a97e1972f40c54f4cc1ecb621b6b"


MAX_IMAGE = 320 * 1024**2


@contextmanager
def open_image(path):
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            images = [m for m in z.infolist() if m.filename.lower().endswith(".bin")]
            if len(images) != 1 or images[0].file_size > MAX_IMAGE:
                raise ValueError("Expected one US disc BIN in the ZIP")
            with z.open(images[0]) as f:
                yield f
    else:
        with path.open("rb") as f:
            yield f


def executable(path, presets=False):
    with open_image(path) as f:
        return read_image(f, presets)


def resources(path):
    """Validate the complete import before changing anything on disk."""
    with open_image(path) as f:
        return read_image(f, False, importing=True)


def save_import(root, files, bank):
    """Stage all output in private storage and install the verified bank last."""
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    instruments = root / "instruments"
    instruments.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=root) as folder:
        staged = Path(folder)
        for name, payload in files.items():
            (staged / name).write_bytes(payload)
        font = staged / "Partita.sf2"
        font.write_bytes(bank)
        for name in files:
            (staged / name).replace(root / name)
        font.replace(instruments / font.name)


def read_image(f, presets, importing=False):
    def blocks(index, size):
        count = (size + 2047) // 2048
        if (index + count) * 2352 > MAX_IMAGE:
            raise ValueError("Disc offset out of bounds")
        f.seek(index * 2352)
        raw = f.read(count * 2352)
        if len(raw) != count * 2352:
            raise ValueError("Truncated disc")
        return b"".join(raw[i + 16 : i + 2064] for i in range(0, len(raw), 2352))[:size]

    def word(data, offset):
        return struct.unpack_from(">I", data, offset)[0]

    label = blocks(0, 2048)
    if label[:7] != b"\x01ZZZZZ\x01" or word(label, 76) != 2048:
        raise ValueError("Expected the US single-track MODE1/2352 disc")
    if importing:
        from .instruments import extract

        font = extract(blocks)
    root = blocks(word(label, 100), 2048)
    pos = word(root, 16)
    if presets or importing:
        payload = blocks(0x12BFA, 1517)
        if (
            sha256(payload).hexdigest()
            != "b8a71422a689897ddf04226033d98ad360efd1e250fcfc73a584fcba1527c895"
        ):
            raise ValueError("Unrecognized settings file")
        if presets:
            return payload[2:1090]
    while pos < min(len(root), word(root, 12)):
        if root[pos + 32 : pos + 64].split(b"\0")[0].lower() == b"launchme":
            size = word(root, pos + 16)
            if size != 0x6645C:
                break
            data = blocks(word(root, pos + 68), size)
            if sha256(data).hexdigest() == DIGEST:
                if importing:
                    return data, payload[2:1090], font
                return data
            break
        pos += 72 + 4 * word(root, pos + 64)
    raise ValueError("Unrecognized executable, skipping emulation")


def unpack(data):
    result = []
    for i in range(7):
        rows = []
        for j in range(17):
            offset = i * 136 + j * 8
            nibbles = [w for b in data[offset : offset + 8] for w in (b & 15, b >> 4)]
            rows.append(nibbles[:12] if j else nibbles)
        result.append(rows)
    return result

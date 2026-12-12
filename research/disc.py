"""Reader for the checked US pressing shared by desktop and mobile."""
from hashlib import sha256
import struct
import zipfile

DIGEST = '58234ff010c7793e93e09d7fde90ea1e2e19a97e1972f40c54f4cc1ecb621b6b'


def executable(path, presets=False):
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            member, = [n for n in z.namelist() if n.lower().endswith('.bin')]
            with z.open(member) as f:
                return read_image(f, presets)
    with path.open('rb') as f:
        return read_image(f, presets)


def read_image(f, presets):
    def blocks(index, size):
        f.seek(index * 2352)
        return b''.join(f.read(2352)[16:2064] for _ in range((size+2047)//2048))[:size]

    def word(data, offset):
        return struct.unpack_from('>I', data, offset)[0]

    label = blocks(0, 2048)
    if label[:7] != b'\x01ZZZZZ\x01' or word(label, 76) != 2048:
        raise ValueError("Expected the US single-track MODE1/2352 disc")
    root = blocks(word(label, 100), 2048)
    pos = word(root, 16)
    if presets:
        payload = blocks(0x12bfa, 1517)
        if sha256(payload).hexdigest() != 'b8a71422a689897ddf04226033d98ad360efd1e250fcfc73a584fcba1527c895':
            raise ValueError('Unrecognized settings file')
        return payload[2:1090]
    while pos < word(root, 12):
        if root[pos+32:pos+64].split(b'\0')[0].lower() == b'launchme':
            size = word(root, pos+16)
            if size != 0x6645c:
                break
            data = blocks(word(root, pos+68), size)
            if sha256(data).hexdigest() == DIGEST:
                return data
            break
        pos += 72 + 4 * word(root, pos+64)
    raise ValueError("Unrecognized executable, skipping emulation")


def unpack(data):
    result = []
    for i in range(7):
        rows = []
        for j in range(17):
            offset = i*136 + j*8
            nibbles = [w for b in data[offset:offset+8] for w in (b & 15, b >> 4)]
            rows.append(nibbles[:12] if j else nibbles)
        result.append(rows)
    return result

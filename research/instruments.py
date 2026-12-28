"""Convert the supported US disc's 17 instrument packs to a local SoundFont."""

from hashlib import sha256

from .soundfont import read_sample, soundfont

# Sector, byte count, MIDI program and name. Read in disc order so compressed
# images need only a single forward pass. No filenames come from the image.
PACKS = (
    (0x0048, 160352, 73, "flute"),
    (0x0097, 103252, 49, "strings"),
    (0x00E3, 538888, 48, "chamber"),
    (0x01EB, 627548, 52, "chorg"),
    (0x031E, 406724, 50, "concerto"),
    (0x03E5, 288588, 6, "harpsichord"),
    (0x0472, 288588, 7, "harpsichordduet"),
    (0x04FF, 194396, 68, "oboe"),
    (0x055E, 632660, 19, "organ"),
    (0x0693, 717756, 0, "piano"),
    (0x07F2, 360092, 1, "pianoduet"),
    (0x08A2, 151780, 74, "recorder"),
    (0x08ED, 116508, 80, "synth"),
    (0x0926, 539196, 81, "synth8"),
    (0x0A2E, 162788, 56, "trumpet"),
    (0x0A7E, 188732, 40, "violin"),
    (0x0ADB, 749320, 71, "woodwinds"),
)
PACKS_SHA256 = "c53313711280bb25bcb80fffca90ff1305a15dede82c8dc26fb7c41069234e25"
FONT_SHA256 = "54c038ad407456050618f579602816a40fa31a26006368cf37bf92a216d3a275"


def samples(name, data):
    if data[:4] != b"INST":
        raise ValueError("Missing instrument header")
    pos = 8
    result = []
    while pos < len(data):
        if data[pos : pos + 4] != b"SAMP":
            raise ValueError("Missing sample header")
        size = int.from_bytes(data[pos + 4 : pos + 8], "big")
        pos += 8
        result.append(read_sample(f"{name}/{len(result):02}", data[pos : pos + size]))
        # SAMP always pads to the next word, even for word-sized AIFFs.
        pos += size + 4 - size % 4
    return result


def extract(blocks):
    packs = [blocks(sector, length) for sector, length, _, _ in PACKS]
    digest = sha256()
    for data in packs:
        digest.update(data)
    if digest.hexdigest() != PACKS_SHA256:
        raise ValueError("Unrecognized or damaged 3DO instrument data")
    patches = []
    for (_, _, program, name), data in zip(PACKS, packs):
        group = samples(name, data)
        if name == "synth8":
            # Eight timbres with the same root key, not eight key zones.
            for offset, sample in enumerate(group):
                patches.append((program + offset, sample.name, [sample]))
        else:
            patches.append((program, name, group))
    bank = soundfont(sorted(patches))
    if sha256(bank).hexdigest() != FONT_SHA256:
        raise ValueError("Instrument conversion failed verification")
    return bank

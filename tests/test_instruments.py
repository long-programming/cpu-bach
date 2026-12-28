"""Bank selection, disc conversion and preservation of previous imports."""

import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

from partita import concert, sound
from research import disc, instruments
from research.import_presets import import_disc

DISC = concert.BANK.with_name("disc-path")


class Banks(unittest.TestCase):
    def test_public_and_private_choices(self):
        self.assertEqual(sound.Sound().font, "")
        chamber = sound.font_path(sound.CHAMBER)
        self.assertEqual(
            sha256(chamber.read_bytes()).hexdigest(),
            "3411a8f7a6f8312041818be7dcde2ff6466693cc7afdbe2adae061e7a7c2b409",
        )
        with TemporaryDirectory() as tmp:
            missing = Path(tmp) / "not-packaged.sf2"
            with patch.dict(sound.BANKS, {sound.ORIGINAL: ("Original", missing)}):
                self.assertEqual(
                    [k for k, _ in sound.bank_choices(tmp)], ["", sound.CHAMBER]
                )
                self.assertIsNone(sound.font_path(sound.ORIGINAL, tmp))
                disc.save_import(tmp, {"music.dat": b"test"}, b"local")
                self.assertIn(sound.ORIGINAL, dict(sound.bank_choices(tmp)))
                self.assertEqual(
                    sound.font_path(sound.ORIGINAL, tmp).read_bytes(), b"local"
                )
                self.assertEqual(sound.font_path(str(chamber)), chamber)
                self.assertEqual(sound.font_path(sound.CHAMBER, tmp), chamber)

    def test_programs(self):
        strings = concert.programs(8, 2)
        winds = concert.programs(9, 2)
        self.assertEqual(sound.bank_programs(sound.ORIGINAL, strings), (49,) * 4)
        self.assertEqual(sound.bank_programs(sound.ORIGINAL, winds), (71,) * 4)
        for key in ("", sound.CHAMBER, "custom.sf2"):
            self.assertEqual(sound.bank_programs(key, strings), strings)
        for i in range(len(concert.INSTRUMENTS)):
            for form in range(16):
                mapped = sound.bank_programs(sound.ORIGINAL, concert.programs(i, form))
                self.assertTrue(set(mapped) <= {item[2] for item in instruments.PACKS})

    def test_reject_bad_import_before_replacing_bank(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            disc.save_import(root, {"presets.json": b"old"}, b"previous")
            bad = root / "bad.zip"
            with ZipFile(bad, "w") as z:
                z.writestr("data.bin", b"not a disc")
            with self.assertRaises(ValueError):
                import_disc(bad, root / "presets.json")
            self.assertEqual((root / "presets.json").read_bytes(), b"old")
            self.assertEqual(
                (root / "instruments/Partita.sf2").read_bytes(), b"previous"
            )
            with self.assertRaisesRegex(ValueError, "instrument data"):
                instruments.extract(lambda offset, size: bytes(size))

    @unittest.skipUnless(DISC.exists(), "Requires a locally configured US disc")
    def test_local_conversion(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            weights = import_disc(Path(DISC.read_text().strip()), root / "presets.json")
            self.assertEqual(len(weights), 7)
            font = sound.font_path(sound.ORIGINAL, root)
            self.assertEqual(font, root / "instruments/Partita.sf2")
            self.assertEqual(
                sha256(font.read_bytes()).hexdigest(), instruments.FONT_SHA256
            )
            self.assertEqual(len(instruments.PACKS), 17)

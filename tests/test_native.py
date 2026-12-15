"""Checks on authored examples. No game code or image is needed."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from research.decompile import Composer, branch, immediate
from research.source_reader import generate


class Native(TestCase):
    def test_only_known_image(self):
        with self.assertRaises(ValueError):
            Composer(bytes(64))

    def test_rotated_constant(self):
        self.assertEqual(immediate(0x102), 0x80000000)
        self.assertEqual(immediate(0xFF), 255)

    def test_forward_and_backward_branches(self):
        self.assertEqual(branch(0x100, 0xEA000001), 0x10C)
        self.assertEqual(branch(0x100, 0xEBFFFFFC), 0xF8)

    def test_reader(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / "composer.c").write_text("""static void example_01234(void) {
L_01234:
    if (r0 < 4) goto L_01234;
}
static u32 selected_type;
""")
            generate(path, dict(example_01234=dict(instructions=1, calls=[])))
            text = (path / "index.html").read_text()
            self.assertIn("r0 &lt; 4", text)
            self.assertIn('href="#L_01234"', text)
            self.assertIn('id="L_01234"', text)

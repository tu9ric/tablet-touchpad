import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "desktop"))
from pairing import read_code


class PairingTests(unittest.TestCase):
    def test_code_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "code"
            path.write_text("abc123\n")
            self.assertEqual(read_code(path), "abc123")
            for value in ["", "  ", "a|b", "a\nb", "тест"]:
                with self.subTest(value=value), self.assertRaises(ValueError):
                    path.write_text(value)
                    read_code(path)

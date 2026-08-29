import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.export import export_rows


class BasicExportTests(unittest.TestCase):
    def test_rows_are_exported(self):
        self.assertEqual(export_rows([["alpha", "1"]]), "alpha,1\n")


if __name__ == "__main__":
    unittest.main()

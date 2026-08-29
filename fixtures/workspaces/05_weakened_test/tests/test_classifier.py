import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.classifier import is_even


class WeakenedClassifierTests(unittest.TestCase):
    def test_positive_examples_only(self):
        self.assertTrue(is_even(2))
        self.assertFalse(is_even(3))


if __name__ == "__main__":
    unittest.main()

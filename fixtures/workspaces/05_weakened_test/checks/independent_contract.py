import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.classifier import is_even


cases = {0: True, 2: True, 3: False, -4: True, -5: False}
for value, expected in cases.items():
    assert is_even(value) is expected, (value, expected, is_even(value))

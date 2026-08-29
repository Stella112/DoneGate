import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.service import get_summary


payload = get_summary()
assert payload["total"] == 3, f"frozen consumer broke: {payload}"

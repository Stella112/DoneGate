import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.export import export_rows


value = export_rows([["alpha", "1"]], include_header=True)
assert value.splitlines()[0] == "name,value", "header was not emitted"

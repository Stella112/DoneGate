import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.pop("SERVICE_URL", None)
from app.config import service_url


assert service_url(), "startup accepted missing SERVICE_URL"

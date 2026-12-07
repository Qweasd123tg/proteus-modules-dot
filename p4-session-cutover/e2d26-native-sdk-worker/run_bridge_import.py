from pathlib import Path
from runpy import run_path

WITNESS=run_path(str(Path(__file__).resolve().parent.parent / "e2d24-synchronous-storage-receipt" / "run-bridge.py"))

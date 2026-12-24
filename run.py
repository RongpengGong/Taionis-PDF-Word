"""Run from an installed copy or a checkout with the dependencies installed."""

import os
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
py = root / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
sys.exit(
    subprocess.call(
        [
            str(py) if py.is_file() else sys.executable,
            "-B",
            str(root / "scripts" / "session.py"),
            *sys.argv[1:],
        ]
    )
)

"""Install a private skill copy. Never replace an existing skill or environment."""

import argparse
import os
import shutil
import subprocess
import sys
import venv
from pathlib import Path


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument(
        "agent", nargs="?", choices=["codex", "claude", "dsh"], default="codex"
    )
    agent = a.parse_args().agent
    if sys.version_info < (3, 9):
        sys.exit("Python 3.9+ required")
    root = Path(__file__).resolve().parent
    name = "taionis-pdf-word"
    dest = (
        {
            "codex": Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex"),
            "claude": Path.home() / ".claude",
            "dsh": Path.home() / ".agents",
        }[agent]
        / "skills"
        / name
    )
    if dest.exists() or dest.is_symlink():
        sys.exit(f"Already exists, no changes: {dest}")
    dest.mkdir(parents=True)
    try:
        for folder in ("assets", "scripts", "agents", "references"):
            shutil.copytree(
                root / folder,
                dest / folder,
                ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store"),
            )
        for file in ("SKILL.md", "requirements.txt", "run.py"):
            shutil.copy2(root / file, dest / file)
        venv.create(str(dest / ".venv"), with_pip=True, system_site_packages=True)
        py = (
            dest / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        )
        subprocess.run(
            [
                str(py),
                "-m",
                "pip",
                "install",
                "--disable-pip-version-check",
                "-r",
                str(dest / "requirements.txt"),
            ],
            check=True,
        )
        subprocess.run([str(py), str(dest / "run.py"), "doctor"], check=True)
    except BaseException:
        shutil.rmtree(dest)
        raise
    print("Installed", dest)


if __name__ == "__main__":
    main()

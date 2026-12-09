import os
import subprocess
import sys
from pathlib import Path

DVC_STORE = Path(os.getenv("DVC_STORE", "/dvc-store")).resolve()


def _run(directory: Path, *args: str):
    subprocess.run([sys.executable, "-m", "dvc", *args], cwd=directory, check=True)


def track_dataset(directory: Path):
    DVC_STORE.mkdir(parents=True, exist_ok=True)
    if not (directory / ".dvc").is_dir():
        _run(directory, "init", "--no-scm")
    _run(directory, "config", "core.analytics", "false")
    _run(directory, "remote", "add", "--default", "--force", "local", str(DVC_STORE))
    _run(directory, "add", "dataset")
    _run(directory, "push", "dataset.dvc")


def restore_dataset(directory: Path):
    _run(directory, "pull", "dataset.dvc")

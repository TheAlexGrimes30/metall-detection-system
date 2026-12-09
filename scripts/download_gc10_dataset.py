"""Download GC10-DET with KaggleHub and configure DATASET_DIR in the root .env."""

from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

import kagglehub


ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = ROOT / ".env"
DATASETS_DIR = ROOT / "datasets"
DATASET_DIR = DATASETS_DIR / "GC10-DET"
DEFAULT_HANDLE = "lirick/gc10-det"


def kaggle_handle() -> str:
    if not ENV_FILE.exists():
        return DEFAULT_HANDLE
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        key, separator, value = line.partition("=")
        if separator and key.strip() == "GC10_DATASET":
            value = value.strip().strip("\"'")
            if value:
                return value
    return DEFAULT_HANDLE


def set_dataset_dir(value: Path) -> None:
    lines = ENV_FILE.read_text(encoding="utf-8").splitlines() if ENV_FILE.exists() else []
    setting = f"DATASET_DIR={value.as_posix()}"
    updated: list[str] = []
    replaced = False
    for line in lines:
        if line.strip().startswith("DATASET_DIR="):
            if not replaced:
                updated.append(setting)
                replaced = True
        else:
            updated.append(line)
    if not replaced:
        updated.append(setting)
    ENV_FILE.write_text("\n".join(updated) + "\n", encoding="utf-8")


def main() -> int:
    DATASETS_DIR.mkdir(parents=True, exist_ok=True)
    if DATASET_DIR.exists():
        print(f"Датасет уже существует: {DATASET_DIR}")
        set_dataset_dir(DATASETS_DIR.resolve())
        print(f"В .env задано DATASET_DIR={DATASETS_DIR.resolve().as_posix()}")
        return 0

    handle = kaggle_handle()
    print(f"Скачиваю {handle} через KaggleHub...")
    try:
        downloaded = Path(kagglehub.dataset_download(handle)).resolve()
        if not downloaded.is_dir():
            raise RuntimeError(f"KaggleHub вернул не каталог: {downloaded}")

        staging = Path(tempfile.mkdtemp(prefix="gc10-download-", dir=DATASETS_DIR))
        try:
            shutil.copytree(downloaded, staging / "GC10-DET", dirs_exist_ok=True)
            (staging / "GC10-DET").replace(DATASET_DIR)
        finally:
            shutil.rmtree(staging, ignore_errors=True)
    except Exception as exc:
        print(f"Не удалось загрузить датасет: {exc}", file=sys.stderr)
        return 1

    set_dataset_dir(DATASETS_DIR.resolve())
    print(f"Датасет сохранён: {DATASET_DIR}")
    print(f"В .env задано DATASET_DIR={DATASETS_DIR.resolve().as_posix()}")
    print("В DAG gc10_training укажите dataset=GC10-DET.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

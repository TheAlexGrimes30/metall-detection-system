import hashlib
import os
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ModelId = Literal["yolo26", "faster_rcnn", "rfdetr_nano"]
MODEL_IDS = ("yolo26", "faster_rcnn", "rfdetr_nano")
MODEL_STORE = Path(os.getenv("MODEL_STORE", "/models"))


class RFDETRArchitecture(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    resolution: int = Field(gt=0, multiple_of=32)
    group_detr: int = Field(gt=0)


class ModelManifest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    model_id: ModelId
    version: str = Field(pattern=r"^[a-zA-Z0-9._-]{1,128}$")
    class_names: tuple[str, ...] = Field(min_length=1)
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    rfdetr_architecture: RFDETRArchitecture | None = None

    @property
    def weight_name(self) -> str:
        return "weights.pt" if self.model_id == "yolo26" else "weights.pth"

    def weights_path(self, root: Path) -> Path:
        return root / self.model_id / self.sha256 / self.weight_name


def sha256_file(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_manifest(root: Path, model_id: str) -> ModelManifest | None:
    try:
        content = (root / model_id / "model.json").read_bytes()
    except FileNotFoundError:
        return None
    manifest = ModelManifest.model_validate_json(content)
    if manifest.model_id != model_id or not manifest.weights_path(root).is_file():
        raise ValueError(f"Incomplete or inconsistent publication for {model_id}")
    return manifest

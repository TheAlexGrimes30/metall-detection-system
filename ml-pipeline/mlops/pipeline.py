import hashlib
import json
import os
import re
import shutil
import sys
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType, SimpleNamespace

import kagglehub
from ultralytics import settings

from integrations.dvc import restore_dataset, track_dataset
from integrations.mlflow_tracking import (
    MAP50_95_COLUMN,
    download_model,
    log_results,
    training_run,
)
from integrations.prometheus import measure_stage
from model_store import MODEL_STORE, ModelId, ModelManifest, sha256_file

ML_ROOT = Path(__file__).resolve().parents[1]
if not (ML_ROOT / "yolo").is_dir():
    ML_ROOT = Path(__file__).resolve().parent
NOTEBOOKS = {
    "yolo26": ML_ROOT / "yolo/train_yolo26_gc10.ipynb",
    "faster_rcnn": ML_ROOT / "faster_rcnn/train_faster_rcnn_gc10.ipynb",
}
INPUT = Path(os.getenv("PIPELINE_INPUT_DIR", "/input")).resolve()
WORK = Path(os.getenv("PIPELINE_WORK_DIR", "/work")).resolve()


class Notebook:
    def __init__(self, model_id: str):
        self.path = NOTEBOOKS[model_id]
        self.contents = json.loads(self.path.read_text(encoding="utf-8"))
        module = ModuleType("metall_training_notebook")
        sys.modules[module.__name__] = module
        self.values = vars(module)

    def source(self, index: int) -> str:
        cell = self.contents["cells"][index]
        if cell["cell_type"] != "code":
            raise ValueError(f"{self.path.name}: expected code in cell {index}")
        return "".join(cell["source"])

    def execute(self, index: int, *, source: str | None = None, **overrides):
        code = self.source(index) if source is None else source
        for name, value in overrides.items():
            expression = f"Path({str(value)!r})" if isinstance(value, Path) else repr(value)
            code, count = re.subn(
                rf"^{name} = .*$", lambda _: f"{name} = {expression}", code, flags=re.MULTILINE,
            )
            if count != 1:
                raise ValueError(f"{self.path.name}: cannot configure {name} in cell {index}")
        exec(compile(code, f"{self.path.name}:{index}", "exec"), self.values)


def workspace(run_key: str) -> Path:
    path = WORK / hashlib.sha256(run_key.encode("utf-8")).hexdigest()
    path.mkdir(parents=True, exist_ok=True)
    return path


def dataset_source(relative: str) -> Path:
    if not relative:
        return Path(kagglehub.dataset_download("lirick/gc10-det")).resolve()

    source = (INPUT / relative).resolve()
    if not source.is_relative_to(INPUT):
        raise ValueError("Dataset must be inside the /input mount")
    if not source.is_dir() and not (source.is_file() and source.suffix.lower() == ".zip"):
        raise FileNotFoundError(f"Expected a GC10-DET directory or ZIP: {source}")
    return source


def make_dataset(source: Path, destination: Path):
    notebook = Notebook("faster_rcnn")
    notebook.execute(4)
    values = notebook.values
    with TemporaryDirectory(prefix="etl-", dir=destination.parent) as tmp:
        work = Path(tmp)
        notebook.execute(6, DATASET_PATH=str(source), work_root=work)
        for cell in (10, 12, 14):
            notebook.execute(cell)
        snapshot = work / "dataset"
        snapshot.mkdir()
        records = {}
        for split, samples in values["partitions"].items():
            folder = snapshot / split
            folder.mkdir()
            records[split] = []
            for sample in samples:
                image = folder / sample.name
                shutil.copyfile(sample.image, image)
                if values["read_image_fingerprint"](image)[2] != sample.digest:
                    raise ValueError(f"Source changed while making dataset: {sample.name}")
                record = asdict(sample)
                record["image"] = image.relative_to(snapshot).as_posix()
                records[split].append(record)
        shutil.copyfile(values["run_root"] / "split_manifest.csv", snapshot / "split_manifest.csv")
        data = {"class_names": values["CLASS_NAMES"], "partitions": records}
        (snapshot / "dataset.json").write_text(json.dumps(data), encoding="utf-8")
        snapshot.replace(destination)


def read_dataset(directory: Path):
    return json.loads((directory / "dataset/dataset.json").read_text(encoding="utf-8"))


def etl(*, run_key: str, model_id: ModelId, dataset: str):
    with measure_stage("etl", model_id) as measurements:
        directory = workspace(run_key)
        destination = directory / "dataset"
        if not destination.is_dir():
            make_dataset(dataset_source(dataset), destination)
        track_dataset(directory)
        for split, samples in read_dataset(directory)["partitions"].items():
            measurements[f"dataset_{split}_images"] = len(samples)
        print(f"DVC dataset: {directory / 'dataset.dvc'}")


def training_notebook(model_id: str, data, dataset: Path, temporary: Path, epochs: int, mode: str):
    notebook = Notebook(model_id)
    notebook.execute(4)
    values = notebook.values
    values.update(
        run_root=temporary, work_root=WORK, source_root=dataset, EPOCHS=epochs,
        IMAGE_SIZE_OVERRIDE=None, fine_tune_weights=None,
    )
    setup = notebook.source(6)
    notebook.execute(6, source=setup[setup.index("SEED = "):])
    if tuple(data["class_names"]) != values["CLASS_NAMES"]:
        raise ValueError("Snapshot class order differs from the training notebook")
    partitions = {}
    for split in values["SPLITS"]:
        partitions[split] = []
        for record in data["partitions"][split]:
            image = dataset / record["image"]
            bucket = ("0", "1", "2+")[min(len(record["boxes"]), 2)]
            partitions[split].append(SimpleNamespace(**(record | {"image": image, "bucket": bucket})))
    values["partitions"] = partitions
    notebook.execute(8, DEVICE="cpu")
    notebook.execute(16)
    if model_id == "yolo26":
        settings.update({"mlflow": False})
        notebook.execute(18)
        notebook.execute(20, BASE_TRAINING=mode)
        report_cells = (22, 24, 26, 28)
    else:
        notebook.execute(18, BASE_TRAINING=mode)
        notebook.execute(20)
        report_cells = (22, 24, 26, 28, 30)
    for index in report_cells:
        notebook.execute(index)
    return values


def train(*, run_key: str, model_id: ModelId, epochs: int, mode: str = "scratch"):
    if epochs < 1:
        raise ValueError("Epochs must be positive")
    with measure_stage("train", model_id) as measurements:
        directory = workspace(run_key)
        dataset = directory / "dataset"
        if not dataset.is_dir():
            restore_dataset(directory)
        data = read_dataset(directory)
        params = {
            "model_id": model_id,
            "epochs": epochs,
            "training_mode": mode,
            "device": "cpu",
            "dataset_dvc_sha256": sha256_file(directory / "dataset.dvc"),
            "notebook_sha256": sha256_file(NOTEBOOKS[model_id]),
        }
        with training_run(model_id, run_key, params) as run_id, TemporaryDirectory(prefix="train-", dir=directory) as tmp:
            temporary = Path(tmp)
            values = training_notebook(model_id, data, dataset, temporary, epochs, mode)
            manifest = ModelManifest(
                model_id=model_id, version=run_id, class_names=data["class_names"],
                sha256=sha256_file(values["best_weights"]),
            )
            log_results(values, manifest, directory, temporary)
            val = values["aggregate"].set_index("split").loc["val", MAP50_95_COLUMN]
            measurements["val_map50_95"] = float(val)
            print(f"MLflow run ID: {run_id}")


def publish(run_id: str):
    with TemporaryDirectory(prefix="model-download-") as download:
        model = download_model(run_id, Path(download))
        manifest = ModelManifest.model_validate_json((model / "model.json").read_bytes())
        source = model / manifest.weight_name
        if manifest.version != run_id or sha256_file(source) != manifest.sha256:
            raise ValueError("The artifact does not match the MLflow run and checksum")
        weight_path = manifest.weights_path(MODEL_STORE)
        weight_path.parent.mkdir(parents=True, exist_ok=True)
        active = MODEL_STORE / manifest.model_id / "model.json"
        with TemporaryDirectory(prefix="publish-", dir=active.parent) as staging:
            pending = Path(staging) / manifest.weight_name
            shutil.copyfile(source, pending)
            pending.replace(weight_path)
            pending_manifest = Path(staging) / "model.json"
            pending_manifest.write_text(manifest.model_dump_json(indent=2), encoding="utf-8")
            pending_manifest.replace(active)
        print(f"Published {manifest.model_id} version {manifest.version}")

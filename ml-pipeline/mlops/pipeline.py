import argparse
import hashlib
import json
import logging
import math
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType, SimpleNamespace

from model_store import MODEL_IDS, MODEL_STORE, ModelManifest, sha256_file

LOG = logging.getLogger(__name__)
ML_ROOT = Path(__file__).resolve().parents[1]
if not (ML_ROOT / "yolo").is_dir():
    ML_ROOT = Path(__file__).resolve().parent
NOTEBOOKS = {
    "yolo26": ML_ROOT / "yolo/train_yolo26_gc10.ipynb",
    "faster_rcnn": ML_ROOT / "faster_rcnn/train_faster_rcnn_gc10.ipynb",
    "rfdetr_nano": ML_ROOT / "rfdetr_nano/train_rfdetr_nano_gc10.ipynb",
}
INPUT = Path(os.getenv("PIPELINE_INPUT_DIR", "/input")).resolve()
WORK = Path(os.getenv("PIPELINE_WORK_DIR", "/work")).resolve()
DVC_STORE = Path(os.getenv("DVC_STORE", "/dvc-store")).resolve()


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


def dvc(directory: Path, *args: str):
    subprocess.run([sys.executable, "-m", "dvc", *args], cwd=directory, check=True)


def track_dataset(directory: Path):
    DVC_STORE.mkdir(parents=True, exist_ok=True)
    if not (directory / ".dvc").is_dir():
        dvc(directory, "init", "--no-scm")
    dvc(directory, "config", "core.analytics", "false")
    dvc(directory, "remote", "add", "--default", "--force", "local", str(DVC_STORE))
    dvc(directory, "add", "dataset")
    dvc(directory, "push", "dataset.dvc")


def read_dataset(directory: Path):
    return json.loads((directory / "dataset/dataset.json").read_text(encoding="utf-8"))


def etl(args, measurements):
    directory = workspace(args.run_key)
    destination = directory / "dataset"
    if not destination.is_dir():
        make_dataset(dataset_source(args.dataset), destination)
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
        from ultralytics import settings

        # This pipeline owns the MLflow run and uploads the serving artifacts.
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


def log_results(mlflow, values, manifest: ModelManifest, directory: Path, temporary: Path):
    history = values["history"]
    history.to_csv(temporary / "epochs.csv", index=False)
    mlflow.log_artifact(str(temporary / "epochs.csv"))
    for row in history.to_dict("records"):
        metrics = {
            re.sub(r"[^a-zA-Z0-9._/ -]", "-", name): float(value)
            for name, value in row.items()
            if name != "epoch" and isinstance(value, (int, float)) and math.isfinite(value)
        }
        mlflow.log_metrics(metrics, step=int(row["epoch"]))
    for row in values["aggregate"].to_dict("records"):
        split = row.pop("split")
        row["mAP50_95"] = row.pop("mAP50–95")
        mlflow.log_metrics({f"evaluation/{split}/{name}": float(value) for name, value in row.items()})
    mlflow.log_artifacts(str(values["reports_dir"]), artifact_path="reports")
    mlflow.log_artifact(str(values["training_dir"] / "learning_curves.png"), artifact_path="reports")
    for name in ("dataset.dvc", "dataset/split_manifest.csv"):
        mlflow.log_artifact(str(directory / name), artifact_path="dataset")
    model_dir = temporary / "export"
    model_dir.mkdir()
    shutil.copyfile(values["best_weights"], model_dir / manifest.weight_name)
    (model_dir / "model.json").write_text(manifest.model_dump_json(indent=2), encoding="utf-8")
    mlflow.log_artifacts(str(model_dir), artifact_path="model")


def train(args, measurements):
    import mlflow

    directory = workspace(args.run_key)
    pointer = directory / "dataset.dvc"
    if not (directory / "dataset").is_dir():
        dvc(directory, "pull", "dataset.dvc")
    data = read_dataset(directory)
    mlflow.set_experiment("gc10-det")
    with mlflow.start_run(run_name=args.model) as run, TemporaryDirectory(prefix="train-", dir=directory) as tmp:
        temporary = Path(tmp)
        mlflow.log_params({
            "model_id": args.model, "epochs": args.epochs, "training_mode": args.mode, "device": "cpu",
            "dataset_dvc_sha256": sha256_file(pointer), "notebook_sha256": sha256_file(NOTEBOOKS[args.model]),
        })
        mlflow.set_tag("airflow_run_id", args.run_key)
        values = training_notebook(args.model, data, directory / "dataset", temporary, args.epochs, args.mode)
        manifest = ModelManifest(
            model_id=args.model, version=run.info.run_id, class_names=data["class_names"],
            sha256=sha256_file(values["best_weights"]),
            rfdetr_architecture=values.get("checkpoint_architecture"),
        )
        log_results(mlflow, values, manifest, directory, temporary)
        val = values["aggregate"].set_index("split").loc["val", "mAP50–95"]
        measurements["val_map50_95"] = float(val)
        print(f"MLflow run ID: {run.info.run_id}")


def publish(run_id: str):
    import mlflow

    if not re.fullmatch(r"[a-f0-9]{32}", run_id):
        raise ValueError("Expected an MLflow run ID")
    if mlflow.get_run(run_id).info.status != "FINISHED":
        raise ValueError("Only completed training runs can be published")
    with TemporaryDirectory(prefix="model-download-") as download:
        model = Path(mlflow.artifacts.download_artifacts(artifact_uri=f"runs:/{run_id}/model", dst_path=download))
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


def push_status(args, started, success, measurements):
    from prometheus_client import CollectorRegistry, Gauge, push_to_gateway

    gateway = os.getenv("PUSHGATEWAY_URL")
    if not gateway:
        return
    registry = CollectorRegistry()
    metrics = {"success": int(success), "duration_seconds": time.monotonic() - started} | measurements
    for name, value in metrics.items():
        Gauge(f"metal_offline_{name}", name.replace("_", " "), registry=registry).set(value)
    try:
        push_to_gateway(gateway, job="metal_offline", grouping_key={"model": args.model, "stage": args.stage},
                        registry=registry, timeout=5)
    except Exception:
        LOG.exception("Unable to publish pipeline metrics")


def main():
    parser = argparse.ArgumentParser(description="GC10-DET offline pipeline")
    stages = parser.add_subparsers(dest="stage", required=True)
    prepare = stages.add_parser("etl")
    prepare.add_argument("--dataset", required=True)
    training = stages.add_parser("train")
    training.add_argument("--epochs", type=int, required=True)
    training.add_argument("--mode", choices=("scratch", "pretrained"), default="scratch")
    publication = stages.add_parser("publish")
    publication.add_argument("--run-id", required=True)
    for stage in (prepare, training):
        stage.add_argument("--run-key", required=True)
        stage.add_argument("--model", choices=MODEL_IDS, required=True)
    args = parser.parse_args()
    if args.stage == "publish":
        publish(args.run_id)
        return
    if args.stage == "train" and args.epochs < 1:
        parser.error("--epochs must be positive")
    started = time.monotonic()
    measurements = {}
    success = False
    try:
        (etl if args.stage == "etl" else train)(args, measurements)
        success = True
    finally:
        push_status(args, started, success, measurements)


if __name__ == "__main__":
    main()

import math
import re
import shutil
from contextlib import contextmanager
from pathlib import Path

import mlflow

from model_store import ModelManifest

MAP50_95_COLUMN = "mAP50–95"


@contextmanager
def training_run(model_id: str, run_key: str, params: dict[str, str | int]):
    mlflow.set_experiment("gc10-det")
    with mlflow.start_run(run_name=model_id) as run:
        mlflow.log_params(params)
        mlflow.set_tag("airflow_run_id", run_key)
        yield run.info.run_id


def log_results(values, manifest: ModelManifest, directory: Path, temporary: Path):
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
        row["mAP50_95"] = row.pop(MAP50_95_COLUMN)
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


def download_model(run_id: str, destination: Path) -> Path:
    if not re.fullmatch(r"[a-f0-9]{32}", run_id):
        raise ValueError("Expected an MLflow run ID")
    if mlflow.get_run(run_id).info.status != "FINISHED":
        raise ValueError("Only completed training runs can be published")
    return Path(mlflow.artifacts.download_artifacts(
        artifact_uri=f"runs:/{run_id}/model", dst_path=str(destination),
    ))

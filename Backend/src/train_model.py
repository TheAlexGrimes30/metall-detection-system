#!/usr/bin/env python3
"""
Model training script for metal defect detection.

Trains a YOLO model on the unified GC10-DET + Severstal dataset,
logs metrics and artifacts to MLflow, and saves model weights.

Usage:
    python train_model.py \
        --data-yaml /opt/unified_dataset/dataset.yaml \
        --epochs 100 --imgsz 256 --batch 16 \
        --mlflow-tracking-uri http://mlflow:5000 \
        --experiment-name metal-defect-detection
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

import mlflow
import yaml
from ultralytics import YOLO


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train YOLO model on metal defect dataset")
    parser.add_argument(
        "--data-yaml", required=True, help="Path to dataset.yaml with train/val/test paths"
    )
    parser.add_argument(
        "--model", default="yolo11n.pt", help="Base pretrained model (yolo11n.pt, yolo11s.pt, ...)"
    )
    parser.add_argument("--epochs", type=int, default=100, help="Number of training epochs")
    parser.add_argument("--imgsz", type=int, default=256, help="Image size")
    parser.add_argument("--batch", type=int, default=16, help="Batch size")
    parser.add_argument("--lr0", type=float, default=0.01, help="Initial learning rate")
    parser.add_argument(
        "--mlflow-tracking-uri", default="http://mlflow:5000", help="MLflow tracking server URI"
    )
    parser.add_argument(
        "--experiment-name", default="metal-defect-detection", help="MLflow experiment name"
    )
    parser.add_argument(
        "--output-dir", default="/opt/models", help="Directory to save trained weights"
    )
    return parser.parse_args()


def train_model(args: argparse.Namespace) -> dict:
    """Train YOLO model and log to MLflow."""
    mlflow.set_tracking_uri(args.mlflow_tracking_uri)
    mlflow.set_experiment(args.experiment_name)

    # Load dataset config to get class names
    with open(args.data_yaml, encoding="utf-8") as f:
        data_cfg = yaml.safe_load(f)
    class_names = data_cfg.get("names", [])
    num_classes = data_cfg.get("nc", len(class_names))

    with mlflow.start_run(run_name=f"yolo_train_{args.epochs}epochs"):
        # Log parameters
        mlflow.log_param("model_base", args.model)
        mlflow.log_param("epochs", args.epochs)
        mlflow.log_param("imgsz", args.imgsz)
        mlflow.log_param("batch", args.batch)
        mlflow.log_param("lr0", args.lr0)
        mlflow.log_param("num_classes", num_classes)
        mlflow.log_param("class_names", class_names)
        mlflow.log_param("data_yaml", str(args.data_yaml))

        # Train
        model = YOLO(args.model)
        results = model.train(
            data=str(args.data_yaml),
            epochs=args.epochs,
            imgsz=args.imgsz,
            batch=args.batch,
            lr0=args.lr0,
            verbose=True,
        )

        # Log metrics from training results
        metrics = results.results_dict
        for key, value in metrics.items():
            if isinstance(value, (int, float)):
                mlflow.log_metric(key, float(value))

        # Save weights
        output_dir = Path(args.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        best_weights = output_dir / "best.pt"
        last_weights = output_dir / "last.pt"

        # ultralytics saves to runs/detect/train/weights/
        runs_dir = Path("runs/detect/train")
        if runs_dir.exists():
            for w in runs_dir.glob("*.pt"):
                dest = output_dir / w.name
                dest.write_bytes(w.read_bytes())
                print(f"Saved weights: {dest}")
                mlflow.log_artifact(str(dest), artifact_path="model_weights")

        # Log model to MLflow
        if best_weights.exists():
            mlflow.log_artifact(str(best_weights), artifact_path="model_weights/best.pt")

        # Log class names as artifact
        classes_file = output_dir / "classes.yaml"
        with open(classes_file, "w", encoding="utf-8") as f:
            yaml.dump({"names": class_names, "nc": num_classes}, f)
        mlflow.log_artifact(str(classes_file), artifact_path="model_config")

        # Register model in MLflow model registry
        model_uri = f"runs:/{mlflow.active_run().info.run_id}/model_weights/best.pt"
        try:
            mlflow.register_model(
                model_uri=model_uri,
                name="metal-defect-yolo",
            )
            print(f"Model registered in MLflow: metal-defect-yolo")
        except Exception as exc:
            print(f"Warning: Could not register model: {exc}")

        print(f"Training complete. Best weights: {best_weights}")
        return {
            "run_id": mlflow.active_run().info.run_id,
            "metrics": {k: float(v) for k, v in metrics.items() if isinstance(v, (int, float))},
        }


def main():
    args = parse_args()
    train_model(args)


if __name__ == "__main__":
    main()

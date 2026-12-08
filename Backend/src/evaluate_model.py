#!/usr/bin/env python3
"""
Model evaluation script for metal defect detection.

Evaluates a trained YOLO model on the validation set,
logs metrics to MLflow, and returns metrics for Airflow XCom.

Usage:
    python evaluate_model.py \
        --data-yaml /opt/unified_dataset/dataset.yaml \
        --mlflow-tracking-uri http://mlflow:5000 \
        --experiment-name metal-defect-detection
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import mlflow
import yaml
from ultralytics import YOLO


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate YOLO model on metal defect dataset")
    parser.add_argument(
        "--data-yaml", required=True, help="Path to dataset.yaml with train/val/test paths"
    )
    parser.add_argument(
        "--weights", default="/opt/models/best.pt", help="Path to trained model weights"
    )
    parser.add_argument(
        "--mlflow-tracking-uri", default="http://mlflow:5000", help="MLflow tracking server URI"
    )
    parser.add_argument(
        "--experiment-name", default="metal-defect-detection", help="MLflow experiment name"
    )
    parser.add_argument("--imgsz", type=int, default=256, help="Image size")
    parser.add_argument("--batch", type=int, default=16, help="Batch size")
    parser.add_argument(
        "--output-metrics", default="/opt/models/eval_metrics.json", help="Output metrics JSON"
    )
    return parser.parse_args()


def evaluate_model(args: argparse.Namespace) -> dict:
    """Evaluate YOLO model and log metrics to MLflow."""
    mlflow.set_tracking_uri(args.mlflow_tracking_uri)
    mlflow.set_experiment(args.experiment_name)

    with mlflow.start_run(run_name=f"yolo_eval_{args.imgsz}"):
        # Log parameters
        mlflow.log_param("weights", str(args.weights))
        mlflow.log_param("data_yaml", str(args.data_yaml))
        mlflow.log_param("imgsz", args.imgsz)
        mlflow.log_param("batch", args.batch)

        # Load dataset config
        with open(args.data_yaml, encoding="utf-8") as f:
            data_cfg = yaml.safe_load(f)
        class_names = data_cfg.get("names", [])
        num_classes = data_cfg.get("nc", len(class_names))
        mlflow.log_param("num_classes", num_classes)
        mlflow.log_param("class_names", class_names)

        # Load model and validate
        model = YOLO(args.weights)
        metrics = model.val(
            data=str(args.data_yaml),
            imgsz=args.imgsz,
            batch=args.batch,
            verbose=True,
        )

        # Extract key metrics
        # ultralytics returns a Metrics object with box, seg, etc.
        metrics_dict = {}
        if hasattr(metrics, "box"):
            m = metrics.box
            metrics_dict = {
                "map50": float(m.map50) if hasattr(m, "map50") else 0.0,
                "map50_95": float(m.map) if hasattr(m, "map") else 0.0,
                "precision": float(m.mp) if hasattr(m, "mp") else 0.0,
                "recall": float(m.mr) if hasattr(m, "mr") else 0.0,
                "f1": float(m.f1) if hasattr(m, "f1") else 0.0,
            }
        else:
            # Fallback: try to get metrics as dict
            metrics_dict = dict(metrics) if isinstance(metrics, dict) else {}

        # Log metrics to MLflow
        for key, value in metrics_dict.items():
            mlflow.log_metric(key, float(value))

        # Save metrics to JSON for Airflow XCom
        output_path = Path(args.output_metrics)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(metrics_dict, indent=2))
        mlflow.log_artifact(str(output_path), artifact_path="evaluation")

        print(f"Evaluation complete. Metrics: {metrics_dict}")
        return metrics_dict


def main():
    args = parse_args()
    evaluate_model(args)


if __name__ == "__main__":
    main()

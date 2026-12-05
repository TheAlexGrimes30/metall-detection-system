"""
Airflow DAG: MLOps pipeline for metal defect detection.

Pipeline:
  1. validate_dataset   - Check integrity of unified_dataset images + labels
  2. preprocess_data    - Run ETL preprocessing (resize, normalize, save .npy)
  3. train_model        - Train YOLO model on unified dataset
  4. evaluate_model     - Evaluate model metrics (mAP, precision, recall)
  5. register_model     - Register model in MLflow if metrics pass threshold

Schedule: weekly (every Monday 02:00)
"""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.operators.python import PythonOperator

# ---------------------------------------------------------------------------
# Default args
# ---------------------------------------------------------------------------
default_args = {
    "owner": "mlops",
    "depends_on_past": False,
    "email_on_failure": True,
    "email_on_retry": False,
    "retries": 1,
    "retry_delay": timedelta(minutes=5),
}

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
UNIFIED_DATASET = "/opt/unified_dataset"
UNIFIED_DATASET_YAML = f"{UNIFIED_DATASET}/dataset.yaml"
DATA_YAML = f"{UNIFIED_DATASET}/dataset.yaml"
BACKEND_DIR = "/opt/airflow"  # mounted from ./Backend

# ---------------------------------------------------------------------------
# Helper: check if a metric passes threshold
# ---------------------------------------------------------------------------
def check_model_metrics(**context) -> bool:
    """Read evaluation metrics from XCom and decide if model should be registered."""
    ti = context["ti"]
    metrics = ti.xcom_pull(task_ids="evaluate_model", key="return_value") or {}
    mAP = metrics.get("map50", 0.0)
    precision = metrics.get("precision", 0.0)
    recall = metrics.get("recall", 0.0)

    mAP_threshold = 0.7
    precision_threshold = 0.6
    recall_threshold = 0.6

    passed = (
        mAP >= mAP_threshold
        and precision >= precision_threshold
        and recall >= recall_threshold
    )
    context["ti"].xcom_push(key="model_registered", value=passed)

    if passed:
        print(f"[register_model] Metrics pass threshold: mAP={mAP:.3f}, precision={precision:.3f}, recall={recall:.3f}")
    else:
        print(f"[register_model] Metrics BELOW threshold: mAP={mAP:.3f} (need >={mAP_threshold}), "
              f"precision={precision:.3f} (need >={precision_threshold}), "
              f"recall={recall:.3f} (need >={recall_threshold})")

    return passed


# ---------------------------------------------------------------------------
# DAG definition
# ---------------------------------------------------------------------------
with DAG(
    dag_id="metal_defect_mlops_pipeline",
    default_args=default_args,
    description="ETL preprocessing + model retraining for metal defect detection",
    schedule_interval="0 2 * * 1",  # every Monday at 02:00
    start_date=datetime(2026, 11, 1),
    catchup=False,
    tags=["mlops", "metal-defect", "yolo", "retraining"],
) as dag:

    # 1. Validate dataset integrity
    validate_dataset = BashOperator(
        task_id="validate_dataset",
        bash_command=(
            "python /opt/airflow/Backend/src/data_preprocessing/check_dataset_integrity.py "
            f"--root {UNIFIED_DATASET} --type unified --strict"
        ),
        doc_md="Validates integrity of unified_dataset: readable images, valid YOLO labels, correct class_ids, no duplicates.",
    )

    # 2. Run ETL preprocessing
    preprocess_data = BashOperator(
        task_id="preprocess_data",
        bash_command=(
            "python /opt/airflow/Backend/src/data_preprocessing/data_preprocessing.py "
            f"--input {UNIFIED_DATASET}/images/train "
            f"--output {UNIFIED_DATASET}/processed/train "
            f"--config {UNIFIED_DATASET}/preprocess_config.yaml"
        ),
        doc_md="Runs ETL preprocessing: resize to 256x256, normalize by dataset mean/std, save .npy files.",
    )

    # 3. Train model
    train_model = BashOperator(
        task_id="train_model",
        bash_command=(
            "python /opt/airflow/Backend/src/train_model.py "
            f"--data-yaml {DATA_YAML} "
            "--epochs 100 --imgsz 256 --batch 16 "
            "--mlflow-tracking-uri http://mlflow:5000 "
            "--experiment-name metal-defect-detection"
        ),
        doc_md="Trains YOLO model on unified dataset, logs metrics to MLflow.",
    )

    # 4. Evaluate model
    evaluate_model = BashOperator(
        task_id="evaluate_model",
        bash_command=(
            "python /opt/airflow/Backend/src/evaluate_model.py "
            f"--data-yaml {DATA_YAML} "
            "--mlflow-tracking-uri http://mlflow:5000 "
            "--experiment-name metal-defect-detection"
        ),
        doc_md="Evaluates trained model on validation set, computes mAP/precision/recall.",
    )

    # 5. Register model in MLflow if metrics pass threshold
    check_metrics = PythonOperator(
        task_id="check_model_metrics",
        python_callable=check_model_metrics,
        provide_context=True,
        doc_md="Checks if evaluation metrics pass thresholds for model registration.",
    )

    # -----------------------------------------------------------------------
    # Dependencies
    # -----------------------------------------------------------------------
    validate_dataset >> preprocess_data >> train_model >> evaluate_model >> check_metrics

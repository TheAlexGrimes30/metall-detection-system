import os
from datetime import datetime, timezone
from urllib.request import urlopen

from airflow.sdk import Param, dag, task

ML_PYTHON = "/opt/ml/bin/python"
ML_ENV = {"PYTHONPATH": "/opt/pipeline"}


@dag(
    dag_id="gc10_training",
    schedule=None,
    start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
    catchup=False,
    max_active_runs=1,
    params={
        "dataset": Param("", type="string", description="Leave empty to download GC10-DET from Kaggle."),
        "model": Param("yolo26", enum=["yolo26", "faster_rcnn"]),
        "epochs": Param(2, type="integer", minimum=1),
        "mode": Param("scratch", enum=["scratch", "pretrained"]),
    },
    tags=["gc10-det", "training"],
)
def gc10_training():
    @task.sensor(poke_interval=10, timeout=300, mode="reschedule")
    def wait_for_mlflow() -> bool:
        tracking_uri = os.environ["MLFLOW_TRACKING_URI"].rstrip("/")
        try:
            with urlopen(f"{tracking_uri}/health", timeout=3) as response:
                return response.status == 200
        except OSError:
            return False

    @task.external_python(python=ML_PYTHON, env_vars=ML_ENV, expect_airflow=False)
    def prepare_dataset(run_key: str, model: str, dataset: str):
        from pipeline import etl

        etl(run_key=run_key, model_id=model, dataset=dataset)

    @task.external_python(python=ML_PYTHON, env_vars=ML_ENV, expect_airflow=False)
    def train_and_evaluate(run_key: str, model: str, epochs: str, mode: str):
        from pipeline import train

        train(run_key=run_key, model_id=model, epochs=int(epochs), mode=mode)

    run_key = "{{ run_id }}"
    model = "{{ params.model }}"
    prepared = prepare_dataset(run_key, model, "{{ params.dataset }}")
    trained = train_and_evaluate(run_key, model, "{{ params.epochs }}", "{{ params.mode }}")
    [prepared, wait_for_mlflow()] >> trained


gc10_training()

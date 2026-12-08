import subprocess
from datetime import datetime, timezone

from airflow.sdk import Param, dag, get_current_context, task


def run_stage(stage: str, *arguments: str):
    context = get_current_context()
    subprocess.run([
        "/opt/ml/bin/python", "/opt/pipeline/pipeline.py", stage,
        "--run-key", context["run_id"], "--model", context["params"]["model"], *arguments,
    ], check=True, cwd="/opt/pipeline")


@dag(
    dag_id="gc10_training",
    schedule=None,
    start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
    catchup=False,
    max_active_runs=1,
    params={
        "dataset": Param("GC10-DET", type="string", minLength=1),
        "model": Param("yolo26", enum=["yolo26", "faster_rcnn", "rfdetr_nano"]),
        "epochs": Param(2, type="integer", minimum=1),
        "mode": Param("scratch", enum=["scratch", "pretrained"]),
    },
    tags=["gc10-det", "training"],
)
def gc10_training():
    @task
    def prepare_dataset():
        run_stage("etl", "--dataset", get_current_context()["params"]["dataset"])

    @task
    def train_and_evaluate():
        params = get_current_context()["params"]
        run_stage("train", "--epochs", str(params["epochs"]), "--mode", params["mode"])

    prepare_dataset() >> train_and_evaluate()


gc10_training()

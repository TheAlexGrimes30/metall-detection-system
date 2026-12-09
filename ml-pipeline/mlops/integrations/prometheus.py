import logging
import os
import time
from contextlib import contextmanager

from prometheus_client import (
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    make_asgi_app,
    push_to_gateway,
)

LOG = logging.getLogger(__name__)


@contextmanager
def measure_stage(stage: str, model: str):
    started = time.monotonic()
    measurements = {}
    success = False
    try:
        yield measurements
        success = True
    finally:
        gateway = os.getenv("PUSHGATEWAY_URL")
        if gateway:
            metrics = {"success": int(success), "duration_seconds": time.monotonic() - started} | measurements
            push_status(gateway, stage, model, metrics)


def push_status(gateway: str, stage: str, model: str, metrics: dict[str, float]):
    registry = CollectorRegistry()
    for name, value in metrics.items():
        Gauge(f"metal_offline_{name}", name.replace("_", " "), registry=registry).set(value)
    try:
        push_to_gateway(
            gateway, job="metal_offline", grouping_key={"model": model, "stage": stage},
            registry=registry, timeout=5,
        )
    except Exception:
        LOG.exception("Unable to publish pipeline metrics")


def mount_inference_metrics(app):
    requests = Counter("metal_inference_requests_total", "Inference calls", ["model", "result"])
    latency = Histogram("metal_inference_seconds", "Inference latency including model loading", ["model"])
    app.mount("/metrics", make_asgi_app())
    return requests, latency

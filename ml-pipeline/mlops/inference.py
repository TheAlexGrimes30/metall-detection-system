import logging
import math
import os
from io import BytesIO
from pathlib import Path
from threading import Lock

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from PIL import Image, ImageOps, UnidentifiedImageError
from prometheus_client import Counter, Histogram, make_asgi_app
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool
from starlette.responses import JSONResponse

from model_store import MODEL_IDS, MODEL_STORE, ModelId, ModelManifest, read_manifest, sha256_file

LOG = logging.getLogger(__name__)
MAX_BYTES = 16 * 1024 * 1024
MAX_PIXELS = 24_000_000
FORM_OVERHEAD = 64 * 1024
REQUESTS = Counter("metal_inference_requests_total", "Inference calls", ["model", "result"])
LATENCY = Histogram("metal_inference_seconds", "Inference latency including model loading", ["model"])
app = FastAPI(title="Metal Detection Inference", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in os.getenv("CORS_ORIGINS", "").split(",") if origin.strip()],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)
app.mount("/metrics", make_asgi_app())


class Detection(BaseModel):
    class_id: int
    class_name: str
    confidence: float
    bbox_xyxy: tuple[float, float, float, float]


class Prediction(BaseModel):
    model_id: ModelId
    model_version: str
    width: int
    height: int
    detections: list[Detection]


class AvailableModel(BaseModel):
    model_id: ModelId
    available: bool
    version: str | None
    class_names: tuple[str, ...]


@app.middleware("http")
async def check_request_size(request: Request, call_next):
    if request.url.path == "/v1/predict":
        length = request.headers.get("content-length")
        if length is None or not length.isascii() or not length.isdecimal():
            return JSONResponse({"detail": "Content-Length is required"}, status_code=411)
        if len(length) > 10 or int(length) > MAX_BYTES + FORM_OVERHEAD:
            return JSONResponse({"detail": "Image upload is too large"}, status_code=413)
    return await call_next(request)


def load_detector(manifest: ModelManifest, weights: Path):
    names = manifest.class_names
    if manifest.model_id == "yolo26":
        from ultralytics import YOLO

        model = YOLO(str(weights), task="detect")
        if tuple(model.names[index] for index in range(len(model.names))) != names:
            raise ValueError("YOLO checkpoint classes do not match the manifest")
        return model
    if manifest.model_id == "faster_rcnn":
        import torch
        from torchvision.models.detection import fasterrcnn_mobilenet_v3_large_320_fpn
        from torchvision.models.detection.faster_rcnn import FastRCNNPredictor

        checkpoint = torch.load(weights, map_location="cpu", weights_only=True)
        if tuple(checkpoint["class_names"]) != names:
            raise ValueError("Faster R-CNN checkpoint classes do not match the manifest")
        model = fasterrcnn_mobilenet_v3_large_320_fpn(
            weights=None, weights_backbone=None, box_score_thresh=0.0,
        )
        features = model.roi_heads.box_predictor.cls_score.in_features
        model.roi_heads.box_predictor = FastRCNNPredictor(features, len(names) + 1)
        model.load_state_dict(checkpoint["model"])
        return model.eval()

    from rfdetr import RFDETRNano

    architecture = manifest.rfdetr_architecture
    if architecture is None:
        raise ValueError("RF-DETR architecture is missing from the manifest")
    model = RFDETRNano.from_checkpoint(weights, device="cpu", **architecture.model_dump())
    if type(model) is not RFDETRNano or tuple(model.class_names) != names:
        raise ValueError("RF-DETR checkpoint architecture or classes do not match the manifest")
    return model


def detect(model_id: str, model, image: Image.Image, threshold: float):
    if model_id == "yolo26":
        boxes = model.predict(image, conf=threshold, device="cpu", verbose=False)[0].boxes
        return zip(boxes.xyxy.tolist(), boxes.cls.tolist(), boxes.conf.tolist(), strict=True)
    if model_id == "faster_rcnn":
        import torch
        from torchvision.transforms.functional import to_tensor

        with torch.inference_mode():
            result = model([to_tensor(image)])[0]
        labels = result["labels"].sub(1).tolist()
        return zip(result["boxes"].tolist(), labels, result["scores"].tolist(), strict=True)
    result = model.predict(image, threshold=threshold)
    return zip(result.xyxy, result.class_id, result.confidence, strict=True)


def decode_image(data: bytes) -> Image.Image:
    try:
        with Image.open(BytesIO(data), formats=["JPEG", "PNG", "WEBP", "BMP", "TIFF"]) as image:
            if image.width * image.height > MAX_PIXELS:
                raise HTTPException(413, "Decoded image is too large")
            return ImageOps.exif_transpose(image).convert("RGB")
    except Image.DecompressionBombError as error:
        raise HTTPException(413, "Decoded image is too large") from error
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError) as error:
        raise HTTPException(422, "Unable to decode the image") from error


# One worker shares the detector cache and serializes CPU inference and reloads.
detector_lock = Lock()
detectors = {}


def predict(manifest: ModelManifest, image: Image.Image, threshold: float) -> Prediction:
    model_id = manifest.model_id
    width, height = image.size
    detections = []
    with detector_lock:
        cached = detectors.get(model_id)
        if cached is None or cached[0] != manifest:
            path = manifest.weights_path(MODEL_STORE)
            if sha256_file(path) != manifest.sha256:
                raise ValueError("Checkpoint SHA-256 mismatch")
            cached = (manifest, load_detector(manifest, path))
            detectors[model_id] = cached
        for box, class_id, confidence in detect(model_id, cached[1], image, threshold):
            class_id, confidence = int(class_id), float(confidence)
            if not (0 <= class_id < len(manifest.class_names) and threshold <= confidence <= 1):
                continue
            coords = tuple(map(float, box))
            if not all(map(math.isfinite, coords)):
                continue
            left, top, right, bottom = (
                min(max(value, 0), limit) for value, limit in zip(coords, (width, height) * 2, strict=True)
            )
            if right > left and bottom > top:
                detections.append(Detection(
                    class_id=class_id,
                    class_name=manifest.class_names[class_id],
                    confidence=confidence,
                    bbox_xyxy=(left, top, right, bottom),
                ))
    return Prediction(model_id=model_id, model_version=manifest.version,
                      width=width, height=height, detections=detections)


@app.get("/health/live")
def live() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/v1/models")
def models() -> list[AvailableModel]:
    result = []
    for model_id in MODEL_IDS:
        try:
            manifest = read_manifest(MODEL_STORE, model_id)
        except (OSError, ValueError):
            LOG.exception("Unable to read manifest for %s", model_id)
            manifest = None
        result.append(AvailableModel(
            model_id=model_id, available=manifest is not None,
            version=manifest.version if manifest else None,
            class_names=manifest.class_names if manifest else (),
        ))
    return result


@app.post("/v1/predict")
async def predict_image(
    model_id: ModelId = Form(),
    image: UploadFile = File(),
    threshold: float = Form(default=0.25, ge=0, le=1),
) -> Prediction:
    try:
        with LATENCY.labels(model_id).time():
            manifest = read_manifest(MODEL_STORE, model_id)
            if manifest is None:
                raise HTTPException(503, "No checkpoint has been published for this model")
            data = await image.read(MAX_BYTES + 1)
            if len(data) > MAX_BYTES:
                raise HTTPException(413, "Image upload is too large")
            decoded = await run_in_threadpool(decode_image, data)
            response = await run_in_threadpool(predict, manifest, decoded, threshold)
    except HTTPException as error:
        REQUESTS.labels(model_id, str(error.status_code)).inc()
        raise
    except Exception as error:
        REQUESTS.labels(model_id, "503").inc()
        LOG.exception("Inference failed for %s", model_id)
        raise HTTPException(503, "Model could not process the request") from error
    REQUESTS.labels(model_id, "200").inc()
    return response

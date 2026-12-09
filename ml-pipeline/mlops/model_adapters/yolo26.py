from pathlib import Path

from PIL import Image

from model_store import ModelManifest


def load(manifest: ModelManifest, weights: Path):
    from ultralytics import YOLO

    model = YOLO(str(weights), task="detect")
    if tuple(model.names[index] for index in range(len(model.names))) != manifest.class_names:
        raise ValueError("YOLO checkpoint classes do not match the manifest")
    return model


def predict(model, image: Image.Image, threshold: float):
    boxes = model.predict(image, conf=threshold, device="cpu", verbose=False)[0].boxes
    return zip(boxes.xyxy.tolist(), boxes.cls.tolist(), boxes.conf.tolist(), strict=True)

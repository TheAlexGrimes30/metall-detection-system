from pathlib import Path

from PIL import Image

from model_store import ModelManifest


def load(manifest: ModelManifest, weights: Path):
    import torch
    from torchvision.models.detection import fasterrcnn_mobilenet_v3_large_320_fpn
    from torchvision.models.detection.faster_rcnn import FastRCNNPredictor

    checkpoint = torch.load(weights, map_location="cpu", weights_only=True)
    if tuple(checkpoint["class_names"]) != manifest.class_names:
        raise ValueError("Faster R-CNN checkpoint classes do not match the manifest")
    model = fasterrcnn_mobilenet_v3_large_320_fpn(
        weights=None, weights_backbone=None, box_score_thresh=0.0,
    )
    features = model.roi_heads.box_predictor.cls_score.in_features
    model.roi_heads.box_predictor = FastRCNNPredictor(features, len(manifest.class_names) + 1)
    model.load_state_dict(checkpoint["model"])
    return model.eval()


def predict(model, image: Image.Image, _threshold: float):
    import torch
    from torchvision.transforms.functional import to_tensor

    with torch.inference_mode():
        result = model([to_tensor(image)])[0]
    labels = result["labels"].sub(1).tolist()
    return zip(result["boxes"].tolist(), labels, result["scores"].tolist(), strict=True)

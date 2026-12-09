from . import faster_rcnn, yolo26

ADAPTERS = {
    "yolo26": yolo26,
    "faster_rcnn": faster_rcnn,
}

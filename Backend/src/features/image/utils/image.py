from io import BytesIO
from typing import BinaryIO

from PIL import Image

from ....shared.dependency.settings.classes import StorageSettings

# BEGIN: upload preprocessing
import cv2
import numpy as np

from ....data_preprocessing.Images_preprocessing import preprocess_image
# END: upload preprocessing

ALLOWED_FORMATS = ('JPEG', 'BMP', 'PNG')


def read_image(
    file: BinaryIO,
    settings: StorageSettings,
) -> BytesIO | None:
    try:
        with Image.open(file, formats=ALLOWED_FORMATS) as image:
            if image.width * image.height > settings.max_image_pixels:
                return None
            image.load()
    except (OSError, ValueError, Image.DecompressionBombError):
        return None
    finally:
        file.seek(0)
    return BytesIO(file.read())


__all__ = ['read_image']


# BEGIN: upload preprocessing
def preprocess_upload(data: BytesIO) -> BytesIO | None:
    try:
        image = cv2.imdecode(np.frombuffer(data.getbuffer(), dtype=np.uint8), cv2.IMREAD_COLOR)
        if image is None:
            return None
        processed = preprocess_image(image)
    except (cv2.error, ValueError):
        return None

    output = BytesIO()
    np.save(output, processed, allow_pickle=False)
    output.seek(0)
    return output
# END: upload preprocessing

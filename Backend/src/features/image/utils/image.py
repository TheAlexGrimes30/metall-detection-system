from io import BytesIO
from typing import BinaryIO

from PIL import Image

from ....shared.dependency.settings.classes import StorageSettings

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

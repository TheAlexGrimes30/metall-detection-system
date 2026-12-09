import os

from pydantic import BaseModel

SETTINGS = BaseModel(root_path=os.getenv('STORAGE.ROOT_PATH', ''))



# SETTINGS: dict[str, str] = {
    # 'storage.root_path': os.getenv('STORAGE.ROOT_PATH', '')
# }

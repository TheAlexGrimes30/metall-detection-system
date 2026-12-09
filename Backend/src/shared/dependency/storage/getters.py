from ...storage.local import LocalFileStorage
from ...storage.meta import FileStorage
from ..settings import StorageSettingsDependency


def get_file_storage(settings: StorageSettingsDependency) -> FileStorage:
    return LocalFileStorage(root=settings.path)

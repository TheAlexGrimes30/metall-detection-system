from uuid import UUID


def is_uuid4(s: str) -> bool:
    try:
        return UUID(s).version == 4
    except ValueError:
        return False

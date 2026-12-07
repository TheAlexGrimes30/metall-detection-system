from ..dependency.session import SessionDependency


class Repository:
    _session: SessionDependency

    def __init__(self, session: SessionDependency):
        self._session = session

__all__ = ['Repository']

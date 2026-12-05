class AuthServiceException(Exception):
    pass


class AuthServiceInvalidTokenException(AuthServiceException):
    pass


class AuthServiceInvalidUserException(AuthServiceException):
    pass


class AuthServiceUnknownUserException(AuthServiceException):
    pass


__all__ = [
    'AuthServiceInvalidTokenException',
    'AuthServiceInvalidUserException',
    'AuthServiceUnknownUserException',
]

class AppError(Exception):
    def __init__(self, code: str, message: str, status: int) -> None:
        super().__init__(message)
        self.code = code
        self.status = status


def unauthorized() -> AppError:
    return AppError("unauthenticated", "A valid access token is required.", 401)


def forbidden() -> AppError:
    return AppError("forbidden", "The requested operation is not permitted.", 403)

"""Erros de domínio. Os services lançam; um handler em main.py converte em HTTP."""


class AppError(Exception):
    status_code = 400

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class NotFound(AppError):
    status_code = 404


class Conflict(AppError):
    status_code = 409


class Forbidden(AppError):
    status_code = 403


class InvalidInput(AppError):
    status_code = 422


class PayloadTooLarge(AppError):
    status_code = 413


class PasswordRequiredError(AppError):
    """PDF protegido: o frontend pede a senha ao usuário (HTTP 423)."""

    status_code = 423

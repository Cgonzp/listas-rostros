"""Errores previsibles de los casos de uso."""


class DomainError(Exception):
    """Error de dominio serializable por la capa HTTP."""

    status_code = 400

    def __init__(self, detail: str, *, status_code: int | None = None) -> None:
        super().__init__(detail)
        self.detail = detail
        if status_code is not None:
            self.status_code = status_code


class AuthError(DomainError):
    """Credenciales ausentes o inválidas."""

    status_code = 401


class PermissionDenied(DomainError):
    """El usuario no tiene permiso para el recurso."""

    status_code = 403


class ResourceNotFound(DomainError):
    """El recurso no existe o no es visible para el actor."""

    status_code = 404


class Conflict(DomainError):
    """La operación entra en conflicto con una restricción."""

    status_code = 409


class AccountLocked(DomainError):
    """Cuenta temporalmente bloqueada."""

    status_code = 423


class TooManyAttempts(DomainError):
    """Se agotó el límite de intentos de autenticación."""

    status_code = 429

    def __init__(self, detail: str, retry_after: int) -> None:
        super().__init__(detail)
        self.retry_after = retry_after


class NoFaceDetectedError(DomainError):
    """La imagen no contiene un rostro detectable con confianza suficiente."""

    status_code = 422


class MultipleFacesDetectedError(DomainError):
    """La imagen contiene más de un rostro detectable."""

    status_code = 422

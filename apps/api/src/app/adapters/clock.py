"""Puerto de reloj y adaptadores real y determinista."""

from datetime import UTC, datetime, timedelta
from typing import Protocol


class Clock(Protocol):
    """Fuente inyectable de tiempo UTC."""

    def now(self) -> datetime:
        """Devuelve la hora actual con zona horaria."""


class SystemClock:
    """Reloj del sistema en UTC."""

    def now(self) -> datetime:
        return datetime.now(UTC)


class FakeClock:
    """Reloj ajustable para pruebas deterministas."""

    def __init__(self, current: datetime) -> None:
        if current.tzinfo is None:
            raise ValueError("FakeClock requiere una fecha con zona horaria")
        self._current = current

    def now(self) -> datetime:
        return self._current

    def advance(self, duration: timedelta) -> None:
        self._current += duration

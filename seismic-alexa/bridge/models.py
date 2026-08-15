"""Modelos de entrada/salida del puente."""

from __future__ import annotations

import time
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class Severity(str, Enum):
    """Nivel de la alerta.

    Google Android Earthquake Alerts emite dos niveles:
      - "Be Aware" / "Ten cuidado": sacudida ligera esperada.
      - "Take Action" / "Protégete": sacudida fuerte, alerta a pantalla completa.
    """

    ACTION = "action"
    AWARE = "aware"
    UNKNOWN = "unknown"


class Alert(BaseModel):
    """Alerta cruda tal como la envía el teléfono."""

    # Paquete Android que emitió la notificación (com.google.android.gms, etc.).
    source: str = Field(default="", max_length=200)
    title: str = Field(default="", max_length=500)
    text: str = Field(default="", max_length=2000)
    severity: Severity = Severity.UNKNOWN
    # Clave estable de la notificación; se usa para deduplicar.
    key: Optional[str] = Field(default=None, max_length=300)
    # Epoch en milisegundos, según el teléfono.
    posted_at: Optional[int] = None
    # Marca las pruebas manuales para no confundirlas con sismos reales.
    test: bool = False

    def age_seconds(self, now: Optional[float] = None) -> float:
        """Antigüedad de la alerta. 0 si el teléfono no mandó timestamp."""
        if not self.posted_at:
            return 0.0
        now = now if now is not None else time.time()
        return max(0.0, now - (self.posted_at / 1000.0))


class AnnouncerResult(BaseModel):
    name: str
    ok: bool
    detail: str = ""
    elapsed_ms: int = 0


class AlertResponse(BaseModel):
    accepted: bool
    reason: str = ""
    phrase: str = ""
    results: list[AnnouncerResult] = Field(default_factory=list)

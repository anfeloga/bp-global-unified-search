"""Deduplicación de alertas.

Un mismo sismo llega varias veces: Android actualiza la notificación conforme
refina la magnitud, y si el usuario tiene varias apps sísmicas instaladas cada
una emite la suya. Sin este filtro el Echo repetiría el anuncio media docena de
veces encimadas.
"""

from __future__ import annotations

import hashlib
import re
import threading
import time
from typing import Dict, Optional

from models import Alert


def _fingerprint(alert: Alert) -> str:
    """Huella del evento, no de la notificación.

    Se ignoran los dígitos del texto para que "magnitud 6.0" y la corrección
    posterior "magnitud 6.2" del mismo sismo cuenten como un solo evento.
    """
    if alert.key:
        base = alert.key
    else:
        blob = f"{alert.source}|{alert.title}|{alert.text}".lower()
        base = re.sub(r"\d+([.,]\d+)?", "#", blob)
    return hashlib.sha256(base.encode("utf-8")).hexdigest()[:32]


class Deduper:
    """Caché de huellas con expiración por tiempo. Seguro entre hilos."""

    def __init__(self, ttl_seconds: int = 90) -> None:
        self.ttl = max(0, ttl_seconds)
        self._seen: Dict[str, float] = {}
        self._lock = threading.Lock()

    def check(self, alert: Alert, now: Optional[float] = None) -> bool:
        """True si la alerta es nueva (hay que anunciarla), False si es repetida."""
        if self.ttl == 0:
            return True
        now = now if now is not None else time.monotonic()
        key = _fingerprint(alert)
        with self._lock:
            self._purge(now)
            if key in self._seen:
                return False
            self._seen[key] = now
            return True

    def _purge(self, now: float) -> None:
        expired = [k for k, seen_at in self._seen.items() if now - seen_at > self.ttl]
        for key in expired:
            del self._seen[key]

    def clear(self) -> None:
        with self._lock:
            self._seen.clear()

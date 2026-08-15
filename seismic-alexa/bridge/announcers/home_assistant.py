"""Anuncio hablado vía Home Assistant + Alexa Media Player.

Es el único camino que dice la magnitud y el lugar reales. Alexa Media Player
usa la API interna de Amazon (la misma que la app), así que puede romperse
cuando Amazon cambia el login; por eso conviene tener el anunciador de rutina
configurado en paralelo como respaldo.
"""

from __future__ import annotations

import asyncio
import logging
import unicodedata

import httpx

from announcers.base import Announcer
from config import HomeAssistantConfig
from models import Severity

log = logging.getLogger(__name__)


class HomeAssistantAnnouncer(Announcer):
    name = "homeassistant"

    def __init__(self, cfg: HomeAssistantConfig) -> None:
        self.cfg = cfg

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self.cfg.token}",
            "Content-Type": "application/json",
        }

    def _service_url(self, service: str) -> str:
        return f"{self.cfg.url}/api/services/{service.strip('/')}"

    async def announce(self, client: httpx.AsyncClient, phrase: str, severity: Severity) -> str:
        if self.cfg.force_volume > 0:
            # Un anuncio a volumen 2 no despierta a nadie. Se hace en paralelo
            # para no retrasar el anuncio si el media_player tarda en responder.
            asyncio.create_task(self._raise_volume(client))

        payload = {
            "message": phrase,
            "target": self.cfg.targets,
            "data": {"type": self.cfg.announce_type},
        }
        response = await client.post(
            self._service_url(self.cfg.service),
            headers=self._headers(),
            json=payload,
        )
        response.raise_for_status()
        return f"anunciado en {', '.join(self.cfg.targets)}"

    async def _raise_volume(self, client: httpx.AsyncClient) -> None:
        """Sube el volumen de los Echo objetivo. Los errores no son fatales."""
        try:
            entities = [
                f"media_player.{_slug(target)}" for target in self.cfg.targets
            ]
            await client.post(
                self._service_url("media_player/volume_set"),
                headers=self._headers(),
                json={
                    "entity_id": entities,
                    "volume_level": min(100, self.cfg.force_volume) / 100.0,
                },
            )
        except Exception as exc:  # noqa: BLE001 - subir volumen nunca debe abortar el aviso
            log.warning("no se pudo ajustar el volumen: %s", exc)


def _slug(name: str) -> str:
    """"Echo Dot Recámara" -> "echo_dot_recamara", como HA nombra la entidad."""
    # HA quita los acentos al generar el entity_id, así que aquí también.
    normalized = unicodedata.normalize("NFKD", name)
    normalized = "".join(c for c in normalized if not unicodedata.combining(c))
    out = []
    for char in normalized.lower().strip():
        if char.isalnum():
            out.append(char)
        elif out and out[-1] != "_":
            out.append("_")
    return "".join(out).strip("_")

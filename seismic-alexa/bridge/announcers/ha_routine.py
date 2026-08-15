"""Dispara una Rutina de Alexa encendiendo un dispositivo virtual.

Camino soportado oficialmente por Amazon: la Rutina se crea en la app Alexa con
el disparador "Dispositivo inteligente -> se enciende" y la acción "Alexa dice".
El texto que se escucha es el que se escribió en la Rutina —fijo, sin magnitud—
pero a cambio no depende de credenciales no oficiales.

Tras encender el interruptor hay que apagarlo para poder rearmar la Rutina en el
siguiente sismo; eso ocurre en segundo plano para no retrasar la respuesta.
"""

from __future__ import annotations

import asyncio
import logging

import httpx

from announcers.base import Announcer
from config import HomeAssistantRoutineConfig
from models import Severity

log = logging.getLogger(__name__)


class HomeAssistantRoutineAnnouncer(Announcer):
    name = "routine"

    def __init__(self, cfg: HomeAssistantRoutineConfig) -> None:
        self.cfg = cfg

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self.cfg.token}",
            "Content-Type": "application/json",
        }

    def _domain(self) -> str:
        """input_boolean.alerta -> input_boolean; switch.alerta -> switch."""
        return self.cfg.entity_id.split(".", 1)[0]

    async def _set_state(self, client: httpx.AsyncClient, on: bool) -> None:
        action = "turn_on" if on else "turn_off"
        response = await client.post(
            f"{self.cfg.url}/api/services/{self._domain()}/{action}",
            headers=self._headers(),
            json={"entity_id": self.cfg.entity_id},
        )
        response.raise_for_status()

    async def announce(self, client: httpx.AsyncClient, phrase: str, severity: Severity) -> str:
        await self._set_state(client, True)
        asyncio.create_task(self._rearm(client))
        return f"rutina disparada vía {self.cfg.entity_id}"

    async def _rearm(self, client: httpx.AsyncClient) -> None:
        try:
            await asyncio.sleep(self.cfg.reset_after)
            await self._set_state(client, False)
        except Exception as exc:  # noqa: BLE001 - el anuncio ya se emitió
            log.warning("no se pudo rearmar %s: %s", self.cfg.entity_id, exc)

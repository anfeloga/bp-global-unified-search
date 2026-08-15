"""Skill "Notify Me" — respaldo, no canal principal.

Importante: NO lee el mensaje en voz alta. El Echo enciende el aro amarillo y
dice "tienes una notificación nueva"; el texto sólo se escucha si se le pide
("Alexa, lee mis notificaciones"). Para un sismo eso llega tarde, así que este
anunciador vale como respaldo cuando los otros dos fallan.
"""

from __future__ import annotations

import re

import httpx

from announcers.base import Announcer
from config import NotifyMeConfig
from models import Severity


class NotifyMeAnnouncer(Announcer):
    name = "notifyme"

    def __init__(self, cfg: NotifyMeConfig) -> None:
        self.cfg = cfg

    async def announce(self, client: httpx.AsyncClient, phrase: str, severity: Severity) -> str:
        response = await client.post(
            self.cfg.endpoint,
            json={"notification": _strip_ssml(phrase), "accessCode": self.cfg.access_code},
        )
        response.raise_for_status()
        return "notificación encolada en Notify Me"


def _strip_ssml(phrase: str) -> str:
    """Notify Me muestra texto plano; el SSML se vería como etiquetas sueltas."""
    return re.sub(r"\s{2,}", " ", re.sub(r"<[^>]+>", " ", phrase)).strip()

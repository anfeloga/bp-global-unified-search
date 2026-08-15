"""Registro de anunciadores disponibles."""

from __future__ import annotations

from typing import List

from announcers.base import Announcer
from announcers.ha_routine import HomeAssistantRoutineAnnouncer
from announcers.home_assistant import HomeAssistantAnnouncer
from announcers.notify_me import NotifyMeAnnouncer
from config import Config

__all__ = [
    "Announcer",
    "HomeAssistantAnnouncer",
    "HomeAssistantRoutineAnnouncer",
    "NotifyMeAnnouncer",
    "build_announcers",
]


def build_announcers(cfg: Config) -> List[Announcer]:
    """Instancia los anunciadores activos, en el orden configurado."""
    factories = {
        "homeassistant": lambda: HomeAssistantAnnouncer(cfg.home_assistant),
        "routine": lambda: HomeAssistantRoutineAnnouncer(cfg.ha_routine),
        "notifyme": lambda: NotifyMeAnnouncer(cfg.notify_me),
    }
    return [factories[name]() for name in cfg.active_announcers() if name in factories]

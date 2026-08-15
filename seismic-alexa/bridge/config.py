"""Configuración del puente, leída desde variables de entorno / .env."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import List

try:  # Cargar .env es una comodidad para correr sin Docker, no un requisito.
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # pragma: no cover
    pass


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def _env_list(name: str, default: str = "") -> List[str]:
    raw = _env(name, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


def _env_int(name: str, default: int) -> int:
    try:
        return int(_env(name) or default)
    except ValueError:
        return default


def _env_bool(name: str, default: bool = False) -> bool:
    raw = _env(name).lower()
    if not raw:
        return default
    return raw in {"1", "true", "yes", "si", "sí", "on"}


@dataclass
class HomeAssistantConfig:
    """Anuncio hablado vía la integración Alexa Media Player de Home Assistant."""

    url: str = field(default_factory=lambda: _env("HA_URL").rstrip("/"))
    token: str = field(default_factory=lambda: _env("HA_TOKEN"))
    # Servicio notify creado por Alexa Media Player. Formato "dominio/servicio".
    service: str = field(default_factory=lambda: _env("HA_NOTIFY_SERVICE", "notify/alexa_media"))
    # Nombres de los dispositivos tal como aparecen en la app Alexa ("Echo Dot").
    targets: List[str] = field(default_factory=lambda: _env_list("HA_TARGETS"))
    # "announce" suena el tono de anuncio antes de hablar; "tts" habla directo.
    announce_type: str = field(default_factory=lambda: _env("HA_ANNOUNCE_TYPE", "announce"))
    # Sube el volumen del Echo antes de anunciar (0-100). 0 = no tocar el volumen.
    force_volume: int = field(default_factory=lambda: _env_int("HA_FORCE_VOLUME", 0))

    @property
    def enabled(self) -> bool:
        return bool(self.url and self.token and self.targets)


@dataclass
class HomeAssistantRoutineConfig:
    """Dispara una Rutina de Alexa encendiendo un dispositivo virtual.

    Es el único camino 100% soportado por Amazon: la Rutina se configura en la
    app Alexa con el disparador "cuando este dispositivo se encienda" y la
    acción "Alexa dice ...". El texto es fijo (no lleva la magnitud), pero no
    depende de APIs no oficiales y no se rompe cuando Amazon cambia el login.
    """

    url: str = field(default_factory=lambda: _env("HA_URL").rstrip("/"))
    token: str = field(default_factory=lambda: _env("HA_TOKEN"))
    entity_id: str = field(default_factory=lambda: _env("HA_ROUTINE_ENTITY"))
    # Segundos antes de volver a apagar el interruptor para poder rearmarlo.
    reset_after: float = field(default_factory=lambda: float(_env_int("HA_ROUTINE_RESET_AFTER", 8)))

    @property
    def enabled(self) -> bool:
        return bool(self.url and self.token and self.entity_id)


@dataclass
class NotifyMeConfig:
    """Skill gratuita "Notify Me". OJO: no habla el mensaje, sólo avisa.

    El Echo enciende el aro amarillo y dice "tienes una notificación nueva".
    Sirve como respaldo, no como canal principal para un sismo.
    """

    access_code: str = field(default_factory=lambda: _env("NOTIFYME_ACCESS_CODE"))
    endpoint: str = field(
        default_factory=lambda: _env("NOTIFYME_ENDPOINT", "https://api.notifymyecho.com/v1/NotifyMe")
    )

    @property
    def enabled(self) -> bool:
        return bool(self.access_code)


@dataclass
class Config:
    # Secreto compartido con la app Android. Obligatorio.
    alert_token: str = field(default_factory=lambda: _env("ALERT_TOKEN"))
    # Anunciadores activos, en orden. Vacío = se activan los que estén configurados.
    announcers: List[str] = field(default_factory=lambda: _env_list("ANNOUNCERS"))
    # Veces que se repite la frase dentro del mismo anuncio.
    repeat: int = field(default_factory=lambda: _env_int("REPEAT", 2))
    # Ventana en segundos para descartar avisos duplicados del mismo sismo.
    dedup_ttl: int = field(default_factory=lambda: _env_int("DEDUP_TTL", 90))
    # Descarta alertas cuyo timestamp del teléfono sea más viejo que esto.
    max_age_seconds: int = field(default_factory=lambda: _env_int("MAX_AGE_SECONDS", 120))
    # Envuelve el texto en SSML (pausas + énfasis). Requiere announce_type compatible.
    use_ssml: bool = field(default_factory=lambda: _env_bool("USE_SSML", False))
    http_timeout: float = field(default_factory=lambda: float(_env_int("HTTP_TIMEOUT", 8)))
    log_level: str = field(default_factory=lambda: _env("LOG_LEVEL", "INFO").upper())

    home_assistant: HomeAssistantConfig = field(default_factory=HomeAssistantConfig)
    ha_routine: HomeAssistantRoutineConfig = field(default_factory=HomeAssistantRoutineConfig)
    notify_me: NotifyMeConfig = field(default_factory=NotifyMeConfig)

    def active_announcers(self) -> List[str]:
        """Nombres de anunciadores a usar, ya filtrados por configuración válida."""
        available = {
            "homeassistant": self.home_assistant.enabled,
            "routine": self.ha_routine.enabled,
            "notifyme": self.notify_me.enabled,
        }
        if self.announcers:
            return [name for name in self.announcers if available.get(name)]
        return [name for name, ok in available.items() if ok]


def load_config() -> Config:
    return Config()

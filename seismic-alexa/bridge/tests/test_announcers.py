"""Pruebas de los anunciadores contra un Home Assistant / Notify Me simulados.

Lo que se verifica aquí es la forma exacta del payload: es la parte que más
fácil se rompe en silencio, porque un JSON mal armado devuelve 200 y el Echo
simplemente no dice nada.
"""

import asyncio

import httpx
import pytest

from announcers import build_announcers
from announcers.ha_routine import HomeAssistantRoutineAnnouncer
from announcers.home_assistant import HomeAssistantAnnouncer, _slug
from announcers.notify_me import NotifyMeAnnouncer
from config import Config, HomeAssistantConfig, HomeAssistantRoutineConfig, NotifyMeConfig
from models import Severity


def _capturador():
    """Transporte httpx que guarda las peticiones y siempre responde 200."""
    llamadas = []

    def handler(request: httpx.Request) -> httpx.Response:
        llamadas.append(request)
        return httpx.Response(200, json={"ok": True})

    return llamadas, httpx.MockTransport(handler)


def _ha_cfg(**kwargs) -> HomeAssistantConfig:
    cfg = HomeAssistantConfig(
        url="http://ha.local:8123",
        token="token-ha",
        service="notify/alexa_media",
        targets=["Echo Dot"],
        announce_type="announce",
        force_volume=0,
    )
    for key, value in kwargs.items():
        setattr(cfg, key, value)
    return cfg


@pytest.mark.parametrize(
    "nombre,esperado",
    [
        ("Echo Dot", "echo_dot"),
        ("Echo Dot Recámara", "echo_dot_recamara"),
        ("  Echo  Dot  ", "echo_dot"),
    ],
)
def test_slug_de_entidad(nombre, esperado):
    assert _slug(nombre) == esperado


def test_home_assistant_llama_al_servicio_notify_con_el_payload_correcto():
    llamadas, transporte = _capturador()
    anunciador = HomeAssistantAnnouncer(_ha_cfg())

    async def run():
        async with httpx.AsyncClient(transport=transporte) as client:
            return await anunciador.announce(client, "Alerta sísmica", Severity.ACTION)

    detalle = asyncio.run(run())

    assert "Echo Dot" in detalle
    assert len(llamadas) == 1
    peticion = llamadas[0]
    assert str(peticion.url) == "http://ha.local:8123/api/services/notify/alexa_media"
    assert peticion.headers["authorization"] == "Bearer token-ha"
    import json

    cuerpo = json.loads(peticion.content)
    assert cuerpo == {
        "message": "Alerta sísmica",
        "target": ["Echo Dot"],
        "data": {"type": "announce"},
    }


def test_home_assistant_sube_el_volumen_cuando_esta_configurado():
    llamadas, transporte = _capturador()
    anunciador = HomeAssistantAnnouncer(_ha_cfg(force_volume=70))

    async def run():
        async with httpx.AsyncClient(transport=transporte) as client:
            await anunciador.announce(client, "Alerta sísmica", Severity.ACTION)
            # El ajuste de volumen va en una tarea aparte para no frenar el aviso.
            await asyncio.sleep(0)
            await asyncio.sleep(0)

    asyncio.run(run())

    rutas = [peticion.url.path for peticion in llamadas]
    assert "/api/services/media_player/volume_set" in rutas
    import json

    volumen = next(
        json.loads(p.content) for p in llamadas if p.url.path.endswith("volume_set")
    )
    assert volumen == {"entity_id": ["media_player.echo_dot"], "volume_level": 0.7}


def test_home_assistant_propaga_el_error_http():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"message": "unauthorized"})

    anunciador = HomeAssistantAnnouncer(_ha_cfg())

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            await anunciador.announce(client, "Alerta", Severity.AWARE)

    with pytest.raises(httpx.HTTPStatusError):
        asyncio.run(run())


def test_rutina_enciende_y_luego_apaga_el_interruptor():
    llamadas, transporte = _capturador()
    cfg = HomeAssistantRoutineConfig(
        url="http://ha.local:8123",
        token="token-ha",
        entity_id="input_boolean.alerta_sismica",
        reset_after=0.01,
    )
    anunciador = HomeAssistantRoutineAnnouncer(cfg)

    async def run():
        async with httpx.AsyncClient(transport=transporte) as client:
            await anunciador.announce(client, "no se usa", Severity.ACTION)
            await asyncio.sleep(0.05)  # deja correr el rearme

    asyncio.run(run())

    rutas = [peticion.url.path for peticion in llamadas]
    assert rutas == [
        "/api/services/input_boolean/turn_on",
        "/api/services/input_boolean/turn_off",
    ]


def test_notify_me_manda_texto_plano_sin_ssml():
    llamadas, transporte = _capturador()
    anunciador = NotifyMeAnnouncer(NotifyMeConfig(access_code="abc123"))

    async def run():
        async with httpx.AsyncClient(transport=transporte) as client:
            await anunciador.announce(
                client, '<speak><prosody rate="105%">Alerta sísmica</prosody></speak>', Severity.AWARE
            )

    asyncio.run(run())

    import json

    cuerpo = json.loads(llamadas[0].content)
    assert cuerpo["accessCode"] == "abc123"
    assert cuerpo["notification"] == "Alerta sísmica"
    assert "<" not in cuerpo["notification"]


def test_solo_se_construyen_los_anunciadores_configurados():
    cfg = Config(
        alert_token="x",
        announcers=[],
        home_assistant=_ha_cfg(),
        ha_routine=HomeAssistantRoutineConfig(url="", token="", entity_id=""),
        notify_me=NotifyMeConfig(access_code=""),
    )
    assert [a.name for a in build_announcers(cfg)] == ["homeassistant"]


def test_el_orden_configurado_se_respeta():
    cfg = Config(
        alert_token="x",
        announcers=["notifyme", "homeassistant"],
        home_assistant=_ha_cfg(),
        ha_routine=HomeAssistantRoutineConfig(url="", token="", entity_id=""),
        notify_me=NotifyMeConfig(access_code="abc"),
    )
    assert [a.name for a in build_announcers(cfg)] == ["notifyme", "homeassistant"]

"""Pruebas del endpoint HTTP del puente."""

import time

import pytest
from fastapi.testclient import TestClient

import main
from announcers.base import Announcer
from models import Severity

TOKEN = "secreto-de-prueba"


class AnunciadorFalso(Announcer):
    name = "falso"

    def __init__(self, falla: bool = False) -> None:
        self.falla = falla
        self.frases: list[str] = []

    async def announce(self, client, phrase: str, severity: Severity) -> str:
        if self.falla:
            raise RuntimeError("Echo inalcanzable")
        self.frases.append(phrase)
        return "ok"


@pytest.fixture
def cliente():
    with TestClient(main.app) as client:
        original = main.announcers
        main.deduper.clear()
        yield client
        main.announcers = original


@pytest.fixture
def falso(cliente):
    anunciador = AnunciadorFalso()
    main.announcers = [anunciador]
    return anunciador


def _payload(**kwargs) -> dict:
    base = {
        "source": "com.google.android.gms",
        "title": "Alerta de terremoto",
        "text": "Sismo de magnitud 6.1 cerca de Acapulco",
        "severity": "action",
    }
    base.update(kwargs)
    return base


def test_sin_token_responde_401(cliente):
    respuesta = cliente.post("/alert", json=_payload())
    assert respuesta.status_code == 401


def test_token_incorrecto_responde_401(cliente):
    respuesta = cliente.post("/alert", json=_payload(), headers={"X-Alert-Token": "otro"})
    assert respuesta.status_code == 401


def test_alerta_valida_se_anuncia(cliente, falso):
    respuesta = cliente.post("/alert", json=_payload(), headers={"X-Alert-Token": TOKEN})
    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo["accepted"] is True
    assert cuerpo["results"][0]["ok"] is True
    assert "Acapulco" in falso.frases[0]
    assert "Protégete ahora" in falso.frases[0]


def test_alerta_duplicada_no_se_reanuncia(cliente, falso):
    cabeceras = {"X-Alert-Token": TOKEN}
    cliente.post("/alert", json=_payload(), headers=cabeceras)
    segunda = cliente.post("/alert", json=_payload(), headers=cabeceras)
    assert segunda.json()["reason"] == "duplicada"
    assert len(falso.frases) == 1


def test_alerta_vieja_se_descarta(cliente, falso):
    viejo = int((time.time() - 600) * 1000)
    respuesta = cliente.post(
        "/alert", json=_payload(posted_at=viejo), headers={"X-Alert-Token": TOKEN}
    )
    assert respuesta.json()["reason"] == "alerta_vieja"
    assert falso.frases == []


def test_un_anunciador_caido_no_impide_los_demas(cliente):
    bueno = AnunciadorFalso()
    main.announcers = [AnunciadorFalso(falla=True), bueno]
    respuesta = cliente.post("/alert", json=_payload(), headers={"X-Alert-Token": TOKEN})
    cuerpo = respuesta.json()
    assert cuerpo["accepted"] is True
    assert [r["ok"] for r in cuerpo["results"]] == [False, True]
    assert len(bueno.frases) == 1


def test_sin_anunciadores_lo_reporta(cliente):
    main.announcers = []
    respuesta = cliente.post("/alert", json=_payload(), headers={"X-Alert-Token": TOKEN})
    assert respuesta.json()["reason"] == "sin_anunciadores"


def test_endpoint_de_prueba_ignora_el_filtro_de_duplicados(cliente, falso):
    cabeceras = {"X-Alert-Token": TOKEN}
    cliente.post("/test", headers=cabeceras)
    cliente.post("/test", headers=cabeceras)
    assert len(falso.frases) == 2
    assert falso.frases[0].startswith("Prueba del sistema")


def test_health_lista_los_anunciadores(cliente, falso):
    cuerpo = cliente.get("/health").json()
    assert cuerpo["ok"] is True
    assert cuerpo["announcers"] == ["falso"]

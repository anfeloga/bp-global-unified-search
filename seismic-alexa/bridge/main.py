"""Puente alerta sísmica Android -> Alexa Echo.

Recibe la notificación sísmica que la app Android intercepta y la convierte en
un anuncio hablado en los Echo configurados.

    POST /alert   X-Alert-Token: <secreto>
    {"source": "com.google.android.gms",
     "title": "Alerta de terremoto",
     "text":  "Sismo de magnitud 6.1 cerca de Acapulco",
     "severity": "action",
     "key": "0|com.google.android.gms|123|null|10001",
     "posted_at": 1723728000000}
"""

from __future__ import annotations

import asyncio
import hmac
import logging
import time
from contextlib import asynccontextmanager
from typing import List

import httpx
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse

from announcers import Announcer, build_announcers
from config import Config, load_config
from dedupe import Deduper
from models import Alert, AlertResponse, AnnouncerResult
from phrase import build_phrase

log = logging.getLogger("puente")

config: Config = load_config()
deduper = Deduper(config.dedup_ttl)
announcers: List[Announcer] = []
http_client: httpx.AsyncClient | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global http_client, announcers
    logging.basicConfig(
        level=getattr(logging, config.log_level, logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    if not config.alert_token:
        # Sin secreto, cualquiera en la red podría hacer gritar al Echo.
        raise RuntimeError("Falta ALERT_TOKEN: define un secreto compartido con la app Android.")

    announcers = build_announcers(config)
    if not announcers:
        log.warning(
            "Ningún anunciador configurado. Revisa HA_URL/HA_TOKEN/HA_TARGETS, "
            "HA_ROUTINE_ENTITY o NOTIFYME_ACCESS_CODE."
        )
    else:
        log.info("Anunciadores activos: %s", ", ".join(a.name for a in announcers))

    http_client = httpx.AsyncClient(timeout=config.http_timeout)
    try:
        yield
    finally:
        await http_client.aclose()


app = FastAPI(title="Puente Alerta Sísmica → Alexa", version="1.0.0", lifespan=lifespan)


def _authorize(token: str | None) -> None:
    if not token or not hmac.compare_digest(token, config.alert_token):
        raise HTTPException(status_code=401, detail="token inválido")


async def _run_announcer(announcer: Announcer, phrase: str, severity) -> AnnouncerResult:
    started = time.monotonic()
    try:
        detail = await announcer.announce(http_client, phrase, severity)
        ok = True
    except Exception as exc:  # noqa: BLE001 - un backend caído no debe callar a los demás
        detail = f"{type(exc).__name__}: {exc}"
        ok = False
        log.error("anunciador %s falló: %s", announcer.name, detail)
    return AnnouncerResult(
        name=announcer.name,
        ok=ok,
        detail=detail,
        elapsed_ms=int((time.monotonic() - started) * 1000),
    )


async def _dispatch(alert: Alert) -> AlertResponse:
    phrase, severity = build_phrase(alert, repeat=config.repeat, use_ssml=config.use_ssml)

    if not announcers:
        return AlertResponse(accepted=False, reason="sin_anunciadores", phrase=phrase)

    # En paralelo: si un backend tarda, los demás ya están hablando.
    results = await asyncio.gather(
        *(_run_announcer(a, phrase, severity) for a in announcers)
    )
    return AlertResponse(accepted=True, phrase=phrase, results=list(results))


@app.post("/alert", response_model=AlertResponse)
async def receive_alert(
    alert: Alert,
    x_alert_token: str | None = Header(default=None, alias="X-Alert-Token"),
) -> AlertResponse:
    _authorize(x_alert_token)

    age = alert.age_seconds()
    if config.max_age_seconds and age > config.max_age_seconds:
        # Alerta vieja: el teléfono estuvo sin red y la reintentó tarde. Anunciar
        # ahora un sismo de hace 10 minutos sólo provoca un susto inútil.
        log.info("descartada por antigüedad (%.0fs): %s", age, alert.title)
        return AlertResponse(accepted=False, reason="alerta_vieja")

    if not deduper.check(alert):
        log.info("duplicada, ignorada: %s", alert.title)
        return AlertResponse(accepted=False, reason="duplicada")

    log.info("ALERTA de %s: %s | %s", alert.source, alert.title, alert.text)
    return await _dispatch(alert)


@app.post("/test", response_model=AlertResponse)
async def test_alert(
    x_alert_token: str | None = Header(default=None, alias="X-Alert-Token"),
) -> AlertResponse:
    """Anuncio de prueba, sin pasar por el filtro de duplicados."""
    _authorize(x_alert_token)
    alert = Alert(
        source="prueba.manual",
        title="Prueba de alerta sísmica",
        text="Sismo de magnitud 5.4 cerca de Ciudad de México",
        severity="aware",
        test=True,
    )
    return await _dispatch(alert)


@app.get("/health")
async def health() -> dict:
    return {
        "ok": True,
        "announcers": [a.name for a in announcers],
        "repeat": config.repeat,
        "dedup_ttl": config.dedup_ttl,
    }


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"accepted": False, "reason": exc.detail})

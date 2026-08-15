"""Interfaz común de los anunciadores."""

from __future__ import annotations

import abc

import httpx

from models import Severity


class Announcer(abc.ABC):
    """Cada backend capaz de hacer sonar algo en el Echo implementa esto."""

    name: str = "base"

    @abc.abstractmethod
    async def announce(self, client: httpx.AsyncClient, phrase: str, severity: Severity) -> str:
        """Emite el anuncio. Devuelve un detalle corto para el log.

        Debe lanzar una excepción si falla: el despachador la captura y la
        reporta sin tumbar a los demás anunciadores.
        """
        raise NotImplementedError

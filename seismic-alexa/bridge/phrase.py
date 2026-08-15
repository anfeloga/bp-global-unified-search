"""Construcción de la frase que dirá el Echo.

La notificación de Android trae texto libre y en varios formatos según la
fuente (Google, SkyAlert, SASSLA...). Aquí se extrae lo poco que importa
—magnitud y lugar— y se arma una frase corta: en un sismo, cada segundo que
el Echo pasa hablando es un segundo que la persona no usa para protegerse.
"""

from __future__ import annotations

import html
import re
from typing import Optional, Tuple

from models import Alert, Severity

# "magnitud 6.1", "magnitude 6,1", "M 6.1", "M6.1"
_MAGNITUDE_RE = re.compile(
    r"(?:magnitud(?:e|es)?|\bM)\s*[:=]?\s*(\d{1,2}(?:[.,]\d)?)",
    re.IGNORECASE,
)

# "cerca de Acapulco", "near Acapulco", "a 30 km de Acapulco", "epicentro en Oaxaca"
_PLACE_RE = re.compile(
    r"(?:cerca\s+de|near|epicentro\s+(?:en|cerca\s+de)|a\s+\d+\s*km\s+(?:al\s+\w+\s+)?de)\s+"
    r"([^.,;\n(]{2,60})",
    re.IGNORECASE,
)

# Frases que Google usa en la alerta de sacudida fuerte.
_ACTION_HINTS = (
    "protégete",
    "protegete",
    "take action",
    "agáchate",
    "agachate",
    "cúbrete",
    "cubrete",
    "actúa ahora",
    "actua ahora",
    "sacudida fuerte",
    "strong shaking",
)

_AWARE_HINTS = (
    "ten cuidado",
    "be aware",
    "sismo detectado",
    "earthquake detected",
    "sacudida ligera",
    "light shaking",
)


def _clean(value: str) -> str:
    """Normaliza texto de notificación: entidades HTML, espacios, saltos."""
    return re.sub(r"\s+", " ", html.unescape(value or "")).strip()


def parse_magnitude(text: str) -> Optional[str]:
    """Devuelve la magnitud como string listo para hablar ("6.1" -> "6.1")."""
    match = _MAGNITUDE_RE.search(text or "")
    if not match:
        return None
    raw = match.group(1).replace(",", ".")
    try:
        value = float(raw)
    except ValueError:
        return None
    # Una magnitud fuera de este rango es casi seguro un falso positivo del regex
    # (por ejemplo la "M" de un nombre propio o un número de versión).
    if not 1.0 <= value <= 10.0:
        return None
    return f"{value:.1f}".rstrip("0").rstrip(".") if value % 1 else f"{value:.0f}"


def parse_place(text: str) -> Optional[str]:
    match = _PLACE_RE.search(text or "")
    if not match:
        return None
    place = _clean(match.group(1))
    # Corta muletillas que suelen venir pegadas al topónimo.
    place = re.sub(r"\s+(hace|ocurri[óo]|se\s+detect[óo]).*$", "", place, flags=re.IGNORECASE)
    return place or None


def detect_severity(alert: Alert) -> Severity:
    """Si el teléfono no clasificó la alerta, se infiere del texto."""
    if alert.severity is not Severity.UNKNOWN:
        return alert.severity
    blob = f"{alert.title} {alert.text}".lower()
    if any(hint in blob for hint in _ACTION_HINTS):
        return Severity.ACTION
    if any(hint in blob for hint in _AWARE_HINTS):
        return Severity.AWARE
    return Severity.UNKNOWN


def _core_sentence(alert: Alert, severity: Severity) -> str:
    """Frase base, sin repetición ni SSML."""
    blob = f"{_clean(alert.title)} {_clean(alert.text)}".strip()
    magnitude = parse_magnitude(blob)
    place = parse_place(blob)

    detail: str
    if magnitude and place:
        detail = f"Sismo de magnitud {magnitude} cerca de {place}."
    elif magnitude:
        detail = f"Sismo de magnitud {magnitude}."
    elif place:
        detail = f"Sismo cerca de {place}."
    else:
        # Sin datos parseables se lee el texto original: vale más un anuncio
        # impreciso que un silencio.
        detail = _clean(alert.text) or _clean(alert.title) or "Alerta sísmica detectada."
        if not detail.endswith((".", "!", "?")):
            detail += "."

    if severity is Severity.ACTION:
        return f"¡Alerta sísmica! Protégete ahora. Agáchate, cúbrete y sujétate. {detail}"
    if severity is Severity.AWARE:
        return f"Atención. Alerta sísmica. {detail}"
    return f"Atención. Alerta sísmica. {detail}"


def build_phrase(alert: Alert, repeat: int = 2, use_ssml: bool = False) -> Tuple[str, Severity]:
    """Devuelve (frase, severidad) lista para mandar al anunciador."""
    severity = detect_severity(alert)
    sentence = _core_sentence(alert, severity)

    if alert.test:
        sentence = f"Prueba del sistema de alerta sísmica. {sentence}"
        repeat = 1

    repeat = max(1, min(repeat, 4))

    if use_ssml:
        # <break> separa las repeticiones para que no suenen encimadas.
        body = ' <break time="600ms"/> '.join([sentence] * repeat)
        return f'<speak><prosody rate="105%">{_escape_ssml(body)}</prosody></speak>', severity

    return " ".join([sentence] * repeat), severity


def _escape_ssml(text: str) -> str:
    """Escapa sólo lo que rompe el XML, dejando intactas las etiquetas <break/>."""
    placeholder = "\x00BREAK\x00"
    text = text.replace('<break time="600ms"/>', placeholder)
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return text.replace(placeholder, '<break time="600ms"/>')

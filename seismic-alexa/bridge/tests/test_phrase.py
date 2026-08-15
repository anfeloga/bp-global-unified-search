"""Pruebas del armado de la frase hablada."""

import pytest

from models import Alert, Severity
from phrase import build_phrase, detect_severity, parse_magnitude, parse_place


@pytest.mark.parametrize(
    "texto,esperado",
    [
        ("Sismo de magnitud 6.1 cerca de Acapulco", "6.1"),
        ("Sismo de magnitud 6,1 cerca de Acapulco", "6.1"),
        ("Earthquake magnitude 4.5 near Oaxaca", "4.5"),
        ("Sismo M7.1", "7.1"),
        ("Magnitud 5", "5"),
        ("Sin datos numéricos", None),
        # Fuera de rango: casi seguro un falso positivo del regex.
        ("magnitud 42", None),
    ],
)
def test_parse_magnitude(texto, esperado):
    assert parse_magnitude(texto) == esperado


@pytest.mark.parametrize(
    "texto,esperado",
    [
        ("Sismo magnitud 6.1 cerca de Acapulco, Guerrero", "Acapulco"),
        ("Earthquake near Oaxaca de Juárez", "Oaxaca de Juárez"),
        ("Sismo a 30 km de Chilpancingo", "Chilpancingo"),
        ("Epicentro en Puebla.", "Puebla"),
        ("Texto sin lugar reconocible", None),
    ],
)
def test_parse_place(texto, esperado):
    assert parse_place(texto) == esperado


def test_severidad_se_infiere_del_texto():
    aware = Alert(title="Ten cuidado", text="Sismo detectado cerca de ti")
    action = Alert(title="Protégete", text="Agáchate, cúbrete y sujétate")
    assert detect_severity(aware) is Severity.AWARE
    assert detect_severity(action) is Severity.ACTION


def test_severidad_explicita_gana_sobre_el_texto():
    alerta = Alert(severity=Severity.ACTION, title="Ten cuidado", text="sismo")
    assert detect_severity(alerta) is Severity.ACTION


def test_frase_de_accion_lleva_instruccion_de_protegerse():
    alerta = Alert(
        severity=Severity.ACTION,
        title="Alerta de terremoto",
        text="Sismo de magnitud 6.1 cerca de Acapulco",
    )
    frase, severidad = build_phrase(alerta, repeat=1)
    assert severidad is Severity.ACTION
    assert "Protégete ahora" in frase
    assert "magnitud 6.1" in frase
    assert "Acapulco" in frase


def test_repeticion_duplica_la_frase():
    alerta = Alert(severity=Severity.AWARE, text="Sismo de magnitud 5 cerca de Colima")
    una, _ = build_phrase(alerta, repeat=1)
    dos, _ = build_phrase(alerta, repeat=2)
    assert dos == f"{una} {una}"


def test_repeticion_se_acota_a_cuatro():
    alerta = Alert(text="Sismo de magnitud 5 cerca de Colima")
    frase, _ = build_phrase(alerta, repeat=99)
    assert frase.count("Alerta sísmica") == 4


def test_sin_datos_parseables_se_lee_el_texto_original():
    alerta = Alert(title="Alerta", text="Movimiento telúrico detectado")
    frase, _ = build_phrase(alerta, repeat=1)
    assert "Movimiento telúrico detectado" in frase


def test_alerta_de_prueba_se_anuncia_como_prueba():
    alerta = Alert(text="Sismo de magnitud 5.4 cerca de Toluca", test=True)
    frase, _ = build_phrase(alerta, repeat=3)
    assert frase.startswith("Prueba del sistema")
    # Una prueba nunca se repite: evita confundirla con un sismo real.
    assert frase.count("Alerta sísmica") == 1


def test_ssml_es_xml_valido():
    import xml.etree.ElementTree as ET

    alerta = Alert(text="Sismo de magnitud 6.1 cerca de Acapulco & alrededores")
    frase, _ = build_phrase(alerta, repeat=2, use_ssml=True)
    assert frase.startswith("<speak>")
    ET.fromstring(frase)  # lanza si el escapado quedó mal

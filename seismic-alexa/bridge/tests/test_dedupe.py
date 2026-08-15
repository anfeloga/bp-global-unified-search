"""Pruebas del filtro de duplicados."""

from dedupe import Deduper
from models import Alert


def _alerta(**kwargs) -> Alert:
    base = {"source": "com.google.android.gms", "title": "Alerta de terremoto", "text": "Sismo de magnitud 6.1 cerca de Acapulco"}
    base.update(kwargs)
    return Alert(**base)


def test_primera_alerta_pasa_y_la_repetida_no():
    deduper = Deduper(ttl_seconds=90)
    assert deduper.check(_alerta(), now=0.0) is True
    assert deduper.check(_alerta(), now=1.0) is False


def test_la_misma_alerta_vuelve_a_pasar_tras_el_ttl():
    deduper = Deduper(ttl_seconds=90)
    assert deduper.check(_alerta(), now=0.0) is True
    assert deduper.check(_alerta(), now=91.0) is True


def test_correccion_de_magnitud_cuenta_como_el_mismo_sismo():
    # Android actualiza la notificación al refinar la magnitud; no es un sismo nuevo.
    deduper = Deduper(ttl_seconds=90)
    assert deduper.check(_alerta(text="Sismo de magnitud 6.0 cerca de Acapulco"), now=0.0) is True
    assert deduper.check(_alerta(text="Sismo de magnitud 6.2 cerca de Acapulco"), now=5.0) is False


def test_sismo_en_otro_lugar_si_se_anuncia():
    deduper = Deduper(ttl_seconds=90)
    assert deduper.check(_alerta(text="Sismo de magnitud 6.1 cerca de Acapulco"), now=0.0) is True
    assert deduper.check(_alerta(text="Sismo de magnitud 6.1 cerca de Mexicali"), now=5.0) is True


def test_la_clave_de_notificacion_manda_cuando_viene():
    deduper = Deduper(ttl_seconds=90)
    a = _alerta(key="0|com.google.android.gms|1|null|10001", text="Sismo de magnitud 6.1 cerca de Acapulco")
    b = _alerta(key="0|com.google.android.gms|1|null|10001", text="Texto completamente distinto")
    assert deduper.check(a, now=0.0) is True
    assert deduper.check(b, now=1.0) is False


def test_ttl_cero_desactiva_el_filtro():
    deduper = Deduper(ttl_seconds=0)
    assert deduper.check(_alerta(), now=0.0) is True
    assert deduper.check(_alerta(), now=0.1) is True


def test_las_entradas_expiradas_se_purgan():
    deduper = Deduper(ttl_seconds=10)
    deduper.check(_alerta(text="Sismo de magnitud 6.1 cerca de Acapulco"), now=0.0)
    deduper.check(_alerta(text="Sismo de magnitud 5.0 cerca de Colima"), now=1.0)
    deduper.check(_alerta(text="Sismo de magnitud 4.0 cerca de Mexicali"), now=100.0)
    assert len(deduper._seen) == 1

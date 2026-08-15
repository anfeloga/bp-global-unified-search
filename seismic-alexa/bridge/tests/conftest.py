"""Configuración común de las pruebas.

Las variables de entorno se fijan antes de importar los módulos del puente
porque `config` se evalúa al importarse.
"""

import os
import sys
from pathlib import Path

BRIDGE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BRIDGE_DIR))

os.environ.setdefault("ALERT_TOKEN", "secreto-de-prueba")
os.environ.setdefault("DEDUP_TTL", "90")
os.environ.setdefault("MAX_AGE_SECONDS", "120")
os.environ.setdefault("REPEAT", "2")
os.environ.setdefault("USE_SSML", "false")

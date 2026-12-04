#!/usr/bin/env python3
"""Ejecuta toda la suite de pruebas con SU PROPIA carpeta temporal, que se borra al terminar.

Las pruebas crean carpetas temporales (datos del emulador, copias de la demo con sus videos, perfiles...). Sin esto se acumulan en /tmp
(en una sesion larga llegaron a ser miles y decenas de GB). Funciona igual en Linux, macOS y Windows (no usa shell).

  python3 tools/run_tests.py              toda la suite
  python3 tools/run_tests.py tests.test_bt tests.test_sound    solo esos modulos
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def aviso_de_disco(carpeta):
    """Texto de aviso si queda poco espacio donde se crea la carpeta temporal (o None). Las pruebas de navegador pueden caerse y algunas se saltan."""
    try:
        libre = shutil.disk_usage(carpeta).free
    except OSError:
        return None
    if libre < 1024 ** 3:
        return "AVISO: quedan solo %d MB libres en %s. Con tan poco disco, Chromium puede caerse en las pruebas de navegador y se saltan las de descarga." % (libre // 1024 ** 2, carpeta)
    return None


def main(argv):
    aviso = aviso_de_disco(tempfile.gettempdir())
    if aviso:
        print(aviso, file=sys.stderr, flush=True)
    tmp = tempfile.mkdtemp(prefix="pcpi-tests-")
    env = {**os.environ, "TMPDIR": tmp, "TEMP": tmp, "TMP": tmp}          # TMPDIR (Linux/macOS) y TEMP/TMP (Windows)
    cmd = [sys.executable, "-m", "unittest"] + (argv or ["discover", "tests"])
    try:
        return subprocess.call(cmd, cwd=str(ROOT), env=env)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

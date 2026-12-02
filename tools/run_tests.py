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


def main(argv):
    tmp = tempfile.mkdtemp(prefix="pcpi-tests-")
    env = {**os.environ, "TMPDIR": tmp, "TEMP": tmp, "TMP": tmp}          # TMPDIR (Linux/macOS) y TEMP/TMP (Windows)
    cmd = [sys.executable, "-m", "unittest"] + (argv or ["discover", "tests"])
    try:
        return subprocess.call(cmd, cwd=str(ROOT), env=env)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

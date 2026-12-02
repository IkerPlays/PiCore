"""Corregir un tactil mal calibrado (invertido, girado, desplazado, a otra escala) con una regla de udev para libinput.

La prueba de pantalla y tactil (Casa > icono del sol) calcula una matriz de calibracion; `pcpi-touch matriz "a b c d e f"` la deja en
/etc/udev/rules.d/99-pcpi-touch.rules como LIBINPUT_CALIBRATION_MATRIX para esa pantalla tactil. Se aplica al reiniciar (o al recargar udev).
Todo es inyectable (`run`, rutas por variables de entorno) para poder probarlo sin una Pi ni permisos de administrador.
SIN PROBAR con una pantalla tactil real."""
import math
import os
import re
import subprocess
from pathlib import Path

RULE_NAME = "99-pcpi-touch.rules"
NAME_OK = re.compile(r"^[A-Za-z0-9 _.:()+/\-]{1,80}$")
TOUCH_WORDS = re.compile(r"touch|goodix|ilitek|egalax|ft5|multitouch", re.I)


def rules_path():
    return Path(os.environ.get("PCPI_UDEV_RULES", "/etc/udev/rules.d/" + RULE_NAME))


def devices_path():
    return Path(os.environ.get("PCPI_INPUT_DEVICES", "/proc/bus/input/devices"))


def parse_touch_devices(text):
    """Nombres de las pantallas tactiles de /proc/bus/input/devices: las que el nucleo marca como «directas» (B: PROP=2) o con nombre de tactil."""
    out = []
    for bloque in (text or "").split("\n\n"):
        n = re.search(r'^N: Name="(.*)"', bloque, re.M)
        prop = re.search(r"^B: PROP=([0-9a-fA-F]+)", bloque, re.M)
        directo = bool(prop) and bool(int(prop.group(1), 16) & 2)
        if n and (directo or TOUCH_WORDS.search(n.group(1))) and n.group(1) not in out:
            out.append(n.group(1))
    return out


def valid_matrix(texto):
    """'a b c d e f' -> [6 numeros]. Rechaza lo que no sean exactamente 6 numeros finitos y razonables (|x| <= 5)."""
    partes = str(texto).replace(",", " ").split()
    if len(partes) != 6:
        raise ValueError("la matriz necesita 6 numeros: a b c d e f")
    try:
        nums = [float(p) for p in partes]
    except ValueError:
        raise ValueError("la matriz solo puede llevar numeros") from None
    if any(not math.isfinite(n) or abs(n) > 5 for n in nums):
        raise ValueError("los numeros de la matriz deben estar entre -5 y 5")
    return nums


def fmt(nums):
    return " ".join(("%g" % (round(n, 4) + 0.0)) for n in nums)         # «+ 0.0» convierte -0.0 en 0.0


def valid_name(nombre):
    if not isinstance(nombre, str) or not NAME_OK.match(nombre):
        raise ValueError("nombre de dispositivo no valido")
    return nombre


def rule_text(nombre, nums):
    return ('# Creado por pcpi-touch: corrige un tactil mal calibrado. Para quitarlo: pcpi-touch normal\n'
            'ATTRS{name}=="%s", ENV{LIBINPUT_CALIBRATION_MATRIX}="%s"\n' % (valid_name(nombre), fmt(nums)))


def current(path=None):
    """{name, matrix} de la regla que hay puesta, o None."""
    try:
        t = (path or rules_path()).read_text(encoding="utf-8")
    except OSError:
        return None
    m = re.search(r'ATTRS\{name\}=="([^"]+)",\s*ENV\{LIBINPUT_CALIBRATION_MATRIX\}="([^"]+)"', t)
    return {"name": m.group(1), "matrix": m.group(2)} if m else None


def _write(path, text, run):
    try:
        path.write_text(text, encoding="utf-8")
        return True
    except PermissionError:
        r = run(["sudo", "tee", str(path)], input=text, capture_output=True, text=True, timeout=30)
        return r.returncode == 0


def _remove(path, run):
    try:
        path.unlink()
        return True
    except FileNotFoundError:
        return True
    except PermissionError:
        return run(["sudo", "rm", "-f", str(path)], capture_output=True, text=True, timeout=30).returncode == 0


def _reload(run):
    for cmd in (["udevadm", "control", "--reload-rules"], ["udevadm", "trigger", "--subsystem-match=input", "--action=change"]):
        try:
            run(["sudo"] + cmd if os.geteuid() != 0 else cmd, capture_output=True, text=True, timeout=30)
        except (OSError, subprocess.TimeoutExpired):
            return False
    return True


def compose(base, extra):
    """Matriz total al aplicar primero `base` (la que ya hay puesta) y despues `extra` (el ajuste que da la prueba tras ella). Ambas [a b c d e f]
    = [[a b c], [d e f], [0 0 1]]; total = extra x base."""
    a0, b0, c0, d0, e0, f0 = base
    a1, b1, c1, d1, e1, f1 = extra
    return [a1 * a0 + b1 * d0, a1 * b0 + b1 * e0, a1 * c0 + b1 * f0 + c1,
            d1 * a0 + e1 * d0, d1 * b0 + e1 * e0, d1 * c0 + e1 * f0 + f1]


def add(matriz, nombre=None, run=subprocess.run):
    """Como `apply`, pero componiendo con la correccion que ya hubiera (la prueba, repetida con la correccion puesta, mide el RESTO)."""
    extra = valid_matrix(matriz)
    cur = current()
    total = compose(valid_matrix(cur["matrix"]), extra) if cur else extra
    if cur and nombre is None:
        nombre = cur["name"]
    return apply(fmt(total), nombre, run)


def apply(matriz, nombre=None, run=subprocess.run):
    """Escribe la regla para `nombre` (o la unica pantalla tactil que haya) y recarga udev. Devuelve {ok, message, name, matrix}."""
    nums = valid_matrix(matriz)
    dispositivos = parse_touch_devices(_read(devices_path()))
    if nombre is None:
        if len(dispositivos) == 1:
            nombre = dispositivos[0]
        elif not dispositivos:
            return {"ok": False, "message": "No veo ninguna pantalla tactil. Mira «pcpi-touch lista» y el cable USB del tactil."}
        else:
            return {"ok": False, "message": "Hay varias pantallas tactiles (%s): elige una con --dispositivo NOMBRE." % "; ".join(dispositivos)}
    valid_name(nombre)
    path = rules_path()
    if not _write(path, rule_text(nombre, nums), run):
        return {"ok": False, "message": "No he podido escribir %s (hacen falta permisos de administrador)." % path}
    _reload(run)
    return {"ok": True, "name": nombre, "matrix": fmt(nums),
            "message": "Listo: regla guardada en %s. Reinicia la Pi para que se aplique (sudo reboot) y vuelve a pasar la prueba. Si algo va peor: pcpi-touch normal." % path}


def reset(run=subprocess.run):
    if current() is None and not rules_path().exists():
        return {"ok": True, "message": "No hay ninguna correccion puesta."}
    if not _remove(rules_path(), run):
        return {"ok": False, "message": "No he podido borrar %s (permisos)." % rules_path()}
    _reload(run)
    return {"ok": True, "message": "Correccion quitada. Reinicia la Pi para volver a la calibracion de fabrica."}


def _read(p):
    try:
        return p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def status():
    return {"devices": parse_touch_devices(_read(devices_path())), "rule": current()}

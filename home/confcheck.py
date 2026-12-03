"""Revisa pcpi.conf: claves mal escritas, secciones que no existen, ajustes que ya no se usan y lineas que no se entienden.

PiCore ignora en silencio lo que no conoce (un «idle_minutess» o un «[wether]» no da error: simplemente no hace nada), asi que `pcpi-config check`
compara tu archivo con config/pcpi.conf.example (tambien con lo que ahi esta comentado) y avisa, con una sugerencia («¿quisiste decir ...?»).
Solo libreria estandar; sin acceso a disco (recibe los textos)."""
import difflib
import re

# (seccion, clave) -> por que ya no se usa
OBSOLETAS = {
    ("boot", "fake_loading"): "ya no se usa: se quitó la carga con efecto «x2»",
    ("boot", "fake_seconds"): "ya no se usa: se quitó la carga con efecto «x2»",
    ("boot", "skip_button"): "ya no se usa: se quitó la carga con efecto «x2» (el botón «Saltar» de los vídeos de inicio sigue y se configura con intro_skip_seconds)",
}
_SEC = re.compile(r"^\s*\[([^\]]+)\]\s*$")
_KEY = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_.-]*)\s*[=:]")
_KEY_COMENTADA = re.compile(r"^\s*[#;]\s*([A-Za-z_][A-Za-z0-9_]*)\s*=")


def known(example):
    """{seccion: {claves}} del ejemplo, incluidas las claves que aparecen comentadas («# clave = valor»)."""
    out, sec = {}, None
    for raw in (example or "").splitlines():
        m = _SEC.match(raw)
        if m:
            sec = m.group(1).strip()
            out.setdefault(sec, set())
            continue
        if sec is None:
            continue
        k = _KEY.match(raw) or _KEY_COMENTADA.match(raw)
        if k:
            out[sec].add(k.group(1))
    return out


def _sugerir(valor, opciones):
    c = difflib.get_close_matches(valor, sorted(opciones), n=1, cutoff=0.6)
    return " ¿Quisiste decir «%s»?" % c[0] if c else ""


def check(text, example):
    """Lista de problemas [{level: warn|info, line, section, key, message}] (vacia = todo bien)."""
    conocido = known(example)
    out, sec, vistas = [], None, {}
    for n, raw in enumerate((text or "").splitlines(), 1):
        linea = raw.strip()
        if not linea or linea[0] in "#;":
            continue
        m = _SEC.match(raw)
        if m:
            sec = m.group(1).strip()
            if sec not in conocido:
                out.append({"level": "warn", "line": n, "section": sec, "key": None,
                            "message": "[%s] no es una sección de PiCore.%s" % (sec, _sugerir(sec, conocido))})
            continue
        k = _KEY.match(raw)
        if not k:
            out.append({"level": "warn", "line": n, "section": sec, "key": None, "message": "línea no entendida: «%s» (falta el «=»)" % linea[:60]})
            continue
        clave = k.group(1)
        if sec is None:
            out.append({"level": "warn", "line": n, "section": None, "key": clave, "message": "«%s» está fuera de cualquier sección ([...])." % clave})
            continue
        if (sec, clave) in OBSOLETAS:
            out.append({"level": "info", "line": n, "section": sec, "key": clave, "message": "[%s] %s %s." % (sec, clave, OBSOLETAS[(sec, clave)])})
        elif sec in conocido and clave not in conocido[sec]:
            out.append({"level": "warn", "line": n, "section": sec, "key": clave,
                        "message": "[%s] %s no existe y se ignora.%s" % (sec, clave, _sugerir(clave, conocido[sec]))})
        if (sec, clave) in vistas:
            out.append({"level": "info", "line": n, "section": sec, "key": clave,
                        "message": "[%s] %s está repetida (ya estaba en la línea %d): vale la última." % (sec, clave, vistas[(sec, clave)])})
        vistas[(sec, clave)] = n
    return out

"""pcpi-config check: claves mal escritas, secciones inexistentes, ajustes obsoletos; y el ejemplo cubre todo lo que el codigo lee de verdad."""
import glob
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "home"))
import confcheck  # noqa: E402

EJEMPLO = (ROOT / "config" / "pcpi.conf.example").read_text(encoding="utf-8")


class CheckTest(unittest.TestCase):
    def test_the_example_itself_is_clean(self):
        self.assertEqual(confcheck.check(EJEMPLO, EJEMPLO), [])

    def test_known_includes_commented_keys(self):
        k = confcheck.known(EJEMPLO)
        self.assertIn("lat", k["weather"])
        self.assertIn("city", k["weather"])                  # comentada en el ejemplo
        self.assertIn("scale", k["ui"])
        self.assertNotIn("nada", k)

    def test_typos_get_a_suggestion(self):
        r = confcheck.check("[weather]\nlatt = 28\n[wether]\nlat = 1\n", EJEMPLO)
        textos = [p["message"] for p in r]
        self.assertTrue(any("latt no existe" in t and "«lat»" in t for t in textos), textos)
        self.assertTrue(any("[wether]" in t and "«weather»" in t for t in textos), textos)
        self.assertTrue(all(p["level"] == "warn" for p in r))

    def test_obsolete_keys_are_info_not_errors(self):
        r = confcheck.check("[boot]\nfake_loading = true\nskip_button = false\nmin_seconds = 3\n", EJEMPLO)
        self.assertEqual([p["key"] for p in r], ["fake_loading", "skip_button"])
        self.assertTrue(all(p["level"] == "info" and "ya no se usa" in p["message"] for p in r))

    def test_duplicates_lonely_lines_and_keys_outside_sections(self):
        r = confcheck.check("suelta = 1\n[boot]\nmin_seconds = 3\nmin_seconds = 4\nsin igual\n", EJEMPLO)
        textos = " | ".join(p["message"] for p in r)
        self.assertIn("fuera de cualquier sección", textos)
        self.assertIn("repetida", textos)
        self.assertIn("línea no entendida", textos)

    def test_never_raises_with_garbage(self):
        import random
        azar = random.Random(7)
        trozos = ["[", "]", "[ui]", "[boot]", "scale", "=", ":", "#", ";", " ", "\t", "ñ", "\x00", "valor", "[[x]]", "= =", "a" * 300, "\r"]
        for _ in range(2000):
            texto = "\n".join("".join(azar.choice(trozos) for _ in range(azar.randint(0, 6))) for _ in range(azar.randint(0, 8)))
            r = confcheck.check(texto, EJEMPLO)
            self.assertIsInstance(r, list, repr(texto))

    def test_comments_blank_lines_and_inline_comments_are_fine(self):
        self.assertEqual(confcheck.check("# comentario\n\n; otro\n[ui]\nscale = 120   # mas grande\n", EJEMPLO), [])

    def test_everything_the_code_reads_is_in_the_example(self):
        """Si el codigo lee [seccion] clave y el ejemplo no la menciona, `pcpi-config check` la daria por mala a quien la use."""
        conocido = confcheck.known(EJEMPLO)
        usos = set()
        patron = re.compile(r'\b(?:get|getboolean|getfloat|getint)\(\s*"([a-z_]+)"\s*,\s*"([a-z_0-9]+)"')
        for f in glob.glob(str(ROOT / "home" / "*.py")) + glob.glob(str(ROOT / "voice" / "*.py")) + glob.glob(str(ROOT / "stats" / "*.py")) + glob.glob(str(ROOT / "bin" / "pcpi-*")):
            try:
                texto = Path(f).read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            for m in patron.finditer(texto):
                if m.group(1) in conocido:                                  # (otros .get("h", "00") no son de la configuracion)
                    usos.add((m.group(1), m.group(2)))
        faltan = sorted((s, c) for s, c in usos if c not in conocido[s])
        self.assertEqual(faltan, [], "el codigo lee estas claves pero config/pcpi.conf.example no las menciona (ni comentadas)")


class CliTest(unittest.TestCase):
    def run_cli(self, conf_text, *args):
        d = tempfile.mkdtemp()
        conf = Path(d) / "pcpi.conf"
        if conf_text is not None:
            conf.write_text(conf_text, encoding="utf-8")
        env = {**os.environ, "PCPI_CONF": str(conf), "PCPI_CONF_EXAMPLE": str(ROOT / "config" / "pcpi.conf.example")}
        return subprocess.run([sys.executable, str(ROOT / "bin" / "pcpi-config"), *args], capture_output=True, text=True, env=env, timeout=20)

    def test_clean_and_dirty(self):
        r = self.run_cli("[ui]\nscale = 110\n", "check")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("está bien", r.stdout)
        r = self.run_cli("[ui]\nscal = 110\n", "check")
        self.assertEqual(r.returncode, 1)
        self.assertIn("«scale»", r.stdout)

    def test_obsolete_only_is_not_a_failure(self):
        r = self.run_cli("[boot]\nfake_loading = true\n", "check")
        self.assertEqual(r.returncode, 0)
        self.assertIn("ya no se usa", r.stdout)

    def test_missing_conf(self):
        self.assertEqual(self.run_cli(None, "check").returncode, 2)

    def test_the_other_commands_still_work(self):
        r = self.run_cli("[ui]\nscale = 110\n", "get", "ui", "scale")
        self.assertEqual(r.stdout.strip(), "110")


if __name__ == "__main__":
    unittest.main()

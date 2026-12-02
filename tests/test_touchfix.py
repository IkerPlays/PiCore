"""pcpi-touch / touchfix: regla de udev con la matriz de calibracion, sin Pi ni permisos (rutas por variables de entorno y herramientas simuladas)."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "home"))
import touchfix  # noqa: E402

TACTIL = 'I: Bus=0003 Vendor=222a Product=0001 Version=0110\nN: Name="ILITEK ILITEK-TP"\nB: PROP=2\nB: EV=b\n\n'
TECLADO = 'I: Bus=0003 Vendor=046d Product=c31c Version=0110\nN: Name="Logitech USB Keyboard"\nB: PROP=0\nB: EV=120013\n\n'


class ParseTest(unittest.TestCase):
    def test_touch_devices(self):
        self.assertEqual(touchfix.parse_touch_devices(TECLADO + TACTIL), ["ILITEK ILITEK-TP"])
        self.assertEqual(touchfix.parse_touch_devices(TECLADO), [])
        self.assertEqual(touchfix.parse_touch_devices('N: Name="Panel raro"\nB: PROP=2\n\n'), ["Panel raro"])     # directo aunque no diga touch
        self.assertEqual(touchfix.parse_touch_devices('N: Name="Goodix Capacitive TouchScreen"\nB: PROP=0\n\n'), ["Goodix Capacitive TouchScreen"])
        self.assertEqual(touchfix.parse_touch_devices(""), [])

    def test_matrix_is_validated(self):
        self.assertEqual(touchfix.valid_matrix("-1 0 1 0 1 0"), [-1, 0, 1, 0, 1, 0])
        self.assertEqual(touchfix.valid_matrix("1,0,0,0,1,0"), [1, 0, 0, 0, 1, 0])
        for malo in ("", "1 0 0", "1 0 0 0 1 0 0", "a b c d e f", "1 0 0 0 1 nan", "1 0 0 0 1 inf", "9 0 0 0 1 0", "1 0 0 0 1 0; reboot", "$(reboot) 0 0 0 1 0"):
            with self.assertRaises(ValueError, msg=malo):
                touchfix.valid_matrix(malo)

    def test_names_cannot_break_the_rule(self):
        for malo in ('x"; RUN+="/bin/sh', "a\nb", "", "x" * 200, 'a"b', "a'b", None, 5):
            with self.assertRaises(ValueError, msg=repr(malo)):
                touchfix.valid_name(malo)
        self.assertEqual(touchfix.valid_name("ILITEK ILITEK-TP"), "ILITEK ILITEK-TP")

    def test_rule_text(self):
        t = touchfix.rule_text("ILITEK ILITEK-TP", [-1, 0, 1, 0, 1, 0])
        self.assertIn('ATTRS{name}=="ILITEK ILITEK-TP", ENV{LIBINPUT_CALIBRATION_MATRIX}="-1 0 1 0 1 0"', t)
        self.assertEqual(t.count("\n"), 2)


class ApplyTest(unittest.TestCase):
    def setUp(self):
        self.t = Path(tempfile.mkdtemp())
        self.rules = self.t / "99-pcpi-touch.rules"
        self.devs = self.t / "devices"
        self.devs.write_text(TECLADO + TACTIL)
        os.environ.update(PCPI_UDEV_RULES=str(self.rules), PCPI_INPUT_DEVICES=str(self.devs))
        self.calls = []

    def tearDown(self):
        os.environ.pop("PCPI_UDEV_RULES", None)
        os.environ.pop("PCPI_INPUT_DEVICES", None)

    def run_fake(self, cmd, **kw):
        self.calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    def test_apply_writes_the_rule_and_reloads_udev(self):
        r = touchfix.apply("-1 0 1 0 1 0", run=self.run_fake)
        self.assertTrue(r["ok"], r)
        self.assertEqual(touchfix.current(), {"name": "ILITEK ILITEK-TP", "matrix": "-1 0 1 0 1 0"})
        joined = [" ".join(c) for c in self.calls]
        self.assertTrue(any("udevadm control --reload-rules" in c for c in joined), joined)
        self.assertTrue(any("udevadm trigger" in c for c in joined), joined)
        self.assertIn("Reinicia", r["message"])

    def test_without_touchscreen_or_with_several(self):
        self.devs.write_text(TECLADO)
        self.assertFalse(touchfix.apply("1 0 0 0 1 0", run=self.run_fake)["ok"])
        self.assertFalse(self.rules.exists())
        self.devs.write_text(TACTIL + 'N: Name="Goodix TouchScreen"\nB: PROP=2\n\n')
        r = touchfix.apply("1 0 0 0 1 0", run=self.run_fake)
        self.assertFalse(r["ok"])
        self.assertIn("--dispositivo", r["message"])
        self.assertTrue(touchfix.apply("1 0 0 0 1 0", "Goodix TouchScreen", run=self.run_fake)["ok"])
        self.assertEqual(touchfix.current()["name"], "Goodix TouchScreen")

    def test_bad_input_changes_nothing(self):
        for matriz, nombre in (("hola", None), ("1 0 0 0 1 0", 'x"; y'), ("1 0 0", None)):
            with self.assertRaises(ValueError):
                touchfix.apply(matriz, nombre, run=self.run_fake)
        self.assertFalse(self.rules.exists())

    def test_without_permission_it_uses_sudo_tee(self):
        self.rules = self.t / "no-existe" / "99.rules"                        # escribir directamente falla (la carpeta no existe)
        os.environ["PCPI_UDEV_RULES"] = str(self.rules)

        def run(cmd, **kw):
            self.calls.append(cmd)
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
        orig = Path.write_text

        def sin_permiso(self_, *a, **k):
            if self_ == self.rules:
                raise PermissionError
            return orig(self_, *a, **k)
        Path.write_text = sin_permiso
        try:
            r = touchfix.apply("1 0 0 0 1 0", run=run)
        finally:
            Path.write_text = orig
        self.assertTrue(r["ok"], r)
        self.assertTrue(any(c[:3] == ["sudo", "tee", str(self.rules)] for c in self.calls), self.calls)

    def test_compose_and_add(self):
        inv_x = [-1, 0, 1, 0, 1, 0]
        self.assertEqual(touchfix.compose(inv_x, inv_x), [1, 0, 0, 0, 1, 0])                    # invertir dos veces = nada
        self.assertEqual(touchfix.compose([1, 0, 0, 0, 1, 0], inv_x), inv_x)                    # sobre la identidad, el ajuste tal cual
        self.assertEqual(touchfix.compose(inv_x, [1, 0, 0, 0, -1, 1]), [-1, 0, 1, 0, -1, 1])     # X y luego Y = girado 180
        touchfix.apply("-1 0 1 0 1 0", run=self.run_fake)
        r = touchfix.add("1 0 0 0 -1 1", run=self.run_fake)                                      # ya habia invertir-X; la prueba pide invertir-Y
        self.assertTrue(r["ok"], r)
        self.assertEqual(touchfix.current()["matrix"], "-1 0 1 0 -1 1")
        self.assertEqual(touchfix.current()["name"], "ILITEK ILITEK-TP")
        self.rules.unlink()
        self.assertTrue(touchfix.add("1 0 0 0 -1 1", run=self.run_fake)["ok"])                   # sin nada previo equivale a «matriz»
        self.assertEqual(touchfix.current()["matrix"], "1 0 0 0 -1 1")

    def test_reset(self):
        self.assertTrue(touchfix.reset(self.run_fake)["ok"])                  # sin nada puesto
        touchfix.apply("-1 0 1 0 1 0", run=self.run_fake)
        r = touchfix.reset(self.run_fake)
        self.assertTrue(r["ok"] and not self.rules.exists(), r)
        self.assertIsNone(touchfix.current())


class CliTest(unittest.TestCase):
    def setUp(self):
        self.t = Path(tempfile.mkdtemp())
        self.devs = self.t / "devices"
        self.devs.write_text(TECLADO + TACTIL)
        self.rules = self.t / "99.rules"
        shims = self.t / "shims"
        shims.mkdir()
        for nombre in ("udevadm", "sudo"):
            f = shims / nombre
            f.write_text('#!/bin/sh\necho "%s $@" >> %s\n' % (nombre, self.t / "calls"))
            f.chmod(0o755)
        self.env = {**os.environ, "PATH": "%s:%s" % (shims, os.environ["PATH"]), "PCPI_UDEV_RULES": str(self.rules), "PCPI_INPUT_DEVICES": str(self.devs)}

    def cli(self, *a):
        return subprocess.run([sys.executable, str(ROOT / "bin/pcpi-touch"), *a], capture_output=True, text=True, env=self.env, timeout=20)

    def test_full_flow(self):
        r = self.cli("lista")
        self.assertIn("ILITEK ILITEK-TP", r.stdout)
        self.assertIn("ninguna", r.stdout)
        r = self.cli("matriz", "-1 0 1 0 1 0")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('LIBINPUT_CALIBRATION_MATRIX}="-1 0 1 0 1 0"', self.rules.read_text())
        self.assertIn("matriz -1 0 1 0 1 0", self.cli("estado").stdout)
        self.assertEqual(self.cli("normal").returncode, 0)
        self.assertFalse(self.rules.exists())

    def test_sumar_from_the_cli(self):
        self.assertEqual(self.cli("matriz", "-1 0 1 0 1 0").returncode, 0)
        r = self.cli("sumar", "1 0 0 0 -1 1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('="-1 0 1 0 -1 1"', self.rules.read_text())

    def test_bad_usage(self):
        self.assertEqual(self.cli("matriz", "hola").returncode, 2)
        self.assertEqual(self.cli("matriz").returncode, 2)
        self.assertEqual(self.cli("explotar").returncode, 2)
        self.assertEqual(self.cli("matriz", "1 0 0 0 1 0", "--dispositivo").returncode, 2)
        self.assertFalse(self.rules.exists())


if __name__ == "__main__":
    unittest.main()

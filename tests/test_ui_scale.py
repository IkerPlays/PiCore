"""Tamano de la interfaz: preferencia validada en el servidor y aplicada por pcpi-session con --force-device-scale-factor."""
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "home"))
T = Path(tempfile.mkdtemp())
CONF = T / "pcpi.conf"
ENV = {"PCPI_CONF": str(CONF), "PCPI_MODE_FILE": str(T / "mode"), "PCPI_RUN_DIR": str(T / "run"), "PCPI_NOWPLAYING": str(T / "np.json"),
       "PCPI_VOICE_STATE": str(T / "v.json"), "PCPI_TIMERS": str(T / "t.json"), "PCPI_BOOKMARKS": str(T / "bm.json"), "PCPI_MUSIC_DIR": str(T / "music")}
import server  # noqa: E402


class ApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.update(ENV)              # en la suite entera otros modulos cambian estas variables: se fijan aqui, justo antes de usarlas
        cls.srv = server.make_server("127.0.0.1", 0)
        cls.base = "http://127.0.0.1:%d" % cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def setUp(self):
        os.environ.update(ENV)
        CONF.write_text("")

    def post(self, body):
        r = urllib.request.Request(self.base + "/api/settings", data=json.dumps(body).encode(), headers={"X-PCPI": "1"})
        try:
            with urllib.request.urlopen(r) as resp:
                return resp.status, json.load(resp)
        except urllib.error.HTTPError as e:
            return e.code, None

    def test_default_is_100_and_set_is_clamped_and_written(self):
        self.assertEqual(self.post({"action": "prefs_get"})[1]["prefs"]["ui_scale"], 100)
        code, d = self.post({"action": "pref_set", "key": "ui_scale", "value": 130})
        self.assertEqual((code, d["prefs"]["ui_scale"]), (200, 130))
        self.assertIn("[ui]", CONF.read_text())
        self.assertIn("scale = 130", CONF.read_text())
        self.assertEqual(self.post({"action": "pref_set", "key": "ui_scale", "value": 999})[1]["prefs"]["ui_scale"], 130)     # tope
        self.assertEqual(self.post({"action": "pref_set", "key": "ui_scale", "value": 5})[1]["prefs"]["ui_scale"], 80)         # minimo

    def test_bad_values_are_rejected(self):
        for v in ("grande", True, None, float("nan")):
            self.assertEqual(self.post({"action": "pref_set", "key": "ui_scale", "value": v})[0], 400, v)

    def test_unreadable_value_in_the_file_falls_back_to_100(self):
        CONF.write_text("[ui]\nscale = enorme\n")
        self.assertEqual(self.post({"action": "prefs_get"})[1]["prefs"]["ui_scale"], 100)


class SessionTest(unittest.TestCase):
    """pcpi-session lanza Chromium (de mentira, que anota sus argumentos) con el factor de escala de [ui] scale y lo relanza si cambia."""

    def setUp(self):
        self.t = Path(tempfile.mkdtemp())
        self.shims = self.t / "shims"
        self.shims.mkdir()
        self.args = self.t / "chromium.args"
        self.args.write_text("")
        for name, body in (("chromium", 'echo "$@" >> %s\nsleep 600\n' % self.args), ("curl", "exit 0\n"),
                           ("pcpi-config", 'exec %s %s "$@"\n' % (sys.executable, ROOT / "bin/pcpi-config"))):
            p = self.shims / name
            p.write_text("#!/bin/sh\n" + body)
            p.chmod(0o755)
        self.conf = self.t / "pcpi.conf"
        (self.t / "home").mkdir()
        (self.t / "run").mkdir()
        (self.t / "mode").write_text("home\n")
        self.proc = None

    def start(self, conf_text):
        self.conf.write_text(conf_text)
        env = {**os.environ, "PATH": "%s:%s" % (self.shims, os.environ["PATH"]), "HOME": str(self.t / "home"), "XDG_RUNTIME_DIR": str(self.t), "PCPI_PORT": "1",
               "PCPI_RUN_DIR": str(self.t / "run"), "PCPI_TICK": "0.2", "PCPI_CHECK_EVERY": "2", "PCPI_MODE_FILE": str(self.t / "mode"), "PCPI_CONF": str(self.conf),
               "PCPI_UPDATE_FIRST": "99999", "PCPI_UPDATE_EVERY": "99999", "PCPI_AUDIO_EVERY": "99999", "PCPI_BT_EVERY": "99999"}
        env.pop("WAYLAND_DISPLAY", None)
        self.proc = subprocess.Popen(["bash", str(ROOT / "bin/pcpi-session")], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def tearDown(self):
        if self.proc:
            self.proc.terminate()
            self.proc.wait(5)
        subprocess.run(["pkill", "-f", str(self.t / "home/.cache/")])

    def lineas(self):
        return [l for l in self.args.read_text().splitlines() if l.strip()]

    def esperar(self, cond, seg=15):
        fin = time.time() + seg
        while time.time() < fin:
            if cond():
                return True
            time.sleep(0.15)
        return False

    def test_scale_flag_is_used_when_not_100(self):
        self.start("[ui]\nscale = 125\n")
        self.assertTrue(self.esperar(lambda: self.lineas()), "Chromium no se lanzo")
        self.assertIn("--force-device-scale-factor=1.25", self.lineas()[0])

    def test_default_adds_no_flag(self):
        self.start("[display]\nnight_from = 22\n")
        self.assertTrue(self.esperar(lambda: self.lineas()))
        self.assertNotIn("force-device-scale-factor", self.lineas()[0])

    def test_garbage_value_is_ignored(self):
        self.start("[ui]\nscale = 99999\n")
        self.assertTrue(self.esperar(lambda: self.lineas()))
        self.assertNotIn("force-device-scale-factor", self.lineas()[0])

    def test_changing_the_setting_relaunches_the_browser_with_the_new_scale(self):
        self.start("[ui]\nscale = 100\n")
        self.assertTrue(self.esperar(lambda: self.lineas()))
        n = len(self.lineas())
        self.conf.write_text("[ui]\nscale = 130\n")                       # como si lo cambiaras desde la pantalla
        self.assertTrue(self.esperar(lambda: any("--force-device-scale-factor=1.30" in l for l in self.lineas()[n:]), 25), self.lineas())


if __name__ == "__main__":
    unittest.main()

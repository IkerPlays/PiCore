"""POST /api/hwtest: el resultado de la prueba tactil se guarda en la Pi (esquema cerrado) y `pcpi-doctor --report` lo incluye."""
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "home"))
T = Path(tempfile.mkdtemp())
ENV = {"PCPI_CONF": str(T / "none.conf"), "PCPI_MODE_FILE": str(T / "mode"), "PCPI_RUN_DIR": str(T / "run"), "PCPI_NOWPLAYING": str(T / "np.json"),
       "PCPI_VOICE_STATE": str(T / "v.json"), "PCPI_TIMERS": str(T / "t.json"), "PCPI_BOOKMARKS": str(T / "bm.json"), "PCPI_MUSIC_DIR": str(T / "music"),
       "PCPI_HWTEST": str(T / "hwtest.json")}
import server  # noqa: E402

BUENO = {"level": "bien", "err_mean": 12.3, "err_max": 31, "fingers": 2, "w": 1024, "h": 600}


class ApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.update(ENV)
        cls.srv = server.make_server("127.0.0.1", 0)
        cls.base = "http://127.0.0.1:%d" % cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def setUp(self):
        os.environ.update(ENV)
        Path(ENV["PCPI_HWTEST"]).unlink(missing_ok=True)

    def post(self, body, hdr=True):
        r = urllib.request.Request(self.base + "/api/hwtest", data=json.dumps(body).encode(), headers={"X-PCPI": "1"} if hdr else {})
        try:
            with urllib.request.urlopen(r) as resp:
                return resp.status
        except urllib.error.HTTPError as e:
            return e.code

    def test_valid_result_is_saved_with_a_closed_schema(self):
        self.assertEqual(self.post(dict(BUENO, extra="no se guarda", otro={"x": 1})), 200)
        d = json.loads(Path(ENV["PCPI_HWTEST"]).read_text())
        self.assertEqual(set(d), {"level", "err_mean", "err_max", "fingers", "w", "h", "at"})
        self.assertEqual((d["level"], d["fingers"], d["w"]), ("bien", 2, 1024))
        self.assertEqual(server.hwtest_load()["level"], "bien")

    def test_matrix_is_validated_and_normalised(self):
        self.assertEqual(self.post(dict(BUENO, level="invertido-x", matrix="-1 0 1 -0 1 0")), 200)
        self.assertEqual(json.loads(Path(ENV["PCPI_HWTEST"]).read_text())["matrix"], "-1 0 1 0 1 0")
        for malo in ("hola", "1 0 0", "9 0 0 0 1 0", "1 0 0 0 1 0; reboot", 5):
            self.assertEqual(self.post(dict(BUENO, matrix=malo)), 400, malo)

    def test_bad_input_is_rejected_and_nothing_is_written(self):
        for body in ({}, dict(BUENO, level="<script>"), dict(BUENO, level=None), dict(BUENO, err_mean="mucho"), dict(BUENO, fingers=True),
                     dict(BUENO, w=float("nan")), {"level": "bien"}):
            self.assertEqual(self.post(body), 400, body)
        self.assertFalse(Path(ENV["PCPI_HWTEST"]).exists())

    def test_needs_the_header_and_numbers_are_clamped(self):
        self.assertEqual(self.post(BUENO, hdr=False), 403)
        self.assertFalse(Path(ENV["PCPI_HWTEST"]).exists())
        self.assertEqual(self.post(dict(BUENO, err_max=99999999, fingers=500, w=-5)), 200)
        d = json.loads(Path(ENV["PCPI_HWTEST"]).read_text())
        self.assertEqual((d["err_max"], d["fingers"], d["w"]), (5000, 20, 0))

    def test_load_ignores_a_corrupt_file(self):
        Path(ENV["PCPI_HWTEST"]).write_text("{roto")
        self.assertIsNone(server.hwtest_load())
        Path(ENV["PCPI_HWTEST"]).write_text(json.dumps({"level": "hackeado"}))
        self.assertIsNone(server.hwtest_load())


class DoctorTest(unittest.TestCase):
    def test_the_report_includes_the_last_touch_test(self):
        t = Path(tempfile.mkdtemp())
        f = t / "hwtest.json"
        out = t / "informe.txt"
        env = dict(os.environ, HOME=str(t), PCPI_CONF=str(t / "pcpi.conf"), PCPI_HWTEST=str(f), PCPI_PORT="1", PATH=str(ROOT / "bin") + os.pathsep + os.environ["PATH"])
        subprocess.run(["bash", str(ROOT / "bin" / "pcpi-doctor"), "--report", str(out)], capture_output=True, text=True, env=env, timeout=90)
        self.assertIn("(ninguna todavia)", out.read_text(encoding="utf-8"))
        f.write_text(json.dumps({"level": "invertido-x", "err_max": 800, "matrix": "-1 0 1 0 1 0"}))
        subprocess.run(["bash", str(ROOT / "bin" / "pcpi-doctor"), "--report", str(out)], capture_output=True, text=True, env=env, timeout=90)
        texto = out.read_text(encoding="utf-8")
        self.assertIn("ultima prueba tactil", texto)
        self.assertIn('"level": "invertido-x"', texto)


if __name__ == "__main__":
    unittest.main()

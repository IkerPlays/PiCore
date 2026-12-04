import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class InformeDeDoctor(unittest.TestCase):
    def test_report_guarda_un_informe_sin_colores_y_sin_contraseñas(self):
        t = Path(tempfile.mkdtemp())
        conf = t / "pcpi.conf"
        conf.write_text("[pihole]\nurl = http://localhost\npassword = SECRETISIMA\n")
        out = t / "informe.txt"
        env = dict(os.environ, HOME=str(t), PCPI_CONF=str(conf), PATH=str(ROOT / "bin") + os.pathsep + os.environ["PATH"], PCPI_PORT="1")
        r = subprocess.run(["bash", str(ROOT / "bin" / "pcpi-doctor"), "--report", str(out)], capture_output=True, text=True, env=env, timeout=90)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        texto = out.read_text(encoding="utf-8")
        self.assertIn("# Informe de PiCore", texto)
        self.assertIn("## Configuracion", texto)
        self.assertIn("password = ******", texto)
        self.assertNotIn("SECRETISIMA", texto)
        self.assertNotIn("\x1b[", texto)                           # sin codigos de color
        self.assertIn("Revisalo antes de compartirlo", r.stdout)

    def test_el_informe_lleva_datos_crudos_de_audio_y_bluetooth_con_las_direcciones_tapadas(self):
        t = Path(tempfile.mkdtemp())
        shims = t / "shims"
        shims.mkdir()
        for nombre, cuerpo in (("wpctl", "echo \"PipeWire 'pipewire-0' [1.0.5, iker@picore, cookie:1]\"; echo ' ├─ Sinks:'; echo ' │  *   49. Altavoz  [vol: 0.40]'"),
                               ("bluetoothctl", 'case "$1" in devices) echo "Device AA:BB:CC:DD:EE:FF Auriculares";; show) echo "Controller 11:22:33:44:55:66 (public)";; esac')):
            f = shims / nombre
            f.write_text("#!/bin/sh\n" + cuerpo + "\n")
            f.chmod(0o755)
        devs = t / "devices"
        devs.write_text('N: Name="ILITEK ILITEK-TP"\nB: PROP=2\n\n')
        out = t / "informe.txt"
        env = dict(os.environ, HOME=str(t), PCPI_CONF=str(t / "pcpi.conf"), PCPI_INPUT_DEVICES=str(devs), PCPI_PORT="1",
                   PATH=str(shims) + os.pathsep + str(ROOT / "bin") + os.pathsep + os.environ["PATH"])
        subprocess.run(["bash", str(ROOT / "bin" / "pcpi-doctor"), "--report", str(out)], capture_output=True, text=True, env=env, timeout=90)
        texto = out.read_text(encoding="utf-8")
        self.assertIn("## Datos crudos de audio, Bluetooth", texto)
        self.assertIn("### wpctl status", texto)
        self.assertIn("Altavoz  [vol: 0.40]", texto)                 # lo que hace falta para arreglar el analisis de wpctl
        self.assertIn("audio-devices.json", texto)                   # y lo que la sesion publico a partir de ello
        self.assertIn("Device AA:BB:CC:XX:XX:XX Auriculares", texto)  # direccion a medias
        self.assertNotIn("DD:EE:FF", texto)
        self.assertNotIn("44:55:66", texto)
        self.assertNotIn("iker@picore", texto)
        self.assertIn("USUARIO@EQUIPO", texto)
        self.assertIn("ILITEK ILITEK-TP", texto)

    def doctor_con_voltaje(self, volts):
        t = Path(tempfile.mkdtemp())
        shims = t / "shims"
        shims.mkdir()
        f = shims / "vcgencmd"
        f.write_text('#!/bin/sh\ncase "$1" in get_throttled) echo "throttled=0x0";; measure_temp) echo "temp=45.0\'C";; pmic_read_adc) echo "   EXT5V_V volt(24)=%sV"; echo "   3V3_SYS_V volt(20)=3.30000000V";; esac\n' % volts)
        f.chmod(0o755)
        env = dict(os.environ, HOME=str(t), PCPI_CONF=str(t / "pcpi.conf"), PCPI_PORT="1", PATH=str(shims) + os.pathsep + str(ROOT / "bin") + os.pathsep + os.environ["PATH"])
        return subprocess.run(["bash", str(ROOT / "bin" / "pcpi-doctor")], capture_output=True, text=True, env=env, timeout=90).stdout

    def test_el_doctor_avisa_de_claves_mal_escritas_en_pcpi_conf(self):
        t = Path(tempfile.mkdtemp())
        conf = t / "pcpi.conf"
        conf.write_text("[ui]\nscal = 110\n", encoding="utf-8")
        env = dict(os.environ, HOME=str(t), PCPI_CONF=str(conf), PCPI_CONF_EXAMPLE=str(ROOT / "config" / "pcpi.conf.example"), PCPI_PORT="1",
                   PATH=str(ROOT / "bin") + os.pathsep + os.environ["PATH"])
        mal = subprocess.run(["bash", str(ROOT / "bin" / "pcpi-doctor")], capture_output=True, text=True, env=env, timeout=90).stdout
        self.assertIn("pcpi.conf tiene cosas que no se entienden", mal)
        self.assertIn("«scale»", mal)
        conf.write_text("[ui]\nscale = 110\n", encoding="utf-8")
        bien = subprocess.run(["bash", str(ROOT / "bin" / "pcpi-doctor")], capture_output=True, text=True, env=env, timeout=90).stdout
        self.assertIn("pcpi.conf: sin claves desconocidas", bien)

    def test_el_informe_incluye_lo_que_publica_la_sesion_con_las_direcciones_tapadas(self):
        t = Path(tempfile.mkdtemp())
        run = t / "run"
        run.mkdir()
        (run / "bt.json").write_text('{"available": true, "devices": [{"address": "AA:BB:CC:DD:EE:FF", "name": "Casco"}]}')
        (run / "mic.json").write_text('{"state": "done", "level": "bien"}')
        out = t / "informe.txt"
        env = dict(os.environ, HOME=str(t), PCPI_CONF=str(t / "pcpi.conf"), PCPI_RUN_DIR=str(run), PCPI_PORT="1", PATH=str(ROOT / "bin") + os.pathsep + os.environ["PATH"])
        subprocess.run(["bash", str(ROOT / "bin" / "pcpi-doctor"), "--report", str(out)], capture_output=True, text=True, env=env, timeout=90)
        texto = out.read_text(encoding="utf-8")
        self.assertIn('"name": "Casco"', texto)
        self.assertIn("AA:BB:CC:XX:XX:XX", texto)
        self.assertNotIn("DD:EE:FF", texto)
        self.assertIn('"level": "bien"', texto)
        self.assertIn("(no existe)", texto)                          # audio.json no estaba

    def test_el_doctor_enseña_la_correccion_del_tactil_si_hay_una(self):
        t = Path(tempfile.mkdtemp())
        devs = t / "devices"
        devs.write_text('N: Name="ILITEK ILITEK-TP"\nB: PROP=2\n\n')
        regla = t / "99-pcpi-touch.rules"
        env = dict(os.environ, HOME=str(t), PCPI_CONF=str(t / "pcpi.conf"), PCPI_INPUT_DEVICES=str(devs), PCPI_UDEV_RULES=str(regla), PCPI_PORT="1",
                   PATH=str(ROOT / "bin") + os.pathsep + os.environ["PATH"])
        sin = subprocess.run(["bash", str(ROOT / "bin" / "pcpi-doctor")], capture_output=True, text=True, env=env, timeout=90).stdout
        self.assertIn("pantalla tactil detectada", sin)
        self.assertNotIn("correccion de tactil puesta", sin)
        regla.write_text('ATTRS{name}=="ILITEK ILITEK-TP", ENV{LIBINPUT_CALIBRATION_MATRIX}="-1 0 1 0 1 0"\n')
        con = subprocess.run(["bash", str(ROOT / "bin" / "pcpi-doctor")], capture_output=True, text=True, env=env, timeout=90).stdout
        self.assertIn("correccion de tactil puesta: matriz -1 0 1 0 1 0", con)

    def test_el_doctor_comprueba_pipewire_si_hay_wpctl(self):
        t = Path(tempfile.mkdtemp())
        shims = t / "shims"
        shims.mkdir()
        for nombre, cuerpo in (("wpctl", "exit 0"), ("systemctl", 'case "$*" in *"is-active"*pipewire*) exit 0;; *"is-active"*wireplumber*) exit 3;; esac; exit 0')):
            f = shims / nombre
            f.write_text("#!/bin/sh\n" + cuerpo + "\n")
            f.chmod(0o755)
        env = dict(os.environ, HOME=str(t), PCPI_CONF=str(t / "pcpi.conf"), PCPI_PORT="1", PATH=str(shims) + os.pathsep + str(ROOT / "bin") + os.pathsep + os.environ["PATH"])
        salida = subprocess.run(["bash", str(ROOT / "bin" / "pcpi-doctor")], capture_output=True, text=True, env=env, timeout=90).stdout
        self.assertIn("pipewire activo", salida)
        self.assertIn("wireplumber no esta activo", salida)

    def test_el_doctor_comprueba_el_servicio_bluetooth(self):
        t = Path(tempfile.mkdtemp())
        shims = t / "shims"
        shims.mkdir()
        for nombre, cuerpo in (("bluetoothctl", "exit 1"), ("systemctl", 'case "$*" in *"is-active"*bluetooth*) exit 3;; esac; exit 0')):
            f = shims / nombre
            f.write_text("#!/bin/sh\n" + cuerpo + "\n")
            f.chmod(0o755)
        env = dict(os.environ, HOME=str(t), PCPI_CONF=str(t / "pcpi.conf"), PCPI_PORT="1", PATH=str(shims) + os.pathsep + str(ROOT / "bin") + os.pathsep + os.environ["PATH"])
        salida = subprocess.run(["bash", str(ROOT / "bin" / "pcpi-doctor")], capture_output=True, text=True, env=env, timeout=90).stdout
        self.assertIn("el servicio bluetooth no esta activo", salida)

    def test_el_doctor_cuenta_avisos_y_errores_al_final(self):
        import re
        t = Path(tempfile.mkdtemp())
        env = dict(os.environ, HOME=str(t), PCPI_CONF=str(t / "pcpi.conf"), PCPI_PORT="1", PATH=str(ROOT / "bin") + os.pathsep + os.environ["PATH"])
        salida = subprocess.run(["bash", str(ROOT / "bin" / "pcpi-doctor")], capture_output=True, text=True, env=env, timeout=90).stdout
        ultima = [l for l in salida.splitlines() if l.strip()][-1]
        self.assertRegex(ultima, r"(\d+ error\(es\) y \d+ aviso\(s\))|(hay \d+ aviso\(s\))|Todo correcto")
        previas = [l for l in salida.splitlines() if l.strip()][:-1]                       # sin la frase final, que tambien lleva «✘»
        n_malos = len([l for l in previas if re.match(r"\s*(\x1b\[[0-9;]*m)?✘", l)])               # las lineas empiezan con el color
        if "error(es)" in ultima:
            self.assertIn("%d error(es)" % n_malos, ultima)                                 # el numero del final coincide con los ✘ de arriba

    def test_el_voltaje_de_la_entrada_de_5v_se_valora(self):
        self.assertIn("entrada de 5 V: 4.97800000 V", self.doctor_con_voltaje("4.97800000"))
        self.assertIn("algo baja", self.doctor_con_voltaje("4.72000000"))
        self.assertIn("muy baja", self.doctor_con_voltaje("4.50000000"))

    def doctor_con_camara(self, ffmpeg_sale_con):
        t = Path(tempfile.mkdtemp())
        shims = t / "shims"
        shims.mkdir()
        f = shims / "ffmpeg"
        f.write_text("#!/bin/sh\nexit %d\n" % ffmpeg_sale_con)
        f.chmod(0o755)
        cam = t / "video0"
        cam.write_text("")
        env = dict(os.environ, HOME=str(t), PCPI_CONF=str(t / "pcpi.conf"), PCPI_CAMERA_DEVICE=str(cam), PCPI_PORT="1",
                   PATH=str(shims) + os.pathsep + str(ROOT / "bin") + os.pathsep + os.environ["PATH"])
        return subprocess.run(["bash", str(ROOT / "bin" / "pcpi-doctor")], capture_output=True, text=True, env=env, timeout=90).stdout

    def doctor_con_dispositivos(self, texto):
        t = Path(tempfile.mkdtemp())
        f = t / "devices"
        f.write_text(texto)
        env = dict(os.environ, HOME=str(t), PCPI_CONF=str(t / "pcpi.conf"), PCPI_INPUT_DEVICES=str(f), PCPI_PORT="1",
                   PATH=str(ROOT / "bin") + os.pathsep + os.environ["PATH"])
        return subprocess.run(["bash", str(ROOT / "bin" / "pcpi-doctor")], capture_output=True, text=True, env=env, timeout=90).stdout

    def test_detecta_la_pantalla_tactil_y_avisa_si_no_hay(self):
        teclado = 'I: Bus=0003 Vendor=046d Product=c31c Version=0110\nN: Name="Logitech USB Keyboard"\nB: PROP=0\nB: EV=120013\n\n'
        tactil = 'I: Bus=0003 Vendor=222a Product=0001 Version=0110\nN: Name="ILITEK ILITEK-TP"\nB: PROP=2\nB: EV=b\n\n'
        con = self.doctor_con_dispositivos(teclado + tactil)
        self.assertIn("pantalla tactil detectada: ILITEK ILITEK-TP", con)
        sin = self.doctor_con_dispositivos(teclado)
        self.assertNotIn("pantalla tactil detectada", sin)
        self.assertIn("no detecto ninguna pantalla tactil", sin)
        directo = self.doctor_con_dispositivos('N: Name="Panel raro"\nB: PROP=2\n\n')               # sin «touch» en el nombre, pero el nucleo lo marca como directo
        self.assertIn("pantalla tactil detectada: Panel raro", directo)

    def test_la_camara_se_prueba_con_un_fotograma_de_verdad(self):
        self.assertIn("la camara da imagen", self.doctor_con_camara(0))
        malo = self.doctor_con_camara(1)
        self.assertNotIn("la camara da imagen", malo)
        self.assertIn("existe pero no da imagen", malo)


if __name__ == "__main__":
    unittest.main()

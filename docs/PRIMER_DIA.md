# El día que llegue la Raspberry Pi: lista de comprobación

Una hoja para tenerla delante con la Pi montada. El detalle de cada paso está en el [tutorial](TUTORIAL.md); aquí solo van **el orden, qué mirar y qué hacer si falla**.

> **Sé claro con tu yo del futuro:** PiCore está probado con tests automáticos, un «Pi virtual» y simulaciones. **Nunca se ha probado en una Raspberry Pi real**, así que algo fallará. Eso es normal: cada fallo que apuntes ayuda a arreglarlo. Haz las pruebas **una a una**: si cambias tres cosas a la vez, no sabrás cuál rompió algo.

## Antes de que llegue (puedes hacerlo ya)

- [ ] Grabar la microSD con Raspberry Pi Imager desde tu PC ([Paso 2](TUTORIAL.md#paso-2-preparar-la-microsd)): usuario, contraseña, Wi-Fi de casa y SSH activado
- [ ] Probar la pantalla táctil y la cámara con el micro en tu portátil (si no responden ahí, no es culpa de la Pi)
- [ ] Probar el emulador (en Windows: doble clic en `emular-windows.bat`; en Linux/Mac: `make emulate`) o la demo web, y apuntar qué te falta o qué no entiendes
- [ ] Tener a mano: cargador oficial de la Pi 5 (27 W), cable micro-HDMI a HDMI, USB del táctil, teclado
- [ ] Descargar este repositorio al portátil por si no hay internet en la Pi al principio

## Orden de montaje (con todo **apagado y desenchufado**)

1. [ ] Poner la microSD y el disipador o ventilador, si lo llevas
2. [ ] Pantalla: cable **micro-HDMI** a la Pi (el puerto **más cercano al USB-C de alimentación**, HDMI0) y el otro extremo a la pantalla
3. [ ] USB del táctil a un puerto USB de la Pi
4. [ ] Cámara y micrófono por USB
5. [ ] **Lo último:** alimentación. La pantalla debe encenderse y salir el escritorio en 1–2 minutos

| Si ves… | Haz… |
|---|---|
| No se enciende ninguna luz | No llega corriente: prueba otro cable y el cargador oficial de 27 W (USB-C) |
| La luz roja se enciende pero la verde no parpadea nunca | La Pi tiene corriente pero no arranca desde la microSD: sácala y vuelve a ponerla, o vuelve a grabarla con el Imager ([Paso 2](TUTORIAL.md#paso-2-preparar-la-microsd)) |
| Imagen cortada o de otro tamaño | [Paso 4](TUTORIAL.md#paso-4-primer-arranque): resolución `1024x600` |
| La luz verde parpadea (la Pi arranca) pero la pantalla queda negra | Prueba el **otro** micro-HDMI de la Pi (el más cercano al USB-C de alimentación es HDMI0) y, si la pantalla es de 1024x600, añade ` video=HDMI-A-1:1024x600@60` al final de la línea de `/boot/firmware/cmdline.txt` (Paso 4) |
| La pantalla se apaga sola a los pocos minutos | Es el apagado de pantalla de Raspberry Pi OS, no de PiCore (el brillo y el salvapantallas los lleva PiCore). `sudo raspi-config` → *Display Options* → *Screen Blanking* → desactivar (en modo Escritorio puede interesarte dejarlo, para ahorrar batería). No lo he podido comprobar en una Pi real |
| Todo se ve pequeño | Casa → Sistema → Preferencias → **Tamaño de la interfaz** (sube a 110–130 %); se recarga sola |
| Se toca en un sitio y responde en otro (táctil invertido, girado o desplazado) | Pasa la prueba de Casa → icono del sol → **Probar pantalla y táctil**: te dice qué le pasa y **te da el comando** (`pcpi-touch matriz "…"`). Lo ejecutas, reinicias (`sudo reboot`) y repites la prueba (si aún no es perfecto, la nueva matriz se aplica con `pcpi-touch sumar "…"`, que la compone con la anterior). Si va peor: `pcpi-touch normal`. Ten un teclado a mano por si el táctil queda inutilizable. **Sin probar en una pantalla real**: es la matriz estándar de libinput en una regla de udev |
| El táctil no responde | `pcpi-doctor` dice si la Pi lo ve («pantalla tactil detectada»). Otro puerto o cable USB; en la Pi 5 prueba los puertos azules (USB 3) y los negros por separado |

## Instalar y primera comprobación

1. [ ] `sudo apt update && sudo apt full-upgrade -y` y reiniciar ([Paso 4](TUTORIAL.md#paso-4-primer-arranque))
2. [ ] Clonar e instalar ([Paso 5](TUTORIAL.md#paso-5-meter-el-código-en-la-pi-e-instalarlo)); empieza **sin opciones extra** y añade después lo que quieras (`--voice`, `--camera`, `--stats`...)
3. [ ] `pcpi-doctor` y **mirar los avisos amarillos y rojos** uno por uno
4. [ ] Reiniciar: tiene que arrancar solo el vídeo de inicio, la carga y la pantalla de Casa

## Probar cada cosa, en este orden

| # | Prueba | Cómo | Qué es éxito |
|---|---|---|---|
| 1 | Pantalla y táctil | Casa → icono del sol → **Probar pantalla y táctil** (o di «prueba el táctil») | Los 5 colores salen limpios, el táctil dice «Bien: el tacto cae donde tocas» y en «Zonas muertas» las 40 celdas se ponen verdes. Si dice invertido, desplazado, girado o de otra escala, lo dice con palabras (y entonces cuéntamelo con el modelo de la pantalla) |
| 1b | Pantalla de Casa | Mirar y tocar | Reloj, tiempo y botones responden al tacto |
| 2 | Brillo | Icono del sol → deslizante | Cambia el brillo de verdad (si no, `pcpi-doctor` lo dice) |
| 3 | Sonido | Icono del sol → **Probar sonido**, o `pcpi-setup sonido` para elegir la salida; en *Audio y Bluetooth*, **Izquierda y derecha** | Suenan dos tonos suaves. En «izquierda y derecha» el grave sale solo por la izquierda y el agudo solo por la derecha (si están cambiados, el altavoz está cruzado) |
| 4 | Modos | `pcpi-mode iker`, `pcpi-mode home` | Sale la pantalla de carga y cambia el modo |
| 5 | Wi-Fi | Icono de wifi | Se ve la red y hay internet |
| 6 | Micrófono | `arecord -l` y luego `pcpi-sound mic-test` (habla o da palmadas durante 3 s) | Dice «Se oye bien». También puedes usar el botón **Probar micrófono** de Casa → Sistema → Audio y Bluetooth. Si dice silencio o bajo, mira el micrófono elegido ahí |
| 7 | Cámara | `ls /dev/video*`, `pcpi-doctor` (saca un fotograma de prueba) y el botón de cámara de Casa | Sale la imagen. Si la cámara tiene dos `/dev/video*`, la de imagen suele ser la primera (`video0`) |
| 8 | Voz (si falla con «busy», mira [VOICE.md](VOICE.md#cambiar-el-micrófono)) | `./install.sh --voice`, decir «Hey Jarvis, qué hora es» | Pitido y respuesta hablada |
| 9 | Bluetooth | Casa → Sistema → Audio y Bluetooth | Aparece tu aparato, se conecta y suena por él |
| 10 | Mini pantalla | Solo si ya llegó: [Paso 10](TUTORIAL.md#paso-10-mini-pantalla-de-estado-opcional), `sudo i2cdetect -y 1` | Sale `3c` |

## Cómo contarme un fallo (para que se pueda arreglar)

Lo más fácil: ejecuta **`pcpi-doctor --report`** y pega el archivo `~/picore-informe.txt`: lleva el diagnóstico, tu configuración sin contraseñas y la salida cruda de audio (`wpctl`), Bluetooth, cámara y táctil (incluida la **última prueba de pantalla y táctil** que pasaste), con las direcciones Bluetooth a medias. Revísalo antes de compartirlo. Si prefieres hacerlo a mano, pega estas cuatro cosas:

1. Lo que hiciste y lo que esperabas
2. Lo que pasó de verdad (un pantallazo o la foto de la pantalla)
3. La salida de `pcpi-doctor`
4. Las últimas líneas del registro que toque: `journalctl -u pcpi-home -n 50` (servidor) o `journalctl --user -u pcpi-voice -n 50` (voz)

Y la versión de PiCore: sale arriba en la hoja **Sistema**.

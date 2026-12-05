# Novedades de PiCore (resumen por temas)

El detalle paso a paso, con fechas, está en el [registro de cambios](../CHANGELOG.md). Esto es la versión corta. Recuerda: **nada se ha probado todavía en una Raspberry Pi real**; todo lo de abajo está probado con tests automáticos, un «Pi virtual» y el simulador.

## Ajustes desde la pantalla (sin editar archivos)

- **Ciudad** del tiempo: se busca por nombre con el teclado en pantalla.
- **Pi-hole:** «Conectar Pi-hole» guarda la contraseña y la prueba al momento.
- **Salvapantallas y modo noche:** activar, minutos de espera, horas y brillo de noche (hoja Sistema).
- Las alertas de la hoja Sistema traen su botón («Elegir ciudad», «Conectar Pi-hole», «Abrir Wi-Fi»).
- El servidor solo escribe una lista cerrada de ajustes y valida cada valor.

## Audio y Bluetooth

- Hoja **Audio y Bluetooth** (Casa): busca, empareja, conecta y olvida auriculares o altavoces; elige la **salida** y el **micrófono**.
- Por voz: «conecta los auriculares», «pon el sonido en el altavoz de la Pi», «qué micrófono uso».
- Reconecta solo al último aparato al arrancar. Sin PIN; el micrófono Bluetooth es de manos libres. **Sin probar con aparatos reales.**
- `pcpi-bt` y `pcpi-sound devices` en la terminal; `pcpi-doctor` comprueba adaptador, bloqueo y puente ALSA–PipeWire.
- **Probar sonido** y **Probar micrófono** (graba 3 s y dice si se oye) en la misma hoja; en la terminal, `pcpi-sound mic-test`. `pcpi-setup micro` también avisa si no se oye.
- Muestra la batería de los auriculares (si informan de ella) y «Olvidar» pide confirmar con una segunda pulsación.
- `pcpi-doctor` saca un fotograma de prueba de la cámara.

## Pantalla táctil

- **Probar pantalla y táctil** (Casa → icono del sol, o «prueba el táctil»): cinco colores a pantalla completa, un test de 5 puntos que dice si el táctil está **invertido, girado, desplazado o a otra escala** (y da el comando `pcpi-touch matriz "…"` que lo corrige) y una rejilla de **zonas muertas**.
- **Tamaño de la interfaz** (80–130 %) en Preferencias, o por voz («haz la letra más grande»).
- La **hoja Sistema** enseña la entrada de 5 V de la Pi 5 y avisa si la fuente o la batería se quedan justas.
- `pcpi-doctor` detecta la pantalla táctil y saca un fotograma de la cámara; `pcpi-doctor --report` incluye datos crudos para depurar.

- Botones y zonas de toque de al menos ~40–44 px en la barra de Casa, los interruptores, la hoja de audio y la barra de Iker (antes algunos medían 21–34 px). Hay pruebas automáticas que lo vigilan.
- La carga ya no tiene el efecto «x2»: la barra sigue la carga real de 0 a 100 %.
- Nueva lista para el día que llegue la Pi: [PRIMER_DIA.md](PRIMER_DIA.md).

## Voz (Whisper, sin nube)

Además de la hora, el tiempo, los modos, la música y el brillo, ahora entiende:

- **Temporizadores con nombre** («para la pasta»), «añade un minuto», «avísame en veinte minutos», alarmas **diarias**.
- **Notas y listas:** «toma nota…», «lee mi última nota», «añade leche a la lista de la compra», «cuántas notas tengo».
- **Información:** el tiempo de **mañana**, la hora en otras ciudades, el próximo evento, cuánto espacio libre queda, la temperatura de la Pi, la wifi, qué canción suena, cuánto falta para Navidad.
- **Otras:** «repite», «qué puedes hacer», «tira un dado», «cara o cruz», «elige entre pizza o pasta», «piedra, papel o tijera», «pon un pomodoro», «suma uno al contador de agua», «dime la tabla del 7», «dime un dato curioso», «dime un número al azar entre 1 y 10», «cuéntame un chiste», «deletrea hola».
- **Cuentas y unidades:** «cuánto es 12 por 5», «el 20 por ciento de 50», «cuántos kilómetros son 10 millas», «pasa 20 grados a fahrenheit».
- **Fechas:** «qué hora será dentro de veinte minutos», «en qué año estamos», «qué día cae el 25 de diciembre», «cuántos días tiene febrero».
- **La voz maneja la pantalla:** «abre el tiempo», «abre los temporizadores», «abre Musix», «cierra esto», «pon la canción Aurora», «pon el modo aleatorio».
- **Cortesía:** «cómo te llamas», «me oyes», «buenas noches».

La lista completa está en el [tutorial](TUTORIAL.md#qué-puedes-pedir). La palabra de activación por defecto es «Hey Jarvis».

## Modo Iker y Musix

- Notas: **fijar** arriba, **duplicar**, contador (con tiempo de lectura) y Ctrl+P.
- MP3 Player: **repetir** (todo / una / nada) y **búsqueda** cuando hay muchas canciones.
- Temporizadores: botón **+1 min**.
- Modo Dev: el historial de la consola se recuerda y hay más órdenes rápidas.

## La web (picoreweb.netlify.app)

- **Portada** que explica qué es, para qué sirve, cómo funciona, cómo instalarlo y preguntas frecuentes, con tema claro/oscuro.
- **Simulador** con barra de **voz escrita**, **visita guiada** de 15 pasos, atajos de teclado y botón «Copiar enlace».

## Calidad

- Casi 900 tests, incluida la comprobación de que el JavaScript de todas las páginas es válido y una tabla de frases de voz para detectar solapes.
- `make rapido` (≈3 min) para comprobar sin abrir el navegador.

## Efectos y web

- **Toda la interfaz:** destello al tocar, tarjetas que se hunden al pulsarlas y cifras de ancho fijo (se apaga con «reducir movimiento»).
- **Portada web:** secciones que aparecen al hacer scroll, barra de progreso, botón «Volver arriba», pestañas con flechas del teclado y barra superior fija.
- **Simulador:** tecla «?» para ver los atajos, y se puede añadir a la pantalla de inicio del móvil.
- **Regenerar capturas:** `make capturas`.

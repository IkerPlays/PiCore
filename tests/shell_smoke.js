// Portada y carcasa del simulador: pestañas con teclado, «Volver arriba», barra de progreso, tecla «?», enlace ?say=, aria-pressed.
// Uso: node shell_smoke.js URL
const { chromium } = require('playwright');
const base = process.argv[2];
const resultados = [];
const check = (nombre, ok, extra) => resultados.push({ nombre, ok: !!ok, extra });
(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 }, locale: 'es-ES' });
  const errores = [];
  // --- portada
  const p = await ctx.newPage();
  p.on('pageerror', e => errores.push('portada: ' + e.message));
  await p.goto(base + '/');
  await p.focus('.tabs button[data-m=casa]'); await p.keyboard.press('ArrowRight');
  check('las pestañas se mueven con las flechas', await p.evaluate(() => document.querySelector('.mode.on').dataset.m) === 'iker');
  await p.keyboard.press('End'); await p.keyboard.press('ArrowRight');
  check('las flechas dan la vuelta (Fin y luego derecha vuelve a Casa)', await p.evaluate(() => document.querySelector('.mode.on').dataset.m) === 'casa');
  check('«Volver arriba» empieza oculto', await p.evaluate(() => !document.getElementById('top').classList.contains('on')));
  await p.evaluate(() => scrollTo(0, 1500)); await p.waitForTimeout(500);
  check('«Volver arriba» sale al bajar', await p.evaluate(() => document.getElementById('top').classList.contains('on')));
  check('la barra de progreso avanza', await p.evaluate(() => /scaleX\(0?\.\d+|scaleX\(1/.test(document.getElementById('prog').style.transform)));
  check('la barra superior marca la sección que se lee', await p.evaluate(() => !!document.querySelector('.nav nav a[aria-current]')));
  await p.click('#top'); await p.waitForTimeout(1200);
  check('«Volver arriba» sube', await p.evaluate(() => scrollY < 50));
  const chips = await p.$$eval('a.chip-say', a => a.map(x => x.getAttribute('href')));
  check('hay frases de ejemplo que abren el simulador', chips.length >= 6 && chips.every(h => h.startsWith('/simulador?say=')), chips.length);
  // --- simulador
  const s = await ctx.newPage();
  s.on('pageerror', e => errores.push('simulador: ' + e.message));
  await s.goto(base + '/simulador'); await s.waitForTimeout(800);
  await s.keyboard.press('?');
  check('la tecla ? abre la ayuda de atajos', await s.evaluate(() => !document.getElementById('keys').hidden));
  await s.keyboard.press('Escape');
  check('Esc cierra la ayuda', await s.evaluate(() => document.getElementById('keys').hidden));
  check('los botones de modo dicen cuál está activo (aria-pressed)', await s.evaluate(() => [...document.querySelectorAll('button[data-m]')].some(b => b.getAttribute('aria-pressed') === 'true')));
  check('el simulador ofrece abrir Casa sin la carcasa (para probar el táctil)', await s.evaluate(() => { const a = document.getElementById('fullscr'); return !!a && a.getAttribute('href') === '/app?bare'; }).catch(() => false));
  const s2 = await ctx.newPage();
  await s2.goto(base + '/simulador?say=' + encodeURIComponent('cuánto es 12 por 5')); await s2.waitForTimeout(5000);
  check('?say= ejecuta la orden al abrir', /Son 60/.test(await s2.textContent('#reply')), await s2.textContent('#reply'));
  // --- la voz abre y cierra hojas de Casa (canal /api/ui)
  const c = await ctx.newPage();
  c.on('pageerror', e => errores.push('casa: ' + e.message));
  await c.goto(base + '/app?bare=1'); await c.waitForTimeout(2500);
  for (const [frase, panel] of [['abre el tiempo', 'wpanel'], ['abre los temporizadores', 'tpanel'], ['abre musix', 'mxpanel']]) {
    await c.evaluate(f => window.PCPI_DEMO.say(f), frase);
    const abre = await c.waitForFunction(id => document.getElementById(id).classList.contains('on'), panel, { timeout: 9000 }).then(() => true).catch(() => false);
    check('la voz abre la hoja: ' + frase, abre);
    await c.evaluate(() => window.PCPI_DEMO.say('cierra esto'));
    const cierra = await c.waitForFunction(id => !document.getElementById(id).classList.contains('on'), panel, { timeout: 9000 }).then(() => true).catch(() => false);
    check('«cierra esto» la cierra (' + panel + ')', cierra);
  }
  const chip = await c.evaluate(() => { const r = document.getElementById('chip-sys').getBoundingClientRect(); const h = [1, 2, 3, 4].map(d => { const e = document.elementFromPoint(r.left + r.width / 2, r.bottom + d); return e && e.id; }); return h.join(','); });
  check('los iconos de la barra responden al toque un poco fuera de su dibujo (zona >= 44 px)', chip === 'chip-sys,chip-sys,chip-sys,chip-sys', String(chip));
  // --- audio y Bluetooth (aparatos de mentira): elegir salida, emparejar/conectar y que el sonido salga por los auriculares
  await c.evaluate(() => window.PCPI_DEMO.say('abre los ajustes'));
  await c.waitForFunction(() => { const e = document.getElementById('pf-ui_scale'); return e && e.textContent.trim() !== ''; }, null, { timeout: 6000 }).catch(() => {});
  const antes = await c.evaluate(() => document.getElementById('pf-ui_scale') && document.getElementById('pf-ui_scale').textContent);
  await c.evaluate(() => document.querySelector('#prefs button[data-k="ui_scale"][data-d="10"]').click());
  check('el tamaño de la interfaz sube 10 puntos en Preferencias (100 % → 110 %)', await c.waitForFunction(() => document.getElementById('pf-ui_scale').textContent === '110 %', null, { timeout: 3000 }).then(() => true).catch(() => false), String(antes));
  await c.evaluate(() => window.PCPI_DEMO.say('cierra esto'));
  await c.evaluate(() => window.PCPI_DEMO.say('abre el bluetooth'));
  check('la voz abre la hoja de audio y Bluetooth', await c.waitForFunction(() => document.getElementById('apanel').classList.contains('on'), null, { timeout: 9000 }).then(() => true).catch(() => false));
  check('la hoja lista el altavoz de la Pi y los auriculares de ejemplo', await c.waitForFunction(() => document.querySelectorAll('#a-out .adev').length >= 1 && document.querySelectorAll('#a-bt .adev').length >= 1, null, { timeout: 9000 }).then(() => true).catch(() => false));
  await c.click('#a-bt button[aria-label="Olvidar Auriculares demo"]');
  check('«Olvidar» pide confirmación (¿Seguro?) y no borra con un solo toque', await c.waitForFunction(() => [...document.querySelectorAll('#a-bt button.armed')].some(b => b.textContent === '¿Seguro?') && document.querySelectorAll('#a-bt .adev').length >= 1, null, { timeout: 3000 }).then(() => true).catch(() => false));
  await c.click('#a-bt button.armed');
  check('con la segunda pulsación «Olvidar» sí lo olvida (vuelve a ofrecer Emparejar)', await c.waitForSelector('#a-bt button[aria-label="Emparejar Auriculares demo"]', { timeout: 6000 }).then(() => true).catch(() => false));
  await c.click('#a-bt button[aria-label="Emparejar Auriculares demo"]');
  check('conectar los auriculares los deja como salida de sonido (En uso)', await c.waitForFunction(() => [...document.querySelectorAll('#a-out .adev.on .nm')].some(x => x.textContent === 'Auriculares demo'), null, { timeout: 12000 }).then(() => true).catch(() => false));
  check('aparece el icono de Bluetooth en Casa', await c.evaluate(() => !document.getElementById('chip-bt').hidden));
  await c.click('#a-out .adev:not(.on)'); // vuelve al altavoz de la Pi
  check('elegir otra salida la cambia', await c.waitForFunction(() => [...document.querySelectorAll('#a-out .adev.on .nm')].some(x => x.textContent === 'Altavoz de la Pi'), null, { timeout: 9000 }).then(() => true).catch(() => false));
  const chicos = await c.evaluate(() => [...document.querySelectorAll('#apanel button:not(.sw)')].filter(b => { const r = b.getBoundingClientRect(); return r.width && (r.height < 40 || r.width < 40); }).map(b => (b.id || b.textContent.trim()) + ':' + Math.round(b.getBoundingClientRect().height)));
  check('los botones de la hoja de audio se pueden tocar con el dedo (>= 40 px)', chicos.length === 0, chicos.join(', '));
  const sw = await c.evaluate(() => { const s = document.getElementById('a-bt-sw').getBoundingClientRect(); const f = document.elementFromPoint(s.left + s.width / 2, s.bottom + 5); return f && f.id; });
  check('el interruptor de Bluetooth responde al toque un poco fuera de su dibujo', sw === 'a-bt-sw', String(sw));
  await c.click('#a-test-lr');
  check('«Izquierda y derecha» avisa de lo que suena', await c.waitForFunction(() => document.getElementById('a-test-msg').textContent.startsWith('Izquierda'), null, { timeout: 3000 }).then(() => true).catch(() => false));
  await c.click('#a-test');
  check('«Probar sonido» de la hoja de audio dice que suena', await c.waitForFunction(() => document.getElementById('a-test-msg').textContent === 'Sonando…', null, { timeout: 3000 }).then(() => true).catch(() => false));
  await c.click('#a-mic');
  check('«Probar micrófono» dice «Grabando…»', await c.waitForFunction(() => document.getElementById('a-mic-msg').textContent.startsWith('Grabando'), null, { timeout: 3000 }).then(() => true).catch(() => false));
  check('y luego enseña el resultado de la prueba', await c.waitForFunction(() => document.getElementById('a-mic-msg').textContent.startsWith('Se oye bien'), null, { timeout: 12000 }).then(() => true).catch(() => false));
  await c.evaluate(() => window.PCPI_DEMO.say('cierra esto'));
  check('sin errores de JavaScript', errores.length === 0, errores.join(' | '));
  await browser.close();
  for (const r of resultados) console.log((r.ok ? 'OK   ' : 'FAIL ') + r.nombre + (r.ok ? '' : '  -> ' + r.extra));
  process.exit(resultados.every(r => r.ok) ? 0 : 1);
})();

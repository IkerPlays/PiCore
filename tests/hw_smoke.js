// Prueba de pantalla y tactil en un navegador de verdad: el analisis con numeros y el recorrido completo con toques en posiciones exactas.
// Uso: node hw_smoke.js URL
const { chromium } = require('playwright');
const base = process.argv[2];
const resultados = [];
const check = (nombre, ok, extra) => resultados.push({ nombre, ok: !!ok, extra: extra || '' });
(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1024, height: 600 } });
  const errores = [];
  page.on('pageerror', e => errores.push(e.message));
  page.on('console', m => { if (m.type() === 'error') errores.push('consola: ' + m.text()); });            // incluye los bloqueos de la politica CSP
  await page.goto(base + '/app?bare=1');
  await page.waitForTimeout(1200);

  // ---- 1) el analisis, con numeros (esquinas del 1024x600 y el centro)
  const T = [[102, 90], [922, 90], [102, 510], [922, 510], [512, 300]];
  const A = (f) => page.evaluate(([t, f]) => PCPIHwTest.analyze(t.map(([x, y]) => { const [mx, my] = ({ id: (a, b) => [a, b], dx: (a, b) => [a + 90, b + 5], ix: (a, b) => [1024 - a, b], iy: (a, b) => [a, 600 - b], r180: (a, b) => [1024 - a, 600 - b], sw: (a, b) => [b * 1024 / 600, a * 600 / 1024], esc: (a, b) => [a * 0.6, b * 0.6], ruido: (a, b) => [a + ((a * 7) % 200) - 100, b + ((b * 13) % 160) - 80] })[f](x, y); return { tx: x, ty: y, x: mx, y: my }; })), [T, f]);
  const casos = { id: 'bien', dx: 'desplazado', ix: 'invertido-x', iy: 'invertido-y', r180: 'girado-180', sw: 'girado-90', esc: 'escala' };
  const matrices = { id: undefined, dx: '1 0 -0.088 0 1 -0.008', ix: '-1 0 1 0 1 0', iy: '1 0 0 0 -1 1', r180: '-1 0 1 0 -1 1', sw: '0 1 0 1 0 0', esc: '1.667 0 0 0 1.667 0' };
  for (const f of Object.keys(casos)) {
    const r = await A(f);
    check('analyze: ' + f + ' -> ' + casos[f], r.level === casos[f], JSON.stringify(r));
    check('analyze: ' + f + ' propone la matriz que lo corrige', r.matrix === matrices[f], String(r.matrix));
  }
  const bueno = await page.evaluate(() => PCPIHwTest.analyze([{ tx: 100, ty: 100, x: 112, y: 95 }, { tx: 900, ty: 100, x: 890, y: 108 }, { tx: 100, ty: 500, x: 93, y: 510 }, { tx: 900, ty: 500, x: 905, y: 492 }, { tx: 500, ty: 300, x: 505, y: 307 }]));
  check('analyze: un dedo normal (errores de 10 px) es «bien»', bueno.level === 'bien' && bueno.ok, JSON.stringify(bueno));
  const mezcla = await page.evaluate(() => PCPIHwTest.analyze([{ tx: 102, ty: 90, x: 105, y: 92 }, { tx: 922, ty: 90, x: 925, y: 92 }, { tx: 102, ty: 510, x: 922, y: 510 }, { tx: 922, ty: 510, x: 102, y: 510 }, { tx: 512, ty: 300, x: 512, y: 300 }]));
  check('analyze: toques mezclados (unos bien, otros al reves) son «irregular», no una escala inventada', mezcla.level === 'irregular', JSON.stringify(mezcla));
  check('analyze: con menos de 3 toques pide mas', (await page.evaluate(() => PCPIHwTest.analyze([{ tx: 1, ty: 1, x: 1, y: 1 }]))).level === 'pocos');

  // ---- 2) el recorrido completo desde la hoja «Pantalla y sonido»
  await page.click('#chip-bright');
  await page.waitForSelector('#bpanel.on', { timeout: 3000 });
  check('la hoja de brillo tiene «Probar pantalla y táctil»', await page.isVisible('#v-hw'));
  await page.click('#v-hw');
  await page.waitForSelector('#hwtest:not([hidden])', { timeout: 3000 });
  check('al abrir la prueba el foco va a su primer boton', await page.evaluate(() => document.activeElement && document.activeElement.id === 'hw-colors'));
  const info = await page.textContent('#hw-info');
  check('el menu da la resolucion de la ventana', /1024 × 600/.test(info), info);

  const objetivos = async () => page.evaluate(() => [...document.querySelectorAll('#hwtest .hw-target')].map(e => { const b = e.getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; }));
  const recorrer = async (mover, desdeMenu = true) => {
    if (desdeMenu) await page.click('#hw-touch');           // «Repetir» ya arranca la prueba sin pasar por el menu
    await page.waitForSelector('#hwtest .hw-target', { timeout: 2000 });
    const t = await objetivos();
    for (const [x, y] of t) { const [mx, my] = mover(x, y); await page.mouse.click(mx, my); await page.waitForTimeout(40); }
    await page.waitForSelector('#hw-result', { timeout: 2000 });
    return [await page.getAttribute('#hw-result', 'data-level'), await page.textContent('#hw-verdict')];
  };
  let [lvl, txt] = await recorrer((x, y) => [x + 6, y - 4]);
  const cuerpo = await page.evaluate(() => window.PCPI_DEMO_LAST_HWTEST || null) || {};      // el simulador intercepta fetch y anota lo ultimo que le llego
  check('al acabar, la prueba manda el resultado a la Pi (/api/hwtest)', cuerpo.level === 'bien' && cuerpo.w === 1024 && !('matrix' in cuerpo), JSON.stringify(cuerpo));
  check('tocando los puntos con 6 px de error: bien', lvl === 'bien', lvl + ' · ' + txt);
  await page.click('#hw-again');
  [lvl, txt] = await recorrer((x, y) => [1024 - x, y], false);
  check('tocando el lado contrario en horizontal: eje horizontal invertido', lvl === 'invertido-x' && /horizontal/.test(txt), lvl + ' · ' + txt);
  check('y enseña el comando con la matriz que lo arregla', (await page.textContent('#hw-fix')).includes('pcpi-touch matriz -1 0 1 0 1 0'), await page.textContent('#hw-fix'));
  await page.click('#hw-again');
  [lvl, txt] = await recorrer((x, y) => [x - 5, y + 60], false);
  check('tocando 60 px mas abajo: desplazado hacia abajo', lvl === 'desplazado' && /hacia abajo/.test(txt), lvl + ' · ' + txt);
  await page.click('#hw-back');
  check('«Volver» enseña el menu', await page.isVisible('#hw-colors'));

  // ---- 2a) fuera de la Pi (p. ej. el portatil con Windows) el consejo es otro
  for (const [ua, esperado, noEsperado] of [['Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36', /Windows/, /pcpi-touch matriz[^\n]*$/m], ['Mozilla/5.0 (X11; Linux aarch64) AppleWebKit/537.36 Chrome/120 Safari/537.36', /pcpi-touch matriz -1 0 1 0 1 0/, /Windows/]]) {
    const cx = await browser.newContext({ viewport: { width: 1024, height: 600 }, userAgent: ua });
    const pw = await cx.newPage();
    await pw.goto(base + '/app?bare=1'); await pw.waitForTimeout(1000);
    await pw.evaluate(() => PCPIHwTest.open()); await pw.click('#hw-touch');
    const tw = await pw.evaluate(() => [...document.querySelectorAll('#hwtest .hw-target')].map(e => { const b = e.getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; }));
    for (const [x, y] of tw) { await pw.mouse.click(1024 - x, y); await pw.waitForTimeout(30); }
    await pw.waitForSelector('#hw-fix', { timeout: 3000 });
    const consejo = await pw.textContent('#hw-fix');
    check('consejo segun el sistema (' + ua.slice(13, 30) + '): ' + esperado, esperado.test(consejo), consejo);
    if (/Windows/.test(ua)) check('en Windows no manda a la terminal de la Pi sin aclarar que es para la Pi', /otro sistema, no en la Pi/.test(consejo), consejo);
    else check('en la Pi no habla de Windows', !noEsperado.test(consejo), consejo);
    await cx.close();
  }

  // ---- 2b) zonas muertas: tocar las 40 celdas -> «toda la pantalla responde»; dejar 2 sin tocar -> «faltan 2»
  const centros = async () => page.evaluate(() => [...document.querySelectorAll('#hwtest .hw-cell')].map(e => { const b = e.getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; }));
  await page.click('#hw-grid');
  await page.waitForSelector('#hwtest .hw-cell', { timeout: 2000 });
  let celdas = await centros();
  check('la rejilla tiene 8 x 5 zonas', celdas.length === 40, String(celdas.length));
  for (const [x, y] of celdas) { await page.mouse.click(x, y); }
  await page.waitForSelector('#hw-grid-result', { timeout: 2000 });
  check('tocando todas: toda la pantalla responde', await page.getAttribute('#hw-grid-result', 'data-missing') === '0' && /Toda la pantalla responde/.test(await page.textContent('#hw-grid-verdict')), await page.textContent('#hw-grid-verdict'));
  await page.click('#hw-grid-again');
  celdas = await centros();
  for (const [x, y] of celdas.slice(0, 38)) { await page.mouse.click(x, y); }
  await page.click('#hw-grid-done');
  await page.waitForSelector('#hw-grid-result', { timeout: 2000 });
  check('dejando 2 sin tocar: dice que faltan 2 y las marca en rojo', await page.getAttribute('#hw-grid-result', 'data-missing') === '2' && (await page.locator('#hwtest .hw-cell.miss').count()) === 2, await page.textContent('#hw-grid-verdict'));
  await page.click('#hw-grid-look');
  check('«Ver las zonas» oculta la tarjeta para ver las celdas en rojo', !(await page.isVisible('#hw-grid-result')) && (await page.locator('#hwtest .hw-cell.miss').count()) === 2);
  await page.click('#hw-grid-exit'); await page.click('#hw-grid');
  // arrastrar el raton con el boton pulsado por encima de una fila tambien las marca
  await page.mouse.move(5, 120); await page.mouse.down();
  for (let x = 5; x < 1020; x += 20) await page.mouse.move(x, 120);
  await page.mouse.up();
  check('arrastrar por una fila marca sus 8 celdas', (await page.locator('#hwtest .hw-cell.hit').count()) === 8, String(await page.locator('#hwtest .hw-cell.hit').count()));
  await page.click('#hw-grid-exit');
  check('«Salir» de la rejilla vuelve al menu', await page.isVisible('#hw-colors'));

  // ---- 2c) primer arranque: en una pantalla tactil que no ha pasado la prueba, la hoja Sistema lo sugiere (y deja de hacerlo al salir «Bien»)
  const ctxT = await browser.newContext({ viewport: { width: 1024, height: 600 }, hasTouch: true });
  const pt = await ctxT.newPage();
  await pt.goto(base + '/app?bare=1'); await pt.waitForTimeout(1200);
  await pt.click('#chip-sys'); await pt.waitForTimeout(500);
  check('en una pantalla tactil sin probar, Sistema sugiere la prueba', await pt.isVisible('#hw-hint'));
  await pt.click('#hw-hint button');
  await pt.waitForSelector('#hwtest:not([hidden])', { timeout: 3000 });
  await pt.click('#hw-touch');
  const tt = await pt.evaluate(() => [...document.querySelectorAll('#hwtest .hw-target')].map(e => { const b = e.getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; }));
  for (const [x, y] of tt) { await pt.mouse.click(x + 4, y + 3); await pt.waitForTimeout(40); }
  await pt.waitForSelector('#hw-result[data-level="bien"]', { timeout: 3000 });
  await pt.reload(); await pt.waitForTimeout(1200);
  await pt.click('#chip-sys'); await pt.waitForTimeout(500);
  check('tras pasar la prueba «Bien» ya no lo sugiere', !(await pt.isVisible('#hw-hint')));
  await ctxT.close();

  // ---- 3) colores: 5 toques recorren rojo, verde, azul, blanco y negro y vuelven al menu
  await page.click('#hw-colors');
  const fondos = [];
  for (let i = 0; i < 5; i++) { fondos.push(await page.evaluate(() => getComputedStyle(document.getElementById('hwtest')).backgroundColor)); await page.mouse.click(500, 300); await page.waitForTimeout(30); }
  check('los colores salen en orden', fondos.join('|') === ['rgb(255, 0, 0)', 'rgb(0, 255, 0)', 'rgb(0, 0, 255)', 'rgb(255, 255, 255)', 'rgb(0, 0, 0)'].join('|'), fondos.join('|'));
  check('tras el ultimo color vuelve al menu', await page.isVisible('#hw-touch'));

  // ---- 4) cerrar, y por voz
  await page.click('#hw-close');
  check('al cerrar, el foco vuelve a donde estaba (el boton que la abrio)', await page.evaluate(() => document.activeElement && document.activeElement.id === 'v-hw'));
  check('«Cerrar» oculta la prueba', await page.evaluate(() => document.getElementById('hwtest').hidden));
  await page.evaluate(() => window.PCPI_DEMO.say('prueba el tactil'));
  check('por voz «prueba el táctil» abre la prueba', await page.waitForFunction(() => !document.getElementById('hwtest').hidden, null, { timeout: 5000 }).then(() => true).catch(() => false));
  await page.evaluate(() => window.PCPI_DEMO.say('cierra esto'));
  check('por voz «cierra esto» la cierra', await page.waitForFunction(() => document.getElementById('hwtest').hidden, null, { timeout: 5000 }).then(() => true).catch(() => false));
  check('sin errores de JavaScript ni de CSP en la consola', errores.length === 0, errores.join(' | '));
  await browser.close();
  let mal = 0;
  for (const r of resultados) { console.log((r.ok ? 'OK   ' : 'FALLO') + ' ' + r.nombre + (r.ok ? '' : '  [' + r.extra + ']')); if (!r.ok) mal++; }
  process.exit(mal ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });

/* Prueba de pantalla y tactil (se abre desde Casa > icono del sol > «Probar pantalla y tactil», o por voz: «abre la prueba de pantalla»).
   - Colores: pantalla completa en rojo, verde, azul, blanco y negro (puntos muertos, manchas, color raro).
   - Tactil: hay que tocar 5 puntos; con lo tocado se calcula si el tacto cae donde debe o si esta DESPLAZADO, INVERTIDO, GIRADO o a otra ESCALA
     (el fallo tipico de las pantallas tactiles baratas: la imagen sale bien pero el dedo responde en otro sitio).
   `analyze` es una funcion pura (sin DOM) para poder probarla con numeros. Todo el texto en español. */
(function () {
  "use strict";

  var TOL = 48;                       // px: error maximo que se acepta como «bien» (un dedo no acierta al pixel)
  var COLORS = [["#ff0000", "rojo"], ["#00ff00", "verde"], ["#0000ff", "azul"], ["#ffffff", "blanco"], ["#000000", "negro"]];
  var FRACS = [[0.10, 0.15], [0.90, 0.15], [0.10, 0.85], [0.90, 0.85], [0.50, 0.50]];   // esquinas y centro (tx y ty no estan correlacionados)

  function mean(a) { var s = 0; for (var i = 0; i < a.length; i++) s += a[i]; return a.length ? s / a.length : 0; }
  function cov(a, b) { var ma = mean(a), mb = mean(b), s = 0; for (var i = 0; i < a.length; i++) s += (a[i] - ma) * (b[i] - mb); return s / a.length; }
  function corr(a, b) { var d = Math.sqrt(cov(a, a) * cov(b, b)); return d > 1e-9 ? cov(a, b) / d : 0; }
  function round(v) { return Math.round(v); }

  /* Matriz de calibracion de libinput (LIBINPUT_CALIBRATION_MATRIX = "a b c d e f", en coordenadas normalizadas 0..1) que CORRIGE el tactil:
     se ajusta por minimos cuadrados el mapa afin que hizo el tactil (punto -> toque) y se devuelve su inversa. Se comprueba que, aplicada a lo tocado,
     deja todos los puntos a menos de TOL px; si no, no se propone nada (los toques no seguian un patron). Los valores cercanos a -1, 0 o 1 se redondean a ellos. */
  function solve3(A, b) {
    var M = [[A[0][0], A[0][1], A[0][2], b[0]], [A[1][0], A[1][1], A[1][2], b[1]], [A[2][0], A[2][1], A[2][2], b[2]]];
    for (var c = 0; c < 3; c++) {
      var p = c;
      for (var r = c + 1; r < 3; r++) if (Math.abs(M[r][c]) > Math.abs(M[p][c])) p = r;
      if (Math.abs(M[p][c]) < 1e-12) return null;
      var t = M[c]; M[c] = M[p]; M[p] = t;
      for (var r2 = 0; r2 < 3; r2++) if (r2 !== c) { var f = M[r2][c] / M[c][c]; for (var k = c; k < 4; k++) M[r2][k] -= f * M[c][k]; }
    }
    return [M[0][3] / M[0][0], M[1][3] / M[1][1], M[2][3] / M[2][2]];
  }
  function snap(v, tol) { var t = [-1, 0, 1]; for (var i = 0; i < t.length; i++) if (Math.abs(v - t[i]) < tol) return t[i]; return Math.round(v * 1000) / 1000; }
  function suggestMatrix(samples, w, h) {
    if (!samples || samples.length < 4 || !(w > 0) || !(h > 0)) return null;
    var X = [[0, 0, 0], [0, 0, 0], [0, 0, 0]], bx = [0, 0, 0], by = [0, 0, 0];
    samples.forEach(function (s) {
      var row = [s.tx / w, s.ty / h, 1], mx = s.x / w, my = s.y / h;
      for (var i = 0; i < 3; i++) { for (var j = 0; j < 3; j++) X[i][j] += row[i] * row[j]; bx[i] += row[i] * mx; by[i] += row[i] * my; }
    });
    var px = solve3(X, bx), py = solve3(X, by);
    if (!px || !py) return null;
    var a = px[0], b = px[1], c = px[2], d = py[0], e = py[1], f = py[2], det = a * e - b * d;
    if (Math.abs(det) < 0.05) return null;
    var inv = [e / det, -b / det, (b * f - c * e) / det, -d / det, a / det, (c * d - a * f) / det].map(function (v, i) { return snap(v, i === 2 || i === 5 ? 0.005 : 0.08); });   // el giro/espejo se redondea a -1, 0, 1; el desplazamiento casi no
    // comprobacion: aplicada a lo tocado, los puntos tienen que quedar donde estaban
    var worst = 0;
    samples.forEach(function (s) {
      var u = s.x / w, v = s.y / h, ux = inv[0] * u + inv[1] * v + inv[2], vy = inv[3] * u + inv[4] * v + inv[5];
      worst = Math.max(worst, Math.hypot(ux * w - s.tx, vy * h - s.ty));
    });
    if (worst > TOL) return null;
    return inv.map(function (n) { return String(Math.round(n * 1000) / 1000); }).join(" ");
  }

  /* samples: [{tx, ty, x, y}] = donde estaba el punto (tx, ty) y donde llego el toque (x, y), en px.
     Devuelve {level, ok, message, errMean, errMax, dx, dy, ax, ay}.
     level: bien | desplazado | invertido-x | invertido-y | girado-180 | girado-90 | escala | irregular | pocos */
  function analyze(samples, w, h) {
    w = w || window.innerWidth; h = h || window.innerHeight;
    var n = samples ? samples.length : 0;
    if (n < 3) return { level: "pocos", ok: false, message: "Faltan toques: hacen falta los 5 puntos.", errMean: 0, errMax: 0, dx: 0, dy: 0, ax: 1, ay: 1 };
    var tx = [], ty = [], mx = [], my = [], errs = [];
    samples.forEach(function (s) { tx.push(s.tx); ty.push(s.ty); mx.push(s.x); my.push(s.y); errs.push(Math.hypot(s.x - s.tx, s.y - s.ty)); });
    var errMean = mean(errs), errMax = Math.max.apply(null, errs);
    var dx = mean(mx) - mean(tx), dy = mean(my) - mean(ty);
    var vx = cov(tx, tx), vy = cov(ty, ty);
    var ax = vx > 1e-9 ? cov(tx, mx) / vx : 1, ay = vy > 1e-9 ? cov(ty, my) / vy : 1;
    var out = { errMean: round(errMean), errMax: round(errMax), dx: round(dx), dy: round(dy), ax: Math.round(ax * 100) / 100, ay: Math.round(ay * 100) / 100 };
    if (errMax <= TOL) {
      out.level = "bien"; out.ok = true;
      out.message = "Bien: el tacto cae donde tocas (error medio " + out.errMean + " px, máximo " + out.errMax + " px).";
      return out;
    }
    out.ok = false;
    out.matrix = suggestMatrix(samples, w, h);
    // ejes cambiados: la X del toque sigue a la Y del punto (pantalla girada 90 grados)
    if (Math.abs(corr(mx, ty)) > 0.8 && Math.abs(corr(mx, tx)) < 0.5 && Math.abs(corr(my, tx)) > 0.8 && Math.abs(corr(my, ty)) < 0.5) {
      out.level = "girado-90";
      out.message = "Los ejes parecen cambiados (el táctil está girado 90°): al tocar a un lado, responde arriba o abajo.";
      return out;
    }
    var invX = ax < -0.5, invY = ay < -0.5;
    if (invX && invY) { out.level = "girado-180"; out.message = "El táctil está girado 180°: izquierda y derecha, y arriba y abajo, están al revés."; return out; }
    if (invX) { out.level = "invertido-x"; out.message = "El eje horizontal está invertido: tocas a la izquierda y responde a la derecha."; return out; }
    if (invY) { out.level = "invertido-y"; out.message = "El eje vertical está invertido: tocas arriba y responde abajo."; return out; }
    var plausible = ax > 0.4 && ax < 2 && ay > 0.4 && ay < 2;           // una escala de ~0 o negativa no es una escala: son toques sin patron
    if (plausible && (Math.abs(ax - 1) > 0.15 || Math.abs(ay - 1) > 0.15)) {
      out.level = "escala";
      out.message = "La escala no coincide: el táctil abarca el " + round(ax * 100) + " % de la pantalla en horizontal y el " + round(ay * 100) + " % en vertical (debería ser 100 %).";
      return out;
    }
    if (plausible && (Math.abs(dx) > TOL / 2 || Math.abs(dy) > TOL / 2)) {
      out.level = "desplazado";
      out.message = "El tacto está desplazado unos " + Math.abs(round(dx)) + " px " + (dx >= 0 ? "a la derecha" : "a la izquierda") + " y " + Math.abs(round(dy)) + " px " + (dy >= 0 ? "hacia abajo" : "hacia arriba") + ".";
      return out;
    }
    out.level = "irregular";
    out.message = "Los toques no coinciden con los puntos (error máximo " + out.errMax + " px) y no sigue un patrón: repite la prueba con calma, un dedo y tocando el centro de cada punto.";
    return out;
  }

  /* ---------------- interfaz ---------------- */
  var root = null, state = { view: "menu", colorIdx: 0, touchIdx: 0, samples: [], fingers: 0, maxFingers: 0, targets: [] };

  function el(tag, attrs, children) {
    var e = document.createElement(tag);
    for (var k in (attrs || {})) { if (k === "text") e.textContent = attrs[k]; else if (k === "class") e.className = attrs[k]; else e.setAttribute(k, attrs[k]); }
    (children || []).forEach(function (c) { e.appendChild(c); });
    return e;
  }

  function css() {
    if (document.getElementById("hw-css")) return;
    var s = document.createElement("style");
    s.id = "hw-css";
    s.textContent =
      "#hwtest{position:fixed;inset:0;z-index:200;background:#0b0d12;color:#f2f4f8;font-family:inherit;touch-action:none;user-select:none;-webkit-user-select:none}" +
      "#hwtest[hidden]{display:none}" +
      "#hwtest .hw-view{position:absolute;inset:0;display:none}#hwtest .hw-view.on{display:block}" +
      "#hwtest .hw-menu{padding:22px 26px;overflow:auto}#hwtest .hw-title{font-size:24px;font-weight:700;margin:0 0 6px}" +
      "#hwtest .hw-info{color:#9aa3b2;font-size:15px;line-height:1.6;margin:0 0 18px}" +
      "#hwtest .hw-row{display:flex;flex-wrap:wrap;gap:12px}" +
      "#hwtest button{font:inherit;font-size:17px;min-height:52px;padding:0 22px;border-radius:14px;border:1px solid #2a2f39;background:#1a1d24;color:#f2f4f8;cursor:pointer}" +
      "#hwtest button.on,#hwtest button:active{background:#7aa7ff;color:#07101f;border-color:#7aa7ff}" +
      "#hwtest .hw-exit{position:absolute;top:12px;right:12px;z-index:3}" +
      "#hwtest .hw-hint{position:absolute;left:0;right:0;bottom:14px;text-align:center;font-size:16px;color:#fff;mix-blend-mode:difference;pointer-events:none}" +
      "#hwtest .hw-target{position:absolute;width:56px;height:56px;margin:-28px 0 0 -28px;border-radius:50%;border:3px solid #55607a;pointer-events:none}" +
      "#hwtest .hw-target::before,#hwtest .hw-target::after{content:'';position:absolute;background:#55607a;left:50%;top:50%}" +
      "#hwtest .hw-target::before{width:2px;height:72px;margin:-36px 0 0 -1px}#hwtest .hw-target::after{height:2px;width:72px;margin:-1px 0 0 -36px}" +
      "#hwtest .hw-target.now{border-color:#7aa7ff;box-shadow:0 0 0 6px #7aa7ff33}#hwtest .hw-target.now::before,#hwtest .hw-target.now::after{background:#7aa7ff}" +
      "#hwtest .hw-target.done{border-color:#4ade80}#hwtest .hw-target.done::before,#hwtest .hw-target.done::after{background:#4ade80}" +
      "#hwtest .hw-dot{position:absolute;width:14px;height:14px;margin:-7px 0 0 -7px;border-radius:50%;background:#f87171;pointer-events:none}" +
      "#hwtest .hw-cells{position:absolute;inset:68px 0 0 0;display:grid;gap:3px;padding:3px;touch-action:none}#hwtest .hw-cell{background:#161a22;border-radius:6px;transition:background .15s}" +
      "#hwtest .hw-cell.hit{background:#14532d}#hwtest .hw-cell.miss{background:#7f1d1d}#hwtest .hw-finish{right:112px}" +
      "#hwtest .hw-hud{position:absolute;left:14px;top:12px;font-size:15px;color:#9aa3b2;pointer-events:none}" +
      "#hwtest .hw-result{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:min(560px,88vw);background:#1a1d24;border:1px solid #2a2f39;border-radius:18px;padding:20px 22px;z-index:2}" +
      "#hwtest .hw-result p{margin:0 0 12px;font-size:18px;line-height:1.45}#hwtest .hw-result small{color:#9aa3b2;display:block;margin-bottom:14px;font-size:14px}" +
      "#hwtest .hw-result.ok p{color:#4ade80}#hwtest .hw-result.bad p{color:#fbbf24}#hwtest .hw-result p#hw-fix{font-family:ui-monospace,Menlo,monospace;font-size:15px;color:#9aa3b2;word-break:break-all}";
    document.head.appendChild(s);
  }

  function build() {
    if (root) return;
    css();
    root = el("div", { id: "hwtest", role: "dialog", "aria-modal": "true", "aria-label": "Prueba de pantalla y táctil", hidden: "" });
    // menu
    var menu = el("div", { class: "hw-view hw-menu", "data-v": "menu" }, [
      el("div", { class: "hw-title", text: "Probar pantalla y táctil" }),
      el("p", { class: "hw-info", id: "hw-info" }),
      el("div", { class: "hw-row" }, [
        el("button", { type: "button", id: "hw-colors", text: "Colores de pantalla" }),
        el("button", { type: "button", id: "hw-touch", text: "Probar el táctil" }),
        el("button", { type: "button", id: "hw-grid", text: "Zonas muertas" }),
        el("button", { type: "button", id: "hw-close", text: "Cerrar" })
      ])
    ]);
    // colores
    var col = el("div", { class: "hw-view", "data-v": "colors" }, [
      el("button", { type: "button", class: "hw-exit", id: "hw-colors-exit", text: "Salir" }),
      el("div", { class: "hw-hint", id: "hw-colors-hint" })
    ]);
    // tactil
    var tch = el("div", { class: "hw-view", "data-v": "touch" }, [
      el("button", { type: "button", class: "hw-exit", id: "hw-touch-exit", text: "Salir" }),
      el("div", { class: "hw-hud", id: "hw-hud" })
    ]);
    // zonas muertas: rejilla que se pone verde al tocar o arrastrar
    var grd = el("div", { class: "hw-view", "data-v": "grid" }, [
      el("div", { class: "hw-cells", id: "hw-cells" }),
      el("button", { type: "button", class: "hw-exit", id: "hw-grid-exit", text: "Salir" }),
      el("button", { type: "button", class: "hw-exit hw-finish", id: "hw-grid-done", text: "Terminar" }),
      el("div", { class: "hw-hud", id: "hw-grid-hud" })
    ]);
    root.appendChild(menu); root.appendChild(col); root.appendChild(tch); root.appendChild(grd);
    document.body.appendChild(root);

    document.getElementById("hw-close").onclick = close;
    document.getElementById("hw-colors").onclick = function () { state.colorIdx = 0; show("colors"); paintColor(); };
    document.getElementById("hw-colors-exit").onclick = function (e) { e.stopPropagation(); show("menu"); };
    col.addEventListener("pointerdown", function (e) {
      if (e.target.id === "hw-colors-exit") return;
      state.colorIdx++;
      if (state.colorIdx >= COLORS.length) show("menu"); else paintColor();
    });
    document.getElementById("hw-touch").onclick = startTouch;
    document.getElementById("hw-touch-exit").onclick = function (e) { e.stopPropagation(); show("menu"); };
    document.getElementById("hw-grid").onclick = startGrid;
    document.getElementById("hw-grid-exit").onclick = function (e) { e.stopPropagation(); show("menu"); };
    document.getElementById("hw-grid-done").onclick = function (e) { e.stopPropagation(); finishGrid(); };
    grd.addEventListener("pointerdown", gridTouch);
    grd.addEventListener("pointermove", function (e) { if (e.buttons || e.pointerType === "touch") gridTouch(e); });
    tch.addEventListener("pointerdown", onTouchDown);
    tch.addEventListener("pointerup", onFingerUp);
    tch.addEventListener("pointercancel", onFingerUp);
    document.addEventListener("keydown", function (e) { if (root && !root.hidden && e.key === "Escape") { if (state.view === "menu") close(); else show("menu"); } });
  }

  function show(v) {
    state.view = v;
    root.style.background = v === "colors" ? COLORS[state.colorIdx][0] : "#0b0d12";
    Array.prototype.forEach.call(root.querySelectorAll(".hw-view"), function (n) { n.classList.toggle("on", n.getAttribute("data-v") === v); });
    if (v === "menu") fillInfo();
  }

  function fillInfo() {
    var t = navigator.maxTouchPoints || 0;
    document.getElementById("hw-info").textContent =
      "Ventana: " + window.innerWidth + " × " + window.innerHeight + " px · escala " + (window.devicePixelRatio || 1) + " · pantalla: " + screen.width + " × " + screen.height + " px · " +
      (t > 0 ? "táctil detectado (hasta " + t + " dedos a la vez)" : "táctil no detectado por el navegador (con ratón también puedes probar los puntos)") + ".";
  }

  function paintColor() {
    root.style.background = COLORS[state.colorIdx][0];
    document.getElementById("hw-colors-hint").textContent = (state.colorIdx + 1) + " de " + COLORS.length + " (" + COLORS[state.colorIdx][1] + ") · toca para cambiar · busca puntos que no cambian de color o manchas";
  }

  function clearTouchView() {
    var v = root.querySelector('[data-v="touch"]');
    Array.prototype.slice.call(v.querySelectorAll(".hw-target,.hw-dot,.hw-result")).forEach(function (n) { n.remove(); });
  }

  function startTouch() {
    show("touch");
    clearTouchView();
    var v = root.querySelector('[data-v="touch"]'), w = window.innerWidth, h = window.innerHeight;
    state.touchIdx = 0; state.samples = []; state.fingers = 0; state.maxFingers = 0; state.targets = [];
    FRACS.forEach(function (f, i) {
      var tgt = el("div", { class: "hw-target" + (i === 0 ? " now" : ""), "data-i": String(i) });
      tgt.style.left = Math.round(f[0] * w) + "px"; tgt.style.top = Math.round(f[1] * h) + "px";
      v.appendChild(tgt); state.targets.push({ x: Math.round(f[0] * w), y: Math.round(f[1] * h), node: tgt });
    });
    hud();
  }

  function hud() {
    var h = document.getElementById("hw-hud");
    if (h) h.textContent = (state.touchIdx < FRACS.length ? "Toca el punto " + (state.touchIdx + 1) + " de " + FRACS.length + " · " : "") + "dedos ahora: " + state.fingers + " (máximo " + state.maxFingers + ")";
  }

  function onTouchDown(e) {
    if (e.target.id === "hw-touch-exit" || e.target.closest(".hw-result")) return;
    state.fingers++; if (state.fingers > state.maxFingers) state.maxFingers = state.fingers;
    var v = root.querySelector('[data-v="touch"]');
    var dot = el("div", { class: "hw-dot" }); dot.style.left = e.clientX + "px"; dot.style.top = e.clientY + "px"; v.appendChild(dot);
    if (state.touchIdx < FRACS.length && state.fingers === 1) {                  // solo cuenta el primer dedo de cada toque
      var t = state.targets[state.touchIdx];
      state.samples.push({ tx: t.x, ty: t.y, x: Math.round(e.clientX), y: Math.round(e.clientY) });
      t.node.className = "hw-target done"; state.touchIdx++;
      if (state.touchIdx < FRACS.length) state.targets[state.touchIdx].node.className = "hw-target now";
      else finishTouch();
    }
    hud();
  }

  function onFingerUp() { state.fingers = Math.max(0, state.fingers - 1); hud(); }

  /* Que hacer para corregirlo: en la Pi, pcpi-touch; si se esta probando en otro sistema (p. ej. el portatil con Windows), ese sistema tiene su propia calibracion. */
  function fixText(r) {
    var ua = navigator.userAgent || "", otro = /Windows|Macintosh|Android|iPhone|iPad|CrOS/.test(ua);
    var pi = r.matrix ? "En la terminal de la Pi:  pcpi-touch matriz " + r.matrix + "   (si ya habías aplicado una corrección antes: pcpi-touch sumar " + r.matrix + ")" : "";
    if (!otro) return r.matrix ? "Para corregirlo, " + pi.charAt(0).toLowerCase() + pi.slice(1) : "Repite la prueba con calma; si sigue igual, pasa «Zonas muertas» y mira pcpi-doctor.";
    var sis = /Windows/.test(ua) ? "en Windows se corrige en Configuración → Sistema → Pantalla (o «Calibrar la pantalla para entrada táctil»; con varias pantallas, asigna el táctil a la correcta)" : "ese sistema tiene su propia calibración del táctil";
    return "Estás probando en otro sistema, no en la Pi: " + sis + "." + (r.matrix ? " " + pi : "");
  }

  function finishTouch() {
    var r = analyze(state.samples), v = root.querySelector('[data-v="touch"]');
    if (r.ok) { try { localStorage.setItem("pcpi-hw-ok", "1"); } catch (e) { /* sin almacenamiento: solo se vuelve a sugerir */ } }
    try {                                // el resultado se guarda tambien en la Pi (lo recoge `pcpi-doctor --report`); si no hay servidor, no pasa nada
      var datos = { level: r.level, err_mean: r.errMean, err_max: r.errMax, fingers: state.maxFingers, w: window.innerWidth, h: window.innerHeight };
      if (r.matrix) datos.matrix = r.matrix;
      fetch("/api/hwtest", { method: "POST", headers: { "X-PCPI": "1", "Content-Type": "application/json" }, body: JSON.stringify(datos) }).catch(function () {});
    } catch (e) { /* nada */ }
    var card = el("div", { class: "hw-result " + (r.ok ? "ok" : "bad"), id: "hw-result", "data-level": r.level }, [
      el("p", { id: "hw-verdict", text: r.message }),
      r.ok ? el("span", {}) : el("p", { id: "hw-fix", text: fixText(r) }),
      el("small", { text: "Error medio " + r.errMean + " px · máximo " + r.errMax + " px · multitáctil: hasta " + state.maxFingers + " dedo" + (state.maxFingers === 1 ? "" : "s") + " (toca con varios dedos a la vez para probarlo)." }),
      el("div", { class: "hw-row" }, [
        el("button", { type: "button", id: "hw-again", text: "Repetir" }),
        el("button", { type: "button", id: "hw-back", text: "Volver" })
      ])
    ]);
    v.appendChild(card);
    card.addEventListener("pointerdown", function (e) { e.stopPropagation(); });
    document.getElementById("hw-again").onclick = startTouch;
    document.getElementById("hw-back").onclick = function () { show("menu"); };
  }

  /* ---- zonas muertas: una rejilla de GRID_C x GRID_R celdas; cada celda se marca al tocarla o al pasar el dedo por encima ---- */
  var GRID_C = 8, GRID_R = 5, grid = { cells: [], done: 0, finished: false };

  function startGrid() {
    show("grid");
    var box = document.getElementById("hw-cells");
    box.textContent = "";
    box.style.gridTemplateColumns = "repeat(" + GRID_C + ",1fr)"; box.style.gridTemplateRows = "repeat(" + GRID_R + ",1fr)";
    grid.cells = []; grid.done = 0; grid.finished = false;
    var old = root.querySelector('[data-v="grid"] .hw-result'); if (old) old.remove();
    for (var i = 0; i < GRID_C * GRID_R; i++) { var c = el("div", { class: "hw-cell", "data-i": String(i) }); box.appendChild(c); grid.cells.push({ node: c, hit: false }); }
    gridHud();
  }

  function gridHud() {
    document.getElementById("hw-grid-hud").textContent = "Toca o arrastra el dedo por toda la pantalla: " + grid.done + " de " + grid.cells.length + " zonas";
  }

  function gridTouch(e) {                 // la barra de arriba (68 px) es del HUD y los botones: la rejilla empieza debajo, asi ninguna celda queda tapada
    if (grid.finished || !e.target || e.target.closest("button") || e.target.closest(".hw-result")) return;
    var t = document.elementFromPoint(e.clientX, e.clientY);
    var idx = t && t.classList && t.classList.contains("hw-cell") ? +t.getAttribute("data-i") : -1;
    if (idx < 0 || grid.cells[idx].hit) return;
    grid.cells[idx].hit = true; grid.cells[idx].node.classList.add("hit"); grid.done++;
    gridHud();
    if (grid.done === grid.cells.length) finishGrid();
  }

  function finishGrid() {
    if (grid.finished) return;
    grid.finished = true;
    var missing = grid.cells.filter(function (c) { return !c.hit; });
    missing.forEach(function (c) { c.node.classList.add("miss"); });
    var ok = missing.length === 0;
    var card = el("div", { class: "hw-result " + (ok ? "ok" : "bad"), id: "hw-grid-result", "data-missing": String(missing.length) }, [
      el("p", { id: "hw-grid-verdict", text: ok ? "Toda la pantalla responde al tacto (" + grid.cells.length + " zonas)." : "Faltan " + missing.length + " de " + grid.cells.length + " zonas (en rojo): o no las tocaste, o esa parte del táctil no responde. Repite pasando el dedo despacio por ellas." }),
      el("div", { class: "hw-row" }, [
        el("button", { type: "button", id: "hw-grid-again", text: "Repetir" }),
        el("button", { type: "button", id: "hw-grid-look", text: "Ver las zonas" }),
        el("button", { type: "button", id: "hw-grid-back", text: "Volver" })
      ])
    ]);
    root.querySelector('[data-v="grid"]').appendChild(card);
    card.addEventListener("pointerdown", function (e) { e.stopPropagation(); });
    document.getElementById("hw-grid-look").onclick = function () { card.style.display = "none"; };     // para ver que celdas quedaron en rojo; «Salir» vuelve al menu
    document.getElementById("hw-grid-again").onclick = startGrid;
    document.getElementById("hw-grid-back").onclick = function () { show("menu"); };
  }

  var before = null;                       // lo que tenia el foco antes de abrir la prueba (se devuelve al cerrar)
  function open() {
    build();
    before = document.activeElement && document.activeElement !== document.body ? document.activeElement : null;
    root.hidden = false; show("menu");
    var b = document.getElementById("hw-colors"); if (b) b.focus();
  }
  function close() {
    if (!root) return;
    root.hidden = true;
    if (before && document.contains(before) && typeof before.focus === "function") { try { before.focus(); } catch (e) { /* el elemento ya no admite foco */ } }
    before = null;
  }
  function isOpen() { return !!root && !root.hidden; }

  window.PCPIHwTest = { open: open, close: close, isOpen: isOpen, analyze: analyze, suggestMatrix: suggestMatrix, TOL: TOL };
})();

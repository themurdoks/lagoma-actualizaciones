/* Lector PDF La Goma 10 — buscar (Ctrl+F) y panel de medición (Ctrl+Mayús+D). Beta 9. */
"use strict";

/* ------------------------------------------------------------------ Buscar en el documento */
const Buscar = {
  abierto: false, hits: [], i: -1, texto: "",
  abrir() {
    if (!ACTIVO) return;
    let b = $("#buscador");
    if (!b) {
      b = document.createElement("div"); b.id = "buscador"; b.className = "buscador vidrio";
      b.innerHTML = `<svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/></svg>
        <input id="bq" placeholder="Buscar en el documento" autocomplete="off" aria-label="Buscar en el documento">
        <span id="bcuenta" aria-live="polite"></span>
        <button id="bant" title="Anterior (Mayús+Enter)" aria-label="Resultado anterior">‹</button><button id="bsig" title="Siguiente (Enter)" aria-label="Resultado siguiente">›</button>
        <button id="bx" title="Cerrar (Esc)" aria-label="Cerrar la búsqueda">×</button>`;
      document.body.appendChild(b);
      let t; $("#bq").oninput = () => { clearTimeout(t); t = setTimeout(() => this.buscar($("#bq").value), 220); };
      $("#bq").onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); this.ir(this.i + (e.shiftKey ? -1 : 1)); }
        else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); this.cerrar(); } };
      $("#bant").onclick = () => this.ir(this.i - 1); $("#bsig").onclick = () => this.ir(this.i + 1); $("#bx").onclick = () => this.cerrar();
    }
    this.abierto = true; b.classList.add("ver"); this.doc = ACTIVO;
    setTimeout(() => { $("#bq").focus(); $("#bq").select(); }, 60);
  },
  cerrar() { this.abierto = false; const b = $("#buscador"); if (b) b.classList.remove("ver"); this.limpiar(); this.hits = []; this.texto = "";
    if ($("#bq")) $("#bq").value = ""; $("#bcuenta") && ($("#bcuenta").textContent = ""); },
  async buscar(texto) {
    this.texto = texto; const doc = ACTIVO; if (!doc) return;
    if (!texto.trim()) { this.hits = []; this.pintar(); return; }
    $("#bcuenta").textContent = "…";
    const r = await api().buscar(doc.id, texto);
    if (texto !== this.texto || doc !== ACTIVO) return;
    this.hits = r.hits; this.i = this.hits.length ? 0 : -1;
    // primero el resultado más cerca de donde estás
    if (this.hits.length) { const pag = doc.pag || 0, k = this.hits.findIndex(h => h[0] >= pag); this.i = k < 0 ? 0 : k; }
    this.pintar(); if (this.i >= 0) this.ir(this.i);
    $("#bcuenta").textContent = this.hits.length ? `${this.i + 1} de ${this.hits.length}` : (r.sin_texto ? "Escaneado" : "No está");
    if (!this.hits.length && r.sin_texto && !$("#b-ocr")) {          // beta 10: ofrecer el OCR ahí mismo
      $("#bcuenta").insertAdjacentHTML("afterend", '<button class="link b-ocr" id="b-ocr" title="Leer el texto de las hojas escaneadas">Hacer buscable</button>');
      $("#b-ocr").onclick = () => { this.cerrar(); Herr.abrir("ocr"); }; }
    else if ((this.hits.length || !r.sin_texto) && $("#b-ocr")) $("#b-ocr").remove();
    $("#buscador").classList.toggle("nada", !this.hits.length);
  },
  limpiar() { document.querySelectorAll(".bmarca,.mini .bpunto").forEach(e => e.remove()); },
  pintar() {      // también se llama cuando el visor se vuelve a armar
    this.limpiar(); if (!this.hits.length || !ACTIVO) return;
    const porPag = {};
    this.hits.forEach(([n, x0, y0, x1, y1], k) => {
      porPag[n] = (porPag[n] || 0) + 1;
      const p = document.querySelector(`.pag-hoja[data-n="${n}"]`); if (!p) return;
      const m = document.createElement("span"); m.className = "bmarca" + (k === this.i ? " actual" : ""); m.dataset.k = k;
      m.style.cssText = `left:${x0 * 100}%;top:${y0 * 100}%;width:${(x1 - x0) * 100}%;height:${(y1 - y0) * 100}%;animation-delay:${Math.min(k, 20) * 25}ms`;
      p.appendChild(m);
    });
    for (const [n, c] of Object.entries(porPag)) { const m = document.querySelector(`.mini[data-n="${n}"]`);
      if (m) m.insertAdjacentHTML("beforeend", `<span class="bpunto">${c}</span>`); }
  },
  ir(k) {
    if (!this.hits.length) return;
    this.i = (k + this.hits.length) % this.hits.length;
    document.querySelectorAll(".bmarca.actual").forEach(e => e.classList.remove("actual"));
    const m = document.querySelector(`.bmarca[data-k="${this.i}"]`); if (m) { m.classList.add("actual"); m.style.animationDelay = "0ms"; }
    const [n, , y0] = this.hits[this.i], p = document.querySelector(`.pag-hoja[data-n="${n}"]`), hojas = $("#hojas");
    if (p) hojas.scrollTo({ top: p.offsetTop + y0 * p.offsetHeight - hojas.clientHeight / 3, behavior: "smooth" });
    $("#bcuenta").textContent = `${this.i + 1} de ${this.hits.length}`;
  },
};
window.Buscar = Buscar;

/* ------------------------------------------------------------------ Panel de medición */
const Medicion = {
  abierto: false, pags: [], cuadros: 0,
  pagina(n, ms) { this.pags.push([n, Math.round(ms)]); this.pags = this.pags.slice(-12); },
  alternar() { this.abierto ? this.cerrar() : this.abrir(); },
  abrir() {
    let m = $("#medicion");
    if (!m) { m = document.createElement("div"); m.id = "medicion"; m.className = "medicion"; document.body.appendChild(m); }
    this.abierto = true; m.classList.add("ver");
    const cuenta = () => { if (!this.abierto) return; this.cuadros++; requestAnimationFrame(cuenta); };
    requestAnimationFrame(cuenta); this.t0 = performance.now(); this.cuadros = 0;
    this.pintar(); this._iv = setInterval(() => this.pintar(), 1000);
  },
  cerrar() { this.abierto = false; clearInterval(this._iv); const m = $("#medicion"); if (m) m.classList.remove("ver"); },
  async pintar() {
    const ahora = performance.now(), fps = Math.round(this.cuadros * 1000 / (ahora - this.t0)); this.cuadros = 0; this.t0 = ahora;
    const r = await api().medicion();
    const px = r.tiempos.slice(-6).map(([n, a, ms]) => `<span>p${n + 1} ${a}px <b>${ms} ms</b></span>`).join("") || "<span>—</span>";
    const js = this.pags.slice(-6).map(([n, ms]) => `<span>p${n + 1} <b>${ms} ms</b></span>`).join("") || "<span>—</span>";
    const res = performance.getEntriesByType("resource").filter(e => e.name.includes("/p/")).slice(-40);
    const deCache = res.filter(e => e.transferSize === 0).length;
    $("#medicion").innerHTML = `<div class="md-cab"><b>Medición</b><span>Ctrl+Mayús+D</span></div>
      <div class="md-fila"><span>Cuadros por segundo</span><b class="${fps < 40 ? "mal" : ""}">${fps}</b></div>
      <div class="md-fila"><span>Tardó en abrir</span><b>${r.abrir || "—"} s</b></div>
      <div class="md-fila"><span>Promedio de los arranques anteriores</span><b>${r.anterior ? r.anterior + " s" : "sin datos"}</b></div>
      <div class="md-fila"><span>Memoria: programa + Edge</span><b>${r.memoria.programa} + ${r.memoria.edge || "?"} MB</b></div>
      <div class="md-fila"><span>Páginas en memoria (Python)</span><b>${r.cache_n} · ${r.cache_mb} MB</b></div>
      <div class="md-fila"><span>De la caché del navegador</span><b>${deCache} de ${res.length}</b></div>
      <div class="md-fila"><span>Modo de dibujo</span><b>${Rendimiento.ligero ? "ligero" : "completo"} · ${esc(Rendimiento.gpu)}</b></div>
      <div class="md-fila"><span>Tarjetas de video</span><b>${esc(await tarjetasTxt())}</b></div>
      <div class="md-fila"><span>Tarjeta forzada</span><b>${DATOS && DATOS.gpu_forzada ? (DATOS.gpu_forzada === "prueba" ? "a prueba" : "sí") : "no"}</b></div>
      ${await diagHtml()}
      <div class="md-et">Dibujar en Python (último)</div><div class="md-lista">${px}</div>
      <div class="md-et">Hasta verse en pantalla</div><div class="md-lista">${js}</div>`;
  },
};
window.Medicion = Medicion;

/* 10.7.1: el desglose del arranque, para saber qué parte es la lenta en cada computadora */
function diagInforme() {
  const D = Diag;
  return { marcas: D.marcas, lentas: D.lentas, largas: { n: D.largas.n, ms: Math.round(D.largas.ms), max: Math.round(D.largas.max) },
    ligero: !!(window.Rendimiento && Rendimiento.ligero), gpu: window.Rendimiento ? String(Rendimiento.gpu || "") : "" };
}
async function diagHtml() {
  const D = Diag;
  let py = null; try { py = await api().arranque_detalle(); } catch (e) { py = null; }
  if (!py || !py.proceso) return "";
  const m = D.marcas, s = (a, b) => (a && b ? ((b - a) / 1000).toFixed(1) + " s" : "—");
  const ms = k => (k ? k * 1000 : 0);
  const filas = [["Windows abre el programa", s(ms(py.proceso), ms(py.python))], ["Python prepara la ventana", s(ms(py.python), ms(py.ventana))],
    ["Edge (WebView2) carga la página", s(ms(py.ventana), m.empezar)], ["Datos del Inicio", s(m.empezar, m.datos)],
    ["Dibujar el Inicio", s(m.datos, m.inicio)], ["Total hasta verse", s(ms(py.proceso), m.listo)]];
  const lentas = D.lentas.slice().sort((a, b) => b[1] - a[1]).slice(0, 6)
    .map(([n, d, t]) => `<span>${esc(n)} <b>${d} ms</b> <i>(a los ${t} s)</i></span>`).join("") || "<span>ninguna</span>";
  return `<div class="md-et">Arranque</div>${filas.map(([a, b]) => `<div class="md-fila"><span>${a}</span><b>${b}</b></div>`).join("")}
    <div class="md-fila"><span>Trabas de la ventana (3 min)</span><b class="${D.largas.ms > 3000 ? "mal" : ""}">${D.largas.n} · ${(D.largas.ms / 1000).toFixed(1)} s · máx ${Math.round(D.largas.max)} ms</b></div>
    <div class="md-et">Llamadas lentas a Python</div><div class="md-lista">${lentas}</div>`;
}

/* 11.0.7: qué tarjetas de video tiene Windows (para saber por qué Edge dibuja sin aceleración) */
async function tarjetasTxt() {
  try { const v = await api().video(); return (v.tarjetas || []).join(" + ") || "ninguna con controlador"; } catch (e) { return "—"; }
}

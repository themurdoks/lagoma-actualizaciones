/* Lector PDF La Goma 10 — «estudio» (beta 6): una hoja grande que se desliza sobre la ventana,
   con controles a la izquierda y el trabajo a la derecha. Fotos para documentos (encuadre con el mouse)
   y Credencial por los dos lados. */
"use strict";

const Estudio = {
  abierto: null,
  async abrir(clave) {
    if (Impresion.abierto) Impresion.cerrar(true);
    if (Herr.abierto) Herr.cerrar(true);
    const def = ESTUDIOS[clave], e = $("#estudio");
    e.innerHTML = `<div class="es-cab"><div><div class="tit es-tit">${def.titulo}</div><div class="pi-doc">${def.sub}</div></div>
        <button class="icono-btn" data-cerrar title="Cerrar (Esc)"><svg viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18" stroke="currentColor" stroke-width="2" fill="none" stroke-linecap="round"/></svg></button></div>
      <div class="es-cuerpo"><div class="es-lado" id="es-lado"></div><div class="es-vista" id="es-vista"></div></div>
      <div class="es-pie"><div class="pi-resumen" id="es-res"></div><div class="es-botones">
        <button class="btn suave-barra" id="es-guardar">Guardar como PDF…</button>
        <button class="btn rojo es-imprimir" id="es-imprimir">Imprimir…</button></div></div>`;
    e.querySelector("[data-cerrar]").onclick = () => this.cerrar();
    this.abierto = clave;
    const ok = await def.armar($("#es-lado"), $("#es-vista"));
    if (ok === false) { this.abierto = null; return; }
    if (def.sinPie) e.querySelector(".es-botones").hidden = true;
    else { $("#es-guardar").onclick = () => def.guardar(); $("#es-imprimir").onclick = () => def.imprimir(); }
    e.classList.toggle("es-config", !!def.sinPie);
    e.classList.toggle("es-una", !!def.unaColumna);
    e.querySelectorAll(".es-lado > *").forEach((x, i) => { x.classList.add("escalon"); x.style.transitionDelay = `${120 + i * 25}ms`; });
    requestAnimationFrame(() => { e.classList.add("abierto"); e.setAttribute("aria-hidden", "false"); });
  },
  cerrar() {
    const e = $("#estudio"); e.classList.remove("abierto"); e.setAttribute("aria-hidden", "true");
    const def = ESTUDIOS[this.abierto]; this.abierto = null; if (def && def.salir) def.salir();
  },
  /* archivos soltados en la ventana mientras el estudio está abierto */
  recibir(rutas) {
    const def = ESTUDIOS[this.abierto]; if (!def || !def.recibir) return false;
    const fotos = rutas.filter(r => /\.(jpe?g|png|heic|heif|webp|bmp|tiff?)$/i.test(r));
    if (!fotos.length) return false;
    def.recibir(fotos); return true;
  },
  async crearEImprimir(info, preset) {
    if (info.error) { aviso(info.error, 4000); return; }
    this.cerrar(); nuevoDocumento(info);
    await esperar(350);
    Impresion.preset = preset; Impresion.abrir();
  },
  async crearYGuardar(info, nombre) {
    if (info.error) { aviso(info.error, 4000); return; }
    const r = await api().guardar_doc_como(info.id, nombre);
    if (r.cancelado) { api().cerrar(info.id); return; }
    if (r.error) { aviso(r.error, 4000); return; }
    aviso(`✓ Guardado: ${r.nombre}`); this.cerrar(); nuevoDocumento(r);
  },
};
window.Estudio = Estudio;

const paso = (id, v, min, max, dec) => `<div class="pi-copias"><button data-paso="${id}:-1">−</button><input data-num="${id}" value="${v}" data-min="${min}" data-max="${max}" ${dec ? 'data-dec="1"' : ""}><button data-paso="${id}:1">+</button></div>`;
function activarPasos(raiz, estado, alCambiar) {
  raiz.querySelectorAll("[data-paso]").forEach(b => b.onclick = () => {
    const [id, d] = b.dataset.paso.split(":"), inp = raiz.querySelector(`[data-num="${id}"]`);
    inp.value = Math.max(+inp.dataset.min, Math.min(+inp.dataset.max, (parseFloat(inp.value) || 0) + +d));
    estado[id] = +inp.value; alCambiar(id); });
  raiz.querySelectorAll("[data-num]").forEach(c => c.oninput = () => { const v = parseFloat(c.value);
    if (!isNaN(v)) { estado[c.dataset.num] = v; alCambiar(c.dataset.num, true); } });
}

/* ================================================================== Fotos para documentos */
const FD = {
  titulo: "Fotos para documentos", sub: "Infantil, pasaporte, visa · botones, dijes y medallones · varias personas en la misma hoja",
  async armar(lado, vista) {
    this.cfg = await api().fd_iniciar();
    this.personas = []; this.sel = 0; this.imgs = {}; this.vista = "encuadre"; this.pag = 0;
    this.o = this.o || { papel: "Carta", margen: 5, sep: 2, por_fila: 0, empezar_fila: 1, por_persona: true, nombres: true, guias: true };
    lado.innerHTML = `<div class="pi-et">PERSONAS</div><div class="fd-lista" id="fd-lista"></div>
      <button class="h-agregar" id="fd-agregar">+ Agregar personas…</button>
      <div id="fd-foto"></div>
      <div class="pi-et">HOJA</div>
      <div class="seg ancho" data-campo="papel">${this.cfg.papeles.map(p => `<button data-v="${p}">${p.replace("Foto 10 × 15 cm", "10×15")}</button>`).join("")}</div>
      <div class="fd-rejilla2">
        <div><div class="pi-et">MARGEN (mm)</div>${paso("margen", this.o.margen, 0, 30)}</div>
        <div><div class="pi-et">SEPARACIÓN (mm)</div>${paso("sep", this.o.sep, 0, 20)}</div>
        <div><div class="pi-et">FOTOS POR FILA</div>${paso("por_fila", this.o.por_fila, 0, 20)}<small>0 = las que quepan</small></div>
        <div><div class="pi-et">EMPEZAR EN LA FILA</div>${paso("empezar_fila", this.o.empezar_fila, 1, 30)}<small>para hojas ya usadas</small></div>
      </div>
      ${interruptor("fd-por_persona", "Cada persona en su fila", this.o.por_persona)}
      ${interruptor("fd-nombres", "Nombre en la orilla", this.o.nombres)}
      ${interruptor("fd-guias", "Guías de corte", this.o.guias)}
      <div class="fd-caben" id="fd-caben"></div>`;
    vista.innerHTML = `<div class="es-tabs"><div class="seg" data-campo="vista" style="width:280px"><button data-v="encuadre">Encuadre</button><button data-v="hoja">Vista de la hoja</button></div>
        <div class="es-pager" id="fd-pager" hidden><button data-p="-1">‹</button><span id="fd-pag"></span><button data-p="1">›</button></div></div>
      <div class="es-area" id="fd-area"><canvas id="fd-cv"></canvas><div class="es-hoja" id="fd-hoja" hidden><img id="fd-hoja-img"></div>
        <div class="fd-hueco" id="fd-hueco" hidden>La foto no alcanza a cubrir el marco: se rellena · <button class="link" id="fd-llenar">Acercar para que no quede vacío</button></div></div>
      <div class="fd-herr" id="fd-herr"><span>Enderezar</span><input type="range" id="fd-ang" min="-20" max="20" step="0.5" value="0"><b id="fd-ang-v">0°</b>
        <span class="fd-ayuda">Rueda: acercar · Arrastrar: mover</span><button class="link" id="fd-reenc">Volver a encuadrar</button></div>`;
    activarSegs(lado, this.o, () => this.pedirHoja());
    activarSegs(vista, this, () => this.cambiarVista());
    activarPasos(lado, this.o, () => this.pedirHoja(400));
    ["por_persona", "nombres", "guias"].forEach(k => $(`#fd-${k}`).onchange = e => { this.o[k] = e.target.checked; this.pedirHoja(); });
    $("#fd-agregar").onclick = () => this.agregar();
    $("#fd-llenar").onclick = async () => this.aplicar(await api().fd_llenar(this.sel), true);
    $("#fd-reenc").onclick = async () => this.aplicar(await api().fd_reencuadrar(this.sel), true);
    $("#fd-ang").oninput = e => { const p = this.p(); p.ang = +e.target.value; $("#fd-ang-v").textContent = `${p.ang}°`; this.dibujar(); this.guardarPos(); };
    vista.querySelectorAll("#fd-pager [data-p]").forEach(b => b.onclick = () => { this.pag += +b.dataset.p; this.pedirHoja(0); });
    this.prepararCanvas();
    const r = await api().fd_agregar(null);
    if (!r.personas.length) { aviso("Elige la foto de la persona"); this.cerrarVacio(); return false; }
    await this.cargarPersonas(r);
    return true;
  },
  cerrarVacio() { Estudio.abierto = null; },
  p() { return this.personas[this.sel]; },
  async agregar(rutas) {
    const r = await api().fd_agregar(rutas || null);
    if (r.errores.length) aviso(r.errores.join(" · "), 4000);
    if (r.personas.length > this.personas.length) { const nuevo = this.personas.length; await this.cargarPersonas(r); this.elegir(r.personas.length - 1, nuevo); }
  },
  recibir(rutas) { this.agregar(rutas); },
  async cargarPersonas(r) {
    this.personas = r.personas;
    for (const p of this.personas) if (!this.imgs[p.i]) await this.cargarFoto(p.i);
    this.pintarLista(); this.elegir(Math.min(this.sel, this.personas.length - 1));
  },
  async cargarFoto(i) {
    const r = await api().fd_foto(i), p = this.personas[i];
    const img = new Image(); img.src = r.url; await img.decode().catch(() => {});
    this.imgs[i] = { img, f: r.f, url: r.url };
  },
  pintarLista() {
    const l = $("#fd-lista");
    l.innerHTML = this.personas.map((p, k) => `<div class="fd-persona ${k === this.sel ? "sel" : ""}" data-k="${k}" style="animation-delay:${k * 40}ms">
        <span class="fd-cara" style="background-image:url(${this.imgs[k] ? this.imgs[k].url : ""})"></span>
        <input class="fd-nombre" value="${esc(p.nombre)}" data-n="${k}">
        <span class="fd-x">×</span>${paso("cant" + k, p.cantidad, 0, 99)}
        <button class="h-quitar" data-q="${k}" title="Quitar">×</button></div>`).join("");
    l.querySelectorAll(".fd-persona").forEach(f => f.onclick = e => { if (!e.target.closest("input,button")) this.elegir(+f.dataset.k); });
    l.querySelectorAll(".fd-nombre").forEach(i => i.onchange = () => api().fd_cambiar(+i.dataset.n, { nombre: i.value }).then(r => { this.personas[r.i] = r; this.pedirHoja(); }));
    const est = {};
    activarPasos(l, est, (id) => { const k = +id.slice(4); api().fd_cambiar(k, { cantidad: est[id] }).then(r => { this.personas[r.i] = r; this.pedirHoja(300); }); });
    l.querySelectorAll(".h-quitar").forEach(b => b.onclick = async () => {
      const f = b.closest(".fd-persona"); f.classList.add("fuera"); await esperar(220);
      const lista = await api().fd_quitar(+b.dataset.q);
      if (!lista.length) { Estudio.cerrar(); return; }
      this.imgs = {}; this.personas = lista; for (const p of lista) await this.cargarFoto(p.i);
      this.sel = Math.min(this.sel, lista.length - 1); this.pintarLista(); this.elegir(this.sel);
    });
  },
  elegir(k, animar) {
    this.sel = k;
    document.querySelectorAll(".fd-persona").forEach(f => f.classList.toggle("sel", +f.dataset.k === k));
    this.pintarFoto(); this.dibujar(true); this.pedirHoja(0);
  },
  pintarFoto() {
    const p = this.p(), c = $("#fd-foto"), med = this.cfg.medidas[p.forma];
    c.innerHTML = `<div class="pi-et">FOTO DE ${esc(p.nombre.toUpperCase())}</div>
      <div class="fd-caja">
        <div class="pi-et">FORMA</div>${seg("forma", [["rect", "Rectangular"], ["redonda", "Redonda"], ["ovalada", "Ovalada"]])}
        <div class="pi-et">TAMAÑO</div><select class="pi-sel" id="fd-tam">${med.map(([c2, n]) => `<option value="${c2}" ${c2 === p.tamano ? "selected" : ""}>${esc(n)}</option>`).join("")}</select>
        <div id="fd-otra" ${this.cfg.otras.includes(p.tamano) ? "" : "hidden"} class="pi-medida" style="margin-top:8px">
          <input id="fd-ow" value="${p.cara[0]}"><span>${p.forma === "redonda" ? "mm de diámetro" : "×"}</span>${p.forma === "redonda" ? "" : `<input id="fd-oh" value="${p.cara[1]}"><span>mm</span>`}</div>
        ${p.forma === "redonda" ? interruptor("fd-doblez", "Margen para doblar (máquina de botones)", p.doblez) : ""}
        <button class="link" id="fd-todas" style="margin-top:8px">Usar este tamaño para todas las personas</button>
        <div class="pi-et">AJUSTES</div>
        <div class="fd-chips">${[["luz", "Más luz"], ["fondo", "Aclarar fondo"], ["bn", "B/N"]].map(([k2, t]) => `<button class="fd-chip ${p[k2] ? "sel" : ""}" data-aj="${k2}">${t}</button>`).join("")}</div>
        <div class="pi-et">SI QUEDA VACÍO</div><select class="pi-sel" id="fd-rel">${this.cfg.rellenos.map(([v, t]) => `<option value="${v}" ${v === p.relleno ? "selected" : ""}>${t}</option>`).join("")}</select>
      </div>`;
    const est = { forma: p.forma };
    activarSegs(c, est, async () => {
      const ini = { rect: "infantil", redonda: "b32", ovalada: "ov2025" }[est.forma];
      this.aplicar(await api().fd_cambiar(this.sel, { tamano: ini }), true, true);
    });
    $("#fd-tam").onchange = async e => this.aplicar(await api().fd_cambiar(this.sel, { tamano: e.target.value }), true, true);
    const otra = () => api().fd_cambiar(this.sel, { tamano: p.tamano, otra: [$("#fd-ow").value, ($("#fd-oh") || $("#fd-ow")).value] }).then(r => this.aplicar(r, true));
    ["#fd-ow", "#fd-oh"].forEach(s => { const i = $(s); if (i) i.onchange = otra; });
    if ($("#fd-doblez")) $("#fd-doblez").onchange = async e => this.aplicar(await api().fd_cambiar(this.sel, { doblez: e.target.checked }), true);
    $("#fd-todas").onclick = async () => { this.personas = await api().fd_a_todas(this.sel); this.pedirHoja(0); aviso("Mismo tamaño para todas"); };
    $("#fd-rel").onchange = async e => this.aplicar(await api().fd_cambiar(this.sel, { relleno: e.target.value }));
    c.querySelectorAll("[data-aj]").forEach(b => b.onclick = async () => {
      b.classList.toggle("sel"); const r = await api().fd_cambiar(this.sel, { [b.dataset.aj]: b.classList.contains("sel") });
      await this.cargarFoto(this.sel); this.pintarCara(); this.aplicar(r);
    });
    $("#fd-ang").value = p.ang; $("#fd-ang-v").textContent = `${p.ang}°`;
  },
  pintarCara() { const f = document.querySelector(`.fd-persona[data-k="${this.sel}"] .fd-cara`); if (f) f.style.backgroundImage = `url(${this.imgs[this.sel].url})`; },
  aplicar(r, animar, repintarFoto) {
    this.personas[r.i] = r;
    if (repintarFoto) this.pintarFoto();
    if (animar) this.animarA(r); else this.dibujar();
    $("#fd-hueco").hidden = !r.hueco;
    this.pedirHoja();
  },
  /* transición suave del marco cuando cambia el tamaño o se reencuadra */
  animarA(r) {
    if (quieto()) { this._anim = null; this._dib = r; this.dibujar(); return; }
    const desde = Object.assign({}, this._dib || r), t0 = performance.now(), ms = 380;
    const paso_ = t => { const k = Math.min(1, (t - t0) / ms), e = 1 - Math.pow(1 - k, 3);
      this._anim = { ancho: desde.ancho + (r.ancho - desde.ancho) * e, alto: desde.alto + (r.alto - desde.alto) * e,
        cx: desde.cx + (r.cx - desde.cx) * e, cy: desde.cy + (r.cy - desde.cy) * e, k: desde.k + (r.k - desde.k) * e, ang: desde.ang + (r.ang - desde.ang) * e };
      this.dibujar(); if (k < 1) requestAnimationFrame(paso_); else { this._anim = null; this.dibujar(); } };
    requestAnimationFrame(paso_);
  },
  /* ---------- el encuadre (canvas) */
  prepararCanvas() {
    const cv = $("#fd-cv"); this.cv = cv;
    new ResizeObserver(() => this.dibujar()).observe($("#fd-area"));
    let arr = null;
    cv.onpointerdown = e => { if (!this.p()) return; cv.setPointerCapture(e.pointerId); arr = { x: e.clientX, y: e.clientY }; cv.classList.add("moviendo"); };
    cv.onpointermove = e => { if (!arr) return; const p = this.p(), g = this.geo;
      const dx = e.clientX - arr.x, dy = e.clientY - arr.y, a = p.ang * Math.PI / 180, s = p.k / g.z;
      p.cx -= (Math.cos(a) * dx - Math.sin(a) * dy) * s; p.cy -= (Math.sin(a) * dx + Math.cos(a) * dy) * s;
      arr = { x: e.clientX, y: e.clientY }; this.dibujar(); };
    cv.onpointerup = () => { if (arr) { arr = null; cv.classList.remove("moviendo"); this.guardarPos(); } };
    cv.onwheel = e => { e.preventDefault(); const p = this.p(), g = this.geo; if (!p) return;
      const f = Math.exp(-e.deltaY * 0.0015), r = cv.getBoundingClientRect();
      const mx = e.clientX - r.left - g.ox, my = e.clientY - r.top - g.oy, a = p.ang * Math.PI / 180;
      const s = p.k / g.z, px = Math.cos(a) * mx * s - Math.sin(a) * my * s + p.cx, py = Math.sin(a) * mx * s + Math.cos(a) * my * s + p.cy;
      p.k = Math.max(1, p.k / f); const s2 = p.k / g.z;
      p.cx = px - (Math.cos(a) * mx - Math.sin(a) * my) * s2; p.cy = py - (Math.sin(a) * mx + Math.cos(a) * my) * s2;
      this.dibujar(); this.guardarPos(); };
  },
  guardarPos() {
    clearTimeout(this._tp); const i = this.sel, p = this.p();
    this._tp = setTimeout(async () => { const r = await api().fd_cambiar(i, { cx: p.cx, cy: p.cy, k: p.k, ang: p.ang });
      if (this.sel === i) { $("#fd-hueco").hidden = !r.hueco; Object.assign(this.personas[i], { hueco: r.hueco }); } this.pedirHoja(); }, 260);
  },
  dibujar() {
    const cv = this.cv, p = this.p(); if (!cv || !p || this.vista !== "encuadre") return;
    const area = $("#fd-area"); if (!area) return;          // ya se cerró o se cambió de estudio
    const W = area.clientWidth, H = area.clientHeight, dpr = devicePixelRatio || 1;
    if (cv.width !== W * dpr || cv.height !== H * dpr) { cv.width = W * dpr; cv.height = H * dpr; cv.style.width = W + "px"; cv.style.height = H + "px"; }
    const ctx = cv.getContext("2d"); ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const d = Object.assign({}, p, this._anim || {}); this._dib = d;
    const z = Math.min((W - 90) / d.ancho, (H - 100) / d.alto), fw = d.ancho * z, fh = d.alto * z;
    const ox = W / 2, oy = (H - 30) / 2; this.geo = { z, ox, oy };
    ctx.fillStyle = "#2A3049"; ctx.fillRect(0, 0, W, H);
    const forma = new Path2D();
    if (p.forma === "rect") forma.rect(ox - fw / 2, oy - fh / 2, fw, fh); else forma.ellipse(ox, oy, fw / 2, fh / 2, 0, 0, Math.PI * 2);
    ctx.save(); ctx.fillStyle = p.relleno === "blanco" ? "#fff" : p.pared; ctx.fill(forma); ctx.restore();
    const im = this.imgs[this.sel];
    if (im && im.img.complete) {
      ctx.save(); ctx.translate(ox, oy); ctx.rotate(-d.ang * Math.PI / 180); ctx.scale(z / d.k, z / d.k); ctx.translate(-d.cx, -d.cy);
      ctx.drawImage(im.img, 0, 0, im.img.naturalWidth / im.f, im.img.naturalHeight / im.f); ctx.restore();
    }
    // velo afuera del marco
    const velo = new Path2D(); velo.rect(0, 0, W, H); velo.addPath(forma);
    ctx.fillStyle = "rgba(20,26,43,.62)"; ctx.fill(velo, "evenodd");
    ctx.lineWidth = 2; ctx.strokeStyle = "#fff"; ctx.stroke(forma);
    const am = "#FFE07A"; ctx.font = "600 11px Archivo"; ctx.fillStyle = am; ctx.strokeStyle = am;
    if (p.forma === "rect") {          // silueta guía: cara, ojos y barbilla
      const ry = fh * 0.237, rx = Math.min(fw * 0.45, ry * 0.79), ccx = ox, ccy = oy - fh / 2 + fh * 0.35;
      ctx.setLineDash([8, 6]); ctx.beginPath(); ctx.ellipse(ccx, ccy, rx, ry, 0, 0, 7); ctx.stroke();
      ctx.setLineDash([4, 6]); ctx.lineWidth = 1.2;
      for (const [y, t] of [[oy - fh / 2 + fh * 0.333, "ojos"], [ccy + ry, "barbilla"]]) {
        ctx.beginPath(); ctx.moveTo(ox - fw / 2, y); ctx.lineTo(ox + fw / 2, y); ctx.stroke(); ctx.fillText(t, ox - fw / 2 + 6, y - 5); }
      ctx.setLineDash([]);
    } else if (p.doblez) {
      const cw = p.cara[0] * z, ch = p.cara[1] * z;
      ctx.setLineDash([8, 6]); ctx.beginPath(); ctx.ellipse(ox, oy, cw / 2, ch / 2, 0, 0, 7); ctx.stroke(); ctx.setLineDash([]);
      ctx.textAlign = "center"; ctx.fillText("frente del botón", ox, oy - ch / 2 + 16); ctx.fillStyle = "#fff"; ctx.fillText("se dobla", ox, oy - fh / 2 + 14); ctx.textAlign = "left";
    }
    ctx.fillStyle = "#fff"; ctx.font = "700 13px Archivo"; ctx.textAlign = "center";
    ctx.fillText(p.forma === "rect" ? `${(p.ancho / 10).toFixed(1).replace(".0", "")} × ${(p.alto / 10).toFixed(1).replace(".0", "")} cm`
      : (p.doblez ? `Botón de ${p.cara[0] / 10} cm · se imprime de ${p.ancho / 10} cm` : p.medida), ox, oy + fh / 2 + 24);
    ctx.textAlign = "left";
  },
  cambiarVista() {
    const hoja = this.vista === "hoja";
    $("#fd-cv").hidden = hoja; $("#fd-hoja").hidden = !hoja; $("#fd-herr").style.visibility = hoja ? "hidden" : "";
    $("#fd-hueco").hidden = hoja || !this.p().hueco; $("#fd-pager").hidden = !hoja || (this._pags || 1) < 2;
    if (hoja) this.pedirHoja(0); else this.dibujar();
  },
  pedirHoja(espera = 250) {
    clearTimeout(this._th);
    this._th = setTimeout(async () => {
      const r = await api().fd_hoja(this.o, this.pag); if (r.vacio) return;
      this._pags = r.paginas; this.pag = Math.min(this.pag, r.paginas - 1);
      const tot = r.total, p = this.p(), caben = r.caben[this.sel];
      $("#fd-caben").innerHTML = caben ? `Caben <b>${caben}</b> de ${esc(p.nombre)} por hoja · usas <b>${tot}</b> en ${pl(r.paginas, "hoja")}` : "Con ese margen la foto no cabe en la hoja";
      $("#fd-caben").classList.toggle("mal", !caben);
      $("#es-res").textContent = `${pl(tot, "foto")} · ${pl(this.personas.length, "persona")} → ${pl(r.paginas, "hoja")} ${this.o.papel.toLowerCase()}` + (r.avisos.length ? " · " + r.avisos.join(" ") : "");
      $("#fd-pager").hidden = this.vista !== "hoja" || r.paginas < 2; $("#fd-pag").textContent = `Hoja ${this.pag + 1} de ${r.paginas}`;
      const img = $("#fd-hoja-img"); if (img.src !== r.url) { img.classList.remove("entra"); img.src = r.url; void img.offsetWidth; img.classList.add("entra"); }
    }, espera);
  },
  imprimir: async () => { const r = await api().fd_crear(FD.o); Estudio.crearEImprimir(r, { escala: "real", papel: r.papel, lados: "no" }); },
  guardar: async () => Estudio.crearYGuardar(await api().fd_crear(FD.o), "fotos para documentos.pdf"),
};

/* ================================================================== Credencial por los dos lados */
const CRED = {
  titulo: "Credencial por los dos lados", sub: "INE, licencia, pasaporte… · se enderezan y recortan solas · a tamaño real",
  /* 11.1: tipos de documento, pasaporte, «Mis medidas» y varios documentos en una hoja */
  NOMBRES: { ine: "INE", licencia: "Licencia", escolar: "Credencial escolar", pasaporte: "Pasaporte", otra: "Credencial" },
  async armar(lado, vista) {
    const c = await api().cred_iniciar();
    const tipo = c.tipo || "ine";
    this.o = { papel: c.papel, duplex: c.duplex, guias: c.guias, contraste: c.contraste, bn: false, copias: 1, otra: false, ancho: 85.6, alto: 54,
      tam: tipo === "pasaporte" ? "pasaporte" : "credencial", tipo };
    this.medidas = c.medidas || []; this.lista = [];
    this.pag = 0;
    lado.innerHTML = `<div id="cr-lista-caja" hidden><div class="pi-et">EN ESTA HOJA</div><div class="cr-lista" id="cr-lista"></div></div>
      <div class="pi-et">DOCUMENTO</div>${seg("tipo", [["ine", "INE"], ["licencia", "Licencia"], ["escolar", "Escolar"], ["pasaporte", "Pasaporte"], ["otra", "Otra"]]).replace('class="seg', 'class="seg cr-tipos')}
      <div class="cr-lados">${["frente", "vuelta"].map(k => `<div class="cr-lado" id="cr-${k}" data-k="${k}">
        <div class="pi-et">${k === "frente" ? "FRENTE" : 'VUELTA <span class="cr-opc" hidden>(opcional)</span>'}</div><div class="cr-foto" data-elegir="${k}"></div><div class="cr-estado"></div>
        <div class="cr-acc"><button class="link" data-a="girar">${icono("girar_der", 15)} Girar</button><button class="link" data-a="auto"></button><button class="link" data-a="cambiar">Cambiar</button></div></div>`).join("")}</div>
      <button class="h-agregar cr-agregar" id="cr-agregar">+ Agregar otro documento a esta hoja<span>Por ejemplo, INE y licencia del mismo cliente</span></button>
      <div class="pi-et">TAMAÑO</div>${seg("tam", [["credencial", "Credencial 8.6×5.4"], ["pasaporte", "Pasaporte 12.5×8.8"], ["otra", "Otra"]])}
      <div class="pi-medida" id="cr-otra" hidden style="margin-top:8px"><input data-num="ancho" value="85.6" data-min="20" data-max="200"><span>×</span><input data-num="alto" value="54" data-min="20" data-max="200"><span>mm</span></div>
      <div id="cr-medidas"></div>
      <div class="pi-et">PAPEL</div>${seg("papel", c.papeles.map(p => [p, p]))}
      <div class="pi-fila"><div><div class="pi-et">COPIAS</div>${paso("copias", 1, 1, 40)}</div><div class="cr-caben" id="cr-caben"></div></div>
      ${interruptor("cr-duplex", "Por los dos lados de la hoja (frentes y vueltas atrás)", c.duplex)}
      ${interruptor("cr-guias", "Guías de corte", c.guias)}
      ${interruptor("cr-contraste", "Más contraste (letras más nítidas)", c.contraste)}
      ${interruptor("cr-bn", "Blanco y negro", false)}`;
    vista.innerHTML = `<div class="es-tabs"><span class="cr-tit-hoja" id="cr-cara">Tamaño real al imprimir</span>
        <div class="es-pager" id="cr-pager" hidden><button data-p="-1">‹</button><span id="cr-pag"></span><button data-p="1">›</button></div></div>
      <div class="es-area"><div class="es-hoja"><img id="cr-hoja-img"></div></div>`;
    activarSegs(lado, this.o, campo => {
      if (campo === "tipo") {                               // el tipo propone su medida
        if (this.o.tipo === "pasaporte" && this.o.tam === "credencial") this.o.tam = "pasaporte";
        else if (["ine", "licencia", "escolar"].includes(this.o.tipo) && this.o.tam === "pasaporte") this.o.tam = "credencial";
        Impresion.marcarSeg(lado.querySelector('.seg[data-campo="tam"]'), this.o.tam, true);
      }
      this.o.otra = this.o.tam === "otra"; $("#cr-otra").hidden = !this.o.otra; this.marcarTipo(); this.pintarMedidas(); this.pedir(); });
    $("#cr-agregar").onclick = () => this.agregar();
    this.marcarTipo(); this.pintarMedidas();
    activarPasos(lado, this.o, () => this.pedir(300));
    ["duplex", "guias", "contraste", "bn"].forEach(k => $(`#cr-${k}`).onchange = e => { this.o[k] = e.target.checked; this.pag = 0; this.pedir(); });
    vista.querySelectorAll("[data-p]").forEach(b => b.onclick = () => { this.pag = Math.max(0, Math.min(1, this.pag + +b.dataset.p)); this.pedir(0); });
    lado.querySelectorAll(".cr-lado").forEach(l => {
      const k = l.dataset.k;
      l.querySelector(".cr-foto").onclick = () => this.cargar(k);
      l.querySelectorAll("[data-a]").forEach(b => b.onclick = async () => {
        const a = b.dataset.a;
        if (a === "cambiar") return this.cargar(k);
        if (a === "girar") { const im = l.querySelector(".cr-foto img"); if (im) im.style.transform = "rotate(90deg)"; await esperar(260); }
        this.pintarLado(await api()[a === "girar" ? "cred_girar" : "cred_auto"](k)); this.pedir(0);
      });
    });
    ["frente", "vuelta"].forEach(k => this.pintarLado({ clave: k, vacio: true }));
    this.pedir(0);
    setTimeout(() => this.cargar("frente"), 500);
    return true;
  },
  marcarTipo() {
    const n = this.NOMBRES[this.o.tipo] || "Credencial", t = document.querySelector("#estudio .es-tit");
    if (t) t.textContent = this.lista.length ? "Varios documentos en una hoja" : this.o.tipo === "pasaporte" ? "Pasaporte (hoja de datos)" : `${n} por los dos lados`;
    document.querySelectorAll(".cr-opc").forEach(e => e.hidden = this.o.tipo !== "pasaporte" && this.o.tam !== "pasaporte");
    const act = document.querySelector(".cr-doc.actual strong"); if (act) act.textContent = n;
  },
  pintarMedidas() {
    const caja = $("#cr-medidas"); if (!caja) return;
    const otra = this.o.tam === "otra";
    if (!this.medidas.length && !otra) { caja.innerHTML = ""; return; }
    caja.innerHTML = `<div class="pi-et" style="margin-top:10px">MIS MEDIDAS</div><div class="cr-chips">${this.medidas.map((m, i) =>
      `<span class="cr-chip ${otra && Math.abs(m.ancho - this.o.ancho) < .05 && Math.abs(m.alto - this.o.alto) < .05 ? "on" : ""}" data-i="${i}" title="${m.ancho} × ${m.alto} mm"><button data-usar="${i}">${esc(m.nombre)} · ${+(m.ancho / 10).toFixed(2)} × ${+(m.alto / 10).toFixed(2)} cm</button><button class="cr-chip-x" data-borrar="${i}" aria-label="Borrar ${esc(m.nombre)}">×</button></span>`).join("")}
      ${otra ? '<button class="cr-chip mas" id="cr-guardar-medida">+ Guardar esta medida</button>' : ""}</div>`;
    caja.querySelectorAll("[data-usar]").forEach(b => b.onclick = () => { const m = this.medidas[+b.dataset.usar];
      Object.assign(this.o, { tam: "otra", otra: true, ancho: m.ancho, alto: m.alto });
      Impresion.marcarSeg(document.querySelector('#estudio .seg[data-campo="tam"]'), "otra", true); $("#cr-otra").hidden = false;
      document.querySelector('#estudio [data-num="ancho"]').value = m.ancho; document.querySelector('#estudio [data-num="alto"]').value = m.alto;
      this.pintarMedidas(); this.marcarTipo(); this.pedir(0); });
    caja.querySelectorAll("[data-borrar]").forEach(b => b.onclick = async () => { const m = this.medidas[+b.dataset.borrar];
      this.medidas = (await api().cred_borrar_medida(m.nombre)).medidas || []; this.pintarMedidas(); });
    const g = $("#cr-guardar-medida");
    if (g) g.onclick = async () => {
      const nombre = await Dialogo.abrir({ titulo: "Guardar esta medida", texto: `${+(this.o.ancho / 10).toFixed(2)} × ${+(this.o.alto / 10).toFixed(2)} cm · ¿cómo la llamamos?`,
        campo: { ayuda: "Por ejemplo: Tarjeta de circulación" }, botones: [["Cancelar", "suave", false], ["Guardar", "rojo", true]] });
      if (!nombre) return;
      const r = await api().cred_guardar_medida(nombre, this.o.ancho, this.o.alto);
      if (r.error) { aviso(r.error); return; } this.medidas = r.medidas; this.pintarMedidas(); aviso(`✓ Se guardó «${nombre}»`);
    };
  },
  async agregar() {
    const r = await api().cred_agregar(this.o); if (r.error) { aviso(r.error, 3500); return; }
    this.lista = r.lista; this.pintarLista(); ["frente", "vuelta"].forEach(k => this.pintarLado({ clave: k, vacio: true }));
    this.marcarTipo(); this.pedir(0); aviso("Listo: ahora pon las fotos del siguiente documento", 3200);
    setTimeout(() => this.cargar("frente"), 450);
  },
  pintarLista() {
    $("#cr-lista-caja").hidden = !this.lista.length;
    $("#cr-lista").innerHTML = this.lista.map((d, i) => `<div class="cr-doc"><b>${i + 1}</b>${d.url ? `<img src="${d.url}" alt="">` : ""}
      <span><strong>${esc(d.nombre)}</strong><small>${esc(d.caras)} · ${esc(d.medida)}</small></span><button class="v-x" data-q="${i}" aria-label="Quitar ${esc(d.nombre)}">×</button></div>`).join("")
      + `<div class="cr-doc actual"><b>${this.lista.length + 1}</b><span><strong>${esc(this.NOMBRES[this.o.tipo] || "Credencial")}</strong><small>el que estás armando abajo</small></span></div>`;
    $("#cr-lista").querySelectorAll("[data-q]").forEach(b => b.onclick = async () => {
      this.lista = (await api().cred_quitar_doc(+b.dataset.q)).lista; this.pintarLista(); this.marcarTipo(); this.pedir(0); });
  },
  async cargar(k, ruta) {
    const l = $(`#cr-${k}`); l.classList.add("cargando");
    const r = await api().cred_cargar(k, ruta || null); l.classList.remove("cargando");
    if (r.cancelado) return; if (r.error) { aviso(r.error, 4000); return; }
    this.pintarLado(r); this.pedir(0);
    if (k === "frente" && $("#cr-vuelta").classList.contains("vacio") && !ruta) setTimeout(() => this.cargar("vuelta"), 450);
  },
  recibir(rutas) { const vacio = ["frente", "vuelta"].filter(k => $(`#cr-${k}`).classList.contains("vacio"));
    rutas.slice(0, 2).forEach((r, j) => this.cargar(vacio[j] || (j ? "vuelta" : "frente"), r)); },
  pintarLado(r) {
    const l = $(`#cr-${r.clave}`), f = l.querySelector(".cr-foto"), est = l.querySelector(".cr-estado"), au = l.querySelector('[data-a="auto"]');
    l.classList.toggle("vacio", !!r.vacio);
    if (r.vacio) { f.innerHTML = `<div class="cr-vacio"><b>Elegir la foto</b><span>del ${r.clave} · o suéltala aquí</span></div>`; est.textContent = ""; return; }
    f.innerHTML = `<img src="${r.url}" class="aparece-foto">`;
    if (r.auto && r.detectada) { est.innerHTML = "✓ Enderezada y recortada sola"; est.className = "cr-estado ok"; au.textContent = "Foto completa"; }
    else if (r.auto) { est.textContent = "No encontré bien la orilla: se usa la foto completa. Tómala sobre una mesa de otro color."; est.className = "cr-estado mal"; au.textContent = ""; }
    else { est.textContent = "Foto completa (ya venía recortada)"; est.className = "cr-estado"; au.textContent = "Recortar sola"; }
  },
  pedir(espera = 200) {
    clearTimeout(this._t);
    this._t = setTimeout(async () => {
      const r = await api().cred_hoja(this.o, this.pag);
      this.pag = Math.min(this.pag, r.paginas - 1);
      $("#cr-caben").innerHTML = r.varios && r.documentos > 1 ? (r.caben ? `el juego cabe <b>${r.caben}</b> ${r.caben === 1 ? "vez" : "veces"} por hoja` : "usa más de una hoja")
        : `caben <b>${r.caben}</b> en una hoja`;
      this.nombre = r.nombre;
      if (r.copias !== this.o.copias) { this.o.copias = r.copias; document.querySelector('[data-num="copias"]').value = r.copias; }
      $("#cr-pager").hidden = r.paginas < 2; $("#cr-pag").textContent = `Cara ${this.pag + 1} de ${r.paginas}`;
      $("#cr-cara").textContent = this.o.duplex ? (this.pag ? "Cara 2: vueltas (al voltear la hoja caen atrás de su frente)" : "Cara 1: frentes") : "Tamaño real al imprimir";
      const hojas = this.o.duplex ? Math.ceil(r.paginas / 2) : r.paginas;
      $("#es-res").textContent = (r.documentos > 1 ? `${r.documentos} documentos` : `${r.copias} ${(this.o.tipo === "ine" ? "INE" : (this.NOMBRES[this.o.tipo] || "credencial").toLowerCase())}`) +
        (r.documentos > 1 && r.copias > 1 ? ` × ${r.copias}` : "") + ` · ${hojas} hoja${hojas === 1 ? "" : "s"} ${this.o.papel.toLowerCase()}` + (this.o.duplex ? " · por los dos lados" : "");
      const img = $("#cr-hoja-img"); if (img.src !== r.url) { img.classList.remove("entra"); img.src = r.url; void img.offsetWidth; img.classList.add("entra"); }
    }, espera);
  },
  imprimir: async () => { const r = await api().cred_crear(CRED.o); Estudio.crearEImprimir(r, { escala: "real", papel: r.papel, lados: r.duplex ? "largo" : "no" }); },
  guardar: async () => { const r = await api().cred_crear(CRED.o); Estudio.crearYGuardar(r, r.sugerido || "credencial.pdf"); },
};

/* ================================================================== Configuración (beta 7) */
const CONF = {
  titulo: "Configuración", sub: "Se guarda sola al cambiar cada opción", sinPie: true,
  async armar(lado, vista) {
    const r = await api().config_leer(); this.r = r; this.c = r.cfg; this.sec = this.sec || "apariencia";
    const secs = [["apariencia", icono("apariencia", 20), "Apariencia", "Tema, decoración y animaciones"], ["privacidad", icono("candado", 20), "Privacidad", "Modo discreto y recientes"],
      ["imprimir", icono("impresora", 20), "Impresión", "Impresora, papel y color de siempre"],
      ["ocr", icono("letra", 20), "Leer texto (OCR)", "Calidad, idioma y velocidad"], ["inicio", icono("teclado", 20), "Inicio y atajos", "Qué tareas salen y con qué tecla"],
      ["acerca", icono("info", 20), "Acerca de", `Versión ${r.version}`]];
    lado.innerHTML = secs.map(([k, ic, t, d]) => `<button class="cf-sec ${k === this.sec ? "sel" : ""}" data-s="${k}"><span class="cf-ic">${ic}</span><span><b>${t}</b><small>${esc(d)}</small></span></button>`).join("");
    lado.querySelectorAll(".cf-sec").forEach(b => b.onclick = () => { lado.querySelectorAll(".cf-sec").forEach(x => x.classList.toggle("sel", x === b)); this.sec = b.dataset.s; this.pintar(); });
    vista.innerHTML = `<div class="cf-cont" id="cf-cont"></div>`;
    this.pintar(); return true;
  },
  fila(t, d, ctrl) { return `<div class="cf-fila"><div><b>${t}</b>${d ? `<small>${d}</small>` : ""}</div><div class="cf-ctrl">${ctrl}</div></div>`; },
  sw(k) { return `<label class="sw" style="margin:0"><input type="checkbox" data-k="${k}" ${this.c[k] ? "checked" : ""}><span class="sw-p"></span></label>`; },
  pintar() {
    const c = this.c, cont = $("#cf-cont"); let h = "";
    if (this.sec === "inicio") { IA.pintar(cont, true); return; }
    if (this.sec === "apariencia") h = `<h3 class="tit">Apariencia</h3>
      <div class="cf-temas">${[["auto", "Automático", "Como Windows"], ["claro", "Claro", "Siempre claro"], ["oscuro", "Oscuro", "Siempre oscuro"], ["hora", "Según la hora", `Oscuro de ${horaTxt(c.tema_hora_noche ?? 19)} a ${horaTxt(c.tema_hora_dia ?? 7)}`]]
        .map(([v, t, d]) => `<button class="cf-tema ${c.web_tema === v ? "sel" : ""}" data-tema="${v}"><span class="cf-muestra ${v}"><i></i><i></i><i></i></span><b>${t}</b><small>${d}</small></button>`).join("")}</div>
      ${this.fila("Horario de «Según la hora»", "A qué hora empieza el tema claro (día) y a qué hora el oscuro (noche)",
        `<div class="cf-horas"><label>Día desde <select class="pi-sel" data-k="tema_hora_dia">${horasOpc(c.tema_hora_dia ?? 7)}</select></label>
         <label>Noche desde <select class="pi-sel" data-k="tema_hora_noche">${horasOpc(c.tema_hora_noche ?? 19)}</select></label></div>`)}
      ${this.fila("Color de acento", "Botones, selecciones e íconos. El rojo del logo no cambia",
        `<div class="cf-colores">${[["morado", "#6D4AE0", "Morado"], ["azul", "#2563EB", "Azul"], ["verde", "#13976A", "Verde"], ["naranja", "#E2672A", "Naranja"], ["rosa", "#D23C86", "Rosa"]]
          .map(([v, col, t]) => `<button class="cf-color ${(c.web_acento || "morado") === v ? "sel" : ""}" data-acento="${v}" title="${t}"><i style="background:${col}"></i>${t}</button>`).join("")}</div>`)}
      ${this.fila("Fondo del visor", "Lo que se ve detrás de las hojas del PDF. En gris u oscuro se distinguen mejor las orillas",
        `<div class="cf-colores">${[["crema", "#F4EBDD", "Crema"], ["claro", "#DADDE5", "Gris claro"], ["gris", "#8A8F9E", "Gris"], ["oscuro", "#23273A", "Oscuro"]]
          .map(([v, col, t]) => `<button class="cf-color cf-fv ${(c.web_fondo_visor || "crema") === v ? "sel" : ""}" data-fv="${v}" title="${t}"><i style="background:${col}"></i>${t}</button>`).join("")}</div>`)}
      ${this.fila("Decoración del mes", "Foquitos, papel picado… arriba del Inicio, según la temporada", this.sw("temporada"))}
      ${this.fila("Tono del fondo de pantalla", "El fondo del programa toma un poco del color de tu fondo de Windows", this.sw("mica"))}
      ${this.fila("Animaciones", "Movimientos suaves al abrir paneles y cambiar cosas (apágalas en equipos muy lentos)", this.sw("web_animaciones"))}`;
    else if (this.sec === "privacidad") h = `<h3 class="tit">Privacidad</h3>
      ${this.fila("Modo discreto", "No guarda recientes ni nombres de archivo en el historial (para documentos de clientes)", this.sw("modo_discreto"))}
      ${this.fila("Borrar los recientes", "Quita la lista de archivos recientes (también la de Windows)", '<button class="btn suave-barra" id="cf-borrar-rec">Borrar ahora</button>')}
      ${this.fila("Borrar rastros de clientes", "Miniaturas y recientes de más días que esto se borran solos al abrir el programa", `<select class="pi-sel" data-k="rastros_dias">${[[0, "Nunca"], [1, "Cada día"], [3, "3 días"], [7, "7 días"], [14, "14 días"], [30, "30 días"]].map(([v, t]) => `<option value="${v}" ${String(c.rastros_dias) === String(v) ? "selected" : ""}>${t}</option>`).join("")}</select>`)}`;
    else if (this.sec === "imprimir") h = `<h3 class="tit">Impresión</h3>
      ${this.fila("Impresora de siempre", "Con la que abre el panel Imprimir", `<select class="pi-sel" data-k="impresora_pred"><option value="">La predeterminada de Windows</option>${this.r.impresoras.map(n => `<option ${n === c.impresora_pred ? "selected" : ""}>${esc(n)}</option>`).join("")}</select>`)}
      ${this.r.impresoras.length ? this.fila("Solo blanco y negro", "Impresoras que no tienen color (o que no quieres que gasten tinta de color)",
        `<div class="cf-bn">${this.r.impresoras.map(n => `<label class="cf-chk"><input type="checkbox" data-bn="${esc(n)}" ${(c.impresoras_solo_bn || []).includes(n) ? "checked" : ""}> ${esc(n)}</label>`).join("")}</div>`) : ""}
      ${this.fila("Impresora para blanco y negro", "Con color en «Auto», las hojas sin color se mandan aquí (Automática: la elige el programa)", `<select class="pi-sel" data-k="impresora_bn_pred"><option value="">Automática</option>${this.r.impresoras.map(n => `<option ${n === c.impresora_bn_pred ? "selected" : ""}>${esc(n)}</option>`).join("")}</select>`)}
      ${this.fila("Hoja", "Cómo se acomoda cada página en la hoja (forma Normal y Varias por hoja)", `<select class="pi-sel" data-k="orientacion_pred">${[["auto", "Automática (según la página)"], ["vertical", "Siempre vertical"], ["horizontal", "Siempre horizontal"]].map(([v, t]) => `<option value="${v}" ${(c.orientacion_pred || "auto") === v ? "selected" : ""}>${t}</option>`).join("")}</select>`)}
      ${this.fila("Cerrar el panel al terminar", "Al mandar a imprimir, el panel Imprimir se cierra solo", this.sw("cerrar_al_imprimir"))}
      ${this.fila("Sonido al terminar", "Un «tilín» cuando las hojas ya se mandaron a la impresora", this.sw("sonido_imprimir"))}
      ${this.fila("Papel", "", `<select class="pi-sel" data-k="papel_pred">${this.r.papeles.map(p => `<option ${p === c.papel_pred ? "selected" : ""}>${esc(p)}</option>`).join("")}</select>`)}
      ${this.fila("Color", "", `<select class="pi-sel" data-k="color_pred">${["Todo a color", "Todo en blanco y negro", "Automático (detectar páginas a color)"].map(p => `<option ${p === c.color_pred ? "selected" : ""}>${p}</option>`).join("")}</select>`)}
      ${this.fila("Calidad", "", `<select class="pi-sel" data-k="calidad_pred">${["Borrador (150 ppp)", "Normal (300 ppp)", "Alta (600 ppp)"].map(p => `<option ${p === c.calidad_pred ? "selected" : ""}>${p}</option>`).join("")}</select>`)}
      ${this.fila("Detectar color", "En «Auto»: ¿qué cuenta como página a color?", `<select class="pi-sel" data-k="sensibilidad_color"><option value="detalles" ${c.sensibilidad_color !== "cualquiera" ? "selected" : ""}>Solo si tiene fotos o dibujos a color</option><option value="cualquiera" ${c.sensibilidad_color === "cualquiera" ? "selected" : ""}>Cualquier toque de color</option></select>`)}
      ${this.fila("Numerar las hojas", "Un número chiquito para juntarlas después", this.sw("numerar_pred"))}
      ${this.fila("Margen", "Espacio en blanco alrededor de cada hoja al acomodar páginas", `<select class="pi-sel" data-k="margen_pred">${[[0, "Sin margen"], [3, "3 mm"], [5, "5 mm"], [8, "8 mm"], [10, "10 mm"], [15, "15 mm"]].map(([v, t]) => `<option value="${v}" ${String(c.margen_pred) === String(v) ? "selected" : ""}>${t}</option>`).join("")}</select>`)}
      ${this.fila("Intercalar copias", "Con varias copias: 1-2-3, 1-2-3… (apagado: 1-1, 2-2, 3-3)", this.sw("intercalar_pred"))}
      ${this.fila("Preparar hojas en paralelo", "Usa todos los núcleos del procesador para preparar las hojas más rápido", this.sw("imprimir_paralelo"))}
      ${this.fila("Calidad justa", "Cada hoja se prepara solo con la resolución que necesita (más rápido y menos memoria)", this.sw("calidad_justa"))}`;
    else if (this.sec === "ocr") h = `<h3 class="tit">Leer texto (OCR)</h3>
      ${this.fila("Calidad de lectura", "Más calidad lee mejor letras chicas, pero tarda más", `<select class="pi-sel" data-k="ocr_dpi">${[[200, "Rápida (200 ppp)"], [300, "Normal (300 ppp)"], [400, "Fina (400 ppp)"]].map(([v, t]) => `<option value="${v}" ${String(c.ocr_dpi) === String(v) ? "selected" : ""}>${t}</option>`).join("")}</select>`)}
      ${this.fila("Idioma", "En qué idioma están los documentos escaneados", `<select class="pi-sel" data-k="ocr_idioma">${[["spa", "Español"], ["spa+eng", "Español e inglés"], ["eng", "Inglés"]].map(([v, t]) => `<option value="${v}" ${String(c.ocr_idioma) === String(v) ? "selected" : ""}>${t}</option>`).join("")}</select>`)}
      ${this.fila("Núcleos del procesador", `Cuántos usar al leer varias hojas (este equipo tiene ${(this.c.nucleos_equipo || 4)})`, `<select class="pi-sel" data-k="ocr_nucleos">${[[0, "Automático"], ...Array.from({ length: Math.min(8, (this.c.nucleos_equipo || 4)) }, (_, i) => [i + 1, String(i + 1)])].map(([v, t]) => `<option value="${v}" ${String(c.ocr_nucleos) === String(v) ? "selected" : ""}>${t}</option>`).join("")}</select>`)}`;
    else h = `<h3 class="tit">Lector PDF La Goma</h3>
      <div class="cf-acerca"><div><small>Versión</small><b>${esc(this.r.version)}</b></div><div><small>Tardó en abrir</small><b>${$("#m-abrir").textContent}</b></div>
        <div><small>Memoria</small><b>${$("#m-prog").textContent} + ${$("#m-edge").textContent}</b></div></div>
      ${this.fila("Diagnóstico del arranque", "Qué parte tarda al abrir en esta computadora (también con Ctrl+Mayús+D)", `<button class="btn suave" id="cf-diag">Ver</button>`)}
      <p class="cf-txt">Hecho para el mostrador de Papelería La Goma. Desde la versión 11 todo vive en esta ventana.</p>`;
    cont.classList.remove("entra"); cont.innerHTML = h; void cont.offsetWidth; cont.classList.add("entra");
    cont.querySelectorAll("input[data-k]").forEach(i => i.onchange = () => this.poner(i.dataset.k, i.checked));
    cont.querySelectorAll("select[data-k]").forEach(i => i.onchange = () => this.poner(i.dataset.k, i.value));
    cont.querySelectorAll("input[data-bn]").forEach(i => i.onchange = () =>
      this.poner("impresoras_solo_bn", [...cont.querySelectorAll("input[data-bn]:checked")].map(x => x.dataset.bn)));
    cont.querySelectorAll("[data-acento]").forEach(b => b.onclick = () => { cont.querySelectorAll("[data-acento]").forEach(x => x.classList.toggle("sel", x === b));
      c.web_acento = b.dataset.acento; this.poner("web_acento", b.dataset.acento); aplicarColores(b.dataset.acento); });
    cont.querySelectorAll("[data-fv]").forEach(b => b.onclick = () => { cont.querySelectorAll("[data-fv]").forEach(x => x.classList.toggle("sel", x === b));
      c.web_fondo_visor = b.dataset.fv; this.poner("web_fondo_visor", b.dataset.fv); aplicarColores(undefined, b.dataset.fv); });
    cont.querySelectorAll(".cf-tema").forEach(b => b.onclick = () => { cont.querySelectorAll(".cf-tema").forEach(x => x.classList.toggle("sel", x === b));
      this.poner("web_tema", b.dataset.tema); aplicarTema(b.dataset.tema, true); });
    if ($("#cf-borrar-rec")) $("#cf-borrar-rec").onclick = async () => { await api().borrar_recientes(); if (window.pintarRecientes) pintarRecientes([]); aviso("✓ Se borraron los recientes"); };
    if ($("#cf-diag")) $("#cf-diag").onclick = () => { Estudio.cerrar(); Medicion.abrir(); };
  },
  async poner(k, v) {
    const r = await api().config_poner(k, v); if (r.error) { aviso(r.error); return; }
    this.c[k] = r.valor;
    if (k === "web_animaciones") document.body.classList.toggle("sin-anim", !v);
    if (k === "temporada" || k === "modo_discreto") cargarInicio();
    if (["impresora_pred", "impresora_bn_pred", "cerrar_al_imprimir", "sonido_imprimir", "papel_pred", "color_pred", "impresoras_solo_bn"].includes(k)) Impresion.ops = null;
    if (k === "tema_hora_dia" || k === "tema_hora_noche") {
      Tema.horas = [this.c.tema_hora_dia ?? 7, this.c.tema_hora_noche ?? 19]; if (DATOS) { DATOS.hora_dia = Tema.horas[0]; DATOS.hora_noche = Tema.horas[1]; }
      aplicarTema(Tema.elegido, true); const m = document.querySelector('.cf-tema[data-tema="hora"] small');
      if (m) m.textContent = `Oscuro de ${horaTxt(Tema.horas[1])} a ${horaTxt(Tema.horas[0])}`; }
    aviso("✓ Guardado", 1200);
  },
};

/* 11.3: Configuración › Inicio y atajos — qué tareas salen en el Inicio, en qué orden y con qué tecla */
const IA = {
  d: null, claves: [], atajos: {},
  async pintar(cont, cargar) {
    if (cargar || !this.d) this.tomar(await api().inicio_tareas());
    const d = this.d, nom = c => (d.catalogo.find(t => t.clave === c) || {}).nombre || c;
    const filas = this.claves.map((c, i) => { const t = d.catalogo.find(x => x.clave === c) || {}, k = this.atajos[c] || "";
      return `<div class="ia-fila" data-c="${c}"><span class="ia-num">${i + 1}</span>${ico(t.icono, t.color)}<b>${esc(t.nombre || c)}</b>
        <button class="ia-tecla ${k ? "" : "vacia"}" title="Cambiar la tecla">${k ? esc(k) : "Sin tecla"}</button>
        <span class="ia-btns"><button class="ia-b" data-m="-1" title="Subir" ${i ? "" : "disabled"}>↑</button><button class="ia-b" data-m="1" title="Bajar" ${i < this.claves.length - 1 ? "" : "disabled"}>↓</button>
        <button class="ia-b" data-q title="Quitar del Inicio" ${this.claves.length > 1 ? "" : "disabled"}>×</button></span></div>`; }).join("");
    const libres = d.catalogo.filter(t => !this.claves.includes(t.clave)), grupos = [...new Set(libres.map(t => t.grupo))];
    cont.classList.remove("entra");
    cont.innerHTML = `<h3 class="tit">Inicio y atajos</h3>
      <p class="cf-txt">${d.auto ? "Ahora las tareas del Inicio se eligen solas (las que más usas). Si cambias algo aquí, quedan fijas como las dejes." : "Estas son las tareas que elegiste para el Inicio."}
        Haz clic en la tecla de una tarea y presiona la nueva.</p>
      <div class="ia-lista">${filas}</div>
      <div class="ia-pie">
        ${this.claves.length < d.max ? `<select class="pi-sel" id="ia-agregar"><option value="">+ Agregar una tarea al Inicio…</option>${grupos.map(g => `<optgroup label="${esc(g)}">${libres.filter(t => t.grupo === g).map(t => `<option value="${t.clave}">${esc(t.nombre)}</option>`).join("")}</optgroup>`).join("")}</select>` : `<small>Ya tienes ${d.max}, el máximo.</small>`}
        <button class="btn suave-barra" id="ia-pred">Teclas de siempre (F2, F4…)</button>
        ${d.auto ? "" : `<button class="link" id="ia-auto">Volver a automático</button>`}</div>
      <p class="ia-ayuda">Sirve una tecla F (F2 a F12, menos F3 y F11) o una combinación con Ctrl o Alt, por ejemplo <kbd>Ctrl+Mayús+I</kbd> o <kbd>Alt+1</kbd>.
        Al cambiarla, <kbd>Supr</kbd> deja la tarea sin tecla y <kbd>Esc</kbd> cancela.</p>`;
    void cont.offsetWidth; cont.classList.add("entra");
    cont.querySelectorAll(".ia-fila").forEach(f => { const c = f.dataset.c, i = this.claves.indexOf(c);
      f.querySelectorAll("[data-m]").forEach(b => b.onclick = () => { const j = i + +b.dataset.m; [this.claves[i], this.claves[j]] = [this.claves[j], this.claves[i]]; this.guardar(cont); });
      f.querySelector("[data-q]").onclick = () => { this.claves.splice(i, 1); delete this.atajos[c]; this.guardar(cont, `Se quitó «${nom(c)}» del Inicio`); };
      f.querySelector(".ia-tecla").onclick = e => this.capturar(cont, c, e.currentTarget, nom); });
    const ag = $("#ia-agregar"); if (ag) ag.onchange = () => { if (!ag.value) return; this.claves.push(ag.value); this.guardar(cont, `Se agregó «${nom(ag.value)}»`); };
    $("#ia-pred").onclick = () => { this.atajos = {}; this.claves.forEach((c, i) => { if (d.predeterminadas[i]) this.atajos[c] = d.predeterminadas[i]; }); this.guardar(cont, "Teclas F2, F4, F5… por orden"); };
    if ($("#ia-auto")) $("#ia-auto").onclick = async () => { this.tomar(await api().inicio_tareas_auto()); await cargarInicio(); this.pintar(cont); aviso("Las tareas se vuelven a elegir solas", 2500); };
  },
  tomar(d) { this.d = d; this.claves = d.lista.map(t => t.clave); this.atajos = {}; d.lista.forEach(t => { if (t.tecla) this.atajos[t.clave] = t.tecla; }); },
  capturar(cont, c, btn, nom) {
    if (this._fin) this._fin();
    btn.classList.add("esperando"); btn.textContent = "Presiona la tecla…";
    let vivo = true;
    const fin = () => { vivo = false; window.removeEventListener("keydown", tecla, true); document.removeEventListener("mousedown", fuera, true); this._fin = null; };
    const fuera = ev => { if (ev.target !== btn) { fin(); this.pintar(cont); } };
    const tecla = ev => {
      ev.preventDefault(); ev.stopImmediatePropagation();
      if (["Control", "Alt", "Shift", "Meta", "AltGraph"].includes(ev.key)) return;
      fin();
      if (ev.key === "Escape") { this.pintar(cont); return; }
      if (ev.key === "Delete" || ev.key === "Backspace") { delete this.atajos[c]; this.guardar(cont, `«${nom(c)}» quedó sin tecla`); return; }
      const t = comboDe(ev), err = teclaError(t);
      if (err) { aviso(err, 4500); this.pintar(cont); return; }
      const otra = this.claves.find(x => x !== c && this.atajos[x] === t);
      if (otra) delete this.atajos[otra];
      this.atajos[c] = t;
      this.guardar(cont, otra ? `${t} ahora abre «${nom(c)}» (se la quité a «${nom(otra)}»)` : `${t} abre «${nom(c)}»`);
    };
    window.addEventListener("keydown", tecla, true); setTimeout(() => { if (vivo) document.addEventListener("mousedown", fuera, true); }, 0);
    this._fin = fin;
  },
  async guardar(cont, msg) {
    const r = await api().inicio_tareas_poner(this.claves, this.atajos);
    if (r.error) { aviso(r.error, 3000); this.tomar(await api().inicio_tareas()); this.pintar(cont); return; }
    this.tomar(r); await cargarInicio(); this.pintar(cont); aviso(msg ? "✓ " + msg : "✓ Guardado", 2600);
  },
};
window.IA = IA;

/* ================================================================== Historial de impresiones (beta 7) */
const HIST = {
  titulo: "Historial de impresiones", sub: "Lo que se mandó a la impresora desde este programa", sinPie: true,
  async armar(lado, vista) {
    this.est = { periodo: this.est ? this.est.periodo : "semana" };
    lado.innerHTML = `<div class="pi-et">PERIODO</div>${seg("periodo", [["hoy", "Hoy"], ["semana", "7 días"], ["mes", "Este mes"], ["todo", "Todo"]])}
      <div class="hi-tarjetas"><div class="hi-t"><small>Hojas a color</small><b id="hi-color">0</b></div><div class="hi-t"><small>Blanco y negro</small><b id="hi-bn">0</b></div>
        <div class="hi-t"><small>Trabajos</small><b id="hi-trab">0</b></div><div class="hi-t total"><small>Total de hojas</small><b id="hi-total">0</b></div></div>
      <div class="pi-et">POR DÍA</div><div class="hi-barras" id="hi-barras"></div>
      <div class="hi-acc"><button class="btn suave-barra" id="hi-excel">Exportar a Excel…</button><button class="link" id="hi-borrar" style="color:var(--rojo)">Borrar historial…</button></div>`;
    vista.innerHTML = `<div class="hi-tabla"><div id="hi-filas"></div></div>`;
    activarSegs(lado, this.est, () => this.cargar());
    $("#hi-excel").onclick = async () => { const r = await api().historial_exportar(this.est.periodo);
      if (r.error) aviso(r.error, 3500); else if (r.ok) aviso(`✓ Exportado: ${r.nombre}`, 3500); };
    $("#hi-borrar").onclick = async () => {
      const ok = await Dialogo.abrir({ titulo: "¿Borrar todo el historial?", texto: "Se borran todas las impresiones anotadas. El ticket de hoy no cambia.", botones: [["Cancelar", "suave", false], ["Borrar", "rojo", true]] });
      if (ok) { await api().historial_borrar(); this.cargar(); aviso("Historial borrado"); } };
    await this.cargar(); return true;
  },
  async cargar() {
    const r = await api().historial(this.est.periodo), t = r.total, ant = this.ant || { color: 0, bn: 0, trabajos: 0 };
    const n = v => Math.round(v).toLocaleString("es-MX");
    contar($("#hi-color"), ant.color, t.color, n); contar($("#hi-bn"), ant.bn, t.bn, n); contar($("#hi-trab"), ant.trabajos, t.trabajos, n);
    contar($("#hi-total"), ant.color + ant.bn, t.color + t.bn, n); this.ant = t;
    const max = Math.max(1, ...r.por_dia.map(d => d[1]));
    $("#hi-barras").classList.toggle("vacio", !r.por_dia.length);      // 11.0.1: el aviso «sin impresiones» no se sale del recuadro
    $("#hi-barras").innerHTML = r.por_dia.length ? r.por_dia.map(([f, v], k) => `<div class="hi-b" title="${f}: ${v} hojas"><span style="height:${Math.max(3, 100 * v / max)}%;animation-delay:${k * 25}ms"></span><small>${f.slice(8)}</small></div>`).join("")
      : estadoVacio("vacio", "Sin impresiones en este periodo", "Cuando mandes algo a la impresora aparecerá aquí.");
    this.pintarDias(r.filas);
  },
};

/* 11.0: horas para «Según la hora» */
function horaTxt(h) { h = +h; return h === 0 ? "12 am" : h < 12 ? `${h} am` : h === 12 ? "12 pm" : `${h - 12} pm`; }
function horasOpc(sel) { return Array.from({ length: 24 }, (_, h) => `<option value="${h}" ${+sel === h ? "selected" : ""}>${horaTxt(h)}</option>`).join(""); }

/* 11.4: historial por día, con totales y la miniatura de cada trabajo (si el archivo sigue en «Recientes») */
HIST.pintarDias = function (filas) {
  const caja = $("#hi-filas");
  if (!filas.length) { caja.innerHTML = estadoVacio("buscar", "Todavía no hay nada aquí", "Aquí aparece cada impresión: archivo, impresora y cuántas hojas."); return; }
  const DIAS = ["domingo", "lunes", "martes", "miércoles", "jueves", "viernes", "sábado"], MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"];
  const hoy = new Date(), iso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const ayer = new Date(hoy); ayer.setDate(hoy.getDate() - 1);
  const titulo = f => { const [y, m, d] = f.split("-").map(Number), dt = new Date(y, m - 1, d);
    const base = `${DIAS[dt.getDay()]} ${d} de ${MESES[m - 1]}`;
    return f === iso(hoy) ? `Hoy · ${base}` : f === iso(ayer) ? `Ayer · ${base}` : base[0].toUpperCase() + base.slice(1) + (y !== hoy.getFullYear() ? ` de ${y}` : ""); };
  const grupos = []; filas.forEach(f => { const g = grupos[grupos.length - 1]; if (g && g.f === f.fecha) g.l.push(f); else grupos.push({ f: f.fecha, l: [f] }); });
  const rutas = {}; ((typeof DATOS !== "undefined" && DATOS && DATOS.recientes) || []).forEach(r => { if (r.existe && !rutas[r.nombre]) rutas[r.nombre] = r.ruta; });
  const hora12 = h => { if (!h) return ""; const [a, b] = h.split(":").map(Number); return `${a % 12 || 12}:${String(b).padStart(2, "0")} ${a < 12 ? "am" : "pm"}`; };
  caja.innerHTML = grupos.map((g, gi) => {
    const col = g.l.reduce((a, f) => a + f.hojas_color, 0), bn = g.l.reduce((a, f) => a + f.hojas_bn, 0);
    return `<div class="hd-dia" style="animation-delay:${Math.min(gi, 10) * 40}ms"><h4>${titulo(g.f)}<small>${g.l.length} trabajo${g.l.length === 1 ? "" : "s"} · ${col + bn} hojas${col ? ` (${col} a color)` : ""}</small></h4>
      <div class="hd-tiras">${g.l.map(f => { const c = colorImpresora(f.impresora), h = f.hojas_color + f.hojas_bn, ru = rutas[f.archivo];
        return `<div class="hd-tr" title="${esc(f.archivo)} · ${esc(f.forma || "")}"><div class="hd-mini">${ru ? `<img data-ruta="${esc(ru)}" alt="">` : `<span>${esc((f.archivo.split(".").pop() || "").slice(0, 4).toUpperCase())}</span>`}</div>
          <div class="hd-t"><b>${esc(f.archivo)}</b><small>${f.impresora ? `<span class="hd-imp" style="background:${c.color}">${esc(f.impresora)}</span>` : ""}${hora12(f.hora)}</small></div>
          <div class="hd-h"><b>${h}</b>${h === 1 ? "hoja" : "hojas"}${f.hojas_color && f.hojas_bn ? `<em>${f.hojas_color} color</em>` : f.hojas_color ? "<em>color</em>" : ""}</div></div>`; }).join("")}</div></div>`; }).join("");
  const obs = new IntersectionObserver(es => es.forEach(async e => { if (!e.isIntersecting) return; obs.unobserve(e.target);
    const u = await api().miniatura_archivo(e.target.dataset.ruta); if (u) e.target.src = u; else e.target.parentNode.innerHTML = "<span>PDF</span>"; }), { root: caja.closest(".hi-tabla") });
  caja.querySelectorAll("img[data-ruta]").forEach(i => obs.observe(i));
};

const ESTUDIOS = { fotosdoc: FD, credencial: CRED, config: CONF, historial: HIST };

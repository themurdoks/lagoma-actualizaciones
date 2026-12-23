/* Lector PDF La Goma 10 — «cristal líquido» (beta 8).
   Cada panel de vidrio dobla lo que tiene detrás en sus orillas (como una gota o un lente), separa un poquito
   los colores en el borde y tiene un brillo que sigue al mouse. Se hace con un filtro SVG aplicado al fondo
   (backdrop-filter: url(#…)), que funciona en Edge/WebView2. Si no se puede, queda el vidrio esmerilado. */
"use strict";

const Cristal = {
  activo: false,
  mapas: new Map(),            // «ancho×alto×radio» → id del filtro
  SVG_NS: "http://www.w3.org/2000/svg",
  // qué se vuelve cristal líquido (y qué tan fuerte dobla: px)
  // [selector, cuánto dobla (px), cuánto difumina]: las barras casi transparentes, los paneles con texto más esmerilados
  ELEMENTOS: [[".barra", 44, 2.5], [".pastilla", 34, 2], [".panel-imp", 44, 7], [".estudio", 36, 8], [".paleta", 40, 6], [".menu", 30, 5],
              [".dlg", 36, 6], [".ticket", 32, 4], [".beta-tarjeta", 28, 4], [".zona", 24, 3], [".miniaturas", 30, 4], [".accion", 20, 3], [".anotar", 28, 3], [".form-barra", 30, 3], [".an-editor", 24, 3]],

  /* beta 9: se respeta la batería, el ahorro de energía y «efectos de transparencia» de Windows */
  async decidir(quiere) {
    this.quiere = quiere;
    if (!quiere) { this.razon = "apagado en Configuración"; this.iniciar(false); return; }
    if (window.Rendimiento && Rendimiento.ligero) { this.razon = "modo ligero"; this.iniciar(false); return; }
    let e = {};
    try { e = await api().energia(); } catch (x) { e = {}; }
    try { if (navigator.getBattery && !this._bat) { this._bat = await navigator.getBattery();
      this._bat.addEventListener("chargingchange", () => this.decidir(this.quiere)); } } catch (x) { /* sin batería */ }
    const conBateria = e.bateria || (this._bat && !this._bat.charging && this._bat.level < 1);
    this.razon = e.sin_transparencia ? "Windows sin transparencia" : e.ahorro ? "ahorro de energía" : conBateria ? "con batería" : "";
    this.iniciar(!this.razon);
    if (!this._iv) this._iv = setInterval(() => { if (!document.hidden) this.decidir(this.quiere); }, 60000);
  },
  pausa(ms) {
    if (!this.activo) return;
    document.documentElement.classList.add("moviendo");
    clearTimeout(this._tpausa); this._tpausa = setTimeout(() => document.documentElement.classList.remove("moviendo"), ms);
  },
  soportado() {
    try { return CSS.supports("backdrop-filter", "url(#a)") || CSS.supports("-webkit-backdrop-filter", "url(#a)"); }
    catch (e) { return false; }
  },
  iniciar(encender) {
    if (!encender || !this.soportado()) { this.apagar(); return; }
    if (this.activo) { this.revisarTodo(); return; }
    this.activo = true;
    document.documentElement.classList.add("cristal");
    if (!this.defs) {
      const s = document.createElementNS(this.SVG_NS, "svg");
      s.setAttribute("width", "0"); s.setAttribute("height", "0"); s.style.position = "absolute";
      s.innerHTML = "<defs></defs>"; document.body.appendChild(s); this.defs = s.firstChild;
    }
    this.obs = new ResizeObserver(es => es.forEach(e => this.aplicar(e.target)));
    this.revisarTodo();
    // elementos que aparecen después (paneles, diálogos, tarjetas)
    this.mut = new MutationObserver(() => { clearTimeout(this._tm); this._tm = setTimeout(() => this.revisarTodo(), 60); });
    this.mut.observe(document.body, { childList: true, subtree: true });
    document.addEventListener("pointermove", this._brillo = e => this.brillo(e), { passive: true });
  },
  apagar() {
    this.activo = false;
    document.documentElement.classList.remove("cristal");
    if (this.obs) this.obs.disconnect(); if (this.mut) this.mut.disconnect();
    if (this._brillo) document.removeEventListener("pointermove", this._brillo);
    document.querySelectorAll("[data-cristal]").forEach(el => { el.style.backdropFilter = ""; el.removeAttribute("data-cristal"); });
  },
  revisarTodo() {
    if (!this.activo) return;
    for (const [sel, fuerza, blur] of this.ELEMENTOS)
      document.querySelectorAll(sel).forEach(el => { if (!el.dataset.cristal) { el.dataset.cristal = fuerza; el.dataset.difumina = blur;
        this.obs.observe(el); this.aplicar(el); } });
  },
  aplicar(el) {
    if (!this.activo) return;
    const w = Math.round(el.offsetWidth), h = Math.round(el.offsetHeight);
    if (w < 8 || h < 8) return;
    const r = Math.min(parseFloat(getComputedStyle(el).borderTopLeftRadius) || 0, h / 2, w / 2);
    const fuerza = +el.dataset.cristal, blur = +el.dataset.difumina || 5, grande = w * h > 500000;
    const clave = `${w}x${h}x${Math.round(r)}x${fuerza}x${blur}x${Tema.actual}`;
    let id = this.mapas.get(clave);
    if (!id) {
      id = "cl" + this.mapas.size;
      this.crearFiltro(id, w, h, r, fuerza, grande, blur);
      this.mapas.set(clave, id);
      if (this.mapas.size > 120) this.limpiar();
    }
    el.style.backdropFilter = `url(#${id})`;
  },
  limpiar() {      // demasiados tamaños distintos (ventana que se estira): se empieza de nuevo
    this.mapas.clear(); this.defs.innerHTML = "";
    document.querySelectorAll("[data-cristal]").forEach(el => this.aplicar(el));
  },
  /* el «mapa» dice, en cada punto, hacia dónde se dobla la luz: nada en el centro, mucho en la orilla */
  mapa(w, h, r) {
    const f = Math.max(1, Math.ceil(Math.max(w, h) / 700));        // se calcula a menor tamaño y se estira
    const W = Math.ceil(w / f), H = Math.ceil(h / f), R = r / f, banda = Math.max(6, Math.min(30, Math.min(W, H) / 3) );
    const c = document.createElement("canvas"); c.width = W; c.height = H;
    const g = c.getContext("2d"), im = g.createImageData(W, H), d = im.data;
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      // distancia a la orilla del rectángulo redondeado y la dirección hacia afuera
      const px = x + .5 - W / 2, py = y + .5 - H / 2, qx = Math.abs(px) - (W / 2 - R), qy = Math.abs(py) - (H / 2 - R);
      let dist, nx, ny;
      if (qx > 0 && qy > 0) { const l = Math.hypot(qx, qy); dist = R - l; nx = qx / (l || 1); ny = qy / (l || 1); }
      else if (qx > qy) { dist = -qx + R; nx = 1; ny = 0; } else { dist = -qy + R; nx = 0; ny = 1; }
      nx *= Math.sign(px) || 1; ny *= Math.sign(py) || 1;
      const t = Math.max(0, 1 - dist / banda), m = t * t * (3 - 2 * t);       // suave hacia el centro
      const i = (y * W + x) * 4;
      // se toma la luz de más adentro: el fondo se «estira» hacia la orilla como en una gota (y nunca se lee fuera)
      d[i] = 128 - nx * m * 127; d[i + 1] = 128 - ny * m * 127; d[i + 2] = 128; d[i + 3] = 255;
    }
    g.putImageData(im, 0, 0);
    return c.toDataURL();
  },
  crearFiltro(id, w, h, r, fuerza, grande, blur) {
    const oscuro = Tema.actual === "oscuro", sat = oscuro ? 1.45 : 1.7;
    const disp = (canal, esc, res) => `<feDisplacementMap in="base" in2="mapa" scale="${esc}" xChannelSelector="R" yChannelSelector="G" result="d${canal}"/>
      <feColorMatrix in="d${canal}" type="matrix" values="${canal === "r" ? "1 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 1 0" : canal === "g" ? "0 0 0 0 0  0 1 0 0 0  0 0 0 0 0  0 0 0 1 0" : "0 0 0 0 0  0 0 0 0 0  0 0 1 0 0  0 0 0 1 0"}" result="${res}"/>`;
    const f = document.createElementNS(this.SVG_NS, "filter");
    f.setAttribute("id", id); f.setAttribute("x", "0"); f.setAttribute("y", "0"); f.setAttribute("width", w); f.setAttribute("height", h);
    f.setAttribute("filterUnits", "userSpaceOnUse"); f.setAttribute("color-interpolation-filters", "sRGB");
    f.innerHTML = `<feImage href="${this.mapa(w, h, r)}" x="0" y="0" width="${w}" height="${h}" preserveAspectRatio="none" result="mapa"/>
      <feGaussianBlur in="SourceGraphic" stdDeviation="${blur}" result="borroso"/>
      <feColorMatrix in="borroso" type="saturate" values="${sat}" result="base"/>
      ${grande ? `<feDisplacementMap in="base" in2="mapa" scale="${fuerza}" xChannelSelector="R" yChannelSelector="G"/>`
        : `${disp("r", fuerza, "cr")}${disp("g", fuerza * 0.93, "cg")}${disp("b", fuerza * 0.86, "cb")}
           <feBlend in="cr" in2="cg" mode="screen" result="rg"/><feBlend in="rg" in2="cb" mode="screen"/>`}`;
    this.defs.appendChild(f);
  },
  /* brillo que sigue al mouse dentro de cada cristal */
  brillo(e) {
    const el = e.target.closest && e.target.closest("[data-cristal]");
    if (this._ultimo && this._ultimo !== el) this._ultimo.classList.remove("con-brillo");
    this._ultimo = el; if (!el) return;
    const r = el.getBoundingClientRect();
    el.style.setProperty("--bx", `${e.clientX - r.left}px`); el.style.setProperty("--by", `${e.clientY - r.top}px`);
    el.classList.add("con-brillo");
  },
  // al cambiar de tema se rehacen (cambia la saturación)
  rehacer() { if (!this.activo) return; this.mapas.clear(); this.defs.innerHTML = "";
    document.querySelectorAll("[data-cristal]").forEach(el => this.aplicar(el)); },
};
window.Cristal = Cristal;

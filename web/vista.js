/* Lector PDF La Goma 10 — beta 11: diseño.
   Íconos propios (en lugar de emojis), ilustraciones de La Goma para pantallas vacías y errores,
   fila de impresión en vivo con «Reimprimir lo último», transiciones al abrir/cerrar/cambiar de pestaña,
   tamaño de letra, alto contraste, foco visible, nombres para lector de pantalla, modo compacto
   y «Qué hay de nuevo en la 10». */
"use strict";

/* ------------------------------------------------------------------ íconos de línea */
const LINEAS = {
  apariencia: '<path d="M12 3a9 9 0 1 0 0 18c1.2 0 1.8-.8 1.8-1.7 0-1.3-1.1-1.6-1.1-2.7 0-1 .8-1.6 1.8-1.6H17a4 4 0 0 0 4-4C21 6.6 17 3 12 3z"/><circle cx="7.5" cy="11" r="1.2"/><circle cx="10.5" cy="7.2" r="1.2"/><circle cx="15" cy="7.5" r="1.2"/>',
  candado: '<rect x="5" y="10.5" width="14" height="10" rx="2.5"/><path d="M8 10.5V8a4 4 0 0 1 8 0v2.5"/><path d="M12 14.5v2.2"/>',
  candado_abierto: '<rect x="5" y="10.5" width="14" height="10" rx="2.5"/><path d="M8 10.5V8a4 4 0 0 1 7.6-1.7"/><path d="M12 14.5v2.2"/>',
  impresora: '<path d="M7 9V4h10v5"/><rect x="3.5" y="9" width="17" height="8" rx="2.5"/><path d="M7 14h10v6H7z"/><path d="M17 12h.01"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5.5"/><path d="M12 7.6h.01"/>',
  pluma: '<path d="M20 4C11 4 6 9 5 19"/><path d="M20 4c0 7-4 11-11 12"/><path d="M9.5 12.5L13 9"/>',
  estrella: '<path d="M12 3.8l2.5 5.1 5.6.8-4 4 1 5.6-5.1-2.7-5 2.7.9-5.6-4-4 5.6-.8z"/>',
  prensa: '<path d="M4 4h16"/><path d="M4 20h16"/><path d="M12 7v4"/><path d="M9.5 9L12 11.5 14.5 9"/><path d="M12 17v-4"/><path d="M9.5 15L12 12.5 14.5 15"/>',
  tijera: '<circle cx="6.5" cy="7" r="2.6"/><circle cx="6.5" cy="17" r="2.6"/><path d="M8.6 8.6L20 18"/><path d="M8.6 15.4L20 6"/>',
  cuadro: '<rect x="5" y="5" width="14" height="14" rx="2.5"/>',
  lapiz: '<path d="M4 20l1-4.5L15.5 5a2.1 2.1 0 0 1 3 3L8 18.5z"/><path d="M13.5 7l3 3"/>',
  basura: '<path d="M4.5 7h15"/><path d="M9.5 7V4.5h5V7"/><path d="M6.5 7l1 13h9l1-13"/><path d="M10.5 11v5.5M13.5 11v5.5"/>',
  girar_izq: '<path d="M4 4v5h5"/><path d="M5.2 13.5A7.5 7.5 0 1 0 6.8 7L4 9"/>',
  girar_der: '<path d="M20 4v5h-5"/><path d="M18.8 13.5A7.5 7.5 0 1 1 17.2 7L20 9"/>',
  chispa: '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/><path d="M19 16l.7 2 2 .7-2 .7-.7 2-.7-2-2-.7 2-.7z"/>',
  check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
  letra: '<path d="M4 19l5-14 5 14"/><path d="M5.8 14h6.4"/><path d="M15 19l3-8 3 8"/><path d="M16 16.5h4"/>',
  contraste: '<circle cx="12" cy="12" r="9"/><path d="M12 3v18a9 9 0 0 0 0-18z" fill="currentColor"/>',
  compacto: '<path d="M4 6h16M4 10h16M4 14h16M4 18h16"/>',
  teclado: '<rect x="2.5" y="6" width="19" height="12" rx="2"/><path d="M6 10h.01M9 10h.01M12 10h.01M15 10h.01M18 10h.01M7.5 14h9"/>',
};
function icono(n, tam = 18) {
  return `<svg class="ic" viewBox="0 0 24 24" width="${tam}" height="${tam}" aria-hidden="true">${LINEAS[n] || ""}</svg>`;
}
window.icono = icono;

/* ------------------------------------------------------------------ ilustraciones de La Goma */
function ilustracion(tipo = "vacio", tam = 150) {
  const ojos = {
    vacio: '<path d="M46 62q5 4 10 0M74 62q5 4 10 0"/>',
    buscar: '<circle cx="51" cy="60" r="3.6" fill="#1E2A4A" stroke="none"/><circle cx="81" cy="58" r="3.6" fill="#1E2A4A" stroke="none"/>',
    error: '<path d="M46 56l9 5M85 56l-9 5"/><circle cx="51" cy="64" r="3" fill="#1E2A4A" stroke="none"/><circle cx="80" cy="64" r="3" fill="#1E2A4A" stroke="none"/>',
    listo: '<path d="M46 62q5-5 10 0M74 62q5-5 10 0"/>',
  }[tipo];
  const boca = { vacio: '<path d="M60 74q5 2 10 0"/>', buscar: '<path d="M60 75h10"/>', error: '<path d="M58 78q3-4 7 0t7 0"/>', listo: '<path d="M57 72q8 9 16 0"/>' }[tipo];
  const extra = {
    vacio: '<g class="il-z" fill="#6D4AE0" stroke="none" font-family="Archivo" font-weight="800"><text x="112" y="34" font-size="16">z</text><text x="124" y="20" font-size="12">z</text></g>',
    buscar: '<g class="il-lupa"><circle cx="118" cy="86" r="13" fill="rgba(255,255,255,.6)"/><path d="M128 96l10 10" stroke-width="5"/></g>',
    error: '<rect x="96" y="40" width="22" height="9" rx="3" transform="rotate(-30 107 44)" fill="#FFE3B3" stroke="#E0A85A" stroke-width="1.5"/>',
    listo: '<g class="il-chispas" fill="#FFC94A" stroke="none"><path d="M120 22l3 8 8 3-8 3-3 8-3-8-8-3 8-3z"/><path d="M22 30l2 5 5 2-5 2-2 5-2-5-5-2 5-2z"/></g>',
  }[tipo];
  return `<svg class="ilus ilus-${tipo}" viewBox="0 0 150 130" width="${tam}" height="${tam * 130 / 150}" aria-hidden="true">
    <ellipse class="il-sombra" cx="70" cy="118" rx="44" ry="6" fill="rgba(40,30,90,.12)"/>
    <g class="il-cuerpo" transform="rotate(-8 70 70)">
      <rect x="22" y="38" width="96" height="62" rx="16" fill="#4A78E8"/>
      <path d="M38 38h28v62H38a16 16 0 0 1-16-16V54a16 16 0 0 1 16-16z" fill="#E8505B"/>
      <rect x="62" y="38" width="10" height="62" fill="#fff" opacity=".9"/>
      <rect x="30" y="44" width="80" height="6" rx="3" fill="#fff" opacity=".25"/>
      <g fill="none" stroke="#1E2A4A" stroke-width="3" stroke-linecap="round">${ojos}${boca}</g>
      <circle cx="44" cy="74" r="5" fill="#FF9FB0" opacity=".7"/><circle cx="90" cy="72" r="5" fill="#FF9FB0" opacity=".55"/>
    </g>
    <g fill="none" stroke="#1E2A4A" stroke-width="3" stroke-linecap="round">${extra}</g></svg>`;
}
window.ilustracion = ilustracion;
function estadoVacio(tipo, titulo, texto, boton) {
  return `<div class="estado-vacio">${ilustracion(tipo)}<b>${titulo}</b>${texto ? `<span>${texto}</span>` : ""}${boton || ""}</div>`;
}
window.estadoVacio = estadoVacio;

/* ------------------------------------------------------------------ fila de impresión en vivo */
const Fila = {
  trabajos: [], actual: null,
  armar() {
    if ($("#fila")) return;
    const b = document.createElement("button"); b.id = "fila"; b.className = "fila"; b.hidden = true;
    b.setAttribute("aria-label", "Fila de impresión"); b.title = "Fila de impresión";
    b.innerHTML = `<span class="fila-anillo"><svg class="fa-aro" viewBox="0 0 36 36"><circle cx="18" cy="18" r="15" class="fa-fondo"/><circle cx="18" cy="18" r="15" class="fa-va" id="fila-va"/></svg>${icono("impresora", 18)}<i class="fila-punto"></i></span><span class="fila-txt" id="fila-txt"></span>`;
    $("#btn-guardar").before(b);
    b.onclick = e => { e.stopPropagation(); const t = this.trabajos[0]; this.menu(); if (t && t.estado === "error") { t.visto = true; this.fin_ = Date.now(); this.calmar(); this.pintar(); } };
    document.addEventListener("click", e => { const m = $("#fila-menu"); if (m && !m.contains(e.target)) m.remove(); });
  },
  empezar(nombre, hojas) {
    this.actual = { nombre, hojas, k: 0, tot: 0, estado: "mandando", hora: new Date().toTimeString().slice(0, 5) };
    this.trabajos.unshift(this.actual); this.trabajos = this.trabajos.slice(0, 8); this.pintar(true);
  },
  avance(k, tot) { if (!this.actual) this.empezar("Impresión", tot); Object.assign(this.actual, { k, tot, estado: "mandando" }); this.pintar(); },
  voltear() { if (this.actual) this.actual.estado = "voltear"; this.pintar(); if (this.reimpresion) this.menu(true); },
  fin(ok, dato) {
    const t = this.actual; if (!t) return;
    t.estado = ok ? "listo" : "error"; t.error = ok ? "" : dato; if (ok) t.k = t.tot;
    this.fin_ = Date.now(); this.pintar(); this.actual = null; this.calmar();
    if (this.reimpresion) { aviso(ok ? `✓ Se volvió a mandar: ${t.nombre}` : `No se pudo imprimir: ${dato}`, 4000); this.reimpresion = false; }
  },
  /* 11.6.1: al terminar queda solo la impresora con su puntito, y a los 5 minutos se esconde
     (un error o «voltea las hojas» se queda a la vista hasta que lo revisas) */
  SECO: 5000, ESCONDE: 300000,
  calmar() { clearTimeout(this._t); clearTimeout(this._t2);
    this._t = setTimeout(() => this.pintar(), this.SECO + 50); this._t2 = setTimeout(() => this.pintar(), this.ESCONDE + 50); },
  pintar(nuevo) {
    const b = $("#fila"); if (!b) return;
    const t = this.trabajos[0], va = $("#fila-va"), largo = 2 * Math.PI * 15.5, pasado = Date.now() - (this.fin_ || 0);
    const acabo = !!t && (t.estado === "listo" || (t.estado === "error" && t.visto));
    b.hidden = !t || (acabo && pasado > this.ESCONDE && !$("#fila-menu"));
    let txt = "", frac = 0;
    if (t && t.estado === "mandando") { frac = t.tot ? Math.max(.04, t.k / t.tot) : .06; txt = t.tot ? `${t.k} de ${t.tot}` : "Preparando…"; }
    else if (t && t.estado === "voltear") txt = "Voltea las hojas";
    else if (t && t.estado === "error") txt = "No se imprimió";
    else if (t) txt = "Listo";
    va.style.strokeDasharray = `${largo}`; va.style.strokeDashoffset = `${largo * (1 - frac)}`;
    b.dataset.estado = t ? t.estado : "";
    const corto = acabo && (t.estado === "error" || pasado > this.SECO);
    b.classList.toggle("corto", corto);
    $("#fila-txt").textContent = corto ? "" : txt;
    const largoTxt = !t ? "" : t.estado === "mandando" ? `Imprimiendo ${t.nombre}: ${txt}` : t.estado === "listo" ? `Se imprimió ${t.nombre}` : `${txt}: ${t.nombre}`;
    b.title = largoTxt; b.setAttribute("aria-label", `Fila de impresión. ${largoTxt}`);
    if (nuevo) { b.classList.remove("entra"); void b.offsetWidth; b.classList.add("entra"); }
    if ($("#fila-menu")) this.menu(true);
  },
  async reimprimir() {
    if (this.actual) { aviso("Espera a que termine lo que se está imprimiendo", 3000); return; }
    const r = await api().reimprimir(); if (r.error) { aviso(r.error, 3500); return; }
    this.reimpresion = true; this.empezar(r.nombre, r.hojas);
    if (r.varios) { FilaVarios.tot = r.varios; FilaVarios.hechos = 0; this.avance(0, r.varios); }
    aviso(`Mandando otra vez: ${r.nombre}`);
  },
  async menu(refrescar) {
    let m = $("#fila-menu");
    if (m && !refrescar) { m.remove(); return; }
    const u = await api().ultima_impresion();
    if (!m) { m = document.createElement("div"); m.id = "fila-menu"; m.className = "menu vidrio fila-menu"; document.body.appendChild(m);
      const r = $("#fila").getBoundingClientRect(); m.style.left = `${Math.max(12, Math.min(innerWidth - m.offsetWidth - 16, r.left + r.width / 2 - 170))}px`; m.style.top = `${r.bottom + 8}px`;
      m.onclick = e => e.stopPropagation(); }
    const est = { mandando: "Mandando…", voltear: "Esperando que voltees las hojas", listo: "Listo", error: "No se pudo" };
    m.innerHTML = `<div class="fm-tit">${icono("impresora", 16)} Fila de impresión</div>
      ${this.trabajos.map(t => `<div class="fm-t ${t.estado}"><div class="fm-n"><b>${esc(t.nombre)}</b><small>${t.hora} · ${est[t.estado]}${t.error ? ": " + esc(t.error) : ""}</small></div>
        <div class="fm-barra"><i style="width:${t.tot ? 100 * t.k / t.tot : t.estado === "listo" ? 100 : 6}%"></i></div></div>`).join("") || '<div class="vacio">Nada en la fila.</div>'}
      ${this.trabajos[0] && this.trabajos[0].estado === "voltear" && this.reimpresion ? '<button class="btn rojo fm-btn" id="fm-rev">Imprimir los reversos</button>' : ""}
      <button class="btn suave-barra fm-btn" id="fm-reimp" ${u && !this.actual ? "" : "disabled"}><span class="fm-l">${icono("girar_der", 16)} Reimprimir lo último</span>${u ? `<small>${esc(u.nombre)}${u.hojas ? ` · ${u.hojas} hoja${u.hojas === 1 ? "" : "s"}` : ""}</small>` : ""}</button>`;
    const re = $("#fm-reimp");
    if (re) re.onclick = () => this.reimprimir();
    const rv = $("#fm-rev");
    if (rv) rv.onclick = async () => { const r = await api().reimprimir_reversos(); if (r.error) { aviso(r.error); return; }
      this.actual = this.trabajos[0]; this.actual.estado = "mandando"; this.actual.k = 0; this.pintar(); };
  },
};
window.Fila = Fila;

/* lo que imprime el panel también pasa por la fila */
(() => {
  const imp = Impresion.imprimir, rev = Impresion.reversos, av = Impresion.avance, vo = Impresion.voltear, fi = Impresion.fin;
  Impresion.imprimir = async function () {
    const antes = this.enviando; await imp.call(this);
    if (this.enviando && !antes) Fila.empezar(this.doc.nombre, this.listo ? this.listo.hojas : 0);
  };
  Impresion.reversos = async function () { await rev.call(this); if (this.enviando) { const t = Fila.trabajos[0]; if (t) { Fila.actual = t; t.estado = "mandando"; t.k = 0; Fila.pintar(); } } };
  Impresion.avance = function (k, t) { av.call(this, k, t); Fila.avance(k, t); };
  Impresion.voltear = function (n) { vo.call(this, n); Fila.voltear(n); };
  Impresion.fin = function (ok, d) { fi.call(this, ok, d); Fila.fin(ok, d); };
})();

/* b11.2: «Imprimir varios» también pasa por la fila (y se puede reimprimir) */
const FilaVarios = {
  tot: 0, hechos: 0,
  estado(k, e) { if (e === "ok" || e === "error") { this.hechos++; Fila.avance(this.hechos, this.tot); } },
  avance() {},
  fin(hechos, errores) { Fila.fin(hechos > 0, hechos ? (errores ? `${errores} con problema` : "") : "No se pudo imprimir ningún archivo"); },
};
window.FilaVarios = FilaVarios;
(() => {
  const hacer = HERRAMIENTAS.varios.hacer, es = Varios.estado, fi = Varios.fin;
  HERRAMIENTAS.varios.hacer = function (doc) {
    const n = HERRAMIENTAS.varios.lista.length; FilaVarios.tot = n; FilaVarios.hechos = 0;
    Fila.empezar(`${n} archivo${n === 1 ? "" : "s"} (Imprimir varios)`, 0); Fila.avance(0, n);
    return hacer.call(this, doc);
  };
  Varios.estado = function (k, e, nota) { es.call(this, k, e, nota); FilaVarios.estado(k, e); };
  Varios.fin = function (h, er) { fi.call(this, h, er); FilaVarios.fin(h, er); };
})();

/* ------------------------------------------------------------------ accesibilidad y vista */
const Vista = {
  o: { letra: "normal", contraste: false, compacto: false },
  aplicar(o) {
    Object.assign(this.o, o); const r = document.documentElement;
    r.dataset.letra = this.o.letra; r.style.setProperty("--zl", { normal: 1, grande: 1.15, muy_grande: 1.3 }[this.o.letra] || 1);
    r.toggleAttribute("data-contraste", !!this.o.contraste);
    r.toggleAttribute("data-compacto", !!this.o.compacto);
    if (this.o.contraste && Cristal.activo) Cristal.iniciar(false);
    if (ACTIVO) setTimeout(() => Visor.medir(), 50);
  },
  /* nombres para el lector de pantalla: botones de solo ícono toman su «title» */
  nombrar(raiz = document) {
    raiz.querySelectorAll("button:not([aria-label]), [role=button]:not([aria-label])").forEach(b => {
      const t = (b.textContent || "").trim();
      if ((!t || t.length <= 2) && b.title) b.setAttribute("aria-label", b.title.replace(/\s*\(.*\)$/, ""));
    });
  },
};
window.Vista = Vista;
new MutationObserver(m => { if (m.some(x => x.addedNodes.length)) { clearTimeout(Vista._n); Vista._n = setTimeout(() => Vista.nombrar(), 120); } })
  .observe(document.body, { childList: true, subtree: true });
/* el teclado se nota (anillo de foco) y el mouse no */
document.addEventListener("keydown", e => { if (e.key === "Tab") document.documentElement.classList.add("con-teclado"); }, true);
document.addEventListener("pointerdown", () => document.documentElement.classList.remove("con-teclado"), true);
/* el cristal líquido no va con alto contraste */
(() => { const dec = Cristal.decidir.bind(Cristal);
  Cristal.decidir = async function (q) { if (Vista.o.contraste) { this.quiere = q; this.razon = "alto contraste"; this.iniciar(false); return; } return dec(q); }; })();

/* Configuración: nueva sección «Vista y accesibilidad» */
(() => {
  const armar = CONF.armar, pintar = CONF.pintar, poner = CONF.poner;
  CONF.armar = async function (lado, vista) {
    const ok = await armar.call(this, lado, vista);
    const b = document.createElement("button"); b.className = "cf-sec" + (this.sec === "vista" ? " sel" : ""); b.dataset.s = "vista";
    b.innerHTML = `<span class="cf-ic">${icono("letra", 20)}</span><span><b>Vista y accesibilidad</b><small>Letra, contraste y modo compacto</small></span>`;
    lado.children[0].after(b);
    lado.querySelectorAll(".cf-sec").forEach(x => x.onclick = () => { lado.querySelectorAll(".cf-sec").forEach(y => y.classList.toggle("sel", y === x)); this.sec = x.dataset.s; this.pintar(); });
    return ok;
  };
  CONF.pintar = function () {
    if (this.sec !== "vista") return pintar.call(this);
    const c = this.c, cont = $("#cf-cont");
    cont.classList.remove("entra");
    cont.innerHTML = `<h3 class="tit">Vista y accesibilidad</h3>
      ${this.fila("Tamaño de la letra", "Agranda botones, paneles y textos (las hojas del PDF se acercan con Ctrl +)",
        `<div class="seg" data-campo="web_letra">${[["normal", "Normal"], ["grande", "Grande"], ["muy_grande", "Muy grande"]].map(([v, t]) => `<button data-v="${v}">${t}</button>`).join("")}</div>`)}
      ${this.fila("Alto contraste", "Colores fuertes, orillas marcadas y sin transparencias", this.sw("web_contraste"))}
      ${this.fila("Modo compacto", "Barra, miniaturas y paneles más chicos para pantallas pequeñas", this.sw("web_compacto"))}
      ${this.fila("Tamaño de la página al abrir", "Cómo se ve un documento recién abierto (después se cambia con el botón de ajustar)",
        `<select class="pi-sel" data-k="zoom_inicial">${[["ancho", "Ajustar al ancho"], ["pagina", "Página completa"]].map(([v, t]) => `<option value="${v}" ${(c.zoom_inicial || "ancho") === v ? "selected" : ""}>${t}</option>`).join("")}</select>`)}
      ${this.fila("Mostrar las miniaturas", "La columna de páginas a la izquierda del documento", this.sw("mostrar_miniaturas"))}
      ${this.fila("Abrir la ventana maximizada", "Ocupa toda la pantalla al abrir (con la barra de tareas de Windows). F11 pone pantalla completa", this.sw("abrir_maximizado"))}
      <h3 class="tit" style="margin-top:26px">Rendimiento</h3>
      ${this.fila("Modo de dibujo", `Ligero quita vidrio, desenfoques y animaciones: mucho más rápido en una PC sin tarjeta de video moderna.<br><small>Este equipo: ${esc(Rendimiento.gpu)}${Rendimiento.auto ? ` · en Automático se usa Ligero (${esc(Rendimiento.razon)})` : " · en Automático se usa Completo"}</small>${Rendimiento.soft ? `<br><small class="cf-alerta">⚠ Edge está dibujando sin la tarjeta de video: el modo Completo va a ir lento aquí. Revisa que el monitor esté conectado a la tarjeta de video (no a la tarjeta madre) y que su controlador esté instalado.</small>` : ""}`,
        `<div class="seg" data-campo="web_rendimiento">${[["auto", "Automático"], ["ligero", "Ligero"], ["completo", "Completo"]].map(([v, t]) => `<button data-v="${v}">${t}</button>`).join("")}</div>`)}
      ${this.fila("Forzar la tarjeta de video (experimental)", "Para tarjetas viejas que Edge no quiere usar. Puede hacer todo más fluido, o verse mal con controladores antiguos: se prueba 20 segundos y, si no confirmas, regresa solo a como estaba.",
        `<label class="sw"><input type="checkbox" id="cf-gpu" ${c.web_forzar_gpu === true || c.web_forzar_gpu === "prueba" ? "checked" : ""}><span class="sw-p"></span></label>`)}
      ${this.fila("Usar la tarjeta de video dedicada", `Le pide a Windows y a Edge que dibujen con la de alto rendimiento (se aplica al volver a abrir).<br><small id="cf-tarjetas">Tarjetas: buscando…</small>`, this.sw("web_gpu_alta"))}
      ${this.fila("Novedades", "Lo más nuevo del programa, en cuatro tarjetas", '<button class="btn suave-barra" id="cf-nov">Ver</button>')}
      <p class="cf-txt">Con el teclado: Tab recorre los botones (se marca con un anillo morado), Ctrl+K busca cualquier función y Esc cierra lo que esté abierto.</p>`;
    void cont.offsetWidth; cont.classList.add("entra");
    cont.querySelectorAll("input[data-k]").forEach(i => i.onchange = () => this.poner(i.dataset.k, i.checked));
    cont.querySelectorAll("select[data-k]").forEach(i => i.onchange = () => this.poner(i.dataset.k, i.value));
    const g = cont.querySelector("#cf-gpu");                // 11.0.8
    if (g) g.onchange = async () => {
      const si = g.checked;
      const ok = await Dialogo.abrir(si ? { titulo: "Probar con la tarjeta de video forzada",
          texto: "El programa se va a cerrar y abrir otra vez usando la tarjeta de video aunque Edge no confíe en ella.<br><br>Al abrir te preguntará si se ve bien. <b>Si la ventana sale negra o rara, no hagas nada:</b> a los 20 segundos regresa sola a como estaba.",
          botones: [["Cancelar", "suave", false], ["Probar ahora", "rojo", true]] }
        : { titulo: "Dejar de forzar la tarjeta", texto: "El programa se va a cerrar y abrir otra vez como antes (dibujo con el procesador).",
          botones: [["Cancelar", "suave", false], ["Volver a abrir", "rojo", true]] });
      if (!ok) { g.checked = !si; return; }
      const r = si ? await api().gpu_probar() : await api().gpu_revertir(true);
      if (r && r.error) { aviso(r.error, 4500); g.checked = !si; }
    };
    activarSegs(cont, { web_letra: c.web_letra || "normal", web_rendimiento: c.web_rendimiento || "auto" }, () => {});
    cont.querySelectorAll('.seg[data-campo="web_rendimiento"] button').forEach(b => b.addEventListener("click", () => this.poner("web_rendimiento", b.dataset.v)));
    cont.querySelectorAll('.seg[data-campo="web_letra"] button').forEach(b => b.addEventListener("click", () => this.poner("web_letra", b.dataset.v)));
    api().video().then(v => { const e = $("#cf-tarjetas"); if (!e) return;
      e.textContent = v.tarjetas.length ? `Tarjetas: ${v.tarjetas.join(" · ")}${v.dedicada ? (DEDICADA.test(Rendimiento.gpu) ? " · ✓ dibujando con la dedicada" : " · ⚠ dibujando con otra (revisa a qué salida está conectado el monitor)") : ""}` : "Tarjetas: no se pudieron leer"; }).catch(() => {});
    $("#cf-nov").onclick = () => { Estudio.cerrar(); setTimeout(() => Novedades.abrir(), 300); };
  };
  CONF.poner = async function (k, v) {
    await poner.call(this, k, v);
    if (k === "web_letra") Vista.aplicar({ letra: v });
    if (k === "web_contraste") { Vista.aplicar({ contraste: v }); if (!v) Cristal.decidir(this.c.web_cristal !== false); }
    if (k === "web_compacto") Vista.aplicar({ compacto: v });
    if (k === "zoom_inicial" && DATOS) DATOS.zoom_inicial = v;
    if (k === "mostrar_miniaturas") { document.body.classList.toggle("sin-minis", !v); if (DATOS) DATOS.miniaturas = !!v; if (ACTIVO) Visor.medir(); }
    if (k === "web_rendimiento") { Rendimiento.poner(v); Cristal.decidir(this.c.web_cristal !== false);
      if (!Rendimiento.ligero && DATOS && DATOS.temporada) Temporada.iniciar(DATOS.temporada); }
  };
})();

/* ------------------------------------------------------------------ transiciones */
const Transicion = {
  quieta() { return (window.Rendimiento && Rendimiento.ligero) || document.body.classList.contains("sin-anim") || matchMedia("(prefers-reduced-motion: reduce)").matches; },
  volar(src, de, a, { radio = 12, dur = 460, alFinal } = {}) {
    const c = document.createElement("div"); c.className = "vuelo";
    c.innerHTML = src ? `<img src="${src}" alt="">` : "";
    Object.assign(c.style, { left: `${de.left}px`, top: `${de.top}px`, width: `${de.width}px`, height: `${de.height}px`, borderRadius: `${radio}px` });
    document.body.appendChild(c);
    const dx = a.left - de.left, dy = a.top - de.top, sx = a.width / de.width, sy = a.height / de.height;
    const an = c.animate([{ transform: "none", opacity: 1 }, { transform: `translate(${dx}px,${dy}px) scale(${sx},${sy})`, opacity: 1 }],
      { duration: dur, easing: "cubic-bezier(.2,.9,.25,1)", fill: "forwards" });
    an.onfinish = () => { c.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 160, fill: "forwards" }).onfinish = () => c.remove(); alFinal && alFinal(); };
  },
};
(() => {
  // de qué reciente salió el clic
  document.addEventListener("click", e => { const r = e.target.closest(".reciente:not(.no)");
    if (r) { const h = r.querySelector(".hoja"), img = h.querySelector("img"); Transicion.origen = { rect: h.getBoundingClientRect(), src: img && img.src, t: Date.now() }; } }, true);
  const mostrarViejo = mostrar;
  mostrar = function (doc) {
    const antes = ACTIVO, quieta = Transicion.quieta();
    // cerrar → regresar la hoja a su lugar en Recientes
    let vuelta = null;
    if (antes && !doc && !quieta) {
      const p = document.querySelector(`.pag-hoja[data-n="${antes.pag || 0}"]`);
      if (p) { const img = p.querySelector("img"); vuelta = { rect: p.getBoundingClientRect(), src: img && img.getAttribute("src") ? img.src : "", ruta: antes.ruta }; }
    }
    const desde = Transicion.origen && Date.now() - Transicion.origen.t < 15000 ? Transicion.origen : null; Transicion.origen = null;
    const ia = DOCS.indexOf(antes), ib = DOCS.indexOf(doc);
    mostrarViejo(doc);
    if (quieta) return;
    if (doc && desde && !antes) {                                   // reciente → visor
      const hojas = $("#hojas"); hojas.style.opacity = "0";
      requestAnimationFrame(() => requestAnimationFrame(() => {
        const p = document.querySelector(".pag-hoja"); if (!p) { hojas.style.opacity = ""; return; }
        const r = p.getBoundingClientRect(), dest = { left: r.left, top: r.top, width: r.width, height: Math.min(r.height, innerHeight - r.top) };
        Transicion.volar(desde.src, desde.rect, { left: r.left, top: r.top, width: r.width, height: r.width * desde.rect.height / desde.rect.width }, {
          alFinal: () => { hojas.style.opacity = ""; hojas.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 200 }); } });
        void dest;
      }));
    } else if (doc && antes && doc !== antes) {                     // cambio de pestaña: se desliza hacia su lado
      const dir = ib > ia ? 1 : -1;
      $("#hojas").animate([{ transform: `translateX(${40 * dir}px)`, opacity: 0 }, { transform: "none", opacity: 1 }], { duration: 320, easing: "cubic-bezier(.2,.9,.25,1)" });
      $("#miniaturas").animate([{ opacity: .3 }, { opacity: 1 }], { duration: 320 });
    } else if (vuelta) {                                           // visor → Recientes
      const buscar = (k = 0) => {
        const r = [...document.querySelectorAll(".reciente")].find(x => x.title === vuelta.ruta);
        if (!r && k < 10) { setTimeout(() => buscar(k + 1), 40); return; }
        const dest = r ? r.querySelector(".hoja").getBoundingClientRect() : { left: innerWidth / 2 - 40, top: innerHeight - 120, width: 80, height: 100 };
        if (r) r.style.visibility = "hidden";
        const de = { left: vuelta.rect.left, top: vuelta.rect.top, width: vuelta.rect.width, height: vuelta.rect.width * dest.height / dest.width };
        Transicion.volar(vuelta.src, de, dest, { dur: 420, alFinal: () => { if (r) r.style.visibility = ""; } });
      };
      buscar();
    }
  };
})();

/* ------------------------------------------------------------------ «Qué hay de nuevo en la 10» */
const NOVEDADES = [
  { ic: "chispa", color: "#6D4AE0", tit: "Inicio a tu gusto", txt: "En Configuración › Inicio y atajos eliges qué tareas salen, en qué orden y con qué tecla. Ctrl+K encuentra cualquier función.",
    demo: '<div class="nv-demo nv-panel"><i></i><i></i><i></i><b></b></div>' },
  { ic: "impresora", color: "#E8505B", tit: "Imprimir con vista previa", txt: "Ves la hoja grande tal cual va a salir y cada impresora con su color. La fila de arriba te dice cómo va y «Reimprimir lo último» es un clic.",
    demo: '<div class="nv-demo nv-fila"><span></span><b>Imprimiendo 3/10</b></div>' },
  { ic: "lapiz", color: "#2FA86B", tit: "Marca, llena y lee", txt: "Con «Anotar», en la barrita de abajo, resaltas y pones notas o texto; llena formularios sobre la hoja; el OCR vuelve buscables los escaneados.",
    demo: '<div class="nv-demo nv-res"><p>Total a pagar <mark>350 pesos</mark></p><p class="c">Nombre: <u>Bryan</u></p></div>' },
  { ic: "estrella", color: "#F0A63A", tit: "Credenciales y pasaporte", txt: "INE, licencia, escolar o pasaporte por los dos lados y a tamaño real; varios documentos caben en la misma hoja.",
    demo: '<div class="nv-demo nv-rapido"><i></i><i></i><i></i><i></i></div>' },
];
const Novedades = {
  async abrir() {
    if ($("#novedades")) return;
    this.k = 0;
    const v = document.createElement("div"); v.className = "velo nov-velo"; v.id = "novedades";
    v.innerHTML = `<div class="nov vidrio" role="dialog" aria-modal="true" aria-labelledby="nov-tit">
      <div class="nov-cab">${ilustracion("listo", 88)}<div><div class="et">LECTOR PDF LA GOMA</div><h2 class="tit" id="nov-tit">Lo más nuevo</h2></div></div>
      <div class="nov-pista" id="nov-pista">${NOVEDADES.map((n, i) => `<article class="nov-t" data-i="${i}" style="--c:${n.color}">
        <span class="nov-ic">${icono(n.ic, 24)}</span><h3 class="tit">${n.tit}</h3><p>${n.txt}</p>${n.demo}</article>`).join("")}</div>
      <div class="nov-pie"><div class="nov-puntos">${NOVEDADES.map((_, i) => `<button data-i="${i}" aria-label="Tarjeta ${i + 1}"></button>`).join("")}</div>
        <button class="link" id="nov-saltar">Saltar</button><button class="btn rojo" id="nov-sig">Siguiente</button></div></div>`;
    document.body.appendChild(v);
    v.querySelectorAll(".nov-puntos button").forEach(b => b.onclick = () => this.ir(+b.dataset.i));
    $("#nov-sig").onclick = () => this.k < NOVEDADES.length - 1 ? this.ir(this.k + 1) : this.cerrar();
    $("#nov-saltar").onclick = () => this.cerrar();
    v.onclick = e => { if (e.target === v) this.cerrar(); };
    this.tecla = e => { if (e.key === "Escape") { e.stopPropagation(); this.cerrar(); }
      else if (e.key === "ArrowRight") this.ir(Math.min(NOVEDADES.length - 1, this.k + 1)); else if (e.key === "ArrowLeft") this.ir(Math.max(0, this.k - 1)); };
    document.addEventListener("keydown", this.tecla, true);
    this.ir(0); setTimeout(() => $("#nov-sig").focus(), 50);
  },
  ir(k) {
    this.k = k;
    document.querySelectorAll(".nov-t").forEach((t, i) => { t.classList.toggle("ver", i === k); t.classList.toggle("antes", i < k); });
    document.querySelectorAll(".nov-puntos button").forEach((b, i) => b.classList.toggle("sel", i === k));
    $("#nov-sig").textContent = k === NOVEDADES.length - 1 ? "¡A trabajar!" : "Siguiente";
  },
  cerrar() {
    const v = $("#novedades"); if (!v) return;
    document.removeEventListener("keydown", this.tecla, true);
    v.classList.add("saliendo"); setTimeout(() => v.remove(), 250);
    api().config_poner("web_novedades", "10.0");
  },
};
window.Novedades = Novedades;

/* ------------------------------------------------------------------ arranque de la beta 11 */
(() => {
  const ci = cargarInicio;
  let primera = true;
  cargarInicio = async function () {
    await ci();
    const d = DATOS;
    Vista.aplicar({ letra: d.letra || "normal", contraste: !!d.contraste, compacto: !!d.compacto });
    if (d.contraste) Cristal.decidir(d.cristal !== false);
    Fila.armar(); Vista.nombrar();
    if (primera) { primera = false; if (d.novedades_visto !== "10.0") setTimeout(() => Novedades.abrir(), 900); }
  };
})();
/* error al abrir: tarjeta con La Goma (en vez de solo un aviso que se va) */
function errorAbrir(nombre, error) {
  if (document.querySelector(".dlg-velo")) { aviso(`${nombre}: ${error}`, 4500); return; }
  Dialogo.abrir({ titulo: "No pude abrir este archivo", texto: `<div class="dlg-ilus">${ilustracion("error", 120)}</div><b>${esc(nombre)}</b><br>${esc(error)}
    <br><small>Si viene de WhatsApp o del correo, vuelve a descargarlo y prueba otra vez.</small>`, botones: [["Entendido", "rojo", true]] });
}
window.errorAbrir = errorAbrir;


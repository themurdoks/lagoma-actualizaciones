/* Lector PDF La Goma 10 — beta 12: lo que tenía la 9.x y faltaba en la beta.
   Hojas en blanco, recortar a lo útil, exportar (Excel, .txt, PNG), «Resaltar todo», quitar comentarios,
   guía rápida (F1), Word directo, visor predeterminado, desinstalar, quedarse lista y actualizaciones. */
"use strict";

window.PALETA_EXTRA = [
  { clave: "blancas", nombre: "Buscar hojas en blanco", desc: "Encuentra las páginas vacías de un escaneado para quitarlas", icono: "organizar", color: "organizar" },
  { clave: "recortar", nombre: "Recortar a lo útil", desc: "Quita el margen blanco sobrante de la hoja", icono: "ajustar", color: "comentar" },
  { clave: "exportar", nombre: "Exportar: Excel, texto o imagen", desc: "Tablas a Excel, todo el texto a .txt o la página como PNG", icono: "archivo", color: "ocr" },
  { clave: "quitar_com", nombre: "Quitar los comentarios de esta página", desc: "Resaltados, notas y textos de la hoja actual", icono: "comentar", color: "comentar" },
  { clave: "quitar_com_todo", nombre: "Quitar todos los comentarios", desc: "De todo el documento", icono: "comentar", color: "comentar" },
  { clave: "guia", nombre: "Guía rápida", desc: "Atajos y cómo se hace cada cosa (F1)", icono: "ajustar", color: "ocr" },
];
const MIAS = ["blancas", "recortar", "quitar_com", "quitar_com_todo"];
(() => {
  const ht = hacerTarea;
  hacerTarea = function (clave) {
    if (MIAS.includes(clave)) {
      if (!ACTIVO) { aviso("Primero abre un PDF"); return; }
      if (clave === "blancas") Blancas.revisar(ACTIVO, true);
      else if (clave === "recortar") Recorte.abrir();
      else Comentarios.quitar(clave === "quitar_com" ? ACTIVO.pag || 0 : null);
      return;
    }
    return ht(clave);
  };
  const tiene = Herr.tiene;
  Herr.tiene = c => tiene(c) || c === "exportar";
})();

/* ------------------------------------------------------------------ hojas en blanco */
const Blancas = {
  async revisar(doc, aMano) {
    if (!doc || doc.paginas < 2) { if (aMano) aviso("No encontré hojas en blanco en este PDF."); return; }
    const vacias = await api().blancas(doc.id);
    if (doc !== ACTIVO) return;
    if (!vacias.length) { if (aMano) aviso("No encontré hojas en blanco en este PDF ✓"); return; }
    if (vacias.length >= doc.paginas) return;
    this.ofrecer(doc, vacias);
  },
  ofrecer(doc, vacias) {
    this.cerrar();
    const n = vacias.length, s = n === 1 ? "" : "s";
    const lista = vacias.slice(0, 8).map(k => k + 1).join(", ") + (n > 8 ? "…" : "");
    const t = document.createElement("div"); t.id = "t-blancas"; t.className = "t-blancas vidrio"; t.setAttribute("role", "status");
    t.innerHTML = `<div class="tb-ic">${icono("cuadro", 22)}</div><div class="tb-txt"><b>Este PDF trae ${n} hoja${s} en blanco</b>
        <small>Página${s} ${lista} · quitarla${s} ahorra ${n} hoja${s} al imprimir</small>
        <div class="tb-bot"><button class="btn rojo" id="tb-quitar">Quitarla${s}</button><button class="btn suave-barra" id="tb-dejar">Dejarla${s}</button>
        <button class="link" id="tb-nunca">No volver a buscar</button></div></div>`;
    $("#visor").appendChild(t);
    vacias.forEach(k => { const m = document.querySelector(`.mini[data-n="${k}"]`); if (m) m.classList.add("en-blanco"); });
    $("#tb-quitar").onclick = async () => {
      this.cerrar();
      const r = await api().paginas_accion(doc.id, "borrar", vacias);
      if (r.error) { aviso(r.error, 3500); return; }
      Visor.recargar(r); aviso(`Se quitaron ${n} hoja${s} en blanco · Ctrl+Z para recuperarla${s}`, 4000);
    };
    $("#tb-dejar").onclick = () => this.cerrar();
    $("#tb-nunca").onclick = () => { this.cerrar(); api().config_poner("no_buscar_blancas", true); DATOS.no_buscar_blancas = true;
      aviso("Ya no se buscarán al abrir. Sigue en Ctrl+K › «Buscar hojas en blanco»", 4000); };
  },
  cerrar() { const t = $("#t-blancas"); if (t) { t.classList.add("sale"); setTimeout(() => t.remove(), 250); }
    document.querySelectorAll(".mini.en-blanco").forEach(m => m.classList.remove("en-blanco")); },
};
window.Blancas = Blancas;
(() => {
  window.alAbrir = d => {           // cada documento recién abierto
    if (d.de_word) aviso(`«${d.de_word}» convertido a PDF · Ctrl+S para guardarlo`, 4500);
    if (!(DATOS && DATOS.no_buscar_blancas) && d.paginas <= 400) setTimeout(() => Blancas.revisar(d, false), 900);
  };
  const nd = nuevoDocumento;
  nuevoDocumento = function (info) {
    const nuevo = !DOCS.find(x => x.id === info.id);
    const d = nd(info); if (nuevo) alAbrir(d); return d;
  };
  window.nuevoDocumento = nuevoDocumento;
  const m = mostrar;
  mostrar = function (doc) { if (doc !== ACTIVO) { Blancas.cerrar(); Recorte.cerrar(); } return m(doc); };
})();

/* ------------------------------------------------------------------ recortar a lo útil */
const Recorte = {
  async abrir() {
    if (Herr.abierto) Herr.cerrar(true); if (Impresion.abierto) Impresion.cerrar();
    Anotar.poner("mover"); this.cerrar();
    const d = ACTIVO, n = d.pag || 0, p = document.querySelector(`.pag-hoja[data-n="${n}"]`); if (!p) return;
    const r = await api().caja_util(d.id, n); if (!r || d !== ACTIVO) return;
    this.d = d; this.n = n; this.r = r.slice(); this.p = p;
    p.classList.add("recortando");
    const c = document.createElement("div"); c.className = "rc-caja"; c.id = "rc-caja";
    c.innerHTML = ["nw", "n", "ne", "e", "se", "s", "sw", "w"].map(h => `<i class="rc-a rc-${h}" data-h="${h}"></i>`).join("");
    p.appendChild(c); this.pintar();
    const b = document.createElement("div"); b.id = "rc-barra"; b.className = "rc-barra vidrio";
    b.innerHTML = `<span>${icono("tijera", 18)} <b>Recortar a lo útil</b> · arrastra las orillas</span>
      <button class="btn rojo" id="rc-esta">Recortar esta hoja</button><button class="btn suave-barra" id="rc-todas" title="Las demás, cada una a su propio margen">Todas las hojas</button>
      <button class="link" id="rc-x">Cancelar</button>`;
    $("#visor").appendChild(b);
    $("#rc-esta").onclick = () => this.aplicar(false); $("#rc-todas").onclick = () => this.aplicar(true); $("#rc-x").onclick = () => this.cerrar();
    c.onpointerdown = e => this.arrastrar(e);
    c.scrollIntoView({ block: "center", behavior: "smooth" });
  },
  pintar() { const [x0, y0, x1, y1] = this.r, c = $("#rc-caja");
    Object.assign(c.style, { left: `${x0 * 100}%`, top: `${y0 * 100}%`, width: `${(x1 - x0) * 100}%`, height: `${(y1 - y0) * 100}%` }); },
  arrastrar(e) {
    e.preventDefault(); e.stopPropagation();
    const h = e.target.dataset.h || "mover", pr = this.p.getBoundingClientRect(), r0 = this.r.slice(), x0 = e.clientX, y0 = e.clientY;
    const mv = ev => {
      const dx = (ev.clientX - x0) / pr.width, dy = (ev.clientY - y0) / pr.height, r = r0.slice(), m = .03;
      if (h === "mover") { const w = r0[2] - r0[0], hh = r0[3] - r0[1];
        r[0] = Math.max(0, Math.min(1 - w, r0[0] + dx)); r[1] = Math.max(0, Math.min(1 - hh, r0[1] + dy)); r[2] = r[0] + w; r[3] = r[1] + hh; }
      else {
        if (h.includes("w")) r[0] = Math.max(0, Math.min(r0[2] - m, r0[0] + dx));
        if (h.includes("e")) r[2] = Math.min(1, Math.max(r0[0] + m, r0[2] + dx));
        if (h.includes("n")) r[1] = Math.max(0, Math.min(r0[3] - m, r0[1] + dy));
        if (h.includes("s")) r[3] = Math.min(1, Math.max(r0[1] + m, r0[3] + dy));
      }
      this.r = r; this.pintar();
    };
    const up = () => { document.removeEventListener("pointermove", mv); document.removeEventListener("pointerup", up); };
    document.addEventListener("pointermove", mv); document.addEventListener("pointerup", up);
  },
  async aplicar(todas) {
    const d = this.d, n = this.n, r = this.r; this.cerrar();
    const res = await api().recortar(d.id, n, r, todas);
    if (res.error) { aviso(res.error, 3500); return; }
    Visor.recargar(res, todas ? true : n);
    aviso(`✓ Recortada${res.recortadas === 1 ? "" : "s"} ${res.recortadas} hoja${res.recortadas === 1 ? "" : "s"} · Ctrl+Z para deshacer`, 3500);
  },
  cerrar() {
    const c = $("#rc-caja"), b = $("#rc-barra"); if (c) c.remove(); if (b) b.remove();
    document.querySelectorAll(".pag-hoja.recortando").forEach(p => p.classList.remove("recortando")); this.p = null;
  },
};
window.Recorte = Recorte;
document.addEventListener("keydown", e => { if (e.key === "Escape" && $("#rc-caja")) { e.stopPropagation(); Recorte.cerrar(); } }, true);

/* ------------------------------------------------------------------ exportar */
HERRAMIENTAS.exportar = {
  titulo: "Exportar", boton: "Guardar…", trabajando: "Guardando…",
  armar(c, doc) {
    this.est = this.est || { tipo: "excel" };
    c.innerHTML = `<div class="pi-et">¿QUÉ QUIERES SACAR?</div>
      <div class="ex-tipos">${[["excel", "Tablas a Excel", "Cada tabla del PDF en su hoja de Excel (.xlsx), lista para sumar", "▦"],
        ["texto", "Todo el texto", "Un .txt con el texto de todas las páginas (para copiar a otro lado)", "¶"],
        ["png", "Página como imagen", "La página actual como foto PNG, buena para mandar por WhatsApp", "▣"]]
        .map(([k, t, d, ic]) => `<button class="ex-t ${this.est.tipo === k ? "sel" : ""}" data-t="${k}"><span class="ex-ic">${ic}</span><span><b>${t}</b><small>${d}</small></span></button>`).join("")}</div>
      <div class="pi-resumen" id="ex-nota"></div>`;
    c.querySelectorAll(".ex-t").forEach(b => b.onclick = () => { this.est.tipo = b.dataset.t;
      c.querySelectorAll(".ex-t").forEach(x => x.classList.toggle("sel", x === b)); this.revisar(doc); });
    this.revisar(doc);
  },
  revisar(doc) {
    doc = doc || Herr.doc || ACTIVO; if (!doc || !$("#ex-nota")) return;
    const t = this.est.tipo, n = (doc.pag || 0) + 1;
    $("#ex-nota").textContent = t === "png" ? `Se guarda la página ${n} de ${doc.paginas} (200 ppp).`
      : t === "excel" ? "Si el PDF es escaneado, primero usa «Leer texto (OCR)» para que se puedan leer las tablas." : `${pl(doc.paginas, "página")}.`;
    Herr.boton(t === "png" ? `Guardar la página ${n} como imagen…` : t === "excel" ? "Guardar las tablas en Excel…" : "Guardar el texto…");
  },
  hacer: doc => api().exportar(doc.id, HERRAMIENTAS.exportar.est.tipo, doc.pag || 0),
  despues(r) { r.listo = r.texto; Herr.resultado(enlacesResultado(r)); },
};

/* ------------------------------------------------------------------ resaltar todo lo encontrado */
(() => {
  const ab = Buscar.abrir;
  Buscar.abrir = function () {
    ab.call(this);
    if ($("#buscador") && !$("#b-resaltar")) {
      $("#bant").insertAdjacentHTML("beforebegin", `<button id="b-resaltar" class="b-resaltar" title="Deja resaltado dentro del PDF todo lo encontrado" aria-label="Resaltar todo">${icono("lapiz", 15)} Resaltar todo</button>`);
      $("#b-resaltar").onclick = async () => {
        const q = ($("#bq").value || "").trim(); if (!q || !this.hits.length) { aviso("Primero busca algo que sí esté en el PDF"); return; }
        const r = await api().resaltar_busqueda(ACTIVO.id, q, Anotar.color || "amarillo");
        if (r.error) { aviso(r.error, 3000); return; }
        Visor.recargar(r, true); aviso(`✓ ${r.resaltados} resaltado${r.resaltados === 1 ? "" : "s"} · Ctrl+Z para quitarlos`, 3500);
      };
    }
  };
})();

/* ------------------------------------------------------------------ quitar comentarios */
const Comentarios = {
  async quitar(n) {
    if (n === null && !(await Dialogo.abrir({ titulo: "¿Quitar todos los comentarios?", texto: "Resaltados, notas, textos y subrayados de todo el documento. Ctrl+Z los regresa.",
      botones: [["Cancelar", "suave", false], ["Quitar todos", "rojo", true]] }))) return;
    const r = await api().quitar_comentarios(ACTIVO.id, n);
    if (r.error) { aviso(r.error, 3000); return; }
    Visor.recargar(r, n === null ? true : n); aviso(n === null ? "✓ Se quitaron todos los comentarios" : `✓ Página ${n + 1} sin comentarios · Ctrl+Z los regresa`, 3000);
  },
};
window.Comentarios = Comentarios;

/* ------------------------------------------------------------------ guía rápida (F1) */
const TECLA_DE = c => { const a = DATOS && DATOS.acciones.find(x => x.clave === c); return (a && a.tecla) || "Ctrl K"; };      // 11.5: la que tenga hoy
const GUIA = () => [
  ["Abrir y moverse", [["Ctrl O", "Abrir un PDF, Word o fotos (o suéltalos en la ventana)"], ["Ctrl K", "Buscar cualquier función"], ["Ctrl F", "Buscar en el documento"],
    ["Ctrl +  /  Ctrl −", "Acercar o alejar"], ["Inicio / Fin", "Primera o última página"], ["Ctrl W", "Cerrar el documento"], ["F11", "Pantalla completa"]]],
  ["Imprimir", [["Ctrl P", "Imprimir (ves cómo saldrán las hojas)"], [TECLA_DE("varios"), "Imprimir varios archivos"], [TECLA_DE("folleto"), "Folleto"], ["Fila de arriba", "Avance y «Reimprimir lo último»"]]],
  ["Marcar y llenar", [["Anotar", "En la barrita de abajo: muestra las herramientas"], ["H / U", "Resaltar / subrayar (arrastra sobre el texto)"], ["N / T", "Nota / texto (clic donde va)"], ["E", "Quitar una anotación"],
    ["V o Esc", "Volver a mover"], ["Formularios", "Escribe sobre los campos; Enter pasa al siguiente"]]],
  ["Páginas", [["G", "Cuadrícula para ordenar, girar, duplicar y borrar"], ["Hojas en blanco", "Se ofrecen al abrir; Ctrl K para buscarlas"],
    ["Recortar a lo útil", "Ctrl K › arrastra las orillas"], ["Ctrl Z", "Deshacer"], ["Ctrl S", "Guardar"]]],
  ["Leer y sacar", [["Hacer buscable", "En un escaneado, Ctrl F ofrece leerlo (OCR)"], ["Exportar", "Tablas a Excel, texto o página como imagen"],
    ["Ctrl Mayús D", "Medir el rendimiento"], ["F1", "Esta guía"]]],
];
ESTUDIOS.guia = {
  titulo: "Guía rápida", sub: "Atajos de teclado y dónde está cada cosa", sinPie: true, unaColumna: true,
  armar(lado, vista) {
    vista.innerHTML = `<div class="guia">${GUIA().map(([t, filas], i) => `<section class="guia-s" style="animation-delay:${i * 60}ms"><h3 class="tit">${t}</h3>
      ${filas.map(([k, d]) => `<div class="guia-f"><kbd>${esc(k)}</kbd><span>${esc(d)}</span></div>`).join("")}</section>`).join("")}</div>`;
    return true;
  },
};
document.addEventListener("keydown", e => { if (e.key === "F1") { e.preventDefault(); if (Estudio.abierto) Estudio.cerrar(); else Estudio.abrir("guia"); } });

/* ------------------------------------------------------------------ menú ⋯: guía y salir del todo */
(() => {
  const btn = $("#btn-mas"), viejo = btn.onclick;
  btn.onclick = e => {
    viejo(e);
    const m = $("#menu-mas"); if (m.hidden) return;
    m.insertAdjacentHTML("beforeend", `<button data-b="guia">Guía rápida <kbd style="float:right">F1</kbd></button>
      ${DATOS && DATOS.residente ? '<button data-b="salir">Salir del todo (no dejar lista)</button>' : ""}`);
    if (Fila.trabajos.length && !Fila.actual) m.querySelector('[data-a="historial"]').insertAdjacentHTML("afterend", '<button data-b="reimp">Reimprimir lo último</button>');     // 11.6.1
    m.querySelectorAll("[data-b]").forEach(b => b.onclick = () => { m.hidden = true;
      if (b.dataset.b === "reimp") Fila.reimprimir(); else if (b.dataset.b === "guia") Estudio.abrir("guia"); else api().salir_del_todo(); });
  };
})();

/* ------------------------------------------------------------------ Configuración › Acerca: Windows y actualizaciones */
(() => {
  const pintar = CONF.pintar;
  CONF.pintar = function () {
    pintar.call(this);
    if (this.sec !== "acerca") return;
    const cont = $("#cf-cont"), c = this.c, r = this.r;
    cont.insertAdjacentHTML("beforeend", `<h3 class="tit" style="margin-top:26px">En Windows</h3>
      ${this.fila("Quedarse lista al cerrar", "Al cerrar se esconde y suelta los documentos; la siguiente vez abre al instante", this.sw("web_residente"))}
      ${this.fila("Visor de PDF predeterminado", "Que los PDF se abran con La Goma al darles doble clic", '<button class="btn suave-barra" id="cf-pred">Elegir en Windows…</button>')}
      ${this.fila("Buscar hojas en blanco al abrir", "Avisa si un PDF trae páginas vacías", `<label class="sw" style="margin:0"><input type="checkbox" id="cf-blancas" ${c.no_buscar_blancas ? "" : "checked"}><span class="sw-p"></span></label>`)}
      <h3 class="tit" style="margin-top:26px">Actualizaciones</h3>
      ${this.fila("Avisarme cuando haya versión nueva", "Revisa al abrir y cada media hora mientras el programa está abierto", this.sw("web_buscar_actualizaciones"))}
      <div class="cf-act" id="cf-act"><button class="btn suave-barra" id="cf-buscar-act">Buscar ahora</button><span id="cf-act-txt"></span></div>
      ${r.instalado ? this.fila("Desinstalar", "Quita el programa de este equipo (tus documentos no se tocan)", '<button class="btn suave-barra" id="cf-desinst" style="color:var(--rojo)">Desinstalar…</button>') : ""}`);
    cont.querySelectorAll("input[data-k]").forEach(i => i.onchange = () => { this.poner(i.dataset.k, i.checked); if (i.dataset.k === "web_residente") DATOS.residente = i.checked; if (i.dataset.k === "web_buscar_actualizaciones") DATOS.buscar_act = i.checked; });
    $("#cf-blancas").onchange = e => { this.poner("no_buscar_blancas", !e.target.checked); DATOS.no_buscar_blancas = !e.target.checked; };
    $("#cf-pred").onclick = () => { api().visor_predeterminado(); aviso("En Windows: busca «.pdf» y elige «Lector PDF La Goma»", 5000); };
    $("#cf-buscar-act").onclick = () => Actualizacion.buscar(true);
    if ($("#cf-desinst")) $("#cf-desinst").onclick = async () => {
      if (await Dialogo.abrir({ titulo: "¿Desinstalar Lector PDF La Goma?", texto: "Se abre el desinstalador. Tus documentos no se tocan.", botones: [["Cancelar", "suave", false], ["Desinstalar", "rojo", true]] }))
        api().desinstalar(); };
  };
})();

/* ------------------------------------------------------------------ actualizaciones (GitHub) */
/* 11.9: busca al abrir, cada 30 min y al volver a la ventana; el botón «Actualizar» se queda arriba hasta instalarla */
const Actualizacion = {
  info: null, ultima: 0, CADA: 30 * 60000, avisada: "", _t: null, _b: false,
  empezar() { this.programar(20000);
    const volver = () => { if (!document.hidden && Date.now() - this.ultima > 10 * 60000) this.programar(3000); };
    window.addEventListener("focus", volver); document.addEventListener("visibilitychange", volver); },
  programar(ms) { clearTimeout(this._t); this._t = setTimeout(async () => {
    const bien = !DATOS || DATOS.buscar_act === false || await this.buscar(false); this.programar(bien ? this.CADA : 3 * 60000); }, ms); },
  async buscar(aMano) {
    if (this._b) return true; this._b = true;
    const t = $("#cf-act-txt"); if (t) t.textContent = "Buscando…";
    let info; try { info = await api().buscar_actualizacion(); } catch (e) { info = { fallo: true }; }
    this._b = false;
    if (info && info.fallo) { if (t) t.textContent = "No se pudo revisar: checa tu internet e intenta otra vez"; if (aMano && !t) aviso("No se pudo revisar si hay versión nueva: checa tu internet", 4500); return false; }
    this.ultima = Date.now();
    if (!info) { if (t) t.textContent = "Tienes la más nueva ✓"; if (aMano && !t) aviso("Tienes la versión más nueva ✓"); return true; }
    if (t) t.textContent = `Hay una versión nueva: ${info.version}`;
    this.info = info; this.boton();
    if (aMano) this.ofrecer(info); else if (this.avisada !== info.version) this.esperarHueco(info);
    return true;
  },
  /* la tarjeta no tapa un panel abierto ni sale a media impresión: espera a que se desocupe */
  esperarHueco(info) {
    clearTimeout(this._h);
    if (document.hidden || Herr.abierto || Impresion.abierto || Estudio.abierto || document.querySelector(".velo")) { this._h = setTimeout(() => this.esperarHueco(this.info || info), 4000); return; }
    this.ofrecer(info);
  },
  boton() {
    let b = $("#btn-act");
    if (!b) { b = document.createElement("button"); b.id = "btn-act"; b.className = "btn-act"; $("#btn-mas").before(b); b.onclick = () => this.ofrecer(this.info); }
    b.innerHTML = `${icono("chispa", 16)}<span>Actualizar</span>`; b.title = `Ya está disponible la versión ${this.info.version}`;
  },
  ofrecer(info) {
    this.avisada = info.version;
    const ya = $("#t-act"); if (ya) { if (ya.dataset.v === info.version || $("#ta-si").disabled || /Reiniciar/.test($("#ta-si").textContent)) return; ya.remove(); }
    const t = document.createElement("div"); t.id = "t-act"; t.dataset.v = info.version; t.className = "t-act vidrio";
    t.innerHTML = `${icono("chispa", 22)}<div><b>Lector PDF La Goma ${esc(info.version)} ya está disponible</b>
      ${info.novedades && info.novedades.length ? `<ul>${info.novedades.map(x => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}
      <div class="ta-barra" hidden><i id="ta-va"></i></div><small id="ta-txt">${info.mb ? `${info.mb} MB · ` : ""}se instala encima, tus ajustes se quedan</small>
      <div class="tb-bot"><button class="btn rojo" id="ta-si">Actualizar</button><button class="link" id="ta-no">Después</button></div></div>`;
    document.body.appendChild(t);
    $("#ta-no").onclick = () => t.remove();
    $("#ta-si").onclick = async () => {
      const b = $("#ta-si"); b.disabled = true; $(".ta-barra").hidden = false;
      const r = await api().bajar_actualizacion(); if (r.error) { aviso(r.error); b.disabled = false; return; }
      const ver = async () => {
        const e = await api().estado_actualizacion();
        $("#ta-va").style.width = `${Math.round((e.avance || 0) * 100)}%`; $("#ta-txt").textContent = e.error || e.texto || "";
        if (e.estado === "bajando") { setTimeout(ver, 500); return; }
        if (e.estado === "error") { b.disabled = false; b.textContent = "Reintentar"; $(".ta-barra").classList.add("error");
          if (!$("#ta-pagina")) { b.insertAdjacentHTML("afterend", '<button class="btn suave-barra" id="ta-pagina">Bajar desde la página</button>');
            $("#ta-pagina").onclick = () => { api().pagina_actualizacion();
              aviso("Baja «Lector-PDF-La-Goma.exe» y ábrelo con doble clic: se instala encima de esta versión", 7000); }; }
          return; }
        $(".ta-barra").classList.remove("error");
        b.disabled = false; b.textContent = "Reiniciar e instalar";
        b.onclick = async () => { const x = await api().instalar_actualizacion(); if (x.error) aviso(x.error, 4500); };
      };
      ver();
    };
  },
};
window.Actualizacion = Actualizacion;

/* ------------------------------------------------------------------ quedarse lista (segundo plano) */
window.aReposo = () => {
  Blancas.cerrar(); Recorte.cerrar();
  if (Herr.abierto) Herr.cerrar(true); if (Impresion.abierto) Impresion.cerrar(); if (Estudio.abierto) Estudio.cerrar();
  const vuelo = Transicion.quieta; Transicion.quieta = () => true;     // sin animación: la ventana ya está escondida
  mostrar(null); Transicion.quieta = vuelo;
  DOCS.length = 0; $("#hojas").innerHTML = ""; $("#miniaturas").innerHTML = ""; pintarPestanas();
};
window.despertar = () => { cargarInicio(); if (Date.now() - Actualizacion.ultima > 10 * 60000) Actualizacion.programar(3000); };

/* ------------------------------------------------------------------ arranque */
(() => {
  const ci = cargarInicio; let una = true;
  cargarInicio = async function () {
    await ci();
    try { const r = await api().config_leer(); DATOS.residente = !!r.cfg.web_residente; } catch (e) { /* */ }
    if (una) { una = false; Actualizacion.empezar();
      if (DATOS.actualizado) setTimeout(() => aviso(`✓ Ya tienes la versión ${DATOS.version || "nueva"} · tus impresoras y ajustes siguen igual`, 5000), 1500); }
  };
})();

/* ------------------------------------------------------------------ 10.1: si tardó mucho en abrir */
window.alArrancar = t => {
  // la configuración manda sobre lo guardado en el navegador
  if (DATOS && DATOS.rendimiento && DATOS.rendimiento !== Rendimiento.pref) Rendimiento.poner(DATOS.rendimiento);
  setTimeout(() => Video.revisar(), 15000);
  if (!(t > 5) || !DATOS || DATOS.residente || DATOS.aviso_lento === false || ACTIVO) return;
  if ($("#t-lento")) return;
  const c = document.createElement("div"); c.id = "t-lento"; c.className = "t-act t-lento vidrio";
  c.innerHTML = `${icono("estrella", 22)}<div><b>Tardó ${t.toFixed(1)} s en abrir</b>
    <small>En esta computadora conviene que se quede lista: al cerrar se esconde y la siguiente vez abre al instante (también al prender Windows).</small>
    <div class="tb-bot"><button class="btn rojo" id="tl-si">Quedarse lista</button>
    <button class="link" id="tl-no">No volver a avisar</button></div></div>`;
  document.body.appendChild(c);
  $("#tl-si").onclick = async () => { await api().config_poner("web_residente", true); DATOS.residente = true; c.remove();
    aviso("Listo: al cerrar se queda lista y abre al instante · se cambia en Configuración › Acerca", 5000); };
  $("#tl-no").onclick = () => { api().config_poner("web_aviso_lento", false); c.remove(); };
};

/* ------------------------------------------------------------------ 10.2: ¿se dibuja con la tarjeta dedicada? */
const DEDICADA = /nvidia|geforce|quadro|radeon|\bamd\b|firepro|\bati\b|\barc\b/i;
const Video = {
  info: null,
  async revisar() {
    try { this.info = await api().video(); } catch (e) { return; }
    const ded = this.info.dedicada;
    this.usando = DEDICADA.test(Rendimiento.gpu);
    if (!ded || this.usando || !DATOS || DATOS.aviso_gpu === false || $("#t-gpu")) return;
    const c = document.createElement("div"); c.id = "t-gpu"; c.className = "t-act vidrio";
    c.innerHTML = `${icono("info", 22)}<div><b>La ventana no se está dibujando con tu ${esc(ded)}</b>
      <small>Windows la dibuja con «${esc(Rendimiento.gpu.replace(/^ANGLE \(|\)$/g, ""))}». En una computadora de escritorio eso pasa
      cuando el cable del monitor está conectado a la salida de la tarjeta madre: conéctalo a la salida de la tarjeta de video
      (la de abajo, en la parte de atrás) y vuelve a abrir el programa. Ya le pedí a Windows que use la tarjeta dedicada.</small>
      <div class="tb-bot"><button class="btn rojo" id="tg-ok">Entendido</button><button class="link" id="tg-no">No volver a avisar</button></div></div>`;
    document.body.appendChild(c);
    $("#tg-ok").onclick = () => c.remove();
    $("#tg-no").onclick = () => { api().config_poner("web_aviso_gpu", false); c.remove(); };
  },
};
window.Video = Video;

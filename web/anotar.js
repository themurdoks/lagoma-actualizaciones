/* Lector PDF La Goma 10 — beta 10: anotar (resaltar, subrayar, notas, texto, borrar), formularios,
   OCR (hacer buscable y copiar texto) y la cuadrícula para ordenar páginas. */
"use strict";

/* ------------------------------------------------------------------ barra de anotar (a la derecha del visor) */
const HERR_ANOTAR = [
  ["mover", "Mover", "V", '<path d="M5 3l14 8-6 1.6L16 20l-2.6 1.2-3.2-7L5 18z"/>'],
  ["resaltar", "Resaltar", "H", '<path d="M4 20h7"/><path d="M14.5 4.5l5 5L11 18H6v-5z"/>'],
  ["subrayar", "Subrayar", "U", '<path d="M7 4v7a5 5 0 0 0 10 0V4"/><path d="M5 21h14"/>'],
  ["nota", "Nota", "N", '<path d="M5 4h14v11l-5 5H5z"/><path d="M14 20v-5h5"/>'],
  ["texto", "Texto", "T", '<path d="M5 6V4h14v2"/><path d="M12 4v16"/><path d="M9 20h6"/>'],
  ["borrar", "Quitar anotación", "E", '<path d="M8 20h12"/><path d="M5.5 14.5l8-8 5 5-6.5 6.5H9z"/>'],
];
const COLORES_RES = { amarillo: "#FFEB3B", verde: "#8DEE73", rosa: "#FF99C7", azul: "#8CCBFF" };

const Anotar = {
  modo: "mover", color: "amarillo",
  armar() {
    if ($("#anotar")) return;
    const b = document.createElement("div"); b.id = "anotar"; b.className = "anotar vidrio"; b.setAttribute("role", "toolbar"); b.setAttribute("aria-label", "Anotar");
    b.innerHTML = HERR_ANOTAR.map(([k, n, t, ic]) => `<button data-m="${k}" title="${n} (${t})" aria-label="${n}"><svg viewBox="0 0 24 24">${ic}</svg></button>`).join("") +
      `<div class="an-colores" id="an-colores">${Object.entries(COLORES_RES).map(([k, c]) => `<button data-c="${k}" style="background:${c}" aria-label="Color ${k}" title="${k}"></button>`).join("")}</div>
      <i></i><button data-a="grid" title="Ordenar páginas en cuadrícula (G)" aria-label="Ordenar páginas"><svg viewBox="0 0 24 24"><rect x="4" y="4" width="7" height="7" rx="1.5"/><rect x="13" y="4" width="7" height="7" rx="1.5"/><rect x="4" y="13" width="7" height="7" rx="1.5"/><rect x="13" y="13" width="7" height="7" rx="1.5"/></svg></button>
      <button data-a="copiar" title="Copiar el texto de esta página" aria-label="Copiar el texto de esta página"><svg viewBox="0 0 24 24"><rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2"/></svg></button>`;
    $("#visor").appendChild(b);
    b.querySelectorAll("[data-m]").forEach(x => x.onclick = () => this.poner(x.dataset.m));
    b.querySelectorAll("[data-c]").forEach(x => x.onclick = () => { this.color = x.dataset.c; this.marcar(); });
    b.querySelector('[data-a="grid"]').onclick = () => Estudio.abrir("paginas");
    b.querySelector('[data-a="copiar"]').onclick = () => Herr.abrir("ocr", { copiar: true });
    const h = $("#hojas");
    h.addEventListener("pointerdown", e => this.bajar(e));
    h.addEventListener("pointermove", e => this.mover(e));
    h.addEventListener("pointerup", e => this.subir(e));
    this.marcar();
  },
  poner(m) {
    if (Firma.activa) Firma.cancelar();
    this.modo = this.modo === m && m !== "mover" ? "mover" : m; this.marcar(); this.cerrarEditor();
    if (this.modo !== "mover") { document.body.classList.add("anotar-ver"); $("#p-anotar").classList.add("on"); }     // 11.5: con H, N, T… también sale la barra
    const ayuda = { resaltar: "Arrastra sobre el texto que quieres resaltar", subrayar: "Arrastra sobre el texto que quieres subrayar",
      nota: "Haz clic donde va la nota", texto: "Haz clic donde va el texto", borrar: "Haz clic sobre la anotación que quieres quitar" }[this.modo];
    if (ayuda) aviso(ayuda, 2200);
  },
  marcar() {
    document.querySelectorAll("#anotar [data-m]").forEach(b => { b.classList.toggle("sel", b.dataset.m === this.modo); b.setAttribute("aria-pressed", b.dataset.m === this.modo); });
    document.querySelectorAll("#anotar [data-c]").forEach(b => b.classList.toggle("sel", b.dataset.c === this.color));
    $("#an-colores").classList.toggle("ver", this.modo === "resaltar");
    document.body.dataset.anotar = this.modo;
  },
  hoja(e) { return e.target.closest && e.target.closest(".pag-hoja"); },
  frac(p, e) { const r = p.getBoundingClientRect(); return [cl01((e.clientX - r.left) / r.width), cl01((e.clientY - r.top) / r.height)]; },
  bajar(e) {
    if (this.modo === "mover" || Firma.activa || e.button !== 0) return;
    const p = this.hoja(e); if (!p || e.target.closest(".campo-f,.an-editor")) return;
    e.preventDefault();
    const [x, y] = this.frac(p, e), n = +p.dataset.n;
    if (this.modo === "resaltar" || this.modo === "subrayar") {
      this.arr = { p, n, x, y }; const s = document.createElement("div"); s.className = "an-sel " + this.modo;
      if (this.modo === "resaltar") s.style.background = COLORES_RES[this.color] + "88";
      p.appendChild(s); this.arr.s = s; this.mover(e); p.setPointerCapture && $("#hojas").setPointerCapture(e.pointerId);
    } else if (this.modo === "nota" || this.modo === "texto") this.editor(p, n, x, y);
    else if (this.modo === "borrar") this.quitar(p, n, x, y);
  },
  mover(e) {
    if (!this.arr) return; const { p, x, y, s } = this.arr, [x2, y2] = this.frac(p, e);
    const a = Math.min(x, x2), b = Math.min(y, y2), c = Math.max(x, x2), d = Math.max(y, y2);
    s.style.cssText += `;left:${a * 100}%;top:${b * 100}%;width:${(c - a) * 100}%;height:${Math.max(d - b, .012) * 100}%`;
    this.arr.r = [a, b, c, Math.max(d, b + .012)];
  },
  async subir() {
    if (!this.arr) return; const { n, r, s } = this.arr; this.arr = null;
    if (!r || (r[2] - r[0]) < .01) { s.remove(); return; }
    const info = await api().anotar(ACTIVO.id, n, this.modo, r, "", this.color);
    s.classList.add("fuera"); setTimeout(() => s.remove(), 300);
    if (info.error) { aviso(info.error, 3500); return; }
    Visor.recargar(info, n);
  },
  async quitar(p, n, x, y) {
    const info = await api().borrar_anotacion(ACTIVO.id, n, x, y);
    if (info.error) { aviso(info.error, 2500); return; }
    const o = document.createElement("span"); o.className = "an-puf"; o.style.left = `${x * 100}%`; o.style.top = `${y * 100}%`; p.appendChild(o);
    setTimeout(() => Visor.recargar(info, n), 250);
  },
  editor(p, n, x, y) {
    this.cerrarEditor();
    const texto = this.modo === "texto", ed = document.createElement("div"); ed.className = "an-editor vidrio" + (texto ? " texto" : "");
    ed.style.left = `${x * 100}%`; ed.style.top = `${y * 100}%`;
    ed.innerHTML = `${texto ? `<div class="an-tam">${[10, 12, 16, 22].map(t => `<button data-t="${t}" class="${t === 12 ? "sel" : ""}">${t}</button>`).join("")}</div>` : '<b class="an-et">Nota</b>'}
      <textarea rows="${texto ? 2 : 3}" placeholder="${texto ? "Escribe el texto…" : "Escribe la nota…"}" aria-label="${texto ? "Texto" : "Nota"}"></textarea>
      <div class="an-bot"><button class="link" data-x>Cancelar</button><button class="btn rojo" data-ok>${texto ? "Poner texto" : "Poner nota"}</button></div>`;
    p.appendChild(ed); this.ed = ed;
    let tam = 12;
    ed.querySelectorAll("[data-t]").forEach(b => b.onclick = () => { tam = +b.dataset.t; ed.querySelectorAll("[data-t]").forEach(z => z.classList.toggle("sel", z === b));
      ed.querySelector("textarea").style.fontSize = `${tam * 1.1}px`; ed.querySelector("textarea").focus(); });
    const ta = ed.querySelector("textarea"); setTimeout(() => ta.focus(), 30);
    const ok = async () => {
      const v = ta.value.trim(); if (!v) { this.cerrarEditor(); return; }
      let r;
      if (texto) { const lineas = v.split("\n"), largo = Math.max(...lineas.map(l => l.length));
        const pw = p.offsetWidth, k = tam * pw / 612;                    // tamaño de letra en px de la hoja
        r = [x, y, Math.min(1, x + (largo * k * .56 + k * 1.2) / pw), Math.min(1, y + (lineas.length * k * 1.35 + k * .7) / p.offsetHeight)]; }
      else r = [x, y, x + .03, y + .03];
      const info = await api().anotar(ACTIVO.id, n, this.modo, r, v, this.color, tam);
      this.cerrarEditor(); if (info.error) { aviso(info.error, 3000); return; }
      Visor.recargar(info, n);
    };
    ed.querySelector("[data-ok]").onclick = ok; ed.querySelector("[data-x]").onclick = () => this.cerrarEditor();
    ta.onkeydown = e => { if (e.key === "Enter" && (e.ctrlKey || !texto)) { e.preventDefault(); ok(); } if (e.key === "Escape") { e.stopPropagation(); this.cerrarEditor(); } };
    ed.onpointerdown = e => e.stopPropagation();
  },
  cerrarEditor() { if (this.ed) { this.ed.remove(); this.ed = null; } },
  /* las notas se leen al pasar el mouse (globito) */
  async pintarNotas() {
    const d = ACTIVO; if (!d) return;
    const turno = this._turno = (this._turno || 0) + 1;
    const notas = await api().notas(d.id); if (d !== ACTIVO || turno !== this._turno) return;
    document.querySelectorAll(".nota-punto").forEach(e => e.remove());
    for (const nt of notas) { const p = document.querySelector(`.pag-hoja[data-n="${nt.n}"]`); if (!p) continue;
      const e = document.createElement("span"); e.className = "nota-punto"; e.style.left = `${nt.x * 100}%`; e.style.top = `${nt.y * 100}%`;
      e.innerHTML = `<span class="nota-globo vidrio">${esc(nt.texto)}</span>`; e.setAttribute("aria-label", "Nota: " + nt.texto); p.appendChild(e); }
  },
};
const cl01 = v => Math.max(0, Math.min(1, v));
window.Anotar = Anotar;

/* ------------------------------------------------------------------ formularios: se escribe sobre la hoja */
const Formulario = {
  campos: [],
  async pintar(doc) {
    document.querySelectorAll(".campo-f").forEach(e => e.remove()); $("#form-barra") && $("#form-barra").classList.remove("ver");
    if (!doc || !doc.formulario) return;
    this.doc = doc; this.campos = await api().campos(doc.id); if (doc !== ACTIVO) return;
    this.campos.forEach((c, k) => {
      const p = document.querySelector(`.pag-hoja[data-n="${c.n}"]`); if (!p) return;
      const [x0, y0, x1, y1] = c.r; let el;
      if (c.tipo === "casilla" || c.tipo === "opcion") { el = document.createElement("button"); el.className = "campo-f casilla" + (c.valor ? " si" : "") + (c.tipo === "opcion" ? " redonda" : "");
        el.setAttribute("role", "checkbox"); el.setAttribute("aria-checked", !!c.valor);
        el.onclick = () => { c.valor = !c.valor; el.classList.toggle("si", c.valor); el.setAttribute("aria-checked", c.valor); this.poner(c, c.valor); }; }
      else if (c.tipo === "lista") { el = document.createElement("select"); el.className = "campo-f";
        el.innerHTML = `<option value=""></option>` + c.opciones.map(o => `<option ${o === c.valor ? "selected" : ""}>${esc(o)}</option>`).join("");
        el.onchange = () => this.poner(c, el.value); }
      else { el = document.createElement(c.multi ? "textarea" : "input"); el.className = "campo-f"; el.value = c.valor || "";
        if (c.tope) el.maxLength = c.tope; el.onchange = () => this.poner(c, el.value);
        el.onkeydown = e => { if (e.key === "Enter" && !c.multi) { e.preventDefault(); this.siguiente(k); } }; }
      el.style.cssText = `left:${x0 * 100}%;top:${y0 * 100}%;width:${(x1 - x0) * 100}%;height:${(y1 - y0) * 100}%;font-size:${Math.min(60, (y1 - y0) * 62)}cqh;animation-delay:${Math.min(k, 25) * 20}ms`;
      el.title = c.nombre || ""; el.setAttribute("aria-label", c.nombre || `Campo ${k + 1}`); el.dataset.k = k;
      p.appendChild(el);
    });
    let b = $("#form-barra");
    if (!b) { b = document.createElement("div"); b.id = "form-barra"; b.className = "form-barra vidrio"; document.body.appendChild(b); }
    const vacios = this.campos.filter(c => !c.valor).length;
    b.innerHTML = `<span class="fb-ic">${icono("lapiz", 15)}</span><b>Formulario · ${this.campos.length} campos</b><span>${vacios ? `${vacios} vacíos` : "todos llenos ✓"}</span>
      <button class="link" data-a="sig">Siguiente vacío</button><button class="link" data-a="borrar">Borrar todo</button><button class="link" data-a="aplanar" title="Lo escrito queda fijo en la hoja (para mandarlo)">Fijar lo escrito</button>`;
    b.classList.add("ver");
    b.querySelector('[data-a="sig"]').onclick = () => this.siguiente(-1, true);
    b.querySelector('[data-a="borrar"]').onclick = async () => { if (await Dialogo.abrir({ titulo: "¿Borrar lo escrito en todos los campos?", texto: "Ctrl+Z lo regresa.", botones: [["Cancelar", "suave", false], ["Borrar", "rojo", true]] })) this.accion("borrar"); };
    b.querySelector('[data-a="aplanar"]').onclick = async () => { if (await Dialogo.abrir({ titulo: "¿Fijar lo escrito?", texto: "Ya no se podrá cambiar; sirve para mandarlo. Guárdalo con «Guardar como» para conservar el original.", botones: [["Cancelar", "suave", false], ["Fijar", "rojo", true]] })) this.accion("aplanar"); };
  },
  async poner(c, valor) {
    const r = await api().poner_campo(this.doc.id, c.n, c.xref, valor);
    if (r.error) { aviso(r.error, 3000); return; }
    Object.assign(this.doc, { version: r.version, modificado: r.modificado, deshacer: r.deshacer }); pintarPestanas();
    const vacios = this.campos.filter(x => !(x === c ? valor : x.valor)).length; c.valor = valor;
    const s = document.querySelector("#form-barra span:nth-of-type(2)"); if (s) s.textContent = vacios ? `${vacios} vacíos` : "todos llenos ✓";
  },
  siguiente(k, vacio) {
    const lista = [...document.querySelectorAll(".campo-f")];
    let j = lista.findIndex(e => +e.dataset.k > k && (!vacio || !this.campos[+e.dataset.k].valor));
    if (j < 0 && vacio) j = lista.findIndex(e => !this.campos[+e.dataset.k].valor);
    const e = lista[j]; if (!e) { aviso("No quedan campos vacíos ✓"); return; }
    e.scrollIntoView({ block: "center", behavior: "smooth" }); setTimeout(() => e.focus(), 300); e.classList.add("brilla"); setTimeout(() => e.classList.remove("brilla"), 1200);
  },
  async accion(a) { const r = await api().formulario(this.doc.id, a); if (r.error) { aviso(r.error, 3000); return; }
    Visor.recargar(r, true); aviso(a === "aplanar" ? "Listo: lo escrito ya es parte de la hoja" : "Se borró lo escrito (Ctrl+Z lo regresa)"); },
};
window.Formulario = Formulario;

/* ------------------------------------------------------------------ OCR y copiar texto (panel) */
HERRAMIENTAS.ocr = {
  titulo: "Leer texto (OCR)", boton: "Hacer buscable", trabajando: "Leyendo las páginas…",
  async armar(c, doc, extra) {
    const e = await api().ocr_estado(doc.id); this.e = e;
    c.innerHTML = `<div class="h-ahora"><span>Este PDF</span><b>${e.sin_texto ? `${e.sin_texto} de ${pl(e.total, "página")} son imagen (escaneadas)` : "Todas las páginas tienen texto"}</b></div>
      <div class="pi-resumen">${e.sin_texto ? "Se lee cada hoja escaneada y se le agrega el texto por debajo (no cambia cómo se ve). Después puedes buscar con Ctrl+F, seleccionar y copiar. Ctrl+Z lo quita; Ctrl+S lo guarda." : "Ya se puede buscar con Ctrl+F y copiar."}</div>
      ${interruptor("ocr-todas", "Volver a leer también las que ya tienen texto", false)}
      <div class="pi-et" style="margin-top:22px">COPIAR EL TEXTO DE LA PÁGINA ${(doc.pag || 0) + 1}</div>
      <button class="h-agregar" id="ocr-leer">Mostrar el texto de esta página</button>
      <textarea class="ocr-txt" id="ocr-txt" hidden readonly aria-label="Texto de la página"></textarea>
      <div class="h-enlaces" id="ocr-acc" hidden><button class="link" id="ocr-copiar">Copiar todo</button><span id="ocr-nota" class="pi-resumen" style="margin:0"></span></div>`;
    if (!e.listo) c.insertAdjacentHTML("afterbegin", '<div class="pi-nitidez borroso">Faltan los datos de idioma del OCR (carpeta tessdata).</div>');
    $("#ocr-leer").onclick = async () => {
      const b = $("#ocr-leer"); b.textContent = "Leyendo…"; b.disabled = true;
      const r = await api().texto_pagina(doc.id, doc.pag || 0); b.disabled = false; b.textContent = "Volver a mostrar";
      if (r.error) { aviso(r.error, 3500); return; }
      const t = $("#ocr-txt"); t.hidden = false; t.value = r.texto || "(La página no tiene texto)"; $("#ocr-acc").hidden = false;
      $("#ocr-nota").textContent = r.ocr ? "· leído con OCR, revisa acentos y números" : "";
      t.classList.remove("entra"); void t.offsetWidth; t.classList.add("entra");
    };
    $("#ocr-copiar").onclick = async () => { const v = $("#ocr-txt").value; let ok = false;
      try { await navigator.clipboard.writeText(v); ok = true; } catch (x) { ok = await api().copiar(v); }
      aviso(ok ? "✓ Texto copiado" : "No se pudo copiar; selecciónalo y usa Ctrl+C", 2500); };
    if (extra.copiar) setTimeout(() => $("#ocr-leer").click(), 450);
    this.revisar();
  },
  revisar() { const e = this.e; Herr.boton(e.sin_texto ? `Hacer buscable ${pl(e.sin_texto, "página")}` : "Volver a leer todo", "", !e.listo); },
  hacer: doc => api().ocr(doc.id, $("#ocr-todas").checked || !HERRAMIENTAS.ocr.e.sin_texto),
  despues(r) { r.listo = `${pl(r.leidas, "página", "leídas")}`; Visor.recargar(r, true); aviso("✓ Ya se puede buscar (Ctrl+F) y copiar. Guárdalo con Ctrl+S", 4500);
    HERRAMIENTAS.ocr.e = { sin_texto: 0, total: r.paginas, listo: true }; },
};

/* ------------------------------------------------------------------ cuadrícula para ordenar páginas (estudio) */
const CUAD = {
  titulo: "Ordenar páginas", sub: "Arrastra para cambiar el orden · clic para elegir (Ctrl o Mayús para varias)", sinPie: true, unaColumna: true,
  async armar(lado, vista) {
    if (!ACTIVO) { aviso("Primero abre un PDF"); return false; }
    this.doc = ACTIVO; this.sel = new Set();
    vista.innerHTML = `<div class="cu-barra"><span id="cu-cuenta">Nada elegido</span>
        <button class="btn suave-barra" data-a="izq">${icono("girar_izq", 15)} Girar</button><button class="btn suave-barra" data-a="der">${icono("girar_der", 15)} Girar</button>
        <button class="btn suave-barra" data-a="duplicar">Duplicar</button><button class="btn suave-barra" data-a="separar">Separar…</button>
        <button class="btn suave-barra" data-a="borrar" style="color:var(--rojo)">Borrar</button><span style="flex:1"></span>
        <button class="link" data-a="todas">Elegir todas</button><button class="link" data-a="ninguna">Ninguna</button></div>
      <div class="cu-rejilla" id="cu-rej" role="listbox" aria-multiselectable="true" aria-label="Páginas"></div>`;
    vista.querySelectorAll(".cu-barra [data-a]").forEach(b => b.onclick = () => this.accion(b.dataset.a));
    this.pintar(); return true;
  },
  pintar(flip) {
    const d = this.doc, rej = $("#cu-rej"), antes = {};
    if (flip) rej.querySelectorAll(".cu-p").forEach(e => antes[e.dataset.id] = e.getBoundingClientRect());
    rej.innerHTML = d.tamanos.map(([w, h], n) => `<div class="cu-p ${this.sel.has(n) ? "sel" : ""}" data-n="${n}" data-id="${flip && flip[n] !== undefined ? flip[n] : n}" role="option" aria-selected="${this.sel.has(n)}" tabindex="0">
        <div class="cu-img" style="aspect-ratio:${w}/${h}"><img draggable="false" loading="lazy" decoding="async" src="${URLP ? urlPagina(d, n, ANCHO_MINI) : ""}" alt=""></div><span>${n + 1}</span></div>`).join("");
    if (!URLP) rej.querySelectorAll(".cu-p").forEach(async e => { const u = await srcPagina(d, +e.dataset.n, ANCHO_MINI); if (u) e.querySelector("img").src = u; });
    if (flip) rej.querySelectorAll(".cu-p").forEach(e => { const a = antes[e.dataset.id]; if (!a) return; const b = e.getBoundingClientRect();
      e.animate([{ transform: `translate(${a.left - b.left}px,${a.top - b.top}px)` }, { transform: "none" }], { duration: 380, easing: "cubic-bezier(.2,1,.3,1)" }); });
    rej.querySelectorAll(".cu-p").forEach(e => {
      const n = +e.dataset.n;
      e.onclick = ev => { if (this.arrastro) return;
        if (ev.shiftKey && this.ultimo !== undefined) { for (let k = Math.min(this.ultimo, n); k <= Math.max(this.ultimo, n); k++) this.sel.add(k); }
        else if (ev.ctrlKey) this.sel.has(n) ? this.sel.delete(n) : this.sel.add(n);
        else { const solo = this.sel.size === 1 && this.sel.has(n); this.sel = new Set(solo ? [] : [n]); }
        this.ultimo = n; this.marcar(); };
      e.ondblclick = () => { Estudio.cerrar(); Visor.ir(n); };
      e.onpointerdown = ev => this.empezar(ev, e, n);
    });
    this.marcar();
  },
  marcar() {
    document.querySelectorAll(".cu-p").forEach(e => { const s = this.sel.has(+e.dataset.n); e.classList.toggle("sel", s); e.setAttribute("aria-selected", s); });
    const n = this.sel.size; $("#cu-cuenta").textContent = n ? `${n} página${n === 1 ? "" : "s"} elegida${n === 1 ? "" : "s"}` : `${this.doc.paginas} páginas · elige para girar, duplicar o borrar`;
    document.querySelectorAll('.cu-barra .btn').forEach(b => b.disabled = !n);
  },
  /* arrastrar (una o las elegidas) con un hueco que se abre donde van a caer */
  empezar(ev, el, n) {
    if (ev.button !== 0) return; const x0 = ev.clientX, y0 = ev.clientY; this.arrastro = false;
    const mover = e => {
      if (!this.arrastro && Math.hypot(e.clientX - x0, e.clientY - y0) < 6) return;
      if (!this.arrastro) { this.arrastro = true; if (!this.sel.has(n)) { this.sel = new Set([n]); this.marcar(); }
        this.fantasma = el.cloneNode(true); this.fantasma.className = "cu-p cu-fantasma"; if (this.sel.size > 1) this.fantasma.insertAdjacentHTML("beforeend", `<b class="cu-num">${this.sel.size}</b>`);
        document.body.appendChild(this.fantasma); document.querySelectorAll(".cu-p.sel").forEach(x => x.classList.add("levantada")); }
      this.fantasma.style.transform = `translate(${e.clientX - 60}px,${e.clientY - 80}px) rotate(-3deg)`;
      const objetivo = document.elementFromPoint(e.clientX, e.clientY), t = objetivo && objetivo.closest(".cu-p:not(.cu-fantasma)");
      document.querySelectorAll(".cu-p").forEach(x => x.classList.remove("hueco-a", "hueco-d"));
      if (t) { const r = t.getBoundingClientRect(); t.classList.add(e.clientX < r.left + r.width / 2 ? "hueco-a" : "hueco-d"); this.destino = +t.dataset.n + (e.clientX < r.left + r.width / 2 ? 0 : 1); }
    };
    const soltar = async () => {
      document.removeEventListener("pointermove", mover); document.removeEventListener("pointerup", soltar); document.removeEventListener("pointercancel", soltar);
      if (!this.arrastro) return; this.fantasma.remove(); document.querySelectorAll(".cu-p").forEach(x => x.classList.remove("hueco-a", "hueco-d", "levantada"));
      setTimeout(() => this.arrastro = false, 0);
      if (this.destino === undefined) return;
      const total = this.doc.paginas, elegidas = [...this.sel].sort((a, b) => a - b), resto = [...Array(total).keys()].filter(k => !this.sel.has(k));
      const pos = resto.filter(k => k < this.destino).length, orden = [...resto.slice(0, pos), ...elegidas, ...resto.slice(pos)];
      this.destino = undefined; if (orden.every((v, k) => v === k)) return;
      const r = await api().reordenar(this.doc.id, orden); if (r.error) { aviso(r.error); return; }
      this.sel = new Set(elegidas.map(k => orden.indexOf(k))); Visor.recargar(r); this.pintar(orden);
    };
    document.addEventListener("pointermove", mover); document.addEventListener("pointerup", soltar);
    document.addEventListener("pointercancel", soltar, { once: true });
  },
  async accion(a) {
    const ps = [...this.sel].sort((x, y) => x - y);
    if (a === "todas") { this.sel = new Set([...Array(this.doc.paginas).keys()]); this.marcar(); return; }
    if (a === "ninguna") { this.sel = new Set(); this.marcar(); return; }
    if (!ps.length) return;
    if (a === "separar") { Estudio.cerrar(); await esperar(300); await Herr.abrir("separar"); HERRAMIENTAS.separar.sel = new Set(ps); HERRAMIENTAS.separar.pintar(true); return; }
    if (a === "borrar") { const ok = await Dialogo.abrir({ titulo: `¿Borrar ${pl(ps.length, "página")}?`, texto: "Ctrl+Z las regresa.", botones: [["Cancelar", "suave", false], ["Borrar", "rojo", true]] });
      if (!ok) return; document.querySelectorAll(".cu-p.sel").forEach(e => e.classList.add("saliendo")); await esperar(240); }
    const r = await api().paginas_accion(this.doc.id, a === "izq" || a === "der" ? "girar" : a, ps, a === "izq" ? -90 : 90);
    if (r.error) { aviso(r.error, 3000); return; }
    Visor.recargar(r);
    if (a === "borrar") this.sel = new Set();
    if (a === "duplicar") this.sel = new Set(ps.map((k, j) => k + j + 1));
    this.pintar();
    if (a === "izq" || a === "der") document.querySelectorAll(".cu-p.sel .cu-img").forEach(e => e.animate([{ transform: `rotate(${a === "izq" ? 90 : -90}deg) scale(.9)` }, { transform: "none" }], { duration: 420, easing: "cubic-bezier(.2,1.3,.4,1)" }));
  },
};
ESTUDIOS.paginas = CUAD;

/* Lector PDF La Goma 10 — la parte visual. Todo lo pesado (abrir PDF, dibujar hojas, imprimir)
   lo hace Python; aquí solo se acomoda y se anima. */
"use strict";
const $ = s => document.querySelector(s);
/* 11.5: «1 hoja», «3 hojas» (en vez de «hoja(s)») */
const pl = (n, uno, adj) => +n === 1 ? `${n} ${uno}${adj ? " " + adj.replace(/s$/, "") : ""}` : `${n} ${uno}s${adj ? " " + adj : ""}`;
window.pl = pl;
/* 10.7.1: diagnóstico de arranque (Ctrl+Mayús+D). Mide los primeros 3 minutos: cuánto tardan las llamadas a
   Python y cuántas veces se trabó la ventana (tareas largas del navegador). No cambia nada de lo que hace el programa. */
const Diag = { marcas: {}, lentas: [], largas: { n: 0, ms: 0, max: 0 }, proxy: null, _a: null,
  marca(k) { this.marcas[k] = Date.now(); } };
try {
  new PerformanceObserver(l => { if (performance.now() > 180000) return;
    for (const e of l.getEntries()) { Diag.largas.n++; Diag.largas.ms += e.duration; Diag.largas.max = Math.max(Diag.largas.max, e.duration); } })
    .observe({ type: "longtask", buffered: true });
} catch (e) { /* sin PerformanceObserver: no se mide */ }
/* 10.7.2: sin movimiento (Animaciones apagado o modo ligero): los efectos hechos con JavaScript saltan al final */
const quieto = () => document.body.classList.contains("sin-anim") || document.documentElement.classList.contains("ligero");
const api = () => {
  const a = window.pywebview.api;
  if (Diag._a !== a) {
    Diag._a = a;
    Diag.proxy = new Proxy(a, { get(o, k) {
      const f = o[k]; if (typeof f !== "function") return f;
      return (...args) => {
        const t = performance.now(), p = f.apply(o, args);
        if (p && p.then && t < 180000) p.then(() => { const d = performance.now() - t;
          if (d > 300 && Diag.lentas.length < 40) Diag.lentas.push([String(k), Math.round(d), Math.round(t / 100) / 10]); }, () => {});
        return p;
      };
    } });
  }
  return Diag.proxy;
};
const esperar = ms => new Promise(r => setTimeout(r, ms));

/* ------------------------------------------------------------------ íconos (trazos sencillos) */
const ICONOS = {
  imprimir: '<path d="M7 9V4h10v5"/><rect x="4" y="9" width="16" height="8" rx="2"/><path d="M7 14h10v6H7z"/>',
  copiar: '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2"/>',
  word: '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M8.5 12l1.3 5 1.7-4 1.7 4 1.3-5"/>',
  imagen: '<rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="9" cy="10" r="1.8"/><path d="M21 16l-5-5-8 8"/>',
  unir: '<path d="M8 4v6a4 4 0 0 0 4 4 4 4 0 0 1 4 4v2M16 4v6a4 4 0 0 1-2 3.5"/><path d="M5 7l3-3 3 3M13 7l3-3 3 3"/>',
  dividir: '<path d="M12 3v18"/><rect x="3" y="6" width="6" height="12" rx="1.5"/><rect x="15" y="6" width="6" height="12" rx="1.5"/>',
  comprimir: '<path d="M4 14h6v6M20 10h-6V4M14 10l7-7M3 21l7-7"/>',
  folleto: '<path d="M3 5l9 2 9-2v14l-9 2-9-2z"/><path d="M12 7v14"/>',
  ajustar: '<rect x="4" y="4" width="16" height="16" rx="2"/><path d="M9 4v16M4 9h16"/>',
  firma: '<path d="M3 17c3 0 4-8 6-8s0 8 3 8 3-4 5-4 2 3 4 3"/><path d="M3 21h18"/>',
  candado: '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
  candado_abierto: '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 7.5-2"/>',
  archivo: '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/>',
  casa: '<path d="M4 11l8-7 8 7v9H4z"/><path d="M10 20v-6h4v6"/>',
  ventana: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18"/>',
};
const COLORES = { exportar: ["#FFE1E4", "#D8404C"], organizar: ["#E3F0FF", "#2E6FD8"], comentar: ["#FFF2D6", "#C98A12"],
  firmar: ["#E6F7EE", "#1E8F5A"], ocr: ["#EEE6FF", "#6D4AE0"] };
const svg = n => `<svg viewBox="0 0 24 24">${ICONOS[n] || ICONOS.archivo}</svg>`;
const ico = (n, color) => { const [f, t] = COLORES[color] || COLORES.ocr;
  return `<span class="ico" style="background:${f};color:${t}">${svg(n)}</span>`; };
const esc = t => String(t).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

/* ------------------------------------------------------------------ estado */
let DATOS = null;
const DOCS = [];          // {id, nombre, ruta, paginas, tamanos, impreso, zoom, modo, pag, scroll}
let ACTIVO = null;        // documento activo, o null = Inicio

/* 10.3: si la impresora elegida es de etiquetas (Brother QL, Zebra, Dymo…), se avisa junto a ella */
function avisoEtiquetas(sel, imp, es, papel) {
  const caja = sel.closest(".pi-impresora") || sel.parentElement;
  let n = caja.nextElementSibling && caja.nextElementSibling.classList.contains("pi-etiqueta") ? caja.nextElementSibling : null;
  if (!es) { if (n) n.remove(); return; }
  if (!n) { n = document.createElement("div"); n.className = "pi-nitidez medio pi-etiqueta"; caja.after(n); }
  n.textContent = `«${imp}» es de etiquetas: ${/Igual que el documento/.test(papel || "") ? "usa el tamaño del documento." : "una hoja Carta sale reducida al ancho de la etiqueta. Para documentos elige otra impresora."}`;
}
window.avisoEtiquetas = avisoEtiquetas;

function aviso(t, ms = 2600) {
  const a = $("#aviso"); a.textContent = t; a.classList.remove("con-accion"); a.classList.add("ver");
  clearTimeout(aviso._t); aviso._t = setTimeout(() => a.classList.remove("ver"), ms);
}
/* 11.0.9: pantalla completa con F11 (o desde el menú ⋯) */
async function pantallaCompleta() {
  try { const r = await api().pantalla_completa(); if (r.error) { aviso(r.error); return; }
    aviso(r.completa ? "Pantalla completa · F11 para salir" : "Saliste de la pantalla completa", 2600); } catch (e) { /* nada */ }
}

/* 11.0.8: prueba de «forzar la tarjeta de video»: si en 20 s no confirman (ventana negra), se quita sola */
function pruebaGpu() {
  const velo = document.createElement("div"); velo.className = "velo dlg-velo";
  const acel = window.Rendimiento && !Rendimiento.soft;
  velo.innerHTML = `<div class="dlg vidrio"><div class="tit dlg-tit">¿Se ve bien la ventana?</div>
    <div class="dlg-txt">${acel ? "Edge ya está usando la tarjeta de video." : "Edge sigue sin poder usar la tarjeta de video; puedes quitar la prueba."}<br>Si se ve bien, déjalo así. Si no eliges nada, en <b id="gpu-cuenta">20</b> segundos regresa solo a como estaba.</div>
    <div class="dlg-botones"><button class="btn suave" data-a="no">Regresar como estaba</button><button class="btn rojo" data-a="si">Se ve bien, dejarlo</button></div></div>`;
  document.body.appendChild(velo);
  let n = 20; const t = setInterval(() => { n--; const c = $("#gpu-cuenta"); if (c) c.textContent = n;
    if (n <= 0) { clearInterval(t); api().gpu_revertir(true); } }, 1000);
  velo.querySelector('[data-a="si"]').onclick = async () => { clearInterval(t); await api().gpu_confirmar(); velo.remove(); aviso("✓ Se queda con la tarjeta de video forzada", 3500); };
  velo.querySelector('[data-a="no"]').onclick = () => { clearInterval(t); velo.remove(); api().gpu_revertir(true); };
}

/* 11.0.3: aviso con un botón (p. ej. «Deshacer») */
function avisoAccion(t, etiqueta, fn, ms = 8000) {
  const a = $("#aviso"); a.innerHTML = `<span>${esc(t)}</span> · <button class="aviso-btn">${esc(etiqueta)}</button>`;
  a.classList.add("ver", "con-accion");
  a.querySelector(".aviso-btn").onclick = () => { clearTimeout(aviso._t); a.classList.remove("ver", "con-accion"); fn(); };
  clearTimeout(aviso._t); aviso._t = setTimeout(() => a.classList.remove("ver", "con-accion"), ms);
}

/* ------------------------------------------------------------------ tema claro / oscuro (beta 7) */
const Tema = { elegido: "auto", actual: "claro", horas: [7, 19] };   // 11.0: horas de «Según la hora»
/* 10.7: color de acento y fondo del visor (Configuración › Apariencia) */
function aplicarColores(acento, fondo) {
  const r = document.documentElement;
  if (acento !== undefined) r.dataset.acento = acento || "morado";
  if (fondo !== undefined) r.dataset.fondoVisor = fondo || "crema";
}
function aplicarTema(t, animar) {
  Tema.elegido = t || "auto";
  const h = new Date().getHours();
  const [hd, hn] = Tema.horas, deDia = hd <= hn ? (h >= hd && h < hn) : (h >= hd || h < hn);
  const oscuro = t === "oscuro" || (t === "hora" && !deDia) || ((!t || t === "auto") && matchMedia("(prefers-color-scheme: dark)").matches);
  const nuevo = oscuro ? "oscuro" : "claro";
  if (nuevo === Tema.actual && document.documentElement.dataset.tema === nuevo) return;
  if (animar) { document.body.classList.add("cambiando-tema"); setTimeout(() => document.body.classList.remove("cambiando-tema"), 650); }
  Tema.actual = nuevo; document.documentElement.dataset.tema = nuevo;
  if (window.Cristal) Cristal.rehacer();
  if (oscuro) document.documentElement.style.removeProperty("--tono");
}
matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => { if (Tema.elegido === "auto") aplicarTema("auto", true); });
setInterval(() => { if (Tema.elegido === "hora") aplicarTema("hora", true); }, 60000);
window.aplicarTema = aplicarTema;

/* ------------------------------------------------------------------ inicio */
async function cargarInicio() {
  DATOS = await api().datos_inicio();
  Diag.marca("datos");
  const d = DATOS;
  aplicarColores(d.acento, d.fondo_visor);
  if (d.hora_dia !== undefined) Tema.horas = [d.hora_dia, d.hora_noche];
  document.body.classList.toggle("sin-minis", d.miniaturas === false);
  aplicarTema(d.tema, false); document.body.classList.toggle("sin-anim", d.animaciones === false);
  Cristal.decidir(d.cristal !== false);
  if (d.tono && Tema.actual !== "oscuro") document.documentElement.style.setProperty("--tono", d.tono);
  $("#saludo").textContent = d.temporada ? `${d.saludo}. ${d.temporada.saludo}${/[!?.]$/.test(d.temporada.saludo) ? "" : "."}` : `${d.saludo}.`;
  $("#saludo").style.fontSize = $("#saludo").textContent.length > 40 ? "30px" : "";
  $("#fecha").textContent = d.fecha;
  const lt = $("#linea-temporada");
  if (d.temporada) { lt.hidden = false; lt.textContent = "✦ " + d.temporada.linea; } else lt.hidden = true;
  const tot = d.hoy.color + d.hoy.bn;
  $("#t-total").textContent = tot; $("#t-color").textContent = d.hoy.color; $("#t-bn").textContent = d.hoy.bn;
  $("#t-trab").textContent = d.hoy.trabajos; $("#t-conv").textContent = d.hoy.convertidos;
  pintarHoyExtra(d, tot);
  $("#acciones").innerHTML = d.acciones.map((a, i) => `
    <button class="accion vidrio aparece" data-clave="${a.clave}" title="${esc(a.desc)}" style="transition-delay:${80 + i * 45}ms">
      ${ico(a.icono, a.color)}${a.tecla ? `<span class="k" title="${esc(a.tecla)}">${esc(teclaCorta(a.tecla))}</span>` : ""}
      <div class="n">${esc(a.nombre)}</div><div class="d">${esc(a.desc)}</div></button>`).join("");
  document.querySelectorAll(".accion").forEach(b => b.onclick = () => hacerTarea(b.dataset.clave));
  pintarRecientes(d.recientes);
  requestAnimationFrame(() => document.body.classList.add("listo"));
  Temporada.iniciar(d.temporada);
}

/* 11.4: «Hoy» con barrita (color contra B/N), comparación con ayer y la semana; dibujo cuando aún no hay nada */
function pintarHoyExtra(d, tot) {
  const t = document.querySelector(".ticket"); if (!t) return;
  let x = $("#t-extra"); if (!x) { x = document.createElement("div"); x.id = "t-extra"; t.querySelector(".grande").after(x); }
  t.classList.toggle("vacio", !tot);
  if (!tot) { x.innerHTML = estadoVacio("vacio", "Aún no imprimes nada hoy", "Aquí verás las hojas a color y en blanco y negro."); return; }
  const pc = Math.round(100 * d.hoy.color / tot), dif = tot - (d.ayer || 0), sem = d.semana || [], max = Math.max(1, ...sem.map(v => v[1]));
  x.innerHTML = `${d.ayer || dif ? `<div class="t-ayer ${dif < 0 ? "menos" : ""}">${dif >= 0 ? "▲" : "▼"} ${Math.abs(dif)} hoja${Math.abs(dif) === 1 ? "" : "s"} ${dif >= 0 ? "más" : "menos"} que ayer</div>` : ""}
    <div class="t-barra" title="${d.hoy.color} a color · ${d.hoy.bn} en blanco y negro"><i style="width:${pc}%"></i><i style="width:${100 - pc}%"></i></div>
    <div class="t-ley"><span class="c">Color ${d.hoy.color}</span><span class="b">B/N ${d.hoy.bn}</span></div>
    ${sem.length ? `<div class="t-semana">${sem.map(([n, v]) => `<div title="${v} hojas"><i class="${n === "hoy" ? "hoy" : ""}" style="height:${Math.max(4, 100 * v / max)}%"></i><small>${n}</small></div>`).join("")}</div>` : ""}`;
}

function pintarRecientes(rec) {
  const c = $("#recientes");
  $("#rec-borrar").hidden = !rec.length;
  if (!rec.length) { c.innerHTML = estadoVacio("buscar", "Aquí verás los últimos archivos que abras", "Para empezar, suelta un archivo arriba o búscalo en tu computadora.",
      '<button class="link" onclick="abrirDialogo()">Buscar un archivo…</button>'); c.classList.add("sin-rec"); return; }
  c.classList.remove("sin-rec");
  c.innerHTML = rec.map((r, i) => `
    <button class="reciente ${r.existe ? "" : "no"}" data-i="${i}" title="${esc(r.ruta)}">
      <div class="hoja"><img data-ruta="${esc(r.ruta)}" alt=""></div>
      <div class="n">${esc(r.nombre)}</div><div class="m">${r.existe ? cuando(r.t) : "Ya no está en esa carpeta"}</div></button>`).join("");
  c.querySelectorAll(".reciente").forEach(b => b.onclick = () => {
    const r = rec[+b.dataset.i];
    if (!r.existe) { aviso("Ese archivo ya no está ahí (lo movieron o lo borraron)"); return; }
    abrirRutas([r.ruta]);
  });
  c.querySelectorAll(".reciente").forEach(b => b.oncontextmenu = e => {      // 11.0.3: quitar uno solo
    e.preventDefault(); const r = rec[+b.dataset.i];
    menuReciente(e.clientX, e.clientY, async () => {
      const res = await api().quitar_reciente(r.ruta); if (res.error) { aviso(res.error); return; }
      pintarRecientes(res.recientes); aviso(`Se quitó «${r.nombre}» de la lista`);
    });
  });
  recientesUnRenglon();
  (async () => { for (const img of c.querySelectorAll("img")) {      // una por una, sin trabar nada
    const url = await api().miniatura_archivo(img.dataset.ruta);
    if (url) img.src = url; else img.parentNode.innerHTML = `<div style="margin-top:70px">${svg("archivo")}</div>`;
  } })();
}
/* 11.0.3: solo los recientes que caben en un renglón (el Inicio se ve más limpio) */
function recientesUnRenglon() {
  const cs = [...$("#recientes").querySelectorAll(".reciente")]; if (!cs.length) return;
  cs.forEach(x => x.hidden = false);
  const top = cs[0].offsetTop; cs.forEach(x => { if (x.offsetTop > top + 4) x.hidden = true; });
}
window.addEventListener("resize", () => { clearTimeout(recientesUnRenglon._t); recientesUnRenglon._t = setTimeout(recientesUnRenglon, 150); });
function menuReciente(x, y, alQuitar) {
  let m = $("#menu-rec");
  if (!m) { m = document.createElement("div"); m.id = "menu-rec"; m.className = "menu vidrio"; document.body.appendChild(m);
    document.addEventListener("click", () => { m.hidden = true; }); document.addEventListener("keydown", e => { if (e.key === "Escape") m.hidden = true; }); }
  m.innerHTML = '<button data-a="quitar">Quitar de la lista</button>';
  m.style.left = Math.min(x, innerWidth - 220) + "px"; m.style.top = Math.min(y, innerHeight - 60) + "px"; m.style.right = "auto"; m.hidden = false;
  m.querySelector("button").onclick = e => { e.stopPropagation(); m.hidden = true; alQuitar(); };
}
$("#rec-borrar").onclick = async () => {
  await api().borrar_recientes(true); pintarRecientes([]);
  avisoAccion("Se borraron los recientes", "Deshacer", async () => {
    const r = await api().deshacer_recientes(); if (r.error) { aviso(r.error); return; }
    pintarRecientes(r.recientes); aviso("Se recuperó la lista", 1800);
  }, 8000);
};

function cuando(t) {
  if (!t) return "";
  const s = Date.now() / 1000 - t;
  if (s < 3600) return "Hace un rato"; if (s < 86400) return "Hoy";
  if (s < 172800) return "Ayer"; return `Hace ${Math.floor(s / 86400)} días`;
}

/* ------------------------------------------------------------------ tareas */
async function hacerTarea(clave) {
  // 10.6: sin documento abierto, Imprimir / Folleto / Póster primero piden el archivo (ya no abren el modo clásico)
  if (["imprimir", "folleto", "poster"].includes(clave) && !ACTIVO) { await abrirDialogo(); if (!ACTIVO) return; }
  if (clave === "imprimir" && ACTIVO) { if (Herr.abierto) Herr.cerrar(true); Impresion.abrir(); return; }    // beta 2
  if ((clave === "folleto" || clave === "poster") && ACTIVO) {                                            // beta 4
    if (Herr.abierto) Herr.cerrar(true);
    if (Impresion.abierto) { Impresion.o.modo = clave; Impresion.marcarSeg(document.querySelector('.seg[data-campo="modo"]'), clave);
      Impresion.cambioForma(); Impresion.preparar(0); }
    else { Impresion.forma = clave; Impresion.abrir(); }
    return;
  }
  if (Herr.tiene(clave)) { Herr.abrir(clave); return; }                                                   // beta 3
  if (["fotosdoc", "credencial", "config", "historial", "paginas", "guia"].includes(clave)) { Estudio.abrir(clave); return; }  // beta 6-7
  aviso("Esa tarea no está disponible", 3000);              // 11.0: ya no hay modo clásico
}

/* ------------------------------------------------------------------ pestañas */
/* 11.4: vista previa de la pestaña al pasar el mouse */
const PestVista = {
  _t: 0, el: null,
  ver(p) {
    clearTimeout(this._t);
    this._t = setTimeout(() => {
      const d = DOCS.find(x => x.id === +p.dataset.id); if (!d) return;
      if (!this.el) { this.el = document.createElement("div"); this.el.className = "pest-vista"; document.body.appendChild(this.el); }
      const [w, h] = (d.tamanos && d.tamanos[0]) || [612, 792], n = (d.tamanos || []).length || 1;
      const pap = Math.abs(w - 612) < 6 && Math.abs(h - 792) < 6 ? "Carta" : Math.abs(w - 612) < 6 && Math.abs(h - 1008) < 6 ? "Oficio"
        : Math.abs(w - 595) < 6 && Math.abs(h - 842) < 6 ? "A4" : `${Math.round(w / 72 * 2.54)} × ${Math.round(h / 72 * 2.54)} cm`;
      this.el.innerHTML = `${URLP ? `<div class="pv-img"><img src="${urlPagina(d, 0, 260)}" alt=""></div>` : ""}<b>${esc(d.nombre)}</b>
        <small>${n} página${n === 1 ? "" : "s"} · ${pap}${d.modificado ? " · <span class=\"pv-mod\">sin guardar</span>" : ""}</small><small class="pv-ruta">${esc(d.ruta || "")}</small>`;
      const r = p.getBoundingClientRect();
      this.el.style.left = `${Math.min(r.left, innerWidth - 260)}px`; this.el.style.top = `${r.bottom + 8}px`;
      this.el.classList.add("ver");
    }, 450);
  },
  ocultar(ya) { clearTimeout(this._t); if (this.el) this.el.classList.remove("ver"); },
};

function pintarPestanas() {
  $("#pestanas").innerHTML = DOCS.map(d => `
    <button class="pest ${d === ACTIVO ? "activa" : ""}" data-id="${d.id}">
      ${URLP ? `<img class="pest-mini" src="${urlPagina(d, 0, 48)}" alt="" decoding="async">` : ""}${d.impreso ? '<span class="ok" title="Ya se imprimió hoy">✓</span>' : ""}
      <span>${esc(d.nombre)}</span>${d.modificado ? '<span class="punto" title="Cambios sin guardar"></span>' : ""}<span class="x" data-cerrar="${d.id}" title="Cerrar (Ctrl+W)">×</span></button>`).join("");
  document.querySelectorAll(".pest").forEach(p => { p.onmouseenter = () => PestVista.ver(p); p.onmouseleave = () => PestVista.ocultar(); });
  document.querySelectorAll(".pest").forEach(p => p.onclick = e => { PestVista.ocultar(true);
    const id = +p.dataset.id;
    if (e.target.dataset.cerrar) { cerrarDoc(id); return; }
    mostrar(DOCS.find(d => d.id === id));
  });
  $("#btn-imprimir").hidden = !ACTIVO;
  const g = $("#btn-guardar"); const ver = !!(ACTIVO && ACTIVO.modificado);
  if (ver && g.hidden) { g.hidden = false; g.classList.remove("pop"); void g.offsetWidth; g.classList.add("pop"); }
  else if (!ver) g.hidden = true;
}

function mostrar(doc) {
  if (Estudio.abierto) Estudio.cerrar();
  if (Impresion.abierto) Impresion.cerrar(true);
  if (Herr.abierto && !(Herr.abierto === "juntar" && !doc)) Herr.cerrar(true);
  if (ACTIVO) ACTIVO.scroll = $("#hojas").scrollTop;
  ACTIVO = doc || null;
  $("#inicio").classList.toggle("activa", !ACTIVO);
  $("#visor").classList.toggle("activa", !!ACTIVO);
  document.body.classList.toggle("en-visor", !!ACTIVO);
  pintarPestanas();
  if (ACTIVO) Visor.cargar(ACTIVO); else { Temporada.volver(); cargarInicio(); }
}

function nuevoDocumento(info) {
  let d = DOCS.find(x => x.id === info.id);
  if (!d) { d = Object.assign({ modo: (DATOS && DATOS.zoom_inicial) || "ancho", zoom: 1, pag: 0, scroll: 0 }, info); DOCS.push(d); }
  mostrar(d); return d;
}
window.nuevoDocumento = nuevoDocumento;

async function abrirConClave(info) {
  let r = info;
  while (r && r.clave) {
    const c = await Dialogo.clave(r.nombre, r.mal);
    if (c === null || c === undefined) return null;
    r = await api().abrir(r.ruta, c);
  }
  return r;
}

async function abrirRutas(rutas) {
  if (Estudio.abierto && Estudio.recibir(rutas)) return;          // fotos soltadas en el estudio
  if (Herr.abierto === "varios" && !Herr.ocupado) {                  // b11.3: soltados en «Imprimir varios»
    const nuevos = []; for (const r of rutas) nuevos.push(await api().info_para_imprimir(r));
    HERRAMIENTAS.varios.agregar(nuevos); aviso(`Se agregaron ${pl(nuevos.length, "archivo")} a la lista`, 1800); return;
  }
  let ultimo = null; const words = [];
  for (const r of rutas) {
    let info = await api().abrir(r);
    if (info.word) { words.push(info.ruta); continue; }
    if (info.clave) { info = await abrirConClave(info); if (!info) continue; }
    if (info.error) { errorAbrir(info.nombre, info.error); continue; }
    let d = DOCS.find(x => x.id === info.id);
    if (!d) { d = Object.assign({ modo: (DATOS && DATOS.zoom_inicial) || "ancho", zoom: 1, pag: 0, scroll: 0 }, info); DOCS.push(d); if (window.alAbrir) setTimeout(() => alAbrir(d), 0); }
    ultimo = d;
  }
  if (ultimo) mostrar(ultimo);
  if (words.length) Herr.abrir("convertir", { rutas: words });      // Word: se convierte en el panel
}
window.abrirRutas = abrirRutas;

async function abrirDialogo() {
  const res = await api().abrir_dialogo();
  if (!res || !res.length) return;
  for (let k = 0; k < res.length; k++) {
    if (res[k].clave) { const r2 = await abrirConClave(res[k]); if (!r2) { res[k] = {}; continue; } res[k] = r2; }
  }
  for (const info of res) {
    if (!info.id && !info.error) continue;
    if (info.error) { errorAbrir(info.nombre, info.error); continue; }
    if (info.word) { Herr.abrir("convertir", { rutas: [info.ruta] }); continue; }
    if (!DOCS.find(x => x.id === info.id)) { const d = Object.assign({ modo: (DATOS && DATOS.zoom_inicial) || "ancho", zoom: 1, pag: 0, scroll: 0 }, info); DOCS.push(d);
      if (window.alAbrir) setTimeout(() => alAbrir(d), 0); }
  }
  const ult = res.filter(r => r.id).pop();
  if (ult) mostrar(DOCS.find(d => d.id === ult.id));
}

async function cerrarDoc(id) {
  const i = DOCS.findIndex(d => d.id === id);
  if (i < 0) return;
  if (DOCS[i].modificado) {
    const r = await Dialogo.abrir({ titulo: "¿Guardar los cambios?", texto: `«${esc(DOCS[i].nombre)}» tiene cambios sin guardar.`,
      botones: [["Cancelar", "suave", "c"], ["No guardar", "suave", "n"], ["Guardar", "rojo", "g"]] });
    if (r === "c" || r === undefined) return;
    if (r === "g") { const ok = await guardar(DOCS[i]); if (!ok) return; }
  }
  const [d] = DOCS.splice(i, 1);
  api().cerrar(d.id);
  if (ACTIVO === d) { ACTIVO = null; mostrar(DOCS[Math.min(i, DOCS.length - 1)] || null); }
  else pintarPestanas();
}

/* ------------------------------------------------------------------ guardar y deshacer (beta 3) */
async function guardar(doc, como) {
  doc = doc || ACTIVO; if (!doc) return false;
  const r = await api().guardar(doc.id, !!como);
  if (r.cancelado) return false;
  if (r.error) { aviso(r.error, 5000); return false; }
  Object.assign(doc, { nombre: r.nombre, ruta: r.ruta, modificado: false, deshacer: 0 });
  pintarPestanas(); aviso(`✓ Guardado: ${r.nombre}`); return true;
}
async function deshacer() {
  if (!ACTIVO) return;
  const r = await api().deshacer(ACTIVO.id);
  if (r.error) { aviso(r.error); return; }
  Visor.recargar(r, true); aviso("Se deshizo el último cambio", 1600);
}
async function editarPagina(accion, n, extra) {
  const d = ACTIVO; if (!d) return;
  const r = extra === undefined ? await api()[accion](d.id, n) : await api()[accion](d.id, n, extra);
  if (r.error) { aviso(r.error, 3500); return; }
  Visor.recargar(r, accion === "girar" ? n : true);
}

/* ------------------------------------------------------------------ páginas como imágenes (beta 9) */
let URLP = null;                    // servidor local de páginas (http://127.0.0.1:…/clave)
const ANCHO_MINI = 184;
const urlPagina = (doc, n, ancho) => `${URLP}/p/${doc.id}/${n}/${ancho}/${doc.version || 0}.jpg`;
function cargarImagen(src) {
  return new Promise(ok => { const im = new Image(); im.decoding = "async"; im.onload = () => ok(src); im.onerror = () => ok(null); im.src = src; });
}
async function srcPagina(doc, n, ancho) {          // con servidor: la URL ya decodificada; sin él: el texto de antes
  if (URLP) return cargarImagen(urlPagina(doc, n, ancho));
  return api().pagina(doc.id, n, ancho);
}
window.srcPagina = srcPagina;

/* ------------------------------------------------------------------ visor */
const Visor = {
  doc: null, obs: null, obsMini: null, gen: 0,
  cargar(doc) {
    this.doc = doc; this.gen++;
    const hojas = $("#hojas"), minis = $("#miniaturas");
    hojas.innerHTML = ""; minis.innerHTML = "";
    if (this.obs) this.obs.disconnect(); if (this.obsMini) this.obsMini.disconnect();
    const gen = this.gen;
    this.cola = []; this.activos = 0;
    this.obs = new IntersectionObserver(() => this.planificar(), { root: hojas, rootMargin: "800px 0px" });
    // miniaturas: solo las que se ven (y van después de las páginas grandes)
    this.obsMini = new IntersectionObserver(es => es.forEach(async e => {
      if (!e.isIntersecting || e.target.dataset.ya) return;
      e.target.dataset.ya = 1; this.obsMini.unobserve(e.target);
      if (URLP) { await esperar(this.cola.length ? 120 : 0);
        if (gen === this.gen) e.target.insertAdjacentHTML("afterbegin", `<img src="${urlPagina(doc, +e.target.dataset.n, ANCHO_MINI)}" decoding="async" fetchpriority="low">`); return; }
      const url = await api().pagina(doc.id, +e.target.dataset.n, ANCHO_MINI);
      if (url && gen === this.gen) e.target.insertAdjacentHTML("afterbegin", `<img src="${url}">`);
    }), { root: minis, rootMargin: "300px 0px" });
    doc.tamanos.forEach(([w, h], n) => {
      const p = document.createElement("div");
      p.className = "pag-hoja"; p.dataset.n = n; p.innerHTML = "<img>";
      hojas.appendChild(p); this.obs.observe(p);
      const m = document.createElement("div");
      m.className = "mini"; m.dataset.n = n; m.style.aspectRatio = `${w}/${h}`;
      m.onclick = e => { if (!e.target.closest(".mini-h")) this.ir(n); };
      m.draggable = true;
      const et = document.createElement("div"); et.className = "mini-n"; et.textContent = n + 1;
      const caja = document.createElement("div"); caja.className = "mini-caja"; caja.dataset.n = n;
      caja.innerHTML = `<div class="mini-h"><button data-h="izq" title="Girar a la izquierda">${icono("girar_izq", 15)}</button><button data-h="der" title="Girar a la derecha">${icono("girar_der", 15)}</button><button data-h="borrar" title="Borrar esta página">${icono("basura", 15)}</button></div>`;
      caja.prepend(m); caja.appendChild(et);
      minis.appendChild(caja); this.obsMini.observe(m);
    });
    this.arrastreMinis(minis);
    $("#p-tot").textContent = `de ${doc.paginas}`;
    const imp = $("#impreso");
    imp.hidden = !doc.impreso;
    if (doc.impreso) imp.textContent = `✓ Impreso hoy ${doc.impreso[1] || ""}`;
    this.medir(false);
    hojas.scrollTop = doc.scroll || 0;
    this.alMover();
    if (Buscar.abierto) { if (Buscar.doc === doc) Buscar.pintar(); else Buscar.cerrar(); }
    Anotar.cerrarEditor(); Formulario.pintar(doc); Anotar.pintarNotas();          // beta 10
  },
  ancho() { return $("#hojas").clientWidth - 60; },
  recargar(info, animar) {
    const d = DOCS.find(x => x.id === info.id); if (!d) return;
    const mismas = d === this.doc && info.paginas === d.paginas && $("#hojas").children.length === info.paginas;   // b11.2
    const pos = d === this.doc ? this.posicion() : null;
    Object.assign(d, { paginas: info.paginas, tamanos: info.tamanos, modificado: info.modificado, version: info.version,
      deshacer: info.deshacer, nombre: info.nombre, ruta: info.ruta, cifrado: info.cifrado, formulario: info.formulario });
    d.pag = Math.min(d.pag || 0, d.paginas - 1);
    if (info.formulario !== undefined) d.formulario = info.formulario;
    pintarPestanas();
    if (d !== this.doc) return;
    if (mismas) this.refrescar(d, typeof animar === "number" ? animar : null, pos);
    else { this.cargar(d); if (pos) this.irA([Math.min(pos[0], d.paginas - 1), pos[1]]); }
    if (Buscar.abierto && Buscar.texto) Buscar.buscar(Buscar.texto);
    if (animar !== undefined && animar !== false) {
      const sel = typeof animar === "number" ? `.pag-hoja[data-n="${animar}"], .mini[data-n="${animar}"]` : ".pag-hoja, .mini";
      document.querySelectorAll(sel).forEach(e => { e.classList.remove("recien"); void e.offsetWidth; e.classList.add("recien"); });
    }
  },
  /* b11.2: mismo número de páginas (resaltar, nota, girar, formulario, OCR…) → no se vuelve a armar el
     visor: solo se piden otra vez las imágenes que cambiaron, y la vieja se queda hasta que llega la nueva */
  refrescar(d, n, pos) {
    const hojas = $("#hojas"), minis = $("#miniaturas");
    d.tamanos.forEach(([w, h], k) => { const m = minis.querySelector(`.mini[data-n="${k}"]`); if (m) m.style.aspectRatio = `${w}/${h}`; });
    const toca = k => n === null || k === n;
    for (const p of hojas.children) if (toca(+p.dataset.n)) { delete p.dataset.ancho; delete p.dataset.pidiendo; }
    minis.querySelectorAll(".mini").forEach(m => { const k = +m.dataset.n, img = m.querySelector("img");
      if (img && toca(k)) img.src = URLP ? urlPagina(d, k, ANCHO_MINI) : img.src; });
    if (!URLP) minis.querySelectorAll(".mini").forEach(async m => { const k = +m.dataset.n, img = m.querySelector("img");
      if (img && toca(k)) { const u = await api().pagina(d.id, k, ANCHO_MINI); if (u) img.src = u; } });
    this.medir(false); if (pos) this.irA(pos);
    this.planificar();
    Anotar.cerrarEditor(); Formulario.pintar(d); Anotar.pintarNotas();
  },
  arrastreMinis(minis) {
    let origen = null;
    minis.querySelectorAll(".mini-caja").forEach(c => {
      c.querySelectorAll(".mini-h button").forEach(b => b.onclick = async e => {
        e.stopPropagation(); const n = +c.dataset.n;
        if (b.dataset.h === "borrar") {
          if (this.doc.paginas <= 1) { aviso("El PDF debe conservar al menos una página"); return; }
          c.classList.add("saliendo"); await esperar(220); editarPagina("borrar", n);
        } else editarPagina("girar", n, b.dataset.h === "der" ? 90 : -90);
      });
      const m = c.querySelector(".mini");
      m.ondragstart = e => { origen = +c.dataset.n; c.classList.add("arrastrando"); e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", "p"); };
      m.ondragend = () => { c.classList.remove("arrastrando"); minis.querySelectorAll(".mini-caja").forEach(x => x.classList.remove("hueco-a", "hueco-d")); };
      c.ondragover = e => { if (origen === null) return; e.preventDefault(); e.stopPropagation();
        const r = c.getBoundingClientRect(), arriba = e.clientY < r.top + r.height / 2;
        minis.querySelectorAll(".mini-caja").forEach(x => x.classList.remove("hueco-a", "hueco-d"));
        if (+c.dataset.n !== origen) c.classList.add(arriba ? "hueco-a" : "hueco-d"); };
      c.ondrop = e => { if (origen === null) return; e.preventDefault(); e.stopPropagation();
        const r = c.getBoundingClientRect(); let destino = +c.dataset.n + (e.clientY < r.top + r.height / 2 ? 0 : 1);
        if (destino > origen) destino--; const o = origen; origen = null;
        if (destino !== o) editarPagina("mover", o, destino); };
    });
  },
  escala() {
    const d = this.doc, maxW = Math.max(...d.tamanos.map(t => t[0]));
    if (d.modo === "ancho") return Math.min(4, Math.min(this.ancho(), 1000) / maxW);
    if (d.modo === "pagina") {
      const [w, h] = d.tamanos[d.pag] || d.tamanos[0];
      return Math.min(this.ancho() / w, ($("#hojas").clientHeight - 130) / h);
    }
    return d.zoom;
  },
  medir(guardarPos = true) {
    const d = this.doc; if (!d) return;
    const hojas = $("#hojas"), antes = guardarPos ? this.posicion() : null;
    const z = this.escala(); d.zoomReal = z;
    hojas.querySelectorAll(".pag-hoja").forEach(p => {
      const [w, h] = d.tamanos[+p.dataset.n];
      p.style.width = `${Math.round(w * z)}px`; p.style.height = `${Math.round(h * z)}px`;
    });
    this.planificar();
    $("#z-val").textContent = `${Math.round(z * 100 / 1.333)}%`;       // 100% = tamaño real en pantalla
    if (antes) this.irA(antes);
  },
  redibujarSiVisible() { this.planificar(); },
  /* beta 9: fila con prioridad. Primero la página que estás viendo, luego las de al lado; lo que dejaste
     atrás se salta. Cada página muestra primero su versión chiquita (borrosa) y luego la nítida. Las que
     quedan lejos sueltan su imagen (se vuelven a pedir al instante desde la caché si regresas). */
  planificar() {
    if (this._plan) return;
    this._plan = requestAnimationFrame(() => {
      this._plan = null; const hojas = $("#hojas"); if (!this.doc || !hojas.children.length) return;
      const alto = hojas.clientHeight, centro = hojas.scrollTop + alto / 2, dpr = Math.min(window.devicePixelRatio || 1, Rendimiento.ligero ? 1 : 3);
      const lista = [];
      for (const p of hojas.children) {
        const top = p.offsetTop, h = p.offsetHeight, dist = Math.max(0, Math.abs(top + h / 2 - centro) - h / 2);
        const img = p.querySelector("img");
        if (dist > alto * 4) {                         // lejos: se suelta
          if (img.getAttribute("src")) { img.removeAttribute("src"); img.className = ""; delete p.dataset.ancho; }
          continue;
        }
        if (dist > alto * 1.3) continue;
        const ancho = Math.ceil(parseFloat(p.style.width) * dpr / 64) * 64;
        if (+p.dataset.ancho === ancho) continue;
        if (!img.getAttribute("src") && URLP) {        // borrosa al instante (la miniatura ya está en caché)
          img.src = urlPagina(this.doc, +p.dataset.n, ANCHO_MINI); img.className = "ya borrosa";
        }
        lista.push({ p, n: +p.dataset.n, ancho, dist });
      }
      lista.sort((a, b) => a.dist - b.dist);
      this.cola = lista; this.mover();
    });
  },
  mover() {
    const gen = this.gen;
    while (this.activos < 3 && this.cola.length) {
      const t = this.cola.shift();
      if (+t.p.dataset.pidiendo === t.ancho) continue;
      t.p.dataset.pidiendo = t.ancho; this.activos++;
      const t0 = performance.now(), ver = this.doc.version;
      srcPagina(this.doc, t.n, t.ancho).then(src => {
        this.activos--; delete t.p.dataset.pidiendo;
        if (gen !== this.gen) return;
        if (ver !== this.doc.version) { this.planificar(); this.mover(); return; }   // llegó tarde: ya hay una más nueva
        if (src) { const img = t.p.querySelector("img"); img.src = src; img.className = "ya"; t.p.dataset.ancho = t.ancho;
          Medicion.pagina(t.n, performance.now() - t0); }
        this.mover();
      });
    }
  },
  posicion() {          // [hoja, fracción dentro de la hoja] de lo que está arriba
    const hojas = $("#hojas"), top = hojas.scrollTop + 14;
    for (const p of hojas.children) if (p.offsetTop + p.offsetHeight > top)
      return [+p.dataset.n, (top - p.offsetTop) / p.offsetHeight];
    return [0, 0];
  },
  irA([n, f]) { const p = $("#hojas").children[n]; if (p) $("#hojas").scrollTop = p.offsetTop - 14 + f * p.offsetHeight; },
  ir(n) {
    const d = this.doc; n = Math.max(0, Math.min(d.paginas - 1, n));
    const p = $("#hojas").children[n];
    if (p) $("#hojas").scrollTo({ top: p.offsetTop - 14, behavior: "smooth" });
    d.pag = n; this.marcar(n);
  },
  marcar(n) {
    $("#p-num").value = n + 1;
    document.querySelectorAll(".mini.sel").forEach(m => m.classList.remove("sel"));
    const m = document.querySelector(`.mini[data-n="${n}"]`);
    if (m) { m.classList.add("sel"); m.scrollIntoView({ block: "nearest", behavior: "smooth" }); }
  },
  alMover() {
    if (!this.doc) return;
    const hojas = $("#hojas"), mitad = hojas.scrollTop + hojas.clientHeight / 3;
    let n = 0;
    for (const p of hojas.children) { if (p.offsetTop <= mitad) n = +p.dataset.n; else break; }
    if (n !== this.doc.pag || $("#p-num").value != n + 1) { this.doc.pag = n; this.marcar(n); }
  },
  zoom(f) {
    const d = this.doc; if (!d) return;
    d.zoom = Math.max(0.25, Math.min(6, (d.zoomReal || 1) * f)); d.modo = "libre"; this.medir();
  },
  ajustar() { const d = this.doc; if (!d) return; d.modo = d.modo === "ancho" ? "pagina" : "ancho"; this.medir();
    aviso(d.modo === "ancho" ? "Al ancho de la ventana" : "Hoja completa", 1400); },
};
$("#hojas").addEventListener("scroll", () => { Visor.alMover(); Visor.planificar(); }, { passive: true });
$("#hojas").addEventListener("wheel", e => { if (e.ctrlKey) { e.preventDefault(); Visor.zoom(e.deltaY < 0 ? 1.12 : 1 / 1.12); } },
  { passive: false });
let _rs; addEventListener("resize", () => { clearTimeout(_rs); _rs = setTimeout(() => { if (ACTIVO) Visor.medir(); Temporada.medir(); }, 120); });
$("#p-ant").onclick = () => Visor.ir(Visor.doc.pag - 1);
$("#p-sig").onclick = () => Visor.ir(Visor.doc.pag + 1);
$("#p-num").onchange = e => Visor.ir((parseInt(e.target.value) || 1) - 1);
$("#z-mas").onclick = () => Visor.zoom(1.2);
$("#z-menos").onclick = () => Visor.zoom(1 / 1.2);
$("#z-ajustar").onclick = () => Visor.ajustar();

/* ------------------------------------------------------------------ paleta Ctrl+K */
const Paleta = {
  ops: [], sel: 0,
  abrir() {
    const extra = [
      { clave: "_abrir", nombre: "Abrir un archivo…", desc: "PDF o fotos (Ctrl+O)", icono: "archivo", color: "organizar" },
      { clave: "_inicio", nombre: "Ir al Inicio", desc: "Saludo, recientes y el ticket del día", icono: "casa", color: "ocr" },
      { clave: "config", nombre: "Configuración", desc: "Tema, decoración, privacidad e impresión", icono: "ajustar", color: "ocr" },
      { clave: "historial", nombre: "Historial de impresiones", desc: "Qué se imprimió, cuántas hojas, exportar a Excel", icono: "imprimir", color: "organizar" },
      { clave: "ocr", nombre: "Leer texto (OCR)", desc: "Hacer buscable un escaneado o copiar el texto de una página", icono: "ocr", color: "ocr" },
      { clave: "paginas", nombre: "Ordenar páginas", desc: "Cuadrícula grande: arrastrar, girar, duplicar, borrar (G)", icono: "organizar", color: "organizar" },
      { clave: "_resaltar", nombre: "Resaltar", desc: "Arrastra sobre el texto (H)", icono: "comentar", color: "comentar" },
      { clave: "_nota", nombre: "Poner una nota", desc: "Clic donde va la nota (N)", icono: "comentar", color: "comentar" },
      { clave: "_novedades", nombre: "Novedades", desc: "Lo más nuevo del programa, en cuatro tarjetas", icono: "ajustar", color: "ocr" },
      { clave: "_tema", nombre: "Cambiar tema claro / oscuro", desc: "Ctrl+Mayús+L", icono: "ajustar", color: "comentar" },
    ];
    this.todas = extra.concat(window.PALETA_EXTRA || [], DATOS ? DATOS.tareas : []);
    $("#velo-paleta").hidden = false; $("#paleta-q").value = ""; this.filtrar(""); $("#paleta-q").focus();
  },
  cerrar() { $("#velo-paleta").hidden = true; },
  filtrar(q) {
    const sin = t => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
    const p = sin(q).split(/\s+/).filter(Boolean);
    this.ops = this.todas.filter(t => p.every(w => sin(t.nombre + " " + t.desc + " " + t.clave).includes(w)));
    this.sel = 0; this.pintar();
  },
  pintar() {
    $("#paleta-lista").innerHTML = this.ops.map((t, i) => `<button class="op ${i === this.sel ? "sel" : ""}" data-i="${i}">
      ${ico(t.icono, t.color)}<div><div class="n">${esc(t.nombre)}</div><div class="d">${esc(t.desc)}</div></div></button>`).join("")
      || '<div class="vacio" style="padding:14px">No encontré esa tarea.</div>';
    document.querySelectorAll(".op").forEach(b => { b.onclick = () => this.elegir(+b.dataset.i);
      b.onmousemove = () => { if (this.sel !== +b.dataset.i) { this.sel = +b.dataset.i; this.marcarSel(); } }; });
  },
  marcarSel() { document.querySelectorAll(".op").forEach((b, i) => b.classList.toggle("sel", i === this.sel));
    const s = document.querySelector(".op.sel"); if (s) s.scrollIntoView({ block: "nearest" }); },
  elegir(i) {
    const t = this.ops[i]; if (!t) return; this.cerrar();
    if (t.clave === "_abrir") abrirDialogo();
    else if (t.clave === "_inicio") mostrar(null);
    else if (t.clave === "_resaltar" || t.clave === "_nota") { if (ACTIVO) Anotar.poner(t.clave.slice(1)); else aviso("Primero abre un PDF"); }
    else if (t.clave === "_novedades") Novedades.abrir();
    else if (t.clave === "_tema") { const nt = Tema.actual === "oscuro" ? "claro" : "oscuro"; aplicarTema(nt, true); api().config_poner("web_tema", nt); }
    else hacerTarea(t.clave);
  },
};
$("#paleta-q").oninput = e => Paleta.filtrar(e.target.value);
$("#paleta-q").onkeydown = e => {
  if (e.key === "ArrowDown") { Paleta.sel = Math.min(Paleta.ops.length - 1, Paleta.sel + 1); Paleta.marcarSel(); e.preventDefault(); }
  else if (e.key === "ArrowUp") { Paleta.sel = Math.max(0, Paleta.sel - 1); Paleta.marcarSel(); e.preventDefault(); }
  else if (e.key === "Enter") Paleta.elegir(Paleta.sel);
};
$("#velo-paleta").onclick = e => { if (e.target.id === "velo-paleta") Paleta.cerrar(); };
$("#abrir-paleta").onclick = () => Paleta.abrir();
$("#mas-tareas").onclick = () => Paleta.abrir();

/* ------------------------------------------------------------------ menú ⋯ */
$("#btn-mas").onclick = e => {
  e.stopPropagation();
  const m = $("#menu-mas");
  if (!m.hidden) { m.hidden = true; return; }
  m.innerHTML = `<button data-a="abrir">Abrir un archivo…  <kbd style="float:right">Ctrl O</kbd></button>
    ${ACTIVO ? '<button data-a="guardar">Guardar  <kbd style="float:right">Ctrl S</kbd></button><button data-a="como">Guardar como…  <kbd style="float:right">Ctrl Mayús S</kbd></button><button data-a="deshacer">Deshacer  <kbd style="float:right">Ctrl Z</kbd></button><hr>' : ""}
    <hr><button data-a="config">Configuración</button><button data-a="historial">Historial de impresiones</button>
    <button data-a="tema">${Tema.actual === "oscuro" ? "☀ Tema claro" : "☾ Tema oscuro"}</button>
    <button data-a="completa">Pantalla completa  <kbd style="float:right">F11</kbd></button>
    <hr><button data-a="beta">Acerca de Lector PDF La Goma</button>`;
  m.hidden = false;
  m.querySelectorAll("button").forEach(b => b.onclick = () => {
    m.hidden = true;
    const a = b.dataset.a;
    if (a === "abrir") abrirDialogo();
    else if (a === "guardar") guardar(ACTIVO);
    else if (a === "como") guardar(ACTIVO, true);
    else if (a === "deshacer") deshacer();
    else if (a === "beta") { CONF.sec = "acerca"; Estudio.abrir("config"); }
    else if (a === "config" || a === "historial") Estudio.abrir(a);
    else if (a === "completa") pantallaCompleta();
    else if (a === "tema") { const t = Tema.actual === "oscuro" ? "claro" : "oscuro"; aplicarTema(t, true); api().config_poner("web_tema", t); }
  });
};
document.addEventListener("click", () => { $("#menu-mas").hidden = true; });
$("#ir-inicio").onclick = () => mostrar(null);
$("#btn-imprimir").onclick = () => hacerTarea("imprimir");
$("#btn-guardar").onclick = () => guardar(ACTIVO);
$("#btn-instalar").onclick = async () => {
  aviso("Instalando…", 8000);
  const r = await api().instalar();
  aviso(r.ok ? "Listo: quedó en el menú Inicio como «Lector PDF La Goma»" : "No se pudo instalar: " + r.error, 5000);
  if (r.ok) $("#btn-instalar").hidden = true;
};

/* 11.4: visor más limpio: la barra de anotar sale con «Anotar» de la barrita de abajo */
$("#p-anotar").onclick = () => {
  const ver = !document.body.classList.contains("anotar-ver");
  document.body.classList.toggle("anotar-ver", ver); $("#p-anotar").classList.toggle("on", ver);
  if (!ver && Anotar.modo !== "mover") Anotar.poner("mover");
};
$("#p-paginas").onclick = () => Estudio.abrir("paginas");

/* ------------------------------------------------------------------ zona para soltar */
const zona = $("#zona");
zona.onclick = () => abrirDialogo();
zona.onkeydown = e => { if (e.key === "Enter") abrirDialogo(); };
const conArchivos = e => !e.dataTransfer || [...(e.dataTransfer.types || [])].includes("Files");
["dragenter", "dragover"].forEach(t => document.addEventListener(t, e => { e.preventDefault();
  if (!conArchivos(e)) return; zona.classList.add("encima"); $("#soltar-velo").classList.add("ver"); }));      // 11.4: aviso en toda la ventana
["dragleave", "drop"].forEach(t => document.addEventListener(t, e => { e.preventDefault();
  if (t === "drop" || !e.relatedTarget) { zona.classList.remove("encima"); $("#soltar-velo").classList.remove("ver"); } }));
// (los archivos soltados los recibe Python con su ruta completa y llama a abrirRutas)

/* ------------------------------------------------------------------ teclado */
/* 11.3: «Ctrl+Mayús+I», «F4», «Alt+3»… (por posición física de la tecla, sirve con cualquier teclado) */
function comboDe(e) {
  let k = "";
  if (/^F([1-9]|1[0-2])$/.test(e.key)) k = e.key;
  else if (/^Key[A-Z]$/.test(e.code || "")) k = e.code.slice(3);
  else if (/^Digit[0-9]$/.test(e.code || "")) k = e.code.slice(5);
  else return "";
  return (e.ctrlKey ? "Ctrl+" : "") + (e.altKey ? "Alt+" : "") + (e.shiftKey ? "Mayús+" : "") + k;
}
const TECLAS_DEL_PROGRAMA = {
  "F1": "abrir la guía", "F3": "buscar el siguiente", "F11": "pantalla completa", "Alt+F4": "cerrar la ventana", "Ctrl+F4": "cerrar",
  "Ctrl+S": "guardar", "Ctrl+Mayús+S": "guardar como", "Ctrl+Z": "deshacer", "Ctrl+Y": "rehacer", "Ctrl+O": "abrir",
  "Ctrl+W": "cerrar el documento", "Ctrl+P": "imprimir", "Ctrl+F": "buscar", "Ctrl+K": "¿Qué quieres hacer?",
  "Ctrl+A": "seleccionar todo", "Ctrl+C": "copiar", "Ctrl+V": "pegar", "Ctrl+X": "cortar", "Ctrl+0": "ajustar la hoja",
  "Ctrl+R": "recargar", "Ctrl+N": "ventana nueva", "Ctrl+T": "pestaña nueva",
  "Ctrl+Mayús+L": "cambiar tema", "Ctrl+Mayús+D": "diagnóstico", "Ctrl+Mayús+I": "herramientas de Edge",
  "Ctrl+Mayús+J": "herramientas de Edge", "Ctrl+Mayús+C": "herramientas de Edge", "Ctrl+Mayús+Z": "rehacer" };
function teclaError(t) {
  if (!t) return "Usa una tecla F (F1 a F12) o una combinación con Ctrl o Alt";
  if (!/^F/.test(t.replace(/^(Ctrl\+|Alt\+|Mayús\+)+/, "")) && !/^(Ctrl|Alt)\+/.test(t))
    return "Una letra o número solo no sirve (se usan para escribir y anotar): agrégale Ctrl o Alt";
  if (TECLAS_DEL_PROGRAMA[t]) return `${t} ya la usa el programa para ${TECLAS_DEL_PROGRAMA[t]}`;
  return "";
}
function teclaCorta(t) { return t.replace("Mayús", "⇧"); }
window.comboDe = comboDe; window.teclaError = teclaError;
document.addEventListener("keydown", e => {
  const enPaleta = !$("#velo-paleta").hidden;
  if (e.key === "Escape" && Firma.activa && !enPaleta) { Firma.cancelar(); HERRAMIENTAS.firmar.revisar(); return; }
  if (e.key === "Escape" && Buscar.abierto && !enPaleta) { Buscar.cerrar(); return; }
  if (e.key === "Escape" && Anotar.modo !== "mover" && !enPaleta && !Herr.abierto && !Estudio.abierto) { Anotar.poner("mover"); return; }
  // beta 10: letras para anotar (solo en el visor, sin escribir en ningún campo)
  const escribiendo = /INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName) || document.activeElement.isContentEditable;
  if (ACTIVO && !escribiendo && !e.ctrlKey && !e.altKey && !e.metaKey && !enPaleta && !Estudio.abierto && !Anotar.ed && !document.querySelector(".dlg-velo") && e.key.length === 1) {
    const m = { v: "mover", h: "resaltar", u: "subrayar", n: "nota", t: "texto", e: "borrar" }[e.key.toLowerCase()];
    if (m) { e.preventDefault(); Anotar.poner(m); return; }
    if (e.key.toLowerCase() === "g") { e.preventDefault(); Estudio.abrir("paginas"); return; }
  }
  if (e.key === "Escape") { if (enPaleta) Paleta.cerrar(); else if (Impresion.abierto) Impresion.cerrar();
    else if (Herr.abierto) Herr.cerrar();
    else if (Estudio.abierto && !document.querySelector(".dlg-velo")) Estudio.cerrar();
    $("#menu-mas").hidden = true; return; }
  if (Impresion.abierto && e.key === "Enter" && e.ctrlKey) { e.preventDefault(); Impresion.imprimir(); return; }
  if (e.ctrlKey && (e.key === "k" || e.key === "K")) { e.preventDefault(); enPaleta ? Paleta.cerrar() : Paleta.abrir(); return; }
  if (enPaleta) return;
  if (DATOS && !e.repeat) {                     // 11.3: teclas de las tareas del Inicio (se cambian en Configuración)
    const c = comboDe(e), t = c && !TECLAS_DEL_PROGRAMA[c] && DATOS.acciones.find(x => x.tecla === c);
    if (t) { e.preventDefault(); hacerTarea(t.clave); return; }
  }
  if (e.ctrlKey && e.shiftKey && (e.key === "l" || e.key === "L")) { e.preventDefault();
    const nt = Tema.actual === "oscuro" ? "claro" : "oscuro"; aplicarTema(nt, true); api().config_poner("web_tema", nt); return; }
  if (e.ctrlKey && e.shiftKey && (e.key === "d" || e.key === "D")) { e.preventDefault(); Medicion.alternar(); return; }
  if (e.ctrlKey && !e.shiftKey && (e.key === "f" || e.key === "F") && ACTIVO) { e.preventDefault(); Buscar.abrir(); return; }
  if (e.ctrlKey && (e.key === "s" || e.key === "S") && ACTIVO) { e.preventDefault(); guardar(ACTIVO, e.shiftKey); }
  else if (e.ctrlKey && (e.key === "z" || e.key === "Z") && ACTIVO && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName) && !document.activeElement.isContentEditable) { e.preventDefault(); deshacer(); }
  else if (e.ctrlKey && (e.key === "o" || e.key === "O")) { e.preventDefault(); abrirDialogo(); }
  else if (e.ctrlKey && (e.key === "w" || e.key === "W") && ACTIVO) { e.preventDefault(); cerrarDoc(ACTIVO.id); }
  else if (e.ctrlKey && (e.key === "p" || e.key === "P")) { e.preventDefault(); hacerTarea("imprimir"); }
  else if (e.ctrlKey && e.key === "Tab" && DOCS.length) { e.preventDefault();
    const i = ACTIVO ? DOCS.indexOf(ACTIVO) : -1; mostrar(DOCS[(i + (e.shiftKey ? -1 : 1) + DOCS.length + 1) % (DOCS.length + 1)] || null); }
  else if (ACTIVO && e.ctrlKey && (e.key === "+" || e.key === "=")) { e.preventDefault(); Visor.zoom(1.2); }
  else if (ACTIVO && e.ctrlKey && e.key === "-") { e.preventDefault(); Visor.zoom(1 / 1.2); }
  else if (ACTIVO && e.ctrlKey && e.key === "0") { e.preventDefault(); Visor.ajustar(); }
  else if (ACTIVO && e.key === "PageDown" && document.activeElement.tagName !== "INPUT") { e.preventDefault(); Visor.ir(Visor.doc.pag + 1); }
  else if (ACTIVO && e.key === "PageUp" && document.activeElement.tagName !== "INPUT") { e.preventDefault(); Visor.ir(Visor.doc.pag - 1); }
  else if (ACTIVO && e.key === "Home" && document.activeElement.tagName !== "INPUT") { e.preventDefault(); Visor.ir(0); }
  else if (ACTIVO && e.key === "End" && document.activeElement.tagName !== "INPUT") { e.preventDefault(); Visor.ir(ACTIVO.paginas - 1); }
  else if (e.key === "F11") { e.preventDefault(); pantallaCompleta(); }
});

/* ------------------------------------------------------------------ panel Imprimir (beta 2) */
/* 11.4: color y letra por impresora (misma marca, otro tono) — también en el historial */
function colorImpresora(n, vistos) {
  const t = (n || "").toLowerCase();
  const marcas = [["epson", ["#2B6CB0", "#23776A", "#5A67D8"]], ["brother", ["#1F4E8C", "#3B5B7A"]], ["canon", ["#C53030", "#B7472A"]],
    ["hp", ["#0096D6", "#2B7A9B"]], ["samsung", ["#1428A0", "#3949AB"]], ["xerox", ["#D62828", "#9E2A2B"]], ["ricoh", ["#B5121B", "#8E1B2E"]],
    ["kyocera", ["#5F6B7A", "#4A5568"]], ["lexmark", ["#2F855A", "#276749"]], ["zebra", ["#2D3748", "#4A5568"]],
    ["pdf", ["#666B82", "#666B82"]], ["onenote", ["#7719AA", "#7719AA"]], ["fax", ["#666B82", "#666B82"]]];
  const m = marcas.find(([k]) => k === "hp" ? /\bhp\b/.test(t) : t.includes(k));
  if (m) { const k = vistos ? (vistos[m[0]] = (vistos[m[0]] ?? -1) + 1) : 0; return { color: m[1][k % m[1].length], letra: m[0] === "pdf" ? "P" : (n.trim()[0] || "?").toUpperCase() }; }
  const pal = ["#6D4AE0", "#D53F8C", "#DD6B20", "#38A169", "#3182CE", "#805AD5"]; let h = 0; for (const ch of t) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  return { color: pal[h % pal.length], letra: (n.trim()[0] || "?").toUpperCase() };
}
window.colorImpresora = colorImpresora;

const Impresion = {
  abierto: false, ops: null, o: null, doc: null, listo: null, enviando: false, _t: null, gen: 0,
  async abrir() {
    if (!ACTIVO) return;
    if (this.abierto) { this.cerrar(); return; }
    if (this.o) { this.o.tinta_clara = false; this.o.tinta_baja = 0; }       // 11.8: cada documento empieza con su tinta normal
    this.tintaAbierta = false; $("#pi-tinta").hidden = true; $("#pi-tinta").innerHTML = "";
    this.doc = ACTIVO; this.abierto = true; this._dosAuto = false;
    $("#pi-doc").textContent = ACTIVO.nombre;
    $("#pi-esta").textContent = `Esta (${(ACTIVO.pag || 0) + 1})`;
    $("#pi-voltear").hidden = true;
    this.boton("Preparando…", "gris", true);
    $("#pi-hojas").innerHTML = ""; $("#pi-resumen").textContent = "Preparando…";
    this.hojaSel = 0; $("#pp-img").removeAttribute("src"); $("#pp-rej").innerHTML = ""; $("#pp-tira").innerHTML = ""; $("#pp-nota").textContent = "Preparando la vista previa…";
    const panel = $("#panel-imp");
    panel.querySelectorAll(".escalon").forEach((e, i) => e.style.transitionDelay = `${120 + i * 28}ms`);
    panel.setAttribute("aria-hidden", "false");
    requestAnimationFrame(() => { panel.classList.add("abierto"); document.body.classList.add("con-panel");
      setTimeout(() => Visor.medir(), 560); });
    if (!this.ops) this.ops = await api().opciones_impresion();
    this.llenar();
    this.preparar(0);
  },
  cerrar(rapido) {
    if (this.enviando && !rapido) { aviso("Espera a que termine de mandar las hojas"); return; }
    this.abierto = false;
    const panel = $("#panel-imp");
    panel.querySelectorAll(".escalon").forEach(e => e.style.transitionDelay = "0ms");
    panel.classList.remove("abierto"); panel.setAttribute("aria-hidden", "true");
    document.body.classList.remove("con-panel");
    setTimeout(() => { if (ACTIVO) Visor.medir(); }, 560);
  },
  llenar() {
    const op = this.ops, sel = $("#pi-imp");
    if (op.impresoras.length) {
      sel.innerHTML = op.impresoras.map(n => `<option ${n === op.pred ? "selected" : ""}>${esc(n)}</option>`).join("");
      $("#pi-estado").textContent = "● Lista"; $("#pi-estado").classList.remove("no");
    } else {
      sel.innerHTML = '<option value="">Sin impresora: solo «Guardar como PDF»</option>';
      $("#pi-estado").textContent = "● Sin conexión"; $("#pi-estado").classList.add("no");
    }
    this.tarjetasImp();
    $("#pi-papel").innerHTML = op.papeles.map(p => `<option ${p === op.papel ? "selected" : ""}>${esc(p)}</option>`).join("");
    if (!this.o) this.o = { copias: 1, color: op.color, paginas: "todas", rango: "", lados: op.lados,
      modo: "normal", por_hoja: 2, orden_nup: "horizontal", bordes: false, cuadernillo: 0, lectura_derecha: false,
      libro_portada: true, poster_por: "hojas", poster_cols: 2, poster_filas: 2, poster_ancho: 60, poster_alto: 90,
      traslape: 8, marcas: true, guia: true, recortar: true };
    this.o.paginas = this.o.paginas === "actual" ? "todas" : this.o.paginas;
    if (this.forma) { this.o.modo = this.forma; this.forma = null; }      // «Imprimir folleto», «póster»… desde Ctrl+K
    else this.o.modo = "normal";
    this.pintarSub(true);
    $("#pi-copias").value = this.o.copias;
    document.querySelectorAll("#panel-imp .seg").forEach(sg => this.marcarSeg(sg, this.o[sg.dataset.campo], true));
    $("#pi-rango").hidden = this.o.paginas !== "algunas"; $("#pi-rango").value = this.o.rango;
    this.marcarSoloBN();
    this.cambioForma();
    // credencial y fotos para documentos llegan con su papel y a tamaño real
    const pre = this.preset; this.preset = null;
    this.o.escala = pre && pre.escala ? pre.escala : "ajustar";
    if (pre && pre.papel && [...$("#pi-papel").options].some(x => x.value === pre.papel)) $("#pi-papel").value = pre.papel;
    if (pre && pre.lados) { this.o.lados = pre.lados; this.marcarSeg(document.querySelector('.seg[data-campo="lados"]'), pre.lados, true); }
  },
  /* ---------- formas (beta 4): opciones que aparecen debajo, deslizándose */
  cambioForma() {
    const o = this.o, m = o.modo, segL = document.querySelector('.seg[data-campo="lados"]');
    if ((m === "folleto" || m === "libro") && o.lados === "no") { o.lados = "largo"; this.marcarSeg(segL, "largo"); }
    if (m === "poster") {
      if (o.paginas === "todas" && this.doc.paginas > 1) { o.paginas = "actual";
        this.marcarSeg(document.querySelector('.seg[data-campo="paginas"]'), "actual"); $("#pi-rango").hidden = true; }
      o.lados = "no"; this.marcarSeg(segL, "no");
    }
    segL.querySelectorAll("button").forEach(b => { b.disabled = m === "poster" && b.dataset.v !== "no"; b.style.opacity = b.disabled ? .4 : ""; });
    this.pintarSub(false);
  },
  pintarSub(sinAnim) {
    const o = this.o, m = o.modo, caja = $("#pi-sub"), dentro = $("#pi-sub-in");
    const n = (id, v, min, max) => `<div class="pi-copias"><button data-paso="${id}:-1">−</button><input data-num="${id}" value="${v}" data-min="${min}" data-max="${max}"><button data-paso="${id}:1">+</button></div>`;
    const sw = (id, t) => `<label class="sw"><input type="checkbox" data-sw="${id}" ${o[id] ? "checked" : ""}><span class="sw-p"></span><span>${t}</span></label>`;
    const sg = (campo, ops) => `<div class="seg ancho sub" data-campo="${campo}">${ops.map(([v, t]) => `<button data-v="${v}">${t}</button>`).join("")}</div>`;
    let h = "";
    if (m === "nup") h = `<div class="pi-et">PÁGINAS EN CADA HOJA</div>${sg("por_hoja", [[2, "2"], [4, "4"], [6, "6"], [9, "9"], [16, "16"]])}
        <div class="pi-et">ORDEN</div>${sg("orden_nup", [["horizontal", "→ Por filas"], ["vertical", "↓ Por columnas"]])}${sw("bordes", "Marco alrededor de cada página")}`;
    else if (m === "libro") h = `${sw("libro_portada", "La página 1 sola, como portada")}${sw("lectura_derecha", "Se lee de derecha a izquierda")}`;
    else if (m === "folleto") h = `<div class="pi-et">CUADERNILLOS</div><select class="pi-sel" data-sel="cuadernillo">
        ${[[0, "Todo en un folleto"], [4, "De 4 hojas (16 págs.)"], [5, "De 5 hojas (20 págs.)"], [6, "De 6 hojas (24 págs.)"], [8, "De 8 hojas (32 págs.)"]]
          .map(([v, t]) => `<option value="${v}" ${+o.cuadernillo === v ? "selected" : ""}>${t}</option>`).join("")}</select>
        ${sw("lectura_derecha", "Se lee de derecha a izquierda")}`;
    else if (m === "poster") h = `<div class="pi-et">TAMAÑO DEL PÓSTER</div>${sg("poster_por", [["hojas", "Por hojas"], ["medida", "Por medida (cm)"]])}
        ${o.poster_por === "hojas" ? `<div class="pi-et">HOJAS A LO ANCHO × A LO ALTO</div><div class="pi-num2">${n("poster_cols", o.poster_cols, 1, 15)}<span class="x">×</span>${n("poster_filas", o.poster_filas, 1, 15)}</div>`
          : `<div class="pi-et">MEDIDA (ANCHO × ALTO)</div><div class="pi-medida"><input data-num="poster_ancho" value="${o.poster_ancho}" data-min="10" data-max="500"><span>×</span><input data-num="poster_alto" value="${o.poster_alto}" data-min="10" data-max="500"><span>cm</span></div>`}
        <div class="pi-et">PARTE REPETIDA PARA PEGAR</div><div class="pi-num2" style="max-width:200px">${n("traslape", o.traslape, 0, 30)}<span class="x" style="font-weight:600;font-size:12px">mm</span></div>
        ${sw("marcas", "Marcas de corte")}${sw("guia", "Hoja guía con el acomodo")}${sw("recortar", "Quitar el margen blanco de la página")}`;
    dentro.innerHTML = h ? `<div class="pi-sub-caja">${h}</div>` : "";
    if (sinAnim) { caja.style.transition = "none"; caja.offsetWidth; }
    caja.classList.toggle("ver", !!h);
    if (sinAnim) { caja.offsetWidth; caja.style.transition = ""; }
    dentro.querySelectorAll(".seg.sub").forEach(x => {
      requestAnimationFrame(() => this.marcarSeg(x, String(o[x.dataset.campo]), true));
      x.addEventListener("click", e => { const b = e.target.closest("button"); if (!b) return;
        o[x.dataset.campo] = isNaN(+b.dataset.v) ? b.dataset.v : +b.dataset.v; this.marcarSeg(x, b.dataset.v);
        if (x.dataset.campo === "poster_por") this.pintarSub(false);
        this.preparar(); });
    });
    dentro.querySelectorAll("[data-sw]").forEach(c => c.onchange = () => { o[c.dataset.sw] = c.checked; this.preparar(); });
    dentro.querySelectorAll("[data-sel]").forEach(c => c.onchange = () => { o[c.dataset.sel] = +c.value; this.preparar(); });
    dentro.querySelectorAll("[data-num]").forEach(c => c.oninput = () => { o[c.dataset.num] = c.value; this.preparar(450); });
    dentro.querySelectorAll("[data-paso]").forEach(b => b.onclick = () => {
      const [id, d] = b.dataset.paso.split(":"), inp = dentro.querySelector(`[data-num="${id}"]`);
      inp.value = Math.max(+inp.dataset.min, Math.min(+inp.dataset.max, (parseFloat(inp.value) || 0) + +d));
      o[id] = +inp.value; this.preparar(); });
  },
  pintarPoster(p) {
    const ancho = Math.min(300, 300 * Math.min(1.4, p.proporcion[0] / p.proporcion[1]) / Math.min(1.4, p.proporcion[0] / p.proporcion[1]));
    const celdas = [];
    for (let f = 0; f < p.filas; f++) for (let c = 0; c < p.cols; c++)
      celdas.push(`<span style="animation-delay:${(f * p.cols + c) * 35}ms">${"ABCDEFGHIJKLMNOPQRSTUVWXYZ"[f] || f + 1}${c + 1}</span>`);
    return `<div class="pi-poster" style="width:${p.proporcion[0] >= p.proporcion[1] ? 100 : Math.round(100 * p.proporcion[0] / p.proporcion[1])}%">
        <img src="${p.mini}"><div class="rej" style="grid-template-columns:repeat(${p.cols},1fr);grid-template-rows:repeat(${p.filas},1fr)">${celdas.join("")}</div></div>
      <div class="pi-poster-txt"><b>${p.ancho_cm} × ${p.alto_cm} cm</b><span>${p.cols}×${p.filas} hojas ${p.orientacion === "horizontal" ? "horizontales" : "verticales"}</span></div>
      ${p.nitidez ? `<div class="pi-nitidez ${p.nivel}">${esc(p.nitidez)}</div>` : ""}
      ${p.demasiado ? '<div class="pi-nitidez borroso">Es más grande de lo que se puede: se ajustó al máximo de 15 hojas por lado.</div>' : ""}`;
  },
  /* 10.6: con color «Auto», las hojas en blanco y negro pueden irse a otra impresora */
  marcarDos() {
    const imp = $("#pi-imp").value, otras = (this.ops.impresoras || []).filter(n => n !== imp && !(this.ops.etiquetas || []).includes(n));
    const ver = this.o && this.o.color === "auto" && otras.length > 0 && this.o.lados !== "manual";
    $("#pi-dos").hidden = !ver;
    const fija = otras.includes(this.ops.bn_pred) ? this.ops.bn_pred : "";        // 11.0: impresora fija para B/N
    if (fija && ver && !this._dosAuto) { this._dosAuto = true; $("#pi-dos-si").checked = true; }
    const sel = $("#pi-imp-bn"), antes = sel.value || fija || (this.ops.solo_bn || []).find(n => otras.includes(n)) || otras[0];
    sel.innerHTML = otras.map(n => `<option ${n === antes ? "selected" : ""}>${esc(n)}</option>`).join("");
    sel.hidden = !$("#pi-dos-si").checked;
    $("#pi-props").textContent = PROPS_ABIERTA ? "Cerrar la ventana de la impresora" : this.ajustadas && this.ajustadas.has(imp) ? "Propiedades de la impresora ✓ (ajustadas)" : "Propiedades de la impresora…";
  },
  marcarSoloBN() {      // impresora solo de blanco y negro: «Color» no aplica
    const imp = $("#pi-imp").value, solo = (this.ops.solo_bn || []).includes(imp);
    avisoEtiquetas($("#pi-imp"), imp, (this.ops.etiquetas || []).includes(imp), $("#pi-papel").value);
    this.marcarDos();
    const bColor = document.querySelector('.seg[data-campo="color"] [data-v="color"]');
    bColor.disabled = solo; bColor.style.opacity = solo ? .4 : "";
    if (solo && this.o.color === "color") { this.o.color = "bn"; this.marcarSeg(document.querySelector('.seg[data-campo="color"]'), "bn"); }
  },
  marcarSeg(sg, v, sinAnim) {
    let f = sg.querySelector(".ficha");
    if (!f) { f = document.createElement("span"); f.className = "ficha"; sg.prepend(f); }
    const b = sg.querySelector(`[data-v="${v}"]`) || sg.querySelector("button");
    sg.querySelectorAll("button").forEach(x => x.classList.toggle("sel", x === b));
    if (sinAnim) f.style.transition = "none";
    f.style.width = b.offsetWidth + "px"; f.style.transform = `translateX(${b.offsetLeft - 4}px)`;
    if (sinAnim) { f.offsetWidth; f.style.transition = ""; }
  },
  leer() {
    const o = this.o, c = parseInt($("#pi-copias").value) || 1;
    o.copias = Math.max(1, Math.min(999, c)); o.rango = $("#pi-rango").value;
    const dos = !$("#pi-dos").hidden && $("#pi-dos-si").checked ? $("#pi-imp-bn").value : "";
    return Object.assign({}, o, { impresora: $("#pi-imp").value, papel: $("#pi-papel").value, actual: this.doc.pag || 0, impresora_bn: dos });
  },
  preparar(espera = 280) {
    clearTimeout(this._t);
    this._t = setTimeout(async () => {
      const g = ++this.gen, doc = this.doc;
      this.boton("Preparando…", "gris", true);
      const r = await api().preparar_impresion(doc.id, this.leer());
      if (g !== this.gen || !this.abierto) return;
      const res = $("#pi-resumen");
      $("#pi-rango").classList.toggle("mal", !!r.error && this.o.paginas === "algunas");
      if (r.error) { res.textContent = r.error; res.classList.add("mal"); this.listo = null;
        this.boton("Revisa las opciones", "gris", true); return; }
      res.classList.remove("mal"); res.textContent = r.resumen; this.listo = r;
      this.pintarPrevia(r); this.revisarPapel(g); this.verTinta(g);
      $("#pi-hojas").previousElementSibling.textContent = r.poster ? "TU PÓSTER" : "ASÍ SALDRÁN";
      if (r.poster) $("#pi-hojas").innerHTML = this.pintarPoster(r.poster); else
      $("#pi-hojas").innerHTML = r.miniaturas.map((u, i) => `<div class="pi-hoja" style="animation-delay:${i * 45}ms"><img src="${u}"></div>`).join("")
        + (r.mas ? `<div class="pi-hoja mas" style="animation-delay:${r.miniaturas.length * 45}ms">+${r.mas}</div>` : "");
      const sinImp = !$("#pi-imp").value;
      this.boton(sinImp ? "Guardar como PDF" : `Imprimir ${r.hojas} hoja${r.hojas === 1 ? "" : "s"}`, "", false);
    }, espera);
  },
  /* 11.4: impresoras como tarjetas, cada una con su color (la lista de siempre queda escondida y manda) */
  tarjetasImp() {
    const sel = $("#pi-imp"), op = this.ops; let caja = $("#pi-imps");
    if (!caja) { caja = document.createElement("div"); caja.id = "pi-imps"; caja.className = "pi-imps"; sel.closest(".pi-impresora").before(caja); }
    if (!op.impresoras.length) { caja.innerHTML = ""; caja.hidden = true; $("#panel-imp").classList.remove("con-tarjetas"); return; }
    caja.hidden = false; $("#panel-imp").classList.add("con-tarjetas");
    const vistos = {};
    caja.innerHTML = op.impresoras.map(n => {
      const c = colorImpresora(n, vistos), solo = (op.solo_bn || []).includes(n), et = (op.etiquetas || []).includes(n);
      return `<button class="pi-tj ${n === sel.value ? "sel" : ""}" data-n="${esc(n)}" title="${esc(n)}"><i style="background:${c.color}">${c.letra}</i>
        <span><b>${esc(n)}</b><small>${et ? "Etiquetas" : solo ? "Blanco y negro" : "Color"}${n === sel.value ? ` · <em class="${$("#pi-estado").classList.contains("no") ? "no" : ""}">${esc($("#pi-estado").textContent.replace("● ", ""))}</em>` : ""}</small></span></button>`; }).join("");
    caja.querySelectorAll(".pi-tj").forEach(b => b.onclick = () => {
      if (sel.value === b.dataset.n) return;
      sel.value = b.dataset.n; sel.dispatchEvent(new Event("change")); this.tarjetasImp(); });
  },
  /* 11.8: aviso de mucha tinta y «Rebajar tinta» */
  async verTinta(g) {
    let r = null; try { r = await api().tinta_impresion(this.doc.id, this.leer()); } catch (e) { /* nada */ }
    if (g !== this.gen || !this.abierto) return;
    Tinta.pintar($("#pi-tinta"), r, this.o, { alCambiar: () => this.preparar(200) });
  },
  /* 11.6: ¿la impresora tiene ese papel? Se dice antes de imprimir */
  async revisarPapel(g) {
    const caja = $("#pi-papel-av"), o = this.leer(), corto = p => p.split(" (")[0];
    let l = []; try { l = await api().revisar_papel(o); } catch (e) { /* nada */ }
    if (g !== this.gen || !this.abierto) return;
    const mal = l.find(x => x.estado === "no"), x = mal || l[0];
    caja.hidden = !x || (!mal && /^Carta/.test(o.papel)); caja.classList.toggle("mal", !!mal);
    if (caja.hidden) return;
    caja.innerHTML = mal ? `«${esc(mal.impresora)}» no tiene ${esc(corto(o.papel))}: puede salir reducido o cortado.${mal.otro ? ` <button class="link" id="pi-otro-papel">Usar ${esc(corto(mal.otro))}</button>` : ""}`
      : `✓ La impresora usará ${x.nombre ? `«${esc(x.nombre)}»` : esc(corto(o.papel))}. Pon hojas de ese tamaño en la bandeja.`;
    if ($("#pi-otro-papel")) $("#pi-otro-papel").onclick = () => { $("#pi-papel").value = mal.otro; $("#pi-papel").dispatchEvent(new Event("change")); };
  },
  /* 11.4: vista previa grande de cómo va a salir */
  pintarPrevia(r) {
    const tira = $("#pp-tira"), img = $("#pp-img"), nota = $("#pp-nota");
    $("#panel-imp").classList.toggle("es-poster", !!r.poster);
    const rej = $("#pp-rej"); rej.innerHTML = ""; img.parentNode.style.width = "";
    if (r.poster) {                                                     // 11.5: el póster grande, con los cortes de cada hoja
      const p = r.poster, celdas = []; img.src = p.mini; tira.innerHTML = "";
      for (let f = 0; f < p.filas; f++) for (let c = 0; c < p.cols; c++) celdas.push(`<span><b>${"ABCDEFGHIJKLMNOPQRSTUVWXYZ"[f] || f + 1}${c + 1}</b></span>`);
      $("#pp-img").parentNode.style.width = `min(100cqw, calc(94cqh * ${(p.proporcion[0] / p.proporcion[1]).toFixed(4)}))`;
      rej.style.gridTemplateColumns = `repeat(${p.cols},1fr)`; rej.style.gridTemplateRows = `repeat(${p.filas},1fr)`; rej.innerHTML = celdas.join("");
      nota.textContent = `Tu póster: ${p.ancho_cm} × ${p.alto_cm} cm · ${p.cols * p.filas} hojas (${p.cols} × ${p.filas})`; return; }
    this.hojaSel = Math.min(this.hojaSel || 0, Math.max(0, r.miniaturas.length - 1));
    tira.innerHTML = r.miniaturas.map((u, i) => `<button class="pp-h ${i === this.hojaSel ? "sel" : ""}" data-i="${i}" title="Hoja ${i + 1}"><img src="${u}" alt=""><span>${i + 1}</span></button>`).join("")
      + (r.mas ? `<span class="pp-mas">+${r.mas}</span>` : "");
    tira.querySelectorAll(".pp-h").forEach(b => b.onclick = () => { this.hojaSel = +b.dataset.i; this.pintarPrevia(r); });
    img.src = r.miniaturas[this.hojaSel] || "";                         // primero la chiquita (al instante) y luego la grande
    const g = this.gen, k = this.hojaSel, alto = $("#pp-hoja").clientHeight || 600;
    api().hoja_impresion_grande(this.doc.id, k, Math.round(alto * 0.9)).then(u => { if (u && g === this.gen && k === this.hojaSel) img.src = u; });
    nota.textContent = r.duplex && r.duplex !== "no" ? `Así va a salir · lado ${k + 1} de ${r.caras} (por los dos lados: ${pl(Math.ceil(r.caras / 2), "hoja")})` : `Así va a salir · hoja ${k + 1} de ${r.caras}`;
  },
  boton(txt, clase, desact) {
    const b = $("#pi-boton");
    b.className = "pi-boton" + (clase ? " " + clase : ""); b.disabled = !!desact;
    $("#pi-txt").innerHTML = txt; if (clase !== "enviando") $("#pi-relleno").style.width = "0";
  },
  async imprimir() {
    if (!this.listo || this.enviando) return;
    if (!$("#pi-imp").value) { this.guardarPdf(); return; }
    this.enviando = true;
    this.boton("Mandando a la impresora…", "enviando", true);
    $("#pi-relleno").style.width = "6%";
    const r = await api().imprimir(this.doc.id, this.leer());
    if (r.error) { this.enviando = false; aviso(r.error, 4000); this.preparar(0); }
  },
  avance(i, tot) {
    $("#pi-relleno").style.width = `${Math.max(6, 100 * i / tot)}%`;
    $("#pi-txt").textContent = `Mandando hoja ${i} de ${tot}…`;
  },
  voltear(n) {
    this.enviando = false;
    $("#pi-relleno").style.width = "100%";
    this.boton(`✓ ${n} frente${n === 1 ? "" : "s"} listos`, "listo", true);
    $("#pi-voltear").hidden = false;
  },
  async reversos() {
    $("#pi-voltear").hidden = true; this.enviando = true;
    this.boton("Mandando los reversos…", "enviando", true); $("#pi-relleno").style.width = "6%";
    const r = await api().imprimir_reversos(this.doc.id);
    if (r.error) { this.enviando = false; aviso(r.error); }
  },
  fin(ok, dato) {
    this.enviando = false;
    if (!ok) { this.boton("No se pudo imprimir", "gris", true); aviso("No se pudo imprimir: " + dato, 6000);
      setTimeout(() => this.preparar(0), 2500); return; }
    $("#pi-relleno").style.width = "100%";
    const h = this.listo ? this.listo.hojas : 0;
    this.boton(`<svg viewBox="0 0 24 24" width="22" height="22"><path d="M5 12.5l4.5 4.5L19 7.5" stroke="#fff" stroke-width="2.6" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg> ¡Listo! ${h} hoja${h === 1 ? "" : "s"} a la impresora`, "listo", true);
    const d = this.doc; d.impreso = ["", dato];
    if (this.ops && this.ops.sonido) sonidoListo();                       // 11.0: sonido al terminar
    const cerrar = !this.ops || this.ops.cerrar !== false;                // 11.0: dejar el panel abierto si se pidió
    setTimeout(() => {
      if (cerrar) this.cerrar(); else this.preparar(0);
      if (ACTIVO === d) { pintarPestanas(); const ok_ = document.querySelector(".pest.activa .ok"); if (ok_) ok_.classList.add("pop");
        $("#impreso").hidden = false; $("#impreso").textContent = `✓ Impreso hoy ${dato}`; }
      aviso(`✓ Enviado a la impresora: ${d.nombre}`);
    }, 1700);
  },
  async guardarPdf() {
    if (!this.listo) return;
    const r = await api().guardar_impresion_pdf(this.doc.id);
    if (r && r.ok) aviso(`Guardado: ${r.nombre}`, 3500); else if (r && r.error) aviso(r.error, 4000);
  },
};
window.Impresion = Impresion;
document.querySelectorAll("#panel-imp .seg:not(.sub)").forEach(sg => sg.addEventListener("click", e => {
  const b = e.target.closest("button"); if (!b || b.disabled) return;
  Impresion.o[sg.dataset.campo] = b.dataset.v; Impresion.marcarSeg(sg, b.dataset.v);
  if (sg.dataset.campo === "paginas") { const r = $("#pi-rango"); r.hidden = b.dataset.v !== "algunas"; if (!r.hidden) r.focus(); }
  if (sg.dataset.campo === "modo") Impresion.cambioForma();
  Impresion.preparar();
}));
$("#pi-cerrar").onclick = () => Impresion.cerrar();
$("#pi-menos").onclick = () => { $("#pi-copias").value = Math.max(1, (parseInt($("#pi-copias").value) || 1) - 1); Impresion.preparar(); };
$("#pi-mas").onclick = () => { $("#pi-copias").value = Math.min(999, (parseInt($("#pi-copias").value) || 1) + 1); Impresion.preparar(); };
$("#pi-copias").oninput = () => Impresion.preparar(450);
$("#pi-rango").oninput = () => Impresion.preparar(450);
$("#pi-imp").onchange = () => { Impresion.marcarSoloBN(); Impresion.tarjetasImp(); Impresion.preparar(0); };
$("#pi-papel").onchange = () => { Impresion.marcarSoloBN(); Impresion.preparar(0); };
$("#pi-boton").onclick = () => Impresion.imprimir();
$("#pi-reversos").onclick = () => Impresion.reversos();
$("#pi-pdf").onclick = () => Impresion.guardarPdf();
$("#pi-dos-si").onchange = () => { Impresion.marcarDos(); Impresion.preparar(0); };
$("#pi-imp-bn").onchange = () => Impresion.preparar(0);
document.addEventListener("click", e => { if (e.target.closest('#panel-imp .seg[data-campo="color"], #panel-imp .seg[data-campo="lados"]'))
  setTimeout(() => Impresion.marcarDos(), 0); });
/* 11.6: la ventana de la impresora corre aparte: el programa sigue respondiendo y se puede cerrar desde aquí */
var PROPS_ABIERTA = "";
$("#pi-props").onclick = async () => {
  if (PROPS_ABIERTA) { api().cerrar_propiedades(); return; }
  const imp = $("#pi-imp").value; if (!imp) { aviso("Elige una impresora"); return; }
  PROPS_ABIERTA = imp; Impresion.marcarDos();
  aviso("Abriendo la ventana de la impresora… puede tardar unos segundos", 3500);
  let r; try { r = await api().propiedades_impresora(imp); } catch (e) { r = { error: "No se pudieron abrir las propiedades" }; }
  PROPS_ABIERTA = "";
  Impresion.ajustadas = Impresion.ajustadas || new Set();
  if (r.ajustada) Impresion.ajustadas.add(imp);
  Impresion.marcarDos();
  if (r.error) aviso(r.error, 5000);
  else if (r.ok) aviso("Listo: se usará lo que elegiste en las propiedades de esta impresora", 3500);
  else if (r.cerrada) aviso("Se cerró la ventana de la impresora, sin cambios", 3000);
};

/* 11.0: «tilín» corto al terminar de mandar a imprimir (Configuración › Impresión) */
function sonidoListo() {
  try {
    const ac = new (window.AudioContext || window.webkitAudioContext)(), t = ac.currentTime;
    [[880, 0], [1318.5, .12]].forEach(([f, d]) => {
      const o = ac.createOscillator(), g = ac.createGain(); o.type = "sine"; o.frequency.value = f;
      g.gain.setValueAtTime(0, t + d); g.gain.linearRampToValueAtTime(.18, t + d + .02); g.gain.exponentialRampToValueAtTime(.001, t + d + .45);
      o.connect(g).connect(ac.destination); o.start(t + d); o.stop(t + d + .5);
    });
    setTimeout(() => ac.close(), 1200);
  } catch (e) { /* sin audio */ }
}

/* ------------------------------------------------------------------ decoración del mes */
const Temporada = {
  tema: null, cosas: [], ultimo: 0, corriendo: false, nieve: 0,
  DURA: 5000, CUANTOS: 46, DESCANSO: 120000,
  iniciar(tema) {
    this.tema = tema; this.cv = $("#lluvia"); this.ctx = this.cv.getContext("2d");
    document.querySelectorAll(".guirnalda").forEach(g => g.remove());
    if (!tema || !tema.acumula) {                    // 10.7.3: al apagar la decoración, la nieve acumulada también se va
      this.nieve = 0; document.querySelectorAll(".nieve-tapa").forEach(e => e.style.setProperty("--nieve", "0px")); }
    if (!tema) { this.cosas = []; this.medir(); return; }
    if (tema.picado) this.guirnalda("picado", tema.picado); else if (tema.guirnalda) this.guirnalda(tema.guirnalda);     // 11.5: uno solo
    // 11.0.2: de la decoración solo queda el adorno de hasta arriba (guirnalda o papel picado): sin dibujos
    // en los lados del fondo ni nieve sobre las tarjetas
    this.nieve = 0; document.querySelectorAll(".nieve-tapa").forEach(e => e.style.setProperty("--nieve", "0px"));
    this.cosas = []; this.medir();
  },
  volver() { requestAnimationFrame(() => this.fijas()); },
  /* 10.4: los adornos de temporada son fijos: se dibujan una sola vez (y al cambiar el tamaño de la ventana)
     en las orillas, siempre en el mismo lugar. No se mueven ni gastan nada después. */
  medir() { if (!this.cv) return; const r = devicePixelRatio || 1;
    this.cv.width = innerWidth * r; this.cv.height = innerHeight * r; this.ctx.setTransform(r, 0, 0, r, 0, 0); this.fijas(); },
  fijas() {
    const ctx = this.ctx, t = this.tema; ctx.clearRect(0, 0, innerWidth, innerHeight);
    if (!t || !t.lluvia || !t.lluvia.length || !t.dibujosFondo) return;     // 11.0.2: apagados
    let semilla = 7; const azar = () => (semilla = (semilla * 16807) % 2147483647) / 2147483647;
    const tipos = []; t.lluvia.forEach(([k, p]) => { for (let i = 0; i < Math.round(p * 20); i++) tipos.push(k); });
    // solo en los márgenes vacíos de los lados (nunca encima de botones o textos)
    const W = innerWidth, H = innerHeight, col = $(".columna"), lat = $(".lateral");
    const mi = col ? col.getBoundingClientRect().left - 14 : 0, md = lat ? W - lat.getBoundingClientRect().right - 14 : 0;
    const lados = [mi >= 26 ? [8, mi] : null, md >= 26 ? [W - md, W - 8] : null].filter(Boolean);
    if (!lados.length) return;
    for (let i = 0; i < 26; i++) {
      const [a0, a1] = lados[i % lados.length], k = tipos[Math.floor(azar() * tipos.length)];
      const c = { k, x: a0 + azar() * (a1 - a0), y: 120 + azar() * (H - 160), rot: azar() * 6.28,
        tam: k === "nieve" ? 3 + azar() * 4 : 7 + azar() * 7, color: t.colores[Math.floor(azar() * t.colores.length)] };
      ctx.globalAlpha = .55 + azar() * .35; this.dibujar(ctx, c);
    }
    ctx.globalAlpha = 1;
  },
  acumular() { this.nieve = Math.min(16, this.nieve + .8);
    document.querySelectorAll(".nieve-tapa").forEach(e => e.style.setProperty("--nieve", this.nieve + "px")); },
  dibujar(ctx, c) {
    ctx.save(); ctx.translate(c.x, c.y); ctx.rotate(c.rot); ctx.fillStyle = c.color; ctx.strokeStyle = c.color;
    const s = c.tam;
    switch (c.k) {
      case "nieve": ctx.rotate(-c.rot); ctx.fillStyle = "#fff"; ctx.strokeStyle = "rgba(110,130,190,.45)"; ctx.lineWidth = 1;
        ctx.beginPath(); ctx.arc(0, 0, s, 0, 7); ctx.fill(); ctx.stroke(); break;
      case "corazon": ctx.beginPath(); ctx.moveTo(0, s * .9);
        ctx.bezierCurveTo(-s * 1.4, -s * .1, -s * .6, -s * 1.2, 0, -s * .4);
        ctx.bezierCurveTo(s * .6, -s * 1.2, s * 1.4, -s * .1, 0, s * .9); ctx.fill(); break;
      case "estrella": ctx.beginPath(); for (let i = 0; i < 10; i++) { const r = i % 2 ? s * .45 : s, a = -Math.PI / 2 + i * Math.PI / 5;
        ctx.lineTo(Math.cos(a) * r, Math.sin(a) * r); } ctx.fill(); break;
      case "petalo": case "hoja": ctx.beginPath(); ctx.ellipse(0, 0, s * .5, s, 0, 0, 7); ctx.fill();
        if (c.k === "hoja") { ctx.strokeStyle = "rgba(0,0,0,.18)"; ctx.beginPath(); ctx.moveTo(0, -s); ctx.lineTo(0, s); ctx.stroke(); } break;
      case "globo": ctx.rotate(-c.rot); ctx.beginPath(); ctx.ellipse(0, 0, s * .8, s, 0, 0, 7); ctx.fill();
        ctx.strokeStyle = "rgba(30,42,74,.35)"; ctx.beginPath(); ctx.moveTo(0, s); ctx.quadraticCurveTo(4, s * 2, 0, s * 3); ctx.stroke(); break;
      case "burbuja": ctx.strokeStyle = "rgba(80,150,230,.6)"; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.arc(0, 0, s, 0, 7); ctx.stroke(); break;
      case "sol": ctx.beginPath(); ctx.arc(0, 0, s * .55, 0, 7); ctx.fill(); ctx.lineWidth = 2;
        for (let i = 0; i < 8; i++) { const a = i * Math.PI / 4; ctx.beginPath(); ctx.moveTo(Math.cos(a) * s * .8, Math.sin(a) * s * .8);
          ctx.lineTo(Math.cos(a) * s * 1.2, Math.sin(a) * s * 1.2); ctx.stroke(); } break;
      case "lapiz": case "crayola": ctx.fillRect(-s * 1.2, -s * .22, s * 2, s * .44);
        ctx.beginPath(); ctx.moveTo(s * .8, -s * .22); ctx.lineTo(s * 1.3, 0); ctx.lineTo(s * .8, s * .22); ctx.fill(); break;
      case "corbata": ctx.beginPath(); ctx.moveTo(-s * .25, -s); ctx.lineTo(s * .25, -s); ctx.lineTo(s * .45, s * .6);
        ctx.lineTo(0, s); ctx.lineTo(-s * .45, s * .6); ctx.fill(); break;
      case "clip": ctx.lineWidth = 2; ctx.beginPath(); ctx.roundRect(-s * .3, -s, s * .6, s * 2, s * .3); ctx.stroke(); break;
      default: ctx.fillRect(-s * .5, -s * .25, s, s * .5);          // confeti
    }
    ctx.restore();
  },
  guirnalda(tipo, colores) {
    const W = innerWidth, n = Math.ceil(W / 46), g = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    g.setAttribute("class", "guirnalda"); g.setAttribute("viewBox", `0 0 ${W} 40`); g.setAttribute("preserveAspectRatio", "none");
    const cols = colores || (tipo === "foquitos" ? ["#E8505B", "#F2C230", "#2FA86B", "#2E6FD8"] : this.tema.colores);
    let h = `<path d="M0 6 ${Array.from({ length: n }, (_, i) => `Q${i * 46 + 23} 22 ${(i + 1) * 46} 6`).join(" ")}" fill="none" stroke="rgba(30,42,74,.35)" stroke-width="1.4"/>`;
    for (let i = 0; i < n; i++) {
      const x = i * 46 + 23, y = 14, c = cols[i % cols.length];
      if (tipo === "foquitos") h += `<rect x="${x - 2}" y="${y - 2}" width="4" height="4" fill="#556"/><ellipse class="foco" cx="${x}" cy="${y + 7}" rx="4.5" ry="7" fill="${c}" style="animation-delay:${(i % 3) * .6}s"/>`;
      else if (tipo === "corazones") h += `<path d="M${x} ${y + 12} C${x - 10} ${y + 4} ${x - 6} ${y - 4} ${x} ${y + 2} C${x + 6} ${y - 4} ${x + 10} ${y + 4} ${x} ${y + 12}Z" fill="${c}"/>`;
      else if (tipo === "flores") h += `${[0, 72, 144, 216, 288].map(a => `<circle cx="${x + Math.cos(a / 57.3) * 5}" cy="${y + 4 + Math.sin(a / 57.3) * 5}" r="4" fill="${c}"/>`).join("")}<circle cx="${x}" cy="${y + 4}" r="3" fill="#F2C230"/>`;
      else if (tipo === "estrellas") h += `<path d="M${Array.from({ length: 10 }, (_, k) => { const r = k % 2 ? 4 : 9, t = -Math.PI / 2 + k * Math.PI / 5; return `${(x + Math.cos(t) * r).toFixed(1)} ${(y + 7 + Math.sin(t) * r).toFixed(1)}`; }).join(" L")}Z" fill="${c}" stroke="#C99A1E" stroke-width=".8"/>`;      // 11.5
      else if (tipo === "hojas") h += `<path d="M${x} ${y - 2} C${x + 11} ${y + 3} ${x + 9} ${y + 14} ${x} ${y + 19} C${x - 9} ${y + 14} ${x - 11} ${y + 3} ${x} ${y - 2}Z M${x} ${y} L${x} ${y + 17}" fill="${c}" stroke="rgba(80,45,15,.45)" stroke-width=".9" transform="rotate(${i % 2 ? 16 : -16} ${x} ${y})"/>`;
      else if (tipo === "banderines") h += `<path d="M${x - 11} ${y - 2} L${x + 11} ${y - 2} L${x} ${y + 18}Z" fill="${c}"/>`;
      else if (tipo === "picado") h += `<rect x="${x - 18}" y="${y - 6}" width="36" height="26" fill="${c}" opacity=".92"/><circle cx="${x}" cy="${y + 6}" r="4" fill="var(--papel)"/><path d="M${x - 18} ${y + 20} l6 -5 6 5 6 -5 6 5 6 -5 6 5" fill="var(--papel)"/>`;
    }
    g.innerHTML = h + `<style>.foco{animation:brilla 1.8s ease-in-out infinite}@keyframes brilla{50%{opacity:.45}}</style>`;
    document.body.appendChild(g);
  },
};

/* ------------------------------------------------------------------ arranque */
function quitarArranque() { const a = $("#arranque"); if (!a) return; a.classList.add("fuera"); setTimeout(() => a.remove(), 300); }
setTimeout(quitarArranque, 15000);                                       // por si algo falla, nunca se queda tapando
async function empezar() {
  Diag.marca("empezar");
  try { URLP = await api().url_paginas(); } catch (e) { URLP = null; }
  Anotar.armar();
  await cargarInicio();
  quitarArranque();                                                      // 11.4
  Diag.marca("inicio");
  const t = await api().listo();
  Diag.marca("listo");
  if (DATOS && DATOS.gpu_forzada === "prueba") setTimeout(pruebaGpu, 600);      // 11.0.8
  try { const tr = await api().tarea_inicial(); if (tr) setTimeout(() => hacerTarea(tr), 300); } catch (e) { /* nada */ }   // 11.0
  setTimeout(() => { try { api().guardar_diagnostico(window.diagInforme ? diagInforme() : {}); } catch (e) {} }, 60000);
  $("#m-abrir").textContent = `${t.toFixed(1)} s`;
  const est = await api().estado_instalacion();
  if (est.exe && est.windows && !est.instalada) $("#btn-instalar").hidden = false;
  // 10.1: la memoria se mide solo con el Inicio a la vista y cada 20 s (contar los procesos cuesta en una PC vieja)
  const mem = async () => { if (document.hidden || ACTIVO) return; const m = await api().memoria();
    $("#m-prog").textContent = `${m.programa} MB`; $("#m-edge").textContent = m.edge ? `${m.edge} MB` : "—"; };
  setTimeout(mem, 10000); setInterval(mem, 30000);
  if (window.alArrancar) alArrancar(t);
}
if (window.pywebview && window.pywebview.api) empezar();
else window.addEventListener("pywebviewready", empezar);

/* beta 9: mientras un panel se desliza, vidrio simple (sin tirones); el líquido vuelve al terminar */
for (const [obj, fns] of [[Impresion, ["abrir", "cerrar"]], [Herr, ["abrir", "cerrar"]], [Estudio, ["abrir", "cerrar"]], [Paleta, ["abrir"]]])
  for (const f of fns) { const orig = obj[f]; obj[f] = function (...a) { Cristal.pausa(700); return orig.apply(this, a); }; }

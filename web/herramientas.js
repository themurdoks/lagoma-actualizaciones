/* Lector PDF La Goma 10 — herramientas en panel que se desliza (beta 3):
   Separar páginas, Cambiar tamaño, Hacer más ligero, Poner/Quitar contraseña, PDF a Word y Juntar PDF.
   Mismo panel, mismas animaciones que Imprimir. Lo pesado lo hace Python. */
"use strict";

/* ------------------------------------------------------------------ diálogo de vidrio (preguntas) */
const Dialogo = {
  abrir({ titulo, texto = "", botones = [["Aceptar", "rojo", true]], campo = null }) {
    return new Promise(resolver => {
      const velo = document.createElement("div");
      velo.className = "velo dlg-velo";
      velo.innerHTML = `<div class="dlg vidrio">
        <div class="tit dlg-tit">${esc(titulo)}</div><div class="dlg-txt">${texto}</div>
        ${campo ? `<input class="dlg-campo" type="${campo.tipo || "text"}" placeholder="${esc(campo.ayuda || "")}">` : ""}
        <div class="dlg-botones">${botones.map(([t, c], k) => `<button class="btn ${c || "suave"}" data-k="${k}">${esc(t)}</button>`).join("")}</div></div>`;
      document.body.appendChild(velo);
      const inp = velo.querySelector(".dlg-campo");
      const cerrar = v => { velo.classList.add("saliendo"); setTimeout(() => velo.remove(), 220);
        document.removeEventListener("keydown", tecla, true); resolver(v); };
      const valor = k => campo ? (botones[k][2] ? inp.value : null) : botones[k][2];
      velo.querySelectorAll(".dlg-botones button").forEach(b => b.onclick = () => cerrar(valor(+b.dataset.k)));
      velo.onclick = e => { if (e.target === velo) cerrar(campo ? null : undefined); };
      const tecla = e => {
        if (e.key === "Escape") { e.stopPropagation(); cerrar(campo ? null : undefined); }
        else if (e.key === "Enter") { e.stopPropagation(); e.preventDefault();
          const k = botones.findIndex(b => b[1] === "rojo"); cerrar(valor(k < 0 ? 0 : k)); }
      };
      document.addEventListener("keydown", tecla, true);
      setTimeout(() => (inp || velo.querySelector(".btn.rojo") || velo.querySelector(".btn")).focus(), 30);
    });
  },
  clave(nombre, mal) {
    return this.abrir({ titulo: "Este PDF tiene contraseña",
      texto: (mal ? '<b style="color:var(--rojo)">Esa contraseña no es.</b> ' : "") + `Escribe la contraseña de «${esc(nombre)}».`,
      campo: { tipo: "password", ayuda: "Contraseña" }, botones: [["Cancelar", "suave", false], ["Abrir", "rojo", true]] });
  },
};

/* ------------------------------------------------------------------ panel genérico */
const Herr = {
  abierto: null, doc: null,
  // claves que ya tienen panel nuevo (lo demás abre su ventana clásica)
  tiene: c => ["separar", "tamano", "ligero", "proteger", "quitar", "aword", "juntar", "varios", "convertir", "fotos", "firmar", "ocr"].includes(c),
  necesitaDoc: c => !["juntar", "varios", "convertir", "fotos"].includes(c),

  async abrir(clave, extra) {
    if (this.necesitaDoc(clave) && !ACTIVO) {
      aviso("Primero abre el PDF con el que vas a trabajar");
      await abrirDialogo();
      if (!ACTIVO) return;
    }
    if (Impresion.abierto) Impresion.cerrar(true);
    if (this.abierto) this.cerrar(true);
    this.doc = ACTIVO; this.abierto = clave;
    const def = HERRAMIENTAS[clave], p = $("#panel-herr");
    p.innerHTML = `<div class="pi-cab escalon"><div><div class="tit pi-tit">${def.titulo}</div>
        <div class="pi-doc">${esc(this.doc && this.necesitaDoc(clave) ? this.doc.nombre : def.sub || (this.doc ? this.doc.nombre : ""))}</div></div>
        <button class="icono-btn" data-cerrar title="Cerrar (Esc)"><svg viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18" stroke="currentColor" stroke-width="2" fill="none" stroke-linecap="round"/></svg></button></div>
      <div class="pi-cuerpo" id="h-cuerpo"></div>
      <div class="h-resultado" id="h-resultado" hidden></div>
      <button class="pi-boton" id="h-boton"><span class="pi-relleno" id="h-relleno"></span><span class="pi-txt" id="h-txt">…</span></button>`;
    p.querySelector("[data-cerrar]").onclick = () => this.cerrar();
    $("#h-boton").onclick = () => this.accion();
    p.classList.toggle("ancho", !!def.ancho);
    document.body.classList.toggle("panel-ancho", !!def.ancho);
    await def.armar($("#h-cuerpo"), this.doc, extra || {});
    p.querySelectorAll(".pi-cuerpo > *").forEach(e => e.classList.add("escalon"));
    p.querySelectorAll(".escalon").forEach((e, i) => e.style.transitionDelay = `${100 + i * 30}ms`);
    requestAnimationFrame(() => { p.classList.add("abierto"); p.setAttribute("aria-hidden", "false");
      if (ACTIVO) { document.body.classList.add("con-panel"); setTimeout(() => Visor.medir(), 560); } });
    def.revisar && def.revisar();
  },
  cerrar(rapido) {
    if (this.ocupado && !rapido) { aviso("Espera a que termine"); return; }
    if (this.abierto === "firmar") Firma.cancelar();
    const vv = $("#v-vista"); if (vv) vv.classList.remove("ver");
    const p = $("#panel-herr");
    p.querySelectorAll(".escalon").forEach(e => e.style.transitionDelay = "0ms");
    p.classList.remove("abierto"); p.setAttribute("aria-hidden", "true");
    this.abierto = null;
    document.body.classList.remove("panel-ancho");
    if (!Impresion.abierto) { document.body.classList.remove("con-panel"); setTimeout(() => { if (ACTIVO) Visor.medir(); }, 560); }
  },
  boton(txt, clase = "", desact = false) {
    const b = $("#h-boton"); if (!b) return;
    b.className = "pi-boton" + (clase ? " " + clase : ""); b.disabled = desact;
    $("#h-txt").innerHTML = txt; if (clase !== "enviando") $("#h-relleno").style.width = "0";
  },
  progreso(k, t) { const r = $("#h-relleno"); if (!r || !this.ocupado) return;     // (un aviso tardío no tapa el «Listo»)
    r.style.width = `${Math.max(6, 100 * k / t)}%`;
    $("#h-txt").textContent = t > 1 ? `Página ${k} de ${t}…` : "Trabajando…"; },
  async accion() {
    const def = HERRAMIENTAS[this.abierto]; if (!def || this.ocupado || $("#h-boton").disabled) return;
    this.ocupado = true;
    this.boton(def.trabajando || "Trabajando…", "enviando", true); $("#h-relleno").style.width = "8%";
    let r;
    try { r = await def.hacer(this.doc); } catch (ex) { r = { error: String(ex) }; }
    this.ocupado = false;
    if (r && r.colocando) return;
    if (!r || r.cancelado) { def.revisar ? def.revisar() : this.boton(def.boton); return; }
    if (r.error) { aviso(r.error, 4500); def.revisar ? def.revisar() : this.boton(def.boton); return; }
    $("#h-relleno").style.width = "100%";
    if (def.despues) def.despues(r);
    if (this.abierto) this.boton(`${PALOMITA} ${r.listo || "¡Listo!"}`, "listo", true);
  },
  resultado(html) { const e = $("#h-resultado"); e.innerHTML = html; e.hidden = false; },
};
window.Herr = Herr;
const PALOMITA = '<svg viewBox="0 0 24 24" width="22" height="22"><path d="M5 12.5l4.5 4.5L19 7.5" stroke="#fff" stroke-width="2.6" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>';

function seg(campo, opciones, valor) {
  return `<div class="seg ancho" data-campo="${campo}">${opciones.map(([v, t, ayuda]) =>
    `<button data-v="${v}" ${ayuda ? `title="${esc(ayuda)}"` : ""}>${t}</button>`).join("")}</div>`;
}
function activarSegs(raiz, estado, alCambiar) {
  raiz.querySelectorAll(".seg").forEach(sg => {
    requestAnimationFrame(() => Impresion.marcarSeg(sg, estado[sg.dataset.campo], true));
    sg.addEventListener("click", e => {
      const b = e.target.closest("button"); if (!b || b.disabled) return;
      estado[sg.dataset.campo] = b.dataset.v; Impresion.marcarSeg(sg, b.dataset.v); alCambiar && alCambiar(sg.dataset.campo);
    });
  });
}
function interruptor(id, texto, on) {
  return `<label class="sw"><input type="checkbox" id="${id}" ${on ? "checked" : ""}><span class="sw-p"></span><span>${texto}</span></label>`;
}
function enlacesResultado(r) {
  const ruta = JSON.stringify(r.ruta || r.carpeta || "").replace(/"/g, "&quot;");
  return `<div class="h-enlaces">${r.ruta && r.ruta.toLowerCase().endsWith(".pdf") ? `<button class="link" onclick='abrirRutas([${ruta}])'>Abrir aquí</button>` : ""}
    ${r.ruta && !r.ruta.toLowerCase().endsWith(".pdf") ? `<button class="link" onclick='api().abrir_archivo(${ruta})'>Abrir</button>` : ""}
    <button class="link" onclick='api().mostrar_en_carpeta(${ruta})'>Mostrar en la carpeta</button></div>`;
}
/* número que sube o baja poco a poco (para tamaños de archivo) */
function contar(el, desde, hasta, fmt, ms = 900) {
  if (quieto()) { el.textContent = fmt(hasta); return; }
  const t0 = performance.now();
  const paso = t => { const k = Math.min(1, (t - t0) / ms), e = 1 - Math.pow(1 - k, 3);
    el.textContent = fmt(desde + (hasta - desde) * e); if (k < 1) requestAnimationFrame(paso); };
  requestAnimationFrame(paso);
}
const legible = n => n < 1024 ? `${n.toFixed(0)} bytes` : n < 1048576 ? `${(n / 1024).toFixed(1)} KB` : `${(n / 1048576).toFixed(1)} MB`;

/* ------------------------------------------------------------------ cada herramienta */
const HERRAMIENTAS = {
  /* ---------- separar páginas: se eligen tocando las miniaturas */
  separar: {
    titulo: "Separar páginas", boton: "Guardar", trabajando: "Guardando…",
    async armar(c, doc) {
      this.sel = new Set([doc.pag || 0]); this.est = { modo: "uno" }; this.ultimo = doc.pag || 0;
      c.innerHTML = `<div class="pi-et">TOCA LAS PÁGINAS QUE QUIERES</div>
        <div class="h-rejilla" id="h-rejilla">${Array.from({ length: doc.paginas }, (_, n) =>
          `<button class="h-pag" data-n="${n}" style="aspect-ratio:${doc.tamanos[n][0]}/${doc.tamanos[n][1]};animation-delay:${Math.min(n, 24) * 22}ms"><span>${n + 1}</span></button>`).join("")}</div>
        <div class="h-atajos"><button class="link" data-a="todas">Todas</button><button class="link" data-a="ninguna">Ninguna</button>
          <button class="link" data-a="impares">Impares</button><button class="link" data-a="pares">Pares</button></div>
        <div class="pi-et">O ESCRÍBELAS</div><input class="pi-rango" id="h-rango" placeholder="Por ejemplo: 1-3, 5, 8-10">
        <div class="pi-et">CÓMO GUARDARLAS</div>
        ${seg("modo", [["uno", "Un PDF con todas"], ["cada", "Un PDF por página"]])}
        <div class="pi-resumen" id="h-res"></div>`;
      activarSegs(c, this.est, () => this.revisar());
      const rej = $("#h-rejilla");
      rej.querySelectorAll(".h-pag").forEach(b => b.onclick = e => {
        const n = +b.dataset.n;
        if (e.shiftKey) { const [a, z] = [Math.min(this.ultimo, n), Math.max(this.ultimo, n)];
          for (let k = a; k <= z; k++) this.sel.add(k); }
        else this.sel.has(n) ? this.sel.delete(n) : this.sel.add(n);
        this.ultimo = n; this.pintar(true);
      });
      c.querySelectorAll(".h-atajos button").forEach(b => b.onclick = () => {
        const a = b.dataset.a, todas = [...Array(doc.paginas).keys()];
        this.sel = new Set(a === "todas" ? todas : a === "ninguna" ? [] : todas.filter(n => (n % 2 === 0) === (a === "impares")));
        this.pintar(true);
      });
      let t; $("#h-rango").oninput = e => { clearTimeout(t); t = setTimeout(async () => {
        const r = await api().rangos(e.target.value, doc.paginas);
        e.target.classList.toggle("mal", !!r.error && e.target.value.trim() !== "");
        if (!r.error) { this.sel = new Set(r.paginas); this.pintar(false); }
      }, 300); };
      this.pintar(true);
      // miniaturas, de a poco
      (async () => { for (const b of rej.querySelectorAll(".h-pag")) {
        if (Herr.abierto !== "separar") return;
        const u = await srcPagina(doc, +b.dataset.n, ANCHO_MINI); if (u) b.style.backgroundImage = `url(${u})`;
      } })();
    },
    pintar(escribir) {
      document.querySelectorAll("#h-rejilla .h-pag").forEach(b => b.classList.toggle("sel", this.sel.has(+b.dataset.n)));
      if (escribir) $("#h-rango").value = rangosTexto([...this.sel]);
      this.revisar();
    },
    revisar() {
      const n = this.sel.size;
      $("#h-res").textContent = n ? `${n} de ${pl(Herr.doc.paginas, "página")}` : "Elige al menos una página";
      Herr.boton(n ? (this.est.modo === "cada" ? `Guardar ${n} PDF por separado` : `Guardar ${n} página${n === 1 ? "" : "s"} en un PDF`)
        : "Elige páginas", n ? "" : "gris", !n);
    },
    hacer: doc => api().separar(doc.id, [...HERRAMIENTAS.separar.sel].sort((a, b) => a - b), HERRAMIENTAS.separar.est.modo === "cada"),
    despues(r) { r.listo = "Guardado"; Herr.resultado(`<div class="h-ok">✓ ${esc(r.texto)}</div>${enlacesResultado(r)}`); },
  },

  /* ---------- cambiar tamaño de hoja (cambia el documento; Ctrl+Z para deshacer) */
  tamano: {
    titulo: "Cambiar tamaño de hoja", boton: "Aplicar", trabajando: "Acomodando las páginas…",
    async armar(c, doc) {
      const t = await api().tamano_actual(doc.id);
      this.est = { cuales: "todas" };
      c.innerHTML = `<div class="h-ahora"><span>Ahora</span><b>${esc(t.texto || "")}</b></div>
        <div class="pi-et">NUEVO TAMAÑO</div>
        <div class="h-papeles">${t.papeles.map((p, k) => { const [n, m] = p.split(" (");
          return `<button class="h-papel ${k === 0 ? "sel" : ""}" data-p="${esc(p)}"><span class="h-hojita" style="aspect-ratio:${medida(m)}"></span><b>${esc(n)}</b><small>${esc((m || "").replace(")", ""))}</small></button>`; }).join("")}</div>
        <div class="pi-et">MARGEN</div>
        <div class="pi-copias h-margen"><button data-d="-1">−</button><input id="h-margen" value="0"><button data-d="1">+</button><span class="h-mm">mm</span></div>
        <div class="pi-et">PÁGINAS</div>
        ${seg("cuales", [["todas", "Todas"], ["distintas", "Las que no son"], ["rango", "Algunas"]])}
        <input class="pi-rango" id="h-rango" placeholder="Por ejemplo: 1-3, 5" hidden>
        <div class="pi-resumen">Cada página se acomoda completa en el tamaño nuevo, sin cortarse. Útil para dejar todo en carta antes de imprimir.</div>`;
      this.papel = t.papeles[0];
      c.querySelectorAll(".h-papel").forEach(b => b.onclick = () => {
        c.querySelectorAll(".h-papel").forEach(x => x.classList.toggle("sel", x === b)); this.papel = b.dataset.p; });
      c.querySelectorAll(".h-margen button").forEach(b => b.onclick = () => {
        const i = $("#h-margen"); i.value = Math.max(0, Math.min(30, (parseInt(i.value) || 0) + +b.dataset.d)); });
      activarSegs(c, this.est, () => { $("#h-rango").hidden = this.est.cuales !== "rango"; });
      Herr.boton("Aplicar");
    },
    hacer: doc => api().aplicar_tamano(doc.id, HERRAMIENTAS.tamano.papel, parseInt($("#h-margen").value) || 0,
      HERRAMIENTAS.tamano.est.cuales, ($("#h-rango") || {}).value || ""),
    despues(r) {
      r.listo = "Listo"; Visor.recargar(r, true);
      aviso(`✓ ${r.texto}. Guárdalo con Ctrl+S (Ctrl+Z para deshacer)`, 4500);
      setTimeout(() => Herr.cerrar(), 1200);
    },
  },

  /* ---------- hacer más ligero */
  ligero: {
    titulo: "Hacer más ligero", boton: "Hacer más ligero y guardar…", trabajando: "Comprimiendo…",
    async armar(c, doc) {
      const p = await api().peso(doc.id); this.peso = p; this.nivel = "recomendada";
      const nombres = { ligera: ["Ligera", icono("pluma", 22)], recomendada: ["Recomendada", icono("estrella", 22)], maxima: ["Máxima", icono("prensa", 22)] };
      c.innerHTML = `<div class="h-ahora"><span>Pesa ahora</span><b class="h-grande">${p.texto}</b></div>
        <div class="pi-et">QUÉ TANTO</div>
        <div class="h-niveles">${Object.entries(p.niveles).map(([k, d]) => `<button class="h-nivel ${k === this.nivel ? "sel" : ""}" data-k="${k}">
          <span class="h-nivel-ico">${nombres[k][1]}</span><span><b>${nombres[k][0]}</b><small>${esc(d)}</small></span></button>`).join("")}</div>
        ${interruptor("h-gris", "Pasar imágenes a blanco y negro (aún más ligero)", false)}
        <div class="pi-resumen">Para correo, SAT o portales. Se guarda una copia; el original no cambia.</div>`;
      c.querySelectorAll(".h-nivel").forEach(b => b.onclick = () => {
        c.querySelectorAll(".h-nivel").forEach(x => x.classList.toggle("sel", x === b)); this.nivel = b.dataset.k; });
      Herr.boton(this.boton);
    },
    hacer: doc => api().comprimir(doc.id, HERRAMIENTAS.ligero.nivel, $("#h-gris").checked),
    despues(r) {
      const menos = r.antes ? Math.round((1 - r.despues / r.antes) * 100) : 0;
      r.listo = menos >= 3 ? `${menos}% más ligero` : "Guardado";
      Herr.resultado(`<div class="h-compara"><div><small>Antes</small><b>${r.antes_txt}</b></div><span>→</span>
          <div><small>Ahora</small><b class="h-verde" id="h-ahora-n">${r.antes_txt}</b></div></div>
        <div class="h-barra"><span id="h-barra-n" style="width:100%"></span></div>
        ${menos < 3 ? '<div class="pi-resumen">Este PDF ya estaba optimizado. Prueba «Máxima» o blanco y negro.</div>' : ""}
        ${enlacesResultado(r)}`);
      requestAnimationFrame(() => { $("#h-barra-n").style.width = `${Math.max(3, 100 - menos)}%`;
        contar($("#h-ahora-n"), r.antes, r.despues, legible, 1100); });
    },
  },

  /* ---------- contraseñas */
  proteger: {
    titulo: "Poner contraseña", boton: "Guardar copia protegida…", trabajando: "Guardando…",
    armar(c) {
      c.innerHTML = `<div class="pi-et">CONTRASEÑA</div><input class="pi-rango h-clave" id="h-c1" type="password" autocomplete="new-password">
        <div class="pi-et">REPÍTELA</div><input class="pi-rango h-clave" id="h-c2" type="password" autocomplete="new-password">
        ${interruptor("h-ver", "Mostrar", false)}
        <div class="h-checks"><div id="h-k1">○ Al menos 4 caracteres</div><div id="h-k2">○ Las dos son iguales</div></div>
        <div class="pi-resumen">Si se olvida la contraseña no hay forma de abrir el archivo. Cifrado AES de 256 bits. Se guarda una copia; el original no cambia.</div>`;
      ["#h-c1", "#h-c2"].forEach(s => $(s).oninput = () => this.revisar());
      $("#h-ver").onchange = e => ["#h-c1", "#h-c2"].forEach(s => $(s).type = e.target.checked ? "text" : "password");
      setTimeout(() => $("#h-c1").focus(), 500);
    },
    revisar() {
      const a = $("#h-c1").value, b = $("#h-c2").value, ok1 = a.length >= 4, ok2 = ok1 && a === b;
      $("#h-k1").className = ok1 ? "ok" : ""; $("#h-k1").textContent = (ok1 ? "✓" : "○") + " Al menos 4 caracteres";
      $("#h-k2").className = ok2 ? "ok" : ""; $("#h-k2").textContent = (ok2 ? "✓" : "○") + " Las dos son iguales";
      Herr.boton(this.boton, ok2 ? "" : "gris", !ok2);
    },
    hacer: doc => api().proteger(doc.id, $("#h-c1").value),
    despues(r) { r.listo = "Protegido"; Herr.resultado(`<div class="h-ok">${icono("candado", 18)} ${esc(r.texto)}</div>${enlacesResultado(r)}`); },
  },
  quitar: {
    titulo: "Quitar contraseña", boton: "Guardar copia sin contraseña…", trabajando: "Guardando…",
    armar(c, doc) {
      c.innerHTML = doc.cifrado
        ? `<div class="h-candado">${icono("candado_abierto", 44)}</div><div class="pi-resumen">Ya abriste este PDF con su contraseña. Se guardará una copia que se abre sin pedirla.</div>`
        : `<div class="h-candado">${icono("candado", 44)}</div><div class="pi-resumen">Este PDF no pide contraseña para abrirse.<br>
           Si tienes uno protegido, ábrelo aquí (te pedirá la contraseña) y luego usa esta opción.</div>`;
      Herr.boton(doc.cifrado ? this.boton : "No hace falta", doc.cifrado ? "" : "gris", !doc.cifrado);
    },
    hacer: doc => api().quitar_clave(doc.id),
    despues(r) { r.listo = "Listo"; Herr.resultado(`<div class="h-ok">✓ ${esc(r.texto)}</div>${enlacesResultado(r)}`); },
  },

  /* ---------- PDF a Word */
  aword: {
    titulo: "PDF a Word", boton: "Crear Word…", trabajando: "Convirtiendo…",
    async armar(c) {
      const m = await api().motor_word(); this.word = m.word;
      c.innerHTML = `<div class="h-motor ${m.word ? "ok" : ""}"><span class="h-motor-ico">W</span><div><b>Se convierte con ${esc(m.texto)}</b>
          <small>${m.word ? "Word reconstruye párrafos, tablas e imágenes." : "Texto, tablas e imágenes con su formato básico; diseños complicados pueden moverse."}</small></div></div>
        ${interruptor("h-ocr", "Leer páginas escaneadas (OCR, más lento)", true)}
        ${m.word ? interruptor("h-basico", "No usar Word (conversión propia)", false) : ""}`;
      Herr.boton(this.boton);
    },
    hacer: doc => api().a_word(doc.id, $("#h-ocr").checked, $("#h-basico") ? $("#h-basico").checked : false),
    despues(r) { r.listo = "Word creado"; Herr.resultado(`<div class="h-ok">✓ ${esc(r.nombre)}</div>${enlacesResultado(r)}`); },
  },

  /* ---------- juntar PDF: lista que se reacomoda arrastrando */
  juntar: {
    titulo: "Juntar PDF", sub: "En el orden de la lista (arrástralos para cambiarlo)", boton: "Juntar", trabajando: "Juntando…",
    armar(c) {
      this.lista = this.lista && this.lista.length ? this.lista : [];
      c.innerHTML = `<div class="pi-et">ARCHIVOS</div><div class="h-lista" id="h-lista"></div>
        <button class="h-agregar" id="h-agregar">+ Agregar PDF…</button>
        <div class="pi-resumen" id="h-res"></div>`;
      $("#h-agregar").onclick = async () => { const nuevos = await api().elegir_pdfs(); this.agregar(nuevos); };
      this.pintar();
      if (!this.lista.length) setTimeout(() => $("#h-agregar").click(), 450);
      if (ACTIVO && ACTIVO.ruta && !this.lista.length) this.agregar([{ ruta: ACTIVO.ruta, nombre: ACTIVO.nombre, paginas: ACTIVO.paginas }]);
    },
    agregar(nuevos) {
      for (const a of nuevos) {
        if (a.error) { aviso(`${a.nombre}: ${a.error}`, 3500); continue; }
        if (!this.lista.some(x => x.ruta === a.ruta)) this.lista.push(a);
      }
      this.pintar();
    },
    pintar() {
      const l = $("#h-lista"); if (!l) return;
      l.innerHTML = this.lista.map((a, k) => `<div class="h-item" draggable="true" data-k="${k}" style="animation-delay:${k * 40}ms">
          <span class="h-asa">⋮⋮</span><span class="h-num">${k + 1}</span>
          <span class="h-mini">${a.mini ? `<img src="${a.mini}">` : ""}</span>
          <span class="h-nom"><b>${esc(a.nombre)}</b><small>${pl(a.paginas || "?", "página")}</small></span>
          <button class="h-quitar" data-q="${k}" title="Quitar">×</button></div>`).join("")
        || '<div class="vacio" style="padding:8px 0">Agrega dos o más PDF.</div>';
      l.querySelectorAll(".h-quitar").forEach(b => b.onclick = () => {
        const it = b.closest(".h-item"); it.classList.add("fuera");
        setTimeout(() => { this.lista.splice(+b.dataset.q, 1); this.pintar(); }, 220); });
      // arrastrar para reacomodar (con hueco animado)
      let origen = null;
      l.querySelectorAll(".h-item").forEach(it => {
        it.ondragstart = e => { origen = +it.dataset.k; it.classList.add("arrastrando"); e.dataTransfer.effectAllowed = "move";
          e.dataTransfer.setData("text/plain", "x"); };
        it.ondragend = () => { it.classList.remove("arrastrando"); l.querySelectorAll(".h-item").forEach(x => x.classList.remove("hueco-a", "hueco-d")); };
        it.ondragover = e => { e.preventDefault(); e.stopPropagation(); const r = it.getBoundingClientRect(), arriba = e.clientY < r.top + r.height / 2;
          l.querySelectorAll(".h-item").forEach(x => x.classList.remove("hueco-a", "hueco-d"));
          if (+it.dataset.k !== origen) it.classList.add(arriba ? "hueco-a" : "hueco-d"); };
        it.ondrop = e => { e.preventDefault(); e.stopPropagation(); if (origen === null) return;
          const r = it.getBoundingClientRect(); let destino = +it.dataset.k + (e.clientY < r.top + r.height / 2 ? 0 : 1);
          const [a] = this.lista.splice(origen, 1); if (destino > origen) destino--; this.lista.splice(destino, 0, a);
          origen = null; this.pintar(); };
      });
      const n = this.lista.length, pags = this.lista.reduce((s, a) => s + (a.paginas || 0), 0);
      $("#h-res").textContent = n ? `${pl(n, "archivo")} · ${pl(pags, "página")} en total` : "";
      Herr.boton(n >= 2 ? `Juntar ${n} PDF` : "Agrega al menos 2 PDF", n >= 2 ? "" : "gris", n < 2);
    },
    hacer: () => api().juntar(HERRAMIENTAS.juntar.lista.map(a => a.ruta)),
    despues(r) {
      r.listo = `${r.paginas} páginas juntas`;
      HERRAMIENTAS.juntar.lista = [];
      setTimeout(() => { Herr.cerrar(true); nuevoDocumento(r); aviso("Listo. Guárdalo con Ctrl+S"); }, 900);
    },
  },
};

/* ---------- Word o imágenes a PDF (beta 5) */
HERRAMIENTAS.convertir = {
  titulo: "Word o imágenes a PDF", sub: "Se unen en el orden de la lista", boton: "Crear PDF", trabajando: "Convirtiendo…",
  async armar(c, doc, extra) {
    this.lista = []; this.papel = this.papel || "Carta";
    const m = await api().motor_convertir();
    c.innerHTML = `<div class="pi-et">ARCHIVOS</div><div class="h-lista" id="h-lista"></div>
      <div class="h-fila2"><button class="h-agregar" id="h-agregar">+ Agregar archivos…</button>
        <button class="h-agregar chico" id="h-ordenar" title="Ordenar por nombre">A→Z</button></div>
      <div class="pi-et">HOJA</div>
      <div class="h-papeles">${[["Carta", "21.6/27.9"], ["Oficio", "21.6/34"], ["A4", "21/29.7"], ["real", "4/3"]].map(([p, r]) =>
        `<button class="h-papel ${p === this.papel ? "sel" : ""}" data-p="${p}"><span class="h-hojita" style="aspect-ratio:${r}${p === "real" ? ";border-style:dashed" : ""}"></span><b>${p === "real" ? "Igual que la foto" : p}</b></button>`).join("")}</div>
      <div class="pi-et">MARGEN</div>
      <div class="pi-copias h-margen"><button data-d="-1">−</button><input id="h-margen" value="5"><button data-d="1">+</button><span class="h-mm">mm</span></div>
      <div class="h-motor ${m.motor === "word" ? "ok" : ""}" style="margin-top:14px"><span class="h-motor-ico">W</span><div><b>Word se convierte con ${esc(m.texto)}</b>
        <small>${m.motor === "word" ? "Queda igual que en Word." : "Sin Word: texto, tablas e imágenes con formato básico."}</small></div></div>`;
    c.querySelectorAll(".h-papel").forEach(b => b.onclick = () => {
      c.querySelectorAll(".h-papel").forEach(x => x.classList.toggle("sel", x === b)); this.papel = b.dataset.p; });
    c.querySelectorAll(".h-margen button").forEach(b => b.onclick = () => {
      const i = $("#h-margen"); i.value = Math.max(0, Math.min(30, (parseInt(i.value) || 0) + +b.dataset.d)); });
    $("#h-agregar").onclick = async () => this.agregar(await api().elegir_para_convertir(false));
    $("#h-ordenar").onclick = () => { this.lista.sort((a, b) => a.nombre.localeCompare(b.nombre, "es", { numeric: true })); this.pintar(); };
    if (extra.rutas) this.agregar(await Promise.all(extra.rutas.map(r => api().info_para_convertir(r))));
    else { this.pintar(); setTimeout(() => $("#h-agregar").click(), 450); }
  },
  agregar(nuevos) {
    for (const a of nuevos) { if (a.error) { aviso(`${a.nombre}: ${a.error}`, 3500); continue; }
      if (!this.lista.some(x => x.ruta === a.ruta)) this.lista.push(a); }
    this.pintar();
  },
  pintar() {
    const l = $("#h-lista"); if (!l) return;
    l.innerHTML = this.lista.map((a, k) => `<div class="h-item" draggable="true" data-k="${k}" style="animation-delay:${k * 40}ms">
        <span class="h-asa">⋮⋮</span><span class="v-estado ${a.estado || ""}" id="v-e${k}">${a.estado === "ok" ? "✓" : k + 1}</span>
        <span class="h-mini">${a.mini ? `<img src="${a.mini}">` : `<span class="v-tipo ${a.tipo}" style="display:block;margin:12px 2px">${a.tipo === "word" ? "W" : "PDF"}</span>`}</span>
        <span class="h-nom"><b>${esc(a.nombre)}</b><small>${a.tipo === "word" ? "Word" : a.tipo === "foto" ? "Foto" : `PDF · ${a.paginas || "?"} pág.`}</small></span>
        <button class="h-quitar" data-q="${k}" title="Quitar">×</button></div>`).join("")
      || '<div class="vacio" style="padding:8px 0">Agrega documentos de Word, fotos o PDF.</div>';
    arrastrable(l, this.lista, () => this.pintar());
    const n = this.lista.length;
    if (!Herr.ocupado) Herr.boton(n ? `Crear PDF con ${n} archivo${n === 1 ? "" : "s"}` : "Agrega archivos", n ? "" : "gris", !n);
  },
  hacer: () => { const v = HERRAMIENTAS.convertir;
    return api().convertir(v.lista.map(a => a.ruta), v.papel, parseInt($("#h-margen").value) || 0); },
  despues(r) {
    r.listo = `PDF de ${pl(r.paginas, "página")}`;
    if (r.avisos && r.avisos.length) aviso("Algunos no se pudieron convertir: " + r.avisos.join(" · "), 7000);
    setTimeout(() => { Herr.cerrar(true); nuevoDocumento(r); aviso("Listo. Guárdalo con Ctrl+S o imprímelo"); }, 900);
  },
};
const Convertir = {
  avance(k, total, nombre) {
    const v = HERRAMIENTAS.convertir;
    v.lista.forEach((a, j) => { const ic = $(`#v-e${j}`); if (!ic) return;
      const e = j < k ? "ok" : j === k && nombre ? "mandando" : "";
      if (ic.dataset.e !== e) { ic.dataset.e = e; ic.className = "v-estado " + e; ic.textContent = e === "ok" ? "✓" : e ? "" : j + 1; } });
    $("#h-relleno").style.width = `${Math.max(6, 100 * k / total)}%`;
    $("#h-txt").textContent = nombre ? `Convirtiendo ${Math.min(k + 1, total)} de ${total}…` : "Uniendo…";
  },
};
window.Convertir = Convertir;

/* ---------- Fotos del celular a PDF (beta 5): se recortan, enderezan y limpian solas */
HERRAMIENTAS.fotos = {
  titulo: "Fotos del celular a PDF", sub: "Se recortan, enderezan y limpian solas", boton: "Crear PDF", trabajando: "Creando el PDF…",
  ancho: true,
  async armar(c) {
    this.items = []; this.est = { filtro: "Mejorado", papel: "Carta" }; this.recortar = true; this.gen = 0;
    c.innerHTML = `<div class="pi-fila"><div style="flex:2"><div class="pi-et">FILTRO</div>
        ${seg("filtro", [["Mejorado", "Mejorado"], ["Escaneo B/N", "Escaneo B/N"], ["Escala de grises", "Grises"], ["Original", "Original"]])}</div></div>
      <div class="pi-fila"><div style="flex:2"><div class="pi-et">HOJA</div>
        ${seg("papel", [["Carta", "Carta"], ["Oficio México", "Oficio"], ["A4", "A4"], ["Igual que la foto", "Igual"]])}</div></div>
      ${interruptor("f-rec", "Recortar y enderezar la hoja", true)}
      <div class="pi-et">FOTOS <span class="f-ayuda">· pasa el mouse para girar o quitar · arrastra para ordenar</span></div>
      <div class="f-rejilla" id="f-rejilla"></div>
      <button class="h-agregar" id="h-agregar">+ Agregar fotos…</button>`;
    activarSegs(c, this.est, campo => { if (campo === "filtro") this.regenerar(); });
    $("#f-rec").onchange = e => { this.recortar = e.target.checked; this.items.forEach(it => it.recortar = null); this.regenerar(); };
    $("#h-agregar").onclick = async () => this.agregar(await api().elegir_para_convertir(true));
    this.pintar(); setTimeout(() => $("#h-agregar").click(), 450);
  },
  agregar(nuevos) {
    for (const a of nuevos) if (a.tipo === "foto" && !this.items.some(x => x.ruta === a.ruta))
      this.items.push({ ruta: a.ruta, nombre: a.nombre, giro: 0, recortar: null, url: null, id: Math.random() });
    this.pintar(); this.procesar();
  },
  rec(it) { return it.recortar === null ? this.recortar : it.recortar; },
  regenerar() { this.gen++; this.items.forEach(it => { it.url = null; it.viejo = true; });
    document.querySelectorAll(".f-foto").forEach(f => f.classList.add("cargando")); this.procesar(); },
  async procesar() {
    if (this._corriendo) return; this._corriendo = true;
    while (Herr.abierto === "fotos") {
      const it = this.items.find(x => !x.url && !x.error); if (!it) break;
      const gen = this.gen, r = await api().foto_vista(it.ruta, this.rec(it), this.est.filtro, it.giro);
      if (gen !== this.gen && !it.solo) continue;
      it.solo = false;
      if (r.error) it.error = r.error; else { it.url = r.url; it.w = r.w; it.h = r.h; }
      const f = document.querySelector(`.f-foto[data-id="${it.id}"]`);
      if (f) { f.classList.remove("cargando");
        f.querySelector(".f-img").innerHTML = it.error ? `<span class="f-error">${esc(it.error)}</span>` : `<img src="${it.url}" class="aparece-foto">`; }
    }
    this._corriendo = false; this.revisar();
  },
  pintar() {
    const g = $("#f-rejilla"); if (!g) return;
    g.innerHTML = this.items.map((it, k) => `<div class="f-foto ${it.url ? "" : "cargando"}" draggable="true" data-k="${k}" data-id="${it.id}" style="animation-delay:${k * 45}ms">
        <div class="f-img">${it.url ? `<img src="${it.url}">` : ""}</div><span class="f-num">${k + 1}</span>
        <div class="mini-h f-h"><button data-a="izq" title="Girar a la izquierda">${icono("girar_izq", 15)}</button><button data-a="der" title="Girar a la derecha">${icono("girar_der", 15)}</button>
          <button data-a="rec" title="${this.rec(it) ? "No recortar esta" : "Recortar esta"}">${this.rec(it) ? icono("tijera", 15) : icono("cuadro", 15)}</button><button data-a="quitar" title="Quitar">×</button></div></div>`).join("")
      || '<div class="vacio" style="padding:6px 0">Agrega las fotos de las hojas.</div>';
    g.querySelectorAll(".f-foto").forEach(f => {
      const it = this.items[+f.dataset.k];
      f.querySelectorAll(".f-h button").forEach(b => b.onclick = e => { e.stopPropagation();
        const a = b.dataset.a;
        if (a === "quitar") { f.classList.add("fuera"); setTimeout(() => { this.items.splice(this.items.indexOf(it), 1); this.pintar(); }, 220); return; }
        if (a === "rec") it.recortar = !this.rec(it); else it.giro = (it.giro + (a === "der" ? 90 : 270)) % 360;
        if (a !== "rec") { const im = f.querySelector(".f-img img"); if (im) im.style.transform = `rotate(${a === "der" ? 90 : -90}deg)`; }
        it.url = null; it.solo = true; setTimeout(() => { f.classList.add("cargando"); this.procesar(); }, a === "rec" ? 0 : 280);
        if (a === "rec") b.innerHTML = this.rec(it) ? icono("tijera", 15) : icono("cuadro", 15);
      });
    });
    arrastrable(g, this.items, () => this.pintar(), ".f-foto");
    this.revisar();
  },
  revisar() {
    const n = this.items.filter(it => !it.error).length, listas = this.items.filter(it => it.url).length;
    if (!Herr.ocupado && Herr.abierto === "fotos")
      Herr.boton(!n ? "Agrega fotos" : listas < n ? `Preparando fotos… ${listas}/${n}` : `Crear PDF con ${n} foto${n === 1 ? "" : "s"}`,
        n && listas === n ? "" : "gris", !(n && listas === n));
  },
  hacer: () => { const v = HERRAMIENTAS.fotos;
    return api().fotos_crear(v.items.filter(it => !it.error).map(it => ({ ruta: it.ruta, giro: it.giro, filtro: v.est.filtro, recortar: v.rec(it) })), v.est.papel); },
  despues(r) {
    r.listo = `PDF con ${pl(r.paginas, "foto")}`;
    setTimeout(() => { Herr.cerrar(true); nuevoDocumento(r); aviso("Listo. Guárdalo con Ctrl+S o imprímelo"); }, 900);
  },
};

/* ---------- Firmar (beta 7): dibujas o eliges la firma y la colocas en la página con el mouse */
HERRAMIENTAS.firmar = {
  titulo: "Firmar", boton: "Colocar en la página", trabajando: "Poniendo la firma…",
  async armar(c) {
    const f = await api().firma_estado(); this.guardada = f.tiene ? f.url : null;
    this.est = { fuente: f.tiene ? "mia" : "dibujar", color: "#1B3A8C", grosor: "2.6" }; this.url = null; this.imagen = null;
    c.innerHTML = `<div class="pi-et">QUÉ FIRMA</div>
      ${seg("fuente", [["mia", "Mi firma"], ["dibujar", "Dibujar"], ["imagen", "Imagen o sello"]])}
      <div class="fi-mia" id="fi-mia">${f.tiene ? `<div class="fi-prev"><img src="${f.url}"></div><div class="fi-nota">${icono("candado", 15)} Guardada cifrada con tu cuenta de Windows.
          <button class="link" id="fi-borrar">Borrarla</button></div>` : `<div class="fi-nota">${f.error ? esc(f.error) : "Aún no tienes firma guardada: dibújala una vez y guárdala."}</div>`}</div>
      <div class="fi-dib" id="fi-dib" hidden>
        <div class="fi-pad"><canvas id="fi-cv"></canvas><span class="fi-linea"></span><span class="fi-ayuda" id="fi-ayuda">Firma aquí con el mouse</span></div>
        <div class="pi-fila"><div><div class="pi-et">COLOR</div>${seg("color", [["#1B3A8C", "Azul"], ["#111111", "Negro"]]).replace("seg ancho", "seg")}</div>
          <div><div class="pi-et">TRAZO</div>${seg("grosor", [["1.6", "Fino"], ["2.6", "Normal"], ["4", "Grueso"]]).replace("seg ancho", "seg")}</div></div>
        <div class="fi-acc"><button class="link" id="fi-limpiar">Limpiar</button>${interruptor("fi-guardar", "Guardarla como mi firma", true)}</div></div>
      <div class="fi-img" id="fi-img" hidden><button class="h-agregar" id="fi-elegir">Elegir imagen (PNG con fondo transparente o JPG)…</button><div class="fi-prev" id="fi-img-prev" hidden></div></div>
      <div class="pi-resumen">Después haces clic en la hoja donde va, la mueves y la cambias de tamaño desde la esquina.</div>`;
    activarSegs(c, this.est, campo => { if (campo === "fuente") this.mostrar(); else this.pad && this.pad.estilo(this.est.color, +this.est.grosor); this.revisar(); });
    if ($("#fi-borrar")) $("#fi-borrar").onclick = async () => {
      const ok = await Dialogo.abrir({ titulo: "¿Borrar tu firma guardada?", texto: "Tendrás que dibujarla otra vez.",
        botones: [["Cancelar", "suave", false], ["Borrar", "rojo", true]] });
      if (ok) { await api().firma_borrar(); this.guardada = null; $("#fi-mia").innerHTML = '<div class="fi-nota">Se borró tu firma guardada.</div>'; this.revisar(); } };
    $("#fi-elegir").onclick = async () => { const r = await api().firma_imagen(); if (r.error) aviso(r.error, 4000);
      if (r.url) { this.imagen = r.url; const pv = $("#fi-img-prev"); pv.hidden = false; pv.innerHTML = `<img src="${r.url}">`; } this.revisar(); };
    this.pad = crearPad($("#fi-cv"), () => this.revisar());
    this.pad.estilo(this.est.color, +this.est.grosor);
    $("#fi-limpiar").onclick = () => { this.pad.limpiar(); this.revisar(); };
    this.mostrar();
  },
  mostrar() {
    const f = this.est.fuente;
    $("#fi-mia").hidden = f !== "mia"; $("#fi-dib").hidden = f !== "dibujar"; $("#fi-img").hidden = f !== "imagen";
    if (f === "dibujar") requestAnimationFrame(() => this.pad.medir());
    this.revisar();
  },
  firmaActual() {
    const f = this.est.fuente;
    return f === "mia" ? this.guardada : f === "imagen" ? this.imagen : (this.pad && !this.pad.vacio() ? this.pad.png() : null);
  },
  revisar() {
    if (Firma.activa) return;
    const ok = !!this.firmaActual();
    Herr.boton(ok ? "Colocar en la página" : this.est.fuente === "dibujar" ? "Dibuja tu firma" : this.est.fuente === "imagen" ? "Elige la imagen" : "Primero dibuja tu firma", ok ? "" : "gris", !ok);
  },
  async hacer(doc) {
    const v = HERRAMIENTAS.firmar;
    if (Firma.activa) return Firma.aplicar();
    const url = v.firmaActual(); if (!url) return { cancelado: true };
    if (v.est.fuente === "mia") {
      v.permitidas = v.permitidas || new Set();
      if (!v.permitidas.has(doc.id)) {
        const ok = await Dialogo.abrir({ titulo: "¿Poner TU firma guardada?", texto: `En «${esc(doc.nombre)}».`, botones: [["Cancelar", "suave", false], ["Sí, ponerla", "rojo", true]] });
        if (!ok) return { cancelado: true }; v.permitidas.add(doc.id);
      }
    }
    if (v.est.fuente === "dibujar" && $("#fi-guardar").checked) { await api().firma_guardar(url); v.guardada = url; }
    Firma.empezar(url);
    return { cancelado: true, colocando: true };
  },
  despues(r) { r.listo = "Firmado"; setTimeout(() => Herr.cerrar(true), 900); aviso("✓ Firma puesta. Guárdalo con Ctrl+S (Ctrl+Z para deshacer)", 4000); },
};

/* tablita para dibujar la firma: trazos suaves, fondo transparente */
function crearPad(cv, alCambiar) {
  let ctx, trazos = [], actual = null, color = "#1B3A8C", grosor = 2.6;
  const medir = () => { const r = cv.getBoundingClientRect(), d = devicePixelRatio || 1; if (!r.width) return;
    cv.width = r.width * d; cv.height = r.height * d; ctx = cv.getContext("2d"); ctx.setTransform(d, 0, 0, d, 0, 0); pintar(); };
  const pintar = () => { if (!ctx) return; ctx.clearRect(0, 0, cv.width, cv.height); trazos.forEach(t => linea(ctx, t)); };
  const linea = (c, t) => { c.strokeStyle = t.color; c.lineWidth = t.grosor; c.lineCap = c.lineJoin = "round"; c.beginPath();
    const p = t.p; c.moveTo(p[0][0], p[0][1]);
    for (let k = 1; k < p.length - 1; k++) c.quadraticCurveTo(p[k][0], p[k][1], (p[k][0] + p[k + 1][0]) / 2, (p[k][1] + p[k + 1][1]) / 2);
    if (p.length > 1) c.lineTo(p[p.length - 1][0], p[p.length - 1][1]); else c.lineTo(p[0][0] + .1, p[0][1]); c.stroke(); };
  cv.onpointerdown = e => { cv.setPointerCapture(e.pointerId); const r = cv.getBoundingClientRect();
    actual = { color, grosor, p: [[e.clientX - r.left, e.clientY - r.top]] }; trazos.push(actual); $("#fi-ayuda").classList.add("fuera"); pintar(); };
  cv.onpointermove = e => { if (!actual) return; const r = cv.getBoundingClientRect(); actual.p.push([e.clientX - r.left, e.clientY - r.top]); pintar(); };
  cv.onpointerup = () => { if (actual) { actual = null; alCambiar(); } };
  return {
    medir, vacio: () => !trazos.length,
    limpiar() { trazos = []; pintar(); $("#fi-ayuda").classList.remove("fuera"); },
    estilo(c, g) { color = c; grosor = g; trazos.forEach(t => { t.color = c; t.grosor = g; }); pintar(); },
    png() {     // recortada a lo dibujado, a doble resolución
      let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
      trazos.forEach(t => t.p.forEach(([x, y]) => { x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); }));
      const m = 8, f = 3, c = document.createElement("canvas");
      c.width = (x1 - x0 + 2 * m) * f; c.height = (y1 - y0 + 2 * m) * f;
      const g = c.getContext("2d"); g.scale(f, f); g.translate(m - x0, m - y0); trazos.forEach(t => linea(g, t));
      return c.toDataURL("image/png");
    },
  };
}

/* colocar la firma en la página: sigue al mouse, clic para dejarla, se mueve y se cambia de tamaño */
const Firma = {
  activa: false,
  empezar(url) {
    this.activa = true; this.url = url; this.caja = null;
    const img = new Image(); img.src = url; this.aspecto = 3;
    img.onload = () => { this.aspecto = img.naturalWidth / img.naturalHeight; };
    document.body.classList.add("colocando-firma");
    aviso("Haz clic en la hoja donde va la firma", 3500);
    Herr.boton("Haz clic en la página…", "gris", true);
    const hojas = $("#hojas");
    this._mover = e => {
      if (this.caja) return; const h = e.target.closest(".pag-hoja"); const g = this.fantasma();
      if (!h) { g.style.opacity = 0; return; }
      if (g.parentNode !== h) h.appendChild(g);
      const r = h.getBoundingClientRect(), w = r.width * 0.28; g.style.opacity = .75;
      g.style.width = w + "px"; g.style.height = w / this.aspecto + "px";
      g.style.left = (e.clientX - r.left - w / 2) + "px"; g.style.top = (e.clientY - r.top - w / this.aspecto / 2) + "px";
    };
    this._clic = e => { if (this.caja) return; const h = e.target.closest(".pag-hoja"); if (!h) return; this.dejar(h); };
    hojas.addEventListener("pointermove", this._mover); hojas.addEventListener("click", this._clic);
  },
  fantasma() {
    if (!this._g) { this._g = document.createElement("div"); this._g.className = "firma-caja fantasma"; }
    this._g.innerHTML = `<img src="${this.url}">`; return this._g;
  },
  dejar(h) {
    const g = this._g; g.classList.remove("fantasma"); g.classList.add("puesta");
    g.innerHTML = `<img src="${this.url}"><span class="firma-asa"></span><button class="firma-x" title="Quitar">×</button>`;
    this.caja = g; this.hoja = h;
    g.querySelector(".firma-x").onclick = e => { e.stopPropagation(); g.remove(); this.caja = null; this._g = null;
      Herr.boton("Haz clic en la página…", "gris", true); };
    let modo = null, ini = null;
    g.onpointerdown = e => { e.stopPropagation(); g.setPointerCapture(e.pointerId);
      modo = e.target.classList.contains("firma-asa") ? "tam" : "mover";
      ini = { x: e.clientX, y: e.clientY, l: g.offsetLeft, t: g.offsetTop, w: g.offsetWidth }; };
    g.onpointermove = e => { if (!modo) return; const dx = e.clientX - ini.x, dy = e.clientY - ini.y;
      if (modo === "mover") { g.style.left = ini.l + dx + "px"; g.style.top = ini.t + dy + "px"; }
      else { const w = Math.max(30, ini.w + dx); g.style.width = w + "px"; g.style.height = w / this.aspecto + "px"; } };
    g.onpointerup = () => { modo = null; };
    Herr.boton("Poner la firma aquí", "", false);
  },
  async aplicar() {
    const g = this.caja, h = this.hoja, W = h.offsetWidth, H = h.offsetHeight;
    const rect = [g.offsetLeft / W, g.offsetTop / H, (g.offsetLeft + g.offsetWidth) / W, (g.offsetTop + g.offsetHeight) / H];
    const r = await api().firmar(ACTIVO.id, +h.dataset.n, rect, this.url);
    if (r.error) return r;
    g.classList.add("sellando"); await esperar(300);
    this.cancelar(); Visor.recargar(r, +h.dataset.n);
    return Object.assign(r, { ok: true });
  },
  cancelar() {
    if (!this.activa) return; this.activa = false;
    document.body.classList.remove("colocando-firma");
    const hojas = $("#hojas"); hojas.removeEventListener("pointermove", this._mover); hojas.removeEventListener("click", this._clic);
    if (this._g) this._g.remove(); this._g = null; this.caja = null;
  },
};
window.Firma = Firma;

/* reacomodar arrastrando (listas de archivos y fotos) */
function arrastrable(cont, lista, repintar, sel = ".h-item") {
  let origen = null;
  cont.querySelectorAll(sel).forEach(it => {
    it.ondragstart = e => { origen = +it.dataset.k; it.classList.add("arrastrando"); e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", "x"); };
    it.ondragend = () => { it.classList.remove("arrastrando"); cont.querySelectorAll(sel).forEach(x => x.classList.remove("hueco-a", "hueco-d")); };
    it.ondragover = e => { if (origen === null) return; e.preventDefault(); e.stopPropagation();
      const r = it.getBoundingClientRect(), antes = sel === ".h-item" ? e.clientY < r.top + r.height / 2 : e.clientX < r.left + r.width / 2;
      cont.querySelectorAll(sel).forEach(x => x.classList.remove("hueco-a", "hueco-d"));
      if (+it.dataset.k !== origen) it.classList.add(antes ? "hueco-a" : "hueco-d"); };
    it.ondrop = e => { if (origen === null) return; e.preventDefault(); e.stopPropagation();
      const r = it.getBoundingClientRect(), antes = sel === ".h-item" ? e.clientY < r.top + r.height / 2 : e.clientX < r.left + r.width / 2;
      let destino = +it.dataset.k + (antes ? 0 : 1); const [a] = lista.splice(origen, 1); if (destino > origen) destino--;
      lista.splice(destino, 0, a); origen = null; repintar(); };
  });
  cont.querySelectorAll(".h-quitar").forEach(b => b.onclick = () => { const it = b.closest(sel); it.classList.add("fuera");
    setTimeout(() => { lista.splice(+b.dataset.q, 1); repintar(); }, 220); });
}

/* ---------- imprimir varios (beta 4, rehecho en b11.3): lista compacta, ordenar, repartir entre dos
   impresoras, más opciones ahí mismo, miniatura al pasar el mouse y reintentar los que fallaron */
/* 11.0.6: «1-3, 5, 8-» → cuántas hojas son (o null si no se entiende) */
function contarRango(txt, total) {
  if (!txt) return total || 0;
  let n = 0;
  for (const p of txt.replace(/\s/g, "").split(",")) {
    if (!p) continue;
    const m = p.match(/^(\d*)-(\d*)$/), u = p.match(/^\d+$/);
    if (u) { const x = +p; if (x < 1 || (total && x > total)) return null; n++; }
    else if (m) { const a = m[1] ? +m[1] : 1, b = m[2] ? +m[2] : total; if (!b || a < 1 || a > b || (total && b > total)) return null; n += b - a + 1; }
    else return null;
  }
  return n || null;
}
/* 11.8: tarjeta de tinta (la usan Imprimir e Imprimir varios). r = resumen_tinta; est = {tinta_clara, tinta_baja} */
const Tinta = {
  gota: '<svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true"><path d="M12 3.5c3.6 4.3 5.8 7.3 5.8 10.3a5.8 5.8 0 0 1-11.6 0c0-3 2.2-6 5.8-10.3z" fill="currentColor"/></svg>',
  pc: x => Math.round(100 * x),
  queda(r, est) { const c = est.tinta_clara && r.oscuras; return Math.max(0, (c ? r.tc : r.t) - (est.tinta_baja || 0) / 100 * (c ? r.dc : r.d)); },
  lista(l) { return l.length > 4 ? `${l.slice(0, 4).join(", ")} y ${l.length - 4} más` : l.length > 1 ? `${l.slice(0, -1).join(", ")} y ${l[l.length - 1]}` : `${l[0]}`; },
  pintar(caja, r, est, { alCambiar, titulo }) {
    const usando = est.tinta_clara || est.tinta_baja > 0;
    caja.hidden = !r || !(r.algo || usando); if (caja.hidden) return;
    const mucha = r.pesadas.length > 0, abierta = mucha || usando || caja.dataset.abierta === "1";
    caja.classList.toggle("mucha", mucha); caja.classList.toggle("cerrada", !abierta);
    if (!abierta) { caja.innerHTML = '<button class="link">Rebajar tinta…</button>';
      caja.querySelector("button").onclick = () => { caja.dataset.abierta = "1"; this.pintar(caja, r, est, { alCambiar, titulo }); }; return; }
    const eq = Math.round(r.t / r.texto);
    const t1 = titulo || (mucha ? r.total === 1 ? "Esta hoja gasta mucha tinta" : `${r.pesadas.length === 1 ? "Gasta mucha tinta la hoja" : "Gastan mucha tinta las hojas"} ${this.lista(r.pesadas)}` : "Rebajar tinta");
    if (!caja.querySelector("input[type=range]")) caja.innerHTML = `<div class="tn-cab"><i>${this.gota}</i><span><b></b><small></small></span></div>
      <label class="sw tn-claro"><input type="checkbox"><span class="sw-p"></span><span>Fondo claro con letras oscuras</span></label>
      <div class="tn-baja"><span>Rebajar</span><input type="range" min="0" max="70" step="5" aria-label="Cuánto rebajar la tinta"><b></b></div>
      <div class="tn-res" aria-live="polite"></div>`;
    const q = s => caja.querySelector(s), rango = q("input[type=range]"), claro = q(".tn-claro input");
    q(".tn-cab b").textContent = t1;
    q(".tn-cab small").textContent = mucha ? r.pesadas.length > 1 || titulo ? `Esas hojas van cubiertas al ${this.pc(r.t)}% en promedio: cada una gasta como ${eq} de texto` : `Va cubierta al ${this.pc(r.t)}%: gasta como ${eq} hojas de texto` : "Aclara fotos y colores fuertes. El texto normal no cambia.";
    q(".tn-claro").hidden = !r.oscuras; claro.checked = !!est.tinta_clara; if (document.activeElement !== rango) rango.value = est.tinta_baja || 0;
    const texto = () => { const n = +rango.value, fin = this.queda(r, { tinta_clara: claro.checked, tinta_baja: n });
      rango.style.setProperty("--v", `${n / 70 * 100}%`); q(".tn-baja b").textContent = n ? `${n}%` : "Nada";
      const cambia = claro.checked || n; q(".tn-res").classList.toggle("ok", !!cambia);
      q(".tn-res").textContent = cambia ? `Baja de ${this.pc(r.t)}% a ${this.pc(fin)}% de la hoja (${Math.max(0, Math.round(100 - 100 * fin / Math.max(r.t, .001)))}% menos tinta, aprox.)` : "Así como está, sale con toda su tinta."; };
    texto();
    rango.oninput = () => { texto(); est.tinta_baja = +rango.value; alCambiar(); };
    claro.onchange = () => { est.tinta_clara = claro.checked; texto(); alCambiar(); };
  },
};
window.Tinta = Tinta;
const hojasDe = a => a.hojas ? (contarRango(a.hojas, a.paginas) || 0) : (a.paginas || 0);
const ordenNatural = (a, b) => a.nombre.localeCompare(b.nombre, "es", { numeric: true, sensitivity: "base" });
HERRAMIENTAS.varios = {
  titulo: "Imprimir varios", sub: "PDF, Word y fotos, uno tras otro", boton: "Imprimir", trabajando: "Imprimiendo…",
  async armar(c) {
    this.lista = this.lista && this.lista.length ? this.lista.filter(a => a.estado !== "ok") : [];
    this.lista.forEach(a => { a.estado = ""; a.nota = ""; });
    this.sel = new Set();
    this.ops = await api().opciones_impresion();                          // 11.6: siempre al día (papel predeterminado, impresoras)
    const op = this.ops;
    this.est = this.est || { color: op.color, lados: op.lados === "manual" ? "no" : op.lados, calidad: "N", escala: "ajustar" };
    const opcs = sel => op.impresoras.length ? op.impresoras.map(n => `<option ${n === sel ? "selected" : ""}>${esc(n)}</option>`).join("") : '<option value="">No hay impresoras</option>';
    this.est.tinta_clara = false; this.est.tinta_baja = 0; this.lista.forEach(a => a.sinTinta = false);      // 11.8
    if (!this.colImp) { this.colImp = {}; (op.reparto_color || []).forEach(x => { const [m, ...n] = x.split("|"); this.colImp[n.join("|")] = m; }); }      // 11.7
    this.imps = (this.imps || op.reparto || []).filter(n => op.impresoras.includes(n)).slice(0, this.MAX);
    c.classList.add("v-cuerpo");
    c.innerHTML = `<div class="v-cab"><span class="v-resumen" id="v-resumen"></span>
        <button class="link" id="v-quitar-sel" hidden>Quitar elegidos</button><button class="link" id="v-orden" title="1, 2, 10… (no 1, 10, 2)">Ordenar por nombre</button></div>
      <div class="v-lista" id="h-lista" role="listbox" aria-label="Archivos para imprimir" aria-multiselectable="true"></div>
      <button class="h-agregar v-agregar" id="h-agregar">+ Agregar archivos <span>o suéltalos en la ventana</span></button>
      <div class="pi-et">IMPRESORA</div>
      <div class="pi-impresora"><select id="v-imp">${opcs(op.pred)}</select></div>
      <div class="v-reparto" id="v-reparto" hidden><div class="pi-imps v-imps" id="v-imps"></div><div class="v-reparto-txt" id="v-reparto-txt"></div></div>
      ${interruptor("v-repartir", `Repartir entre varias impresoras (hasta ${this.MAX}, al mismo tiempo)`, false)}
      <div class="pi-et v-et-papel">PAPEL <button class="link" id="v-papel-fijo" hidden></button></div>
      <select class="pi-papel v-papel" id="v-papel">${op.papeles.map(p => `<option ${p === op.papel ? "selected" : ""}>${esc(p)}</option>`).join("")}</select>
      <div class="pi-papel-av" id="v-papel-av" hidden></div>
      <div class="pi-fila"><div><div class="pi-et">COPIAS</div><div class="pi-copias"><button data-d="-1">−</button><input id="v-copias" value="1"><button data-d="1">+</button></div></div>
        <div id="v-color-uno"><div class="pi-et">COLOR</div>${seg("color", [["color", "Color"], ["bn", "B/N"], ["auto", "Auto"]]).replace("seg ancho", "seg")}</div></div>
      <div class="tn" id="v-tinta" hidden></div>
      <div class="pi-et">LADOS</div>${seg("lados", [["no", "Un lado"], ["largo", "Dos lados"]])}
      <details class="v-mas" id="v-mas"><summary>Más opciones <small>calidad y tamaño</small></summary>
        <div class="pi-et">CALIDAD</div>${seg("calidad", [["B", "Borrador"], ["N", "Normal"], ["A", "Alta"]])}
        <div class="pi-et">TAMAÑO</div>${seg("escala", [["ajustar", "Ajustar a la hoja"], ["real", "Tamaño real"]])}</details>
      <div class="pi-resumen" id="h-res"></div>`;
    activarSegs(c, this.est);
    c.querySelectorAll(".pi-copias button").forEach(b => b.onclick = () => { const i = $("#v-copias");
      i.value = Math.max(1, Math.min(99, (parseInt(i.value) || 1) + +b.dataset.d)); this.resumen(); });
    $("#v-copias").oninput = () => this.resumen();
    c.querySelectorAll('.seg[data-campo="color"] button').forEach(b => b.addEventListener("click", () => setTimeout(() => this.pintar(), 0)));
    $("#h-agregar").onclick = async () => {
      try { this.agregar(await api().elegir_para_imprimir()); }
      catch (ex) { aviso("No se pudo abrir la ventana para elegir archivos: " + (ex && ex.message || ex), 5000); } };
    $("#v-orden").onclick = () => { if (Herr.ocupado) return; this.animarOrden(() => this.lista.sort(ordenNatural)); };
    $("#v-quitar-sel").onclick = () => this.quitar([...this.sel]);
    $("#v-repartir").onchange = () => { const si = $("#v-repartir").checked;
      $("#v-reparto").hidden = !si; $("#v-imp").closest(".pi-impresora").hidden = si; $("#v-color-uno").hidden = si;
      if (si && this.imps.length < 2) {            // propone la elegida y otra de verdad (no PDF, OneNote, fax ni etiquetas)
        const util = op.impresoras.filter(n => !/pdf|onenote|fax|xps/i.test(n) && !(op.etiquetas || []).includes(n));
        this.imps = [...new Set([$("#v-imp").value, ...util])].slice(0, 2); }
      this.lista.forEach(a => a.dest = ""); this.pintar(); this.verPapel(); };
    $("#v-imp").onchange = () => { this.pintar(); this.verPapel(); };
    $("#v-papel").onchange = () => { this.pintar(); this.verPapel(); };
    $("#v-papel-fijo").onclick = async () => { const p = $("#v-papel").value; await api().config_poner("papel_pred", p); op.papel = p; Impresion.ops = null;
      this.verPapel(); aviso(`Listo: Imprimir siempre abrirá en ${p.split(" (")[0]}`, 3000); };
    this.verPapel();
    if (op.impresoras.length < 2) $("#v-repartir").closest("label").classList.add("desact"), $("#v-repartir").disabled = true;
    this.pintar();
    if (!this.lista.length) setTimeout(() => $("#h-agregar").click(), 450);
  },
  MAX: 4,
  /* 11.6: papel a la vista: aviso si a alguna impresora le falta, y «usar siempre este» */
  async verPapel() {
    const p = $("#v-papel").value, f = $("#v-papel-fijo"), caja = $("#v-papel-av"), corto = x => x.split(" (")[0], g = this._gp = (this._gp || 0) + 1;
    f.hidden = p === this.ops.papel; f.textContent = `Usar siempre ${corto(p)}`;
    let l = []; try { l = await api().revisar_papel({ papel: p, impresoras: this.repartiendo() ? this.imps : [$("#v-imp").value] }); } catch (e) { /* nada */ }
    if (g !== this._gp || !caja.isConnected) return;
    const mal = l.filter(x => x.estado === "no");
    caja.hidden = !mal.length && (!l.length || /^Carta/.test(p)); caja.classList.toggle("mal", !!mal.length);
    caja.textContent = mal.length ? `${mal.map(x => `«${x.impresora}»`).join(" y ")} no tiene${mal.length > 1 ? "n" : ""} ${corto(p)}: puede salir reducido o cortado.` : `✓ Pon hojas ${corto(p)} en la bandeja. Al terminar, el papel regresa a ${corto(this.ops.papel)}.`;
  },
  repartiendo() { const r = $("#v-repartir"); return !!(r && r.checked); },
  agregar(nuevos) {
    let n = 0;
    for (const a of nuevos || []) if (!this.lista.some(x => x.ruta === a.ruta)) { this.lista.push(a); n++; }
    this.pintar();
    if (n) { const l = $("#h-lista"); l.scrollTo({ top: l.scrollHeight, behavior: "smooth" }); }
  },
  /* 11.8: la tinta de cada archivo se revisa uno por uno, sin detener la lista */
  async verTintas() {
    if (this._midiendo) return; this._midiendo = true;
    try { for (;;) {
      const a = this.lista.find(x => x.tipo !== "word" && !x.error && x._th !== (x.hojas || "")); if (!a) break;
      const h = a.hojas || ""; let r = null; try { r = await api().tinta_archivo(a.ruta, h); } catch (e) { /* nada */ }
      a._th = h; a.tn = r; if (!$("#v-tinta")) break;
      this.pintarTinta();
    } } finally { this._midiendo = false; }
  },
  pintarTinta() {
    const caja = $("#v-tinta"); if (!caja) return;
    const con = this.lista.filter(a => a.tn), mu = con.filter(a => a.tn.pesadas.length), usan = (mu.length ? mu : con).filter(a => !a.sinTinta), sobre = usan.length ? usan : mu.length ? mu : con;
    const prom = k => sobre.reduce((s, a) => s + a.tn[k], 0) / Math.max(1, sobre.length);
    const r = con.length ? { t: prom("t"), tc: prom("tc"), d: prom("d"), dc: prom("dc"), texto: con[0].tn.texto, total: con.length, pesadas: mu, oscuras: sobre.reduce((s, a) => s + a.tn.oscuras, 0), algo: con.some(a => a.tn.algo) } : null;
    Tinta.pintar(caja, r, this.est, { titulo: mu.length ? `${pl(mu.length, "archivo")} gasta${mu.length > 1 ? "n" : ""} mucha tinta` : "", alCambiar: () => this.marcasTinta() });
    this.marcasTinta();
  },
  marcasTinta() {
    document.querySelectorAll(".v-fila").forEach(f => { const a = this.lista[+f.dataset.k]; let b = f.querySelector(".v-tn");
      if (!a || !a.tn || !a.tn.pesadas.length) { if (b) b.remove(); return; }
      if (!b) { b = document.createElement("button"); b.className = "v-tn"; f.querySelector(".v-nom").after(b);
        b.onclick = e => { e.stopPropagation(); if (Herr.ocupado) return;
          if (!this.est.tinta_clara && !this.est.tinta_baja) { $("#v-tinta").scrollIntoView({ block: "center", behavior: "smooth" }); return; }
          a.sinTinta = !a.sinTinta; this.pintarTinta(); }; }
      const usa = !a.sinTinta && (this.est.tinta_clara || this.est.tinta_baja > 0), fin = usa ? Tinta.queda(a.tn, this.est) : a.tn.t;
      b.classList.toggle("ok", usa); b.innerHTML = `${Tinta.gota}${Tinta.pc(a.tn.t)}%${usa ? ` → ${Tinta.pc(fin)}%` : ""}`;
      b.title = usa ? "Tinta rebajada — clic para dejar este archivo con toda su tinta" : this.est.tinta_clara || this.est.tinta_baja ? "Sale con toda su tinta — clic para rebajarla" : "Gasta mucha tinta — clic para rebajarla"; });
  },
  quitar(ks) {
    if (Herr.ocupado || !ks.length) return;
    ks.forEach(k => { const f = document.querySelector(`.v-fila[data-k="${k}"]`); if (f) f.classList.add("fuera"); });
    setTimeout(() => { this.lista = this.lista.filter((_, k) => !ks.includes(k)); this.sel = new Set(); this.pintar(); }, 200);
  },
  /* reordenar con animación (FLIP) */
  animarOrden(cambio) {
    const antes = {}; document.querySelectorAll(".v-fila").forEach(f => antes[this.lista[+f.dataset.k].ruta] = f.getBoundingClientRect().top);
    const elegidos = [...this.sel].map(k => this.lista[k]); cambio();
    this.sel = new Set(elegidos.map(a => this.lista.indexOf(a))); this.pintar();
    document.querySelectorAll(".v-fila").forEach(f => { const a = antes[this.lista[+f.dataset.k].ruta]; if (a === undefined) return;
      const d = a - f.getBoundingClientRect().top; if (d) f.animate([{ transform: `translateY(${d}px)` }, { transform: "none" }], { duration: 320, easing: "cubic-bezier(.2,.9,.3,1)" }); });
  },
  repartir() {      // reparto parejo por hojas: los más grandes primero, cada uno a la que lleva menos
    if (!this.repartiendo() || this.imps.length < 2) return null;
    const carga = {}, dest = new Array(this.lista.length); this.imps.forEach(n => carga[n] = 0);
    const peso = this.lista.map(x => hojasDe(x) || 1);
    this.lista.forEach((x, k) => { if (x.dest && this.imps.includes(x.dest)) { dest[k] = x.dest; carga[x.dest] += peso[k]; } });      // 11.6: los que se fijaron a mano
    peso.map((h, k) => [k, h]).filter(([k]) => !dest[k]).sort((p, q) => q[1] - p[1] || p[0] - q[0])
      .forEach(([k, h]) => { const d = this.imps.reduce((m, n) => carga[n] < carga[m] ? n : m); dest[k] = d; carga[d] += h; });
    return dest;          // cada impresora imprime los suyos en el orden de la lista
  },
  /* 11.7: color de cada impresora al repartir (las que solo tienen negro, siempre B/N) */
  colorDe(n) { return (this.ops.solo_bn || []).includes(n) ? "bn" : this.colImp[n] || this.est.color; },
  /* 11.6: tarjetas para elegir de 2 a 4 impresoras, con lo que le toca a cada una */
  pintarImps(dest) {
    const caja = $("#v-imps"), op = this.ops, vistos = {}; if (!caja) return; this.colores = {};
    caja.innerHTML = op.impresoras.map(n => { const c = colorImpresora(n, vistos), si = this.imps.includes(n); this.colores[n] = c.color;
      const ks = dest ? dest.reduce((a, d, k) => d === n ? [...a, k] : a, []) : [], h = ks.reduce((t, k) => t + (hojasDe(this.lista[k]) || 1), 0);
      const solo = (op.solo_bn || []).includes(n), tipo = (op.etiquetas || []).includes(n) ? "Etiquetas" : solo ? "Blanco y negro" : "Color", m = this.colorDe(n);
      return `<div class="v-tj ${si ? "sel" : ""}"><button class="pi-tj" data-n="${esc(n)}" title="${esc(n)}" aria-pressed="${si}"><i style="background:${c.color}">${si ? "✓" : c.letra}</i>
        <span><b>${esc(n)}</b><small>${si && dest ? `${pl(ks.length, "archivo")} · ${pl(h, "hoja")}` : tipo}</small></span></button>
        ${!si ? "" : solo ? '<div class="v-solo">Solo blanco y negro</div>' : `<div class="v-col" role="group" aria-label="Color en ${esc(n)}">${[["color", "Color", "Todo a color"], ["bn", "B/N", "Todo en blanco y negro"], ["auto", "Auto", "A color solo las hojas que tienen color"]]
          .map(([v, t, d]) => `<button data-c="${v}" data-n="${esc(n)}" class="${m === v ? "sel" : ""}" aria-pressed="${m === v}" title="${d}">${t}</button>`).join("")}</div>`}</div>`; }).join("");
    caja.querySelectorAll(".v-col button").forEach(b => b.onclick = () => { if (Herr.ocupado) return; this.colImp[b.dataset.n] = b.dataset.c;
      api().config_poner("reparto_color", Object.entries(this.colImp).map(([n, m]) => `${m}|${n}`)); this.pintar(); });
    caja.querySelectorAll(".pi-tj").forEach(b => b.onclick = () => { if (Herr.ocupado) return; const n = b.dataset.n;
      if (this.imps.includes(n)) this.imps = this.imps.filter(x => x !== n);
      else if (this.imps.length >= this.MAX) { aviso(`Máximo ${this.MAX} impresoras: quita una para poner otra`, 3000); return; }
      else this.imps.push(n);
      api().config_poner("impresoras_reparto", this.imps); this.pintar(); this.verPapel(); });
  },
  pintar() {
    const l = $("#h-lista"); if (!l) return;
    const dest = this.repartir(), imp1 = $("#v-imp").value, ocup = Herr.ocupado;
    this.pintarImps(dest);
    const solo = !this.repartiendo() && (this.ops.solo_bn || []).includes(imp1), bc = $('#v-color-uno [data-v="color"]');
    bc.disabled = solo; bc.style.opacity = solo ? .4 : "";
    if (solo && this.est.color === "color") { this.est.color = "bn"; Impresion.marcarSeg(bc.closest(".seg"), "bn"); }
    const corto = n => n.replace(/^(EPSON|Epson|Brother|HP|Canon)\s*/, "$1 ").split(" ").slice(0, 2).join(" ");
    l.innerHTML = this.lista.map((a, k) => `<div class="v-fila ${this.sel.has(k) ? "sel" : ""} ${a.estado || ""}" data-k="${k}" ${ocup ? "" : 'draggable="true"'} tabindex="0" role="option" aria-selected="${this.sel.has(k)}"
        title="${esc(a.carpeta || "")}" style="animation-delay:${Math.min(k, 12) * 25}ms">
        <span class="v-barra" id="v-b${k}" style="width:${a.estado === "ok" ? 100 : 0}%"></span>
        <span class="v-estado ${a.estado || ""}" id="v-e${k}">${a.estado === "ok" ? "✓" : a.estado === "error" ? "!" : k + 1}</span>
        <span class="v-tipo ${a.tipo}">${a.tipo === "pdf" ? "PDF" : a.tipo === "word" ? "W" : "FOTO"}</span>
        <span class="v-nom">${esc(a.nombre)}</span>
        ${dest ? `<button class="v-dest" data-d="${k}" style="background:${this.colores[dest[k]]}" title="${esc(dest[k])} — clic para mandarlo a otra impresora">${esc(corto(dest[k]))} · ${{ color: "Color", bn: "B/N", auto: "Auto" }[this.colorDe(dest[k])]}${a.dest ? " •" : ""}</button>` : ""}
        ${a.error || a.tipo === "word" && !a.paginas ? "" : `<button class="v-hojas ${a.hojas ? "con" : ""}" data-h="${k}" title="Qué hojas imprimir de este archivo">${a.hojas ? `Hojas ${esc(a.hojas)}` : "Todas"}</button>`}
        <small class="v-pags" id="v-t${k}">${esc(a.nota || (a.error ? "no se puede abrir" : a.paginas ? (a.hojas ? `${hojasDe(a)} de ${a.paginas} pág` : `${a.paginas} pág`) : a.tipo === "word" ? "se convierte" : ""))}</small>
        ${ocup ? "" : `<button class="v-x" data-q="${k}" title="Quitar" aria-label="Quitar ${esc(a.nombre)}">×</button>`}</div>`).join("")
      || estadoVacio("vacio", "Nada en la lista", "Agrega los archivos o suéltalos en la ventana.");
    l.classList.toggle("larga", this.lista.length > 8);
    if (!ocup) arrastrable(l, this.lista, () => { this.sel = new Set(); this.pintar(); }, ".v-fila");
    l.querySelectorAll(".v-x").forEach(b => b.onclick = e => { e.stopPropagation(); this.quitar([+b.dataset.q]); });
    l.querySelectorAll(".v-dest").forEach(b => b.onclick = e => { e.stopPropagation(); if (Herr.ocupado) return; const k = +b.dataset.d;
      this.lista[k].dest = this.imps[(this.imps.indexOf(dest[k]) + 1) % this.imps.length]; this.pintar(); });
    l.querySelectorAll(".v-hojas").forEach(b => b.onclick = e => { e.stopPropagation(); if (!Herr.ocupado) this.editarHojas(+b.dataset.h, b); });
    l.querySelectorAll(".v-fila").forEach(f => {
      const k = +f.dataset.k;
      f.onclick = e => { if (e.target.closest(".v-x")) return;
        if (e.shiftKey && this.ultimo !== undefined) for (let j = Math.min(this.ultimo, k); j <= Math.max(this.ultimo, k); j++) this.sel.add(j);
        else if (e.ctrlKey) this.sel.has(k) ? this.sel.delete(k) : this.sel.add(k);
        else this.sel = this.sel.size === 1 && this.sel.has(k) ? new Set() : new Set([k]);
        this.ultimo = k; this.marcar(); };
      f.onkeydown = e => {
        if (ocup) return;
        if (e.altKey && (e.key === "ArrowUp" || e.key === "ArrowDown")) { e.preventDefault(); const j = k + (e.key === "ArrowUp" ? -1 : 1);
          if (j < 0 || j >= this.lista.length) return;
          this.animarOrden(() => { const [a] = this.lista.splice(k, 1); this.lista.splice(j, 0, a); });
          setTimeout(() => { const g = document.querySelector(`.v-fila[data-k="${j}"]`); if (g) g.focus(); }, 0); }
        else if (e.key === "ArrowUp" || e.key === "ArrowDown") { e.preventDefault(); const g = f[e.key === "ArrowUp" ? "previousElementSibling" : "nextElementSibling"]; if (g) g.focus(); }
        else if (e.key === "Delete" || e.key === "Backspace") { e.preventDefault(); this.quitar(this.sel.size ? [...this.sel] : [k]); }
        else if (e.key === " ") { e.preventDefault(); f.click(); }
      };
      f.onmouseenter = () => this.vista(f, this.lista[k]);
      f.onmouseleave = () => this.vista(null);
    });
    this.marcar(); this.resumen(); this.pintarTinta(); this.verTintas();
    // panel ancho con lista larga o al repartir
    const ancho = this.lista.length > 6 || !!dest, p = $("#panel-herr");
    if (p.classList.contains("ancho") !== ancho) { p.classList.toggle("ancho", ancho); document.body.classList.toggle("panel-ancho", ancho);
      setTimeout(() => { if (ACTIVO) Visor.medir();       // la ficha de los botones se vuelve a acomodar al nuevo ancho
        document.querySelectorAll("#h-cuerpo .seg").forEach(sg => Impresion.marcarSeg(sg, this.est[sg.dataset.campo], true)); }, 560); }
    avisoEtiquetas($("#v-imp"), imp1, !this.repartiendo() && (this.ops.etiquetas || []).includes(imp1), $("#v-papel") && $("#v-papel").value);
    const rt = $("#v-reparto-txt");
    if (rt) rt.textContent = dest ? "Para mandar un archivo a otra impresora, haz clic en su etiqueta de color." : "Elige al menos dos impresoras.";
  },
  /* 11.0.6: escribir qué hojas imprimir de un archivo («Todas» o 1-3, 5…) */
  editarHojas(k, boton) {
    const a = this.lista[k]; if (!a) return;
    const i = document.createElement("input"); i.className = "v-hojas-in"; i.value = a.hojas || "";
    i.placeholder = a.paginas ? `1-${a.paginas}` : "1-3, 5"; i.setAttribute("aria-label", `Hojas de ${a.nombre}`);
    boton.replaceWith(i); i.focus();
    let hecho = false;
    const guardar = ok => { if (hecho) return; hecho = true;
      if (ok) { const t = i.value.trim().replace(/\s*,\s*/g, ", ").replace(/\s*-\s*/g, "-");
        if (!t || /^todas$/i.test(t)) a.hojas = "";
        else if (contarRango(t, a.paginas) === null) { aviso(`«${t}» no cuadra con ${a.nombre}${a.paginas ? ` (tiene ${a.paginas} hojas)` : ""}. Escribe así: 1-3, 5, 8-`, 4500); }
        else a.hojas = contarRango(t, a.paginas) === a.paginas && a.paginas ? "" : t; }
      this.pintar(); const f = document.querySelector(`.v-fila[data-k="${k}"]`); if (f) f.focus(); };
    i.onkeydown = e => { e.stopPropagation(); if (e.key === "Enter") guardar(true); else if (e.key === "Escape") guardar(false); };
    i.onclick = e => e.stopPropagation();
    i.onblur = () => guardar(true);
  },
  marcar() {
    document.querySelectorAll(".v-fila").forEach(f => { const s = this.sel.has(+f.dataset.k); f.classList.toggle("sel", s); f.setAttribute("aria-selected", s); });
    const q = $("#v-quitar-sel"); if (q) { q.hidden = this.sel.size < 2 || Herr.ocupado; q.textContent = `Quitar ${this.sel.size} elegidos`; }
  },
  resumen() {
    const n = this.lista.length, hojas = this.lista.reduce((s, a) => s + hojasDe(a), 0), words = this.lista.filter(a => a.tipo === "word").length;
    const cop = Math.max(1, parseInt(($("#v-copias") || {}).value) || 1);
    const r = $("#v-resumen");
    if (r) r.textContent = n ? `${n} archivo${n === 1 ? "" : "s"}${hojas ? ` · ${hojas * cop} hoja${hojas * cop === 1 ? "" : "s"}${words ? " +" : ""}` : ""}${words ? ` · ${words} Word por convertir` : ""}` : "";
    $("#h-res").textContent = "";
    if (!Herr.ocupado) Herr.boton(n ? `Imprimir ${n} archivo${n === 1 ? "" : "s"}` : "Agrega archivos", n ? "" : "gris", !n);
  },
  /* miniatura al pasar el mouse */
  async vista(fila, a) {
    clearTimeout(this._tv); let v = $("#v-vista");
    if (!fila) { if (v) v.classList.remove("ver"); return; }
    this._tv = setTimeout(async () => {
      if (!v) { v = document.createElement("div"); v.id = "v-vista"; v.className = "v-vista vidrio"; document.body.appendChild(v); }
      if (a.mini === undefined && a.tipo !== "word") a.mini = await api().miniatura_archivo(a.ruta) || null;
      if (!fila.isConnected || !fila.matches(":hover")) return;
      const r = fila.getBoundingClientRect(), p = $("#panel-herr").getBoundingClientRect();
      v.innerHTML = a.mini ? `<img src="${a.mini}" alt=""><b>${esc(a.nombre)}</b><small>${esc(a.carpeta || "")}</small>`
        : `<div class="v-vista-w">${a.tipo === "word" ? "W" : "?"}</div><b>${esc(a.nombre)}</b><small>${esc(a.carpeta || "")}</small>`;
      v.style.left = `${p.left - 214}px`; v.style.top = `${Math.max(90, Math.min(innerHeight - 330, r.top - 40))}px`;
      v.classList.add("ver");
    }, 260);
  },
  hacer() {
    const v = HERRAMIENTAS.varios; v.vista(null);
    v.lista.forEach(a => { a.estado = ""; a.nota = ""; }); v.sel = new Set(); v.pintar();
    const dest = v.repartir();
    return new Promise(res => { v._fin = res;
      api().imprimir_varios(v.lista.map(a => a.ruta), { impresora: v.repartiendo() && v.imps.length ? v.imps[0] : $("#v-imp").value, copias: parseInt($("#v-copias").value) || 1,
        color: v.est.color, lados: v.est.lados, papel: $("#v-papel").value, calidad: v.est.calidad, escala: v.est.escala, destinos: dest || [],
        colores: dest ? Object.fromEntries(v.imps.map(n => [n, v.colorDe(n)])) : {},
        tinta_clara: v.est.tinta_clara, tinta_baja: v.est.tinta_baja, sin_rebaja: v.lista.reduce((l, a, k) => a.sinTinta ? [...l, k] : l, []),
        hojas: v.lista.map(a => a.hojas || "") })
        .then(r => { if (r.error) { v._fin = null; res(r); } }); });
  },
  despues(r) {
    const v = HERRAMIENTAS.varios;
    r.listo = r.errores ? `${r.hechos} impresos · ${r.errores} con problema` : `${pl(r.hechos, "archivo", "impresos")}`;
    if (!r.errores && $("#v-papel")) { $("#v-papel").value = v.ops.papel; v.verPapel(); }      // 11.6: el cambio de papel es solo por esa vez
    v.pintar();
    if (r.errores) {
      Herr.resultado(`<div class="v-fallo">${icono("info", 18)} <span>${r.errores} no se pudo imprimir. Revisa que la impresora esté prendida y con papel.</span>
        <button class="btn rojo" id="v-reint">Reintentar ${r.errores === 1 ? "el que falló" : `los ${r.errores} que fallaron`}</button></div>`);
      $("#v-reint").onclick = () => { $("#h-resultado").hidden = true;
        v.lista = v.lista.filter(a => a.estado === "error"); v.lista.forEach(a => { a.estado = ""; a.nota = ""; });
        v.pintar(); Herr.accion(); };
    }
  },
};
const Varios = {
  estado(k, e, nota) {
    const a = HERRAMIENTAS.varios.lista[k]; if (!a) return; a.estado = e; if (nota) a.nota = nota;
    const fila = document.querySelector(`.v-fila[data-k="${k}"]`);
    if (fila) { fila.classList.remove("mandando", "ok", "error"); if (e) fila.classList.add(e);
      if (e === "mandando") fila.scrollIntoView({ block: "nearest", behavior: "smooth" }); }
    const ic = $(`#v-e${k}`); if (!ic) return;
    ic.className = "v-estado " + e; ic.textContent = e === "ok" ? "✓" : e === "error" ? "!" : "";
    if (nota) $(`#v-t${k}`).textContent = nota;
    if (e === "ok") $(`#v-b${k}`).style.width = "100%";
    const hechos = HERRAMIENTAS.varios.lista.filter(x => x.estado === "ok" || x.estado === "error").length;
    $("#h-relleno").style.width = `${Math.max(6, 100 * hechos / HERRAMIENTAS.varios.lista.length)}%`;
    $("#h-txt").textContent = `Imprimiendo ${Math.min(hechos + 1, HERRAMIENTAS.varios.lista.length)} de ${HERRAMIENTAS.varios.lista.length}…`;
  },
  avance(k, i, t) { const b = $(`#v-b${k}`); if (b) b.style.width = `${100 * i / t}%`; },
  fin(hechos, errores) {
    const v = HERRAMIENTAS.varios;
    if (v._fin) { const f = v._fin; v._fin = null; f(hechos ? { ok: true, hechos, errores } : { error: "No se pudo imprimir ningún archivo." }); }
  },
};
window.Varios = Varios;

function medida(m) {     // «21.6 × 27.9 cm)» → «21.6/27.9»
  const x = (m || "").match(/([\d.]+)\s*×\s*([\d.]+)/); return x ? `${x[1]}/${x[2]}` : "3/4";
}
function rangosTexto(lista) {
  lista = [...new Set(lista)].sort((a, b) => a - b); const partes = [];
  for (let k = 0; k < lista.length; k++) { let j = k; while (j + 1 < lista.length && lista[j + 1] === lista[j] + 1) j++;
    partes.push(j > k ? `${lista[k] + 1}-${lista[j] + 1}` : `${lista[k] + 1}`); k = j; }
  return partes.join(", ");
}

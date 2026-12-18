"""Pestaña «Configuración»: los ajustes del programa, agrupados por secciones.
Cada cambio se guarda al momento (no hay botón de guardar)."""
import os
import sys
import tkinter as tk
from tkinter import ttk, messagebox

import config
import ui_estilo as ui
from ui_estilo import C, F, icono, fuente_icono

APP = "Lector PDF La Goma"
WINDOWS_PRED = "La predeterminada de Windows"
NINGUNA = "(ninguna — la elijo al imprimir)"

SECCIONES = [
    ("general", "General", "inicio"),
    ("apariencia", "Apariencia", "imagen"),
    ("imprimir", "Impresión", "imprimir"),
    ("ocr", "Reconocer texto (OCR)", "ocr"),
    ("convertir", "Word e imágenes a PDF", "word"),
    ("rendimiento", "Rendimiento", "comprimir"),
    ("acerca", "Acerca de", "ayuda"),
]


class PanelConfig(tk.Frame):
    def __init__(self, padre, app):
        super().__init__(padre, bg=C["app"])
        self.app, self.cfg = app, app.cfg
        self._vars = []                     # mantiene vivas las variables de tk
        fondo = tk.Canvas(self, bg=C["app"], highlightthickness=0)
        fondo.place(x=0, y=0, relwidth=1, relheight=1)
        fondo.bind("<Configure>", lambda e: ui.cuadricula(fondo, e.width, e.height))

        marco = ui.Panel(self, bg=C["barra"], padx=0, pady=0, radio=ui.RADIO_GR, llenar=True)
        marco.place(relx=0.5, y=22, anchor="n", relwidth=0.86, relheight=1, height=-44)
        tarjeta = marco.cuerpo

        cab = tk.Frame(tarjeta, bg=C["barra"], padx=18, pady=14)
        cab.pack(fill="x")
        cerrar = tk.Label(cab, text=icono("cerrar"), font=fuente_icono(14), bg=C["barra"], fg=C["texto2"],
                          cursor="hand2", padx=8, pady=4)
        cerrar.pack(side="left", padx=(0, 10))
        cerrar.bind("<Button-1>", lambda e: app.cerrar_configuracion())
        cerrar.bind("<Enter>", lambda e: cerrar.configure(bg=C["hover"], fg=C["goma"]))
        cerrar.bind("<Leave>", lambda e: cerrar.configure(bg=C["barra"], fg=C["texto2"]))
        ui.Tooltip(cerrar, "Cerrar configuración (Esc)")
        tk.Label(cab, text="Configuración", bg=C["barra"], fg=C["texto"], font=ui.FT(19),
                 anchor="w").pack(side="left")
        self.lbl_guardado = tk.Label(cab, text="", bg=C["barra"], fg=C["ok"], font=F(10, "bold"))
        self.lbl_guardado.pack(side="right")
        tk.Label(cab, text="   Los cambios se guardan solos.", bg=C["barra"], fg=C["texto2"],
                 font=F(10)).pack(side="left", pady=(8, 0))
        tk.Frame(tarjeta, bg=C["borde"], height=1).pack(fill="x")

        cuerpo = tk.Frame(tarjeta, bg=C["barra"])
        cuerpo.pack(fill="both", expand=True)
        nav = tk.Frame(cuerpo, bg=C["panel"], width=int(250 * getattr(app, "_esc_ui", 1)))
        nav.pack(side="left", fill="y")
        nav.pack_propagate(False)
        tk.Frame(cuerpo, bg=C["borde"], width=1).pack(side="left", fill="y")

        # zona derecha con desplazamiento
        der = tk.Frame(cuerpo, bg=C["barra"])
        der.pack(side="left", fill="both", expand=True)
        self.cv = tk.Canvas(der, bg=C["panel"], highlightthickness=0)
        sb = ttk.Scrollbar(der, orient="vertical", command=self.cv.yview)
        self.cv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.cv.pack(side="left", fill="both", expand=True)
        self.contenido = tk.Frame(self.cv, bg=C["panel"], padx=30, pady=20)
        self._win = self.cv.create_window(0, 0, window=self.contenido, anchor="nw")
        self.contenido.bind("<Configure>", lambda e: self.cv.configure(scrollregion=self.cv.bbox("all")))
        self.cv.bind("<Configure>", lambda e: self.cv.itemconfigure(self._win, width=e.width))
        for w in (self.cv, self.contenido):
            w.bind("<MouseWheel>", self._rueda)
            w.bind("<Button-4>", self._rueda)
            w.bind("<Button-5>", self._rueda)

        self.botones = {}
        tk.Frame(nav, bg=C["panel"], height=12).pack()
        for clave, texto, ico in SECCIONES:
            b = tk.Frame(nav, bg=C["panel"], cursor="hand2", padx=14, pady=9)
            b.pack(fill="x", padx=10, pady=1)
            i = tk.Label(b, text=icono(ico), font=fuente_icono(12), bg=C["panel"], fg=C["texto2"], width=2)
            i.pack(side="left")
            t = tk.Label(b, text=texto, font=F(10, "bold"), bg=C["panel"], fg=C["texto2"], anchor="w")
            t.pack(side="left", padx=(8, 0), fill="x")
            for w in (b, i, t):
                w.bind("<Button-1>", lambda e, k=clave: self.ver(k))
            self.botones[clave] = (b, i, t)
        self.ver(getattr(app, "_seccion_config", "general"))

    # ------------------------------------------------------------------ utilidades
    def _rueda(self, e):
        arriba = getattr(e, "delta", 0) > 0 or getattr(e, "num", 0) == 4
        self.cv.yview_scroll(-2 if arriba else 2, "units")

    def _guardar(self):
        self.app.guardar_config()
        self.lbl_guardado.config(text="✓ Guardado")
        if getattr(self, "_id_g", None):
            self.after_cancel(self._id_g)
        self._id_g = self.after(1600, lambda: self.lbl_guardado.winfo_exists() and self.lbl_guardado.config(text=""))

    def _poner(self, clave, valor):
        self.cfg[clave] = valor
        self._guardar()

    def ver(self, clave):
        self.app._seccion_config = clave
        for k, (b, i, t) in self.botones.items():
            activo = k == clave
            fondo = C["goma2"] if activo else C["panel"]
            for w in (b, i, t):
                w.configure(bg=fondo)
            i.configure(fg=C["goma"] if activo else C["texto2"])
            t.configure(fg=C["goma"] if activo else C["texto2"])
        for w in self.contenido.winfo_children():
            w.destroy()
        getattr(self, "_sec_" + clave)()
        self.cv.yview_moveto(0)
        self.after(50, self._enlazar_rueda)

    def _enlazar_rueda(self):
        def rec(w):
            w.bind("<MouseWheel>", self._rueda, add="+")
            w.bind("<Button-4>", self._rueda, add="+")
            w.bind("<Button-5>", self._rueda, add="+")
            for h in w.winfo_children():
                if not isinstance(h, (ttk.Combobox, ttk.Spinbox)):
                    rec(h)
        rec(self.contenido)

    # bloques de la interfaz
    def _titulo(self, texto, desc=""):
        tk.Label(self.contenido, text=texto, bg=C["panel"], fg=C["texto"], font=ui.FT(15),
                 anchor="w").pack(fill="x")
        if desc:
            tk.Label(self.contenido, text=desc, bg=C["panel"], fg=C["texto2"], font=F(10), anchor="w",
                     justify="left").pack(fill="x", pady=(2, 0))
        tk.Frame(self.contenido, bg=C["panel"], height=10).pack()

    def _grupo(self, texto):
        tk.Label(self.contenido, text=texto.upper(), bg=C["panel"], fg=C["texto3"], font=F(9, "bold"),
                 anchor="w").pack(fill="x", pady=(14, 4))

    def _tarjeta(self, pady=10):
        """Tarjeta redondeada sin línea de contorno: se separa del fondo con una sombra suave."""
        p = ui.Panel(self.contenido, bg=C["barra"], radio=ui.RADIO_MED, padx=12, pady=max(2, pady - 6),
                     sombra=True, borde=False)
        p.pack(fill="x", pady=4)
        return p.cuerpo

    def _fila(self, etiqueta, ayuda=""):
        f = self._tarjeta(pady=10)
        txt = tk.Frame(f, bg=C["barra"])
        txt.pack(side="left", fill="x", expand=True)
        tk.Label(txt, text=etiqueta, bg=C["barra"], fg=C["texto"], font=F(10, "bold"), anchor="w").pack(fill="x")
        if ayuda:
            tk.Label(txt, text=ayuda, bg=C["barra"], fg=C["texto2"], font=F(9), anchor="w", justify="left",
                     wraplength=560).pack(fill="x")
        ctrl = tk.Frame(f, bg=C["barra"])
        ctrl.pack(side="right")
        return ctrl

    def _si_no(self, clave, etiqueta, ayuda="", defecto=False, al_cambiar=None):
        ctrl = self._fila(etiqueta, ayuda)
        v = tk.BooleanVar(value=bool(self.cfg.get(clave, defecto)))
        self._vars.append(v)

        def cambio():
            self._poner(clave, v.get())
            if al_cambiar:
                al_cambiar(v.get())
        ttk.Checkbutton(ctrl, text="Activado", variable=v, command=cambio).pack()
        return v

    def _lista(self, clave, etiqueta, opciones, ayuda="", defecto=None, ancho=30, convertir=str):
        """opciones: lista de (valor_guardado, texto_mostrado)."""
        ctrl = self._fila(etiqueta, ayuda)
        textos = [t for _, t in opciones]
        actual = self.cfg.get(clave, defecto)
        mostrado = next((t for val, t in opciones if str(val) == str(actual)), textos[0] if textos else "")
        v = tk.StringVar(value=mostrado)
        self._vars.append(v)
        cb = ttk.Combobox(ctrl, textvariable=v, values=textos, state="readonly", width=ancho)
        cb.pack()

        def cambio(_=None):
            valor = next(val for val, t in opciones if t == v.get())
            self._poner(clave, convertir(valor) if valor is not None else valor)
        cb.bind("<<ComboboxSelected>>", cambio)
        return v

    def _numero(self, clave, etiqueta, desde, hasta, paso=1, ayuda="", defecto=0, sufijo=""):
        ctrl = self._fila(etiqueta, ayuda)
        v = tk.IntVar(value=int(self.cfg.get(clave, defecto)))
        self._vars.append(v)

        def cambio(*_):
            try:
                n = int(v.get())
            except (tk.TclError, ValueError):
                return
            n = max(desde, min(hasta, n))
            if n != self.cfg.get(clave):
                self._poner(clave, n)
        sp = ttk.Spinbox(ctrl, from_=desde, to=hasta, increment=paso, textvariable=v, width=7, command=cambio)
        sp.pack(side="left")
        sp.bind("<FocusOut>", cambio)
        sp.bind("<Return>", cambio)
        if sufijo:
            tk.Label(ctrl, text=sufijo, bg=C["barra"], fg=C["texto2"], font=F(10)).pack(side="left", padx=(6, 0))
        return v

    def _boton(self, etiqueta, ayuda, texto_boton, comando, secundario=True):
        ctrl = self._fila(etiqueta, ayuda)
        ui.BotonPrimario(ctrl, texto_boton, comando, secundario=secundario).pack()

    # ------------------------------------------------------------------ secciones
    def _sec_general(self):
        self._titulo("General", "Cómo abre el programa y qué muestra el inicio.")
        self._grupo("Inicio")
        self._si_no("modo_facil", "Modo fácil", "El inicio muestra todas las tareas con tarjetas grandes y "
                    "explicaciones, en lugar de Acciones rápidas y el ticket del día.", False,
                    al_cambiar=lambda v: self.app.reconstruir_inicio())
        self._boton("Acciones rápidas", "Elige cuáles 8 tareas aparecen en el inicio (o deja que se elijan "
                    "solas según lo que más usas).", "Personalizar…", self.app.personalizar_acciones)
        self._si_no("asistente_al_iniciar", "Mostrar «¿Qué quieres hacer?» al abrir el programa",
                    "Un asistente con botones grandes que guía paso a paso. Útil si lo usa alguien "
                    "que casi no usa la computadora.", False)
        self._si_no("abrir_maximizado", "Abrir la ventana maximizada", "Ocupa toda la pantalla al iniciar.",
                    True)
        self._grupo("Al abrir un PDF")
        self._lista("zoom_inicial", "Tamaño de la página", [("ancho", "Ajustar al ancho"),
                                                            ("pagina", "Página completa"),
                                                            ("100", "Tamaño real (100 %)")], defecto="ancho")
        self._si_no("mostrar_miniaturas", "Mostrar el panel de páginas (miniaturas)", "", True,
                    al_cambiar=lambda v: self._panel("pags", v))
        self._si_no("mostrar_herramientas_goma" if ui.GOMA else "mostrar_herramientas",
                    "Mostrar el panel «Todas las herramientas»", "", not ui.GOMA,
                    al_cambiar=lambda v: self._panel("her", v))
        self._grupo("Archivos recientes")
        self._boton("Borrar la lista de recientes", "Solo se quita de la lista; los archivos no se tocan.",
                    "Borrar lista", self._borrar_recientes)
        import seguridad
        self._grupo("Privacidad de los clientes")
        self._lista("rastros_dias", "Borrar rastros de documentos después de",
                    seguridad.OPCIONES_RASTROS, defecto=7, ancho=16, convertir=int,
                    ayuda="Miniaturas, recientes y nombres de archivo del historial (las cuentas de hojas "
                          "se conservan).")
        self._si_no("modo_discreto", "Modo discreto",
                    "No guarda recientes ni nombres de archivo en el historial (para actas, INE, recibos…).",
                    False, al_cambiar=lambda v: self.app._aplicar_discreto())
        self._boton("Borrar rastros ahora", "Quita ya todo lo guardado de documentos de clientes.",
                    "Borrar…", self.app.borrar_rastros_ya)
        import instalador
        if instalador.es_windows() and instalador.es_exe():
            self._grupo("Este equipo")
            if instalador.corriendo_instalado():
                self._boton("Visor de PDF predeterminado", "Que los PDF se abran con este programa al darles "
                            "doble clic.", "Elegir…", instalador.abrir_predeterminadas)
                self._boton("Desinstalar", "Quita el programa de este equipo (tus archivos no se tocan).",
                            "Desinstalar…", self.app.desinstalar)
            else:
                self._boton("Instalar en este equipo", "Para abrirlo desde el menú Inicio y como visor de PDF.",
                            "Instalar…", self.app.instalar)
        if self.app.cfg.get("residente", False):
            self._boton("Cerrar del todo", "Con «Abrir al instante» el programa se queda listo en segundo plano "
                        "al salir. Esto lo cierra por completo esta vez.", "Salir del todo",
                        lambda: self.app.salir(del_todo=True))

    def _sec_apariencia(self):
        self._titulo("Apariencia", "Colores, tamaño de letra y cómo se ve el programa.")
        self._grupo("Estilo")
        self._lista("estilo", "Estilo del programa",
                    [("goma", "La Goma (minimalista)"), ("clasico", "Clásico (barras y paneles completos)")],
                    defecto="goma", ayuda="La Goma: papel y tinta, menos botones y el buscador de acciones "
                                         "(Ctrl+K). Se aplica al reiniciar.")

        def al_cambiar_temporada(_v):
            dec = getattr(self.app, "temporada", None)
            if dec is not None:
                dec.refrescar()
        self._si_no("mica", "Tono del fondo de pantalla (efecto Mica)",
                    "El fondo del programa toma apenas el color de tu fondo de pantalla, como las ventanas de "
                    "Windows 11. Se aplica al reiniciar.", True)
        self._si_no("temporada", "Decoración de temporada",
                    "Cada mes su tema en el Inicio: nieve en diciembre, papel picado en septiembre y noviembre, "
                    "corazones en febrero… La lluvia dura unos segundos. No se ve en modo discreto.", True,
                    al_cambiar=al_cambiar_temporada)
        self._grupo("Colores")
        tema = self.cfg.get("tema", "auto")
        nombre = {"auto": "Como Windows (claro u oscuro)", "hora": "Según la hora (claro de día, oscuro de noche)"
                  }.get(tema) or ui.TEMAS.get(tema, ("?",))[0]
        self._boton("Tema (fondo claro u oscuro)", f"Tema actual: {nombre}", "Elegir tema…", self.app.apariencia)
        if tema == "hora":
            temas = [(k, t[0]) for k, t in ui.TEMAS.items()]
            self._lista("tema_dia", "Tema de día (7:00 a 19:00)", [(k, n) for k, n in temas if not ui.TEMAS[k][1]],
                        defecto="claro", ayuda="Se aplica al reiniciar.")
            self._lista("tema_noche", "Tema de noche", [(k, n) for k, n in temas if ui.TEMAS[k][1]],
                        defecto="oscuro", ayuda="Se aplica al reiniciar.")
        self._acentos()
        self._grupo("Letra")
        self._tamanos_letra()
        self._grupo("Espacio y movimiento")
        self._si_no("vista_compacta", "Vista compacta", "Menos espacio entre elementos para que quepa más "
                    "en laptops o pantallas chicas. Se aplica al reiniciar.", False)
        self._si_no("fondo_cuadricula", "Fondo cuadriculado (estilo cuaderno)", "Se aplica al reiniciar.", False)
        self._si_no("animaciones", "Movimientos suaves", "Tarjetas que se elevan, cambios de pantalla y "
                    "avisos con animación. Apágalo si la computadora es muy lenta.", True,
                    al_cambiar=lambda v: setattr(ui, "ANIMAR", bool(v)))
        self._si_no("pantalla_bienvenida", "Mostrar el logo mientras abre", "Pantalla de bienvenida de un "
                    "instante al abrir el programa.", True)
        self._aviso_reinicio = None
        self._boton("Aplicar cambios de apariencia", "Reinicia el programa para ver el color, el tamaño de letra, "
                    "la vista compacta o el fondo en todas las pantallas.", "Reiniciar ahora", self.app.reiniciar,
                    secundario=False)

    def _pendiente(self, texto):
        """Avisa que el cambio se ve completo al reiniciar."""
        self.lbl_guardado.config(text="✓ Guardado · " + texto)

    def _acentos(self):
        """Fila de círculos de color: el que elijas pinta botones, marcas y selecciones (claro y oscuro)."""
        f = self._tarjeta(pady=12)
        tk.Label(f, text="Color principal", bg=C["barra"], fg=C["texto"], font=F(10, "bold"),
                 anchor="w").pack(fill="x")
        tk.Label(f, text="Pinta botones, selecciones y marcas en todo el programa, también en modo oscuro. "
                         "Se ve completo al reiniciar.", bg=C["barra"], fg=C["texto2"], font=F(9), anchor="w",
                 justify="left", wraplength=560).pack(fill="x")
        fila = tk.Frame(f, bg=C["barra"])
        fila.pack(anchor="w", pady=(10, 0))
        actual = self.cfg.get("acento", "tema")
        d = int(46 * ui.ESCALA_TEXTO)
        self._circulos = {}
        for clave, (nombre, claro, oscuro) in ui.ACENTOS.items():
            caja = tk.Frame(fila, bg=C["barra"], cursor="hand2")
            caja.pack(side="left", padx=(0, 14))
            cv = tk.Canvas(caja, width=d + 8, height=d + 8, bg=C["barra"], highlightthickness=0, cursor="hand2")
            cv.pack()
            if clave == "tema":
                col = ui.paleta_de(ui.TEMA_ACTUAL, acento="tema")[0]["goma"]
            else:
                col = oscuro if ui.MODO_OSCURO else claro
            lbl = tk.Label(caja, text=nombre, bg=C["barra"], fg=C["texto2"], font=F(9), cursor="hand2")
            lbl.pack(pady=(2, 0))
            self._circulos[clave] = (cv, col, lbl)
            for w in (caja, cv, lbl):
                w.bind("<Button-1>", lambda e, k=clave: self._elegir_acento(k))
        self._pintar_acentos(actual)

    def _pintar_acentos(self, elegido):
        d = int(46 * ui.ESCALA_TEXTO)
        for clave, (cv, col, lbl) in self._circulos.items():
            cv.delete("all")
            sel = clave == elegido
            if sel:
                cv.create_oval(1, 1, d + 7, d + 7, outline=col, width=3)
            if clave == "tema":                      # medio y medio: «el que trae el tema»
                cv.create_arc(5, 5, d + 3, d + 3, start=90, extent=180, fill=col, outline="")
                cv.create_arc(5, 5, d + 3, d + 3, start=270, extent=180, fill=C["suave"], outline="")
                cv.create_oval(5, 5, d + 3, d + 3, outline=C["borde"])
            else:
                cv.create_oval(5, 5, d + 3, d + 3, fill=col, outline="")
            if sel:
                c = (d + 8) / 2
                cv.create_line(c - 9, c, c - 2, c + 7, c + 10, c - 7, fill="white" if clave != "tema" else C["texto"],
                               width=3, capstyle="round", joinstyle="round")
            lbl.configure(fg=C["texto"] if sel else C["texto2"], font=F(9, "bold" if sel else "normal"))

    def _elegir_acento(self, clave):
        if clave == self.cfg.get("acento", "tema"):
            return
        self._poner("acento", clave)
        self._pintar_acentos(clave)
        self._pendiente("reinicia para ver el color nuevo")

    def _tamanos_letra(self):
        """Cuatro botones con «Aa» del tamaño real: se ve la diferencia antes de elegir."""
        f = self._tarjeta(pady=12)
        tk.Label(f, text="Tamaño de la letra", bg=C["barra"], fg=C["texto"], font=F(10, "bold"),
                 anchor="w").pack(fill="x")
        tk.Label(f, text="Más grande para leer a distancia del mostrador; más pequeña si la pantalla es chica. "
                         "Se aplica al reiniciar.", bg=C["barra"], fg=C["texto2"], font=F(9), anchor="w",
                 justify="left", wraplength=560).pack(fill="x")
        fila = tk.Frame(f, bg=C["barra"])
        fila.pack(anchor="w", pady=(10, 0))
        self._botones_letra = {}
        base = ui._FAMILIA
        for clave, (nombre, escala) in ui.TAMANOS_TEXTO.items():
            p = ui.Panel(fila, bg=C["campo"], padx=16, pady=8, radio=ui.RADIO_MED, sombra=False, cursor="hand2")
            p.pack(side="left", padx=(0, 10))
            muestra = tk.Label(p.cuerpo, text="Aa", bg=C["campo"], fg=C["texto"],
                               font=(base, round(15 * escala), "bold"), cursor="hand2")
            muestra.pack()
            t = tk.Label(p.cuerpo, text=nombre, bg=C["campo"], fg=C["texto2"], font=(base, round(9 * escala)),
                         cursor="hand2")
            t.pack()
            self._botones_letra[clave] = (p, muestra, t)
            for w in p.partes():
                w.bind("<Button-1>", lambda e, k=clave: self._elegir_letra(k))
        self._pintar_letra(self.cfg.get("tamano_texto", "normal"))

    def _pintar_letra(self, elegido):
        for clave, (p, muestra, t) in self._botones_letra.items():
            sel = clave == elegido
            fondo = C["goma2"] if sel else C["campo"]
            p.configure_fondo(fondo)
            p.resaltar(C["goma"] if sel else None)
            for w in (muestra, t):
                w.configure(fg=C["goma"] if sel else (C["texto"] if w is muestra else C["texto2"]))

    def _elegir_letra(self, clave):
        if clave == self.cfg.get("tamano_texto", "normal"):
            return
        self._poner("tamano_texto", clave)
        self._pintar_letra(clave)
        self._pendiente("reinicia para ver la letra nueva")

    def _panel(self, cual, visible):
        panel = self.app.panel_pags if cual == "pags" else self.app.panel_her
        if bool(panel.winfo_manager()) != visible:
            (self.app.alternar_miniaturas if cual == "pags" else self.app.alternar_herramientas)()

    def _borrar_recientes(self):
        if messagebox.askyesno(APP, "¿Borrar la lista de archivos recientes?", parent=self):
            self.app._borrar_recientes()
            self.app.aviso("Lista de recientes borrada.")

    def _sec_imprimir(self):
        import pdf_impresion as imp
        self._titulo("Impresión", "Con estos valores abre la ventana de imprimir (ahí puedes cambiarlos para "
                                  "un trabajo en particular).")
        nombres = []
        if imp.hay_impresion_directa():
            try:
                nombres, _ = imp.listar_impresoras()
            except Exception:
                nombres = []
        self._grupo("Impresoras")
        self._lista("impresora_pred", "Impresora principal (color)", [("", WINDOWS_PRED)] +
                    [(n, n) for n in nombres], defecto="", ancho=38)
        self._lista("impresora_bn_pred", "Impresora para blanco y negro",
                    [("", NINGUNA)] + [(n, n) for n in nombres], defecto="", ancho=38,
                    ayuda="Se usa cuando activas «Usar otra impresora para las hojas en blanco y negro».")
        if not nombres:
            tk.Label(self.contenido, text="⚠ " + (imp.ERROR_IMPRESORAS or "No se encontraron impresoras en este "
                                                  "equipo."), bg=C["barra"], fg=C["bad"], font=F(9),
                     anchor="w", wraplength=700, justify="left").pack(fill="x", pady=(2, 0))
        if nombres:
            self._grupo("Cada impresora")
            tk.Label(self.contenido, text="«Siempre B/N»: aunque sea de color, todo lo que se le mande sale en "
                                          "grises.  «Repartir»: se usa al imprimir varios archivos entre "
                                          "varias impresoras.", bg=C["barra"], fg=C["texto2"], font=F(9),
                     anchor="w", justify="left", wraplength=700).pack(fill="x", pady=(0, 4))
            for n in nombres:
                self._fila_impresora(n)
        self._grupo("Valores iniciales")
        self._lista("imprimir_sencillo", "Ventana de imprimir", [(True, "Sencilla (lo esencial, letras grandes)"),
                                                                 (False, "Todas las opciones")], defecto=True,
                    ancho=38, convertir=lambda x: x)
        self._lista("papel_pred", "Papel", [(p, p) for p in imp.PAPELES], defecto="Carta (21.6 × 27.9 cm)",
                    ancho=38)
        self._lista("orientacion_pred", "Hoja", [("auto", "Automático (como venga cada página)"),
                                                 ("vertical", "Siempre vertical"),
                                                 ("horizontal", "Siempre horizontal")], defecto="auto", ancho=38)
        self._lista("calidad_pred", "Calidad", [(t, t) for t in ("Borrador (150 ppp)", "Normal (300 ppp)",
                                                                  "Alta (600 ppp)")], defecto="Normal (300 ppp)")
        self._lista("color_pred", "Color", [(t, t) for t in ("Todo a color", "Todo en blanco y negro",
                                                              "Automático (detectar páginas a color)")],
                    defecto="Todo a color", ancho=38)
        self._numero("margen_pred", "Margen", 0, 30, 1, defecto=5, sufijo="mm")
        self._si_no("intercalar_pred", "Intercalar copias (1,2,3 · 1,2,3)", "", True)
        self._si_no("numerar_pred", "Numerar hojas en la esquina", "Ayuda a juntar las hojas en orden.", False)
        self._grupo("Detección de color")
        self._lista("sensibilidad_color", "¿Qué cuenta como página a color?",
                    [("detalles", "Ignorar detalles pequeños (logos, sellos, firmas)"),
                     ("cualquiera", "Cualquier color, por pequeño que sea")], defecto="detalles", ancho=46,
                    ayuda="Se usa en «Automático (detectar páginas a color)».")
        self._grupo("Al terminar")
        self._si_no("cerrar_al_imprimir", "Cerrar la ventana de imprimir al terminar",
                    "Muestra un aviso «Enviado a la impresora» que se quita solo.", True)
        self._si_no("sonido_imprimir", "Sonido al terminar de mandar a imprimir",
                    "Un aviso corto de Windows para saber que ya salió, aunque estés atendiendo.", True)

    def _fila_impresora(self, nombre):
        ctrl = self._fila(nombre)
        for clave, texto in (("impresoras_solo_bn", "Siempre B/N"), ("impresoras_reparto", "Repartir")):
            v = tk.BooleanVar(value=nombre in self.cfg.get(clave, []))
            self._vars.append(v)

            def cambio(v=v, clave=clave):
                lista = [x for x in self.cfg.get(clave, []) if x != nombre]
                if v.get():
                    lista.append(nombre)
                self._poner(clave, lista)
            ttk.Checkbutton(ctrl, text=texto, variable=v, command=cambio).pack(side="left", padx=(14, 0))

    def _sec_ocr(self):
        import pdf_core as core
        self._titulo("Reconocer texto (OCR)", "Para convertir escaneos en PDF donde se puede buscar y copiar.")
        self._lista("ocr_dpi", "Resolución", [(200, "Rápida (200 ppp)"), (300, "Normal (300 ppp) — recomendada"),
                                              (400, "Alta (400 ppp) — letra muy pequeña")], defecto=300,
                    ancho=36, convertir=int)
        self._lista("ocr_idioma", "Idioma del texto", [("spa+eng", "Español e inglés"), ("spa", "Solo español"),
                                                       ("eng", "Solo inglés")], defecto="spa+eng")
        n = os.cpu_count() or 2
        auto = max(1, min(n - 1, 4))
        self._lista("ocr_nucleos", "Núcleos del procesador",
                    [(0, f"Automático ({auto} de {n})")] + [(i, f"{i}") for i in range(1, n + 1)],
                    defecto=0, convertir=int,
                    ayuda="Más núcleos = más rápido, pero la computadora va más lenta mientras trabaja.")
        del core

    def _sec_convertir(self):
        import convertir as CV
        self._titulo("Word e imágenes a PDF", "Valores iniciales al convertir.")
        self._lista("conv_papel", "Hoja para las imágenes", [(p, p) for p in ("Carta", "Oficio", "A4",
                                                                              "Tamaño de la imagen")],
                    defecto="Carta")
        self._numero("conv_margen", "Margen alrededor de las imágenes", 0, 30, 1, defecto=5, sufijo="mm")
        motor = CV.motor_word()
        self._grupo("Documentos de Word")
        ctrl = self._fila("Se convierten con", motor[1])
        tk.Label(ctrl, text="✓" if motor[0] == "word" else "•", bg=C["barra"],
                 fg=C["ok"] if motor[0] == "word" else C["texto2"], font=F(14, "bold")).pack()
        if motor[0] == "basico":
            tk.Label(self.contenido, text="Para que los .docx queden idénticos al original instala Microsoft Word "
                                          "o LibreOffice (gratuito) en este equipo.", bg=C["barra"],
                     fg=C["texto2"], font=F(9), anchor="w").pack(fill="x", pady=(4, 0))

    def _sec_rendimiento(self):
        self._titulo("Rendimiento", "Qué tan rápido va el programa en esta computadora y cómo aprovecharla.")
        self._grupo("Prueba de velocidad")
        self._prueba_velocidad()
        self._grupo("Abrir al instante")
        self._si_no("residente", "Dejar listo al prender Windows",
                    "El programa arranca escondido al prender la computadora y, al abrirlo, aparece al "
                    "instante. Al cerrarlo con la ✕ se vuelve a esconder (los documentos se cierran). Usa unos "
                    "100–150 MB de memoria todo el día. Para cerrarlo de verdad: Menú › Salir del todo.", False,
                    al_cambiar=self._cambiar_residente)
        self._grupo("Imprimir más rápido")
        import render_paralelo
        n = render_paralelo.nucleos()
        self._si_no("imprimir_paralelo", "Preparar las hojas en varios núcleos",
                    f"Mientras una hoja se manda a la impresora, las siguientes se van preparando en "
                    f"{n} núcleo(s) del procesador. Se nota en trabajos de 6 hojas o más.", True,
                    al_cambiar=lambda v: render_paralelo.AJUSTES.update(paralelo=bool(v)))
        self._si_no("calidad_justa", "Calidad justa en hojas escaneadas",
                    "Una hoja escaneada a 200 ppp se manda a 200 ppp, no a 300: sale igual y llega antes "
                    "a la impresora. No cambia nada en hojas con texto.", True,
                    al_cambiar=lambda v: render_paralelo.AJUSTES.update(justo=bool(v)))
        self._grupo("Memoria")
        self._numero("mem_deshacer_mb", "Memoria para «Deshacer»", 50, 1000, 50, defecto=200, sufijo="MB",
                     ayuda="Más memoria permite deshacer más cambios en PDF grandes.")
        self._numero("cache_paginas_mb", "Páginas guardadas en memoria", 40, 600, 20, defecto=120, sufijo="MB",
                     ayuda="Hace más rápido regresar a páginas ya vistas.")

    def _cambiar_residente(self, activar):
        import instalador
        ok = instalador.inicio_con_windows(bool(activar))
        if activar and not ok and instalador.es_windows():
            messagebox.showwarning(APP, "No se pudo agregar al inicio de Windows. El programa igual se "
                                        "quedará listo al cerrarlo con la ✕ mientras la computadora esté prendida.",
                                   parent=self)
        self._pendiente("listo al prender Windows" if activar else "ya no se queda en segundo plano")

    def _prueba_velocidad(self):
        """Tarjeta con el botón para medir y, si ya se midió antes, los últimos resultados."""
        import prueba_velocidad as pv
        f = self._tarjeta(pady=12)
        cab = tk.Frame(f, bg=C["barra"])
        cab.pack(fill="x")
        txt = tk.Frame(cab, bg=C["barra"])
        txt.pack(side="left", fill="x", expand=True)
        tk.Label(txt, text="Medir la velocidad de esta computadora", bg=C["barra"], fg=C["texto"],
                 font=F(10, "bold"), anchor="w").pack(fill="x")
        tk.Label(txt, text="Abre un PDF de prueba, cambia de página, prepara 24 hojas para imprimir (como antes "
                           "y como ahora) y mide el disco. Tarda menos de un minuto; no imprime nada.",
                 bg=C["barra"], fg=C["texto2"], font=F(9), anchor="w", justify="left",
                 wraplength=520).pack(fill="x")
        self._btn_prueba = ui.BotonPrimario(cab, "Medir ahora", self._correr_prueba)
        self._btn_prueba.pack(side="right")
        self._caja_prueba = tk.Frame(f, bg=C["barra"])
        self._caja_prueba.pack(fill="x", pady=(8, 0))
        prev = pv.anterior()
        if prev:
            self._mostrar_resultados([(k, v, None, "") for k, v in prev.items()], previo=None,
                                     titulo="Última medición")

    def _correr_prueba(self):
        import threading
        import prueba_velocidad as pv
        if getattr(self, "_midiendo", False):
            return
        self._midiendo = True
        previo = pv.anterior()
        for w in self._caja_prueba.winfo_children():
            w.destroy()
        lbl = tk.Label(self._caja_prueba, text="Midiendo…", bg=C["barra"], fg=C["texto2"], font=F(10), anchor="w")
        lbl.pack(fill="x")
        barra = ttk.Progressbar(self._caja_prueba, maximum=1.0, mode="determinate")
        barra.pack(fill="x", pady=(4, 0))
        res = {}

        def avisar(texto, fr):
            self.after(0, lambda: lbl.winfo_exists() and (lbl.config(text=texto), ui.progreso_suave(barra, fr)))

        def trabajo():
            try:
                res["r"] = pv.correr(avisar)
            except Exception as ex:
                res["error"] = ex
            self.after(0, fin)

        def fin():
            self._midiendo = False
            if not self._caja_prueba.winfo_exists():
                return
            for w in self._caja_prueba.winfo_children():
                w.destroy()
            if "error" in res:
                tk.Label(self._caja_prueba, text=f"No se pudo terminar la prueba: {res['error']}", bg=C["barra"],
                         fg=C["bad"], font=F(10), anchor="w", wraplength=600, justify="left").pack(fill="x")
                return
            import instalador
            pv.guardar(res["r"], instalador.VERSION)
            self._mostrar_resultados(res["r"], previo, "Resultado de hoy")
        threading.Thread(target=trabajo, daemon=True).start()

    def _mostrar_resultados(self, resultados, previo, titulo):
        import prueba_velocidad as pv
        caja = self._caja_prueba
        tk.Label(caja, text=titulo.upper(), bg=C["barra"], fg=C["texto3"], font=F(8, "bold"), anchor="w").pack(
            fill="x", pady=(2, 4))
        tabla = tk.Frame(caja, bg=C["barra"])
        tabla.pack(fill="x")
        colores = {"Bien": C["ok"], "Regular": C["warn"], "Lento": C["bad"], "Igual": C["texto2"]}
        unidades = {"cambiar_pagina": "ms", "disco": "MB/s", "mejora_imprimir": "x"}
        for fila, (clave, valor, unidad, nota) in enumerate(resultados):
            unidad = unidad or unidades.get(clave, "s")
            cal = pv.calificar(clave, valor)
            tk.Label(tabla, text=pv.NOMBRES.get(clave, clave), bg=C["barra"], fg=C["texto"], font=F(10),
                     anchor="w").grid(row=fila, column=0, sticky="w", pady=1)
            tk.Label(tabla, text=pv.formato(valor, unidad), bg=C["barra"], fg=C["texto"], font=F(10, "bold"),
                     anchor="e", width=10).grid(row=fila, column=1, sticky="e", padx=(12, 8))
            tk.Label(tabla, text=cal, bg=C["barra"], fg=colores.get(cal, C["texto2"]), font=F(9, "bold"),
                     anchor="w", width=8).grid(row=fila, column=2, sticky="w")
            extra = nota
            if previo and clave in previo and previo[clave]:
                antes = previo[clave]
                mejor_si_baja = clave not in ("disco", "mejora_imprimir")
                cambio = (antes - valor) / antes if mejor_si_baja else (valor - antes) / antes
                minimo = {"cambiar_pagina": 5, "disco": 20, "mejora_imprimir": 0.2}.get(clave, 0.1)
                if abs(cambio) >= 0.05 and abs(valor - antes) >= minimo:      # sin contar diferencias mínimas
                    extra = (f"{abs(cambio) * 100:.0f} % {'mejor' if cambio > 0 else 'peor'} que la vez pasada"
                             + (f" · {nota}" if nota else ""))
            tk.Label(tabla, text=extra, bg=C["barra"], fg=C["texto2"], font=F(9), anchor="w", justify="left",
                     wraplength=330).grid(row=fila, column=3, sticky="w")
        tabla.grid_columnconfigure(3, weight=1)
        pie = tk.Frame(caja, bg=C["barra"])
        pie.pack(fill="x", pady=(6, 0))
        enlace = tk.Label(pie, text="Ver todas las mediciones →", bg=C["barra"], fg=C["azul"], font=F(9, "bold"),
                          cursor="hand2", anchor="w")
        enlace.pack(side="left")
        enlace.bind("<Button-1>", lambda e: self._abrir(pv.RUTA_REPORTE))

    def _sec_acerca(self):
        import instalador
        self._titulo(APP, f"Versión {instalador.VERSION} · Papelería La Goma")
        try:                                        # logo oficial sobre su color crema
            self._img_logo_acerca = ui.imagen_logo_completo(150)
            tarjeta = ui.Panel(self.contenido, bg=ui.MARCA["crema"], radio=ui.RADIO_MED, padx=20, pady=18,
                               sombra=True, borde=False)
            tarjeta.pack(anchor="w", pady=(4, 12))
            tk.Label(tarjeta.cuerpo, image=self._img_logo_acerca, bg=ui.MARCA["crema"]).pack(side="left")
            txt = tk.Frame(tarjeta.cuerpo, bg=ui.MARCA["crema"])
            txt.pack(side="left", padx=(26, 10))
            for t, f, col in (("Papelería La Goma", ui.FT(16), ui.MARCA["marino"]),
                              ("Iztapalapa · CDMX", F(10), ui.mezcla(ui.MARCA["marino"], ui.MARCA["crema"], 0.3)),
                              (f"Lector PDF · versión {instalador.VERSION}", F(10, "bold"), ui.MARCA["rojo"])):
                tk.Label(txt, text=t, bg=ui.MARCA["crema"], fg=col, font=f, anchor="w").pack(anchor="w", pady=2)
        except Exception:
            pass
        carpeta = config.CARPETA
        self._boton("Carpeta de configuración", carpeta, "Abrir carpeta", lambda: self._abrir(carpeta))
        try:
            import arranque
            tiempos = arranque.ultimos(5)
        except Exception:
            tiempos = []
        if tiempos:
            ultimo = tiempos[-1][1]
            prom = arranque.tipico(5)
            texto = (f"Esta vez tardó {ultimo:.1f} s en abrir"
                     + (f" · lo normal: {prom:.1f} s" if len(tiempos) > 1 and prom else ""))
            self._boton("Velocidad de arranque", texto, "Ver detalle",
                        lambda: self._abrir(arranque.RUTA_LOG))
        log = os.path.join(carpeta, "error.log")
        if os.path.exists(log):
            self._boton("Registro de errores", "Si algo falla, el detalle queda aquí.", "Ver registro",
                        lambda: self._abrir(log))
        self._grupo("Restablecer")
        self._boton("Volver a los valores de fábrica", "No borra tu firma guardada ni tus archivos.",
                    "Restablecer…", self._restablecer)

    def _abrir(self, ruta):
        try:
            if sys.platform.startswith("win"):
                os.startfile(ruta)
            else:
                import subprocess
                subprocess.Popen(["xdg-open", ruta])
        except Exception as ex:
            messagebox.showerror(APP, str(ex), parent=self)

    def _restablecer(self):
        if not messagebox.askyesno(APP, "¿Regresar toda la configuración a los valores de fábrica?", parent=self):
            return
        tema_antes = self.cfg.get("tema", "auto")
        config.restablecer(self.cfg)
        self._guardar()
        if tema_antes != self.cfg.get("tema"):
            if messagebox.askyesno(APP, "Los colores cambian al reiniciar. ¿Reiniciar ahora?", parent=self):
                self.app.reiniciar()
                return
        self.ver("acerca")

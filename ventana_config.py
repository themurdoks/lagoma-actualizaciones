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

        marco = ui.Panel(self, bg=C["barra"], padx=0, pady=0, radio=26, llenar=True)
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
        tk.Label(cab, text="Configuración", bg=C["barra"], fg=C["texto"], font=F(19, "bold"),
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
        self.cv = tk.Canvas(der, bg=C["barra"], highlightthickness=0)
        sb = ttk.Scrollbar(der, orient="vertical", command=self.cv.yview)
        self.cv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.cv.pack(side="left", fill="both", expand=True)
        self.contenido = tk.Frame(self.cv, bg=C["barra"], padx=30, pady=20)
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
        tk.Label(self.contenido, text=texto, bg=C["barra"], fg=C["texto"], font=F(15, "bold"),
                 anchor="w").pack(fill="x")
        if desc:
            tk.Label(self.contenido, text=desc, bg=C["barra"], fg=C["texto2"], font=F(10), anchor="w",
                     justify="left").pack(fill="x", pady=(2, 0))
        tk.Frame(self.contenido, bg=C["barra"], height=10).pack()

    def _grupo(self, texto):
        tk.Label(self.contenido, text=texto.upper(), bg=C["barra"], fg=C["texto3"], font=F(9, "bold"),
                 anchor="w").pack(fill="x", pady=(14, 4))

    def _fila(self, etiqueta, ayuda=""):
        f = tk.Frame(self.contenido, bg=C["barra"], highlightthickness=1, highlightbackground=C["borde"],
                     padx=16, pady=10)
        f.pack(fill="x", pady=3)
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
        self._titulo("General", "Cómo se ve y cómo abre el programa.")
        self._grupo("Apariencia")
        tema = self.cfg.get("tema", "auto")
        nombre = "Como Windows (claro u oscuro)" if tema == "auto" else ui.TEMAS.get(tema, ("?",))[0]
        self._boton("Colores del programa", f"Tema actual: {nombre}", "Elegir colores…", self.app.apariencia)
        self._lista("tamano_texto", "Tamaño del texto", [("normal", "Normal"), ("grande", "Grande"),
                                                         ("muy_grande", "Muy grande")], defecto="normal",
                    ayuda="Letras más grandes en todo el programa. Se aplica al reiniciar.")
        self._si_no("fondo_cuadricula", "Fondo cuadriculado (estilo cuaderno)", "Se aplica al reiniciar.", False)
        self._boton("Aplicar cambios de apariencia", "Reinicia el programa para ver el nuevo tamaño de texto "
                    "o el fondo.", "Reiniciar ahora", self.app.reiniciar)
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
        self._si_no("mostrar_herramientas", "Mostrar el panel «Todas las herramientas»", "", True,
                    al_cambiar=lambda v: self._panel("her", v))
        self._grupo("Archivos recientes")
        self._boton("Borrar la lista de recientes", "Solo se quita de la lista; los archivos no se tocan.",
                    "Borrar lista", self._borrar_recientes)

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
        self._titulo("Rendimiento", "Cuánta memoria usa el programa. Valores pensados para equipos de 8 GB.")
        self._numero("mem_deshacer_mb", "Memoria para «Deshacer»", 50, 1000, 50, defecto=200, sufijo="MB",
                     ayuda="Más memoria permite deshacer más cambios en PDF grandes.")
        self._numero("cache_paginas_mb", "Páginas guardadas en memoria", 40, 600, 20, defecto=120, sufijo="MB",
                     ayuda="Hace más rápido regresar a páginas ya vistas.")

    def _sec_acerca(self):
        import instalador
        self._titulo(APP, f"Versión {instalador.VERSION} · Papelería La Goma")
        carpeta = config.CARPETA
        self._boton("Carpeta de configuración", carpeta, "Abrir carpeta", lambda: self._abrir(carpeta))
        try:
            import arranque
            tiempos = arranque.ultimos(5)
        except Exception:
            tiempos = []
        if tiempos:
            ultimo = tiempos[-1][1]
            prom = sum(t for _, t in tiempos) / len(tiempos)
            texto = (f"Esta vez tardó {ultimo:.1f} s en abrir"
                     + (f" · promedio de las últimas {len(tiempos)}: {prom:.1f} s" if len(tiempos) > 1 else ""))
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

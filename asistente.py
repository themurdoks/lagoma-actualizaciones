"""
Asistente «¿Qué quieres hacer?»: todas las tareas agrupadas, con letra grande y una guía en 2 pasos.
Usa el mismo catálogo (tareas.py) que Acciones rápidas, así todo se llama y se ve igual.
"""
import tkinter as tk
from tkinter import filedialog, ttk

import tareas as T
import ui_estilo as ui
from ui_estilo import C, F, icono, fuente_icono

EXT_TODO = T.T_TODO          # compatibilidad


def _colores(t):
    c = ui.CAT[t.color]
    return c if isinstance(c, tuple) else (c, C["suave"])


def tarjeta(padre, t, al_clic, grande=True, bg=None):
    """Tarjeta redondeada de una tarea (ícono en círculo, nombre y explicación)."""
    bg = bg or C["vidrio"]
    fuerte, suave = _colores(t)
    p = ui.Panel(padre, bg=bg, padx=18 if grande else 14, pady=12 if grande else 9, radio=ui.RADIO_MED, cursor="hand2")
    f = p.cuerpo
    d = 48 if grande else 40
    cv = tk.Canvas(f, width=d, height=d, bg=bg, highlightthickness=0)
    cv.pack(side="left")
    cv.create_oval(2, 2, d - 2, d - 2, fill=suave, outline="")
    cv.create_text(d // 2, d // 2, text=icono(t.icono), font=fuente_icono(17 if grande else 15), fill=fuerte)
    txt = tk.Frame(f, bg=bg)
    txt.pack(side="left", fill="x", expand=True, padx=(14, 0))
    tk.Label(txt, text=t.nombre, bg=bg, fg=C["texto"], font=F(13 if grande else 12, "bold"), anchor="w",
             width=1).pack(fill="x")
    tk.Label(txt, text=t.desc, bg=bg, fg=C["texto2"], font=F(11 if grande else 10), anchor="w", width=1).pack(
        fill="x")
    flecha = tk.Label(f, text="›", bg=bg, fg=C["texto3"], font=F(20, "bold"))
    flecha.pack(side="right")
    for w in p.partes():
        w.bind("<Button-1>", lambda e: al_clic(t))
        w.bind("<Enter>", lambda e: (p.resaltar(fuerte), flecha.configure(fg=fuerte)))
        w.bind("<Leave>", lambda e: (p.resaltar(None), flecha.configure(fg=C["texto3"])))
    return p


def catalogo(padre, al_clic, cfg, columnas=3, bg=None, grande=True):
    """Todas las tareas: «Lo más usado» arriba y luego por grupos. Devuelve el Frame."""
    bg = bg or padre.cget("bg")
    caja = tk.Frame(padre, bg=bg)

    def seccion(titulo, claves):
        tk.Label(caja, text=titulo.upper(), bg=bg, fg=C["texto2"], font=F(10, "bold"), anchor="w").pack(
            fill="x", pady=(14, 6))
        rej = tk.Frame(caja, bg=bg)
        rej.pack(fill="x")
        for c in range(columnas):
            rej.grid_columnconfigure(c, weight=1, uniform="c")
        for i, clave in enumerate(claves):
            tarjeta(rej, T.POR_CLAVE[clave], al_clic, grande).grid(
                row=i // columnas, column=i % columnas, sticky="nsew", padx=(0 if i % columnas == 0 else 10, 0),
                pady=(0, 10))

    seccion("★ Lo más usado", T.mas_usadas(cfg, columnas))
    for g, nombre in T.GRUPOS:
        seccion(nombre, [t.clave for t in T.TAREAS if t.grupo == g])
    return caja


class VentanaAsistente(tk.Toplevel):
    def __init__(self, app, tarea=None):
        super().__init__(app)
        self.app = app
        self.title("¿Qué quieres hacer?")
        self.configure(bg=C["app"])
        self.transient(app)
        ui.ventana_a_medida(self, 1040, 680, 800, 560)
        self.bind("<Escape>", lambda e: self.destroy())
        self.marco = tk.Frame(self, bg=C["app"])
        self.marco.pack(fill="both", expand=True)
        if tarea:
            self.paso2(T.POR_CLAVE[tarea])
        else:
            self.paso1()
        self.grab_set()
        self.focus_set()

    def _limpiar(self):
        for w in self.marco.winfo_children():
            w.destroy()

    # ------------------------------------------------------------------ paso 1: elegir tarea
    def paso1(self):
        self._limpiar()
        cab = tk.Frame(self.marco, bg=C["app"], padx=28, pady=18)
        cab.pack(fill="x")
        tk.Label(cab, text="¿Qué quieres hacer?", bg=C["app"], fg=C["texto"], font=ui.FT(22), anchor="w").pack(
            fill="x")
        tk.Label(cab, text="Paso 1 de 2 · Elige una opción. Te guío en lo demás.", bg=C["app"], fg=C["texto2"],
                 font=F(12), anchor="w").pack(fill="x")
        pie = tk.Frame(self.marco, bg=C["app"], padx=28, pady=12)
        pie.pack(fill="x", side="bottom")
        ui.BotonPrimario(pie, "Cerrar", self.destroy, secundario=True).pack(side="right")

        cv = tk.Canvas(self.marco, bg=C["app"], highlightthickness=0)
        sb = ttk.Scrollbar(self.marco, orient="vertical", command=cv.yview)
        cv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        cv.pack(fill="both", expand=True, padx=(28, 8))
        columnas = 3 if self.winfo_screenwidth() >= 1600 else 2
        caja = catalogo(cv, self.paso2, self.app.cfg, columnas)
        win = cv.create_window(0, 0, window=caja, anchor="nw")
        cv.bind("<Configure>", lambda e: cv.itemconfigure(win, width=e.width - 4))
        caja.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))

        def rueda(e):
            arriba = getattr(e, "delta", 0) > 0 or getattr(e, "num", 0) == 4
            cv.yview_scroll(-3 if arriba else 3, "units")
        self.bind("<MouseWheel>", rueda)
        self.bind("<Button-4>", rueda)
        self.bind("<Button-5>", rueda)

    # ------------------------------------------------------------------ paso 2: elegir archivo(s)
    def paso2(self, t):
        self._limpiar()
        m = tk.Frame(self.marco, bg=C["app"], padx=28, pady=18)
        m.pack(fill="both", expand=True)
        volver = tk.Label(m, text="‹  Volver", bg=C["app"], fg=C["azul"], font=F(12, "bold"), cursor="hand2",
                          anchor="w")
        volver.pack(fill="x")
        volver.bind("<Button-1>", lambda e: self.paso1())
        tk.Label(m, text=t.nombre, bg=C["app"], fg=C["texto"], font=ui.FT(22), anchor="w").pack(fill="x",
                                                                                                 pady=(8, 0))
        tk.Label(m, text="Paso 2 de 2 · Así funciona:", bg=C["app"], fg=C["texto2"], font=F(12), anchor="w").pack(
            fill="x", pady=(2, 14))
        tarjeta = ui.Panel(m, bg=C["barra"], radio=ui.RADIO_MED, padx=20, pady=14, sombra=True, borde=False)
        tarjeta.pack(fill="x")
        caja = tarjeta.cuerpo
        for n, p in enumerate(t.pasos, 1):
            fila = tk.Frame(caja, bg=C["barra"])
            fila.pack(fill="x", pady=6)
            num = tk.Canvas(fila, width=34, height=34, bg=C["barra"], highlightthickness=0)
            num.pack(side="left")
            num.create_oval(2, 2, 32, 32, fill=C["goma2"], outline="")
            num.create_text(17, 17, text=str(n), fill=C["goma"], font=F(13, "bold"))
            tk.Label(fila, text=p, bg=C["barra"], fg=C["texto"], font=F(13), anchor="w", justify="left",
                     wraplength=760).pack(side="left", padx=(14, 0), fill="x")
        accion = tk.Frame(m, bg=C["app"])
        accion.pack(fill="x", pady=(24, 0))
        doc_abierto = bool(self.app.doc) and t.tipos is T.T_PDF and not t.varios
        if doc_abierto:
            import os
            nombre = os.path.basename(self.app.ruta) if self.app.ruta else "el documento abierto"
            ui.BotonPrimario(accion, f"Usar «{nombre[:34]}»", lambda: self._con_abierto(t), tam=14, padx=26,
                             pady=14).pack(side="left")
            ui.BotonPrimario(accion, t.boton, lambda: self._elegir(t), secundario=True, tam=13, padx=22,
                             pady=13).pack(side="left", padx=12)
        else:
            ui.BotonPrimario(accion, t.boton, lambda: self._elegir(t), tam=14, padx=30, pady=14).pack(side="left")
            tk.Label(accion, text="Se abre la ventana para buscar en tu computadora\n(Escritorio, Descargas, "
                                  "Documentos o una memoria USB).", bg=C["app"], fg=C["texto2"], font=F(11),
                     justify="left").pack(side="left", padx=18)

    def _cerrar_y(self, accion):
        self.grab_release()
        self.destroy()
        self.app.after(50, accion)

    def _con_abierto(self, t):
        self._cerrar_y(lambda: self.app.ejecutar_tarea(t.clave))

    def _elegir(self, t):
        if t.varios:
            rutas = list(filedialog.askopenfilenames(parent=self, title="Elige los archivos", filetypes=t.tipos))
        else:
            r = filedialog.askopenfilename(parent=self, title="Elige el archivo", filetypes=t.tipos)
            rutas = [r] if r else []
        if rutas:
            self._cerrar_y(lambda: self.app.hacer_tarea(t.clave, rutas))


class VentanaPersonalizar(tk.Toplevel):
    """Elegir cuáles 8 tareas van en Acciones rápidas (o dejar que el programa elija las más usadas)."""

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("Personalizar acciones rápidas")
        self.configure(bg=C["barra"])
        self.transient(app)
        ui.ventana_a_medida(self, 760, 720, 640, 520)
        self.bind("<Escape>", lambda e: self.destroy())
        # pie primero: así los botones siempre se ven aunque la ventana sea chica
        pie = tk.Frame(self, bg=C["barra"], padx=24, pady=14)
        pie.pack(fill="x", side="bottom")
        tk.Frame(self, bg=C["borde"], height=1).pack(fill="x", side="bottom")
        elegidas = list(app.cfg.get("acciones_rapidas") or [])
        self.v_modo = tk.StringVar(value="mias" if elegidas else "auto")
        self.orden = elegidas or T.acciones_rapidas(app.cfg)

        m = tk.Frame(self, bg=C["barra"], padx=24, pady=18)
        m.pack(fill="both", expand=True)
        tk.Label(m, text="Acciones rápidas", bg=C["barra"], fg=C["texto"], font=ui.FT(18), anchor="w").pack(
            fill="x")
        tk.Label(m, text=f"Elige hasta {T.MAX_RAPIDAS}. Cada una tiene su tecla: "
                         + ", ".join(T.TECLAS) + ".", bg=C["barra"], fg=C["texto2"], font=F(11), anchor="w",
                 wraplength=640, justify="left").pack(fill="x", pady=(2, 10))
        ttk.Radiobutton(m, text="Automático: las que más uso", value="auto", variable=self.v_modo,
                        style="Grande.TRadiobutton", command=self._pintar).pack(anchor="w")
        ttk.Radiobutton(m, text="Elegirlas yo:", value="mias", variable=self.v_modo, style="Grande.TRadiobutton",
                        command=self._pintar).pack(anchor="w", pady=(2, 8))
        cuerpo = tk.Frame(m, bg=C["barra"])
        cuerpo.pack(fill="both", expand=True)
        botones = tk.Frame(cuerpo, bg=C["barra"])
        botones.pack(side="right", fill="y", padx=(10, 0))
        # lista con barra de desplazamiento (ya son muchas tareas)
        self.cv_lista = tk.Canvas(cuerpo, bg=C["barra"], highlightthickness=0)
        sb = ttk.Scrollbar(cuerpo, orient="vertical", command=self.cv_lista.yview)
        self.cv_lista.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.cv_lista.pack(side="left", fill="both", expand=True)
        self.lista = tk.Frame(self.cv_lista, bg=C["barra"])
        win = self.cv_lista.create_window(0, 0, window=self.lista, anchor="nw")
        self.lista.bind("<Configure>", lambda e: self.cv_lista.configure(scrollregion=self.cv_lista.bbox("all")))
        self.cv_lista.bind("<Configure>", lambda e: self.cv_lista.itemconfigure(win, width=e.width))

        def rueda(e):
            arriba = getattr(e, "delta", 0) > 0 or getattr(e, "num", 0) == 4
            self.cv_lista.yview_scroll(-2 if arriba else 2, "units")
        for sec in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.bind(sec, rueda)
        self.sel = None
        for txt, cmd in (("▲ Subir", lambda: self._mover(-1)), ("▼ Bajar", lambda: self._mover(1))):
            ttk.Button(botones, text=txt, command=cmd, width=10).pack(pady=3)
        ui.BotonPrimario(pie, "Guardar", self._guardar).pack(side="right")
        ui.BotonPrimario(pie, "Cancelar", self.destroy, secundario=True).pack(side="right", padx=8)
        self.lbl = tk.Label(pie, text="", bg=C["barra"], fg=C["texto2"], font=F(10))
        self.lbl.pack(side="left")
        self._pintar()
        self.grab_set()

    def _pintar(self):
        for w in self.lista.winfo_children():
            w.destroy()
        auto = self.v_modo.get() == "auto"
        if auto:
            self.orden = T.acciones_rapidas({})
        todas = self.orden + [t.clave for t in T.TAREAS if t.clave not in self.orden]
        self.vars = {}
        for clave in todas:
            t = T.POR_CLAVE[clave]
            fila = tk.Frame(self.lista, bg=C["goma2"] if clave == self.sel else C["barra"], padx=6, pady=3)
            fila.pack(fill="x")
            v = tk.BooleanVar(value=clave in self.orden)
            self.vars[clave] = v
            cb = ttk.Checkbutton(fila, variable=v, command=lambda c=clave: self._marcar(c))
            cb.pack(side="left")
            if auto:
                cb.state(["disabled"])
            pos = self.orden.index(clave) if clave in self.orden else None
            tk.Label(fila, text=T.TECLAS[pos] if pos is not None else "", width=4, bg=fila["bg"], fg=C["texto2"],
                     font=F(10, "bold")).pack(side="left")
            l = tk.Label(fila, text=f"{t.nombre} — {t.desc}", bg=fila["bg"], fg=C["texto"] if v.get() else C["texto2"],
                         font=F(11), anchor="w")
            l.pack(side="left", fill="x", expand=True)
            for w in (fila, l):
                w.bind("<Button-1>", lambda e, c=clave: self._seleccionar(c))
        self.lbl.config(text=f"{len(self.orden)} de {T.MAX_RAPIDAS}")

    def _seleccionar(self, clave):
        self.sel = clave
        self._pintar()

    def _marcar(self, clave):
        if self.vars[clave].get():
            if len(self.orden) >= T.MAX_RAPIDAS:
                self.vars[clave].set(False)
                self.lbl.config(text=f"Máximo {T.MAX_RAPIDAS}: quita una antes de agregar otra.")
                return
            self.orden.append(clave)
        elif clave in self.orden:
            self.orden.remove(clave)
        self.sel = clave
        self._pintar()

    def _mover(self, d):
        if self.v_modo.get() == "auto" or self.sel not in self.orden:
            return
        i = self.orden.index(self.sel)
        j = i + d
        if 0 <= j < len(self.orden):
            self.orden[i], self.orden[j] = self.orden[j], self.orden[i]
            self._pintar()

    def _guardar(self):
        self.app.cfg["acciones_rapidas"] = [] if self.v_modo.get() == "auto" else list(self.orden)
        self.app.guardar_config()
        self.destroy()
        self.app.reconstruir_inicio()
        self.app.aviso("✓ Acciones rápidas actualizadas.")

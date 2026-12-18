"""Ventana «Imprimir» con vista previa, folleto, varias páginas por hoja y dúplex."""
import os
import sys
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import pymupdf
import pdf_impresion as imp
import ui_estilo as ui
from ui_estilo import C, F

APP = "Lector PDF La Goma"
SIN_IMPRESORA = "(Guardar como PDF listo para imprimir)"


def forma_de(op):
    """Nombre corto del tipo de impresión, para el historial."""
    return {"normal": "Normal", "nup": f"{getattr(op, 'por_hoja', 2)} por hoja", "libro": "Libro 2 en 1",
            "folleto": "Folleto", "poster": "Póster"}.get(getattr(op, "modo", "normal"), "Normal")


class VentanaImprimir(tk.Toplevel):
    def __init__(self, padre, doc, pagina_actual, titulo, modo="normal", rango="todas", al_elegir=None):
        super().__init__(padre)
        self.al_elegir = al_elegir           # modo «plantilla»: solo elige opciones (imprimir varios archivos)
        self.configure(bg=C["barra"])
        self.padre, self.doc, self.titulo_doc = padre, doc, titulo
        self.title("Opciones para imprimir varios archivos" if al_elegir else "Imprimir")
        ui.ventana_a_medida(self, 1080, 700, 960, 640)
        self.transient(padre)
        self.trabajo = None
        self.vista = 0
        self._img = None
        self._pendiente = None
        self._devmode = None
        self._devmode_bn = None
        self._auto_cache = {}
        self.op = imp.Opciones()
        self.op.pagina_actual = pagina_actual
        self.directa = imp.hay_impresion_directa()

        self.cfg = getattr(padre, "cfg", None) or {}
        self._construir()
        self._construir_sencillo()
        self._domar_rueda(self)
        for sec in ("<Control-p>", "<Control-P>"):          # Ctrl+P otra vez = Imprimir
            self.bind(sec, lambda e: (self._imprimir(), "break")[1])
        self._valores_guardados()
        self._cargar_impresoras()
        self.v["rango"].set(rango)
        self.v["modo"].set(modo)
        self.after(150, self._actualizar)
        self._tinta = None
        if not al_elegir:
            self.after(60, self._revisar_tinta)
        self.bind("<Escape>", lambda e: self.destroy())
        self.bind("<Destroy>", lambda e: imp.limpiar_cache() if e.widget is self else None, add="+")
        self.grab_set()

    def _domar_rueda(self, w):
        """Que la rueda del mouse sobre una lista o un número NO cambie su valor sin querer (así no se
        cambia la impresora o las copias al recorrer las opciones): solo recorre."""
        for h in w.winfo_children():
            if h.winfo_class() in ("TCombobox", "TSpinbox"):
                for sec in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
                    h.bind(sec, self.bind_all_rueda)
            self._domar_rueda(h)

    # ------------------------------------------------------------ interfaz
    def _construir(self):
        # columna de opciones: solo se recorre si de verdad no cabe (Póster, pantallas chicas).
        # La rueda mueve lo que está bajo el mouse: aquí las opciones, en la vista previa las caras.
        self._cont_op = cont = tk.Frame(self, bg=C["barra"])
        cont.pack(side="left", fill="y")
        self.cv_op = tk.Canvas(cont, bg=C["barra"], highlightthickness=0, width=440, yscrollincrement=24)
        self._sb_op = ttk.Scrollbar(cont, orient="vertical", command=self.cv_op.yview)
        self.cv_op.configure(yscrollcommand=self._sb_op.set)
        self.cv_op.pack(side="left", fill="y", expand=True)
        izq = ttk.Frame(self.cv_op, padding=(16, 10, 12, 10))
        self.cv_op.create_window(0, 0, window=izq, anchor="nw")

        raiz_op = izq                         # (ojo: más abajo «izq» pasa a ser otra cosa)

        def ajustar(_=None):
            alto_cont = raiz_op.winfo_reqheight()
            alto_vis = self.cv_op.winfo_height()
            self.cv_op.configure(width=raiz_op.winfo_reqwidth())
            if alto_cont <= alto_vis + 1:        # cabe todo: nada que recorrer, siempre desde arriba
                self.cv_op.configure(scrollregion=(0, 0, raiz_op.winfo_reqwidth(), alto_vis))
                self.cv_op.yview_moveto(0)
                if self._sb_op.winfo_manager():
                    self._sb_op.pack_forget()
            else:
                self.cv_op.configure(scrollregion=(0, 0, raiz_op.winfo_reqwidth(), alto_cont))
                if not self._sb_op.winfo_manager():
                    self._sb_op.pack(side="right", fill="y", before=self.cv_op)
        izq.bind("<Configure>", ajustar)
        self.cv_op.bind("<Configure>", ajustar)
        self._ajustar_op = ajustar

        def rueda(e):
            arriba = getattr(e, "delta", 0) > 0 or getattr(e, "num", 0) == 4
            w = self.winfo_containing(e.x_root, e.y_root)
            if w is None:
                return
            if str(w).startswith(str(self.cv)):            # vista previa: hojear las caras
                self._mover_vista(-1 if arriba else 1)
            elif str(w).startswith(str(cont)) and self._sb_op.winfo_manager():
                self.cv_op.yview_scroll(-2 if arriba else 2, "units")
            return "break"
        self.bind_all_rueda = rueda
        for sec in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.bind(sec, rueda)
        ttk.Label(izq, text="Imprimir", font=ui.FT(15)).pack(anchor="w", pady=(0, 6))
        # selector «Sencillo / Todas las opciones»
        self.v_vista = tk.StringVar(value="sencillo" if self._cfg_inicial().get("imprimir_sencillo", True)
                                    else "completo")
        p_seg = ui.Panel(izq, bg=C["suave"], padx=2, pady=2, radio=ui.PILDORA, sombra=False, borde=False)
        p_seg.pack(anchor="w", pady=(0, 8))
        seg = p_seg.cuerpo
        for val, txt in (("sencillo", "Sencillo"), ("completo", "Todas las opciones")):
            ttk.Radiobutton(seg, text=txt, value=val, variable=self.v_vista, style="SegChico.TRadiobutton",
                            command=self._cambiar_vista).pack(side="left")
        self._raiz_op = izq
        self.f_tinta = tk.Frame(izq, bg=C["barra"])          # aviso de tinta (solo si hace falta)
        self.f_tinta.pack(fill="x")
        self.f_simple = ttk.Frame(izq)
        self.f_adv = ttk.Frame(izq)
        izq = self.f_adv                       # todo lo que sigue es la vista «Todas las opciones»
        tk.Frame(self, bg=C["borde"], width=1).pack(side="left", fill="y")
        der = tk.Frame(self, bg=C["app"], padx=16, pady=14)
        der.pack(side="left", fill="both", expand=True)

        V = lambda val: tk.StringVar(value=val)
        self.v = {
            "impresora": V(""), "rango": V("todas"), "rango_texto": V(""), "subconjunto": V("todas"),
            "copias": tk.IntVar(value=1), "intercalar": tk.BooleanVar(value=True), "inverso": tk.BooleanVar(),
            "modo": V("normal"), "por_hoja": V("2"), "orden_nup": V("horizontal"), "bordes": tk.BooleanVar(),
            "cuadernillo": V("Todo en un folleto"), "lectura_derecha": tk.BooleanVar(),
            "libro_portada": tk.BooleanVar(value=True), "lomo": tk.IntVar(value=6),
            "poster_preset": V("2 × 2"), "poster_cols": tk.IntVar(value=2), "poster_filas": tk.IntVar(value=2),
            "traslape": tk.IntVar(value=8), "marcas": tk.BooleanVar(value=True), "guia": tk.BooleanVar(value=True),
            "poster_por": V("medida"), "poster_ancho": V("60"), "poster_alto": V("90"),
            "poster_medida": V("60 × 90 cm"), "poster_recortar": tk.BooleanVar(value=True), "poster_hojas": V(""),
            "papel": V("Carta (21.6 × 27.9 cm)"), "orientacion": V("auto"), "escala": V("ajustar"),
            "escala_pct": tk.IntVar(value=100), "margen": tk.IntVar(value=5),
            "grises": tk.BooleanVar(), "anotaciones": tk.BooleanVar(value=True),
            "modo_color": V("Todo a color"), "rango_color": V(""), "rango_bn": V(""),
            "dos_imp": tk.BooleanVar(value=False), "impresora_bn": V(""), "numerar": tk.BooleanVar(value=False),
            "duplex": V("no"), "reversos_inv": tk.BooleanVar(), "calidad": V("Normal (300 ppp)"),
            "ahorro": tk.BooleanVar(value=False),
        }
        for var in self.v.values():
            var.trace_add("write", lambda *a: self._programar())

        # --- impresora
        f = ttk.LabelFrame(izq, text="Impresora", padding=6)
        f.pack(fill="x")
        fila = ttk.Frame(f)
        fila.pack(fill="x")
        self.cb_imp = ttk.Combobox(fila, textvariable=self.v["impresora"], state="readonly", width=38)
        self.cb_imp.pack(side="left", fill="x", expand=True)
        self.btn_prop = ttk.Button(fila, text="Propiedades…", command=self._propiedades)
        self.btn_prop.pack(side="left", padx=(4, 0))
        fila = ttk.Frame(f)
        fila.pack(fill="x", pady=(6, 0))
        self.chk_dos = ttk.Checkbutton(fila, text="Otra impresora para las hojas en blanco y negro",
                                       variable=self.v["dos_imp"], command=self._mostrar_dos)
        self.chk_dos.pack(side="left")
        ui.Info(fila, "Las hojas a color salen por la impresora de arriba y las de blanco y negro por la "
                      "segunda. En «Color» eliges cuáles son (por rangos o automático). Al terminar te muestro "
                      "una guía para juntarlas en orden.").pack(side="left", padx=6)
        self._ancla_bn = fila
        self.lbl_err_imp = ttk.Label(f, text="", foreground=C["bad"], font=F(9), wraplength=440, justify="left")
        self.f_bn = ttk.Frame(f)
        fila = ttk.Frame(self.f_bn)
        fila.pack(fill="x", pady=(4, 0))
        tk.Label(fila, text="  ", bg=C["texto"]).pack(side="left")
        ttk.Label(fila, text=" B/N:").pack(side="left")
        self.cb_imp_bn = ttk.Combobox(fila, textvariable=self.v["impresora_bn"], state="readonly", width=31)
        self.cb_imp_bn.pack(side="left", padx=4, fill="x", expand=True)
        self.cb_imp_bn.bind("<<ComboboxSelected>>", lambda e: setattr(self, "_devmode_bn", None))
        ttk.Button(fila, text="Propiedades…", command=lambda: self._propiedades(bn=True)).pack(side="left")

        # --- páginas, copias, color y doble cara
        f = ttk.LabelFrame(izq, text="Páginas", padding=6)
        f.pack(fill="x", pady=(6, 0))
        fila = ttk.Frame(f)
        fila.pack(fill="x")
        ttk.Radiobutton(fila, text="Todas", value="todas", variable=self.v["rango"]).pack(side="left")
        ttk.Radiobutton(fila, text=f"Actual ({self.op.pagina_actual + 1})", value="actual",
                        variable=self.v["rango"]).pack(side="left", padx=6)
        ttk.Radiobutton(fila, text="Rango:", value="personalizado", variable=self.v["rango"]).pack(side="left")
        e = ttk.Entry(fila, textvariable=self.v["rango_texto"], width=16)
        e.pack(side="left")
        e.bind("<FocusIn>", lambda ev: self.v["rango"].set("personalizado"))
        self.info_rango = ui.Info(fila, "Ejemplos: 4-20, 40-60  ·  1, 3, 5  ·  10-  (de la 10 al final)")
        self.info_rango.pack(side="left", padx=6)
        self.lbl_rango_ej = ttk.Label(f, text="", foreground=C["texto2"], font=F(9))   # solo con «Por rangos»
        self.f_rango_normal = fila
        # copias + qué páginas, en un renglón
        fila = ttk.Frame(f)
        fila.pack(fill="x", pady=(6, 0))
        ttk.Label(fila, text="Copias:").pack(side="left")
        ttk.Spinbox(fila, from_=1, to=999, textvariable=self.v["copias"], width=4).pack(side="left", padx=4)
        chk = ttk.Checkbutton(fila, text="Intercalar", variable=self.v["intercalar"])
        chk.pack(side="left", padx=(2, 0))
        ui.Tooltip(chk, "Juegos completos: 1,2,3 · 1,2,3 (si no: 1,1 · 2,2 · 3,3)")
        self.f_subconj = ttk.Frame(fila)
        self.f_subconj.pack(side="left", padx=(14, 0))
        ttk.Label(self.f_subconj, text="Imprimir:").pack(side="left")
        ttk.Combobox(self.f_subconj, textvariable=self.v["subconjunto"], values=["todas", "impares", "pares"],
                     state="readonly", width=7).pack(side="left", padx=4)
        self.chk_inverso = ttk.Checkbutton(self.f_subconj, text="Al revés", variable=self.v["inverso"])
        self.chk_inverso.pack(side="left")
        ui.Tooltip(self.chk_inverso, "Orden inverso: empieza por la última página")
        # color
        self.f_color = fila = ttk.Frame(f)
        fila.pack(fill="x", pady=(6, 0))
        ttk.Label(fila, text="Color:").pack(side="left")
        cbc = ttk.Combobox(fila, textvariable=self.v["modo_color"], state="readonly", width=34,
                           values=["Todo a color", "Todo en blanco y negro", "Por rangos (color y B/N)",
                                   "Automático (detectar páginas a color)"])
        cbc.pack(side="left", padx=4)
        self.f_rcolor = ttk.Frame(f)
        r1 = ttk.Frame(self.f_rcolor)
        r1.pack(fill="x", pady=(4, 0))
        tk.Label(r1, text="  ", bg=C["goma"]).pack(side="left")
        ttk.Label(r1, text=" A color:", width=15).pack(side="left")
        ttk.Entry(r1, textvariable=self.v["rango_color"], width=20).pack(side="left")
        ui.Info(r1, "Ej.: a color 1-6 y en B/N 7-12, 40-60. Se imprimen solo esas páginas, en orden; puedes "
                    "dejar uno vacío (todo B/N: escribe solo en Blanco y negro). Cada tramo se manda con el "
                    "modo de color correcto de la impresora. Aquí no se usa el rango de arriba.").pack(
            side="left", padx=6)
        r2 = ttk.Frame(self.f_rcolor)
        r2.pack(fill="x", pady=(4, 0))
        tk.Label(r2, text="  ", bg=C["texto"]).pack(side="left")
        ttk.Label(r2, text=" Blanco y negro:", width=15).pack(side="left")
        ttk.Entry(r2, textvariable=self.v["rango_bn"], width=20).pack(side="left")
        self.v["modo_color"].trace_add("write", lambda *a: self._mostrar_color())
        # doble cara
        self.f_duplex = fila = ttk.Frame(f)
        fila.pack(fill="x", pady=(6, 0))
        ttk.Label(fila, text="Doble cara:").pack(side="left")
        self.cb_duplex = ttk.Combobox(fila, state="readonly", width=34, values=[
            "Una sola cara", "Automática – voltear por borde largo",
            "Automática – voltear por borde corto", "Manual (te aviso cuándo voltear)"])
        self.cb_duplex.current(0)
        self.cb_duplex.pack(side="left", padx=4)
        self.cb_duplex.bind("<<ComboboxSelected>>", lambda e: self._set_duplex())
        self.chk_rev = ttk.Checkbutton(f, text="Imprimir los reversos en orden inverso",
                                       variable=self.v["reversos_inv"])
        ui.Tooltip(self.chk_rev, "Actívalo si tu impresora saca las hojas boca arriba y al voltear el bloque "
                                 "quedan al revés.")
        self.v["duplex"].trace_add("write", lambda *a: self._ajustar_por_modo())

        # --- diseño: los cinco modos en un solo renglón de píldoras
        f = ttk.LabelFrame(izq, text="Diseño", padding=6)
        f.pack(fill="x", pady=(6, 0))
        p_dis = ui.Panel(f, bg=C["suave"], padx=2, pady=2, radio=ui.PILDORA, sombra=False, borde=False)
        p_dis.pack(anchor="w")
        for val, txt, tip in (("normal", "Normal", "Una página por hoja"),
                              ("nup", "Varias por hoja", "2, 4, 6, 9 o 16 páginas en cada hoja"),
                              ("libro", "Libro", "Dos páginas seguidas en cada hoja horizontal, como un libro "
                                                 "abierto (1-2, 3-4…). A doble cara usa «borde corto»."),
                              ("folleto", "Folleto", "Hoja horizontal a doble cara: al doblar a la mitad y "
                                                     "grapar al centro, las páginas quedan en orden."),
                              ("poster", "Póster", "Amplía una página en varias hojas para pegarlas")):
            rb = ttk.Radiobutton(p_dis.cuerpo, text=txt, value=val, variable=self.v["modo"],
                                 style="SegChico.TRadiobutton")
            rb.pack(side="left")
            ui.Tooltip(rb, tip)

        # opciones que comparten libro y folleto (antes estaban repetidas en los dos)
        self.f_lectura = ttk.Frame(f)
        ttk.Checkbutton(self.f_lectura, text="Se lee de derecha a izquierda (abre por la derecha)",
                        variable=self.v["lectura_derecha"]).pack(anchor="w")

        # --- libro
        self.f_libro = ttk.Frame(f)
        fila = ttk.Frame(self.f_libro)
        fila.pack(fill="x")
        ttk.Checkbutton(fila, text="Portada sola", variable=self.v["libro_portada"]).pack(side="left")
        ui.Info(fila, "La página 1 va sola a la derecha, como la portada de un libro.").pack(side="left", padx=6)
        ttk.Label(fila, text="  Lomo (mm):").pack(side="left", padx=(8, 0))
        sp = ttk.Spinbox(fila, from_=0, to=30, textvariable=self.v["lomo"], width=4)
        sp.pack(side="left", padx=4)
        ui.Tooltip(sp, "Espacio en blanco al centro, para engargolar o grapar")
        ttk.Checkbutton(fila, text="Líneas divisorias", variable=self.v["bordes"]).pack(side="left", padx=8)

        # --- póster
        self.f_poster = ttk.Frame(f)
        fila = ttk.Frame(self.f_poster)
        fila.pack(fill="x")
        ttk.Label(fila, text="Tamaño por:").pack(side="left")
        ttk.Radiobutton(fila, text="Medida en cm", value="medida", variable=self.v["poster_por"]).pack(
            side="left", padx=(6, 0))
        ttk.Radiobutton(fila, text="Número de hojas", value="hojas", variable=self.v["poster_por"]).pack(
            side="left", padx=(10, 0))
        ui.Info(fila, "Amplía la página en varias hojas. Elige «Actual» o un rango en Páginas para hacer póster "
                      "solo de esa hoja.").pack(side="left", padx=6)
        # por medida (cm): la página cabe dentro sin deformarse; se calculan hojas y orientación
        self.f_poster_cm = ttk.Frame(self.f_poster)
        medidas = ["60 × 90 cm", "50 × 70 cm", "70 × 100 cm", "90 × 120 cm", "A2 (42 × 59.4 cm)",
                   "A1 (59.4 × 84.1 cm)", "A0 (84.1 × 118.9 cm)", "Otra…"]
        cbm = ttk.Combobox(self.f_poster_cm, textvariable=self.v["poster_medida"], values=medidas,
                           state="readonly", width=17)
        cbm.pack(side="left")
        cbm.bind("<<ComboboxSelected>>", lambda e: self._medida_poster())
        ttk.Spinbox(self.f_poster_cm, from_=10, to=500, increment=5, textvariable=self.v["poster_ancho"],
                    width=5).pack(side="left", padx=(8, 2))
        ttk.Label(self.f_poster_cm, text="×").pack(side="left")
        ttk.Spinbox(self.f_poster_cm, from_=10, to=500, increment=5, textvariable=self.v["poster_alto"],
                    width=5).pack(side="left", padx=2)
        ttk.Label(self.f_poster_cm, text="cm (ancho × alto)").pack(side="left")
        # por número de hojas
        self.f_poster_hojas = ttk.Frame(self.f_poster)
        fila = self.f_poster_hojas
        presets = [f"{n} × {n}" for n in range(2, 13)] + ["Personalizado"]
        cb = ttk.Combobox(fila, textvariable=self.v["poster_preset"], values=presets, state="readonly", width=13)
        cb.pack(side="left")
        cb.bind("<<ComboboxSelected>>", lambda e: self._preset_poster())
        ttk.Spinbox(fila, from_=1, to=imp.MAX_HOJAS_LADO, textvariable=self.v["poster_cols"], width=3,
                    command=self._poster_manual).pack(side="left", padx=(8, 2))
        ttk.Label(fila, text="×").pack(side="left")
        ttk.Spinbox(fila, from_=1, to=imp.MAX_HOJAS_LADO, textvariable=self.v["poster_filas"], width=3,
                    command=self._poster_manual).pack(side="left", padx=2)
        ttk.Label(fila, text="hojas (ancho × alto)").pack(side="left")
        self.f_poster_resto = ttk.Frame(self.f_poster)
        self.f_poster_resto.pack(fill="x")
        fila = ttk.Frame(self.f_poster_resto)
        fila.pack(fill="x", pady=(4, 0))
        ttk.Checkbutton(fila, text="Quitar margen blanco", variable=self.v["poster_recortar"]).pack(side="left")
        ui.Info(fila, "Antes de repartir la página en hojas se recorta el blanco de alrededor, para que el dibujo "
                      "llene el póster.").pack(side="left", padx=6)
        fila = ttk.Frame(self.f_poster_resto)
        fila.pack(fill="x", pady=(4, 0))
        ttk.Label(fila, text="Traslape (mm):").pack(side="left")
        sp = ttk.Spinbox(fila, from_=0, to=30, textvariable=self.v["traslape"], width=4)
        sp.pack(side="left", padx=4)
        ui.Tooltip(sp, "Franja que se repite en la orilla de cada hoja, para encimar y pegar")
        ttk.Checkbutton(fila, text="Marcas de corte", variable=self.v["marcas"]).pack(side="left", padx=(8, 0))
        chk = ttk.Checkbutton(fila, text="Hoja guía", variable=self.v["guia"])
        chk.pack(side="left", padx=(8, 0))
        ui.Tooltip(chk, "Una hoja extra que muestra dónde va cada hoja: A1, A2, B1…")
        self.lbl_poster = ttk.Label(self.f_poster_resto, foreground=C["goma"], font=F(10, "bold"),
                                    wraplength=440, justify="left")
        self.lbl_poster.pack(anchor="w", pady=(6, 0))
        self.lbl_nitidez = tk.Label(self.f_poster_resto, text="", font=F(9, "bold"), anchor="w", justify="left",
                                    wraplength=440, bg=C["barra"], fg=C["ok"])
        self.lbl_nitidez.pack(anchor="w", fill="x", pady=(2, 0))
        # reimprimir solo algunas hojas: se tocan en la cuadrícula (o se escriben)
        fila = ttk.Frame(self.f_poster_resto)
        fila.pack(fill="x", pady=(6, 0))
        self.cv_hojas = tk.Canvas(fila, width=150, height=100, bg=C["barra"], highlightthickness=0, cursor="hand2")
        self.cv_hojas.pack(side="left")
        self.cv_hojas.bind("<Button-1>", self._clic_hoja_poster)
        lado = ttk.Frame(fila)
        lado.pack(side="left", fill="x", expand=True, padx=(10, 0))
        ttk.Label(lado, text="¿Salió mal una hoja?", font=F(9, "bold")).pack(anchor="w")
        ttk.Label(lado, foreground=C["texto2"], wraplength=250, justify="left", font=F(9),
                  text="Tócala en el dibujo y se imprime solo esa.").pack(anchor="w")
        fila2 = ttk.Frame(lado)
        fila2.pack(anchor="w", pady=(4, 0))
        ttk.Entry(fila2, textvariable=self.v["poster_hojas"], width=12).pack(side="left")
        self.lnk_todas = tk.Label(fila2, text="Todas", fg=C["azul"], bg=C["barra"], font=F(9, "bold"),
                                  cursor="hand2")
        self.lnk_todas.bind("<Button-1>", lambda e: self.v["poster_hojas"].set(""))
        ui.Tooltip(self.lnk_todas, "Volver a imprimir el póster completo")
        self.v["poster_hojas"].trace_add("write", lambda *a: self._mostrar_lnk_todas())
        if self.cfg.get("poster_por") in ("medida", "hojas"):          # como lo usaste la última vez
            self.v["poster_por"].set(self.cfg["poster_por"])
        if self.cfg.get("poster_medida"):
            self.v["poster_medida"].set(self.cfg["poster_medida"][0])
            self.v["poster_ancho"].set(self.cfg["poster_medida"][1])
            self.v["poster_alto"].set(self.cfg["poster_medida"][2])
        self.v["poster_por"].trace_add("write", lambda *a: self._mostrar_por_poster())
        self._mostrar_por_poster()

        self.f_nup = ttk.Frame(f)
        ttk.Label(self.f_nup, text="Páginas por hoja:").pack(side="left")
        ttk.Combobox(self.f_nup, textvariable=self.v["por_hoja"], values=["2", "4", "6", "9", "16"],
                     state="readonly", width=4).pack(side="left", padx=4)
        cb = ttk.Combobox(self.f_nup, textvariable=self.v["orden_nup"], values=["horizontal", "vertical"],
                          state="readonly", width=10)
        cb.pack(side="left", padx=4)
        ui.Tooltip(cb, "Orden: horizontal = por renglones (Z) · vertical = por columnas (N)")
        ttk.Checkbutton(self.f_nup, text="Líneas divisorias", variable=self.v["bordes"]).pack(side="left", padx=4)

        self.f_fol = ttk.Frame(f)
        fila = ttk.Frame(self.f_fol)
        fila.pack(fill="x")
        ttk.Label(fila, text="Cuadernillos:").pack(side="left")
        ttk.Combobox(fila, textvariable=self.v["cuadernillo"], state="readonly", width=20,
                     values=["Todo en un folleto", "4 hojas (16 págs.)", "5 hojas (20 págs.)",
                             "6 hojas (24 págs.)", "8 hojas (32 págs.)", "10 hojas (40 págs.)"]).pack(side="left", padx=4)
        ui.Info(fila, "Para documentos largos: varios folletos chicos que se juntan al final (un solo folleto "
                      "muy grueso no dobla bien).").pack(side="left", padx=4)

        # --- papel, calidad y más: se usa poco, va plegado con un resumen
        self.f_mas = ttk.LabelFrame(izq, text="Papel, calidad y más", padding=6)
        self.f_mas.pack(fill="x", pady=(6, 0))
        cab = tk.Frame(self.f_mas, bg=C["barra"], cursor="hand2")
        cab.pack(fill="x")
        self.lbl_mas_flecha = tk.Label(cab, text="▸", bg=C["barra"], fg=C["goma"], font=F(11, "bold"))
        self.lbl_mas_flecha.pack(side="left")
        self.lbl_mas = tk.Label(cab, text="", bg=C["barra"], fg=C["texto2"], font=F(9), anchor="w")
        self.lbl_mas.pack(side="left", fill="x", expand=True, padx=(4, 0))
        self.lbl_mas_acc = tk.Label(cab, text="Cambiar", bg=C["barra"], fg=C["azul"], font=F(9, "bold"))
        self.lbl_mas_acc.pack(side="right")
        for w in (cab, self.lbl_mas_flecha, self.lbl_mas, self.lbl_mas_acc):
            w.bind("<Button-1>", lambda e: self._plegar_mas())
        self.f_mas_cuerpo = ttk.Frame(self.f_mas)
        c = self.f_mas_cuerpo
        fila = ttk.Frame(c)
        fila.pack(fill="x", pady=(6, 0))
        ttk.Label(fila, text="Papel:").pack(side="left")
        ttk.Combobox(fila, textvariable=self.v["papel"], values=list(imp.PAPELES), state="readonly",
                     width=32).pack(side="left", padx=4)
        fila = ttk.Frame(c)
        fila.pack(fill="x", pady=(4, 0))
        ttk.Label(fila, text="Orientación:").pack(side="left")
        self.cb_orient = ttk.Combobox(fila, textvariable=self.v["orientacion"],
                                      values=["auto", "vertical", "horizontal"], state="readonly", width=10)
        self.cb_orient.pack(side="left", padx=4)
        self.lbl_orient_fija = ttk.Label(fila, text="", foreground=C["texto2"], font=F(9))
        ttk.Label(fila, text="Margen (mm):").pack(side="left", padx=(8, 0))
        ttk.Spinbox(fila, from_=0, to=30, textvariable=self.v["margen"], width=4).pack(side="left", padx=4)
        fila = ttk.Frame(c)
        fila.pack(fill="x", pady=(4, 0))
        ttk.Label(fila, text="Escala:").pack(side="left")
        ttk.Radiobutton(fila, text="Ajustar a la hoja", value="ajustar", variable=self.v["escala"]).pack(
            side="left", padx=(4, 0))
        ttk.Radiobutton(fila, text="Tamaño real", value="real", variable=self.v["escala"]).pack(side="left", padx=6)
        ttk.Radiobutton(fila, text="%", value="personalizada", variable=self.v["escala"]).pack(side="left")
        ttk.Spinbox(fila, from_=10, to=400, increment=5, textvariable=self.v["escala_pct"], width=5).pack(side="left")
        fila = ttk.Frame(c)
        fila.pack(fill="x", pady=(4, 0))
        ttk.Label(fila, text="Calidad:").pack(side="left")
        ttk.Combobox(fila, textvariable=self.v["calidad"], state="readonly", width=18,
                     values=["Borrador (150 ppp)", "Normal (300 ppp)", "Alta (600 ppp)"]).pack(side="left", padx=4)
        ttk.Checkbutton(c, text="Incluir anotaciones y formularios (resaltados, firmas, campos llenados)",
                        variable=self.v["anotaciones"]).pack(anchor="w", pady=(4, 0))
        ttk.Checkbutton(c, text="Numerar hojas en la esquina (para juntarlas en orden)",
                        variable=self.v["numerar"]).pack(anchor="w", pady=(3, 0))
        if self._cfg_inicial().get("imprimir_mas_abierto"):
            self._plegar_mas(guardar=False)

        # --- vista previa
        cab = tk.Frame(der, bg=C["app"])
        cab.pack(fill="x")
        tk.Label(cab, text="Vista previa", bg=C["app"], fg=C["texto"], font=F(12, "bold")).pack(side="left")
        ttk.Button(cab, text="▶", width=3, style="App.TButton", command=lambda: self._mover_vista(1)).pack(
            side="right")
        self.lbl_vista = tk.Label(cab, text="", width=34, anchor="center", bg=C["app"], fg=C["texto2"],
                                  font=F(9))
        self.lbl_vista.pack(side="right")
        ttk.Button(cab, text="◀", width=3, style="App.TButton", command=lambda: self._mover_vista(-1)).pack(
            side="right")
        marco = ui.Panel(der, bg=C["lienzo"], padx=0, pady=0, radio=ui.RADIO_GR, llenar=True)    # vista previa redondeada
        marco.pack(fill="both", expand=True, pady=8)
        self.cv = tk.Canvas(marco.cuerpo, bg=C["lienzo"], highlightthickness=0)
        self.cv.pack(fill="both", expand=True)
        self.cv.bind("<Configure>", lambda e: self._dibujar_vista())
        self.lbl_resumen = tk.Label(der, text="", font=F(11, "bold"), bg=C["app"], fg=C["texto"])
        self.lbl_resumen.pack(anchor="w")

        pie = tk.Frame(der, bg=C["app"])
        pie.pack(fill="x", pady=(8, 0))
        ttk.Button(pie, text="Cancelar", style="App.TButton", command=self.destroy).pack(side="right")
        self.btn_imprimir = ttk.Button(pie, text="Usar estas opciones" if self.al_elegir else "Imprimir",
                                       style="App.Accent.TButton", command=self._imprimir)
        self.btn_imprimir.pack(side="right", padx=6)
        if not self.al_elegir:
            ttk.Button(pie, text="Guardar como PDF…", style="App.TButton", command=self._guardar_pdf).pack(
                side="right")
            b_guia = ttk.Button(pie, text="Guía", style="App.TButton", command=self.ver_guia)
            b_guia.pack(side="right", padx=(0, 6))
            ui.Tooltip(b_guia, "Guía para juntar las hojas en orden")
        self.lbl_prog = tk.Label(pie, text="", bg=C["app"], fg=C["texto2"])
        self.lbl_prog.pack(side="left")

        self.v["modo"].trace_add("write", lambda *a: self._mostrar_opciones_modo())
        self._mostrar_opciones_modo()

    def _cfg_inicial(self):
        return getattr(self.master, "cfg", None) or {}

    # ------------------------------------------------------------------ vista sencilla
    def _construir_sencillo(self):
        """Lo esencial, con letras grandes y preguntas claras. Usa las mismas variables que la vista
        completa, así que todo lo que se elige aquí aparece igual allá."""
        f = self.f_simple
        v = self.v

        def pregunta(texto):
            ttk.Label(f, text=texto, font=F(12, "bold")).pack(anchor="w", pady=(14, 6))

        pregunta("¿En qué impresora?")
        fila = ttk.Frame(f)
        fila.pack(fill="x")
        self.cb_imp_s = ttk.Combobox(fila, textvariable=v["impresora"], state="readonly", width=28, font=F(11))
        self.cb_imp_s.pack(side="left", fill="x", expand=True)
        self.cb_imp_s.bind("<<ComboboxSelected>>", lambda e: (setattr(self, "_devmode", None),
                                                              self._revisar_solo_bn()))
        ttk.Button(fila, text="Propiedades…", command=self._propiedades).pack(side="left", padx=(6, 0))
        self.lbl_err_s = ttk.Label(f, text="", foreground=C["bad"], font=F(10), wraplength=430, justify="left")

        pregunta("¿Qué páginas?")
        ttk.Radiobutton(f, text="Todas", value="todas", variable=v["rango"], style="Grande.TRadiobutton").pack(
            anchor="w", pady=2)
        ttk.Radiobutton(f, text=f"Solo la que estoy viendo (página {self.op.pagina_actual + 1})", value="actual",
                        variable=v["rango"], style="Grande.TRadiobutton").pack(anchor="w", pady=2)
        fila = ttk.Frame(f)
        fila.pack(anchor="w", pady=2)
        ttk.Radiobutton(fila, text="Algunas:", value="personalizado", variable=v["rango"],
                        style="Grande.TRadiobutton").pack(side="left")
        e = ttk.Entry(fila, textvariable=v["rango_texto"], width=16, font=F(11))
        e.pack(side="left", padx=(6, 0))
        e.bind("<FocusIn>", lambda ev: v["rango"].set("personalizado"))
        ttk.Label(f, text="Por ejemplo: 1-5, 8, 10-12", foreground=C["texto2"], font=F(10)).pack(anchor="w",
                                                                                              padx=(28, 0))

        pregunta("¿Cuántas copias?")
        fila = ttk.Frame(f)
        fila.pack(anchor="w")

        def sumar(n):
            try:
                v["copias"].set(max(1, min(999, int(v["copias"].get()) + n)))
            except (tk.TclError, ValueError):
                v["copias"].set(1)
        ttk.Button(fila, text="−", width=3, command=lambda: sumar(-1)).pack(side="left")
        ttk.Entry(fila, textvariable=v["copias"], width=5, font=F(13, "bold"), justify="center").pack(
            side="left", padx=6, ipady=2)
        ttk.Button(fila, text="+", width=3, command=lambda: sumar(1)).pack(side="left")

        pregunta("¿A color o en blanco y negro?")
        fila = ttk.Frame(f)
        fila.pack(anchor="w")
        for val, txt in (("Todo a color", "A color"), ("Todo en blanco y negro", "Blanco y negro"),
                         ("Automático (detectar páginas a color)", "Automático")):
            ttk.Radiobutton(fila, text=txt, value=val, variable=v["modo_color"],
                            style="Grande.TRadiobutton").pack(side="left", padx=(0, 18))
        ttk.Label(f, text="Automático: cada página sale a color solo si tiene color.", foreground=C["texto2"],
                  font=F(10)).pack(anchor="w")

        pregunta("¿Por un lado o por los dos?")
        for val, txt in (("no", "Por un solo lado"), ("largo", "Por los dos lados (la impresora voltea la hoja)"),
                         ("manual", "Por los dos lados, volteando las hojas a mano")):
            ttk.Radiobutton(f, text=txt, value=val, variable=v["duplex"], style="Grande.TRadiobutton").pack(
                anchor="w", pady=2)

        pregunta("¿Hoja vertical u horizontal?")
        fila = ttk.Frame(f)
        fila.pack(anchor="w")
        self._botones_orient = {}
        for val, txt in (("auto", "Automático"), ("vertical", "Vertical"), ("horizontal", "Horizontal")):
            self._botones_orient[val] = self._boton_orientacion(fila, val, txt)
        ttk.Label(f, text="Automático: cada página en la posición en que viene.", foreground=C["texto2"],
                  font=F(10)).pack(anchor="w", pady=(4, 0))
        v["orientacion"].trace_add("write", lambda *a: self._pintar_orientacion())
        self._pintar_orientacion()

        pregunta("Tamaño de papel")
        ttk.Combobox(f, textvariable=v["papel"], values=list(imp.PAPELES), state="readonly", width=34,
                     font=F(11)).pack(anchor="w")

        ayuda = ttk.Label(f, text="¿Folleto, póster, varias páginas por hoja o dos impresoras? "
                                  "Usa «Todas las opciones».", foreground=C["azul"], font=F(10, "bold"),
                          cursor="hand2", wraplength=430, justify="left")
        ayuda.pack(anchor="w", pady=(18, 0))
        ayuda.bind("<Button-1>", lambda e: (self.v_vista.set("completo"), self._cambiar_vista()))

        def sincronizar_duplex(*_):
            orden = ["no", "largo", "corto", "manual"]
            val = v["duplex"].get()
            if val in orden and self.cb_duplex.current() != orden.index(val):
                self.cb_duplex.current(orden.index(val))
        v["duplex"].trace_add("write", sincronizar_duplex)
        self._cambiar_vista(guardar=False)

    # ------------------------------------------------------------------ aviso de tinta
    def _revisar_tinta(self):
        try:
            self._tinta = imp.analizar_tinta(self.doc)
        except Exception:
            self._tinta = None
        if not self._tinta or max(t for t, _o, _a in self._tinta) < imp.MUCHA_TINTA:
            return
        f = self.f_tinta
        self.card_tinta = c = tk.Frame(f, bg="#FFF3D6", highlightthickness=2, highlightbackground="#F0C36A",
                                       padx=14, pady=10)
        c.pack(fill="x", pady=(2, 8))
        self.lt_tit = tk.Label(c, bg=c["bg"], fg=C["texto"], font=F(11, "bold"), anchor="w")
        self.lt_tit.pack(fill="x")
        self.lt_txt = tk.Label(c, bg=c["bg"], fg=C["texto2"], font=F(9), anchor="w", justify="left",
                               wraplength=380)
        self.lt_txt.pack(fill="x", pady=(2, 6))
        fila = tk.Frame(c, bg=c["bg"])
        fila.pack(fill="x")
        self.cv_tinta = tk.Canvas(fila, height=12, width=300, bg=c["bg"], highlightthickness=0)
        self.cv_tinta.pack(side="left", fill="x", expand=True)
        self.lt_pct = tk.Label(fila, bg=c["bg"], fg=C["texto"], font=F(11, "bold"), width=5, anchor="e")
        self.lt_pct.pack(side="left")
        self.lt_eq = tk.Label(c, bg=c["bg"], fg=C["texto2"], font=F(9), anchor="w")
        self.lt_eq.pack(fill="x", pady=(4, 8))
        fila = tk.Frame(c, bg=c["bg"])
        fila.pack(fill="x")
        self.b_ahorro = None
        if any(o for _t, o, _a in self._tinta):
            self.b_ahorro = tk.Label(fila, font=F(10, "bold"), padx=12, pady=6, cursor="hand2")
            self.b_ahorro.pack(side="left")
            self.b_ahorro.bind("<Button-1>", lambda e: self.v["ahorro"].set(not self.v["ahorro"].get()))
            ui.Tooltip(self.b_ahorro, "Las hojas de fondo oscuro salen con fondo blanco y letras oscuras.\n"
                                      "Los colores vivos (rojo, amarillo…) se quedan igual.\n"
                                      "Mira la vista previa antes de imprimir: las fotos pueden verse raras.")
        b_bn = tk.Label(fila, text="En blanco y negro", bg=C["barra"], fg=C["texto"], font=F(10, "bold"), padx=12,
                        pady=6, cursor="hand2", highlightthickness=1, highlightbackground=C["borde"])
        b_bn.pack(side="left", padx=(8, 0))
        b_bn.bind("<Button-1>", lambda e: self.v["modo_color"].set("Todo en blanco y negro"))
        self._tinta_fondos = [c, self.lt_tit, self.lt_txt, self.cv_tinta, self.lt_pct, self.lt_eq,
                              self.cv_tinta.master, fila]
        for k in ("ahorro", "copias", "modo_color"):
            self.v[k].trace_add("write", lambda *a: self._pintar_tinta())
        self._pintar_tinta()
        try:
            self._ajustar_op()
        except Exception:
            pass

    def _pintar_tinta(self):
        if not self._tinta or not hasattr(self, "card_tinta"):
            return
        ahorro = self.v["ahorro"].get()
        valores = [(a if (ahorro and o) else t) for t, o, a in self._tinta]
        maxima = max(valores)
        muchas = sum(1 for x in valores if x >= imp.MUCHA_TINTA)
        try:
            copias = max(1, int(self.v["copias"].get()))
        except (tk.TclError, ValueError):
            copias = 1
        bien = maxima < imp.MUCHA_TINTA
        fondo, borde = ("#E9F6EE", "#8FD3AA") if bien else ("#FFF3D6", "#F0C36A")
        if bien:
            tit = "✓ Ahora gasta poca tinta" if ahorro else "✓ Gasta poca tinta"
            txt = "Fondo claro y letras oscuras; los colores vivos se quedan igual. Revisa la vista previa."
        else:
            tit = "⚠ Esta hoja gasta mucha tinta" if muchas == 1 else f"⚠ {muchas} hojas gastan mucha tinta"
            oscura = any(o for _t, o, _a in self._tinta)
            txt = ("El fondo oscuro cubre casi toda la hoja." if oscura else
                   "Tiene mucha imagen o color de orilla a orilla.") + " Puedes ahorrar o cobrarla como hoja a color."
        if self.v["modo_color"].get() == "Todo en blanco y negro":
            txt += " (Saldrá en blanco y negro.)"
        hojas_texto = max(1, round(sum(valores) / imp.TINTA_TEXTO))
        for w in self._tinta_fondos:
            w.configure(bg=fondo)
        self.card_tinta.configure(highlightbackground=borde)
        self.lt_tit.configure(text=tit)
        self.lt_txt.configure(text=txt)
        pct = round(maxima * 100)
        self.lt_pct.configure(text=f"{pct} %")
        self.lt_eq.configure(text=f"≈ lo que gastan {hojas_texto} hoja(s) de texto"
                                  + (f" · ×{copias} copias" if copias > 1 else ""))
        cv = self.cv_tinta
        cv.update_idletasks()
        w = max(60, cv.winfo_width())
        cv.delete("all")
        ui.rect_redondeado(cv, 0, 1, w, 11, 5, fill=ui.mezcla(C["texto"], fondo, 0.88), outline="")
        color = "#3FA66B" if bien else "#E0902A"
        ui.rect_redondeado(cv, 0, 1, max(10, w * min(1, maxima)), 11, 5, fill=color, outline="")
        if self.b_ahorro is not None:
            if ahorro:
                self.b_ahorro.configure(text="✓ Ahorrando tinta (clic para quitar)", bg=fondo, fg=C["ok"],
                                        highlightthickness=1, highlightbackground=borde)
            else:
                self.b_ahorro.configure(text="Ahorrar tinta (fondo claro)", bg=C["texto"], fg="white",
                                        highlightthickness=0)

    def _boton_orientacion(self, padre, valor, texto):
        """Botón grande con el dibujo de la hoja (vertical, horizontal o ambas)."""
        cv = tk.Canvas(padre, width=104, height=86, highlightthickness=0, cursor="hand2", bg=C["barra"])
        cv.pack(side="left", padx=(0, 10))
        cv._valor, cv._texto = valor, texto
        cv.bind("<Button-1>", lambda e: self.v["orientacion"].set(valor))
        return cv

    def _pintar_orientacion(self):
        actual = self.v["orientacion"].get()
        for val, cv in getattr(self, "_botones_orient", {}).items():
            sel = val == actual
            cv.delete("all")
            fondo = C["goma2"] if sel else C["suave"]
            ui.rect_redondeado(cv, 2, 2, 102, 84, ui.RADIO_MED, fill=fondo, outline=C["goma"] if sel else C["borde"],
                               width=2 if sel else 1)
            color = C["goma"] if sel else C["texto2"]
            if val in ("vertical", "auto"):
                x0 = 38 if val == "vertical" else 26
                cv.create_rectangle(x0, 12, x0 + 26, 48, outline=color, width=2, fill=C["barra"])
                for k in range(3):
                    cv.create_line(x0 + 5, 20 + k * 8, x0 + 21, 20 + k * 8, fill=color)
            if val in ("horizontal", "auto"):
                x0 = 30 if val == "horizontal" else 50
                y0 = 18 if val == "horizontal" else 24
                cv.create_rectangle(x0, y0, x0 + 40 if val == "horizontal" else x0 + 30, y0 + 26 if val ==
                                    "horizontal" else y0 + 22, outline=color, width=2, fill=C["barra"])
            cv.create_text(52, 68, text=cv._texto, fill=C["goma"] if sel else C["texto"], font=F(10, "bold"))

    def _cambiar_vista(self, guardar=True):
        sencillo = self.v_vista.get() == "sencillo"
        if sencillo:
            self.f_adv.pack_forget()
            self.f_simple.pack(fill="x")
        else:
            self.f_simple.pack_forget()
            self.f_adv.pack(fill="x")
        if guardar:
            cfg = self._cfg_inicial()
            if cfg is not None and hasattr(self.master, "guardar_config"):
                cfg["imprimir_sencillo"] = sencillo
                try:
                    self.master.guardar_config()
                except Exception:
                    pass
        try:
            self.cv_op.yview_moveto(0)
        except Exception:
            pass

    def _valores_guardados(self):
        """Valores iniciales elegidos en la pestaña Configuración."""
        c = self.cfg
        if c.get("orientacion_pred") in ("auto", "vertical", "horizontal"):
            self.v["orientacion"].set(c["orientacion_pred"])
        if c.get("papel_pred") in imp.PAPELES:
            self.v["papel"].set(c["papel_pred"])
        if c.get("calidad_pred") in ("Borrador (150 ppp)", "Normal (300 ppp)", "Alta (600 ppp)"):
            self.v["calidad"].set(c["calidad_pred"])
        if c.get("color_pred") in ("Todo a color", "Todo en blanco y negro", "Automático (detectar páginas a color)"):
            self.v["modo_color"].set(c["color_pred"])
        try:
            self.v["margen"].set(int(c.get("margen_pred", 5)))
        except (TypeError, ValueError):
            pass
        self.v["numerar"].set(bool(c.get("numerar_pred", False)))
        self.v["intercalar"].set(bool(c.get("intercalar_pred", True)))

    def _cargar_impresoras(self):
        if self.directa:
            try:
                nombres, pred = imp.listar_impresoras()
            except Exception:
                nombres, pred = [], None
            if self.cfg.get("impresora_pred") in nombres:
                pred = self.cfg["impresora_pred"]
            self.cb_imp["values"] = nombres + [SIN_IMPRESORA]
            self.cb_imp_s["values"] = nombres + [SIN_IMPRESORA]
            self.v["impresora"].set(pred or SIN_IMPRESORA)
            self.cb_imp_bn["values"] = nombres
            otra = next((n for n in nombres if n != pred), pred or "")
            if self.cfg.get("impresora_bn_pred") in nombres:
                otra = self.cfg["impresora_bn_pred"]
            self.v["impresora_bn"].set(otra)
            if len(nombres) < 2:
                self.chk_dos.state(["disabled"])
            if not nombres:
                self._aviso_impresoras(imp.ERROR_IMPRESORAS or "No se encontraron impresoras.")
        else:
            if sys.platform.startswith("win"):
                self._aviso_impresoras("Faltan los componentes de impresión de Windows dentro del programa "
                                       f"({imp.ERROR_DIRECTA}). Vuelve a generar el .exe; mientras, usa "
                                       "«Guardar como PDF…» e imprime desde otro visor.")
            self.cb_imp["values"] = [SIN_IMPRESORA]
            self.cb_imp_s["values"] = [SIN_IMPRESORA]
            self.v["impresora"].set(SIN_IMPRESORA)
            self.btn_prop.state(["disabled"])
            self.chk_dos.state(["disabled"])
        self.cb_imp.bind("<<ComboboxSelected>>", lambda e: (setattr(self, "_devmode", None), self._revisar_solo_bn()))
        self._revisar_solo_bn()

    def _revisar_solo_bn(self):
        """Si la impresora elegida está marcada «siempre en blanco y negro», se ajusta el color."""
        if imp.solo_bn(self.v["impresora"].get()):
            self.v["modo_color"].set("Todo en blanco y negro")
            self._aviso_impresoras("Esta impresora está configurada para imprimir siempre en blanco y negro "
                                   "(Configuración › Impresión).")
        elif self.lbl_err_imp.cget("text").startswith("⚠ Esta impresora está configurada"):
            self.lbl_err_imp.pack_forget()
            self.lbl_err_imp.config(text="")
            if hasattr(self, "lbl_err_s"):
                self.lbl_err_s.pack_forget()
                self.lbl_err_s.config(text="")

    def _aviso_impresoras(self, texto):
        self.lbl_err_imp.config(text="⚠ " + texto)
        self.lbl_err_imp.pack(anchor="w", fill="x", pady=(4, 0), after=self._ancla_bn)
        if hasattr(self, "lbl_err_s"):
            self.lbl_err_s.config(text="⚠ " + texto)
            self.lbl_err_s.pack(anchor="w", fill="x", pady=(6, 0), after=self.cb_imp_s.master)

    def _mostrar_dos(self):
        if self.v["dos_imp"].get():
            self.f_bn.pack(fill="x", after=self._ancla_bn)
            self.v["numerar"].set(True)
            if self.v["modo_color"].get() in ("Todo a color", "Todo en blanco y negro"):
                self.v["modo_color"].set("Automático (detectar páginas a color)")
        else:
            self.f_bn.pack_forget()
        self._programar()

    def _analisis_auto(self):
        """Detecta (una sola vez) qué páginas del documento son en blanco y negro."""
        import papeleria
        sens = "cualquiera" if (getattr(self.padre, "cfg", {}) or {}).get("sensibilidad_color") == "cualquiera" else "detalles"
        if self._auto_cache.get("sens") != sens or len(self._auto_cache.get("bn_de", {})) != len(self.doc):
            self.config(cursor="watch")
            self.lbl_resumen.config(text="Detectando páginas a color…", fg=C["texto2"])
            self.update_idletasks()
            bn = {}
            for i, page in enumerate(self.doc):
                bn[i] = not papeleria.analizar_pagina(page, sens)["color"]
            self._auto_cache = {"sens": sens, "bn_de": bn}
            self.config(cursor="")
        return {i for i, es_bn in self._auto_cache["bn_de"].items() if es_bn}

    def _mostrar_color(self):
        if self.v["modo_color"].get().startswith("Por rangos"):
            self.f_rcolor.pack(fill="x", after=self.f_color)
            for w in self.f_rango_normal.winfo_children():
                try:
                    w.state(["disabled"])
                except (AttributeError, tk.TclError):
                    pass
            self.lbl_rango_ej.configure(text="Con «Por rangos» se imprimen las páginas que escribas abajo.")
            self.lbl_rango_ej.pack(anchor="w", pady=(2, 0), after=self.f_rango_normal)
        else:
            self.f_rcolor.pack_forget()
            for w in self.f_rango_normal.winfo_children():
                try:
                    w.state(["!disabled"])
                except (AttributeError, tk.TclError):
                    pass
            self.lbl_rango_ej.pack_forget()

    def _mostrar_lnk_todas(self):
        if self.v["poster_hojas"].get().strip():
            self.lnk_todas.pack(side="left", padx=(8, 0))
        else:
            self.lnk_todas.pack_forget()

    def _plegar_mas(self, guardar=True):
        """Abre o cierra «Papel, calidad y más» (cerrado solo se ve un resumen de una línea)."""
        abierto = not self.f_mas_cuerpo.winfo_manager()
        if abierto:
            self.f_mas_cuerpo.pack(fill="x")
        else:
            self.f_mas_cuerpo.pack_forget()
        self.lbl_mas_flecha.configure(text="▾" if abierto else "▸")
        self.lbl_mas_acc.configure(text="Ocultar" if abierto else "Cambiar")
        self._resumen_mas()
        if guardar:
            cfg = self._cfg_inicial()
            if hasattr(self.master, "guardar_config"):
                cfg["imprimir_mas_abierto"] = abierto
                try:
                    self.master.guardar_config()
                except Exception:
                    pass

    def _resumen_mas(self):
        v = self.v
        if self.f_mas_cuerpo.winfo_manager():
            self.lbl_mas.configure(text="")
            return
        papel = v["papel"].get().split("(")[0].strip()
        esc = {"ajustar": "ajustar a la hoja", "real": "tamaño real"}.get(v["escala"].get())
        if esc is None:
            try:
                esc = f"{int(v['escala_pct'].get())} %"
            except (tk.TclError, ValueError):
                esc = "%"
        orient = v["orientacion"].get()
        partes = [papel, orient if orient != "auto" else "orientación auto", esc,
                  v["calidad"].get().split("(")[0].strip().lower()]
        if not v["anotaciones"].get():
            partes.append("sin anotaciones")
        if v["numerar"].get():
            partes.append("hojas numeradas")
        self.lbl_mas.configure(text=" · ".join(partes))

    def _recordar_poster(self):
        """Guarda cómo se hizo el último póster (medida o hojas) para la próxima vez."""
        if not hasattr(self.master, "guardar_config"):
            return
        self.cfg["poster_por"] = self.v["poster_por"].get()
        self.cfg["poster_medida"] = [self.v["poster_medida"].get(), self.v["poster_ancho"].get(),
                                     self.v["poster_alto"].get()]
        try:
            self.master.guardar_config()
        except Exception:
            pass

    def _mostrar_por_poster(self):
        self.f_poster_cm.pack_forget()
        self.f_poster_hojas.pack_forget()
        cual = self.f_poster_cm if self.v["poster_por"].get() == "medida" else self.f_poster_hojas
        cual.pack(fill="x", pady=(4, 0), before=self.f_poster_resto)

    def _medida_poster(self):
        import re
        texto = self.v["poster_medida"].get()
        nums = re.findall(r"\d+(?:\.\d+)?", texto.split("(")[-1])
        if len(nums) >= 2:
            self.v["poster_ancho"].set(nums[-2])
            self.v["poster_alto"].set(nums[-1])

    def _dibujar_hojas_poster(self, p):
        """Cuadrícula chiquita del póster: las hojas elegidas para reimprimir van en color."""
        cv = self.cv_hojas
        cv.delete("all")
        self._celdas_poster = []
        if not p:
            return
        cols, filas = p["cols"], p["filas"]
        W, H = int(cv.cget("width")), int(cv.cget("height"))
        lado = min((W - 4) / cols, (H - 4) / filas)
        x0 = (W - lado * cols) / 2
        y0 = (H - lado * filas) / 2
        solo = imp.hojas_elegidas(self.v["poster_hojas"].get()) or set()
        fuente = F(max(6, min(9, int(lado / 3))), "bold")
        for f in range(filas):
            for c in range(cols):
                e = imp.etiqueta_hoja(f, c)
                x, y = x0 + c * lado, y0 + f * lado
                sel = e in solo
                cv.create_rectangle(x + 1, y + 1, x + lado - 1, y + lado - 1, outline=C["borde"],
                                    fill=C["goma"] if sel else C["campo"])
                if lado >= 14:
                    cv.create_text(x + lado / 2, y + lado / 2, text=e, font=fuente,
                                   fill="white" if sel else C["texto2"])
                self._celdas_poster.append((x, y, x + lado, y + lado, e))

    def _clic_hoja_poster(self, ev):
        for x0, y0, x1, y1, e in getattr(self, "_celdas_poster", []):
            if x0 <= ev.x <= x1 and y0 <= ev.y <= y1:
                solo = imp.hojas_elegidas(self.v["poster_hojas"].get()) or set()
                solo ^= {e}
                orden = sorted(solo, key=lambda t: (t[0], int(t[1:])))
                self.v["poster_hojas"].set(", ".join(orden))
                return

    def _preset_poster(self):
        p = self.v["poster_preset"].get()
        if p != "Personalizado":
            n = int(p.split()[0])
            self.v["poster_cols"].set(n)
            self.v["poster_filas"].set(n)

    def _poster_manual(self):
        try:
            c, f = int(self.v["poster_cols"].get()), int(self.v["poster_filas"].get())
        except (tk.TclError, ValueError):
            return
        self.v["poster_preset"].set(f"{c} × {f}" if c == f and 2 <= c <= 12 else "Personalizado")

    def _mostrar_opciones_modo(self):
        for fr in (self.f_nup, self.f_fol, self.f_libro, self.f_poster, self.f_lectura):
            fr.pack_forget()
        m = self.v["modo"].get()
        if m == "libro":
            self.f_libro.pack(fill="x", pady=(6, 0))
        elif m == "poster":
            self.f_poster.pack(fill="x", pady=(6, 0))
            if self.v["rango"].get() == "todas" and len(self.doc) > 1:
                self.v["rango"].set("actual")          # un póster normalmente es de una sola página
            if self.cb_duplex.current() != 0:
                self.cb_duplex.current(0)
                self._set_duplex()
        if m == "nup":
            self.f_nup.pack(fill="x", pady=(6, 0))
        elif m == "folleto":
            self.f_fol.pack(fill="x", pady=(6, 0))
            if self.cb_duplex.current() == 0:      # un folleto casi siempre va a doble cara
                self.cb_duplex.current(2)
                self._set_duplex()
        if m in ("libro", "folleto"):              # una sola casilla para los dos
            self.f_lectura.pack(fill="x", pady=(4, 0))
        self._ajustar_por_modo()

    def _ajustar_por_modo(self):
        """Esconde lo que no aplica, para que no haya opciones que se contradigan:
        · doble cara manual ya imprime frentes y reversos por su cuenta → sin «impares/pares» ni «al revés»;
        · libro y folleto ordenan las páginas y usan hoja horizontal → sin «al revés» y orientación fija."""
        if not hasattr(self, "cb_orient") or not hasattr(self, "lbl_mas"):
            return
        m, dup = self.v["modo"].get(), self.v["duplex"].get()
        if dup == "manual":
            if self.v["subconjunto"].get() != "todas":
                self.v["subconjunto"].set("todas")
            if self.v["inverso"].get():
                self.v["inverso"].set(False)
            self.f_subconj.pack_forget()
            self.chk_rev.pack(anchor="w", pady=(3, 0), after=self.f_duplex)
        else:
            if not self.f_subconj.winfo_manager():
                self.f_subconj.pack(side="left", padx=(14, 0))
            self.chk_rev.pack_forget()
        fijo = m in ("libro", "folleto")
        self.chk_inverso.state(["disabled"] if fijo else ["!disabled"])
        if fijo:
            self.cb_orient.pack_forget()
            self.lbl_orient_fija.configure(text=f"horizontal (la decide el {m})")
            self.lbl_orient_fija.pack(side="left", padx=4, before=self._hermano_siguiente(self.cb_orient))
        elif not self.cb_orient.winfo_manager():
            self.lbl_orient_fija.pack_forget()
            self.cb_orient.pack(side="left", padx=4, after=self._hermano_anterior(self.cb_orient))
        self._resumen_mas()

    def _hermano_anterior(self, w):
        hijos = w.master.pack_slaves()
        return hijos[0]

    def _hermano_siguiente(self, w):
        hijos = [h for h in w.master.pack_slaves() if h is not self.lbl_orient_fija]
        return hijos[1] if len(hijos) > 1 else hijos[0]

    def _set_duplex(self):
        self.v["duplex"].set(["no", "largo", "corto", "manual"][self.cb_duplex.current()])

    # ------------------------------------------------------------ opciones
    def _leer_opciones(self):
        op, v = self.op, self.v
        op.impresora = v["impresora"].get()
        op.rango = v["rango"].get()
        op.rango_texto = v["rango_texto"].get()
        op.subconjunto = v["subconjunto"].get()
        op.inverso = v["inverso"].get()
        try:
            op.copias = max(1, int(v["copias"].get()))
            op.escala_pct = max(10, int(v["escala_pct"].get()))
            op.margen_mm = max(0, int(v["margen"].get()))
        except (tk.TclError, ValueError):
            pass
        op.intercalar = v["intercalar"].get()
        op.modo = v["modo"].get()
        op.por_hoja = int(v["por_hoja"].get())
        op.orden_nup = v["orden_nup"].get()
        op.bordes = v["bordes"].get()
        c = v["cuadernillo"].get()
        op.hojas_por_cuadernillo = 0 if c.startswith("Todo") else int(c.split()[0])
        op.lectura_derecha = v["lectura_derecha"].get()
        op.libro_portada = v["libro_portada"].get()
        op.marcas_corte, op.hoja_guia = v["marcas"].get(), v["guia"].get()
        try:
            op.lomo_mm = max(0, int(v["lomo"].get()))
            op.poster_cols = min(imp.MAX_HOJAS_LADO, max(1, int(v["poster_cols"].get())))
            op.poster_filas = min(imp.MAX_HOJAS_LADO, max(1, int(v["poster_filas"].get())))
            op.traslape_mm = max(0, int(v["traslape"].get()))
        except (tk.TclError, ValueError):
            pass
        op.poster_por = v["poster_por"].get()
        try:
            op.poster_ancho_cm = min(500.0, max(10.0, float(str(v["poster_ancho"].get()).replace(",", "."))))
            op.poster_alto_cm = min(500.0, max(10.0, float(str(v["poster_alto"].get()).replace(",", "."))))
        except (tk.TclError, ValueError):
            pass
        op.poster_recortar = v["poster_recortar"].get()
        op.poster_hojas = v["poster_hojas"].get()
        op.papel = v["papel"].get()
        op.orientacion = v["orientacion"].get()
        op.escala = v["escala"].get()
        mc = v["modo_color"].get()
        op.modo_color = ("rangos" if mc.startswith("Por rangos") else "auto" if mc.startswith("Automático")
                         else ("bn" if "blanco" in mc else "color"))
        if op.modo_color == "auto":
            op.auto_bn = self._analisis_auto()
        op.impresora_bn = v["impresora_bn"].get() if (v["dos_imp"].get() and self.directa) else None
        op.numerar = v["numerar"].get()
        op.grises = op.modo_color == "bn"
        op.rango_color, op.rango_bn = v["rango_color"].get(), v["rango_bn"].get()
        op.anotaciones = v["anotaciones"].get()
        op.ahorro_tinta = v["ahorro"].get()
        op.duplex = v["duplex"].get()
        op.reversos_invertidos = v["reversos_inv"].get()
        op.dpi = {"B": 150, "N": 300, "A": 600}[v["calidad"].get()[0]]
        return op

    def _programar(self):
        if self._pendiente:
            self.after_cancel(self._pendiente)
        self._pendiente = self.after(350, self._actualizar)

    def _actualizar(self):
        self._pendiente = None
        self._resumen_mas()
        op = self._leer_opciones()
        try:
            if self.trabajo:
                self.trabajo.close()
            self.trabajo = imp.armar_trabajo(self.doc, op)
            texto = imp.resumen(self.doc, op)
            if op.modo_color in ("rangos", "auto"):
                n_bn = sum(1 for i in range(len(self.trabajo)) if imp.hoja_gris(op, i))
                texto += f"  ·  {len(self.trabajo) - n_bn} cara(s) a color, {n_bn} en B/N"
                if imp.dos_impresoras(op):
                    texto += "  ·  2 impresoras"
            if op.copias > 1:
                texto += f"  ×{op.copias} copias"
            self.lbl_resumen.config(text=texto, fg=C["texto"])
            if op.modo == "poster":
                self._info_poster(op)
            self.btn_imprimir.state(["!disabled"])
        except Exception as ex:
            self.trabajo = None
            self.lbl_resumen.config(text=f"⚠ {ex}", fg=C["bad"])
            self.btn_imprimir.state(["disabled"])
        self.vista = 0 if not self.trabajo else min(self.vista, len(self.trabajo) - 1)
        self._dibujar_vista()

    def _info_poster(self, op):
        """Medida final, hojas y orientación; y si la imagen se verá nítida a ese tamaño."""
        n = imp.paginas_seleccionadas(self.doc, op)[0]
        base = imp.base_poster(self.doc, n, op)
        try:
            pl = imp.plan_poster(base[0].rect, op)
            hojas = "horizontales" if pl["orientacion"] == "horizontal" else "verticales"
            txt = (f"Tamaño final: {pl['ancho_cm']:.0f} × {pl['alto_cm']:.0f} cm · {pl['cols']} × {pl['filas']} = "
                   f"{pl['cols'] * pl['filas']} hojas {hojas}")
            if op.poster_por == "medida":
                if pl.get("demasiado"):
                    txt += f"\n(se ajustó al máximo de {imp.MAX_HOJAS_LADO} hojas por lado)"
                elif abs(pl["ancho_cm"] - op.poster_ancho_cm) > 1 or abs(pl["alto_cm"] - op.poster_alto_cm) > 1:
                    txt += "\n(se respeta la forma de la página para que no se deforme)"
            self.lbl_poster.config(text=txt)
            ppp, nivel, aviso = imp.nitidez_poster(base[0], pl)
            color = {"ok": C["ok"], "suave": C["warn"]}.get(nivel, C["bad"])
            icono = "✓ " if nivel == "ok" else "⚠ "
            if nivel in ("borroso", "pixeleado"):
                maxi = imp.medida_nitida(base[0], pl)
                if maxi:
                    aviso += f" Para que se vea nítida, hasta unos {maxi[0]:.0f} × {maxi[1]:.0f} cm."
            self.lbl_nitidez.config(text=(icono + aviso) if aviso else "", fg=color)
            self._nitidez = (nivel, aviso)
            self._dibujar_hojas_poster(pl)
        finally:
            base.close()

    def _mover_vista(self, paso):
        if self.trabajo:
            self.vista = max(0, min(self.vista + paso, len(self.trabajo) - 1))
            self._dibujar_vista()

    def _dibujar_vista(self):
        self.cv.delete("all")
        ui.cuadricula(self.cv, self.cv.winfo_width(), self.cv.winfo_height())
        if not self.trabajo:
            self.lbl_vista.config(text="")
            return
        page = self.trabajo[self.vista]
        W, H = max(self.cv.winfo_width(), 100), max(self.cv.winfo_height(), 100)
        z = min((W - 40) / page.rect.width, (H - 40) / page.rect.height)
        gris = imp.hoja_gris(self.op, self.vista)
        cs = pymupdf.csGRAY if gris else pymupdf.csRGB
        pix = page.get_pixmap(matrix=pymupdf.Matrix(z, z), colorspace=cs, alpha=False)
        self._img = ui.foto_de_pix(pix, self)
        x, y = (W - pix.width) // 2, (H - pix.height) // 2
        ui.sombra_hoja(self.cv, x, y, pix.width, pix.height)
        self.cv.create_image(x, y, image=self._img, anchor="nw")
        if self.op.modo == "folleto":
            self.cv.create_line(W // 2, y, W // 2, y + pix.height, fill=C["goma"], dash=(5, 4))
            self.cv.create_text(W // 2, y + pix.height + 12, text="doblez", fill=C["goma"], font=F(8))
            lado = "Frente" if self.vista % 2 == 0 else "Reverso"
            self.lbl_vista.config(text=f"Hoja {self.vista // 2 + 1} · {lado}  ({self.vista + 1}/{len(self.trabajo)})")
        elif self.op.modo == "poster":
            etq = getattr(self.op, "_etiquetas", [])
            txt = etq[self.vista] if self.vista < len(etq) else f"Hoja {self.vista + 1}"
            self.lbl_vista.config(text=f"{txt}  ({self.vista + 1}/{len(self.trabajo)})")
        elif self.op.modo == "libro":
            self.cv.create_line(W // 2, y, W // 2, y + pix.height, fill=C["azul"], dash=(2, 4))
            self.lbl_vista.config(text=f"Hoja {self.vista + 1} de {len(self.trabajo)} · 2 en 1")
        else:
            self.lbl_vista.config(text=f"Cara {self.vista + 1} de {len(self.trabajo)}")
        if self.op.modo_color in ("rangos", "auto"):
            self.lbl_vista.config(text=self.lbl_vista.cget("text") + ("  ·  B/N" if gris else "  ·  COLOR"))

    # ------------------------------------------------------------ acciones
    def _propiedades(self, bn=False):
        imp_nombre = self.v["impresora_bn" if bn else "impresora"].get()
        if not imp_nombre or imp_nombre == SIN_IMPRESORA:
            return
        try:
            dm = imp.propiedades_impresora(self.winfo_id(), imp_nombre, self._devmode_bn if bn else self._devmode)
            if dm is not None:
                if bn:
                    self._devmode_bn = dm
                else:
                    self._devmode = dm
        except Exception as ex:
            messagebox.showerror(APP, f"No se pudieron abrir las propiedades:\n{ex}", parent=self)

    def _guardar_pdf(self):
        if not self.trabajo:
            return
        base = os.path.splitext(self.titulo_doc)[0]
        sufijo = {"folleto": "_folleto", "nup": f"_{self.op.por_hoja}xhoja", "libro": "_libro_2en1",
                  "poster": "_poster" + (f"_{self.op._plan_poster['cols']}x{self.op._plan_poster['filas']}"
                                         if getattr(self.op, "_plan_poster", None) else "")}.get(self.op.modo, "_imprimir")
        ruta = filedialog.asksaveasfilename(parent=self, defaultextension=".pdf", initialfile=base + sufijo + ".pdf",
                                            filetypes=[("PDF", "*.pdf")])
        if not ruta:
            return
        listo = imp.version_para_guardar(self.trabajo, self.op)
        imp.guardar_trabajo(listo, ruta)
        extra = ""
        if self.op.modo_color in ("rangos", "auto") and self.v["dos_imp"].get():
            base_r = os.path.splitext(ruta)[0]
            for gris, sufijo in ((False, "_COLOR"), (True, "_BN")):
                hojas = [i for i in range(len(self.trabajo)) if imp.hoja_gris(self.op, i) == gris]
                if hojas:
                    parte = pymupdf.open()
                    for i in hojas:
                        parte.insert_pdf(listo, from_page=i, to_page=i)
                    imp.guardar_trabajo(parte, base_r + sufijo + ".pdf")
                    extra += f"\n{os.path.basename(base_r + sufijo)}.pdf ({len(hojas)} hojas)"
        messagebox.showinfo(APP, f"PDF listo para imprimir guardado en:\n{ruta}" +
                                 (f"\n\nTambién separados para cada impresora:{extra}" if extra else
                                  "\n\nIdeal para llevar a imprenta o papelería."), parent=self)

    def _imprimir(self):
        op = self._leer_opciones()
        if not self.trabajo:
            return
        if self.al_elegir:
            if op.impresora == SIN_IMPRESORA or not self.directa:
                messagebox.showinfo(APP, "Elige una impresora para imprimir varios archivos.", parent=self)
                return
            if op.duplex == "manual":
                messagebox.showinfo(APP, "Para varios archivos usa una sola cara o doble cara automática.",
                                    parent=self)
                return
            import copy
            elegido = copy.copy(op)
            self.al_elegir(elegido, self._devmode, self._devmode_bn)
            self.destroy()
            return
        if op.modo == "poster":
            self._recordar_poster()
        if op.modo == "poster" and getattr(self, "_nitidez", ("ok", ""))[0] in ("borroso", "pixeleado"):
            if not messagebox.askyesno(APP, "Antes de imprimir el póster:\n\n" + self._nitidez[1] +
                                       "\n\n¿Imprimirlo así de todos modos?", icon="warning", parent=self):
                return
        if op.impresora == SIN_IMPRESORA or not self.directa:
            self._guardar_pdf()
            return
        n = len(self.trabajo)
        if imp.dos_impresoras(op) and op.duplex == "manual":
            messagebox.showinfo(APP, "La doble cara manual no se puede combinar con dos impresoras.\n"
                                     "Usa doble cara automática o una sola impresora.", parent=self)
            return
        if op.duplex == "manual":
            frentes = list(range(0, n, 2))
            reversos = list(range(1, n, 2))
            if op.reversos_invertidos:
                reversos = reversos[::-1]
            self._enviar(frentes, "frentes", luego=lambda: self._segunda_pasada(reversos))
        else:
            self._enviar(list(range(n)), "", luego=self._terminado)

    def _segunda_pasada(self, reversos):
        if not reversos:
            self._terminado()
            return
        if messagebox.askokcancel(
                APP, "Se imprimieron los FRENTES.\n\n"
                     "1. Espera a que salgan todas las hojas.\n"
                     "2. Toma el bloque, voltéalo y vuelve a meterlo en la bandeja "
                     "(normalmente con lo impreso hacia arriba y la parte de arriba hacia el fondo).\n"
                     "3. Pulsa Aceptar para imprimir los REVERSOS.\n\n"
                     "Consejo: haz primero una prueba con 2 hojas para ver cómo las acomoda tu impresora.",
                parent=self):
            self._enviar(reversos, "reversos", luego=self._terminado)

    def _enviar(self, paginas, etiqueta, luego):
        self.btn_imprimir.state(["disabled"])
        op = self.op
        trabajo_bytes = self.trabajo.tobytes()
        res = {}
        self._anim = ui.AnimacionImpresion(self, "Mandando a la impresora…" if etiqueta != "reversos"
                                           else "Mandando los reversos…")
        self._anim.progreso(f"{len(paginas)} hoja(s) · {op.impresora}")

        app = self.padre

        def barra(fraccion=None, error=False):
            if hasattr(app, "progreso_tareas"):
                try:
                    app.progreso_tareas(fraccion, error)
                except Exception:
                    pass
        barra(0.02)

        def avance(i, tot):
            barra(i / max(1, tot))
            self.lbl_prog.config(text=f"Enviando {i}/{tot}…")
            if getattr(self, "_anim", None) is not None and self._anim.winfo_exists():
                self._anim.progreso(f"Hoja {i} de {tot} · {op.impresora}")

        def tarea():
            try:
                with pymupdf.open("pdf", trabajo_bytes) as t:
                    imp.imprimir_windows(t, op, titulo=f"{self.titulo_doc} {etiqueta}".strip(),
                                         paginas=paginas, devmode_base=self._devmode, devmode_bn=self._devmode_bn,
                                         progreso=lambda i, tot: self.after(0, avance, i, tot))
            except Exception as ex:
                res["error"] = ex
            self.after(0, fin)

        def fin():
            self.lbl_prog.config(text="")
            self.btn_imprimir.state(["!disabled"])
            anim, self._anim = getattr(self, "_anim", None), None
            if "error" in res:
                barra(error=True)
                if anim is not None:
                    anim.quitar()
                messagebox.showerror(APP, f"No se pudo imprimir:\n{res['error']}\n\n"
                                          "Alternativa: «Guardar como PDF…» y imprímelo desde otro programa.",
                                     parent=self)
                return
            barra(None)
            if etiqueta != "frentes":
                try:
                    import windows11
                    windows11.avisar(app, "✓ Se terminó de imprimir",
                                     f"{self.titulo_doc} · {len(paginas)} hoja(s) en {op.impresora}")
                except Exception:
                    pass
            if anim is not None and anim.winfo_exists():
                if self.cfg.get("sonido_imprimir", True) and etiqueta != "frentes":
                    ui.sonido_listo()
                anim.terminar("¡Listo! Ya va saliendo" if etiqueta != "frentes" else "Frentes enviados",
                              al_final=lambda: (anim.quitar() if anim.winfo_exists() else None, luego()))
            else:
                luego()

        threading.Thread(target=tarea, daemon=True).start()

    def _contar_hojas(self):
        """Anota el trabajo en el historial de impresiones y en el contador del día."""
        try:
            import estadisticas
            op = self.op
            n = len(self.trabajo)
            copias = max(1, int(op.copias or 1))
            bn = sum(1 for i in range(n) if imp.hoja_gris(op, i) or imp.solo_bn(op.impresora))
            impresora = op.impresora + (f" + {op.impresora_bn}" if imp.dos_impresoras(op) else "")
            estadisticas.registrar_impresion(self.titulo_doc, impresora, (n - bn) * copias, bn * copias, copias,
                                             forma_de(op))
        except Exception:
            pass

    def _terminado(self):
        self._contar_hojas()
        if imp.dos_impresoras(self.op) or self.op.modo_color in ("rangos", "auto"):
            resumen, lineas = imp.guia_intercalar(self.trabajo, self.op)
            if imp.dos_impresoras(self.op):
                VentanaGuia(self.padre, self.titulo_doc, resumen, lineas, self.op)
                self._avisar_padre(f"✓ Enviado a las dos impresoras: {self._hojas_enviadas()}")
                self.destroy()
                return
        if self.cfg.get("cerrar_al_imprimir", True):
            self._avisar_padre(f"✓ Enviado a la impresora: {self._hojas_enviadas()}")
            self.destroy()
        else:
            self.lbl_prog.config(text=f"✓ Enviado: {self._hojas_enviadas()}")

    def _hojas_enviadas(self):
        n = len(self.trabajo) if self.trabajo else 0
        copias = max(1, getattr(self.op, "copias", 1) or 1)
        texto = f"{n} hoja(s)" if n != 1 else "1 hoja"
        return texto + (f" × {copias} copias" if copias > 1 else "")

    def _avisar_padre(self, texto):
        """Aviso que se quita solo en la ventana principal (no hace falta dar clic en Aceptar)."""
        try:
            self.padre.aviso(texto, "ok")
        except Exception:
            pass

    def ver_guia(self):
        if self.trabajo:
            resumen, lineas = imp.guia_intercalar(self.trabajo, self._leer_opciones())
            VentanaGuia(self, self.titulo_doc, resumen, lineas, self.op)


class VentanaGuia(tk.Toplevel):
    """Lista en orden qué hojas salen de cada impresora, para juntarlas."""

    def __init__(self, padre, titulo_doc, resumen, lineas, op):
        super().__init__(padre)
        self.title("Guía para juntar las hojas")
        self.configure(bg=C["barra"])
        ui.ventana_a_medida(self, 560, 520)
        tk.Label(self, text="Cómo juntar las hojas", bg=C["barra"], fg=C["texto"], font=ui.FT(15),
                 anchor="w").pack(fill="x", padx=22, pady=(18, 0))
        tk.Label(self, text=f"{titulo_doc}\n{resumen}", bg=C["barra"], fg=C["texto2"], font=F(10),
                 anchor="w", justify="left").pack(fill="x", padx=22, pady=(2, 10))
        marco = ui.Panel(self, bg=C["app"], radio=ui.RADIO_MED, padx=2, pady=2, sombra=True, borde=False,
                         llenar=True)
        marco.pack(fill="both", expand=True, padx=22)
        cuerpo = marco.cuerpo
        cv = tk.Canvas(cuerpo, bg=C["app"], highlightthickness=0)
        sb = ttk.Scrollbar(cuerpo, orient="vertical", command=cv.yview)
        cv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        cv.pack(side="left", fill="both", expand=True)
        y = 10
        for linea in lineas:
            bn = "BLANCO" in linea
            cv.create_rectangle(12, y, 20, y + 22, fill=C["texto"] if bn else C["goma"], outline="")
            cv.create_text(30, y + 11, text=linea, anchor="w", fill=C["texto"], font=F(10))
            y += 32
        cv.configure(scrollregion=(0, 0, 500, y))
        consejo = ("Toma las hojas de cada impresora y ve intercalándolas en este orden."
                   + (" Cada hoja lleva su número en la esquina inferior derecha." if op.numerar else "")
                   + (f" Con {op.copias} copias, cada impresora entrega un juego completo antes del siguiente."
                      if op.copias > 1 and op.intercalar else ""))
        tk.Label(self, text=consejo, bg=C["barra"], fg=C["texto2"], font=F(9), wraplength=500, justify="left",
                 anchor="w").pack(fill="x", padx=22, pady=(10, 0))
        pie = tk.Frame(self, bg=C["barra"])
        pie.pack(fill="x", padx=22, pady=14)
        ui.BotonPrimario(pie, "Listo", self.destroy).pack(side="right")
        ui.BotonPrimario(pie, "Copiar", lambda: (self.clipboard_clear(), self.clipboard_append(
            resumen + "\n" + "\n".join(lineas))), secundario=True).pack(side="right", padx=8)

"""Ventanas de mostrador: fotos a PDF, Word e imágenes a PDF, compresión y apariencia."""
import base64
import io
import os
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import pymupdf


class _Diferido:
    """Importa el módulo hasta que se usa (Pillow tarda en cargar y no hace falta al abrir el programa)."""

    def __init__(self, nombre):
        self._nombre, self._mod = nombre, None

    def __getattr__(self, attr):
        if self._mod is None:
            import importlib
            self._mod = importlib.import_module(self._nombre)
        return getattr(self._mod, attr)


P = _Diferido("papeleria")
import ui_estilo as ui
from ui_estilo import C, F, icono, fuente_icono

APP = "Lector PDF La Goma"


def _foto_tk(im):
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return tk.PhotoImage(data=base64.b64encode(buf.getvalue()).decode())


class _Base(tk.Toplevel):
    def __init__(self, padre, titulo, subtitulo, geometria):
        super().__init__(padre)
        self.title(titulo)
        self.configure(bg=C["barra"])
        w, h = (int(x) for x in geometria.split("x"))
        ui.ventana_a_medida(self, w, h)
        self.transient(padre)
        cab = tk.Frame(self, bg=C["barra"])
        cab.pack(fill="x", padx=22, pady=(18, 6))
        tk.Label(cab, text=titulo, bg=C["barra"], fg=C["texto"], font=F(16, "bold"), anchor="w").pack(fill="x")
        tk.Label(cab, text=subtitulo, bg=C["barra"], fg=C["texto2"], font=F(10), anchor="w").pack(fill="x")
        tk.Frame(self, bg=C["borde"], height=1).pack(fill="x")
        self.bind("<Escape>", lambda e: self.destroy())


# ====================================================================== fotos a PDF
class VentanaFotos(_Base):
    def __init__(self, padre, rutas=None, al_crear=None):
        super().__init__(padre, "Fotos del celular a PDF",
                         "Se recortan, enderezan y limpian solas. Revisa el resultado y crea el PDF.", "1080x720")
        self.minsize(940, 600)
        self.al_crear = al_crear
        self.items = []          # dicts: ruta, giro, recortar, vista(PhotoImage|None), error
        self.sel = None
        self._gen = 0

        barra = tk.Frame(self, bg=C["barra"], padx=22, pady=10)
        barra.pack(fill="x")
        ui.BotonPrimario(barra, "+ Agregar fotos", self.agregar).pack(side="left")
        self.v_filtro = tk.StringVar(value="Mejorado")
        self.v_papel = tk.StringVar(value="Carta")
        self.v_recorte = tk.BooleanVar(value=True)
        for etiqueta, var, valores in (("Filtro:", self.v_filtro, P.FILTROS),
                                       ("Hoja:", self.v_papel, list(P.PAPEL_FOTOS))):
            tk.Label(barra, text=etiqueta, bg=C["barra"], fg=C["texto2"], font=F(10)).pack(side="left", padx=(18, 4))
            ttk.Combobox(barra, textvariable=var, values=valores, state="readonly", width=16).pack(side="left")
        ttk.Checkbutton(barra, text="Recortar y enderezar", variable=self.v_recorte).pack(side="left", padx=16)
        self.v_filtro.trace_add("write", lambda *a: self._regenerar())
        self.v_recorte.trace_add("write", lambda *a: self._regenerar())

        cuerpo = tk.Frame(self, bg=C["app"])
        cuerpo.pack(fill="both", expand=True)
        self.cv = tk.Canvas(cuerpo, bg=C["app"], highlightthickness=0)
        sb = ttk.Scrollbar(cuerpo, orient="vertical", command=self.cv.yview)
        self.cv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.cv.pack(side="left", fill="both", expand=True, padx=(16, 0), pady=12)
        self.cv.bind("<Configure>", lambda e: self._dibujar())
        self.cv.bind("<Button-1>", self._clic)
        self.cv.bind("<MouseWheel>", lambda e: self.cv.yview_scroll(-e.delta // 120, "units"))
        self.cv.bind("<Button-4>", lambda e: self.cv.yview_scroll(-1, "units"))
        self.cv.bind("<Button-5>", lambda e: self.cv.yview_scroll(1, "units"))

        pie = tk.Frame(self, bg=C["barra"], padx=22, pady=12)
        pie.pack(fill="x", side="bottom")
        tk.Frame(self, bg=C["borde"], height=1).pack(fill="x", side="bottom")
        self.acciones = tk.Frame(pie, bg=C["barra"])
        self.acciones.pack(side="left")
        for ic, tip, cmd in (("rotar_izq", "Girar a la izquierda", lambda: self._girar(-90)),
                             ("rotar", "Girar a la derecha", lambda: self._girar(90)),
                             ("izq", "Mover antes", lambda: self._mover(-1)),
                             ("der", "Mover después", lambda: self._mover(1)),
                             ("ajustar", "Recortar o no esta foto", self._alternar_recorte),
                             ("eliminar", "Quitar foto", self._quitar)):
            ui.BotonIcono(self.acciones, ic, cmd, tip=tip, bg=C["barra"], tam=13, padx=8, pady=5,
                          lado_tip="arriba").pack(side="left", padx=1)
        self.lbl_info = tk.Label(pie, text="", bg=C["barra"], fg=C["texto2"], font=F(9))
        self.lbl_info.pack(side="left", padx=14)
        ui.BotonPrimario(pie, "Crear PDF", self.crear).pack(side="right")
        ui.BotonPrimario(pie, "Cancelar", self.destroy, secundario=True).pack(side="right", padx=8)

        if rutas:
            self._agregar_rutas(rutas)
        else:
            self.after(200, self.agregar)

    # --- lista
    def agregar(self):
        rutas = filedialog.askopenfilenames(parent=self, title="Elige las fotos (en orden)", filetypes=[
            ("Fotos", "*.jpg *.jpeg *.png *.heic *.heif *.webp *.bmp *.tif *.tiff"), ("Todos", "*.*")])
        if rutas:
            self._agregar_rutas(rutas)

    def _agregar_rutas(self, rutas):
        for r in rutas:
            self.items.append({"ruta": r, "giro": 0, "recortar": None, "vista": None, "error": None})
        if self.sel is None and self.items:
            self.sel = 0
        self._dibujar()
        self._procesar_pendientes()

    def _regenerar(self):
        for it in self.items:
            it["vista"] = None
            it["error"] = None
        self._dibujar()
        self._procesar_pendientes()

    def _procesar_pendientes(self):
        """Genera las vistas previas en segundo plano (una a la vez)."""
        self._gen += 1
        gen = self._gen
        pendientes = [it for it in self.items if it["vista"] is None and not it["error"]]
        if not pendientes:
            self._info()
            return
        it = pendientes[0]
        filtro, recorte = self.v_filtro.get(), self.v_recorte.get()
        res = {}

        def trabajo():
            try:
                rec = recorte if it["recortar"] is None else it["recortar"]
                im = P.procesar_foto(it["ruta"], rec, filtro, it["giro"], max_lado=900)
                im.thumbnail((190, 240))
                res["im"] = im
            except Exception as ex:
                res["error"] = str(ex)
            self.after(0, fin)

        def fin():
            if not self.winfo_exists() or gen != self._gen:
                return
            if "im" in res:
                it["vista"] = _foto_tk(res["im"])
            else:
                it["error"] = res.get("error", "No se pudo leer")
            self._dibujar()
            self._procesar_pendientes()

        self._info(f"Preparando vista previa… ({len(self.items) - len(pendientes) + 1} de {len(self.items)})")
        threading.Thread(target=trabajo, daemon=True).start()

    def _info(self, texto=None):
        if texto is None:
            n = len(self.items)
            texto = f"{n} foto(s) · cada foto será una página" if n else "Agrega fotos para empezar"
        self.lbl_info.configure(text=texto)

    def _dibujar(self):
        cv = self.cv
        cv.delete("all")
        W = max(cv.winfo_width(), 400)
        cw, ch = 214, 290
        cols = max(1, W // cw)
        self._celdas = []
        if not self.items:
            ui.cuadricula(cv, W, max(cv.winfo_height(), 300))
            cv.create_text(W / 2, 120, text="Arrastra fotos aquí o usa «+ Agregar fotos»", fill=C["texto2"],
                           font=F(12, "bold"))
            return
        for i, it in enumerate(self.items):
            f, c = divmod(i, cols)
            x, y = c * cw + 4, f * ch + 4
            self._celdas.append((x, y, x + cw - 14, y + ch - 14))
            sel = i == self.sel
            cv.create_rectangle(x, y, x + cw - 14, y + ch - 14, fill=C["barra"],
                                outline=C["goma"] if sel else C["borde"], width=2 if sel else 1)
            if it["vista"] is not None:
                img = it["vista"]
                cv.create_image(x + (cw - 14) / 2, y + 10 + (240 - img.height()) / 2, image=img, anchor="n")
            elif it["error"]:
                cv.create_text(x + (cw - 14) / 2, y + 120, text="No se pudo leer\n" + it["error"][:60],
                               fill=C["bad"], font=F(9), width=170, justify="center")
            else:
                cv.create_text(x + (cw - 14) / 2, y + 120, text="Procesando…", fill=C["texto2"], font=F(9))
            nombre = os.path.basename(it["ruta"])
            nombre = nombre if len(nombre) < 22 else nombre[:19] + "…"
            cv.create_text(x + 10, y + ch - 30, text=f"{i + 1}. {nombre}", fill=C["texto"], font=F(8, "bold"), anchor="w")
            if it["recortar"] is False:
                cv.create_text(x + cw - 24, y + ch - 30, text="sin recorte", fill=C["texto2"], font=F(8), anchor="e")
        filas = (len(self.items) + cols - 1) // cols
        cv.configure(scrollregion=(0, 0, W, filas * ch + 10))

    def _clic(self, e):
        x, y = self.cv.canvasx(e.x), self.cv.canvasy(e.y)
        for i, (a, b, c, d) in enumerate(getattr(self, "_celdas", [])):
            if a <= x <= c and b <= y <= d:
                self.sel = i
                self._dibujar()
                return

    def _actual(self):
        return self.items[self.sel] if self.sel is not None and self.sel < len(self.items) else None

    def _girar(self, g):
        it = self._actual()
        if it:
            it["giro"] = (it["giro"] + g) % 360
            it["vista"] = None
            self._dibujar()
            self._procesar_pendientes()

    def _alternar_recorte(self):
        it = self._actual()
        if it:
            actual = self.v_recorte.get() if it["recortar"] is None else it["recortar"]
            it["recortar"] = not actual
            it["vista"] = None
            self._dibujar()
            self._procesar_pendientes()

    def _mover(self, paso):
        i = self.sel
        if i is None or not 0 <= i + paso < len(self.items):
            return
        self.items[i], self.items[i + paso] = self.items[i + paso], self.items[i]
        self.sel = i + paso
        self._dibujar()

    def _quitar(self):
        if self._actual():
            self.items.pop(self.sel)
            self.sel = min(self.sel, len(self.items) - 1) if self.items else None
            self._dibujar()
            self._info()

    def crear(self):
        validos = [it for it in self.items if not it["error"]]
        if not validos:
            messagebox.showinfo(APP, "Agrega al menos una foto.", parent=self)
            return
        elementos = [{"ruta": it["ruta"], "giro": it["giro"], "filtro": self.v_filtro.get(),
                      "recortar": self.v_recorte.get() if it["recortar"] is None else it["recortar"]}
                     for it in validos]
        papel = self.v_papel.get()
        res = {}

        def trabajo():
            try:
                res["doc"] = P.fotos_a_pdf(elementos, papel=papel,
                                           progreso=lambda i, t: self.after(0, self._info, f"Creando PDF… {i} de {t}"))
            except Exception as ex:
                res["error"] = ex
            self.after(0, fin)

        def fin():
            if "error" in res:
                messagebox.showerror(APP, f"No se pudo crear el PDF:\n{res['error']}", parent=self)
                self._info()
                return
            doc = pymupdf.open("pdf", res["doc"].tobytes())     # documento en memoria, listo para editar
            self.destroy()
            if self.al_crear:
                self.al_crear(doc)

        self._info("Creando PDF…")
        threading.Thread(target=trabajo, daemon=True).start()


# ====================================================================== comprimir
class VentanaComprimir(_Base):
    def __init__(self, padre, doc, ruta, al_abrir=None):
        super().__init__(padre, "Comprimir PDF", "Reduce el tamaño para enviarlo por correo o subirlo a un portal",
                         "560x520")
        self.resizable(False, False)
        self.doc, self.ruta, self.al_abrir = doc, ruta, al_abrir
        self.salida = None
        self.tam_orig = os.path.getsize(ruta) if ruta and os.path.exists(ruta) else len(doc.tobytes())
        c = tk.Frame(self, bg=C["barra"], padx=22, pady=14)
        c.pack(fill="both", expand=True)
        tk.Label(c, text=f"Tamaño actual: {P.tam_legible(self.tam_orig)}", bg=C["barra"], fg=C["texto"],
                 font=F(11, "bold"), anchor="w").pack(fill="x", pady=(0, 10))
        self.v_nivel = tk.StringVar(value="recomendada")
        nombres = {"ligera": "Ligera", "recomendada": "Recomendada", "maxima": "Máxima"}
        for clave, n in P.NIVELES.items():
            f = tk.Frame(c, bg=C["barra"])
            f.pack(fill="x", pady=3)
            ttk.Radiobutton(f, text=nombres[clave], value=clave, variable=self.v_nivel).pack(anchor="w")
            tk.Label(f, text=n["desc"], bg=C["barra"], fg=C["texto2"], font=F(9), anchor="w").pack(fill="x", padx=(24, 0))
        self.v_gris = tk.BooleanVar(value=False)
        ttk.Checkbutton(c, text="Pasar imágenes a escala de grises (reduce aún más)",
                        variable=self.v_gris).pack(anchor="w", pady=(12, 0))
        self.resultado = tk.Label(c, text="", bg=C["barra"], fg=C["texto"], font=F(11, "bold"), justify="left", anchor="w")
        self.resultado.pack(fill="x", pady=(16, 0))
        self.barra = ttk.Progressbar(c, mode="indeterminate", length=500)
        pie = tk.Frame(self, bg=C["barra"])
        pie.pack(fill="x", padx=22, pady=16, side="bottom")
        self.btn = ui.BotonPrimario(pie, "Comprimir y guardar…", self.comprimir)
        self.btn.pack(side="right")
        ui.BotonPrimario(pie, "Cerrar", self.destroy, secundario=True).pack(side="right", padx=8)
        self.pie = pie
        self.grab_set()

    def comprimir(self):
        base = os.path.splitext(os.path.basename(self.ruta or "documento.pdf"))[0]
        ruta = filedialog.asksaveasfilename(parent=self, title="Guardar PDF comprimido", defaultextension=".pdf",
                                            initialfile=f"{base}_comprimido.pdf", filetypes=[("PDF", "*.pdf")],
                                            initialdir=os.path.dirname(self.ruta) if self.ruta else None)
        if not ruta:
            return
        if self.ruta and os.path.normcase(os.path.abspath(ruta)) == os.path.normcase(os.path.abspath(self.ruta)):
            messagebox.showinfo(APP, "Guárdalo con otro nombre para conservar el original.", parent=self)
            return
        nivel, gris = self.v_nivel.get(), self.v_gris.get()
        datos = self.doc.tobytes()
        res = {}
        self.barra.pack(fill="x", pady=(10, 0), in_=self.resultado.master)
        self.barra.start(12)
        self.resultado.configure(text="Comprimiendo…", fg=C["texto2"])

        def trabajo():
            try:
                with pymupdf.open("pdf", datos) as d:
                    res["tam"] = P.comprimir(d, ruta, nivel, gris)
            except Exception as ex:
                res["error"] = ex
            self.after(0, fin)

        def fin():
            if not self.winfo_exists():
                return
            self.barra.stop()
            self.barra.pack_forget()
            if "error" in res:
                self.resultado.configure(text=f"No se pudo comprimir: {res['error']}", fg=C["bad"])
                return
            nuevo = res["tam"]
            ahorro = (1 - nuevo / self.tam_orig) * 100 if self.tam_orig else 0
            self.salida = ruta
            if ahorro < 3:
                self.resultado.configure(text=f"Este PDF ya estaba optimizado ({P.tam_legible(nuevo)}).\n"
                                              "Prueba «Máxima» o escala de grises.", fg=C["texto"])
            else:
                self.resultado.configure(text=f"{P.tam_legible(self.tam_orig)}  →  {P.tam_legible(nuevo)}"
                                              f"   (−{ahorro:.0f} %)", fg=C["ok"])
            if not getattr(self, "_botones_fin", False):
                self._botones_fin = True
                if self.al_abrir:
                    ui.BotonPrimario(self.pie, "Abrir", lambda: (self.destroy(), self.al_abrir(self.salida)),
                                     secundario=True).pack(side="left")
                ui.BotonPrimario(self.pie, "Mostrar en carpeta", self._carpeta, secundario=True).pack(side="left", padx=8)

        threading.Thread(target=trabajo, daemon=True).start()

    def _carpeta(self):
        if not self.salida:
            return
        try:
            if sys.platform.startswith("win"):
                import subprocess
                subprocess.Popen(["explorer", "/select,", os.path.normpath(self.salida)])
            else:
                os.system(f'xdg-open "{os.path.dirname(self.salida)}"')
        except Exception:
            pass


# ====================================================================== apariencia (temas de color)
class VentanaTemas(_Base):
    """Elige entre varios temas de color con una vista previa de cada uno."""
    AN, AL = 184, 112

    def __init__(self, padre, actual, al_aplicar):
        super().__init__(padre, "Apariencia", "Elige los colores del programa · se aplican al reiniciarlo",
                         "1240x600")
        self.al_aplicar = al_aplicar
        self.elegido = tk.StringVar(value=actual)
        pie = tk.Frame(self, bg=C["barra"])
        pie.pack(fill="x", side="bottom", padx=22, pady=14)              # siempre visible
        ui.BotonPrimario(pie, "Aplicar y reiniciar", self._aplicar).pack(side="right")
        ui.BotonPrimario(pie, "Cancelar", self.destroy, secundario=True).pack(side="right", padx=8)
        self.lbl = tk.Label(pie, text="", bg=C["barra"], fg=C["texto2"], font=F(10))
        self.lbl.pack(side="left")
        tk.Frame(self, bg=C["borde"], height=1).pack(fill="x", side="bottom")

        lienzo = tk.Canvas(self, bg=C["barra"], highlightthickness=0)
        sb = ttk.Scrollbar(self, orient="vertical", command=lienzo.yview)
        lienzo.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        lienzo.pack(fill="both", expand=True, padx=(18, 0), pady=4)
        cuerpo = tk.Frame(lienzo, bg=C["barra"])
        lienzo.create_window(0, 0, window=cuerpo, anchor="nw")
        cuerpo.bind("<Configure>", lambda e: lienzo.configure(scrollregion=lienzo.bbox("all")))
        lienzo.bind_all("<MouseWheel>", lambda e: lienzo.yview_scroll(-e.delta // 120, "units"), add="+")
        self.update_idletasks()
        cols = max(3, (self.winfo_width() - 60) // (self.AN + 16 + 4))
        claros = [k for k, t in ui.TEMAS.items() if not t[1]]
        oscuros = [k for k, t in ui.TEMAS.items() if t[1]]
        fila = 0
        for titulo, claves in (("AUTOMÁTICOS", ["auto", "hora"]), ("CLAROS", claros), ("OSCUROS", oscuros)):
            tk.Label(cuerpo, text=titulo, bg=C["barra"], fg=C["texto3"], font=F(9, "bold"),
                     anchor="w").grid(row=fila, column=0, columnspan=cols, sticky="w", pady=(8, 2))
            fila += 1
            for i, clave in enumerate(claves):
                self._tarjeta(cuerpo, clave).grid(row=fila + i // cols, column=i % cols, padx=6, pady=6, sticky="nw")
            fila += (len(claves) + cols - 1) // cols
        self.elegido.trace_add("write", lambda *a: self._marcar())
        self._marcar()
        self.bind("<Destroy>", lambda e: e.widget is self and self.unbind_all("<MouseWheel>"))
        self.grab_set()

    def _tarjeta(self, padre, clave):
        if clave == "hora":
            return self._tarjeta_hora(padre)
        if clave == "auto":
            nombre = "Como Windows (claro u oscuro)"
            P = ui.paleta_de("oscuro" if ui.windows_en_oscuro() else "claro")[0]
        else:
            nombre = ui.TEMAS[clave][0]
            P = ui.paleta_de(clave)[0]
        f = tk.Frame(padre, bg=C["barra"])
        cv = tk.Canvas(f, width=self.AN, height=self.AL, highlightthickness=2, bd=0, cursor="hand2",
                       bg=P["app"], highlightbackground=C["borde"])
        cv.pack()
        a, h = self.AN, self.AL
        for x in range(0, a, 12):                                       # cuadrícula
            cv.create_line(x, 22, x, h, fill=P["cuadro"])
        for y in range(22, h, 12):
            cv.create_line(0, y, a, y, fill=P["cuadro"])
        cv.create_rectangle(0, 0, a, 22, fill=P["barra"], outline=P["borde"])          # barra superior
        cv.create_rectangle(8, 6, 22, 16, fill=P["goma"], outline="")
        cv.create_rectangle(28, 8, 64, 13, fill=P["texto"], outline="")
        cv.create_rectangle(72, 5, 112, 17, fill=P["goma2"], outline="")              # pestaña
        cv.create_rectangle(0, 22, 18, h, fill=P["barra"], outline=P["borde"])         # riel
        for y in (32, 46, 60):
            cv.create_rectangle(5, y, 13, y + 8, fill=P["texto2"], outline="")
        cv.create_rectangle(5, 74, 13, 82, fill=P["goma"], outline="")
        cv.create_rectangle(44, 30, 128, h - 6, fill="#FFFFFF", outline=P["sombra"])  # página
        for i, y in enumerate(range(40, h - 14, 9)):
            cv.create_rectangle(52, y, 120 - (i % 3) * 14, y + 3, fill="#C9CCD4", outline="")
        cv.create_rectangle(138, 30, a - 6, h - 6, fill=P["panel"], outline=P["borde"])  # panel derecho
        for y in (38, 54, 70):
            cv.create_rectangle(144, y, 154, y + 10, fill=P["goma2"], outline="")
            cv.create_rectangle(158, y + 2, a - 12, y + 6, fill=P["texto"], outline="")
        cv.create_rectangle(144, h - 24, a - 12, h - 12, fill=P["goma"], outline="")   # botón
        tk.Label(f, text=nombre, bg=C["barra"], fg=C["texto"], font=F(10)).pack(anchor="w", pady=(4, 0))
        for w in (cv, f):
            w.bind("<Button-1>", lambda e, k=clave: self.elegido.set(k))
        cv.bind("<Double-Button-1>", lambda e, k=clave: (self.elegido.set(k), self._aplicar()))
        f._cv, f._clave = cv, clave
        self._tarjetas = getattr(self, "_tarjetas", []) + [f]
        return f

    def _tarjeta_hora(self, padre):
        """Vista previa partida: mitad de día (sol) y mitad de noche (luna)."""
        cfg = getattr(self.master, "cfg", {}) or {}
        dia = ui.paleta_de(cfg.get("tema_dia", "claro"))[0]
        noche = ui.paleta_de(cfg.get("tema_noche", "oscuro"))[0]
        f = tk.Frame(padre, bg=C["barra"])
        a, h = self.AN, self.AL
        cv = tk.Canvas(f, width=a, height=h, highlightthickness=2, bd=0, cursor="hand2", bg=dia["app"],
                       highlightbackground=C["borde"])
        cv.pack()
        cv.create_polygon(a * 0.55, 0, a, 0, a, h, a * 0.35, h, fill=noche["app"], outline="")
        cv.create_oval(22, 20, 52, 50, fill="#FFC53D", outline="")                       # sol
        for x, y in ((37, 10), (37, 60), (12, 35), (62, 35)):
            cv.create_line(37, 35, x, y, fill="#FFC53D", width=2)
        cv.create_oval(22, 20, 52, 50, fill="#FFC53D", outline="")
        cv.create_oval(a - 60, 22, a - 30, 52, fill="#E8ECF7", outline="")            # luna
        cv.create_oval(a - 50, 16, a - 22, 46, fill=noche["app"], outline="")
        cv.create_rectangle(14, h - 34, a * 0.42, h - 12, fill=dia["goma"], outline="")
        cv.create_rectangle(a * 0.6, h - 34, a - 14, h - 12, fill=noche["goma"], outline="")
        tk.Label(f, text="Según la hora (día / noche)", bg=C["barra"], fg=C["texto"], font=F(10),
                 wraplength=a, justify="left").pack(anchor="w", pady=(4, 0))
        tk.Label(f, text="Claro de 7 a 19 h, oscuro de noche", bg=C["barra"], fg=C["texto2"],
                 font=F(9), wraplength=a, justify="left").pack(anchor="w")
        for w in (cv, f):
            w.bind("<Button-1>", lambda e: self.elegido.set("hora"))
        cv.bind("<Double-Button-1>", lambda e: (self.elegido.set("hora"), self._aplicar()))
        f._cv, f._clave = cv, "hora"
        self._tarjetas = getattr(self, "_tarjetas", []) + [f]
        return f

    def _marcar(self):
        for f in self._tarjetas:
            sel = f._clave == self.elegido.get()
            f._cv.configure(highlightbackground=C["goma"] if sel else C["borde"], highlightthickness=3 if sel else 2)
        k = self.elegido.get()
        nombre = {"auto": "Como Windows", "hora": "Según la hora"}.get(k) or ui.TEMAS.get(k, ("?",))[0]
        self.lbl.config(text="Elegido: " + nombre)

    def _aplicar(self):
        clave = self.elegido.get()
        self.destroy()
        self.al_aplicar(clave)


# ====================================================================== Word e imágenes a PDF
class VentanaConvertir(_Base):
    """Lista de archivos (Word, imágenes o PDF) que se convierten y se unen en un PDF, en el orden elegido."""

    def __init__(self, padre, rutas=None, al_crear=None, cfg=None):
        import convertir as CV
        cfg = cfg or {}
        self.CV = CV
        super().__init__(padre, "Word e imágenes a PDF",
                         "Agrega documentos de Word, fotos o imágenes (y PDF). Se unen en el orden de la lista.",
                         "900x620")
        self.minsize(760, 520)
        self.al_crear = al_crear
        self.rutas = []

        barra = tk.Frame(self, bg=C["barra"], padx=22, pady=10)
        barra.pack(fill="x")
        ui.BotonPrimario(barra, "+ Agregar archivos", self.agregar).pack(side="left")
        for texto, cmd in (("▲ Subir", lambda: self._mover(-1)), ("▼ Bajar", lambda: self._mover(1)),
                           ("Quitar", self._quitar), ("Ordenar por nombre", self._ordenar)):
            ttk.Button(barra, text=texto, command=cmd).pack(side="left", padx=(8, 0))

        fuera = tk.Frame(self, bg=C["barra"], padx=22)
        fuera.pack(fill="both", expand=True)
        marco, cuerpo = ui.marco_tabla(fuera)
        marco.pack(fill="both", expand=True)
        cols = ("tipo", "nombre", "carpeta")
        self.lista = ttk.Treeview(cuerpo, columns=cols, show="headings", selectmode="extended")
        for c, t, w in (("tipo", "Tipo", 90), ("nombre", "Archivo", 340), ("carpeta", "Carpeta", 300)):
            self.lista.heading(c, text=t)
            self.lista.column(c, width=w, anchor="w", stretch=(c != "tipo"))
        sb = ttk.Scrollbar(cuerpo, orient="vertical", command=self.lista.yview)
        self.lista.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.lista.pack(fill="both", expand=True)
        self.lista.bind("<Delete>", lambda e: self._quitar())
        self.vacio = ui.ilustracion(cuerpo, "lista", "Agrega archivos con el botón de arriba",
                                    "Word (.docx, .doc, .rtf), fotos (.jpg, .png, .heic) o PDF.\n"
                                    "También puedes arrastrarlos aquí.", bg=C["campo"])

        op = tk.Frame(self, bg=C["barra"], padx=22, pady=8)
        op.pack(fill="x")
        tk.Label(op, text="Hoja para las imágenes:", bg=C["barra"], fg=C["texto2"], font=F(10)).pack(side="left")
        self.v_papel = tk.StringVar(value=cfg.get("conv_papel", "Carta"))
        ttk.Combobox(op, textvariable=self.v_papel, state="readonly", width=20,
                     values=["Carta", "Oficio", "A4", "Tamaño de la imagen"]).pack(side="left", padx=(6, 18))
        tk.Label(op, text="Margen (mm):", bg=C["barra"], fg=C["texto2"], font=F(10)).pack(side="left")
        self.v_margen = tk.IntVar(value=int(cfg.get("conv_margen", 5)))
        ttk.Spinbox(op, from_=0, to=30, textvariable=self.v_margen, width=5).pack(side="left", padx=6)
        motor = CV.motor_word()
        tk.Label(self, text=f"Word se convierte con: {motor[1]}", bg=C["barra"],
                 fg=C["ok"] if motor[0] == "word" else C["texto2"], font=F(9), anchor="w").pack(fill="x", padx=22)

        pie = tk.Frame(self, bg=C["barra"], padx=22, pady=12)
        pie.pack(fill="x", side="bottom")
        self.lbl = tk.Label(pie, text="", bg=C["barra"], fg=C["texto2"], font=F(10))
        self.lbl.pack(side="left")
        self.btn = ui.BotonPrimario(pie, "Crear PDF", self.crear)
        self.btn.pack(side="right")
        ui.BotonPrimario(pie, "Cancelar", self.destroy, secundario=True).pack(side="right", padx=8)
        self._ocupado = False
        if rutas:
            self._agregar(rutas)
        self._refrescar()

    def agregar(self):
        tipos = " ".join("*" + e for e in self.CV.EXT_WORD + self.CV.EXT_IMAGEN + (".pdf",))
        rutas = filedialog.askopenfilenames(parent=self, title="Elige archivos para convertir",
                                            filetypes=[("Word, imágenes y PDF", tipos),
                                                       ("Word", " ".join("*" + e for e in self.CV.EXT_WORD)),
                                                       ("Imágenes", " ".join("*" + e for e in self.CV.EXT_IMAGEN)),
                                                       ("Todos", "*.*")])
        if rutas:
            self._agregar(rutas)

    def _agregar(self, rutas):
        for r in rutas:
            if self.CV.tipo_de(r):
                self.rutas.append(os.path.abspath(r))
        self._refrescar()

    def _refrescar(self, seleccion=()):
        self.lista.delete(*self.lista.get_children())
        nombres = {"word": "Word", "imagen": "Imagen", "pdf": "PDF"}
        for i, r in enumerate(self.rutas):
            self.lista.insert("", "end", iid=str(i), values=(nombres[self.CV.tipo_de(r)], os.path.basename(r),
                                                             os.path.dirname(r)))
        for i in seleccion:
            self.lista.selection_add(str(i))
        if self.rutas:
            self.vacio.place_forget()
        else:
            self.vacio.place(relx=0.5, rely=0.5, anchor="center")
        n = len(self.rutas)
        self.lbl.config(text=f"{n} archivo(s) → 1 PDF" if n else "")

    def _sel(self):
        return sorted(int(i) for i in self.lista.selection())

    def _mover(self, d):
        sel = self._sel()
        if not sel:
            return
        orden = sel if d < 0 else sel[::-1]
        nuevos = []
        for i in orden:
            j = i + d
            if 0 <= j < len(self.rutas) and j not in nuevos:
                self.rutas[i], self.rutas[j] = self.rutas[j], self.rutas[i]
                nuevos.append(j)
            else:
                nuevos.append(i)
        self._refrescar(nuevos)

    def _quitar(self):
        for i in reversed(self._sel()):
            del self.rutas[i]
        self._refrescar()

    def _ordenar(self):
        self.rutas.sort(key=lambda r: os.path.basename(r).lower())
        self._refrescar()

    def crear(self):
        if self._ocupado:
            return
        if not self.rutas:
            self.agregar()
            if not self.rutas:
                return
        self._ocupado = True
        self.config(cursor="watch")
        rutas = list(self.rutas)
        papel = self.v_papel.get()
        papel = papel if papel in self.CV.PAPELES else "real"
        try:
            margen = int(self.v_margen.get())
        except (tk.TclError, ValueError):
            margen = 5
        res = {}

        def avance(i, total, nombre):
            self.after(0, lambda: self.lbl.config(
                text=f"Convirtiendo {min(i + 1, total)}/{total}: {nombre}" if nombre else "Uniendo…"))

        def tarea():
            try:
                doc, avisos = self.CV.convertir_lista(rutas, papel, margen, avance)
                res["datos"], res["avisos"] = doc.tobytes(garbage=3, deflate=True), avisos
                doc.close()
            except Exception as ex:
                res["error"] = ex
            self.after(0, fin)

        def fin():
            self._ocupado = False
            self.config(cursor="")
            if "error" in res:
                self.lbl.config(text="")
                messagebox.showerror(APP, f"No se pudo convertir:\n{res['error']}", parent=self)
                return
            doc = pymupdf.open("pdf", res["datos"])
            if len(doc) == 0:
                messagebox.showerror(APP, "No se pudo convertir ningún archivo:\n\n" + "\n".join(res["avisos"]),
                                     parent=self)
                self.lbl.config(text="")
                return
            nombre = os.path.splitext(os.path.basename(rutas[0]))[0] if len(rutas) == 1 else None
            self.destroy()
            if self.al_crear:
                self.al_crear(doc, nombre, res["avisos"])

        threading.Thread(target=tarea, daemon=True).start()


# ====================================================================== lista de archivos (común)
class _ListaArchivos(tk.Frame):
    """Lista ordenable de archivos (Word, imágenes, PDF) con botones Agregar/Subir/Bajar/Quitar."""

    def __init__(self, padre, rutas=None, al_cambiar=None, tipos=("word", "imagen", "pdf")):
        import convertir as CV
        super().__init__(padre, bg=C["barra"])
        self.CV, self.al_cambiar, self.tipos = CV, al_cambiar, tipos
        self.rutas = []
        barra = tk.Frame(self, bg=C["barra"], pady=8)
        barra.pack(fill="x")
        ui.BotonPrimario(barra, "+ Agregar archivos", self.agregar).pack(side="left")
        for texto, cmd in (("▲ Subir", lambda: self._mover(-1)), ("▼ Bajar", lambda: self._mover(1)),
                           ("Quitar", self._quitar), ("Ordenar por nombre", self._ordenar)):
            ttk.Button(barra, text=texto, command=cmd).pack(side="left", padx=(8, 0))
        marco, caja = ui.marco_tabla(self)
        marco.pack(fill="both", expand=True)
        self.lista = ttk.Treeview(caja, columns=("n", "tipo", "nombre", "carpeta"), show="headings",
                                  selectmode="extended")
        for c, t, w in (("n", "#", 40), ("tipo", "Tipo", 80), ("nombre", "Archivo", 320), ("carpeta", "Carpeta", 300)):
            self.lista.heading(c, text=t)
            self.lista.column(c, width=w, anchor="w", stretch=c in ("nombre", "carpeta"))
        sb = ttk.Scrollbar(caja, orient="vertical", command=self.lista.yview)
        self.lista.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.lista.pack(fill="both", expand=True)
        self.lista.bind("<Delete>", lambda e: self._quitar())
        self.vacio = ui.ilustracion(caja, "lista", "Agrega archivos con el botón de arriba",
                                    "PDF, Word y fotos o imágenes, en el orden que quieras.", bg=C["campo"])
        if rutas:
            self.agregar_rutas(rutas)
        self._refrescar()

    def agregar(self):
        CV = self.CV
        ext = ((".pdf",) if "pdf" in self.tipos else ()) + (CV.EXT_WORD if "word" in self.tipos else ()) + \
              (CV.EXT_IMAGEN if "imagen" in self.tipos else ())
        rutas = filedialog.askopenfilenames(parent=self, title="Elige los archivos",
                                            filetypes=[("Archivos compatibles", " ".join("*" + e for e in ext)),
                                                       ("Todos", "*.*")])
        if rutas:
            self.agregar_rutas(rutas)

    def agregar_rutas(self, rutas):
        for r in rutas:
            if self.CV.tipo_de(r) in self.tipos:
                self.rutas.append(os.path.abspath(r))
        self._refrescar()

    def _refrescar(self, seleccion=()):
        self.lista.delete(*self.lista.get_children())
        nombres = {"word": "Word", "imagen": "Imagen", "pdf": "PDF"}
        for i, r in enumerate(self.rutas):
            self.lista.insert("", "end", iid=str(i), values=(i + 1, nombres[self.CV.tipo_de(r)],
                                                             os.path.basename(r), os.path.dirname(r)))
        for i in seleccion:
            self.lista.selection_add(str(i))
        if self.rutas:
            self.vacio.place_forget()
        else:
            self.vacio.place(relx=0.5, rely=0.5, anchor="center")
        if self.al_cambiar:
            self.al_cambiar()

    def _sel(self):
        return sorted(int(i) for i in self.lista.selection())

    def _mover(self, d):
        sel = self._sel()
        nuevos = []
        for i in (sel if d < 0 else sel[::-1]):
            j = i + d
            if 0 <= j < len(self.rutas) and j not in nuevos:
                self.rutas[i], self.rutas[j] = self.rutas[j], self.rutas[i]
                nuevos.append(j)
            else:
                nuevos.append(i)
        self._refrescar(nuevos)

    def _quitar(self):
        for i in reversed(self._sel()):
            del self.rutas[i]
        self._refrescar()

    def _ordenar(self):
        self.rutas.sort(key=lambda r: os.path.basename(r).lower())
        self._refrescar()


def _abrir_como_pdf(ruta):
    """Abre un PDF, o convierte Word / imagen a PDF en memoria."""
    import convertir as CV
    if CV.tipo_de(ruta) == "pdf":
        doc = pymupdf.open(ruta)
        if doc.needs_pass:
            doc.close()
            raise RuntimeError("está protegido con contraseña")
        return doc
    doc, avisos = CV.convertir_lista([ruta])
    if not len(doc):
        raise RuntimeError(avisos[0] if avisos else "no se pudo convertir")
    return doc


# ====================================================================== imprimir varios archivos
class VentanaLote(_Base):
    """Imprimir varios archivos: con una impresora o repartidos entre varias a la vez."""

    def __init__(self, padre, rutas=None, cfg=None):
        super().__init__(padre, "Imprimir varios archivos",
                         "Elige las opciones una sola vez y se imprimen todos, en el orden de la lista.", "980x720")
        self.minsize(820, 600)
        self.cfg = cfg or {}
        self.op = None
        self.devmode = self.devmode_bn = None
        self._ocupado = False
        self._cancelado = False

        pie = tk.Frame(self, bg=C["barra"], padx=22, pady=12)
        pie.pack(fill="x", side="bottom")
        self.lbl = tk.Label(pie, text="", bg=C["barra"], fg=C["texto2"], font=F(10), anchor="w")
        self.lbl.pack(side="left", fill="x", expand=True)
        self.btn = ui.BotonPrimario(pie, "Imprimir todo", self.imprimir)
        self.btn.pack(side="right")
        ui.BotonPrimario(pie, "Cancelar", self._cancelar, secundario=True).pack(side="right", padx=8)

        # --- reparto entre impresoras
        self.f_rep = tk.Frame(self, bg=C["suave"], padx=16, pady=10)
        self.f_rep.pack(fill="x", padx=22, pady=(8, 0), side="bottom")
        self.v_rep = tk.BooleanVar(value=False)
        cab = tk.Frame(self.f_rep, bg=C["suave"])
        cab.pack(fill="x")
        ttk.Checkbutton(cab, text="Repartir entre varias impresoras (imprimen al mismo tiempo)",
                        variable=self.v_rep, command=self._mostrar_reparto).pack(side="left")
        self.v_modo_rep = tk.StringVar(value=imp_modos()["equilibrado"])
        self.cb_modo_rep = ttk.Combobox(cab, textvariable=self.v_modo_rep, values=list(imp_modos().values()),
                                        state="readonly", width=58)
        self.f_imps = tk.Frame(self.f_rep, bg=C["suave"])
        self._filas_imp = {}

        # --- opciones
        caja = tk.Frame(self, bg=C["suave"], padx=16, pady=10)
        caja.pack(fill="x", padx=22, pady=(10, 0), side="bottom")
        tk.Label(caja, text="Opciones de impresión", bg=C["suave"], fg=C["texto"], font=F(10, "bold"),
                 anchor="w").pack(side="left")
        self.lbl_op = tk.Label(caja, text="Todavía no eliges impresora ni opciones.", bg=C["suave"],
                               fg=C["texto2"], font=F(10), anchor="w", justify="left")
        self.lbl_op.pack(side="left", padx=12, fill="x", expand=True)
        ui.BotonPrimario(caja, "Elegir opciones…", self.elegir_opciones, secundario=True).pack(side="right")

        cuerpo = tk.Frame(self, bg=C["barra"], padx=22)
        cuerpo.pack(fill="both", expand=True)
        self.lista = _ListaArchivos(cuerpo, rutas, al_cambiar=self._estado)
        self.lista.pack(fill="both", expand=True)
        self._estado()
        for sec in ("<Control-p>", "<Control-P>"):
            self.bind(sec, lambda e: (self.imprimir(), "break")[1])

    # ------------------------------------------------------------------ reparto
    def _impresoras(self):
        import pdf_impresion as imp
        if not hasattr(self, "_lista_imps"):
            try:
                self._lista_imps = imp.listar_impresoras()[0] if imp.hay_impresion_directa() else []
            except Exception:
                self._lista_imps = []
        return self._lista_imps

    def _mostrar_reparto(self):
        if not self.v_rep.get():
            self.cb_modo_rep.pack_forget()
            self.f_imps.pack_forget()
            return
        nombres = self._impresoras()
        if len(nombres) < 2:
            self.v_rep.set(False)
            messagebox.showinfo(APP, "Para repartir se necesitan al menos dos impresoras instaladas.", parent=self)
            return
        self.cb_modo_rep.pack(side="right")
        self.f_imps.pack(fill="x", pady=(8, 0))
        if not self._filas_imp:
            import pdf_impresion as imp
            marcadas = set(self.cfg.get("impresoras_reparto", [])) or set(nombres)
            for k, n in enumerate(nombres):
                usar = tk.BooleanVar(value=n in marcadas)
                modo = tk.StringVar(value="Blanco y negro" if imp.solo_bn(n) else "Color")
                ttk.Checkbutton(self.f_imps, text=n, variable=usar).grid(row=k // 2, column=(k % 2) * 2, sticky="w",
                                                                       padx=(0, 6), pady=2)
                ttk.Combobox(self.f_imps, textvariable=modo, values=["Color", "Blanco y negro"], state="readonly",
                             width=15).grid(row=k // 2, column=(k % 2) * 2 + 1, sticky="w", padx=(0, 26), pady=2)
                self._filas_imp[n] = (usar, modo)

    def _elegidas(self):
        return [(n, m.get() == "Blanco y negro") for n, (u, m) in self._filas_imp.items() if u.get()]

    # ------------------------------------------------------------------ comunes
    def _estado(self):
        if hasattr(self, "lbl") and hasattr(self, "lista") and not self._ocupado:
            n = len(self.lista.rutas)
            self.lbl.config(text=f"{n} archivo(s)" if n else "")

    def elegir_opciones(self):
        if not self.lista.rutas:
            self.lista.agregar()
            if not self.lista.rutas:
                return
        from ventana_imprimir import VentanaImprimir
        try:
            doc = _abrir_como_pdf(self.lista.rutas[0])
        except Exception as ex:
            messagebox.showerror(APP, f"No se pudo abrir {os.path.basename(self.lista.rutas[0])}:\n{ex}", parent=self)
            return
        self._doc_muestra = doc
        v = VentanaImprimir(self.master, doc, 0, os.path.basename(self.lista.rutas[0]), al_elegir=self._opciones)
        v.grab_set()

    def _opciones(self, op, devmode, devmode_bn):
        self.op, self.devmode, self.devmode_bn = op, devmode, devmode_bn
        color = {"color": "a color", "bn": "en blanco y negro", "auto": "color automático",
                 "rangos": "color por rangos"}[op.modo_color]
        doble = {"no": "una cara", "largo": "doble cara", "corto": "doble cara (borde corto)"}.get(op.duplex, "")
        diseno = {"normal": "", "nup": f" · {op.por_hoja} por hoja", "libro": " · libro 2 en 1",
                  "folleto": " · folleto", "poster": " · póster"}.get(op.modo, "")
        texto = f"{op.impresora} · {op.copias} copia(s) · {color} · {doble}{diseno}"
        if op.impresora_bn:
            texto += f"\nBlanco y negro en: {op.impresora_bn}"
        self.lbl_op.config(text=texto, fg=C["texto"])
        self.lift()

    def _cancelar(self):
        if self._ocupado:
            self._cancelado = True
            self.lbl.config(text="Cancelando después del archivo actual…")
        else:
            self.destroy()

    def _aviso(self, texto):
        def poner():
            if not self.winfo_exists():
                return
            self.lbl.config(text=texto)
            anim = getattr(self, "_anim", None)
            if anim is not None and anim.winfo_exists():
                anim.progreso(texto if len(texto) < 60 else texto[:58] + "…")
        self.after(0, poner)

    # ------------------------------------------------------------------ imprimir
    def imprimir(self):
        if self._ocupado:
            return
        if not self.lista.rutas:
            self.lista.agregar()
            return
        if self.op is None:
            self.elegir_opciones()
            return
        if self.v_rep.get():
            elegidas = self._elegidas()
            if len(elegidas) < 2:
                messagebox.showinfo(APP, "Marca al menos dos impresoras para repartir.", parent=self)
                return
            self._preparar_reparto(elegidas)
            return
        self._guia = None
        self._enviar([(self.op.impresora, None, k) for k in range(len(self.lista.rutas))], None)

    def _preparar_reparto(self, elegidas):
        """Cuenta las hojas (y si llevan color) de cada archivo, reparte y muestra el plan."""
        import copy
        import papeleria
        import pdf_impresion as imp
        self._ocupado = True
        self.config(cursor="watch")
        rutas, op_base = list(self.lista.rutas), self.op
        clave_modo = next(k for k, v in imp.MODOS_REPARTO.items() if v == self.v_modo_rep.get())
        sens = "cualquiera" if self.cfg.get("sensibilidad_color") == "cualquiera" else "detalles"
        datos, errores = [], []

        def tarea():
            for k, ruta in enumerate(rutas):
                self._aviso(f"Contando hojas {k + 1}/{len(rutas)}: {os.path.basename(ruta)}")
                try:
                    doc = _abrir_como_pdf(ruta)
                    op = copy.copy(op_base)
                    op.pagina_actual = 0
                    trabajo = imp.armar_trabajo(doc, op)
                    hojas = len(trabajo) * max(1, int(op.copias or 1))
                    trabajo.close()
                    color = False
                    if clave_modo == "color":
                        color = any(papeleria.analizar_pagina(p, sens)["color"] for p in doc)
                    doc.close()
                    datos.append((k, hojas, color))
                except Exception as ex:
                    errores.append(f"{os.path.basename(ruta)}: {ex}")
            self.after(0, fin)

        def fin():
            self._ocupado = False
            if not self.winfo_exists():
                return
            self.config(cursor="")
            plan = imp.repartir_archivos(datos, elegidas, clave_modo)
            hojas = {k: h for k, h, _ in datos}
            modos = dict(elegidas)
            VentanaPlanReparto(self, rutas, plan, hojas, modos, errores,
                               al_confirmar=lambda: self._enviar(
                                   [(n, modos[n], k) for n, k in imp.orden_de_envio(plan)], plan))

        threading.Thread(target=tarea, daemon=True).start()

    def _enviar(self, envios, plan):
        """envios: [(impresora, es_bn o None, índice de archivo)] en el orden en que se mandan."""
        import copy
        import papeleria
        import pdf_impresion as imp
        self._ocupado, self._cancelado = True, False
        self.config(cursor="watch")
        rutas, op_base = list(self.lista.rutas), self.op
        sens = "cualquiera" if self.cfg.get("sensibilidad_color") == "cualquiera" else "detalles"
        errores, hechos, hojas = [], [0], {"hojas_color": 0, "hojas_bn": 0}
        guia = getattr(self, "_guia", None)
        self._anim = ui.AnimacionImpresion(self, f"Mandando {len(envios)} archivo(s)…")

        def tarea():
            for paso, (impresora, es_bn, k) in enumerate(envios):
                if self._cancelado:
                    break
                ruta = rutas[k]
                nombre = os.path.basename(ruta)
                aviso = f"{paso + 1}/{len(envios)}: {nombre}" + (f" → {impresora}" if plan else "")
                self._aviso(aviso)
                try:
                    doc = _abrir_como_pdf(ruta)
                    op = copy.copy(op_base)
                    op.pagina_actual = 0
                    devmode, devmode_bn = self.devmode, self.devmode_bn
                    if plan is not None:                 # reparto: cada archivo completo a una impresora
                        op.impresora, op.impresora_bn = impresora, None
                        devmode_bn = None
                        if impresora != op_base.impresora:
                            devmode = None                # las «Propiedades» elegidas son de otra impresora
                        if es_bn:
                            op.modo_color = "bn"
                    if op.modo_color == "auto":
                        op.auto_bn = {i for i, p in enumerate(doc) if not papeleria.analizar_pagina(p, sens)["color"]}
                    trabajo = imp.armar_trabajo(doc, op)
                    imp.imprimir_windows(trabajo, op, titulo=nombre, devmode_base=devmode, devmode_bn=devmode_bn,
                                         progreso=lambda i, t, a=aviso: self._aviso(f"{a} — hoja {i}/{t}"))
                    copias = max(1, int(op.copias or 1))
                    bn = sum(1 for i in range(len(trabajo)) if imp.hoja_gris(op, i) or imp.solo_bn(op.impresora))
                    from ventana_imprimir import forma_de
                    registro = (nombre, op.impresora, (len(trabajo) - bn) * copias, bn * copias, copias,
                                ("Reparto · " if plan is not None else "Varios · ") + forma_de(op))
                    self.master.after(0, lambda r=registro: __import__("estadisticas").registrar_impresion(*r))
                    trabajo.close()
                    doc.close()
                    hechos[0] += 1
                    if guia is not None:
                        self.after(0, lambda g=guia, k=k: g.winfo_exists() and g.marcar(k, True))
                except Exception as ex:
                    errores.append(f"{nombre}: {ex}")
                    if guia is not None:
                        self.after(0, lambda g=guia, k=k: g.winfo_exists() and g.marcar(k, False))
            self.after(0, fin)

        def fin():
            try:
                if getattr(self.master, "vista_actual", "") == "inicio":
                    self.master._llenar_ticket()
            except Exception:
                pass
            self._ocupado = False
            if not self.winfo_exists():
                return
            self.config(cursor="")
            texto = f"✓ Enviados a la impresora: {hechos[0]} de {len(envios)} archivo(s)"
            anim, self._anim = getattr(self, "_anim", None), None
            if errores or self._cancelado:
                if anim is not None and anim.winfo_exists():
                    anim.quitar()
                if errores:
                    messagebox.showwarning(APP, texto + "\n\nNo se imprimieron:\n" + "\n".join(errores),
                                           parent=self)
                self.lbl.config(text=texto)
                return

            def cerrar():
                if anim is not None and anim.winfo_exists():
                    anim.quitar()
                try:
                    self.master.aviso(texto)
                except Exception:
                    pass
                if not self.winfo_exists():
                    return
                if self.cfg.get("cerrar_al_imprimir", True):
                    self.destroy()
                else:
                    self.lbl.config(text=texto)
            if self.cfg.get("sonido_imprimir", True):
                ui.sonido_listo()
            if anim is not None and anim.winfo_exists():
                anim.terminar(f"¡Listo! {hechos[0]} archivo(s) enviados", al_final=cerrar)
            else:
                cerrar()

        threading.Thread(target=tarea, daemon=True).start()


def imp_modos():
    import pdf_impresion as imp
    return imp.MODOS_REPARTO


class VentanaPlanReparto(_Base):
    """Ticket con qué archivo va a cada impresora; sirve de guía para juntar las hojas."""

    def __init__(self, lote, rutas, plan, hojas, modos, errores, al_confirmar):
        super().__init__(lote.master, "Reparto entre impresoras",
                         "Así se van a repartir. Esta ventana sirve de guía para juntar las hojas.", "760x620")
        self.lote, self.al_confirmar = lote, al_confirmar
        self.marcas = {}
        pie = tk.Frame(self, bg=C["barra"], padx=22, pady=12)
        pie.pack(fill="x", side="bottom")
        self.btn = ui.BotonPrimario(pie, "Imprimir ahora", self._confirmar)
        self.btn.pack(side="right")
        self.btn_cancelar = ui.BotonPrimario(pie, "Cancelar", self.destroy, secundario=True)
        self.btn_cancelar.pack(side="right", padx=8)
        total = sum(hojas.values())
        tk.Label(pie, text=f"{len(hojas)} archivo(s) · {total} hoja(s) en total", bg=C["barra"], fg=C["texto2"],
                 font=F(10)).pack(side="left")

        cv = tk.Canvas(self, bg=C["barra"], highlightthickness=0)
        sb = ttk.Scrollbar(self, orient="vertical", command=cv.yview)
        cv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        cv.pack(fill="both", expand=True, padx=(22, 0))
        cuerpo = tk.Frame(cv, bg=C["barra"])
        cv.create_window(0, 0, window=cuerpo, anchor="nw")
        cuerpo.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))
        col = 0
        for n, ids in plan.items():
            if not ids:
                continue
            t = ui.Ticket(cuerpo)
            t.grid(row=col // 2, column=col % 2, padx=(0, 16), pady=(4, 14), sticky="nw")
            t.cuerpo.configure(width=320)
            t.titulo(n if len(n) <= 30 else n[:28] + "…",
                     ("BLANCO Y NEGRO" if modos.get(n) else "COLOR") + f" · {sum(hojas[i] for i in ids)} hoja(s)")
            t.linea()
            for i in ids:
                nombre = os.path.basename(rutas[i])
                fila = t.renglon(f"{i + 1}. {nombre if len(nombre) <= 28 else nombre[:26] + '…'}", f"{hojas[i]} h")
                self.marcas[i] = fila.winfo_children()[1]
            col += 1
        if errores:
            tk.Label(cuerpo, text="No se pudieron preparar:\n" + "\n".join(errores), bg=C["barra"], fg=C["bad"],
                     font=F(9), justify="left", anchor="w").grid(row=col // 2 + 1, column=0, columnspan=2, sticky="w")
        self.grab_set()

    def _confirmar(self):
        self.grab_release()
        self.btn.pack_forget()
        self.btn_cancelar.pack_forget()
        ui.BotonPrimario(self.btn.master, "Cerrar", self.destroy).pack(side="right")
        self.lote._guia = self
        self.al_confirmar()

    def marcar(self, i, ok):
        lbl = self.marcas.get(i)
        if lbl is not None:
            lbl.configure(text=("✓ " if ok else "✗ ") + lbl.cget("text"), fg=C["ok"] if ok else C["bad"])


# ====================================================================== tamaño de página
class VentanaTamano(_Base):
    TAMANOS = ["Carta (21.6 × 27.9 cm)", "Oficio México (21.6 × 34 cm)", "Legal / Oficio US (21.6 × 35.6 cm)",
               "A4 (21 × 29.7 cm)", "A5 (14.8 × 21 cm)", "Doble carta / Tabloide (27.9 × 43.2 cm)"]

    def __init__(self, padre, doc, al_aplicar):
        import pdf_core
        super().__init__(padre, "Cambiar tamaño de páginas",
                         "Cada página se acomoda completa en el tamaño elegido, sin cortarse.", "560x420")
        self.resizable(False, False)
        self.doc, self.al_aplicar = doc, al_aplicar
        c = tk.Frame(self, bg=C["barra"], padx=22, pady=12)
        c.pack(fill="both", expand=True)
        tk.Label(c, text=f"Ahora: {pdf_core.resumen_tamanos(doc)}", bg=C["barra"], fg=C["texto2"], font=F(10),
                 anchor="w", wraplength=500, justify="left").grid(row=0, column=0, columnspan=2, sticky="w",
                                                                  pady=(0, 12))
        self.v_tam = tk.StringVar(value=self.TAMANOS[0])
        self.v_margen = tk.IntVar(value=0)
        self.v_cuales = tk.StringVar(value="todas")
        self.v_rango = tk.StringVar()
        tk.Label(c, text="Nuevo tamaño:", bg=C["barra"], fg=C["texto"], font=F(10)).grid(row=1, column=0, sticky="w")
        ttk.Combobox(c, textvariable=self.v_tam, values=self.TAMANOS, state="readonly", width=38).grid(
            row=1, column=1, sticky="w", pady=4)
        tk.Label(c, text="Margen (mm):", bg=C["barra"], fg=C["texto"], font=F(10)).grid(row=2, column=0, sticky="w")
        ttk.Spinbox(c, from_=0, to=30, textvariable=self.v_margen, width=6).grid(row=2, column=1, sticky="w", pady=4)
        tk.Label(c, text="Páginas:", bg=C["barra"], fg=C["texto"], font=F(10)).grid(row=3, column=0, sticky="nw",
                                                                                   pady=(6, 0))
        f = tk.Frame(c, bg=C["barra"])
        f.grid(row=3, column=1, sticky="w", pady=(6, 0))
        ttk.Radiobutton(f, text="Todas", value="todas", variable=self.v_cuales).pack(anchor="w")
        ttk.Radiobutton(f, text="Solo las que no son de ese tamaño", value="distintas",
                        variable=self.v_cuales).pack(anchor="w")
        fr = tk.Frame(f, bg=C["barra"])
        fr.pack(anchor="w")
        ttk.Radiobutton(fr, text="Rango:", value="rango", variable=self.v_cuales).pack(side="left")
        ttk.Entry(fr, textvariable=self.v_rango, width=18).pack(side="left", padx=4)
        tk.Label(c, text="Útil para dejar todo en carta antes de imprimir (por ejemplo, documentos en oficio o A4).",
                 bg=C["barra"], fg=C["texto2"], font=F(9), wraplength=500, justify="left").grid(
            row=4, column=0, columnspan=2, sticky="w", pady=(14, 0))
        pie = tk.Frame(self, bg=C["barra"], padx=22, pady=14)
        pie.pack(fill="x", side="bottom")
        ui.BotonPrimario(pie, "Aplicar", self._aplicar).pack(side="right")
        ui.BotonPrimario(pie, "Cancelar", self.destroy, secundario=True).pack(side="right", padx=8)
        self.grab_set()

    def _aplicar(self):
        import pdf_core
        import pdf_impresion as imp
        (w, h), _ = imp.PAPELES[self.v_tam.get()]
        try:
            margen = max(0, int(self.v_margen.get()))
        except (tk.TclError, ValueError):
            margen = 0
        cuales = self.v_cuales.get()
        paginas = None
        if cuales == "rango":
            try:
                paginas = pdf_core.parsear_rangos(self.v_rango.get(), len(self.doc))
            except Exception as ex:
                messagebox.showerror(APP, str(ex), parent=self)
                return
        elif cuales == "distintas":
            paginas = [p.number for p in self.doc
                       if not (abs(min(p.rect.width, p.rect.height) - w) < 3 and
                               abs(max(p.rect.width, p.rect.height) - h) < 3)]
            if not paginas:
                messagebox.showinfo(APP, "Todas las páginas ya tienen ese tamaño.", parent=self)
                return
        self.config(cursor="watch")
        self.update()
        try:
            nuevo = pdf_core.cambiar_tamano(self.doc, w, h, margen, paginas)
        except Exception as ex:
            self.config(cursor="")
            messagebox.showerror(APP, f"No se pudo cambiar el tamaño:\n{ex}", parent=self)
            return
        n = len(paginas) if paginas is not None else len(self.doc)
        self.destroy()
        self.al_aplicar(nuevo, f"{n} página(s) ahora en {self.v_tam.get().split(' (')[0]}")


# ====================================================================== contraseña
class VentanaContrasena(_Base):
    def __init__(self, padre, al_aceptar):
        super().__init__(padre, "Proteger con contraseña",
                         "Se guarda una copia que pide la contraseña para abrirse.", "480x330")
        self.resizable(False, False)
        self.al_aceptar = al_aceptar
        c = tk.Frame(self, bg=C["barra"], padx=22, pady=14)
        c.pack(fill="both", expand=True)
        self.v1, self.v2, self.ver = tk.StringVar(), tk.StringVar(), tk.BooleanVar()
        tk.Label(c, text="Contraseña:", bg=C["barra"], fg=C["texto"], font=F(10)).grid(row=0, column=0, sticky="w")
        self.e1 = ttk.Entry(c, textvariable=self.v1, show="•", width=28)
        self.e1.grid(row=0, column=1, pady=4, sticky="w")
        tk.Label(c, text="Repítela:", bg=C["barra"], fg=C["texto"], font=F(10)).grid(row=1, column=0, sticky="w")
        self.e2 = ttk.Entry(c, textvariable=self.v2, show="•", width=28)
        self.e2.grid(row=1, column=1, pady=4, sticky="w")
        ttk.Checkbutton(c, text="Mostrar", variable=self.ver, command=lambda: [
            e.configure(show="" if self.ver.get() else "•") for e in (self.e1, self.e2)]).grid(
            row=2, column=1, sticky="w")
        tk.Label(c, text="Importante: si se olvida la contraseña no hay forma de abrir el archivo. "
                         "Cifrado AES de 256 bits.", bg=C["barra"], fg=C["texto2"], font=F(9), wraplength=420,
                 justify="left").grid(row=3, column=0, columnspan=2, sticky="w", pady=(12, 0))
        pie = tk.Frame(self, bg=C["barra"], padx=22, pady=14)
        pie.pack(fill="x", side="bottom")
        ui.BotonPrimario(pie, "Guardar copia protegida…", self._aceptar).pack(side="right")
        ui.BotonPrimario(pie, "Cancelar", self.destroy, secundario=True).pack(side="right", padx=8)
        self.e1.focus_set()
        self.bind("<Return>", lambda e: self._aceptar())
        self.grab_set()

    def _aceptar(self):
        a, b = self.v1.get(), self.v2.get()
        if len(a) < 4:
            messagebox.showerror(APP, "Usa una contraseña de al menos 4 caracteres.", parent=self)
            return
        if a != b:
            messagebox.showerror(APP, "Las contraseñas no coinciden.", parent=self)
            return
        self.destroy()
        self.al_aceptar(a)


# ====================================================================== PDF a Word
class VentanaAWord(_Base):
    def __init__(self, padre, doc, ruta, al_terminar=None):
        import pdf_a_word as PW
        self.PW = PW
        super().__init__(padre, "PDF a Word", "Crea un documento .docx que se puede editar.", "560x360")
        self.resizable(False, False)
        self.doc, self.ruta, self.al_terminar = doc, ruta, al_terminar
        c = tk.Frame(self, bg=C["barra"], padx=22, pady=12)
        c.pack(fill="both", expand=True)
        motor = PW.motor()
        tk.Label(c, text=f"Se convierte con: {motor[1]}", bg=C["barra"],
                 fg=C["ok"] if motor[0] == "word" else C["texto"], font=F(10, "bold"), anchor="w").pack(fill="x")
        nota = ("Word reconstruye párrafos, tablas e imágenes." if motor[0] == "word" else
                "Sin Microsoft Word: el texto, las tablas y las imágenes se pasan con su formato básico; "
                "diseños complicados (columnas, cuadros de texto) pueden cambiar de lugar.")
        tk.Label(c, text=nota, bg=C["barra"], fg=C["texto2"], font=F(9), wraplength=500, justify="left",
                 anchor="w").pack(fill="x", pady=(2, 10))
        self.v_ocr = tk.BooleanVar(value=True)
        self.v_basico = tk.BooleanVar(value=False)
        ttk.Checkbutton(c, text="Leer páginas escaneadas con OCR (más lento)", variable=self.v_ocr).pack(anchor="w")
        if motor[0] == "word":
            ttk.Checkbutton(c, text="No usar Word (conversión propia)", variable=self.v_basico).pack(anchor="w")
        self.lbl = tk.Label(c, text="", bg=C["barra"], fg=C["texto2"], font=F(10), anchor="w")
        self.lbl.pack(fill="x", pady=(12, 0))
        pie = tk.Frame(self, bg=C["barra"], padx=22, pady=14)
        pie.pack(fill="x", side="bottom")
        self.btn = ui.BotonPrimario(pie, "Crear Word…", self._crear)
        self.btn.pack(side="right")
        ui.BotonPrimario(pie, "Cancelar", self.destroy, secundario=True).pack(side="right", padx=8)
        self._ocupado = False
        self.grab_set()

    def _crear(self):
        if self._ocupado:
            return
        base = os.path.splitext(os.path.basename(self.ruta or "documento.pdf"))[0]
        salida = filedialog.asksaveasfilename(parent=self, title="Guardar como Word", defaultextension=".docx",
                                              initialfile=base + ".docx", filetypes=[("Word", "*.docx")])
        if not salida:
            return
        self._ocupado = True
        self.config(cursor="watch")
        datos = self.doc.tobytes()
        ruta_pdf = self.ruta if (self.ruta and not getattr(self.master, "modificado", False)) else None
        ocr, basico = self.v_ocr.get(), self.v_basico.get()
        res = {}

        def avance(i, t):
            self.after(0, lambda: self.lbl.winfo_exists() and self.lbl.config(
                text=f"Convirtiendo página {i + 1} de {t}…" if t > 1 else "Convirtiendo…"))

        def tarea():
            try:
                with pymupdf.open("pdf", datos) as d:
                    res["motor"] = self.PW.pdf_a_docx(d, salida, ruta_pdf=ruta_pdf, usar_ocr=ocr, progreso=avance,
                                                      forzar_basico=basico)
            except Exception as ex:
                res["error"] = ex
            self.after(0, fin)

        def fin():
            self._ocupado = False
            if not self.winfo_exists():
                return
            self.config(cursor="")
            if "error" in res:
                messagebox.showerror(APP, f"No se pudo crear el Word:\n{res['error']}", parent=self)
                self.lbl.config(text="")
                return
            self.destroy()
            if self.al_terminar:
                self.al_terminar(salida)

        threading.Thread(target=tarea, daemon=True).start()


# ====================================================================== historial de impresiones
class VentanaHistorial(_Base):
    PERIODOS = ["Hoy", "Ayer", "Últimos 7 días", "Este mes", "Mes pasado", "Todo"]

    def __init__(self, padre):
        super().__init__(padre, "Historial de impresiones",
                         "Todo lo que se mandó a imprimir: cuándo, qué archivo, en qué impresora y cuántas hojas.",
                         "1000x660")
        self.minsize(820, 520)
        import estadisticas as E
        self.E = E
        self.filas = []
        barra = tk.Frame(self, bg=C["barra"], padx=22, pady=8)
        barra.pack(fill="x")
        tk.Label(barra, text="Mostrar:", bg=C["barra"], fg=C["texto"], font=F(11)).pack(side="left")
        self.v_periodo = tk.StringVar(value="Hoy")
        cb = ttk.Combobox(barra, textvariable=self.v_periodo, values=self.PERIODOS, state="readonly", width=16)
        cb.pack(side="left", padx=8)
        cb.bind("<<ComboboxSelected>>", lambda e: self.cargar())
        tk.Label(barra, text="Buscar:", bg=C["barra"], fg=C["texto"], font=F(11)).pack(side="left", padx=(14, 0))
        self.v_buscar = tk.StringVar()
        e = ttk.Entry(barra, textvariable=self.v_buscar, width=22)
        e.pack(side="left", padx=8)
        self.v_buscar.trace_add("write", lambda *a: self._pintar())
        ttk.Button(barra, text="Borrar historial…", command=self._borrar).pack(side="right")
        ttk.Button(barra, text="Exportar a Excel…", command=self._exportar).pack(side="right", padx=8)

        # totales (tipo ticket, en una franja)
        p_tot = ui.Panel(self, bg=C["suave"], padx=22, pady=10, radio=ui.RADIO_MED, sombra=False, borde=False)
        p_tot.pack(fill="x", padx=22, pady=(4, 8))
        tot = p_tot.cuerpo
        self.lbl_tot = {}
        for clave, texto, color in (("trabajos", "Trabajos", C["texto"]), ("color", "Hojas a color", C["goma"]),
                                    ("bn", "Hojas en B/N", C["texto"]), ("total", "Total de hojas", C["texto"])):
            f = tk.Frame(tot, bg=C["suave"])
            f.pack(side="left", expand=True)
            v = tk.Label(f, text="0", bg=C["suave"], fg=color, font=F(18, "bold"))
            v.pack()
            tk.Label(f, text=texto, bg=C["suave"], fg=C["texto2"], font=F(10)).pack()
            self.lbl_tot[clave] = v

        fuera = tk.Frame(self, bg=C["barra"], padx=22)
        fuera.pack(fill="both", expand=True)
        marco, cuerpo = ui.marco_tabla(fuera)
        marco.pack(fill="both", expand=True)
        cols = ("fecha", "hora", "archivo", "impresora", "color", "bn", "forma")
        self.tabla = ttk.Treeview(cuerpo, columns=cols, show="headings")
        for c, t, w, an in (("fecha", "Fecha", 95, "w"), ("hora", "Hora", 60, "w"), ("archivo", "Archivo", 260, "w"),
                            ("impresora", "Impresora", 220, "w"), ("color", "Color", 70, "e"),
                            ("bn", "B/N", 70, "e"), ("forma", "Forma", 140, "w")):
            self.tabla.heading(c, text=t)
            self.tabla.column(c, width=w, anchor=an, stretch=c in ("archivo", "impresora"))
        sb = ttk.Scrollbar(cuerpo, orient="vertical", command=self.tabla.yview)
        self.tabla.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tabla.pack(fill="both", expand=True)
        self.vacio = ui.ilustracion(cuerpo, "historial", "No hay impresiones en este periodo",
                                    "Cuando mandes algo a imprimir, aparecerá aquí con sus hojas.", bg=C["campo"])
        pie = tk.Frame(self, bg=C["barra"], padx=22, pady=12)
        pie.pack(fill="x")
        tk.Label(pie, text="Se guarda en tu equipo; nadie más lo ve.", bg=C["barra"], fg=C["texto3"],
                 font=F(9)).pack(side="left")
        ui.BotonPrimario(pie, "Cerrar", self.destroy).pack(side="right")
        self.cargar()

    def _rango(self):
        import datetime as dt
        hoy = dt.date.today()
        p = self.v_periodo.get()
        if p == "Hoy":
            return hoy, hoy
        if p == "Ayer":
            d = hoy - dt.timedelta(days=1)
            return d, d
        if p == "Últimos 7 días":
            return hoy - dt.timedelta(days=6), hoy
        if p == "Este mes":
            return hoy.replace(day=1), hoy
        if p == "Mes pasado":
            fin = hoy.replace(day=1) - dt.timedelta(days=1)
            return fin.replace(day=1), fin
        return None, None

    def cargar(self):
        a, b = self._rango()
        self.filas = self.E.leer_historial(a.isoformat() if a else None, b.isoformat() if b else None)
        self._pintar()

    def _visibles(self):
        q = self.v_buscar.get().strip().lower()
        if not q:
            return self.filas
        return [r for r in self.filas if q in r["archivo"].lower() or q in r["impresora"].lower()]

    def _pintar(self):
        filas = self._visibles()
        self.tabla.delete(*self.tabla.get_children())
        for r in reversed(filas):                       # lo más reciente arriba
            fecha = "/".join(reversed(r["fecha"].split("-")))
            self.tabla.insert("", "end", values=(fecha, r["hora"], r["archivo"], r["impresora"], r["hojas_color"],
                                                 r["hojas_bn"], r.get("forma", "")))
        c = sum(r["hojas_color"] for r in filas)
        bn = sum(r["hojas_bn"] for r in filas)
        for k, v in (("trabajos", len(filas)), ("color", c), ("bn", bn), ("total", c + bn)):
            self.lbl_tot[k].config(text=f"{v:,}")
        if filas:
            self.vacio.place_forget()
        else:
            self.vacio.place(relx=0.5, rely=0.5, anchor="center")

    def _exportar(self):
        filas = self._visibles()
        if not filas:
            messagebox.showinfo(APP, "No hay nada que exportar en este periodo.", parent=self)
            return
        nombre = f"Impresiones {self.v_periodo.get().lower()} {time.strftime('%Y-%m-%d')}.xlsx".replace("/", "-")
        ruta = filedialog.asksaveasfilename(parent=self, title="Exportar a Excel", defaultextension=".xlsx",
                                            initialfile=nombre, filetypes=[("Excel", "*.xlsx")])
        if not ruta:
            return
        try:
            self.E.exportar_excel(filas, ruta, f"Historial de impresiones · {self.v_periodo.get()} · "
                                               "Papelería La Goma")
        except Exception as ex:
            messagebox.showerror(APP, f"No se pudo exportar:\n{ex}", parent=self)
            return
        try:
            self.master.aviso(f"✓ Exportado: {os.path.basename(ruta)}")
        except Exception:
            pass
        if messagebox.askyesno(APP, "¿Abrir el archivo de Excel ahora?", parent=self):
            try:
                os.startfile(ruta)
            except Exception:
                pass

    def _borrar(self):
        if messagebox.askyesno(APP, "¿Borrar TODO el historial de impresiones?\n\nNo se puede deshacer. "
                                    "Si quieres conservarlo, primero usa «Exportar a Excel».", parent=self,
                               icon="warning"):
            self.E.borrar_historial()
            self.cargar()

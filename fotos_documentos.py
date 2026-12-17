"""
Fotos para documentos: infantil, pasaporte, visa u otra medida, de una o varias personas en la
misma hoja, con margen y separación en milímetros, guías de corte y el nombre en la orilla.

Parte 1 (sin ventanas, se puede probar sola): Persona, recorte(), acomodar(), crear_pdf().
Parte 2: VentanaFotosDoc (encuadre con silueta guía + vista previa de la hoja).
"""
import io
import math
import os
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from PIL import Image, ImageChops, ImageEnhance, ImageFilter, ImageDraw

import pymupdf

MM = 72 / 25.4                      # puntos PDF por milímetro

TAMANOS = [("infantil", "Infantil", 25.0, 30.0), ("pasaporte", "Pasaporte", 35.0, 45.0),
           ("visa", "Visa EE. UU.", 50.0, 50.0), ("otra", "Otra medida", 30.0, 40.0)]
POR_CLAVE = {c: (n, w, h) for c, n, w, h in TAMANOS}
PAPELES = {"Carta": (215.9, 279.4, "Carta (21.6 × 27.9 cm)"),
           "Oficio": (215.9, 340.0, "Oficio México (21.6 × 34 cm)"),
           "A4": (210.0, 297.0, "A4 (21 × 29.7 cm)"),
           "Foto 10 × 15 cm": (101.6, 152.4, "Igual que el documento")}
ANCHO_NOMBRE = 3.2                  # mm que se reservan a la izquierda para el nombre


# ====================================================================== datos
class Persona:
    def __init__(self, ruta, img, nombre, tamano="infantil", cantidad=6):
        self.ruta, self.img, self.nombre = ruta, img, nombre
        self.tamano, self.cantidad = tamano, cantidad
        self.ancho_mm, self.alto_mm = POR_CLAVE[tamano][1:]
        self.luz = self.fondo = self.bn = False
        # vista reducida para el editor (rápido al arrastrar)
        lado = max(img.size)
        self.f_prev = min(1.0, 1400 / lado)
        self.prev = img if self.f_prev >= 1 else img.resize(
            (max(1, round(img.width * self.f_prev)), max(1, round(img.height * self.f_prev))), Image.BILINEAR)
        self.ang = 0.0
        self.relleno = "pared"              # qué poner donde la foto no alcanza a cubrir el marco
        self.mascara = Image.new("L", self.prev.size, 255)
        self._pared = None
        self._estirada = None
        self.encuadrar_inicial()

    def encuadrar_inicial(self):
        """Primer encuadre: centrada, con la foto un poco más alta que el marco (la cara suele quedar cerca)."""
        w, h = self.img.size
        self.cx, self.cy = w / 2, h * 0.45
        self.k = min(w / self.ancho_mm, h / (self.alto_mm * 1.15))      # px de la foto por mm del marco
        self.ang = 0.0

    def poner_tamano(self, clave, ancho=None, alto=None):
        viejo = self.alto_mm
        self.tamano = clave
        if clave == "otra" and ancho and alto:
            self.ancho_mm, self.alto_mm = float(ancho), float(alto)
        else:
            self.ancho_mm, self.alto_mm = POR_CLAVE[clave][1:]
        self.k *= viejo / self.alto_mm             # que la cara conserve su tamaño relativo

    def firma(self):
        return (self.cx, self.cy, self.k, self.ang, self.luz, self.fondo, self.bn, self.ancho_mm, self.alto_mm,
                self.relleno)

    def color_pared(self):
        """Color de la pared: mediana de las orillas de arriba y de los lados (abajo suele ser la ropa)."""
        if self._pared is None:
            im = self.prev
            w, h = im.size
            b = max(2, min(w, h) // 40)
            tiras = [im.crop((0, 0, w, b)), im.crop((0, 0, b, h * 2 // 3)), im.crop((w - b, 0, w, h * 2 // 3))]
            pix = []
            for t in tiras:
                pix.extend(t.resize((max(1, t.width // 4), max(1, t.height // 4))).getdata())
            self._pared = tuple(sorted(c[i] for c in pix)[len(pix) // 2] for i in range(3))
        return self._pared

    def estirada(self):
        """La vista reducida con las orillas estiradas hacia afuera (para rellenar sin cortes)."""
        if self._estirada is None:
            im = self.prev
            w, h = im.size
            m = max(w, h) // 2
            g = Image.new("RGB", (w + 2 * m, h + 2 * m))
            g.paste(im, (m, m))
            g.paste(im.crop((0, 0, w, 1)).resize((w, m)), (m, 0))
            g.paste(im.crop((0, h - 1, w, h)).resize((w, m)), (m, m + h))
            g.paste(g.crop((m, 0, m + 1, h + 2 * m)).resize((m, h + 2 * m)), (0, 0))
            g.paste(g.crop((m + w - 1, 0, m + w, h + 2 * m)).resize((m, h + 2 * m)), (m + w, 0))
            self._estirada = (g.filter(ImageFilter.GaussianBlur(3)), m)
        return self._estirada

    def hueco(self):
        """¿El marco queda con partes vacías (la foto no alcanza)? Con el mismo cálculo que el recorte."""
        a = math.radians(self.ang)
        bw = self.k * (self.ancho_mm / 2 * abs(math.cos(a)) + self.alto_mm / 2 * abs(math.sin(a)))
        bh = self.k * (self.ancho_mm / 2 * abs(math.sin(a)) + self.alto_mm / 2 * abs(math.cos(a)))
        w, h = self.img.size
        return self.cx - bw < -0.5 or self.cy - bh < -0.5 or self.cx + bw > w + 0.5 or self.cy + bh > h + 0.5

    def llenar_marco(self):
        """Acerca y mueve lo mínimo para que la foto cubra todo el marco (sin huecos)."""
        a = math.radians(self.ang)
        fa = self.ancho_mm / 2 * abs(math.cos(a)) + self.alto_mm / 2 * abs(math.sin(a))
        fb = self.ancho_mm / 2 * abs(math.sin(a)) + self.alto_mm / 2 * abs(math.cos(a))
        w, h = self.img.size
        self.k = min(self.k, w / (2 * fa), h / (2 * fb))
        self.cx = min(max(self.cx, self.k * fa), w - self.k * fa)
        self.cy = min(max(self.cy, self.k * fb), h - self.k * fb)


def _matriz(cx, cy, s, ang, ancho, alto):
    """AFFINE de PIL: punto (u, v) de la salida → punto de la foto. s = px de foto por px de salida."""
    a = math.radians(ang)
    co, si = math.cos(a), math.sin(a)
    return (co * s, -si * s, cx - co * s * ancho / 2 + si * s * alto / 2,
            si * s, co * s, cy - si * s * ancho / 2 - co * s * alto / 2)


def aclarar_fondo(im):
    """Paredes claras (poco color y mucha luz) → blanco. La piel tiene más color y casi no se toca."""
    _h, s, v = im.convert("HSV").split()
    mv = v.point(lambda x: 255 if x > 150 else (0 if x < 115 else int((x - 115) * 255 / 35)))
    ms = s.point(lambda x: 255 if x < 40 else (0 if x > 80 else int((80 - x) * 255 / 40)))
    mascara = ImageChops.multiply(mv, ms).filter(ImageFilter.GaussianBlur(1.5))
    return Image.composite(Image.new("RGB", im.size, "white"), im, mascara)


def ajustar(im, p):
    if p.luz:
        im = ImageEnhance.Brightness(im).enhance(1.12)
        im = ImageEnhance.Contrast(im).enhance(1.04)
    if p.fondo:
        im = aclarar_fondo(im)
    if p.bn:
        im = im.convert("L").convert("RGB")
    return im


RELLENOS = [("pared", "Color de la pared"), ("estirar", "Estirar la orilla"), ("blanco", "Blanco")]


def componer(p, ancho, alto, s, completa=True, resample=Image.BICUBIC):
    """La foto encuadrada a (ancho × alto) px; s = px de la foto original por px de salida.
    Donde la foto no alcanza a cubrir, se rellena según p.relleno (color de pared, orilla estirada o blanco)."""
    fuente, f = (p.img, 1.0) if completa else (p.prev, p.f_prev)
    im = fuente.transform((ancho, alto), Image.AFFINE, _matriz(p.cx * f, p.cy * f, s * f, p.ang, ancho, alto),
                          resample=resample, fillcolor=(255, 255, 255))
    if not p.hueco():
        return im
    fp = p.f_prev
    mascara = p.mascara.transform((ancho, alto), Image.AFFINE,
                                  _matriz(p.cx * fp, p.cy * fp, s * fp, p.ang, ancho, alto),
                                  resample=Image.BILINEAR, fillcolor=0)
    if p.relleno == "estirar":
        g, m = p.estirada()
        fondo = g.transform((ancho, alto), Image.AFFINE,
                            _matriz(p.cx * fp + m, p.cy * fp + m, s * fp, p.ang, ancho, alto),
                            resample=Image.BILINEAR, fillcolor=p.color_pared())
    else:
        fondo = Image.new("RGB", (ancho, alto), p.color_pared() if p.relleno == "pared" else (255, 255, 255))
    return Image.composite(im, fondo, mascara)


def recorte(p, dpi=600):
    """La foto ya encuadrada al tamaño exacto (ancho_mm × alto_mm) a la resolución pedida."""
    ancho = max(8, round(p.ancho_mm / 25.4 * dpi))
    alto = max(8, round(p.alto_mm / 25.4 * dpi))
    s = p.k * p.ancho_mm / ancho
    return ajustar(componer(p, ancho, alto, s, completa=dpi > 200), p)


# ====================================================================== acomodo en la hoja
class Opciones:
    def __init__(self):
        self.papel = "Carta"
        self.margen = 5.0
        self.sep = 2.0
        self.por_fila = 0                # 0 = las que quepan
        self.empezar_fila = 1
        self.por_persona = True
        self.nombres = True
        self.guias = True


def acomodar(personas, op):
    """Devuelve (paginas, avisos). Cada página: lista de («foto», i_persona, x, y, w, h) y
    («nombre», i_persona, x, y, alto_fila), todo en milímetros."""
    pw, ph, _ = PAPELES[op.papel]
    m, sep = op.margen, op.sep
    x0 = m + (ANCHO_NOMBRE if (op.nombres and op.por_persona) else 0)
    x_max, y_max = pw - m, ph - m
    paginas, avisos = [[]], []
    primero = next((p for p in personas if p.cantidad > 0), None)
    if primero is None:
        return [[]], avisos
    y = m + max(0, op.empezar_fila - 1) * (primero.alto_mm + sep)
    x, alto_fila, en_fila, persona_fila = x0, 0.0, 0, None

    def nueva_fila():
        nonlocal x, y, alto_fila, en_fila
        if en_fila:
            y += alto_fila + sep
        x, alto_fila, en_fila = x0, 0.0, 0

    for i, p in enumerate(personas):
        w, h = p.ancho_mm, p.alto_mm
        if w > pw - 2 * m or h > ph - 2 * m:
            avisos.append(f"{p.nombre}: la foto no cabe en la hoja con ese margen.")
            continue
        for _n in range(p.cantidad):
            if op.por_persona and persona_fila is not None and persona_fila != i:
                nueva_fila()
            if en_fila and (x + w > x_max + 1e-6 or (op.por_fila and en_fila >= op.por_fila)):
                nueva_fila()
            if y + h > y_max + 1e-6:                     # hoja nueva
                paginas.append([])
                y, x, alto_fila, en_fila = m, x0, 0.0, 0
            if en_fila == 0 and op.nombres and op.por_persona:
                paginas[-1].append(("nombre", i, m, y, h))
            paginas[-1].append(("foto", i, x, y, w, h))
            x += w + sep
            alto_fila = max(alto_fila, h)
            en_fila += 1
            persona_fila = i
    return paginas, avisos


def caben_por_hoja(p, op):
    pw, ph, _ = PAPELES[op.papel]
    ancho_util = pw - 2 * op.margen - (ANCHO_NOMBRE if (op.nombres and op.por_persona) else 0)
    cols = int((ancho_util + op.sep + 1e-6) // (p.ancho_mm + op.sep))
    if op.por_fila:
        cols = min(cols, op.por_fila)
    filas = int((ph - 2 * op.margen + op.sep + 1e-6) // (p.alto_mm + op.sep))
    return max(0, cols) * max(0, filas)


def crear_pdf(personas, op, dpi=600, cache=None):
    """PDF listo para imprimir a tamaño real. cache: dict para reusar recortes (vista previa)."""
    paginas, avisos = acomodar(personas, op)
    pw, ph, _ = PAPELES[op.papel]
    doc = pymupdf.open()
    datos = {}
    for i, p in enumerate(personas):
        if p.cantidad <= 0:
            continue
        clave = (id(p), p.firma(), dpi)
        if cache is not None and clave in cache:
            datos[i] = cache[clave]
            continue
        buf = io.BytesIO()
        recorte(p, dpi).save(buf, "JPEG", quality=92 if dpi > 200 else 80, dpi=(dpi, dpi))
        datos[i] = buf.getvalue()
        if cache is not None:
            cache[clave] = datos[i]
    for elementos in paginas:
        if not elementos:
            continue
        page = doc.new_page(width=pw * MM, height=ph * MM)
        xrefs = {}
        for e in elementos:
            if e[0] == "foto":
                _, i, x, y, w, h = e
                r = pymupdf.Rect(x * MM, y * MM, (x + w) * MM, (y + h) * MM)
                if i in xrefs:
                    page.insert_image(r, xref=xrefs[i])
                else:
                    xrefs[i] = page.insert_image(r, stream=datos[i])
                if op.guias:
                    page.draw_rect(r, color=(0.62, 0.6, 0.56), width=0.35, dashes="[2 2] 0")
            else:
                _, i, x, y, h = e
                nombre = personas[i].nombre.strip()
                if not nombre:
                    continue
                cabe = max(3, int(h * MM / 3.2))
                if len(nombre) > cabe:
                    nombre = nombre[:cabe - 1] + "…"
                page.insert_text(((x + ANCHO_NOMBRE * 0.72) * MM, (y + h) * MM), nombre, fontsize=6,
                                 rotate=90, color=(0.45, 0.47, 0.53))
    if not len(doc):
        doc.new_page(width=pw * MM, height=ph * MM)
    return doc, paginas, avisos


# ====================================================================== ventana
import ui_estilo as ui                         # noqa: E402  (la parte de arriba se usa sin ventanas)
from ui_estilo import C, F                     # noqa: E402


class VentanaFotosDoc(tk.Toplevel):
    def __init__(self, app, rutas=None):
        super().__init__(app)
        self.app = app
        self.title("Fotos para documentos")
        self.configure(bg=C["app"])
        ui.ventana_a_medida(self, 1280, 800)
        self.minsize(1080, 680)
        self.transient(app)
        self.personas, self.sel = [], None
        self.op = Opciones()
        cfg = app.cfg.get("fotos_doc", {}) if isinstance(app.cfg.get("fotos_doc"), dict) else {}
        for k in ("papel", "margen", "sep", "por_fila", "por_persona", "nombres", "guias"):
            if k in cfg:
                setattr(self.op, k, cfg[k])
        self._cache, self._pend_vista, self._pend_editor = {}, None, None
        self._pagina = 0
        self._img_editor = self._img_vista = None
        self._arrastre = None
        self._construir()
        self.bind("<Escape>", lambda e: self.destroy())
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        if rutas:
            self.after(50, lambda: self.agregar(rutas))
        else:
            self.after(80, self.agregar)

    # ------------------------------------------------------------------ interfaz
    def _construir(self):
        cab = tk.Frame(self, bg=C["app"])
        cab.pack(fill="x", padx=22, pady=(14, 8))
        tk.Label(cab, text="Fotos para documentos", bg=C["app"], fg=C["texto"], font=ui.FT(18)).pack(side="left")
        tk.Label(cab, text="   Infantil, pasaporte o visa · una o varias personas en la misma hoja",
                 bg=C["app"], fg=C["texto2"], font=F(10)).pack(side="left", pady=(6, 0))

        cuerpo = tk.Frame(self, bg=C["app"])
        cuerpo.pack(fill="both", expand=True, padx=16, pady=(0, 14))
        # --- panel izquierdo (desplazable si no cabe)
        izq_cont = ui.Panel(cuerpo, bg=C["barra"], radio=ui.RADIO_GR, padx=4, pady=4, sombra=True, borde=False,
                            llenar=True)
        izq_cont.pack(side="left", fill="y")
        self.cv_izq = tk.Canvas(izq_cont.cuerpo, bg=C["barra"], highlightthickness=0, width=400)
        sb = ttk.Scrollbar(izq_cont.cuerpo, orient="vertical", command=self.cv_izq.yview)
        self.cv_izq.configure(yscrollcommand=sb.set)
        self.cv_izq.pack(side="left", fill="y", expand=True)
        self._sb_izq = sb
        izq = self.izq = tk.Frame(self.cv_izq, bg=C["barra"], padx=14, pady=8)
        self.cv_izq.create_window(0, 0, window=izq, anchor="nw")
        izq.bind("<Configure>", self._ajustar_izq)
        self.cv_izq.bind("<Configure>", self._ajustar_izq)

        self._titulo(izq, "PERSONAS")
        self.lista = tk.Frame(izq, bg=C["barra"])
        self.lista.pack(fill="x")
        fila = tk.Frame(izq, bg=C["barra"])
        fila.pack(fill="x", pady=(6, 0))
        ui.BotonPrimario(fila, "+ Agregar persona", self.agregar, secundario=True, tam=10, padx=14, pady=6).pack(
            side="left")

        self.lbl_foto_de = self._titulo(izq, "FOTO")
        f = tk.Frame(izq, bg=C["barra"])
        f.pack(fill="x")
        tk.Label(f, text="Tamaño:", bg=C["barra"], fg=C["texto2"], font=F(10)).pack(side="left")
        self.v_tam = tk.StringVar()
        self.cb_tam = ttk.Combobox(f, textvariable=self.v_tam, state="readonly", width=24,
                                   values=[f"{n} · {w / 10:g} × {h / 10:g} cm" for _c, n, w, h in TAMANOS[:3]] +
                                   ["Otra medida…"])
        self.cb_tam.pack(side="left", padx=6)
        self.cb_tam.bind("<<ComboboxSelected>>", lambda e: self._cambiar_tamano())
        self.f_otra = tk.Frame(izq, bg=C["barra"])
        self.v_ow, self.v_oh = tk.DoubleVar(value=30), tk.DoubleVar(value=40)
        tk.Label(self.f_otra, text="Ancho × alto (mm):", bg=C["barra"], fg=C["texto2"], font=F(10)).pack(side="left")
        for var in (self.v_ow, self.v_oh):
            sp = ttk.Spinbox(self.f_otra, from_=10, to=150, increment=1, textvariable=var, width=5,
                             command=self._cambiar_tamano)
            sp.pack(side="left", padx=3)
            sp.bind("<Return>", lambda e: self._cambiar_tamano())
            sp.bind("<FocusOut>", lambda e: self._cambiar_tamano())
        enl = tk.Label(izq, text="Usar este tamaño para todas las personas", bg=C["barra"], fg=C["azul"],
                       font=F(9, "bold"), cursor="hand2", anchor="w")
        enl.pack(fill="x", pady=(4, 0))
        enl.bind("<Button-1>", lambda e: self._tamano_a_todos())
        self._ancla_otra = enl
        f = tk.Frame(izq, bg=C["barra"])
        f.pack(fill="x", pady=(8, 0))
        self.v_luz, self.v_fondo, self.v_bn = tk.BooleanVar(), tk.BooleanVar(), tk.BooleanVar()
        for txt, var in (("Más luz", self.v_luz), ("Aclarar fondo", self.v_fondo), ("B/N", self.v_bn)):
            ttk.Checkbutton(f, text=txt, variable=var, command=self._cambiar_ajustes).pack(side="left",
                                                                                         padx=(0, 10))
        ui.Info(f, "«Aclarar fondo» deja blanca una pared clara o grisácea. Para un fondo con cosas "
                   "(cortinas, muebles) lo mejor es tomar la foto contra una pared blanca.").pack(side="left")
        f = tk.Frame(izq, bg=C["barra"])
        f.pack(fill="x", pady=(8, 0))
        tk.Label(f, text="Si queda vacío:", bg=C["barra"], fg=C["texto2"], font=F(10)).pack(side="left")
        self.v_relleno = tk.StringVar()
        self.cb_relleno = ttk.Combobox(f, textvariable=self.v_relleno, state="readonly", width=18,
                                       values=[n for _c, n in RELLENOS])
        self.cb_relleno.pack(side="left", padx=6)
        self.cb_relleno.bind("<<ComboboxSelected>>", lambda e: self._cambiar_relleno())
        ui.Info(f, "Si al alejar o mover la foto queda un pedazo del marco sin foto, se rellena así:\n"
                   "• Color de la pared: el color de las orillas de la foto.\n"
                   "• Estirar la orilla: alarga lo que hay en la orilla (hombros, pared).\n"
                   "• Blanco: hoja blanca.\n"
                   "O usa «Acercar para que no quede vacío».").pack(side="left")
        self.lbl_llenar = tk.Label(izq, text="⤢ Acercar para que no quede vacío", bg=C["barra"], fg=C["azul"],
                                   font=F(9, "bold"), cursor="hand2", anchor="w")
        self.lbl_llenar.bind("<Button-1>", lambda e: self._llenar_marco())
        self._ancla_llenar = tk.Frame(izq, bg=C["barra"], height=1)
        self._ancla_llenar.pack(fill="x")

        self._titulo(izq, "HOJA")
        g = tk.Frame(izq, bg=C["barra"])
        g.pack(fill="x")
        self.v_papel = tk.StringVar(value=self.op.papel)
        self.v_margen = tk.DoubleVar(value=self.op.margen)
        self.v_sep = tk.DoubleVar(value=self.op.sep)
        self.v_por_fila = tk.IntVar(value=self.op.por_fila)
        self.v_empezar = tk.IntVar(value=1)
        filas = (("Papel", ttk.Combobox(g, textvariable=self.v_papel, values=list(PAPELES), state="readonly",
                                        width=16), ""),
                 ("Margen", ttk.Spinbox(g, from_=0, to=20, increment=0.5, textvariable=self.v_margen, width=6,
                                        command=self._cambiar_hoja), "mm"),
                 ("Separación", ttk.Spinbox(g, from_=0, to=10, increment=0.5, textvariable=self.v_sep, width=6,
                                            command=self._cambiar_hoja), "mm"),
                 ("Fotos por fila", ttk.Spinbox(g, from_=0, to=20, increment=1, textvariable=self.v_por_fila,
                                                width=6, command=self._cambiar_hoja), "0 = las que quepan"),
                 ("Empezar en la fila", ttk.Spinbox(g, from_=1, to=30, increment=1, textvariable=self.v_empezar,
                                                    width=6, command=self._cambiar_hoja), "para hojas ya usadas"))
        for r, (txt, w, nota) in enumerate(filas):
            tk.Label(g, text=txt, bg=C["barra"], fg=C["texto2"], font=F(10), anchor="w").grid(row=r, column=0,
                                                                                         sticky="w", pady=2)
            w.grid(row=r, column=1, sticky="w", padx=6, pady=2)
            tk.Label(g, text=nota, bg=C["barra"], fg=C["texto3"], font=F(8), anchor="w").grid(row=r, column=2,
                                                                                         sticky="w")
            if isinstance(w, ttk.Spinbox):
                w.bind("<Return>", lambda e: self._cambiar_hoja())
                w.bind("<FocusOut>", lambda e: self._cambiar_hoja())
            else:
                w.bind("<<ComboboxSelected>>", lambda e: self._cambiar_hoja())
        self.v_por_persona = tk.BooleanVar(value=self.op.por_persona)
        self.v_nombres = tk.BooleanVar(value=self.op.nombres)
        self.v_guias = tk.BooleanVar(value=self.op.guias)
        for txt, var in (("Cada persona en su fila", self.v_por_persona), ("Nombre en la orilla", self.v_nombres),
                         ("Guías de corte", self.v_guias)):
            ttk.Checkbutton(izq, text=txt, variable=var, command=self._cambiar_hoja).pack(anchor="w", pady=(3, 0))
        self.lbl_caben = tk.Label(izq, text="", bg=ui.mezcla(C["ok"], C["barra"], 0.85), fg=C["ok"],
                                  font=F(10, "bold"), anchor="w", justify="left", padx=10, pady=8, wraplength=360)
        self.lbl_caben.pack(fill="x", pady=(12, 4))
        self.lbl_avisos = tk.Label(izq, text="", bg=C["barra"], fg=C["bad"], font=F(9), anchor="w", justify="left",
                                   wraplength=360)
        self.lbl_avisos.pack(fill="x")
        tk.Label(izq, text="Cada trámite tiene sus reglas (fondo, lentes, medida). Revisa lo que pide la "
                           "dependencia antes de imprimir.", bg=C["barra"], fg=C["texto3"], font=F(8),
                 anchor="w", justify="left", wraplength=360).pack(fill="x", pady=(8, 0))

        # --- derecha: encuadre / vista de la hoja
        der = tk.Frame(cuerpo, bg=C["app"])
        der.pack(side="left", fill="both", expand=True, padx=(14, 0))
        top = tk.Frame(der, bg=C["app"])
        top.pack(fill="x")
        p_seg = ui.Panel(top, bg=C["suave"], padx=2, pady=2, radio=ui.PILDORA, sombra=False, borde=False)
        p_seg.pack(side="left")
        self.v_modo = tk.StringVar(value="encuadre")
        for val, txt in (("encuadre", "Encuadre"), ("hoja", "Vista de la hoja")):
            ttk.Radiobutton(p_seg.cuerpo, text=txt, value=val, variable=self.v_modo, style="SegChico.TRadiobutton",
                            command=self._cambiar_modo).pack(side="left")
        self.lbl_pag = tk.Label(top, text="", bg=C["app"], fg=C["texto2"], font=F(10))
        self.lbl_pag.pack(side="right")
        self.f_nav = tk.Frame(top, bg=C["app"])
        self.f_nav.pack(side="right", padx=8)
        for txt, paso in (("◀", -1), ("▶", 1)):
            b = tk.Label(self.f_nav, text=txt, bg=C["app"], fg=C["texto2"], font=F(12), cursor="hand2", padx=6)
            b.pack(side="left")
            b.bind("<Button-1>", lambda e, p=paso: self._mover_pagina(p))

        self.area = tk.Frame(der, bg=C["app"])
        self.area.pack(fill="both", expand=True, pady=(10, 0))
        # editor
        self.f_editor = tk.Frame(self.area, bg=C["app"])
        self.cv_ed = tk.Canvas(self.f_editor, bg="#2A3350", highlightthickness=0, cursor="fleur")
        self.cv_ed.pack(fill="both", expand=True)
        fila = tk.Frame(self.f_editor, bg=C["app"])
        fila.pack(fill="x", pady=(8, 0))
        tk.Label(fila, text="Enderezar", bg=C["app"], fg=C["texto2"], font=F(10)).pack(side="left")
        self.v_ang = tk.DoubleVar(value=0)
        self.sc_ang = ttk.Scale(fila, from_=-20, to=20, variable=self.v_ang, command=lambda v: self._girar())
        self.sc_ang.pack(side="left", fill="x", expand=True, padx=10)
        self.lbl_ang = tk.Label(fila, text="0°", width=5, bg=C["app"], fg=C["texto"], font=F(10, "bold"))
        self.lbl_ang.pack(side="left")
        for txt, cmd in (("Rueda: acercar · Arrastrar: mover", None), ("Volver a encuadrar", self._reencuadrar)):
            l = tk.Label(fila, text=txt, bg=C["app"], fg=C["azul"] if cmd else C["texto3"],
                         font=F(9, "bold" if cmd else "normal"), cursor="hand2" if cmd else "")
            l.pack(side="left", padx=(14, 0))
            if cmd:
                l.bind("<Button-1>", lambda e, c=cmd: c())
        self.cv_ed.bind("<Configure>", lambda e: self._pedir_editor())
        self.cv_ed.bind("<ButtonPress-1>", self._ed_abajo)
        self.cv_ed.bind("<B1-Motion>", self._ed_mueve)
        self.cv_ed.bind("<ButtonRelease-1>", lambda e: self._soltar())
        for sec in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.cv_ed.bind(sec, self._ed_rueda)
        # vista de la hoja
        self.f_vista = tk.Frame(self.area, bg=C["lienzo"])
        self.cv_vista = tk.Canvas(self.f_vista, bg=C["lienzo"], highlightthickness=0)
        self.cv_vista.pack(fill="both", expand=True)
        self.cv_vista.bind("<Configure>", lambda e: self._pedir_vista())
        self.f_editor.pack(fill="both", expand=True)

        pie = tk.Frame(der, bg=C["app"])
        pie.pack(fill="x", pady=(10, 0))
        self.lbl_resumen = tk.Label(pie, text="", bg=C["app"], fg=C["texto"], font=F(11, "bold"))
        self.lbl_resumen.pack(side="left")
        ui.BotonPrimario(pie, "Imprimir", self.imprimir, tam=12, padx=28, pady=9).pack(side="right")
        ui.BotonPrimario(pie, "Guardar como PDF", self.guardar_pdf, secundario=True, tam=11, padx=18,
                         pady=9).pack(side="right", padx=10)

    def _titulo(self, padre, texto):
        l = tk.Label(padre, text=texto, bg=C["barra"], fg=C["texto3"], font=F(8, "bold"), anchor="w")
        l.pack(fill="x", pady=(14, 6))
        return l

    def _ajustar_izq(self, _=None):
        alto, vis = self.izq.winfo_reqheight(), self.cv_izq.winfo_height()
        self.cv_izq.configure(width=self.izq.winfo_reqwidth(),
                              scrollregion=(0, 0, self.izq.winfo_reqwidth(), max(alto, vis)))
        if alto > vis + 1:
            if not self._sb_izq.winfo_manager():
                self._sb_izq.pack(side="right", fill="y")
        elif self._sb_izq.winfo_manager():
            self._sb_izq.pack_forget()
            self.cv_izq.yview_moveto(0)

    # ------------------------------------------------------------------ personas
    def agregar(self, rutas=None):
        import tareas
        if not rutas:
            rutas = filedialog.askopenfilenames(parent=self, title="Foto de la persona", filetypes=tareas.T_FOTOS)
            if not rutas:
                if not self.personas:
                    self.destroy()
                return
        from papeleria import abrir_imagen
        nuevos = 0
        for r in rutas:
            try:
                img = abrir_imagen(r)
            except Exception as ex:
                messagebox.showerror("Fotos para documentos", f"No se pudo abrir {os.path.basename(r)}:\n{ex}",
                                     parent=self)
                continue
            base = self.personas[-1] if self.personas else None
            p = Persona(r, img, f"Persona {len(self.personas) + 1}",
                        base.tamano if base else "infantil", base.cantidad if base else 6)
            if base:
                p.relleno = base.relleno
            if base and base.tamano == "otra":
                p.poner_tamano("otra", base.ancho_mm, base.alto_mm)
            self.personas.append(p)
            nuevos += 1
        if nuevos:
            self._llenar_lista()
            self.elegir(len(self.personas) - 1)

    def _llenar_lista(self):
        for w in self.lista.winfo_children():
            w.destroy()
        self._filas = []
        for i, p in enumerate(self.personas):
            fondo = C["goma2"] if i == self.sel else C["barra"]
            f = tk.Frame(self.lista, bg=fondo, padx=6, pady=4, cursor="hand2")
            f.pack(fill="x", pady=1)
            mini = tk.Label(f, bg=fondo)
            mini.pack(side="left")
            v_nom = tk.StringVar(value=p.nombre)
            e = tk.Entry(f, textvariable=v_nom, font=F(10, "bold"), relief="flat", bg=fondo, fg=C["texto"],
                         width=14, highlightthickness=0, insertbackground=C["goma"])
            e.pack(side="left", padx=8)
            v_nom.trace_add("write", lambda *a, p=p, v=v_nom: self._renombrar(p, v.get()))
            q = tk.Label(f, text="✕", bg=fondo, fg=C["texto3"], font=F(10), cursor="hand2", padx=4)
            q.pack(side="right")
            q.bind("<Button-1>", lambda ev, i=i: self.quitar(i))
            v_c = tk.IntVar(value=p.cantidad)
            sp = ttk.Spinbox(f, from_=0, to=99, textvariable=v_c, width=4,
                             command=lambda p=p, v=v_c: self._cantidad(p, v))
            sp.pack(side="right")
            sp.bind("<Return>", lambda ev, p=p, v=v_c: self._cantidad(p, v))
            sp.bind("<FocusOut>", lambda ev, p=p, v=v_c: self._cantidad(p, v))
            tk.Label(f, text="×", bg=fondo, fg=C["texto2"], font=F(10)).pack(side="right", padx=(0, 3))
            for w in (f, mini):
                w.bind("<Button-1>", lambda ev, i=i: self.elegir(i))
            e.bind("<FocusIn>", lambda ev, i=i: self.elegir(i) if self.sel != i else None)
            self._filas.append((f, mini))
            self._mini(i)

    def _mini(self, i):
        p = self.personas[i]
        try:
            im = recorte(p, dpi=40)
            im.thumbnail((34, 41))
            foto = ui.foto_de_pil(im, self)
            self._filas[i][1].configure(image=foto)
            self._filas[i][1].image = foto
        except Exception:
            pass

    def _renombrar(self, p, nombre):
        p.nombre = nombre
        self._pedir_vista()

    def _cantidad(self, p, v):
        try:
            n = max(0, min(99, int(v.get())))
        except (tk.TclError, ValueError):
            return
        if n != p.cantidad:
            p.cantidad = n
            self._pedir_vista()

    def quitar(self, i):
        del self.personas[i]
        if not self.personas:
            self.sel = None
            self._llenar_lista()
            self.agregar()
            return
        self.sel = min(self.sel or 0, len(self.personas) - 1)
        self._llenar_lista()
        self.elegir(self.sel)

    def elegir(self, i):
        self.sel = i
        p = self.personas[i]
        for k, (f, _m) in enumerate(self._filas):
            fondo = C["goma2"] if k == i else C["barra"]
            for w in [f] + list(f.winfo_children()):
                try:
                    if w.winfo_class() in ("Frame", "Label", "Entry"):
                        w.configure(bg=fondo)
                except tk.TclError:
                    pass
        self.lbl_foto_de.configure(text=f"FOTO DE {p.nombre.upper() or 'ESTA PERSONA'}")
        idx = [c for c, *_ in TAMANOS].index(p.tamano)
        self.cb_tam.current(min(idx, 3))
        self._mostrar_otra(p.tamano == "otra")
        if p.tamano == "otra":
            self.v_ow.set(p.ancho_mm)
            self.v_oh.set(p.alto_mm)
        self.v_luz.set(p.luz)
        self.v_fondo.set(p.fondo)
        self.v_bn.set(p.bn)
        self.cb_relleno.current([c for c, _n in RELLENOS].index(p.relleno))
        self._avisar_hueco(p.hueco())
        self.v_ang.set(p.ang)
        self.lbl_ang.configure(text=f"{p.ang:.0f}°")
        self.v_modo.set("encuadre")
        self._cambiar_modo()
        self._actualizar_info()

    def _actual(self):
        return self.personas[self.sel] if self.sel is not None and self.sel < len(self.personas) else None

    # ------------------------------------------------------------------ foto elegida
    def _mostrar_otra(self, si):
        if si and not self.f_otra.winfo_manager():
            self.f_otra.pack(fill="x", pady=(4, 0), before=self._ancla_otra)
        elif not si:
            self.f_otra.pack_forget()

    def _cambiar_tamano(self):
        p = self._actual()
        if p is None:
            return
        i = self.cb_tam.current()
        clave = TAMANOS[i][0] if i >= 0 else "infantil"
        self._mostrar_otra(clave == "otra")
        try:
            w, h = float(self.v_ow.get()), float(self.v_oh.get())
        except (tk.TclError, ValueError):
            return
        p.poner_tamano(clave, w, h)
        self._tras_cambio_foto()

    def _tamano_a_todos(self):
        p = self._actual()
        if p is None:
            return
        for q in self.personas:
            if q is not p:
                q.poner_tamano(p.tamano, p.ancho_mm, p.alto_mm)
        for k in range(len(self.personas)):
            self._mini(k)
        self._pedir_vista()
        self._actualizar_info()

    def _cambiar_ajustes(self):
        p = self._actual()
        if p is None:
            return
        p.luz, p.fondo, p.bn = self.v_luz.get(), self.v_fondo.get(), self.v_bn.get()
        self._tras_cambio_foto()

    def _cambiar_relleno(self):
        p = self._actual()
        if p is None:
            return
        i = self.cb_relleno.current()
        p.relleno = RELLENOS[i][0] if i >= 0 else "pared"
        self._tras_cambio_foto()

    def _llenar_marco(self):
        p = self._actual()
        if p:
            p.llenar_marco()
            self._tras_cambio_foto()

    def _avisar_hueco(self, hueco):
        if hueco and not self.lbl_llenar.winfo_manager():
            self.lbl_llenar.pack(fill="x", pady=(4, 0), before=self._ancla_llenar)
        elif not hueco and self.lbl_llenar.winfo_manager():
            self.lbl_llenar.pack_forget()

    def _tras_cambio_foto(self):
        self._pedir_editor()
        self._pedir_vista()
        self._actualizar_info()
        if self.sel is not None:
            self.after(200, lambda s=self.sel: self._mini(s) if s < len(self.personas) else None)

    # ------------------------------------------------------------------ editor de encuadre
    def _marco(self):
        """Marco del tamaño elegido, centrado en el editor (px de pantalla)."""
        p = self._actual()
        W, H = max(50, self.cv_ed.winfo_width()), max(50, self.cv_ed.winfo_height())
        esc = min(W * 0.62 / p.ancho_mm, H * 0.8 / p.alto_mm)
        fw, fh = p.ancho_mm * esc, p.alto_mm * esc
        return W, H, (W - fw) / 2, (H - fh) / 2, fw, fh, esc

    def _pedir_editor(self):
        if self._pend_editor is None:
            self._pend_editor = self.after_idle(self._dibujar_editor)

    def _dibujar_editor(self):
        self._pend_editor = None
        p = self._actual()
        cv = self.cv_ed
        cv.delete("all")
        if p is None or not self.f_editor.winfo_manager():
            return
        W, H, fx, fy, fw, fh, esc = self._marco()
        s = p.k / esc                                         # px de foto (original) por px de pantalla
        im = ajustar(componer(p, W, H, s, completa=False, resample=Image.BILINEAR), p)
        velo = Image.new("L", (W, H), 150)
        ImageDraw.Draw(velo).rectangle((fx, fy, fx + fw, fy + fh), fill=0)
        im = Image.composite(Image.new("RGB", (W, H), (20, 26, 43)), im, velo)
        self._img_editor = ui.foto_de_pil(im, self)
        cv.create_image(0, 0, image=self._img_editor, anchor="nw")
        cv.create_rectangle(fx, fy, fx + fw, fy + fh, outline="#FFFFFF", width=2)
        # silueta guía: óvalo de la cara, línea de ojos y de barbilla
        ry = fh * 0.237
        rx = min(fw * 0.45, ry * 0.79)
        ccx, ccy = fx + fw / 2, fy + fh * 0.35
        amarillo = "#FFE07A"
        cv.create_oval(ccx - rx, ccy - ry, ccx + rx, ccy + ry, outline=amarillo, width=2, dash=(8, 6))
        for y, txt in ((fy + fh * 0.333, "ojos"), (ccy + ry, "barbilla")):
            cv.create_line(fx, y, fx + fw, y, fill=amarillo, dash=(4, 6))
            cv.create_text(fx + 6, y - 4, text=txt, fill=amarillo, anchor="sw", font=F(8))
        cv.create_text(fx + fw / 2, fy + fh + 18, text=f"{p.ancho_mm / 10:g} × {p.alto_mm / 10:g} cm",
                       fill="#FFFFFF", font=F(10, "bold"))
        hueco = p.hueco()
        if hueco:
            nombre = dict(RELLENOS)[p.relleno].lower()
            cv.create_text(fx + fw / 2, fy - 16, fill="#FFE07A", font=F(9, "bold"),
                           text=f"La foto no alcanza a cubrir el marco: se rellena con {nombre}")
        self._avisar_hueco(hueco)

    def _ed_abajo(self, e):
        p = self._actual()
        if p:
            self._arrastre = (e.x, e.y, p.cx, p.cy)

    def _ed_mueve(self, e):
        p = self._actual()
        if p is None or self._arrastre is None:
            return
        x0, y0, cx0, cy0 = self._arrastre
        *_r, esc = self._marco()
        s = p.k / esc
        a = math.radians(p.ang)
        du, dv = (e.x - x0) * s, (e.y - y0) * s
        # arrastrar la foto a la derecha = el centro del recorte se va a la izquierda
        p.cx = cx0 - (math.cos(a) * du - math.sin(a) * dv)
        p.cy = cy0 - (math.sin(a) * du + math.cos(a) * dv)
        self._pedir_editor()

    def _soltar(self):
        if self._arrastre is not None:
            self._arrastre = None
            self._tras_cambio_foto()

    def _ed_rueda(self, e):
        p = self._actual()
        if p is None:
            return
        acercar = getattr(e, "delta", 0) > 0 or getattr(e, "num", 0) == 4
        p.k *= 0.92 if acercar else 1 / 0.92
        w, h = p.img.size
        p.k = max(min(w, h) / (p.alto_mm * 12), min(p.k, max(w, h) / (p.alto_mm * 0.3)))
        self._pedir_editor()
        if getattr(self, "_t_rueda", None):
            self.after_cancel(self._t_rueda)
        self._t_rueda = self.after(300, self._tras_cambio_foto)

    def _girar(self):
        p = self._actual()
        if p is None:
            return
        p.ang = round(float(self.v_ang.get()) * 2) / 2
        self.lbl_ang.configure(text=f"{p.ang:.0f}°" if p.ang == int(p.ang) else f"{p.ang:.1f}°")
        self._pedir_editor()
        if getattr(self, "_t_giro", None):
            self.after_cancel(self._t_giro)
        self._t_giro = self.after(300, self._tras_cambio_foto)

    def _reencuadrar(self):
        p = self._actual()
        if p:
            p.encuadrar_inicial()
            self.v_ang.set(0)
            self.lbl_ang.configure(text="0°")
            self._tras_cambio_foto()

    # ------------------------------------------------------------------ hoja
    def _leer_opciones(self):
        op = self.op
        op.papel = self.v_papel.get() if self.v_papel.get() in PAPELES else "Carta"
        for nombre, var, lo, hi, tipo in (("margen", self.v_margen, 0, 20, float), ("sep", self.v_sep, 0, 10, float),
                                          ("por_fila", self.v_por_fila, 0, 20, int),
                                          ("empezar_fila", self.v_empezar, 1, 30, int)):
            try:
                setattr(op, nombre, max(lo, min(hi, tipo(var.get()))))
            except (tk.TclError, ValueError):
                pass
        op.por_persona, op.nombres, op.guias = self.v_por_persona.get(), self.v_nombres.get(), self.v_guias.get()

    def _cambiar_hoja(self):
        self._leer_opciones()
        if self.v_modo.get() != "hoja":
            self.v_modo.set("hoja")
            self._cambiar_modo()
        self._pedir_vista()
        self._actualizar_info()

    def _cambiar_modo(self):
        if self.v_modo.get() == "hoja":
            self.f_editor.pack_forget()
            self.f_vista.pack(fill="both", expand=True)
            self.f_nav.pack(side="right", padx=8)
            self._pedir_vista()
        else:
            self.f_vista.pack_forget()
            self.f_editor.pack(fill="both", expand=True)
            self.f_nav.pack_forget()
            self.lbl_pag.configure(text="")
            self._pedir_editor()

    def _actualizar_info(self):
        p = self._actual()
        if p is None:
            return
        self._leer_opciones()
        paginas, avisos = acomodar(self.personas, self.op)
        total = sum(q.cantidad for q in self.personas)
        hojas = sum(1 for pg in paginas if pg)
        n = caben_por_hoja(p, self.op)
        nombre = POR_CLAVE.get(p.tamano, ("Fotos",))[0] if p.tamano != "otra" else "fotos de esa medida"
        self.lbl_caben.configure(text=f"Caben {n} {nombre.lower()} por hoja · usas {total} en {hojas} hoja(s)")
        self.lbl_avisos.configure(text="\n".join(avisos))
        gente = sum(1 for q in self.personas if q.cantidad)
        self.lbl_resumen.configure(text=f"{total} foto(s) · {gente} persona(s) → {hojas} hoja(s) "
                                        f"{self.op.papel.lower()}")

    def _pedir_vista(self):
        if self._pend_vista is not None:
            self.after_cancel(self._pend_vista)
        self._pend_vista = self.after(180, self._dibujar_vista)

    def _dibujar_vista(self):
        self._pend_vista = None
        self._actualizar_info()
        if not self.f_vista.winfo_manager() or not self.personas:
            return
        self._leer_opciones()
        doc, paginas, _ = crear_pdf(self.personas, self.op, dpi=150, cache=self._cache)
        if len(self._cache) > 40:
            self._cache.clear()
        self._pagina = max(0, min(self._pagina, len(doc) - 1))
        cv = self.cv_vista
        W, H = max(100, cv.winfo_width()), max(100, cv.winfo_height())
        page = doc[self._pagina]
        z = min((W - 40) / page.rect.width, (H - 40) / page.rect.height)
        pix = page.get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False)
        self._img_vista = ui.foto_de_pix(pix, self)
        cv.delete("all")
        x, y = (W - pix.width) / 2, (H - pix.height) / 2
        for i, a in ((6, 0.05), (3, 0.08)):                   # sombrita de la hoja
            cv.create_rectangle(x - 1 + i / 2, y + i, x + pix.width + i / 2, y + pix.height + i,
                                fill=ui.mezcla(C["lienzo"], "#000000", a), outline="")
        cv.create_image(x, y, image=self._img_vista, anchor="nw")
        self.lbl_pag.configure(text=f"Hoja {self._pagina + 1} de {len(doc)}  ·  tamaño real al imprimir")
        doc.close()

    def _mover_pagina(self, paso):
        self._pagina += paso
        self._pedir_vista()

    # ------------------------------------------------------------------ salida
    def _guardar_cfg(self):
        self._leer_opciones()
        self.app.cfg["fotos_doc"] = {k: getattr(self.op, k) for k in
                                     ("papel", "margen", "sep", "por_fila", "por_persona", "nombres", "guias")}
        try:
            self.app.guardar_config()
        except Exception:
            pass

    def _pdf_final(self):
        if not self.personas or not any(p.cantidad for p in self.personas):
            messagebox.showinfo("Fotos para documentos", "Pon al menos una foto (cantidad mayor que 0).",
                                parent=self)
            return None
        self._leer_opciones()
        self.config(cursor="watch")
        self.update_idletasks()
        try:
            doc, _p, _a = crear_pdf(self.personas, self.op, dpi=600)
        finally:
            self.config(cursor="")
        self._guardar_cfg()
        return doc

    def guardar_pdf(self):
        doc = self._pdf_final()
        if doc is None:
            return
        ruta = filedialog.asksaveasfilename(parent=self, title="Guardar fotos como PDF", defaultextension=".pdf",
                                            initialfile="fotos para documentos.pdf", filetypes=[("PDF", "*.pdf")])
        if ruta:
            doc.save(ruta, garbage=3, deflate=True)
            self.app.aviso(f"Guardado: {os.path.basename(ruta)}")
        doc.close()

    def imprimir(self):
        doc = self._pdf_final()
        if doc is None:
            return
        app, papel = self.app, PAPELES[self.op.papel][2]
        app._cargar_doc(doc, None)
        app.actual.sugerido = "fotos para documentos"
        app.actual.modificado = True
        app._marcar_pestanas()
        self.destroy()
        from ventana_imprimir import VentanaImprimir
        w = VentanaImprimir(app, app.doc, 0, "fotos para documentos.pdf")
        # tamaño real: las fotos deben salir exactamente a su medida
        try:
            w.v["escala"].set("real")
            w.v["papel"].set(papel)
            w.v["calidad"].set("Alta (600 ppp)")
            w.v["orientacion"].set("vertical")
        except Exception:
            pass

"""
Fotos para documentos: infantil, pasaporte, visa u otra medida, de una o varias personas en la
misma hoja, con margen y separación en milímetros, guías de corte y el nombre en la orilla.
También fotos REDONDAS (botones, dijes) y OVALADAS (medallones), con línea de corte y, para máquina
de botones, el margen extra que se dobla por detrás.

Parte 1 (sin ventanas, se puede probar sola): Persona, recorte(), acomodar(), crear_pdf().
"""
import io
import math

from PIL import Image, ImageChops, ImageEnhance, ImageFilter, ImageDraw

import pymupdf

MM = 72 / 25.4                      # puntos PDF por milímetro

TAMANOS = [("infantil", "Infantil", 25.0, 30.0), ("pasaporte", "Pasaporte", 35.0, 45.0),
           ("visa", "Visa EE. UU.", 50.0, 50.0), ("otra", "Otra medida", 30.0, 40.0)]
# formas: rectangular (documentos), redonda (botones, dijes) y ovalada (medallones). Medidas = lo que se ve.
FORMAS = [("rect", "Rectangular"), ("redonda", "Redonda"), ("ovalada", "Ovalada")]
REDONDAS = [("dije15", "Dije", 15.0, 15.0), ("dije20", "Dije", 20.0, 20.0), ("b25", "Botón", 25.0, 25.0),
            ("b32", "Botón", 32.0, 32.0), ("b44", "Botón", 44.0, 44.0), ("b58", "Botón", 58.0, 58.0),
            ("otra_redonda", "Otro diámetro", 30.0, 30.0)]
OVALADAS = [("ov1520", "Medallón", 15.0, 20.0), ("ov2025", "Medallón", 20.0, 25.0),
            ("ov2535", "Medallón", 25.0, 35.0), ("ov3040", "Medallón", 30.0, 40.0),
            ("otra_oval", "Otra medida", 25.0, 35.0)]
MEDIDAS = {"rect": TAMANOS, "redonda": REDONDAS, "ovalada": OVALADAS}
FORMA_DE = {c: f for f, lista in MEDIDAS.items() for c, *_r in lista}
OTRAS = {"otra", "otra_redonda", "otra_oval"}
POR_CLAVE = {c: (n, w, h) for lista in MEDIDAS.values() for c, n, w, h in lista}
# diámetro del círculo que se recorta para cada molde de máquina de botones (la orilla se dobla por detrás)
CORTE_BOTON = {"b25": 33.0, "b32": 43.0, "b44": 54.0, "b58": 67.0}


def nombre_medida(clave, w, h):
    """«Botón · 3.2 cm», «Medallón · 2 × 2.5 cm», «Infantil · 2.5 × 3 cm»."""
    n = POR_CLAVE[clave][0]
    medida = f"{w / 10:g} cm" if FORMA_DE[clave] == "redonda" else f"{w / 10:g} × {h / 10:g} cm"
    return f"{n} · {medida}"


def corte_boton(diametro):
    """Diámetro a recortar para un botón de ese tamaño: el de su molde o, si no es estándar, +5 mm por lado."""
    for c, d in CORTE_BOTON.items():
        if abs(POR_CLAVE[c][1] - diametro) < 0.01:
            return d
    return diametro + 10.0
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
        self.forma = FORMA_DE[tamano]
        self.doblez = False                         # botones: se imprime más grande (la orilla se dobla)
        self.cara_mm = POR_CLAVE[tamano][1:]        # lo que se ve (en un botón, el frente)
        self.ancho_mm, self.alto_mm = self.cara_mm  # lo que se imprime y se recorta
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

    def poner_tamano(self, clave, ancho=None, alto=None, doblez=None):
        viejo = self.cara_mm[1]
        self.tamano = clave
        self.forma = FORMA_DE[clave]
        if doblez is not None:
            self.doblez = bool(doblez)
        if clave in OTRAS and ancho and alto:
            cara = (float(ancho), float(ancho) if self.forma == "redonda" else float(alto))
        else:
            cara = POR_CLAVE[clave][1:]
        self.cara_mm = cara
        if self.forma == "redonda" and self.doblez:
            d = corte_boton(cara[0])
            self.ancho_mm = self.alto_mm = d
        else:
            self.ancho_mm, self.alto_mm = cara
        self.k *= viejo / cara[1]                   # que la cara conserve su tamaño relativo

    @property
    def con_doblez(self):
        return self.forma == "redonda" and self.doblez

    def firma(self):
        return (self.cx, self.cy, self.k, self.ang, self.luz, self.fondo, self.bn, self.ancho_mm, self.alto_mm,
                self.relleno, self.forma)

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
        """¿El marco queda con partes vacías (la foto no alcanza)? Con el mismo cálculo que el recorte.
        En redondas y ovaladas solo cuenta lo que queda dentro del círculo u óvalo."""
        a = math.radians(self.ang)
        if self.forma != "rect":
            w, h = self.img.size
            co, si = math.cos(a), math.sin(a)
            for i in range(72):
                t = i * math.pi / 36
                u, v = self.k * self.ancho_mm / 2 * math.cos(t), self.k * self.alto_mm / 2 * math.sin(t)
                x, y = self.cx + co * u - si * v, self.cy + si * u + co * v
                if x < -0.5 or y < -0.5 or x > w + 0.5 or y > h + 0.5:
                    return True
            return False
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


def mascara_forma(forma, ancho, alto):
    """Blanco dentro del círculo/óvalo, negro fuera (con orilla suave)."""
    f = 4 if max(ancho, alto) < 1200 else 2
    m = Image.new("L", (ancho * f, alto * f), 0)
    ImageDraw.Draw(m).ellipse((0, 0, ancho * f - 1, alto * f - 1), fill=255)
    return m.resize((ancho, alto), Image.LANCZOS)


def recorte(p, dpi=600):
    """La foto ya encuadrada al tamaño exacto (ancho_mm × alto_mm) a la resolución pedida.
    Redondas y ovaladas: fuera de la forma queda blanco."""
    ancho = max(8, round(p.ancho_mm / 25.4 * dpi))
    alto = max(8, round(p.alto_mm / 25.4 * dpi))
    s = p.k * p.ancho_mm / ancho
    im = ajustar(componer(p, ancho, alto, s, completa=dpi > 200), p)
    if p.forma != "rect":
        im = Image.composite(im, Image.new("RGB", im.size, (255, 255, 255)), mascara_forma(p.forma, ancho, alto))
    return im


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
    if p.ancho_mm > pw - 2 * op.margen or p.alto_mm > ph - 2 * op.margen:
        return 0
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
                q = personas[i]
                if op.guias and q.forma == "rect":
                    page.draw_rect(r, color=(0.62, 0.6, 0.56), width=0.35, dashes="[2 2] 0")
                elif op.guias:
                    # línea de corte continua (para tijera o perforadora). En botones NO se marca el frente
                    # en la hoja (se vería en el botón); eso solo se muestra en el encuadre.
                    page.draw_oval(r, color=(0.5, 0.5, 0.48), width=0.4)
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

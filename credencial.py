"""
Credencial por los dos lados: INE, licencia, credencial de la escuela… Foto del frente y de la vuelta
(tomadas con el celular sobre una mesa) → se enderezan y recortan solas → hoja con frente y vuelta a
tamaño real, una o varias copias, con guías de corte. También «por los dos lados de la hoja» (dúplex).

Parte 1 (sin ventanas): detectar_tarjeta(), Lado, acomodar(), crear_pdf().
11.1: tipos de documento (INE, licencia, escolar, pasaporte…), medida de pasaporte y varios documentos en una
misma hoja (crear_pdf_varios: se acomodan solos, cada uno a su tamaño real).
"""
import io
import math
from collections import Counter

from PIL import Image, ImageChops, ImageFilter, ImageOps

import pymupdf

MM = 72 / 25.4
TAMANOS = [("credencial", "Credencial / INE / licencia · 8.6 × 5.4 cm", 85.6, 54.0),
           ("pasaporte", "Pasaporte (hoja de datos) · 12.5 × 8.8 cm", 125.0, 88.0),
           ("otra", "Otra medida…", 85.6, 54.0)]
MEDIDAS = {t[0]: (t[2], t[3]) for t in TAMANOS}
# 11.1: el nombre de cada tipo (título, archivo e historial)
TIPOS = {"ine": "INE", "licencia": "Licencia", "escolar": "Credencial escolar", "pasaporte": "Pasaporte",
         "otra": "Credencial"}
PAPELES = {"Carta": (215.9, 279.4, "Carta (21.6 × 27.9 cm)"),
           "Oficio": (215.9, 340.0, "Oficio México (21.6 × 34 cm)"),
           "A4": (210.0, 297.0, "A4 (21 × 29.7 cm)")}
MARGEN = 8.0          # mm
SEP = 5.0             # mm entre credenciales
SEP_PAR = 3.0         # mm entre frente y vuelta (lado a lado)


# ====================================================================== detección
def _color_fondo(im):
    w, h = im.size
    mx, my = max(1, w // 50), max(1, h // 50)
    pts = [im.getpixel((x, y)) for x in range(mx, w - mx, max(1, w // 60)) for y in (my, h - 1 - my)] + \
          [im.getpixel((x, y)) for y in range(my, h - my, max(1, h // 60)) for x in (mx, w - 1 - mx)]
    return Counter((r // 12 * 12 + 6, g // 12 * 12 + 6, b // 12 * 12 + 6) for r, g, b in pts).most_common(1)[0][0]


def _mascara(im, fondo, umbral=40):
    r, g, b = ImageChops.difference(im, Image.new("RGB", im.size, fondo)).split()
    dif = ImageChops.lighter(ImageChops.lighter(r, g), b)
    m = dif.point(lambda v: 255 if v > umbral else 0)
    # cerrar huecos (letras, foto de la credencial) y quitar motas sueltas
    m = m.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(5))
    m = m.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
    return m


def detectar_tarjeta(img, aspecto=85.6 / 54):
    """Devuelve (recorte_derecho, ok). ok=False si no se encontró con confianza la orilla de la tarjeta
    (entonces se usa la foto completa)."""
    try:
        chica = img.copy()
        chica.thumbnail((420, 420))
        fondo = _color_fondo(chica)
        m = _mascara(chica, fondo)
        w, h = m.size
        n = sx = sy = sxx = syy = sxy = 0
        datos = m.getdata()
        for i, v in enumerate(datos):
            if v:
                x, y = i % w, i // w
                n += 1
                sx += x
                sy += y
                sxx += x * x
                syy += y * y
                sxy += x * y
        if n < w * h * 0.08 or n > w * h * 0.97:
            return img, False
        mx, my = sx / n, sy / n
        cxx, cyy, cxy = sxx / n - mx * mx, syy / n - my * my, sxy / n - mx * my
        ang = 0.5 * math.degrees(math.atan2(2 * cxy, cxx - cyy))      # eje largo (y hacia abajo)
        if abs(ang) > 45:                                               # tarjeta parada: se acuesta
            ang -= 90 * (1 if ang > 0 else -1)
        # girar la máscara y la foto lo mismo (PIL gira contra el reloj; con y hacia abajo es al revés)
        mg = m.rotate(ang, resample=Image.NEAREST, expand=True, fillcolor=0)
        caja = mg.getbbox()
        if not caja:
            return img, False
        x0, y0, x1, y1 = caja
        bw, bh = x1 - x0, y1 - y0
        relleno = sum(1 for v in mg.crop(caja).getdata() if v) / max(1, bw * bh)
        asp = bw / max(1, bh)
        if asp < 1:
            asp = 1 / asp
        if relleno < 0.82 or not (aspecto * 0.8 < asp < aspecto * 1.25):
            return img, False
        esc = img.width / chica.width
        grande = img.rotate(ang, resample=Image.BICUBIC, expand=True, fillcolor=fondo)
        # la máscara girada y la foto girada tienen el mismo centro: se escala la caja
        cxm, cym = mg.width / 2, mg.height / 2
        cxg, cyg = grande.width / 2, grande.height / 2
        pad = 0.6
        caja_g = (cxg + (x0 - cxm + pad) * esc, cyg + (y0 - cym + pad) * esc,
                  cxg + (x1 - cxm - pad) * esc, cyg + (y1 - cym - pad) * esc)
        rec = grande.crop(tuple(int(round(v)) for v in caja_g))
        if rec.height > rec.width:
            rec = rec.rotate(90, expand=True)
        return rec, True
    except Exception:
        return img, False


# ====================================================================== modelo
class Lado:
    def __init__(self, ruta, img):
        self.ruta, self.original = ruta, img
        self.auto = True
        self.giro = 0                       # múltiplos de 90°
        self._det = None
        self.aspecto = 85.6 / 54            # 11.1: la forma que se busca (pasaporte: 125 / 88)

    def poner_aspecto(self, aspecto):
        if abs(aspecto - self.aspecto) > 0.01:
            self.aspecto, self._det = aspecto, None

    def imagen(self):
        if self.auto:
            if self._det is None:
                self._det = detectar_tarjeta(self.original, self.aspecto)
            im, ok = self._det
            if not ok:
                im = self.original
        else:
            im = self.original
        if self.giro:
            im = im.rotate(-90 * self.giro, expand=True)
        return im

    def detectada(self):
        if self._det is None:
            self._det = detectar_tarjeta(self.original, self.aspecto)
        return self._det[1]


class Opciones:
    def __init__(self):
        self.ancho, self.alto = 85.6, 54.0
        self.papel = "Carta"
        self.copias = 1
        self.duplex = False
        self.guias = True
        self.contraste = False
        self.bn = False


def capacidad(op):
    pw, ph, _ = PAPELES[op.papel]
    if op.duplex:
        cols = int((pw - 2 * MARGEN + SEP) // (op.ancho + SEP))
    else:
        cols = int((pw - 2 * MARGEN + SEP) // (2 * op.ancho + SEP_PAR + SEP))
    filas = int((ph - 2 * MARGEN + SEP) // (op.alto + SEP))
    return max(0, cols) * max(0, filas), max(0, cols), max(0, filas)


def acomodar(op):
    """Lista de páginas; cada una es una lista de («frente»|«vuelta», x, y) en mm."""
    pw, ph, _ = PAPELES[op.papel]
    cap, cols, filas = capacidad(op)
    n = max(1, min(op.copias, cap or 1))
    W, H = op.ancho, op.alto
    if op.duplex:
        ancho_total = cols * W + (cols - 1) * SEP if n >= cols else n * W + (n - 1) * SEP
        x0 = (pw - ancho_total) / 2
        frentes, vueltas = [], []
        for i in range(n):
            c, r = i % cols, i // cols
            x, y = x0 + c * (W + SEP), MARGEN + r * (H + SEP)
            frentes.append(("frente", x, y))
            vueltas.append(("vuelta", pw - x - W, y))          # al voltear por el lado largo cae atrás
        return [frentes, vueltas]
    ancho_par = 2 * W + SEP_PAR
    usados = min(cols, n)
    x0 = (pw - (usados * ancho_par + (usados - 1) * SEP)) / 2
    hoja = []
    for i in range(n):
        c, r = i % cols, i // cols
        x, y = x0 + c * (ancho_par + SEP), MARGEN + r * (H + SEP)
        hoja += [("frente", x, y), ("vuelta", x + W + SEP_PAR, y)]
    return [hoja]


def _preparar(im, op, ancho_px, alto_px):
    im = im.convert("RGB")
    if abs(im.width / im.height - ancho_px / alto_px) < 0.06:
        im = im.resize((ancho_px, alto_px), Image.LANCZOS)
    else:
        im = ImageOps.pad(im, (ancho_px, alto_px), method=Image.LANCZOS, color=(255, 255, 255))
    if op.contraste:
        im = ImageOps.autocontrast(im, cutoff=1).filter(ImageFilter.UnsharpMask(2, 80, 2))
    if op.bn:
        im = im.convert("L").convert("RGB")
    return im


def crear_pdf(frente, vuelta, op, dpi=600):
    """frente/vuelta: Lado o None. Devuelve un documento PyMuPDF."""
    pw, ph, _ = PAPELES[op.papel]
    ancho_px = round(op.ancho / 25.4 * dpi)
    alto_px = round(op.alto / 25.4 * dpi)
    datos = {}
    for clave, lado in (("frente", frente), ("vuelta", vuelta)):
        if lado is None:
            continue
        buf = io.BytesIO()
        _preparar(lado.imagen(), op, ancho_px, alto_px).save(buf, "JPEG", quality=92 if dpi > 200 else 80,
                                                              dpi=(dpi, dpi))
        datos[clave] = buf.getvalue()
    doc = pymupdf.open()
    for elementos in acomodar(op):
        page = doc.new_page(width=pw * MM, height=ph * MM)
        xref = {}
        for clave, x, y in elementos:
            r = pymupdf.Rect(x * MM, y * MM, (x + op.ancho) * MM, (y + op.alto) * MM)
            if clave in datos:
                if clave in xref:
                    page.insert_image(r, xref=xref[clave])
                else:
                    xref[clave] = page.insert_image(r, stream=datos[clave])
            else:
                page.draw_rect(r, color=(0.8, 0.78, 0.74), width=0.5, dashes="[3 3] 0")
                page.insert_text((r.x0 + 8, r.y0 + 16), "falta la " + clave, fontsize=7, color=(0.6, 0.6, 0.6))
            if op.guias:
                page.draw_rect(r + (-1, -1, 1, 1), color=(0.62, 0.6, 0.56), width=0.35, dashes="[2 2] 0")
    return doc


# ====================================================================== 11.1: varios documentos en una hoja
def _unidades(docs, op):
    """Lo que hay que acomodar: por cada copia y cada documento, su par frente+vuelta (o solo el frente si
    no tiene vuelta). En dúplex cada cara va sola y la vuelta cae atrás en la otra cara de la hoja."""
    pw, _ph, _ = PAPELES[op.papel]
    util = pw - 2 * MARGEN
    res = []
    for _c in range(max(1, op.copias)):
        for i, d in enumerate(docs):
            w, h = d["ancho"], d["alto"]
            caras = ["frente"] + (["vuelta"] if d.get("vuelta") is not None else [])
            if op.duplex or len(caras) == 1:
                res.append({"doc": i, "w": w, "h": h, "piezas": [("frente", 0, 0)], "vuelta": len(caras) > 1})
            elif 2 * w + SEP_PAR <= util:           # lado a lado
                res.append({"doc": i, "w": 2 * w + SEP_PAR, "h": h, "piezas": [("frente", 0, 0), ("vuelta", w + SEP_PAR, 0)]})
            else:                                   # no caben lado a lado (pasaporte): uno arriba del otro
                res.append({"doc": i, "w": w, "h": 2 * h + SEP_PAR, "piezas": [("frente", 0, 0), ("vuelta", 0, h + SEP_PAR)]})
    return res


def acomodar_varios(docs, op):
    """Páginas de [(doc, cara, x, y, ancho, alto)] en mm, renglón por renglón, centradas. En dúplex van en
    pares de páginas (frentes / vueltas reflejadas para que al voltear por el lado largo caigan atrás)."""
    pw, ph, _ = PAPELES[op.papel]
    util_w, util_h = pw - 2 * MARGEN, ph - 2 * MARGEN
    paginas, renglones, renglon, y, alto_r, ancho_r = [], [], [], 0.0, 0.0, 0.0

    def cerrar_renglon():
        nonlocal renglon, y, alto_r, ancho_r
        if renglon:
            renglones.append((y, ancho_r, renglon))
            y += alto_r + SEP
        renglon, alto_r, ancho_r = [], 0.0, 0.0

    def cerrar_pagina():
        nonlocal renglones, y
        cerrar_renglon()
        if renglones:
            paginas.append(renglones)
        renglones, y = [], 0.0

    for u in _unidades(docs, op):
        if renglon and ancho_r + SEP + u["w"] > util_w:
            cerrar_renglon()
        if y + u["h"] > util_h and (renglones or renglon):
            cerrar_pagina()
        renglon.append((ancho_r + (SEP if renglon else 0), u))
        ancho_r += (SEP if len(renglon) > 1 else 0) + u["w"]
        alto_r = max(alto_r, u["h"])
    cerrar_pagina()
    salida = []
    for renglones_p in paginas:
        frentes, vueltas = [], []
        for y0, ancho_r, piezas in renglones_p:
            x0 = (pw - ancho_r) / 2
            for dx, u in piezas:
                d = docs[u["doc"]]
                for cara, px, py in u["piezas"]:
                    x, yy = x0 + dx + px, MARGEN + y0 + py
                    frentes.append((u["doc"], cara, x, yy, d["ancho"], d["alto"]))
                    if op.duplex and u.get("vuelta"):
                        vueltas.append((u["doc"], "vuelta", pw - x - d["ancho"], yy, d["ancho"], d["alto"]))
        salida.append(frentes)
        if op.duplex:
            salida.append(vueltas)
    return salida or [[]]


def capacidad_varios(docs, op):
    """Cuántas copias del juego caben en una hoja (una cara si es dúplex)."""
    import copy
    o = copy.copy(op)
    n = 0
    for c in range(1, 41):
        o.copias = c
        pags = acomodar_varios(docs, o)
        if len(pags) > (2 if op.duplex else 1):
            break
        n = c
    return n


def crear_pdf_varios(docs, op, dpi=600):
    """docs: [{"frente": Lado|None, "vuelta": Lado|None, "ancho": mm, "alto": mm}]. Documento PyMuPDF."""
    pw, ph, _ = PAPELES[op.papel]
    datos = {}
    for i, d in enumerate(docs):
        ap, al = round(d["ancho"] / 25.4 * dpi), round(d["alto"] / 25.4 * dpi)
        for cara in ("frente", "vuelta"):
            lado = d.get(cara)
            if lado is None:
                continue
            lado.poner_aspecto(d["ancho"] / d["alto"])
            buf = io.BytesIO()
            _preparar(lado.imagen(), op, ap, al).save(buf, "JPEG", quality=92 if dpi > 200 else 80, dpi=(dpi, dpi))
            datos[(i, cara)] = buf.getvalue()
    doc = pymupdf.open()
    for elementos in acomodar_varios(docs, op):
        page = doc.new_page(width=pw * MM, height=ph * MM)
        xref = {}
        for i, cara, x, y, w, h in elementos:
            r = pymupdf.Rect(x * MM, y * MM, (x + w) * MM, (y + h) * MM)
            clave = (i, cara)
            if clave in datos:
                if clave in xref:
                    page.insert_image(r, xref=xref[clave])
                else:
                    xref[clave] = page.insert_image(r, stream=datos[clave])
            else:
                page.draw_rect(r, color=(0.8, 0.78, 0.74), width=0.5, dashes="[3 3] 0")
                page.insert_text((r.x0 + 8, r.y0 + 16), "falta la " + cara, fontsize=7, color=(0.6, 0.6, 0.6))
            if op.guias:
                page.draw_rect(r + (-1, -1, 1, 1), color=(0.62, 0.6, 0.56), width=0.35, dashes="[2 2] 0")
    return doc

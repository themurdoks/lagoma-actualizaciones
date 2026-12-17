"""
Herramientas de mostrador para la papelería (sin interfaz):
- analizar_pagina: si una página es a color o en blanco y negro (impresión automática)
- comprimir: reduce el tamaño del PDF
- fotos_a_pdf: recorta, endereza y limpia fotos de documentos y las junta en un PDF
"""
import io
import os

import pymupdf
from PIL import Image, ImageChops, ImageFilter, ImageMath, ImageOps, ImageEnhance

# Todo el procesamiento de imágenes usa solo Pillow (sin OpenCV ni NumPy):
# así el programa pesa mucho menos y abre más rápido.

# tamaño "oficio": todo lo que mida más de 30 cm de alto se cobra como oficio
LIMITE_OFICIO_PT = 30 / 2.54 * 72


# ------------------------------------------------------------------ detección de color
def analizar_pagina(page, sensibilidad="detalles"):
    """Devuelve dict con: color (bool), porcentaje de color, cobertura de tinta y tamaño."""
    pix = page.get_pixmap(dpi=50, colorspace=pymupdf.csRGB, alpha=False, annots=True)
    im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    r, g, b = im.split()
    mx = ImageChops.lighter(ImageChops.lighter(r, g), b)
    mn = ImageChops.darker(ImageChops.darker(r, g), b)
    sat = ImageChops.subtract(mx, mn).histogram()           # «qué tan de color» es cada píxel
    total = pix.width * pix.height or 1
    n_color = sum(sat[39:])                                  # píxeles con color visible
    frac_color = n_color / total
    lum = im.convert("L").histogram()
    cobertura = sum(lum[:235]) / total                       # qué tanto de la hoja lleva tinta
    alto_cm = max(page.rect.width, page.rect.height) / 72 * 2.54
    # «cualquiera»: hasta un logotipo pequeño cuenta como color · «detalles»: lo ignora (< 0.12 % de la hoja)
    es_color = n_color >= 3 if sensibilidad == "cualquiera" else frac_color > 0.0012
    return {
        "color": es_color,
        "pct_color": frac_color * 100,
        "cobertura": cobertura * 100,
        "oficio": max(page.rect.width, page.rect.height) > LIMITE_OFICIO_PT,
        "alto_cm": alto_cm,
    }


# ------------------------------------------------------------------ compresión
NIVELES = {
    "ligera": {"dpi": None, "calidad": None, "desc": "Sin tocar imágenes; quita datos sobrantes"},
    "recomendada": {"dpi": 150, "calidad": 70, "desc": "Imágenes a 150 ppp · buena para imprimir y enviar"},
    "maxima": {"dpi": 96, "calidad": 55, "desc": "Imágenes a 96 ppp · solo para ver en pantalla"},
}


def comprimir(doc, ruta_salida, nivel="recomendada", grises=False):
    copia = pymupdf.open("pdf", doc.tobytes())
    n = NIVELES[nivel]
    if n["dpi"]:
        try:
            copia.rewrite_images(dpi_threshold=int(n["dpi"] * 1.3), dpi_target=n["dpi"],
                                 quality=n["calidad"], lossy=True, lossless=True, bitonal=True,
                                 color=True, gray=True, set_to_gray=grises)
        except TypeError:   # versiones de PyMuPDF con otra firma
            copia.rewrite_images(dpi_threshold=int(n["dpi"] * 1.3), dpi_target=n["dpi"], quality=n["calidad"])
    try:
        copia.subset_fonts()
    except Exception:
        pass
    copia.scrub(metadata=False, xml_metadata=True, thumbnails=True, reset_fields=False,
                reset_responses=False, embedded_files=False, attached_files=False, clean_pages=True,
                hidden_text=False, javascript=False, redactions=False, redact_images=0, remove_links=False)
    copia.save(ruta_salida, garbage=4, deflate=True, deflate_images=True, deflate_fonts=True, clean=True,
               use_objstms=1)
    copia.close()
    return os.path.getsize(ruta_salida)


def tam_legible(n):
    for u in ("bytes", "KB", "MB", "GB"):
        if n < 1024 or u == "GB":
            return f"{n:.0f} {u}" if u == "bytes" else f"{n:.1f} {u}"
        n /= 1024


# ------------------------------------------------------------------ fotos a PDF
PAPEL_FOTOS = {
    "Carta": (612, 792), "Oficio México": (612, 964), "A4": (595, 842), "Igual que la foto": None,
}
FILTROS = ["Mejorado", "Escaneo B/N", "Escala de grises", "Original"]


def abrir_imagen(ruta):
    if ruta.lower().endswith((".heic", ".heif")):
        try:
            import pillow_heif
            pillow_heif.register_heif_opener()
        except ImportError:
            raise RuntimeError("Para fotos de iPhone (.HEIC) falta el componente pillow-heif.")
    im = Image.open(ruta)
    im = ImageOps.exif_transpose(im)      # respeta la orientación con que se tomó la foto
    return im.convert("RGB")


def _otsu(hist):
    total = sum(hist)
    suma = sum(i * h for i, h in enumerate(hist))
    sb, wb, mejor, umbral = 0.0, 0, -1.0, 128
    for i, h in enumerate(hist):
        wb += h
        if wb == 0:
            continue
        wf = total - wb
        if wf == 0:
            break
        sb += i * h
        mb, mf = sb / wb, (suma - sb) / wf
        entre = wb * wf * (mb - mf) ** 2
        if entre > mejor:
            mejor, umbral = entre, i
    return umbral


def _area(p):
    return abs(sum(p[i][0] * p[(i + 1) % 4][1] - p[(i + 1) % 4][0] * p[i][1] for i in range(4))) / 2


def _esquinas_de(mascara):
    w, h = mascara.size
    tl = tr = br = bl = None
    for y in range(h):
        caja = mascara.crop((0, y, w, y + 1)).getbbox()
        if not caja:
            continue
        xi, xd = caja[0], caja[2] - 1
        if tl is None or xi + y < tl[0] + tl[1]:
            tl = (xi, y)
        if br is None or xd + y > br[0] + br[1]:
            br = (xd, y)
        if tr is None or xd - y > tr[0] - tr[1]:
            tr = (xd, y)
        if bl is None or xi - y < bl[0] - bl[1]:
            bl = (xi, y)
    return None if tl is None else [tl, tr, br, bl]


def detectar_hoja(im):
    """Busca la hoja dentro de la foto. Devuelve 4 esquinas [sup-izq, sup-der, inf-der, inf-izq]
    en píxeles de la foto original, o None si no la encuentra o la foto ya está recortada.
    Prueba varias pistas: lo más claro, lo menos colorido (el papel es blanco/gris) y ambas juntas."""
    esc = min(1.0, 600 / max(im.size))
    peq = im.resize((max(1, int(im.width * esc)), max(1, int(im.height * esc))), Image.BILINEAR)
    peq = peq.filter(ImageFilter.GaussianBlur(2))
    lum = peq.convert("L")
    r, g, b = peq.split()
    sat = ImageChops.subtract(ImageChops.lighter(ImageChops.lighter(r, g), b),
                              ImageChops.darker(ImageChops.darker(r, g), b))
    sin_color = sat.point(lambda v: max(0, 255 - 4 * v))
    pistas = [lum, ImageChops.multiply(ImageOps.autocontrast(lum), sin_color), sin_color]
    area_img = lum.width * lum.height
    mejor = None
    for canal in pistas:
        t = _otsu(canal.histogram())
        mascara = canal.point(lambda v, t=t: 255 if v > t else 0)
        mascara = mascara.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(5))   # quita manchitas
        esquinas = _esquinas_de(mascara)
        if not esquinas:
            continue
        area_q = _area(esquinas)
        if area_q < area_img * 0.2 or area_q > area_img * 0.97:
            continue                                   # muy chica o ya ocupa toda la foto
        llenado = mascara.histogram()[255] / area_q
        if 0.85 <= llenado <= 1.08:                    # la zona clara tiene forma de hoja
            calidad = abs(1 - llenado)
            if mejor is None or calidad < mejor[0]:
                mejor = (calidad, esquinas)
    if not mejor:
        return None
    return [(x / esc, y / esc) for x, y in mejor[1]]


def _resolver(a, b):
    """Resuelve a·x = b (8×8) por eliminación de Gauss."""
    n = len(b)
    m = [fila[:] + [b[i]] for i, fila in enumerate(a)]
    for c in range(n):
        piv = max(range(c, n), key=lambda f: abs(m[f][c]))
        m[c], m[piv] = m[piv], m[c]
        if abs(m[c][c]) < 1e-12:
            raise ValueError("Esquinas inválidas")
        for f in range(n):
            if f != c:
                k = m[f][c] / m[c][c]
                for j in range(c, n + 1):
                    m[f][j] -= k * m[c][j]
    return [m[i][n] / m[i][i] for i in range(n)]


def enderezar(im, esquinas):
    """Corrige la perspectiva: la hoja inclinada queda como un rectángulo derecho."""
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = esquinas
    dist = lambda a, b: ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5
    ancho = int(max(dist((x2, y2), (x3, y3)), dist((x1, y1), (x0, y0))))
    alto = int(max(dist((x1, y1), (x2, y2)), dist((x0, y0), (x3, y3))))
    destino = [(0, 0), (ancho - 1, 0), (ancho - 1, alto - 1), (0, alto - 1)]
    a, b = [], []
    for (u, v), (x, y) in zip(destino, esquinas):          # de la imagen nueva hacia la foto
        a.append([u, v, 1, 0, 0, 0, -x * u, -x * v]); b.append(x)
        a.append([0, 0, 0, u, v, 1, -y * u, -y * v]); b.append(y)
    coef = _resolver(a, b)
    out = im.transform((ancho, alto), Image.PERSPECTIVE, coef, Image.BICUBIC)
    bx, by = max(2, int(ancho * 0.006)), max(2, int(alto * 0.006))      # quita el filo de la mesa
    return out.crop((bx, by, ancho - bx, alto - by))


def _fondo(gris):
    """Estima la iluminación del papel (sombras incluidas) a baja resolución, rápido."""
    peq = gris.resize((max(8, gris.width // 4), max(8, gris.height // 4)), Image.BILINEAR)
    peq = peq.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MedianFilter(9))
    return peq.resize(gris.size, Image.BILINEAR)


def _dividir(canal, fondo, escala):
    return ImageMath.lambda_eval(
        lambda a: a["convert"](a["min"](a["float"](a["c"]) * escala / (a["float"](a["f"]) + 1), 255), "L"),
        c=canal, f=fondo)


def aplicar_filtro(im, filtro):
    if filtro == "Original":
        return im
    gris = im.convert("L")
    fondo = _fondo(gris)
    if filtro == "Escala de grises":
        return ImageOps.autocontrast(_dividir(gris, fondo, 250), cutoff=0.5).convert("RGB")
    if filtro == "Escaneo B/N":
        norm = _dividir(gris, fondo, 255)                  # quita sombras y fondo gris
        u = min(225, max(150, _otsu(norm.histogram())))
        return norm.point(lambda v: 255 if v > u else 0).convert("RGB")
    # Mejorado: blanquea el fondo conservando colores
    bandas = [_dividir(c, fondo, 245) for c in im.split()]
    out = Image.merge("RGB", bandas)
    out = ImageEnhance.Contrast(out).enhance(1.15)
    return ImageEnhance.Sharpness(out).enhance(1.3)


def procesar_foto(ruta, recortar=True, filtro="Mejorado", giro=0, esquinas=None, max_lado=None):
    im = abrir_imagen(ruta)
    if max_lado and max(im.size) > max_lado:          # versión reducida para vista previa
        f = max_lado / max(im.size)
        im = im.resize((int(im.width * f), int(im.height * f)))
    if recortar:
        esq = esquinas if esquinas is not None else detectar_hoja(im)
        if esq is not None:
            im = enderezar(im, esq)
    if giro:
        im = im.rotate(-giro, expand=True)
    return aplicar_filtro(im, filtro)


def fotos_a_pdf(elementos, papel="Carta", margen_mm=0, calidad=80, progreso=None):
    """elementos: lista de dicts {ruta, recortar, filtro, giro}. Devuelve un pymupdf.Document."""
    doc = pymupdf.open()
    m = margen_mm * 72 / 25.4
    for i, e in enumerate(elementos, 1):
        if progreso:
            progreso(i, len(elementos))
        im = procesar_foto(e["ruta"], e.get("recortar", True), e.get("filtro", "Mejorado"), e.get("giro", 0))
        # limitar resolución a ~200 ppp en carta para que el PDF no pese de más
        lado = max(im.size)
        if lado > 2400:
            f = 2400 / lado
            im = im.resize((int(im.width * f), int(im.height * f)))
        buf = io.BytesIO()
        if e.get("filtro") == "Escaneo B/N":
            im.convert("1").save(buf, "PNG", optimize=True)
        else:
            im.save(buf, "JPEG", quality=calidad, optimize=True)
        tam = PAPEL_FOTOS.get(papel)
        if tam is None:
            w, h = im.width * 72 / 200, im.height * 72 / 200
        else:
            w, h = tam
            if im.width > im.height:          # foto horizontal → hoja horizontal
                w, h = h, w
        page = doc.new_page(width=w, height=h)
        page.insert_image(pymupdf.Rect(m, m, w - m, h - m), stream=buf.getvalue(), keep_proportion=True)
    return doc

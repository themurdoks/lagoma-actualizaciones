"""
Preparación e impresión de PDFs: rangos, páginas por hoja, folleto, escala,
escala de grises, dúplex automático o manual.

1) armar_trabajo(doc, opciones)  -> PDF nuevo ya "impuesto" (listo para imprimir)
2) imprimir_windows(trabajo, opciones) -> lo manda a la impresora (Windows, GDI)
"""
import math
import os
import sys
import time
import pymupdf

# Tamaños de papel en puntos (1 pt = 1/72 pulgada) y su código DMPAPER de Windows
PAPELES = {
    "Carta (21.6 × 27.9 cm)": ((612, 792), 1),
    "Oficio México (21.6 × 34 cm)": ((612, 964), 0),
    "Legal / Oficio US (21.6 × 35.6 cm)": ((612, 1008), 5),
    "A4 (21 × 29.7 cm)": ((595, 842), 9),
    "A5 (14.8 × 21 cm)": ((420, 595), 11),
    "Doble carta / Tabloide (27.9 × 43.2 cm)": ((792, 1224), 3),
    "Igual que el documento": (None, 0),
}

# páginas por hoja -> (columnas, filas, hoja_horizontal)
REJILLAS = {1: (1, 1, None), 2: (2, 1, True), 4: (2, 2, False),
            6: (3, 2, True), 9: (3, 3, False), 16: (4, 4, False)}


class Opciones:
    def __init__(self):
        self.impresora = None
        self.rango = "todas"          # todas | actual | personalizado
        self.rango_texto = ""
        self.pagina_actual = 0
        self.subconjunto = "todas"    # todas | impares | pares
        self.inverso = False          # imprimir de la última a la primera
        self.copias = 1
        self.intercalar = True
        self.modo = "normal"          # normal | nup | folleto
        self.por_hoja = 2
        self.orden_nup = "horizontal"  # horizontal (Z) | vertical (N)
        self.bordes = False
        self.hojas_por_cuadernillo = 0  # 0 = un solo folleto
        self.lectura_derecha = False    # folleto que abre a la derecha (árabe/manga)
        self.libro_portada = True       # libro: la página 1 va sola a la derecha, como portada
        self.lomo_mm = 6                # libro: espacio central entre las dos páginas
        self.poster_cols = 2            # póster: hojas a lo ancho (1-12)
        self.poster_filas = 2           # póster: hojas a lo alto (1-12)
        self.traslape_mm = 8            # póster: parte repetida entre hojas para pegarlas
        self.poster_por = "hojas"       # póster: «hojas» (cuántas a lo ancho/alto) o «medida» (en cm)
        self.poster_ancho_cm = 60.0     # póster por medida: tamaño que se quiere (cabe dentro, sin deformar)
        self.poster_alto_cm = 90.0
        self.poster_recortar = True     # póster: quitar el margen blanco de la página antes de ampliarla
        self.poster_hojas = ""          # póster: reimprimir solo estas hojas («A2, B1»); vacío = todas
        self.marcas_corte = True
        self.hoja_guia = True
        self.papel = "Carta (21.6 × 27.9 cm)"
        self.orientacion = "auto"     # auto | vertical | horizontal
        self.escala = "ajustar"       # ajustar | real | personalizada
        self.escala_pct = 100
        self.margen_mm = 5
        self.grises = False
        self.rebaja_tinta = 0.0       # 11.8: 0 a 0.7: fotos y colores fuertes más claros (el texto normal no cambia)
        self.version_doc = None       # 11.8: cambia con cada edición (None = no guardar copia)
        self.ahorro_tinta = False     # páginas de fondo oscuro → fondo claro (mismo diseño, poca tinta)
        self.modo_color = "color"     # color | bn | rangos | auto
        self.auto_bn = set()          # «auto»: páginas detectadas en blanco y negro
        self.impresora_bn = None      # segunda impresora solo para las hojas en blanco y negro
        self.numerar = False          # número pequeño en cada hoja para juntarlas después
        self.rango_color = ""         # «rangos»: páginas que van a color   (ej. 1-6)
        self.rango_bn = ""            # «rangos»: páginas en blanco y negro (ej. 7-12, 40-60)
        self.anotaciones = True
        self.duplex = "no"            # no | largo | corto | manual
        self.reversos_invertidos = False
        self.dpi = 300


# ------------------------------------------------------------ selección de páginas
def paginas_seleccionadas(doc, op):
    from pdf_core import parsear_rangos
    n = len(doc)
    op._bn = set()
    if op.modo_color == "rangos":
        col = set(parsear_rangos(op.rango_color, n)) if op.rango_color.strip() else set()
        bn = set(parsear_rangos(op.rango_bn, n)) if op.rango_bn.strip() else set()
        if not col and not bn:
            raise ValueError("Escribe qué páginas van a color y/o cuáles en blanco y negro.")
        repetidas = sorted(col & bn)
        if repetidas:
            lista = ", ".join(str(p + 1) for p in repetidas[:6])
            if len(repetidas) == 1:
                raise ValueError(f"La página {lista} está a la vez en color y en blanco y negro.")
            raise ValueError(f"Las páginas {lista} están a la vez en color y en blanco y negro.")
        op._bn = bn
        pags = sorted(col | bn)
    elif op.rango == "actual":
        pags = [op.pagina_actual]
    elif op.rango == "personalizado":
        pags = parsear_rangos(op.rango_texto, n)
    else:
        pags = list(range(n))
    if op.modo_color == "bn":
        op._bn = set(range(n))
    elif op.modo_color == "auto":
        op._bn = set(op.auto_bn)
    if op.subconjunto == "impares":
        pags = [p for p in pags if (p + 1) % 2 == 1]
    elif op.subconjunto == "pares":
        pags = [p for p in pags if (p + 1) % 2 == 0]
    if not pags:
        raise ValueError("No hay páginas que imprimir con esa selección.")
    return pags


_CACHE_FUENTE = {}


def limpiar_cache():
    _CACHE_FUENTE.clear()


def _fuente(doc, op):
    """Copia del documento con anotaciones integradas (o quitadas). Se prepara una sola vez por
    diálogo de impresión: los cambios de opciones solo reacomodan, ya no vuelven a copiar todo.
    11.8: la copia se reconoce por «version_doc» (documento + número de edición), nunca por id(doc): Python
    reutiliza esos números y podía salir otro archivo, o la versión de antes de editar."""
    rebaja = float(getattr(op, "rebaja_tinta", 0) or 0)
    claro = bool(getattr(op, "ahorro_tinta", False))
    pags = tuple(sorted(set(paginas_seleccionadas(doc, op)))) if (rebaja or claro) else ()
    base = getattr(op, "version_doc", None)
    if base is None:
        copia = _fuente_nueva(doc, op, pags)
        return rebajar_tinta(copia, rebaja, pags) if rebaja else copia
    clave = (base, doc.page_count, bool(op.anotaciones), claro, pags if claro else ())
    datos = _CACHE_FUENTE.get(clave)
    if datos is not None:
        copia = pymupdf.open("pdf", datos)
    else:
        copia = _fuente_nueva(doc, op, pags)
        while len(_CACHE_FUENTE) >= 2:
            _CACHE_FUENTE.pop(next(iter(_CACHE_FUENTE)), None)
        _CACHE_FUENTE[clave] = copia.tobytes()
    return rebajar_tinta(copia, rebaja, pags) if rebaja else copia


def _fuente_nueva(doc, op, pags=None):
    copia = pymupdf.open("pdf", doc.tobytes())
    for page in copia:
        if not op.anotaciones:
            for a in list(page.annots()):
                page.delete_annot(a)
    try:
        copia.bake(annots=op.anotaciones, widgets=True)
    except Exception:
        pass
    enderezar_paginas(copia)
    if getattr(op, "ahorro_tinta", False):
        ahorrar_tinta(copia, pags=pags)
    return copia


# ------------------------------------------------------------------ tinta
OSCURA = 0.45            # una página cuya «tinta» pasa de esto tiene el fondo oscuro
MUCHA_TINTA = 0.35       # desde aquí se avisa
TINTA_TEXTO = 0.06       # lo que gasta una hoja normal de texto


def _gris_chico(page, ppp=18):
    from PIL import Image
    z = ppp / 72
    pix = page.get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False)
    return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


def tinta_de(im):
    """Qué tanto de la hoja se cubre de tinta (0 = blanca, 1 = toda negra), de una imagen RGB chica."""
    from PIL import ImageStat
    return 1 - ImageStat.Stat(im.convert("L")).mean[0] / 255


def fondo_oscuro(im):
    """¿Es un diseño con fondo oscuro parejo? Las fotos no: invertirles la luz las echa a perder (11.8)."""
    from PIL import Image, ImageChops
    if tinta_de(im) < OSCURA:
        return False
    im = im.convert("RGB").resize((90, 116), Image.BOX)
    cols = im.quantize(24).convert("RGB").getcolors(256) or []
    if not cols:
        return False
    _n, c = max(cols)
    if 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2] > 110:
        return False
    a, b, d = ImageChops.difference(im, Image.new("RGB", im.size, c)).split()
    dif = ImageChops.lighter(ImageChops.lighter(a, b), d)
    return sum(dif.histogram()[:14]) >= 0.35 * im.width * im.height


def aclarar(im):
    """Fondo oscuro → blanco sin cambiar el diseño: se invierte la luz (L de Lab) de lo que es oscuro o
    grisáceo (fondo, letras), los colores vivos (rojo, amarillo…) se quedan como están y el color que
    queda de fondo se vuelve blanco. Azul marino → blanco; letras blancas → negras."""
    from PIL import Image, ImageChops, ImageFilter, ImageOps
    try:
        l, a, b = im.convert("LAB").split()
    except Exception:
        return ImageOps.invert(im)
    # croma (qué tan vivo es el color) aproximado con |a-128| + |b-128|
    ca = a.point(lambda v: abs(v - 128))
    cb = b.point(lambda v: abs(v - 128))
    croma = ImageChops.add(ca, cb)
    vivo = croma.point(lambda v: 0 if v < 30 else (255 if v > 50 else int((v - 30) * 255 / 20)))
    l2 = Image.composite(l, ImageOps.invert(l), vivo)
    # lo que no es vivo pierde casi todo su color (un fondo azul marino no debe quedar lila)
    gris = Image.new("L", im.size, 128)
    a2, b2 = Image.composite(a, gris, vivo), Image.composite(b, gris, vivo)
    out = Image.merge("LAB", (l2, a2, b2)).convert("RGB")
    # el fondo (color más común en las orillas) → blanco
    w, h = out.size
    mx, my = max(1, w // 60), max(1, h // 60)          # un poco adentro: la orilla puede traer una línea
    borde = [out.getpixel((x, y)) for x in range(mx, w - mx, max(1, w // 40)) for y in (my, h - 1 - my)] + \
            [out.getpixel((x, y)) for y in range(my, h - my, max(1, h // 40)) for x in (mx, w - 1 - mx)]
    from collections import Counter
    fondo = Counter((r // 8 * 8 + 4, g // 8 * 8 + 4, b // 8 * 8 + 4) for r, g, b in borde).most_common(1)[0][0]
    r_, g_, b_ = ImageChops.difference(out, Image.new("RGB", out.size, fondo)).split()
    dif = ImageChops.lighter(ImageChops.lighter(r_, g_), b_)          # la mayor diferencia de los 3 canales
    cerca = dif.point(lambda v: 255 if v < 22 else (0 if v > 44 else int((44 - v) * 255 / 22)))
    cerca = cerca.filter(ImageFilter.GaussianBlur(0.6))
    return Image.composite(Image.new("RGB", out.size, (255, 255, 255)), out, cerca)


def _mascara_tinta(im, cajas=(), ppp=72):
    """11.8: dónde hay tinta «cargada» (fotos, fondos, bloques de color): 255 ahí y 0 en el texto normal y lo
    blanco. «cajas» = rectángulos de las fotos en píxeles: la foto se aclara pareja, no a manchas."""
    from PIL import Image, ImageChops, ImageFilter, ImageOps, ImageStat
    r, g, b = im.convert("RGB").split()
    tinta = ImageOps.invert(ImageChops.darker(ImageChops.darker(r, g), b))       # el amarillo también gasta
    radio = max(1.0, 3 / 25.4 * ppp / 2)
    densa = tinta.filter(ImageFilter.BoxBlur(radio)).point(lambda v: 0 if v < 82 else (255 if v > 118 else int((v - 82) * 255 / 36)))
    lado = max(3, int(radio * 2) | 1)
    # solo cuentan las zonas con un bloque macizo (≥ 4 mm de tinta seguida): un título grande no se decolora
    chico = (max(1, im.width // 3), max(1, im.height // 3))
    macizo = tinta.filter(ImageFilter.MinFilter(max(3, int(4 / 25.4 * ppp) | 1))).point(lambda v: 255 if v > 70 else 0)
    zona = densa.point(lambda v: 255 if v else 0).resize(chico, Image.BOX).point(lambda v: 255 if v > 60 else 0)
    crece = ImageChops.darker(macizo.resize(chico, Image.BOX).point(lambda v: 255 if v else 0), zona)
    for _ in range(400):
        sig = ImageChops.darker(crece.filter(ImageFilter.MaxFilter(5)), zona)
        if sig.tobytes() == crece.tobytes():
            break
        crece = sig
    densa = ImageChops.darker(densa, crece.filter(ImageFilter.MaxFilter(3)).resize(im.size, Image.BILINEAR))
    masc = densa.filter(ImageFilter.MaxFilter(lado)).filter(ImageFilter.GaussianBlur(radio / 3))
    for x0, y0, x1, y1 in cajas:
        c = (max(0, int(x0)), max(0, int(y0)), min(im.width, int(round(x1))), min(im.height, int(round(y1))))
        if c[2] - c[0] > 2 and c[3] - c[1] > 2 and ImageStat.Stat(tinta.crop(c)).mean[0] > 75:
            masc.paste(255, c)               # foto de verdad (una hoja escaneada con texto casi no tiene tinta)
    return masc


def _cajas_fotos(page, z):
    try:
        return [tuple(v * z for v in pymupdf.Rect(x["bbox"])) for x in page.get_image_info()]
    except Exception:
        return []


def _hoja_chica(page, ppp, tope=1000):
    from PIL import Image
    z = min(ppp / 72, tope / max(1, page.rect.width, page.rect.height))
    pix = page.get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False)
    return Image.frombytes("RGB", (pix.width, pix.height), pix.samples), z


def rebajar_tinta(doc, cuanto, pags=None):
    """11.8: aclara fotos, fondos y colores fuertes poniendo encima un velo blanco solo donde hay mucha tinta.
    La página sigue siendo la misma (letras nítidas): no se convierte en imagen."""
    import io
    from PIL import Image
    cuanto = max(0.0, min(0.7, float(cuanto or 0)))
    if not cuanto:
        return doc
    for i in (pags or range(len(doc))):
        try:
            page = doc[i]
            im, z = _hoja_chica(page, 72)
            masc = _mascara_tinta(im, _cajas_fotos(page, z), z * 72)
            if not masc.getbbox():
                continue
            velo = Image.new("RGBA", im.size, (255, 255, 255, 0))
            velo.putalpha(masc.point(lambda v: int(v * cuanto + 0.5)))
            buf = io.BytesIO()
            velo.save(buf, "PNG")
            if not page.is_wrapped:
                page.wrap_contents()
            page.insert_image(page.rect, stream=buf.getvalue(), keep_proportion=False)
        except Exception:
            continue
    return doc


def tinta_pagina(page):
    """11.8: (tinta, oscura, tinta con fondo claro, parte rebajable, parte rebajable con fondo claro), de 0 a 1.
    Al rebajar «p», la hoja gasta: tinta − p × rebajable."""
    from PIL import ImageChops, ImageOps, ImageStat
    im, z = _hoja_chica(page, 36)

    def rebajable(x, cajas):
        neg = ImageOps.invert(x.convert("L"))
        return ImageStat.Stat(ImageChops.multiply(neg, _mascara_tinta(x, cajas, z * 72))).mean[0] / 255
    t, d = tinta_de(im), rebajable(im, _cajas_fotos(page, z))
    if not fondo_oscuro(im):
        return t, False, t, d, d
    cl = aclarar(im)
    return t, True, tinta_de(cl), d, rebajable(cl, [(0, 0, cl.width, cl.height)])


def resumen_tinta(datos):
    """De {página: tinta_pagina} a lo que muestra la tarjeta. Los promedios son de las hojas cargadas (o de todas)."""
    if not datos:
        return None
    pesadas = [p for p in sorted(datos) if datos[p][0] >= MUCHA_TINTA]
    sobre = [datos[p] for p in (pesadas or sorted(datos))]
    prom = [round(sum(x[k] for x in sobre) / len(sobre), 4) for k in (0, 2, 3, 4)]
    return {"pesadas": [p + 1 for p in pesadas], "oscuras": sum(1 for x in datos.values() if x[1]),
            "t": prom[0], "tc": prom[1], "d": prom[2], "dc": prom[3], "texto": TINTA_TEXTO, "total": len(datos),
            "algo": max(x[3] for x in datos.values()) > 0.01}


def analizar_tinta(doc, maximo=60):
    """[(tinta, oscura, tinta_si_se_aclara)] por página (las primeras «maximo»)."""
    res = []
    for i in range(min(len(doc), maximo)):
        try:
            im = _gris_chico(doc[i])
            t = tinta_de(im)
            res.append((t, t >= OSCURA, tinta_de(aclarar(im)) if t >= OSCURA else t))
        except Exception:
            res.append((0.0, False, 0.0))
    return res


def ahorrar_tinta(doc, ppp=250, pags=None):
    """Cambia en el documento (copia para imprimir) las páginas de fondo oscuro por su versión clara."""
    import io
    for i in (pags or range(len(doc))):
        page = doc[i]
        try:
            if not fondo_oscuro(_gris_chico(page)):
                continue
            from PIL import Image
            z = ppp / 72
            pix = page.get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False)
            im = aclarar(Image.frombytes("RGB", (pix.width, pix.height), pix.samples))
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=90)
            r = page.rect
            nueva = doc.new_page(pno=i, width=r.width, height=r.height)
            nueva.insert_image(nueva.rect, stream=buf.getvalue())
            doc.delete_page(i + 1)
        except Exception:
            continue
    return doc


def enderezar_paginas(doc):
    """Páginas con giro guardado (/Rotate 90, 180 o 270, común en PDF escaneados o de oficinas de
    gobierno): se dejan derechas «de verdad». Al acomodarlas en la hoja, show_pdf_page dibuja el
    contenido sin ese giro, y por eso salían de lado en la vista previa y en la impresión."""
    for page in doc:
        if page.rotation:
            try:
                page.remove_rotation()            # conserva cómo se ve, pero con giro 0
            except Exception:
                pass
    return doc


def _tam_papel(op, ref_rect, horizontal):
    tam = PAPELES[op.papel][0]
    if tam is None:
        w, h = ref_rect.width, ref_rect.height
        tam = (min(w, h), max(w, h))
    w, h = tam
    if horizontal is True:
        return max(w, h), min(w, h)
    if horizontal is False:
        return min(w, h), max(w, h)
    return w, h


def _registrar(op, hoja, num):
    mapa = op.__dict__.setdefault("_mapa", {})
    lista = mapa.setdefault(hoja.number, [])
    if num is not None:
        lista.append(num)


def hoja_gris(op, i):
    """¿La hoja i del trabajo se imprime en blanco y negro?"""
    if op.modo_color == "bn" or (op.modo_color == "color" and op.grises):
        return True
    if op.modo_color not in ("rangos", "auto"):
        return False
    fuentes = getattr(op, "_mapa", {}).get(i, [])
    return all(p in op._bn for p in fuentes)        # hoja con solo páginas B/N (o en blanco)


def _colocar(destino, celda, src, num, op, permitir_rotar=True):
    """Dibuja la página 'num' de 'src' dentro del rectángulo 'celda'."""
    _registrar(op, destino, num)
    if num is None:
        return
    sp = src[num]
    sw, sh = sp.rect.width, sp.rect.height
    rot = 0
    if permitir_rotar and (sw > sh) != (celda.width > celda.height) and abs(sw - sh) > 1:
        rot = 90
        sw, sh = sh, sw
    if op.escala == "ajustar":
        f = min(celda.width / sw, celda.height / sh)
    elif op.escala == "real":
        f = min(1.0, celda.width / sw, celda.height / sh) if op.modo != "normal" else 1.0
    else:
        f = op.escala_pct / 100.0
    w, h = sw * f, sh * f
    cx, cy = (celda.x0 + celda.x1) / 2, (celda.y0 + celda.y1) / 2
    r = pymupdf.Rect(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
    destino.show_pdf_page(r, src, num, rotate=rot, keep_proportion=True)
    if op.bordes:
        destino.draw_rect(r, color=(0.4, 0.4, 0.4), width=0.5)


def _margen(op):
    return op.margen_mm * 72 / 25.4


# ------------------------------------------------------------ armado
def armar_trabajo(doc, op):
    """Devuelve un PDF nuevo con las hojas tal como saldrán de la impresora.
    Para dúplex manual, las hojas impares del resultado son frentes y las pares reversos."""
    out = _armar_base(doc, op)
    if op.numerar and len(out) > 1:
        total = len(out)
        for i, hoja in enumerate(out):
            r = hoja.rect
            txt = f"{i + 1}/{total}"
            ancho = pymupdf.get_text_length(txt, fontsize=6.5)
            hoja.insert_text((r.width - ancho - 7, r.height - 6), txt, fontsize=6.5, color=(0.55, 0.55, 0.55))
    return out


def _armar_base(doc, op):
    pags = paginas_seleccionadas(doc, op)
    if op.modo == "poster":
        return _armar_poster(doc, pags, op)
    if op.inverso and op.modo not in ("folleto", "libro"):
        pags = pags[::-1]
    src = _fuente(doc, op)
    out = pymupdf.open()
    m = _margen(op)
    op._mapa = {}

    if op.modo == "normal":
        for n in pags:
            sr = src[n].rect
            if op.orientacion == "vertical":
                horiz = False
            elif op.orientacion == "horizontal":
                horiz = True
            else:
                horiz = sr.width > sr.height
            if PAPELES[op.papel][0] is None and op.escala != "personalizada":
                w, h = (sr.width, sr.height) if (sr.width > sr.height) == horiz else (sr.height, sr.width)
            else:
                w, h = _tam_papel(op, sr, horiz)
            hoja = out.new_page(width=w, height=h)
            celda = pymupdf.Rect(m, m, w - m, h - m) if op.escala == "ajustar" else hoja.rect
            # si la persona eligió vertical u horizontal, la página se pone derecha (no se gira para llenar)
            _colocar(hoja, celda, src, n, op, permitir_rotar=op.orientacion == "auto")

    elif op.modo == "nup":
        cols, filas, horiz = REJILLAS[op.por_hoja]
        if op.orientacion == "vertical":
            horiz = False
        elif op.orientacion == "horizontal":
            horiz = True
        elif op.por_hoja == 1:
            horiz = src[pags[0]].rect.width > src[pags[0]].rect.height
        w, h = _tam_papel(op, src[pags[0]].rect, horiz)
        if (w > h) and cols < filas or (w < h) and cols > filas:
            cols, filas = filas, cols
        cw, ch = (w - 2 * m) / cols, (h - 2 * m) / filas
        sep = 4
        for i in range(0, len(pags), cols * filas):
            hoja = out.new_page(width=w, height=h)
            for k, n in enumerate(pags[i:i + cols * filas]):
                if op.orden_nup == "vertical":
                    c, f = divmod(k, filas)
                else:
                    f, c = divmod(k, cols)
                celda = pymupdf.Rect(m + c * cw + sep, m + f * ch + sep,
                                     m + (c + 1) * cw - sep, m + (f + 1) * ch - sep)
                _colocar(hoja, celda, src, n, op)

    elif op.modo == "libro":
        # 2 en 1 como libro abierto: páginas consecutivas lado a lado, con lomo al centro
        w, h = _tam_papel(op, src[pags[0]].rect, True)
        if PAPELES[op.papel][0] is None:
            pr = src[pags[0]].rect
            w, h = 2 * min(pr.width, pr.height), max(pr.width, pr.height)
        lomo = op.lomo_mm * 72 / 25.4
        izq = pymupdf.Rect(m, m, w / 2 - lomo / 2, h - m)
        der = pymupdf.Rect(w / 2 + lomo / 2, m, w - m, h - m)
        lista = ([None] if op.libro_portada else []) + list(pags)
        if op.inverso:
            lista = lista[::-1]
        for i in range(0, len(lista), 2):
            a = lista[i]
            b = lista[i + 1] if i + 1 < len(lista) else None
            if op.lectura_derecha:
                a, b = b, a
            hoja = out.new_page(width=w, height=h)
            _colocar(hoja, izq, src, a, op)
            _colocar(hoja, der, src, b, op)
            if op.bordes:
                hoja.draw_line((w / 2, m), (w / 2, h - m), color=(0.75, 0.75, 0.75), width=0.4, dashes="[3 3] 0")

    elif op.modo == "folleto":
        w, h = _tam_papel(op, src[pags[0]].rect, True)        # hoja horizontal doblada a la mitad
        if PAPELES[op.papel][0] is None:                       # "igual que el documento": hoja = 2 páginas
            pr = src[pags[0]].rect
            w, h = 2 * min(pr.width, pr.height), max(pr.width, pr.height)
        izq = pymupdf.Rect(m, m, w / 2 - m / 2, h - m)
        der = pymupdf.Rect(w / 2 + m / 2, m, w - m, h - m)
        for grupo in _cuadernillos(pags, op.hojas_por_cuadernillo):
            for frente, reverso in _imposicion_folleto(grupo):
                for (a, b) in (frente, reverso):
                    if op.lectura_derecha:
                        a, b = b, a
                    hoja = out.new_page(width=w, height=h)
                    _colocar(hoja, izq, src, a, op)
                    _colocar(hoja, der, src, b, op)
    src.close()
    return out


def area_con_contenido(page, umbral=245):
    """Rectángulo de la página que tiene algo impreso (sin el margen blanco alrededor).
    Se mira una imagen pequeña de la página: rápido aun en hojas escaneadas."""
    r = page.rect
    try:
        from PIL import Image, ImageOps
        z = 60 / 72                                         # ~60 ppp alcanza para encontrar la orilla
        pix = page.get_pixmap(matrix=pymupdf.Matrix(z, z), colorspace=pymupdf.csGRAY, alpha=False)
        im = Image.frombytes("L", (pix.width, pix.height), pix.samples)
        # lo que no es casi blanco cuenta como contenido (se ignoran motas sueltas con un filtro mínimo)
        tinta = ImageOps.invert(im).point(lambda v: 255 if v > 255 - umbral else 0)
        from PIL import ImageFilter
        tinta = tinta.filter(ImageFilter.MinFilter(3))
        caja = tinta.getbbox()
        if not caja:
            return r
        x0, y0, x1, y1 = caja
        sx, sy = r.width / pix.width, r.height / pix.height
        holgura = 4                                          # un respiro de ~1.5 mm alrededor
        recorte = pymupdf.Rect(r.x0 + x0 * sx - holgura, r.y0 + y0 * sy - holgura,
                               r.x0 + x1 * sx + holgura, r.y0 + y1 * sy + holgura) & r
        # si casi no cambia (menos de 3 % por lado), no vale la pena recortar
        if recorte.width > r.width * 0.94 and recorte.height > r.height * 0.94:
            return r
        return recorte if recorte.width > 20 and recorte.height > 20 else r
    except Exception:
        return r


def _normalizada(src, n, recortar=False):
    """Copia de la página con su rotación ya aplicada (para recortar el póster en coordenadas simples).
    recortar=True: sin el margen blanco alrededor (así el dibujo llena el póster)."""
    sp = src[n]
    clip = area_con_contenido(sp) if recortar else sp.rect
    tmp = pymupdf.open()
    p = tmp.new_page(width=clip.width, height=clip.height)
    p.show_pdf_page(p.rect, src, n, clip=clip)
    return tmp


MAX_HOJAS_LADO = 15                 # póster: máximo de hojas a lo ancho o a lo alto


def plan_poster(rect_pagina, op):
    """Calcula orientación de hoja, escala, cuántas hojas y tamaño final del póster.
    Por «hojas»: se dan columnas × filas y se calcula la medida.
    Por «medida»: se dan los cm deseados; la página cabe dentro sin deformarse y se calculan las hojas
    (y si conviene la hoja vertical u horizontal: la que use menos hojas)."""
    m = _margen(op)
    t = op.traslape_mm * 72 / 25.4
    mejor = None
    orient = getattr(op, "orientacion", "auto")
    opciones = (False, True) if orient not in ("vertical", "horizontal") else ((orient == "horizontal"),)
    if getattr(op, "poster_por", "hojas") == "medida":
        aw = max(5.0, float(op.poster_ancho_cm)) / 2.54 * 72
        ah = max(5.0, float(op.poster_alto_cm)) / 2.54 * 72
        esc = min(aw / rect_pagina.width, ah / rect_pagina.height)
        tot_w, tot_h = rect_pagina.width * esc, rect_pagina.height * esc
        for horiz in opciones:
            w, h = _tam_papel(op, rect_pagina, horiz)
            uw, uh = w - 2 * m, h - 2 * m
            paso_w, paso_h = max(1.0, uw - t), max(1.0, uh - t)
            cols = max(1, math.ceil((tot_w - t) / paso_w - 1e-6))
            filas = max(1, math.ceil((tot_h - t) / paso_h - 1e-6))
            cand = {"horiz": horiz, "w": w, "h": h, "uw": uw, "uh": uh, "esc": esc, "m": m, "t": t,
                    "cols": cols, "filas": filas}
            # menos hojas gana; si empatan, la que desperdicia menos papel
            clave = (cols * filas, (cols * uw - tot_w) * (filas * uh - tot_h))
            if mejor is None or clave < mejor["_clave"]:
                cand["_clave"] = clave
                mejor = cand
        p = mejor
        p["demasiado"] = p["cols"] > MAX_HOJAS_LADO or p["filas"] > MAX_HOJAS_LADO
        p["cols"], p["filas"] = min(p["cols"], MAX_HOJAS_LADO), min(p["filas"], MAX_HOJAS_LADO)
        if p["demasiado"]:                                  # se ajusta al máximo de hojas
            tot_w = p["cols"] * p["uw"] - (p["cols"] - 1) * t
            tot_h = p["filas"] * p["uh"] - (p["filas"] - 1) * t
            p["esc"] = min(p["esc"], tot_w / rect_pagina.width, tot_h / rect_pagina.height)
    else:
        cols, filas = max(1, op.poster_cols), max(1, op.poster_filas)
        for horiz in opciones:
            w, h = _tam_papel(op, rect_pagina, horiz)
            uw, uh = w - 2 * m, h - 2 * m                       # área imprimible de cada hoja
            tot_w, tot_h = cols * uw - (cols - 1) * t, filas * uh - (filas - 1) * t
            esc = min(tot_w / rect_pagina.width, tot_h / rect_pagina.height)
            if mejor is None or esc > mejor["esc"] * 1.001:
                mejor = {"horiz": horiz, "w": w, "h": h, "uw": uw, "uh": uh, "esc": esc, "m": m, "t": t}
        p = mejor
        p["cols"], p["filas"] = cols, filas
        p["demasiado"] = False
    p["ancho_cm"] = rect_pagina.width * p["esc"] / 72 * 2.54
    p["alto_cm"] = rect_pagina.height * p["esc"] / 72 * 2.54
    p["orientacion"] = "horizontal" if p["w"] > p["h"] else "vertical"
    return p


# ------------------------------------------------------------ póster: ¿se verá nítido?
def nitidez_poster(base_page, p):
    """Resolución que tendrán las imágenes de la página impresas al tamaño del póster.
    Devuelve (ppp_minimo o None si no hay fotos/escaneos, nivel, texto) — nivel: ok | suave | borroso | pixeleado.
    El texto y los dibujos del PDF son vectores: se imprimen nítidos a cualquier tamaño."""
    r = base_page.rect
    area = abs(r) or 1
    peor = None
    try:
        for info in base_page.get_image_info():
            caja = pymupdf.Rect(info["bbox"]) & r
            if caja.is_empty or abs(caja) < area * 0.05:      # iconos o logos chicos no cuentan
                continue
            pulgadas = caja.width * p["esc"] / 72
            if pulgadas <= 0 or not info.get("width"):
                continue
            ppp = info["width"] / pulgadas
            peor = ppp if peor is None else min(peor, ppp)
    except Exception:
        return None, "ok", ""
    if peor is None:
        return None, "ok", "Solo texto y dibujos: se verá nítido a cualquier tamaño."
    if peor >= 150:
        return peor, "ok", f"Se verá nítido ({peor:.0f} ppp)."
    if peor >= 100:
        return peor, "suave", f"Se verá bien de lejos, un poco suave de cerca ({peor:.0f} ppp)."
    if peor >= 60:
        return peor, "borroso", f"La imagen se verá borrosa a este tamaño ({peor:.0f} ppp)."
    return peor, "pixeleado", f"La imagen se verá pixeleada (cuadritos) a este tamaño ({peor:.0f} ppp)."


def medida_nitida(base_page, p, ppp=150):
    """Tamaño máximo (ancho, alto en cm) al que la imagen se sigue viendo nítida."""
    ppp_actual, _, _ = nitidez_poster(base_page, p)
    if not ppp_actual:
        return None
    f = ppp_actual / ppp
    return p["ancho_cm"] * f, p["alto_cm"] * f


def etiqueta_hoja(f, c):
    return f"{_letra_fila(f)}{c + 1}"


def hojas_elegidas(texto):
    """«A2, b1 c3» → {"A2", "B1", "C3»}. Vacío = todas (None)."""
    import re
    elegidas = {m.upper() for m in re.findall(r"[A-Za-z]\d{1,2}", texto or "")}
    return elegidas or None


def _letra_fila(i):
    return "ABCDEFGHIJKLMNOPQRSTUVWXYZ"[i] if i < 26 else str(i + 1)


def base_poster(doc, n, op):
    """La página tal como entra al póster (girada y, si se pidió, sin el margen blanco)."""
    src = _fuente(doc, op)
    try:
        return _normalizada(src, n, getattr(op, "poster_recortar", False))
    finally:
        src.close()


def _armar_poster(doc, pags, op):
    src = _fuente(doc, op)
    out = pymupdf.open()
    op._mapa = {}
    op._etiquetas = []                                   # qué hoja es cada una (para la vista previa)
    op._plan_poster = None
    solo = hojas_elegidas(getattr(op, "poster_hojas", ""))
    for n in pags:
        base = _normalizada(src, n, getattr(op, "poster_recortar", False))
        r = base[0].rect
        p = plan_poster(r, op)
        p["marcas"] = op.marcas_corte
        if op._plan_poster is None:
            op._plan_poster = p
        cols, filas, esc, uw, uh, t, m = p["cols"], p["filas"], p["esc"], p["uw"], p["uh"], p["t"], p["m"]
        tot_w, tot_h = r.width * esc, r.height * esc
        area_w, area_h = cols * uw - (cols - 1) * t, filas * uh - (filas - 1) * t
        ox, oy = (area_w - tot_w) / 2, (area_h - tot_h) / 2          # centrado dentro del mosaico
        if op.hoja_guia and not solo:                    # al reimprimir unas hojas, la guía no hace falta
            _hoja_guia(out, base, p, n, len(pags) > 1)
            _registrar(op, out[len(out) - 1], n)
            op._etiquetas.append("Hoja guía")
        for f in range(filas):
            for c in range(cols):
                if solo and etiqueta_hoja(f, c) not in solo:
                    continue
                op._etiquetas.append(f"Hoja {etiqueta_hoja(f, c)}" + (f" · pág. {n + 1}" if len(pags) > 1 else ""))
                hoja = out.new_page(width=p["w"], height=p["h"])
                _registrar(op, hoja, n)
                # región del póster (en puntos del póster) que cubre esta hoja
                x0, y0 = c * (uw - t), f * (uh - t)
                vis = pymupdf.Rect(x0, y0, x0 + uw, y0 + uh) & pymupdf.Rect(ox, oy, ox + tot_w, oy + tot_h)
                if not vis.is_empty:
                    clip = pymupdf.Rect((vis.x0 - ox) / esc, (vis.y0 - oy) / esc, (vis.x1 - ox) / esc, (vis.y1 - oy) / esc)
                    destino = pymupdf.Rect(m + vis.x0 - x0, m + vis.y0 - y0, m + vis.x1 - x0, m + vis.y1 - y0)
                    hoja.show_pdf_page(destino, base, 0, clip=clip)
                _marcas_hoja(hoja, p, f, c, n if len(pags) > 1 else None)
        base.close()
    src.close()
    if solo and len(out) == 0:
        raise ValueError("Ninguna de esas hojas existe en este póster (revisa las letras y números).")
    return out


def _marcas_hoja(hoja, p, f, c, num_pag):
    w, h, m, t, uw, uh = p["w"], p["h"], p["m"], p["t"], p["uw"], p["uh"]
    gris = (0.55, 0.55, 0.55)
    etiqueta = f"{_letra_fila(f)}{c + 1}  ·  fila {f + 1} de {p['filas']}, columna {c + 1} de {p['cols']}"
    if num_pag is not None:
        etiqueta = f"Pág. {num_pag + 1} · " + etiqueta
    if m >= 8:
        hoja.insert_text((m, max(7, m - 3)), etiqueta, fontsize=min(6.5, m - 2), color=gris)
    if p.get("marcas", True) and t > 0:
        # línea punteada donde se recorta/encima la siguiente hoja (lado derecho e inferior)
        if c < p["cols"] - 1:
            x = m + uw - t
            hoja.draw_line((x, m), (x, m + uh), color=gris, width=0.4, dashes="[2 3] 0")
        if f < p["filas"] - 1:
            y = m + uh - t
            hoja.draw_line((m, y), (m + uw, y), color=gris, width=0.4, dashes="[2 3] 0")
    if p.get("marcas", True):
        L = min(10, m * 0.9)
        for (x, y, dx, dy) in ((m, m, -1, -1), (m + uw, m, 1, -1), (m, m + uh, -1, 1), (m + uw, m + uh, 1, 1)):
            hoja.draw_line((x + dx * 2, y), (x + dx * (2 + L), y), color=gris, width=0.3)
            hoja.draw_line((x, y + dy * 2), (x, y + dy * (2 + L)), color=gris, width=0.3)


def _hoja_guia(out, base, p, n, varias):
    """Primera hoja: miniatura del póster con la cuadrícula y la letra/número de cada hoja."""
    w, h = _tam_papel_guia(p)
    hoja = out.new_page(width=w, height=h)
    titulo = "Guía de armado del póster" + (f" · página {n + 1}" if varias else "")
    hoja.insert_text((40, 52), titulo, fontsize=16, color=(0.12, 0.13, 0.19))
    sub = (f"{p['cols']} × {p['filas']} hojas  ·  tamaño final aprox. {p['ancho_cm']:.0f} × {p['alto_cm']:.0f} cm"
           f"  ·  traslape {p['t'] / 72 * 25.4:.0f} mm")
    hoja.insert_text((40, 72), sub, fontsize=9.5, color=(0.43, 0.44, 0.5))
    r = base[0].rect
    caja = pymupdf.Rect(40, 92, w - 40, h - 70)
    f = min(caja.width / r.width, caja.height / r.height)
    dw, dh = r.width * f, r.height * f
    dest = pymupdf.Rect(caja.x0 + (caja.width - dw) / 2, caja.y0, caja.x0 + (caja.width - dw) / 2 + dw, caja.y0 + dh)
    hoja.show_pdf_page(dest, base, 0)
    rosa = (0.9, 0.33, 0.49)
    for i in range(p["cols"] + 1):
        x = dest.x0 + dw * i / p["cols"]
        hoja.draw_line((x, dest.y0), (x, dest.y1), color=rosa, width=0.8)
    for j in range(p["filas"] + 1):
        y = dest.y0 + dh * j / p["filas"]
        hoja.draw_line((dest.x0, y), (dest.x1, y), color=rosa, width=0.8)
    tam = max(5, min(14, dw / p["cols"] / 4))
    for j in range(p["filas"]):
        for i in range(p["cols"]):
            cx = dest.x0 + dw * (i + 0.5) / p["cols"]
            cy = dest.y0 + dh * (j + 0.5) / p["filas"]
            txt = f"{_letra_fila(j)}{i + 1}"
            ancho = pymupdf.get_text_length(txt, fontsize=tam)
            hoja.draw_rect(pymupdf.Rect(cx - ancho / 2 - 3, cy - tam * 0.8, cx + ancho / 2 + 3, cy + tam * 0.45),
                           color=None, fill=(1, 1, 1), fill_opacity=0.85)
            hoja.insert_text((cx - ancho / 2, cy + tam * 0.3), txt, fontsize=tam, color=rosa)
    hoja.insert_text((40, h - 44), "Recorta por la línea punteada de cada hoja y pega encima de la siguiente "
                                   "(de izquierda a derecha y de arriba hacia abajo).", fontsize=8.5,
                     color=(0.43, 0.44, 0.5))


def _tam_papel_guia(p):
    return p["w"], p["h"]


def _cuadernillos(pags, hojas):
    if not hojas or hojas <= 0:
        return [pags]
    por = hojas * 4
    return [pags[i:i + por] for i in range(0, len(pags), por)]


def _imposicion_folleto(pags):
    """Orden de folleto clásico (grapa al centro). Rellena con blancas hasta múltiplo de 4.
    Devuelve por hoja: ((izq, der) del frente, (izq, der) del reverso)."""
    lista = list(pags) + [None] * ((-len(pags)) % 4)
    n = len(lista)
    hojas = []
    for i in range(n // 4):
        frente = (lista[n - 1 - 2 * i], lista[2 * i])
        reverso = (lista[2 * i + 1], lista[n - 2 - 2 * i])
        hojas.append((frente, reverso))
    return hojas


def plurales(t):
    """«1 hoja(s)» → «1 hoja», «3 hoja(s)» → «3 hojas» (y «1 páginas» → «1 página»)."""
    import re
    t = re.sub(r"(\d+) (\w+)\(s\)", lambda m: f"{m[1]} {m[2]}" + ("" if m[1] == "1" else "s"), t)
    return re.sub(r"(?<![\d.,])1 páginas\b", "1 página", t)


def resumen(doc, op):
    return plurales(_resumen(doc, op))


def _resumen(doc, op):
    pags = paginas_seleccionadas(doc, op)
    if op.modo == "poster":
        base = base_poster(doc, pags[0], op)
        p = plan_poster(base[0].rect, op)
        base.close()
        solo = hojas_elegidas(getattr(op, "poster_hojas", ""))
        if solo:
            existen = [etiqueta_hoja(f, c) for f in range(p["filas"]) for c in range(p["cols"])]
            hojas = [e for e in existen if e in solo]
            return (f"Reimprimir {len(hojas) * len(pags)} hoja(s) del póster {p['cols']}×{p['filas']}: "
                    + (", ".join(hojas) or "ninguna"))
        hojas = p["cols"] * p["filas"] * len(pags) + (len(pags) if op.hoja_guia else 0)
        txt = (f"Póster {p['cols']}×{p['filas']} ({'horizontales' if p['orientacion'] == 'horizontal' else 'verticales'})"
               f" · {p['ancho_cm']:.0f} × {p['alto_cm']:.0f} cm · {hojas} hoja(s){' con guía' if op.hoja_guia else ''}")
        return txt + (f" · {len(pags)} páginas" if len(pags) > 1 else "")
    if op.modo == "libro":
        caras = (len(pags) + (1 if op.libro_portada else 0) + 1) // 2
        if op.duplex != "no":
            return f"{len(pags)} páginas → {caras} cara(s) 2 en 1 en {-(-caras // 2)} hoja(s)"
        return f"{len(pags)} páginas → {caras} hoja(s) 2 en 1"
    if op.modo == "folleto":
        lados = sum(len(g) + (-len(g)) % 4 for g in _cuadernillos(pags, op.hojas_por_cuadernillo)) // 2
        hojas = lados // 2
        return f"{len(pags)} páginas → {hojas} hoja(s) por los dos lados, para doblar a la mitad"
    if op.modo == "nup":
        lados = -(-len(pags) // op.por_hoja)
    else:
        lados = len(pags)
    if op.duplex != "no":
        return f"{len(pags)} páginas → {lados} cara(s) en {-(-lados // 2)} hoja(s)"
    return f"{len(pags)} páginas → {lados} hoja(s)"


# ------------------------------------------------------------ impresión en Windows
ERROR_DIRECTA = ""


def hay_impresion_directa():
    global ERROR_DIRECTA
    if not sys.platform.startswith("win"):
        return False
    try:
        import win32print, win32gui  # noqa: F401   (ya no usa win32ui: así no depende de MFC)
        return True
    except Exception as ex:
        ERROR_DIRECTA = str(ex)
        return False


ERROR_IMPRESORAS = ""          # último problema al leer las impresoras (se muestra en la ventana)


def _impresoras_pywin32():
    import win32print
    flags = win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
    return [p[2] for p in win32print.EnumPrinters(flags)]


def _impresoras_ctypes():
    """Lo mismo que EnumPrinters pero directo con la API de Windows (no depende de pywin32)."""
    import ctypes
    from ctypes import wintypes

    class INFO4(ctypes.Structure):
        _fields_ = [("pPrinterName", wintypes.LPWSTR), ("pServerName", wintypes.LPWSTR),
                    ("Attributes", wintypes.DWORD)]

    f = ctypes.WinDLL("winspool.drv", use_last_error=True).EnumPrintersW
    flags = 0x2 | 0x4                                  # LOCAL | CONNECTIONS
    necesario, cuantos = wintypes.DWORD(), wintypes.DWORD()
    f(flags, None, 4, None, 0, ctypes.byref(necesario), ctypes.byref(cuantos))
    if not necesario.value:
        err = ctypes.get_last_error()
        if err and err != 122:                         # 122 = búfer pequeño (normal)
            raise OSError(err, ctypes.FormatError(err))
        return []
    buf = ctypes.create_string_buffer(necesario.value)
    if not f(flags, None, 4, buf, necesario, ctypes.byref(necesario), ctypes.byref(cuantos)):
        err = ctypes.get_last_error()
        raise OSError(err, ctypes.FormatError(err))
    arr = ctypes.cast(buf, ctypes.POINTER(INFO4))
    return [arr[i].pPrinterName for i in range(cuantos.value)]


def _impresoras_registro():
    """Último recurso: la lista que Windows guarda para el usuario."""
    import winreg
    nombres = []
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows NT\CurrentVersion\Devices") as k:
        i = 0
        while True:
            try:
                nombres.append(winreg.EnumValue(k, i)[0])
            except OSError:
                break
            i += 1
    return nombres


def _predeterminada():
    try:
        import win32print
        return win32print.GetDefaultPrinter()
    except Exception:
        pass
    try:
        import ctypes
        from ctypes import wintypes
        n = wintypes.DWORD(0)
        g = ctypes.WinDLL("winspool.drv").GetDefaultPrinterW
        g(None, ctypes.byref(n))
        buf = ctypes.create_unicode_buffer(n.value or 1)
        if g(buf, ctypes.byref(n)):
            return buf.value
    except Exception:
        pass
    return None


def cola_impresion_activa():
    """True/False si se puede saber si el servicio «Cola de impresión» está corriendo; None si no se sabe."""
    try:
        import subprocess
        r = subprocess.run(["sc", "query", "Spooler"], capture_output=True, text=True,
                           creationflags=0x08000000, timeout=5)
        if "RUNNING" in r.stdout:
            return True
        if "STOPPED" in r.stdout or "STOP_PENDING" in r.stdout:
            return False
    except Exception:
        pass
    return None


_CACHE_IMPRESORAS = {"t": 0.0, "res": None, "hilo": None}
VIGENCIA_CACHE = 120           # segundos que se reutiliza la lista (se renueva sola en segundo plano)


def listar_impresoras(usar_cache=True):
    """Devuelve (nombres, predeterminada).
    Preguntarle a Windows por las impresoras puede tardar (sobre todo con impresoras compartidas en
    red), así que el programa la pide en segundo plano al abrir y la ventana de imprimir la toma lista."""
    import time
    c = _CACHE_IMPRESORAS
    if usar_cache and c["res"] is not None and c["res"][0]:
        if time.time() - c["t"] > VIGENCIA_CACHE:
            precargar_impresoras()                       # sirve la que hay y se renueva para la próxima
        return list(c["res"][0]), c["res"][1]
    res = _listar_impresoras()
    c["res"], c["t"] = res, time.time()
    return list(res[0]), res[1]


def precargar_impresoras():
    """Lee la lista de impresoras en un hilo aparte (no bloquea la ventana)."""
    import threading
    import time
    c = _CACHE_IMPRESORAS
    if c["hilo"] is not None and c["hilo"].is_alive():
        return c["hilo"]

    def trabajo():
        try:
            res = _listar_impresoras()
            c["res"], c["t"] = res, time.time()
        except Exception:
            pass
    c["hilo"] = threading.Thread(target=trabajo, name="impresoras", daemon=True)
    c["hilo"].start()
    return c["hilo"]


def _listar_impresoras():
    """Prueba tres caminos para que la lista nunca se quede vacía sin motivo."""
    global ERROR_IMPRESORAS
    ERROR_IMPRESORAS = ""
    errores = []
    nombres = []
    for metodo in (_impresoras_pywin32, _impresoras_ctypes, _impresoras_registro):
        try:
            nombres = [n for n in metodo() if n]
        except Exception as ex:
            errores.append(f"{metodo.__name__}: {ex}")
            continue
        if nombres:
            break
    nombres = list(dict.fromkeys(nombres))
    if not nombres:
        if cola_impresion_activa() is False:
            ERROR_IMPRESORAS = ("El servicio «Cola de impresión» de Windows está detenido. "
                                "Inícialo (Servicios › Cola de impresión › Iniciar) y vuelve a abrir esta ventana.")
        elif errores:
            ERROR_IMPRESORAS = "No se pudieron leer las impresoras: " + errores[0]
        else:
            ERROR_IMPRESORAS = "Windows no reporta ninguna impresora instalada en este equipo."
    pred = _predeterminada()
    if pred not in nombres:
        pred = nombres[0] if nombres else None
    return nombres, pred


DM_ORIENTATION, DM_PAPERSIZE, DM_COPIES, DM_COLOR, DM_DUPLEX = 0x1, 0x2, 0x100, 0x800, 0x1000
# banderas de DocumentProperties (wingdi.h); pywin32 no siempre las expone en win32print
DM_OUT_BUFFER, DM_IN_PROMPT, DM_IN_BUFFER = 2, 4, 8


DM_PAPERLENGTH, DM_PAPERWIDTH, DM_FORMNAME, PAPEL_USUARIO = 0x4, 0x8, 0x10000, 256


def _decimas(papel):
    """Ancho y alto del papel en décimas de milímetro (como los da Windows), o None («Igual que el documento»)."""
    pts = PAPELES[papel][0]
    return tuple(round(v * 254 / 72) for v in pts) if pts else None


def medidas_de(impresora):
    """11.6: [(código, ancho, alto, nombre)] de los papeles del controlador, en décimas de mm ([] si no se sabe)."""
    t, lista = _MEDIDAS.get(impresora, (0, None))
    if lista is not None and time.time() - t < 120:
        return lista
    lista = []
    try:
        import win32print
        h = win32print.OpenPrinter(impresora)
        try:
            puerto = win32print.GetPrinter(h, 2)["pPortName"]
        finally:
            win32print.ClosePrinter(h)
        cods, tams, noms = (win32print.DeviceCapabilities(impresora, puerto, c) for c in (2, 3, 16))
        lista = [(int(c), int(t["x"]), int(t["y"]), str(n).strip()) for c, t, n in zip(cods, tams, noms)]
    except Exception:
        lista = []
    _MEDIDAS[impresora] = (time.time(), lista)
    return lista


_MEDIDAS = {}


def buscar_papel(medidas, papel, actual=None):
    """El papel de la impresora que mide lo mismo que el elegido (±2.5 mm). Gana el que ya esté puesto en
    «Propiedades» (p. ej. «Carta sin bordes»), luego el código normal de Windows y luego la medida más cercana."""
    quiero = _decimas(papel)
    if not quiero:
        return None
    fijo, halladas = PAPELES[papel][1], []
    for m in medidas:
        dif = max(abs(m[1] - quiero[0]), abs(m[2] - quiero[1]))
        if dif <= 25 and m[0] != PAPEL_USUARIO:
            halladas.append((0 if m[0] == actual else 1 if m[0] == fijo else 2, dif, m))
    return min(halladas, key=lambda x: x[:2])[2] if halladas else None


def _poner_papel(dm, impresora, papel):
    """11.6: pide el papel por su medida, para que «Oficio México» también sea automático."""
    quiero, codigo = _decimas(papel), PAPELES[papel][1]
    if not quiero:
        return
    medidas = medidas_de(impresora)
    m = buscar_papel(medidas, papel, dm.PaperSize if dm.Fields & DM_PAPERSIZE else None)
    if m:
        codigo = m[0]
    elif medidas:
        if es_etiquetas(impresora):
            return                                  # 10.3: la de etiquetas se queda con su papel
        if _REVISADOS.get((impresora, papel)) is False:
            return                                  # ya se comprobó que no acepta esa medida: se queda con el suyo
        codigo = PAPEL_USUARIO                      # no lo tiene en su lista: se le pide la medida exacta
    elif not codigo or es_etiquetas(impresora):
        return
    dm.Fields &= ~(DM_PAPERLENGTH | DM_PAPERWIDTH | DM_FORMNAME)
    if codigo == PAPEL_USUARIO:
        dm.PaperWidth, dm.PaperLength = quiero
        dm.Fields |= DM_PAPERLENGTH | DM_PAPERWIDTH
    dm.PaperSize = codigo if codigo < 32768 else codigo - 65536
    dm.Fields |= DM_PAPERSIZE


def revisar_papel(impresora, papel, devmode=None):
    """11.6: ¿la impresora va a usar de verdad ese papel? dict con estado:
    ok (lo tiene) | medida (acepta la medida exacta) | no (saldría en otro) — o None si no se puede saber."""
    quiero = _decimas(papel)
    medidas = medidas_de(impresora) if quiero and impresora else []
    if not medidas or es_etiquetas(impresora):
        return None
    m = buscar_papel(medidas, papel, devmode.PaperSize if devmode is not None else None)
    if m:
        return {"estado": "ok", "nombre": m[3]}
    clave = (impresora, papel)
    if clave not in _REVISADOS:
        real = None
        try:
            import win32gui
            import win32print
            op = Opciones()
            op.papel = papel
            hdc = win32gui.CreateDC("WINSPOOL", impresora, _devmode(impresora, op, False))
            try:
                real = [win32print.GetDeviceCaps(hdc, a) * 254 / max(1, win32print.GetDeviceCaps(hdc, b))
                        for a, b in ((110, 88), (111, 90))]          # tamaño físico y puntos por pulgada
            finally:
                win32gui.DeleteDC(hdc)
        except Exception:
            return None                             # no contestó: mejor no alarmar
        _REVISADOS[clave] = all(abs(r - q) <= 40 for r, q in zip(real, quiero))
    if _REVISADOS[clave]:
        return {"estado": "medida", "nombre": ""}
    otro = next((p for p in PAPELES if p != papel and _decimas(p) and buscar_papel(medidas, p)
                 and 0 <= _decimas(p)[0] - quiero[0] <= 40 and 0 <= _decimas(p)[1] - quiero[1] <= 250), None)
    return {"estado": "no", "nombre": "", "otro": otro}


_REVISADOS = {}


def _devmode(impresora, op, horizontal, base=None, gris=None):
    import win32print
    h = win32print.OpenPrinter(impresora)
    try:
        dm = base or win32print.GetPrinter(h, 2)["pDevMode"]
        dm.Orientation = 2 if horizontal else 1
        dm.Fields |= DM_ORIENTATION
        _poner_papel(dm, impresora, op.papel)
        dm.Copies = 1
        dm.Fields |= DM_COPIES
        gris = op.grises if gris is None else gris
        dm.Color = 1 if gris else 2           # 1 = monocromo, 2 = color
        dm.Fields |= DM_COLOR
        if op.duplex in ("largo", "corto"):
            dm.Duplex = 2 if op.duplex == "largo" else 3
            dm.Fields |= DM_DUPLEX
        elif op.duplex in ("no", "manual"):
            dm.Duplex = 1
            dm.Fields |= DM_DUPLEX
        try:
            win32print.DocumentProperties(0, h, impresora, dm, dm, DM_IN_BUFFER | DM_OUT_BUFFER)
        except Exception:
            pass
        return dm
    finally:
        win32print.ClosePrinter(h)


SOLO_BN = set()          # impresoras marcadas «usar siempre en blanco y negro» (pestaña Configuración)


_MONO = {}


def es_monocromo(impresora):
    """10.6.1: la impresora no tiene color según su controlador (p. ej. Brother DCP-L5650DN, láser B/N)."""
    if impresora in _MONO:
        return _MONO[impresora]
    res = False
    try:
        import win32print
        h = win32print.OpenPrinter(impresora)
        try:
            puerto = win32print.GetPrinter(h, 2)["pPortName"]
        finally:
            win32print.ClosePrinter(h)
        res = win32print.DeviceCapabilities(impresora, puerto, 32) == 0      # DC_COLORDEVICE
    except Exception:
        res = False
    _MONO[impresora] = res
    return res


def solo_bn(impresora):
    return bool(impresora) and (impresora in SOLO_BN or es_monocromo(impresora))


import re as _re
_ETIQUETAS = _re.compile(r"\bQL-|\bTD-\d|\bPT-[PE]?\d|label|etiquet|zebra|\bZ[DTP]\d|\bGK\d|\bTSC\b|dymo|\bXP-\d+B", _re.I)


_DRIVERS = {}


def controlador_de(impresora):
    """Nombre del controlador (p. ej. «Brother QL-800»), aunque la impresora se haya renombrado a «Brother»."""
    if impresora in _DRIVERS:
        return _DRIVERS[impresora]
    nombre = ""
    try:
        import win32print
        h = win32print.OpenPrinter(impresora)
        try:
            nombre = win32print.GetPrinter(h, 2).get("pDriverName") or ""
        finally:
            win32print.ClosePrinter(h)
    except Exception:
        nombre = ""
    _DRIVERS[impresora] = nombre
    return nombre


def es_etiquetas(impresora):
    """Impresoras de etiquetas o de rollo (Brother QL/TD/PT, Zebra, Dymo, TSC…): no llevan hojas Carta.
    10.6.1: se revisa el nombre, el controlador (por si la renombraron, p. ej. «Brother») y los papeles que
    acepta: si no tiene ni Carta ni A4 ni Oficio, es de etiquetas o de rollo."""
    if not impresora:
        return False
    if _ETIQUETAS.search(impresora) or _ETIQUETAS.search(controlador_de(impresora)):
        return True
    papeles = papeles_de(impresora)
    return bool(papeles) and not (papeles & {1, 5, 9, 14, 41})


_PAPELES_IMPRESORA = {}


def papeles_de(impresora):
    """Los tamaños de papel que acepta el controlador (códigos DMPAPER), o None si no se puede saber."""
    if impresora in _PAPELES_IMPRESORA:
        return _PAPELES_IMPRESORA[impresora]
    res = None
    try:
        import win32print
        h = win32print.OpenPrinter(impresora)
        try:
            puerto = win32print.GetPrinter(h, 2)["pPortName"]
        finally:
            win32print.ClosePrinter(h)
        res = set(int(x) for x in win32print.DeviceCapabilities(impresora, puerto, 2))   # DC_PAPERS
    except Exception:
        res = None
    _PAPELES_IMPRESORA[impresora] = res
    return res


def dos_impresoras(op):
    return bool(op.impresora_bn) and op.impresora_bn != op.impresora and op.modo_color != "color"


def plan_impresion(trabajo, op, paginas=None):
    """Decide qué hojas van a qué impresora y en qué orden.
    Devuelve (trabajos, mixtas): trabajos = [(impresora, gris, [hojas])]; mixtas = hojas que a doble
    cara tienen una cara a color y otra en B/N (van completas a la impresora de color)."""
    paginas = list(range(len(trabajo))) if paginas is None else list(paginas)
    duplex = op.duplex in ("largo", "corto")
    gris = {p: hoja_gris(op, p) for p in paginas}
    mixtas = 0
    if duplex:                         # una hoja física no se puede partir entre dos impresoras
        for k in range(0, len(paginas), 2):
            par = paginas[k:k + 2]
            if len(par) == 2 and gris[par[0]] != gris[par[1]]:
                mixtas += 1
                gris[par[0]] = gris[par[1]] = False
    copias = max(1, op.copias)
    if op.intercalar:
        juegos = [paginas] * copias
    else:
        juegos = [[p for p in paginas for _ in range(copias)]]
    trabajos = []
    dos = dos_impresoras(op)
    for juego in juegos:
        if dos:
            # cada impresora recibe sus hojas en orden; un trabajo por impresora y por juego
            for g in (False, True):
                hojas = [p for p in juego if gris[p] == g]
                if hojas:
                    trabajos.append((op.impresora_bn if g else op.impresora, g, hojas))
        else:
            for p in juego:            # tramos seguidos con el mismo modo de color, en orden
                if trabajos and trabajos[-1][1] == gris[p] and trabajos[-1][0] == op.impresora:
                    trabajos[-1][2].append(p)
                else:
                    trabajos.append((op.impresora, gris[p], [p]))
    if not dos and op.intercalar and copias > 1:
        # unir tramos iguales consecutivos que vienen de juegos distintos
        unidos = []
        for t in trabajos:
            if unidos and unidos[-1][0] == t[0] and unidos[-1][1] == t[1]:
                unidos[-1][2].extend(t[2])
            else:
                unidos.append((t[0], t[1], list(t[2])))
        trabajos = unidos
    return trabajos, mixtas


def guia_intercalar(trabajo, op, paginas=None):
    """Texto que explica qué hojas salen de cada impresora, para juntarlas en orden."""
    trabajos, mixtas = plan_impresion(trabajo, op, paginas)
    paginas = list(range(len(trabajo))) if paginas is None else list(paginas)
    gris = {}
    for _, g, hojas in trabajos:
        for p in hojas:
            gris[p] = g
    tramos = []
    for p in paginas:
        g = gris.get(p, False)
        if tramos and tramos[-1][0] == g and tramos[-1][2] == p - 1:
            tramos[-1][2] = p
        else:
            tramos.append([g, p, p])
    nombre = lambda g: (op.impresora_bn if (g and dos_impresoras(op)) else op.impresora) or "PDF"
    lineas = []
    for g, a, b in tramos:
        rango = f"Hoja {a + 1}" if a == b else f"Hojas {a + 1} a {b + 1}"
        lineas.append(f"{rango}: {'BLANCO Y NEGRO' if g else 'COLOR'}  →  {nombre(g)}")
    n_bn = sum(1 for p in paginas if gris.get(p))
    resumen = (f"{len(paginas) - n_bn} hoja(s) a color · {n_bn} en blanco y negro"
               + (f" · {mixtas} hoja(s) a doble cara con caras mezcladas van a color" if mixtas else ""))
    return plurales(resumen), lineas


def imprimir_windows(trabajo, op, titulo="Documento", paginas=None, progreso=None, devmode_base=None,
                     devmode_bn=None):
    """Envía las hojas a la(s) impresora(s). Las hojas a color y las de blanco y negro se mandan en
    trabajos separados, cada uno con el modo de color correcto, para que el blanco y negro use solo
    tinta negra. Con dos impresoras, cada una recibe solo sus hojas, en orden."""
    trabajos, _ = plan_impresion(trabajo, op, paginas)
    if not trabajos:
        return
    duplex = op.duplex in ("largo", "corto")
    total, hechas = sum(len(h) for _, _, h in trabajos), [0]

    def avance():
        hechas[0] += 1
        if progreso:
            progreso(hechas[0], total)

    import render_paralelo
    # las hojas se van preparando en varios núcleos mientras las anteriores se mandan a la impresora
    with render_paralelo.Preparador(trabajo, total) as prep:
        for k, (impresora, gris, hojas) in enumerate(trabajos):
            if duplex and len(hojas) % 2 and len(trabajos) > 1:
                hojas = hojas + [None]          # cada trabajo empieza en hoja nueva al imprimir a doble cara
            etiqueta = titulo if len(trabajos) == 1 else f"{titulo} ({k + 1}/{len(trabajos)} · {'B/N' if gris else 'color'})"
            base = devmode_bn if (gris and dos_impresoras(op)) else devmode_base
            gris = gris or solo_bn(impresora)      # impresora de color usada como blanco y negro
            _imprimir_tramo(trabajo, op, hojas, gris, etiqueta, base, avance, impresora, prep)


def _girar_para(rect, fis_w, fis_h):
    """¿Hay que girar la hoja 90° para que quepa derecha en el papel de la impresora?"""
    return (rect.width > rect.height) != (fis_w > fis_h) and abs(rect.width - rect.height) > 1


def _imprimir_tramo(trabajo, op, hojas, gris, titulo, devmode_base, avance, impresora=None, prep=None):
    import win32gui
    import win32print
    from PIL import Image, ImageWin
    PHYSICALWIDTH, PHYSICALHEIGHT, PHYSICALOFFSETX, PHYSICALOFFSETY, LOGPIXELSX = 110, 111, 112, 113, 88

    primera = next((trabajo[p].rect for p in hojas if p is not None), trabajo[0].rect)
    horizontal = primera.width > primera.height
    impresora = impresora or op.impresora
    dm = _devmode(impresora, op, horizontal, devmode_base, gris)
    hdc = win32gui.CreateDC("WINSPOOL", impresora, dm)
    try:
        fis_w = win32print.GetDeviceCaps(hdc, PHYSICALWIDTH)
        fis_h = win32print.GetDeviceCaps(hdc, PHYSICALHEIGHT)
        off_x = win32print.GetDeviceCaps(hdc, PHYSICALOFFSETX)
        off_y = win32print.GetDeviceCaps(hdc, PHYSICALOFFSETY)
        dpi_imp = win32print.GetDeviceCaps(hdc, LOGPIXELSX)
        dpi = min(op.dpi, dpi_imp or op.dpi)
        win32print.StartDoc(hdc, (titulo, None, None, 0))
        if prep is None:
            import render_paralelo
            prep = render_paralelo.Preparador(trabajo, 0, forzar=False)
        reales = [p for p in hojas if p is not None]
        listas = prep.hojas([(p, dpi, gris, _girar_para(trabajo[p].rect, fis_w, fis_h)) for p in reales])
        try:
            for p in hojas:
                win32print.StartPage(hdc)
                if p is not None:
                    _, ancho, alto, modo, datos = next(listas)
                    img = Image.frombuffer(modo, (ancho, alto), datos, "raw", modo, 0, 1)
                    del datos
                    esc = min(fis_w / img.width, fis_h / img.height)
                    w, h = int(img.width * esc), int(img.height * esc)
                    x0 = (fis_w - w) // 2 - off_x
                    y0 = (fis_h - h) // 2 - off_y
                    ImageWin.Dib(img).draw(hdc, (x0, y0, x0 + w, y0 + h))   # L o RGB, sin copiar
                    del img
                    avance()
                win32print.EndPage(hdc)
        except Exception:
            try:
                win32print.AbortDoc(hdc)
            except Exception:
                pass
            raise
        finally:
            listas.close()
        win32print.EndDoc(hdc)
    finally:
        win32gui.DeleteDC(hdc)


def version_para_guardar(trabajo, op, dpi=200):
    """Copia del trabajo donde las hojas en blanco y negro quedan realmente en escala de grises."""
    if not any(hoja_gris(op, i) for i in range(len(trabajo))):
        return trabajo
    out = pymupdf.open()
    for i, page in enumerate(trabajo):
        if hoja_gris(op, i):
            pix = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY, alpha=False)
            nueva = out.new_page(width=page.rect.width, height=page.rect.height)
            nueva.insert_image(nueva.rect, stream=pix.tobytes("jpeg", jpg_quality=85))
        else:
            out.insert_pdf(trabajo, from_page=i, to_page=i)
    return out


def guardar_trabajo(trabajo, ruta):
    trabajo.save(ruta, garbage=3, deflate=True)
    return ruta


def imprimir_con_programa_predeterminado(ruta):
    if sys.platform.startswith("win"):
        os.startfile(ruta, "print")
    else:
        raise RuntimeError("Solo disponible en Windows.")


# ---------------------------------------------------------------- repartir varios archivos entre impresoras
MODOS_REPARTO = {
    "equilibrado": "Equilibrado por hojas (terminan casi al mismo tiempo)",
    "bloques": "En bloques seguidos (más fácil de juntar en orden)",
    "color": "Por color (los de color a impresoras de color, los de B/N a las de B/N)",
}


def repartir_archivos(archivos, impresoras, modo="equilibrado"):
    """archivos: [(indice, hojas, tiene_color)]; impresoras: [(nombre, es_bn)].
    Devuelve {nombre_impresora: [indices en orden original]}."""
    nombres = [n for n, _ in impresoras]
    plan = {n: [] for n in nombres}
    if not nombres or not archivos:
        return plan
    carga = {n: 0 for n in nombres}

    def equilibrar(lista, destino):
        for i, hojas, _ in sorted(lista, key=lambda a: -a[1]):
            n = min(destino, key=lambda x: (carga[x], nombres.index(x)))
            plan[n].append(i)
            carga[n] += hojas

    if modo == "bloques":
        total = sum(h for _, h, _ in archivos) or 1
        acumulado = 0
        for i, hojas, _ in archivos:
            mitad = acumulado + hojas / 2
            k = min(len(nombres) - 1, int(mitad / total * len(nombres)))
            plan[nombres[k]].append(i)
            acumulado += hojas
    elif modo == "color":
        de_color = [n for n, bn in impresoras if not bn] or nombres
        de_bn = [n for n, bn in impresoras if bn] or nombres
        equilibrar([a for a in archivos if a[2]], de_color)
        equilibrar([a for a in archivos if not a[2]], de_bn)
    else:
        equilibrar(archivos, nombres)
    for n in plan:
        plan[n].sort()
    return plan


def orden_de_envio(plan):
    """Intercala los archivos de cada impresora (1º de cada una, luego el 2º…) para que todas
    empiecen a imprimir lo antes posible."""
    colas = [(n, list(ids)) for n, ids in plan.items() if ids]
    orden = []
    while any(ids for _, ids in colas):
        for n, ids in colas:
            if ids:
                orden.append((n, ids.pop(0)))
    return orden


def forma_de(op):
    """Nombre corto del tipo de impresión, para el historial."""
    return {"normal": "Normal", "nup": f"{getattr(op, 'por_hoja', 2)} por hoja", "libro": "Libro 2 en 1",
            "folleto": "Folleto", "poster": "Póster"}.get(getattr(op, "modo", "normal"), "Normal")

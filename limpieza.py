"""
Hojas que no sirven y «recortar a lo útil».

hojas_en_blanco(doc)  → índices de páginas en blanco (o con solo «esta página se dejó en blanco…»).
caja_util(page)       → rectángulo (en coordenadas de la página tal como se ve) con lo importante:
                        el bloque principal, sin el margen ni los textos sueltos de la orilla.
recortar(page, rect)  → deja la página solo con ese rectángulo (cropbox, se puede deshacer).
"""
import re

import pymupdf
from PIL import Image, ImageFilter

_BLANCO_TXT = re.compile(r"(en blanco|blank|intencionalmente|intentionally|página vacía|pagina vacia)", re.I)


def _gris(page, ppp):
    z = ppp / 72
    pix = page.get_pixmap(matrix=pymupdf.Matrix(z, z), colorspace=pymupdf.csGRAY, alpha=False)
    return Image.frombytes("L", (pix.width, pix.height), pix.samples)


def es_blanca(page):
    texto = page.get_text().strip()
    if len(texto) > 120:
        return False
    if texto and not _BLANCO_TXT.search(texto):
        return False
    im = _gris(page, 24)
    hist = im.histogram()
    oscuros = sum(hist[:200])
    return oscuros / max(1, im.width * im.height) < (0.012 if texto else 0.003)


def hojas_en_blanco(doc, maximo=400):
    if len(doc) < 2:
        return []
    res = []
    for i in range(min(len(doc), maximo)):
        try:
            if es_blanca(doc[i]):
                res.append(i)
        except Exception:
            pass
    if len(res) >= len(doc):                 # todo en blanco: algo raro, mejor no proponer nada
        return []
    return res


def caja_util(page, ppp=50):
    """El bloque con más contenido de la página (los grupos de renglones separados por un espacio grande
    se toman por separado: el recuadro de una constancia sí, el texto legal de abajo no)."""
    r = page.rect
    im = _gris(page, ppp)
    tinta = im.point(lambda v: 255 if v < 225 else 0).filter(ImageFilter.MaxFilter(3))
    w, h = tinta.size
    caja = tinta.getbbox()
    if not caja:
        return r
    # perfil por renglones: cuánta tinta tiene cada fila
    datos = tinta.tobytes()
    filas = [datos[y * w:(y + 1) * w].count(255) for y in range(h)]
    hueco = max(4, int(h * 0.05))
    bandas, ini, vacias = [], None, 0
    for y, n in enumerate(filas + [0] * (hueco + 1)):
        if n:
            if ini is None:
                ini = y
            vacias = 0
            fin = y
        elif ini is not None:
            vacias += 1
            if vacias > hueco:
                bandas.append((ini, fin))
                ini = None
    if not bandas:
        return r
    peso = lambda b: sum(filas[b[0]:b[1] + 1])
    y0, y1 = max(bandas, key=peso)
    sub = tinta.crop((0, y0, w, y1 + 1)).getbbox()
    if not sub:
        return r
    x0, _a, x1, _b = sub
    sx, sy = r.width / w, r.height / h
    holgura = 6                                    # ~2 mm alrededor
    rect = pymupdf.Rect(x0 * sx - holgura, y0 * sy - holgura, x1 * sx + holgura, (y1 + 1) * sy + holgura) & r
    if rect.width < 30 or rect.height < 30:
        return r
    return rect


def recortar(page, rect):
    """rect: en coordenadas de la página como se ve (con su giro). Se guarda como cropbox."""
    cb = page.cropbox
    sin_giro = pymupdf.Rect(rect) * page.derotation_matrix
    sin_giro.normalize()
    page.set_cropbox(sin_giro + (cb.x0, cb.y0, cb.x0, cb.y0))

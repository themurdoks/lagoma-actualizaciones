"""
PDF a Word (.docx).

Con Microsoft Word instalado se usa Word (es lo que mejor conserva el diseño). Si no, se arma un .docx
propio: texto con negritas, cursivas, tamaños y colores, tablas detectadas, imágenes y un salto de
página por cada página del PDF. Las páginas escaneadas se pueden leer con OCR.
"""
import io
import os
import subprocess
import sys
import tempfile
import zipfile
from xml.sax.saxutils import escape

import pymupdf

SIN_VENTANA = 0x08000000


def motor():
    import convertir
    m = convertir.motor_word()[0]
    if m == "word":
        return "word", "Microsoft Word (conserva mejor el diseño)"
    return "basico", "Conversión propia (texto, tablas e imágenes)"


# ------------------------------------------------------------------ con Microsoft Word
def _con_word(ruta_pdf, salida):
    script = (
        "$ErrorActionPreference = 'Stop'\n"
        "$w = New-Object -ComObject Word.Application\n"
        "$w.Visible = $false; $w.DisplayAlerts = 0\n"
        "try {\n"
        "  $d = $w.Documents.Open($args[0], $false, $true, $false)\n"
        "  $d.SaveAs2($args[1], 16)\n"
        "  $d.Close(0)\n"
        "} finally { $w.Quit() }\n")
    with tempfile.NamedTemporaryFile("w", suffix=".ps1", delete=False, encoding="utf-8-sig") as f:
        f.write(script)
        ps1 = f.name
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps1,
                            os.path.abspath(ruta_pdf), os.path.abspath(salida)],
                           capture_output=True, text=True, timeout=600, creationflags=SIN_VENTANA)
    finally:
        os.remove(ps1)
    if not os.path.exists(salida):
        raise RuntimeError("Word no pudo convertir el PDF. " + (r.stderr or "").strip()[:300])


# ------------------------------------------------------------------ .docx propio
_W_NS = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
         'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
         'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
         'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
         'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"')
EMU = 12700                     # unidades de Word por punto


def _t(texto):
    return escape(texto).replace('"', "&quot;")


class _Docx:
    def __init__(self, ancho, alto, margen):
        self.cuerpo = []
        self.medios = []        # (nombre, bytes)
        self.ancho, self.alto, self.margen = ancho, alto, margen

    @property
    def util(self):
        return self.ancho - 2 * self.margen

    def run(self, texto, tam=None, negrita=False, cursiva=False, color=None):
        props = []
        if negrita:
            props.append("<w:b/>")
        if cursiva:
            props.append("<w:i/>")
        if color and color != "000000":
            props.append(f'<w:color w:val="{color}"/>')
        if tam:
            props.append(f'<w:sz w:val="{int(round(tam * 2))}"/><w:szCs w:val="{int(round(tam * 2))}"/>')
        rpr = f"<w:rPr>{''.join(props)}</w:rPr>" if props else ""
        return f'<w:r>{rpr}<w:t xml:space="preserve">{_t(texto)}</w:t></w:r>'

    def parrafo(self, runs, alinea=None, sangria=0, despues=4):
        ppr = f'<w:spacing w:after="{int(despues * 20)}" w:line="240" w:lineRule="auto"/>'
        if alinea:
            ppr += f'<w:jc w:val="{alinea}"/>'
        if sangria > 2:
            ppr += f'<w:ind w:left="{int(sangria * 20)}"/>'
        self.cuerpo.append(f"<w:p><w:pPr>{ppr}</w:pPr>{''.join(runs)}</w:p>")

    def salto_pagina(self):
        self.cuerpo.append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')

    def imagen(self, datos, ext, ancho_pt, alto_pt):
        n = len(self.medios) + 1
        nombre = f"imagen{n}.{ext}"
        self.medios.append((nombre, datos))
        if ancho_pt > self.util:
            alto_pt *= self.util / ancho_pt
            ancho_pt = self.util
        cx, cy = int(ancho_pt * EMU), int(alto_pt * EMU)
        self.cuerpo.append(
            f'<w:p><w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0">'
            f'<wp:extent cx="{cx}" cy="{cy}"/><wp:docPr id="{n}" name="Imagen {n}"/>'
            f'<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
            f'<pic:pic><pic:nvPicPr><pic:cNvPr id="{n}" name="{nombre}"/><pic:cNvPicPr/></pic:nvPicPr>'
            f'<pic:blipFill><a:blip r:embed="rImg{n}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
            f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
            f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic>'
            f'</a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>')

    def tabla(self, filas, anchos):
        total = sum(anchos) or 1
        cols = [int(self.util * 20 * a / total) for a in anchos]
        xml = ['<w:tbl><w:tblPr><w:tblW w:w="0" w:type="auto"/><w:tblBorders>'
               + "".join(f'<w:{b} w:val="single" w:sz="4" w:space="0" w:color="888888"/>'
                         for b in ("top", "left", "bottom", "right", "insideH", "insideV"))
               + "</w:tblBorders></w:tblPr><w:tblGrid>"
               + "".join(f'<w:gridCol w:w="{c}"/>' for c in cols) + "</w:tblGrid>"]
        for fila in filas:
            xml.append("<w:tr>")
            for i, celda in enumerate(fila):
                w = cols[i] if i < len(cols) else cols[-1]
                lineas = (celda or "").split("\n")
                ps = "".join(f'<w:p><w:pPr><w:spacing w:after="0"/></w:pPr>{self.run(l, 10)}</w:p>' for l in lineas)
                xml.append(f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/></w:tcPr>{ps}</w:tc>')
            xml.append("</w:tr>")
        xml.append("</w:tbl>")
        self.cuerpo.append("".join(xml))
        self.parrafo([], despues=4)

    def guardar(self, ruta):
        tw = lambda pt: int(pt * 20)
        sect = (f'<w:sectPr><w:pgSz w:w="{tw(self.ancho)}" w:h="{tw(self.alto)}"/>'
                f'<w:pgMar w:top="{tw(self.margen)}" w:right="{tw(self.margen)}" w:bottom="{tw(self.margen)}" '
                f'w:left="{tw(self.margen)}" w:header="360" w:footer="360" w:gutter="0"/></w:sectPr>')
        documento = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document {_W_NS}><w:body>'
                     + "".join(self.cuerpo) + sect + "</w:body></w:document>")
        rels = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rEst" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
                'relationships/styles" Target="styles.xml"/>']
        for i, (nombre, _) in enumerate(self.medios, 1):
            rels.append(f'<Relationship Id="rImg{i}" Type="http://schemas.openxmlformats.org/officeDocument/'
                        f'2006/relationships/image" Target="media/{nombre}"/>')
        rels.append("</Relationships>")
        estilos = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                   '<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" '
                   'w:cs="Calibri"/><w:sz w:val="22"/><w:lang w:val="es-MX"/></w:rPr></w:rPrDefault>'
                   '</w:docDefaults></w:styles>')
        tipos = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                 '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                 '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                 '<Default Extension="xml" ContentType="application/xml"/>'
                 '<Default Extension="png" ContentType="image/png"/>'
                 '<Default Extension="jpeg" ContentType="image/jpeg"/>'
                 '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-'
                 'officedocument.wordprocessingml.document.main+xml"/>'
                 '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-'
                 'officedocument.wordprocessingml.styles+xml"/></Types>')
        raiz = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
                'relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("[Content_Types].xml", tipos)
            z.writestr("_rels/.rels", raiz)
            z.writestr("word/document.xml", documento)
            z.writestr("word/styles.xml", estilos)
            z.writestr("word/_rels/document.xml.rels", "".join(rels))
            for nombre, datos in self.medios:
                z.writestr(f"word/media/{nombre}", datos)


def _color(c):
    return f"{c:06X}" if isinstance(c, int) else "000000"


def _imagen_de_bloque(doc, page, b):
    """Bytes (png/jpeg) de un bloque de imagen."""
    datos, ext = b.get("image"), (b.get("ext") or "png").lower()
    if ext in ("jpg", "jpeg") and datos:
        return datos, "jpeg"
    if datos and ext == "png":
        return datos, "png"
    # otros formatos (jpx, jbig2…): se dibuja esa zona como imagen
    pix = page.get_pixmap(clip=pymupdf.Rect(b["bbox"]), dpi=150)
    return pix.tobytes("png"), "png"


def _alineacion(x0, x1, izq, der):
    centro_linea, centro_pag = (x0 + x1) / 2, (izq + der) / 2
    if abs(centro_linea - centro_pag) < 12 and (x0 - izq) > 40 and (der - x1) > 40:
        return "center"
    if (x0 - izq) > (der - izq) * 0.45 and (der - x1) < 30:
        return "right"
    return None


def _pagina(dx, doc, page, ocr=None):
    textpage = None
    if ocr and len(page.get_text("text").strip()) < 20:
        td, lang, dpi = ocr
        try:
            textpage = page.get_textpage_ocr(dpi=dpi, full=True, language=lang, tessdata=td)
        except Exception:
            textpage = None
    tablas = []
    if textpage is None:
        try:
            for t in page.find_tables().tables:
                filas = t.extract()
                if filas and len(filas) >= 2 and len(filas[0]) >= 2:
                    try:
                        anchos = [(c[2] - c[0]) if c else 1 for c in t.rows[0].cells]
                    except Exception:
                        anchos = [1] * len(filas[0])
                    tablas.append((pymupdf.Rect(t.bbox), filas, anchos))
        except Exception:
            pass
    datos = page.get_text("dict", textpage=textpage) if textpage is not None else page.get_text("dict")
    izq, der = page.rect.x0 + 36, page.rect.x1 - 36
    elementos = []                                  # (y, tipo, contenido)
    for rect, filas, anchos in tablas:
        elementos.append((rect.y0, "tabla", (filas, anchos)))
    for b in datos.get("blocks", []):
        r = pymupdf.Rect(b["bbox"])
        if any(r.intersects(t) and (r & t).get_area() > 0.5 * max(r.get_area(), 1) for t, _, _ in tablas):
            continue
        if b.get("type") == 1:
            try:
                img, ext = _imagen_de_bloque(doc, page, b)
                elementos.append((r.y0, "imagen", (img, ext, r.width, r.height)))
            except Exception:
                pass
            continue
        for linea in b.get("lines", []):
            runs, texto = [], ""
            for s in linea.get("spans", []):
                t = s.get("text", "")
                if not t:
                    continue
                f = s.get("flags", 0)
                nombre_fuente = (s.get("font") or "").lower()
                negrita = bool(f & 16) or "bold" in nombre_fuente or "black" in nombre_fuente
                cursiva = bool(f & 2) or "italic" in nombre_fuente or "oblique" in nombre_fuente
                runs.append((t, s.get("size", 11), negrita, cursiva, _color(s.get("color", 0))))
                texto += t
            if texto.strip():
                lr = pymupdf.Rect(linea["bbox"])
                elementos.append((lr.y0, "linea", (runs, lr, r)))
    elementos.sort(key=lambda e: e[0])
    lineas = [e[2][1] for e in elementos if e[1] == "linea"]
    if lineas:                                       # márgenes reales del texto de esta página
        izq = min(l.x0 for l in lineas)
        der = max(max(l.x1 for l in lineas), izq + page.rect.width * 0.5)

    # junta renglones del mismo bloque en párrafos
    parrafo, ultimo = [], None

    def cerrar():
        if not parrafo:
            return
        primera = parrafo[0]
        lr, br = primera[1], primera[2]
        alinea = _alineacion(lr.x0, max(l[1].x1 for l in parrafo), izq, der)
        runs_xml = []
        for k, (runs, _, _) in enumerate(parrafo):
            for t, tam, n, c, col in runs:
                runs_xml.append(dx.run(t, tam, n, c, col))
            if k < len(parrafo) - 1:
                runs_xml.append(dx.run(" "))
        dx.parrafo(runs_xml, alinea, sangria=max(0, br.x0 - izq) if not alinea else 0)
        parrafo.clear()

    for y, tipo, cont in elementos:
        if tipo == "linea":
            runs, lr, br = cont
            if ultimo is not None:
                mismo_bloque = ultimo[2] == br and (lr.y0 - ultimo[1].y1) < max(4, lr.height * 0.6)
                if not mismo_bloque:
                    cerrar()
            parrafo.append(cont)
            ultimo = cont
        else:
            cerrar()
            ultimo = None
            if tipo == "imagen":
                img, ext, w, h = cont
                if w > 8 and h > 8:
                    dx.imagen(img, ext, w, h)
            else:
                filas, anchos = cont
                dx.tabla(filas, anchos)
    cerrar()


def pdf_a_docx(doc, salida, ruta_pdf=None, usar_ocr=True, progreso=None, forzar_basico=False):
    """Convierte el documento a .docx. Devuelve el motor usado ('word' o 'basico')."""
    if not forzar_basico and motor()[0] == "word" and sys.platform.startswith("win"):
        tmp = None
        try:
            if ruta_pdf is None or not os.path.exists(ruta_pdf):
                fd, tmp = tempfile.mkstemp(suffix=".pdf")
                os.close(fd)
                doc.save(tmp)
                ruta_pdf = tmp
            if progreso:
                progreso(0, 1)
            _con_word(ruta_pdf, salida)
            return "word"
        except Exception:
            pass                                     # si Word falla, se usa la conversión propia
        finally:
            if tmp and os.path.exists(tmp):
                os.remove(tmp)
    ocr = None
    if usar_ocr:
        try:
            import pdf_core
            td = pdf_core.carpeta_tessdata()
            if td:
                ocr = (td, pdf_core.idiomas_ocr(td), int(pdf_core.AJUSTES_OCR.get("dpi", 300)))
        except Exception:
            ocr = None
    p0 = doc[0].rect if len(doc) else pymupdf.Rect(0, 0, 612, 792)
    dx = _Docx(p0.width, p0.height, 42)
    for i, page in enumerate(doc):
        if progreso:
            progreso(i, len(doc))
        if i:
            dx.salto_pagina()
        _pagina(dx, doc, page, ocr)
    dx.guardar(salida)
    return "basico"

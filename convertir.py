"""
Word e imágenes a PDF.

Word (.docx, .doc, .rtf, .odt): usa Microsoft Word si está instalado (queda idéntico), si no
LibreOffice, y si no hay ninguno hace una conversión básica propia de .docx (texto, formato,
tablas e imágenes). Imágenes: una por página, en el tamaño de hoja elegido o en su tamaño real.
"""
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from xml.etree import ElementTree as ET

import pymupdf

EXT_WORD = (".docx", ".doc", ".rtf", ".odt", ".docm", ".dotx", ".txt")
EXT_IMAGEN = (".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp", ".bmp", ".tif", ".tiff", ".gif")
SIN_VENTANA = 0x08000000
PAPELES = {"Carta": (612, 792), "Oficio": (612, 936), "A4": (595, 842)}


def tipo_de(ruta):
    r = ruta.lower()
    if r.endswith(EXT_WORD):
        return "word"
    if r.endswith(EXT_IMAGEN):
        return "imagen"
    if r.endswith(".pdf"):
        return "pdf"
    return None


# ------------------------------------------------------------------ ¿con qué se convierte Word?
_MOTOR = None


def _hay_word():
    if not sys.platform.startswith("win"):
        return False
    try:
        import winreg
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, r"Word.Application\CLSID"))
        return True
    except OSError:
        return False


def _buscar_libreoffice():
    candidatos = []
    for var in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        base = os.environ.get(var)
        if base:
            candidatos += [os.path.join(base, "LibreOffice", "program", "soffice.exe"),
                           os.path.join(base, "Programs", "LibreOffice", "program", "soffice.exe")]
    for c in candidatos:
        if os.path.exists(c):
            return c
    return shutil.which("soffice") or shutil.which("libreoffice")


def motor_word():
    """('word' | 'libreoffice' | 'basico', descripción para mostrar)."""
    global _MOTOR
    if _MOTOR is None:
        if _hay_word():
            _MOTOR = ("word", "Microsoft Word (queda idéntico al original)")
        elif _buscar_libreoffice():
            _MOTOR = ("libreoffice", "LibreOffice")
        else:
            _MOTOR = ("basico", "Conversión básica (sin Word instalado: texto, tablas e imágenes)")
    return _MOTOR


def _con_word(ruta, salida):
    script = (
        "$ErrorActionPreference = 'Stop'\n"
        "$w = New-Object -ComObject Word.Application\n"
        "$w.Visible = $false; $w.DisplayAlerts = 0\n"
        "try {\n"
        "  $d = $w.Documents.Open($args[0], $false, $true, $false)\n"
        "  $d.ExportAsFixedFormat($args[1], 17)\n"
        "  $d.Close(0)\n"
        "} finally { $w.Quit() }\n")
    with tempfile.NamedTemporaryFile("w", suffix=".ps1", delete=False, encoding="utf-8-sig") as f:
        f.write(script)
        ps1 = f.name
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps1,
                            os.path.abspath(ruta), os.path.abspath(salida)],
                           capture_output=True, text=True, timeout=180, creationflags=SIN_VENTANA)
    finally:
        os.remove(ps1)
    if not os.path.exists(salida):
        raise RuntimeError("Word no pudo convertir el archivo. " + (r.stderr or "").strip()[:300])


def _con_libreoffice(ruta, salida):
    soffice = _buscar_libreoffice()
    carpeta = tempfile.mkdtemp()
    try:
        subprocess.run([soffice, "--headless", "--convert-to", "pdf", "--outdir", carpeta, ruta],
                       capture_output=True, timeout=180, creationflags=SIN_VENTANA if os.name == "nt" else 0)
        hecho = os.path.join(carpeta, os.path.splitext(os.path.basename(ruta))[0] + ".pdf")
        if not os.path.exists(hecho):
            raise RuntimeError("LibreOffice no pudo convertir el archivo.")
        shutil.move(hecho, salida)
    finally:
        shutil.rmtree(carpeta, ignore_errors=True)


def word_a_pdf(ruta, salida):
    """Convierte un documento de Word (o texto) a PDF. Devuelve el motor usado."""
    if ruta.lower().endswith(".txt"):
        _texto_a_pdf(ruta, salida)
        return "basico"
    motor = motor_word()[0]
    if motor == "word":
        try:
            _con_word(ruta, salida)
            return "word"
        except Exception:
            if _buscar_libreoffice():
                motor = "libreoffice"
            elif ruta.lower().endswith((".docx", ".docm", ".dotx")):
                motor = "basico"
            else:
                raise
    if motor == "libreoffice":
        _con_libreoffice(ruta, salida)
        return "libreoffice"
    if not ruta.lower().endswith((".docx", ".docm", ".dotx")):
        raise RuntimeError("Para convertir archivos .doc, .rtf u .odt se necesita Microsoft Word o "
                           "LibreOffice (gratuito). Los .docx sí se convierten sin ellos.")
    _docx_basico(ruta, salida)
    return "basico"


# ------------------------------------------------------------------ conversión básica de .docx
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
_ALINEA = {"center": "center", "right": "right", "end": "right", "both": "justify", "distribute": "justify"}


def _esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _val(nodo, etiqueta, defecto=None):
    if nodo is None:
        return defecto
    e = nodo.find(W + etiqueta)
    if e is None:
        return defecto
    return e.get(W + "val", "true")


def _activo(nodo, etiqueta):
    v = _val(nodo, etiqueta)
    return v is not None and v not in ("0", "false", "none")


class _Docx:
    def __init__(self, ruta):
        self.z = zipfile.ZipFile(ruta)
        self.rels = {}
        try:
            for r in ET.fromstring(self.z.read("word/_rels/document.xml.rels")):
                self.rels[r.get("Id")] = r.get("Target")
        except KeyError:
            pass
        self.imagenes = {}
        self.estilos_titulo = {}
        self.estilos_lista = set()
        try:
            for st in ET.fromstring(self.z.read("word/styles.xml")).iter(W + "style"):
                nombre = (st.find(W + "name").get(W + "val") if st.find(W + "name") is not None else "").lower()
                m = re.search(r"(heading|título|titulo)\s*(\d)", nombre)
                if m:
                    self.estilos_titulo[st.get(W + "styleId")] = min(int(m.group(2)), 4)
                elif nombre in ("title", "título", "titulo"):
                    self.estilos_titulo[st.get(W + "styleId")] = 1
                elif "list" in nombre or "lista" in nombre or st.find(f"{W}pPr/{W}numPr") is not None:
                    self.estilos_lista.add(st.get(W + "styleId"))
        except KeyError:
            pass

    def pagina(self, cuerpo):
        """Tamaño y márgenes (en puntos) según la sección del documento."""
        ancho, alto, mar = 612, 792, [72, 72, 72, 72]
        sec = cuerpo.find(W + "sectPr")
        if sec is not None:
            sz, pm = sec.find(W + "pgSz"), sec.find(W + "pgMar")
            if sz is not None:
                ancho = int(sz.get(W + "w", 12240)) / 20
                alto = int(sz.get(W + "h", 15840)) / 20
            if pm is not None:
                mar = [int(pm.get(W + k, 1440)) / 20 for k in ("top", "right", "bottom", "left")]
        return ancho, alto, mar

    def _imagen(self, dibujo):
        blip = next(dibujo.iter(A + "blip"), None)
        if blip is None:
            return ""
        destino = self.rels.get(blip.get(R + "embed"), "")
        if not destino:
            return ""
        ruta = "word/" + destino.lstrip("/") if not destino.startswith("word/") else destino
        try:
            datos = self.z.read(ruta.replace("word//", "word/"))
        except KeyError:
            return ""
        nombre = f"img{len(self.imagenes)}" + os.path.splitext(ruta)[1].lower()
        self.imagenes[nombre] = datos
        ext = next(dibujo.iter("{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}extent"), None)
        estilo = ""
        if ext is not None:
            ancho_pt = int(ext.get("cx", 0)) / 12700
            if ancho_pt:
                estilo = f' style="width:{ancho_pt:.0f}pt"'
        return f'<img src="{nombre}"{estilo}/>'

    def _runs(self, p):
        partes = []
        for nodo in p:
            if nodo.tag == W + "hyperlink":
                partes.append(self._runs(nodo))
                continue
            if nodo.tag != W + "r":
                continue
            rpr = nodo.find(W + "rPr")
            texto = []
            for e in nodo:
                if e.tag == W + "t":
                    texto.append(_esc(e.text or ""))
                elif e.tag == W + "tab":
                    texto.append("&#160;&#160;&#160;&#160;")
                elif e.tag in (W + "br", W + "cr"):
                    texto.append("<br/>")
                elif e.tag == W + "drawing" or e.tag.endswith("pict"):
                    texto.append(self._imagen(e))
            t = "".join(texto)
            if not t:
                continue
            estilo = []
            if rpr is not None:
                tam = _val(rpr, "sz")
                if tam and tam.isdigit():
                    estilo.append(f"font-size:{int(tam) / 2:g}pt")
                color = _val(rpr, "color")
                if color and re.fullmatch(r"[0-9A-Fa-f]{6}", color):
                    estilo.append(f"color:#{color}")
                if _activo(rpr, "u"):
                    estilo.append("text-decoration:underline")
                if _activo(rpr, "strike"):
                    estilo.append("text-decoration:line-through")
                if _activo(rpr, "b"):
                    t = f"<b>{t}</b>"
                if _activo(rpr, "i"):
                    t = f"<i>{t}</i>"
                if _val(rpr, "vertAlign") == "superscript":
                    t = f"<sup>{t}</sup>"
                elif _val(rpr, "vertAlign") == "subscript":
                    t = f"<sub>{t}</sub>"
            partes.append(f'<span style="{";".join(estilo)}">{t}</span>' if estilo else t)
        return "".join(partes)

    def _parrafo(self, p):
        ppr = p.find(W + "pPr")
        contenido = self._runs(p) or "&#160;"
        estilo = []
        etiqueta = "p"
        if ppr is not None:
            alinea = _ALINEA.get(_val(ppr, "jc", ""))
            if alinea:
                estilo.append(f"text-align:{alinea}")
            nivel = self.estilos_titulo.get(_val(ppr, "pStyle", ""))
            if nivel:
                etiqueta = f"h{nivel}"
            ind = ppr.find(W + "ind")
            if ind is not None:
                izq = ind.get(W + "left") or ind.get(W + "start")
                if izq and izq.lstrip("-").isdigit() and int(izq) > 0:
                    estilo.append(f"margin-left:{int(izq) / 20:g}pt")
            if ppr.find(W + "numPr") is not None or _val(ppr, "pStyle", "") in self.estilos_lista:
                contenido = "•&#160;&#160;" + contenido
        st = f' style="{";".join(estilo)}"' if estilo else ""
        return f"<{etiqueta}{st}>{contenido}</{etiqueta}>"

    def _tabla(self, t):
        filas = []
        for tr in t.findall(W + "tr"):
            celdas = []
            for tc in tr.findall(W + "tc"):
                tcpr = tc.find(W + "tcPr")
                span = _val(tcpr, "gridSpan") if tcpr is not None else None
                col = f' colspan="{span}"' if span and span.isdigit() else ""
                fondo = ""
                if tcpr is not None and tcpr.find(W + "shd") is not None:
                    c = tcpr.find(W + "shd").get(W + "fill", "")
                    if re.fullmatch(r"[0-9A-Fa-f]{6}", c):
                        fondo = f' style="background-color:#{c}"'
                celdas.append(f"<td{col}{fondo}>{self._bloques(tc)}</td>")
            filas.append("<tr>" + "".join(celdas) + "</tr>")
        return "<table>" + "".join(filas) + "</table>"

    def _bloques(self, nodo):
        salida = []
        for e in nodo:
            if e.tag == W + "p":
                salida.append(self._parrafo(e))
            elif e.tag == W + "tbl":
                salida.append(self._tabla(e))
            elif e.tag == W + "sdt":
                contenido = e.find(W + "sdtContent")
                if contenido is not None:
                    salida.append(self._bloques(contenido))
        return "".join(salida)

    def html(self):
        cuerpo = ET.fromstring(self.z.read("word/document.xml")).find(W + "body")
        return self._bloques(cuerpo), self.pagina(cuerpo)


_CSS = """
* { font-family: sans-serif; }
body { font-size: 11pt; line-height: 1.25; }
p { margin: 0 0 6pt 0; }
h1 { font-size: 20pt; margin: 6pt 0 8pt 0; } h2 { font-size: 16pt; margin: 6pt 0 6pt 0; }
h3 { font-size: 13pt; margin: 4pt 0 4pt 0; } h4 { font-size: 12pt; margin: 4pt 0 4pt 0; }
table { border-collapse: collapse; width: 100%; margin: 4pt 0 8pt 0; }
td { border: 0.6pt solid #888; padding: 3pt 4pt; vertical-align: top; }
td p { margin: 0; }
"""


def _historia_a_pdf(html, salida, ancho=612, alto=792, mar=(72, 72, 72, 72), archivo=None):
    historia = pymupdf.Story(html=f"<body>{html}</body>", user_css=_CSS, archive=archivo)
    caja = pymupdf.Rect(0, 0, ancho, alto)
    zona = pymupdf.Rect(mar[3], mar[0], ancho - mar[1], alto - mar[2])
    escritor = pymupdf.DocumentWriter(salida)
    mas = True
    while mas:
        disp = escritor.begin_page(caja)
        mas, _ = historia.place(zona)
        historia.draw(disp)
        escritor.end_page()
    escritor.close()


def _docx_basico(ruta, salida):
    d = _Docx(ruta)
    html, (ancho, alto, mar) = d.html()
    archivo = pymupdf.Archive()
    for nombre, datos in d.imagenes.items():
        archivo.add(datos, nombre)
    _historia_a_pdf(html, salida, ancho, alto, mar, archivo)


def _texto_a_pdf(ruta, salida):
    for cod in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            with open(ruta, encoding=cod) as f:
                texto = f.read()
            break
        except UnicodeDecodeError:
            continue
    html = "".join(f"<p>{_esc(l) or '&#160;'}</p>" for l in texto.splitlines())
    _historia_a_pdf(f'<div style="font-family:monospace;font-size:10pt">{html}</div>', salida)


# ------------------------------------------------------------------ imágenes
def _imagen_bytes(ruta):
    """Abre la imagen (también HEIC), respeta la orientación de la foto y quita transparencias."""
    from PIL import Image, ImageOps
    if ruta.lower().endswith((".heic", ".heif")):
        import pillow_heif
        pillow_heif.register_heif_opener()
    im = Image.open(ruta)
    try:
        im.seek(0)
    except Exception:
        pass
    im = ImageOps.exif_transpose(im)
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        fondo = Image.new("RGB", im.size, "white")
        fondo.paste(im, mask=im.getchannel("A"))
        im = fondo
    elif im.mode not in ("RGB", "L"):
        im = im.convert("RGB")
    lado = max(im.size)
    if lado > 4000:                                    # fotos enormes: suficiente para imprimir a 300 ppp
        f = 4000 / lado
        im = im.resize((max(1, int(im.width * f)), max(1, int(im.height * f))), Image.LANCZOS)
    buf = io.BytesIO()
    colores = im.getcolors(256) if im.width * im.height <= 6_000_000 else None
    if colores is not None:                            # capturas, dibujos, logos: sin pérdida
        im.save(buf, "PNG", optimize=True)
    else:
        im.save(buf, "JPEG", quality=88, optimize=True)
    return buf.getvalue(), im.size


def agregar_imagen(doc, ruta, papel="Carta", margen_mm=5):
    datos, (w, h) = _imagen_bytes(ruta)
    if papel in PAPELES:
        pw, ph = PAPELES[papel]
        if (w > h) != (pw > ph):                       # hoja acostada para fotos horizontales
            pw, ph = ph, pw
        m = margen_mm * 72 / 25.4
        pag = doc.new_page(width=pw, height=ph)
        pag.insert_image(pymupdf.Rect(m, m, pw - m, ph - m), stream=datos, keep_proportion=True)
    else:                                              # tamaño real de la imagen (a 150 ppp)
        pw, ph = w * 72 / 150, h * 72 / 150
        pag = doc.new_page(width=pw, height=ph)
        pag.insert_image(pag.rect, stream=datos)


def convertir_lista(rutas, papel="Carta", margen_mm=5, progreso=None):
    """Convierte varios archivos (Word, imágenes o PDF) y los une en un solo documento, en orden.
    Devuelve (documento, avisos)."""
    salida = pymupdf.open()
    avisos = []
    for i, ruta in enumerate(rutas):
        if progreso:
            progreso(i, len(rutas), os.path.basename(ruta))
        tipo = tipo_de(ruta)
        try:
            if tipo == "imagen":
                agregar_imagen(salida, ruta, papel, margen_mm)
            elif tipo == "pdf":
                with pymupdf.open(ruta) as d:
                    salida.insert_pdf(d)
            elif tipo == "word":
                tmp = tempfile.mktemp(suffix=".pdf")
                try:
                    word_a_pdf(ruta, tmp)
                    with pymupdf.open(tmp) as d:
                        salida.insert_pdf(d)
                finally:
                    if os.path.exists(tmp):
                        os.remove(tmp)
            else:
                avisos.append(f"{os.path.basename(ruta)}: tipo de archivo no compatible")
        except Exception as ex:
            avisos.append(f"{os.path.basename(ruta)}: {ex}")
    if progreso:
        progreso(len(rutas), len(rutas), "")
    return salida, avisos


def ruta_libre(ruta):
    """Si el archivo ya existe agrega (1), (2)… para no sobrescribirlo."""
    base, ext = os.path.splitext(ruta)
    n = 1
    while os.path.exists(ruta):
        ruta = f"{base} ({n}){ext}"
        n += 1
    return ruta

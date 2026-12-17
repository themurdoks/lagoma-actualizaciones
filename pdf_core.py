"""
Funciones de trabajo con PDF (sin interfaz gráfica).
Usa PyMuPDF. Todas las coordenadas que reciben las funciones de anotación
están en el sistema de la página SIN rotar (el que usa PyMuPDF internamente).
"""
import os
import shutil
import subprocess
import sys
import tempfile
import pymupdf


# ---------------------------------------------------------------- búsqueda
def buscar(doc, texto):
    """Devuelve lista de (num_pagina, Rect) con cada coincidencia (sin distinguir mayúsculas)."""
    resultados = []
    if not texto:
        return resultados
    for page in doc:
        for r in page.search_for(texto):
            resultados.append((page.number, r))
    return resultados


def resaltar_resultados(doc, resultados, color=(1, 1, 0)):
    """Convierte coincidencias de búsqueda en resaltados permanentes."""
    for num, r in resultados:
        page = doc[num]                      # mantener viva la página mientras se edita
        a = page.add_highlight_annot(r)
        a.set_colors(stroke=color)
        a.update()
    return len(resultados)


# ---------------------------------------------------------------- páginas
def rotar(doc, num, grados=90):
    p = doc[num]
    p.set_rotation((p.rotation + grados) % 360)


def eliminar(doc, num):
    if len(doc) <= 1:
        raise ValueError("El PDF debe conservar al menos una página.")
    doc.delete_page(num)


def mover(doc, origen, destino):
    """Mueve la página 'origen' a la posición 'destino' (índices desde 0)."""
    if origen == destino:
        return
    if destino > origen:
        antes_de = destino + 1
        doc.move_page(origen, -1 if antes_de >= len(doc) else antes_de)
    else:
        doc.move_page(origen, destino)


def unir(doc, rutas):
    """Agrega al final de 'doc' todas las páginas de los PDFs indicados."""
    for ruta in rutas:
        with pymupdf.open(ruta) as otro:
            doc.insert_pdf(otro)


def parsear_rangos(texto, total):
    """'1-3, 5, 8-' -> [0,1,2,4,7,...]. Las páginas se escriben desde 1."""
    paginas = []
    for parte in texto.replace(" ", "").split(","):
        if not parte:
            continue
        try:
            if "-" in parte:
                a, b = parte.split("-", 1)
                a = int(a) if a else 1
                b = int(b) if b else total
            else:
                a = b = int(parte)
        except ValueError:
            raise ValueError(f"No entiendo «{parte}». Escribe páginas así: 1-3, 5, 8-")
        if a < 1 or b > total or a > b:
            raise ValueError(f"Rango inválido: {parte} (el PDF tiene {total} páginas)")
        paginas.extend(range(a - 1, b))
    if not paginas:
        raise ValueError("No se indicó ninguna página.")
    return paginas


def extraer_paginas(doc, paginas, ruta_salida):
    nuevo = pymupdf.open()
    for n in paginas:
        nuevo.insert_pdf(doc, from_page=n, to_page=n)
    nuevo.save(ruta_salida, garbage=3, deflate=True)
    nuevo.close()


def dividir_cada_pagina(doc, carpeta, base):
    rutas = []
    for n in range(len(doc)):
        ruta = os.path.join(carpeta, f"{base}_pag{n + 1:03d}.pdf")
        extraer_paginas(doc, [n], ruta)
        rutas.append(ruta)
    return rutas


# ---------------------------------------------------------------- extracción
def extraer_texto(doc, ruta_txt):
    with open(ruta_txt, "w", encoding="utf-8") as f:
        for page in doc:
            f.write(f"===== Página {page.number + 1} =====\n")
            f.write(page.get_text("text"))
            f.write("\n")


def extraer_tablas(doc, ruta_xlsx):
    """Guarda cada tabla detectada en una hoja de Excel. Devuelve cuántas encontró."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    wb = Workbook()
    wb.remove(wb.active)
    total = 0
    for page in doc:
        try:
            tablas = page.find_tables()
        except Exception:
            continue
        for i, t in enumerate(tablas.tables, 1):
            filas = t.extract()
            if not filas:
                continue
            total += 1
            ws = wb.create_sheet(f"Pag{page.number + 1}_Tabla{i}"[:31])
            for fila in filas:
                ws.append([("" if c is None else str(c).replace("\n", " ")) for c in fila])
            for c in ws[1]:
                c.font = Font(bold=True)
                c.fill = PatternFill("solid", fgColor="DDEBF7")
            for col in ws.columns:
                ancho = max(len(str(c.value or "")) for c in col)
                ws.column_dimensions[col[0].column_letter].width = min(max(10, ancho + 2), 60)
    if total:
        wb.save(ruta_xlsx)
    return total


# ---------------------------------------------------------------- anotaciones
def anotar_resaltado(doc, num, rect, color=(1, 1, 0)):
    """Resalta el texto dentro del rectángulo; si no hay texto, pone un recuadro."""
    page = doc[num]
    palabras = [pymupdf.Rect(w[:4]) for w in page.get_text("words")
                if pymupdf.Rect(w[:4]).intersects(rect)]
    if palabras:
        a = page.add_highlight_annot(palabras)
    else:
        a = page.add_rect_annot(rect)
        a.set_opacity(0.35)
        a.set_colors(stroke=color, fill=color)
    a.set_colors(stroke=color)
    a.update()


def anotar_subrayado(doc, num, rect):
    page = doc[num]
    palabras = [pymupdf.Rect(w[:4]) for w in page.get_text("words")
                if pymupdf.Rect(w[:4]).intersects(rect)]
    if not palabras:
        raise ValueError("No hay texto en esa zona para subrayar.")
    a = page.add_underline_annot(palabras)
    a.set_colors(stroke=(1, 0, 0))
    a.update()


def anotar_nota(doc, num, punto, texto):
    page = doc[num]
    a = page.add_text_annot(punto, texto, icon="Note")
    a.set_info(title="Nota")
    a.update()


def anotar_texto_libre(doc, num, rect, texto, tam=11):
    page = doc[num]
    a = page.add_freetext_annot(rect, texto, fontsize=tam, text_color=(0, 0, 0.6),
                                rotate=page.rotation)
    a.update()


def poner_imagen(doc, num, rect, imagen):
    """Coloca una imagen (firma, sello) dentro del rectángulo, conservando proporción.
    imagen: ruta del archivo o los bytes de la imagen (la firma guardada viaja descifrada solo en memoria)."""
    page = doc[num]
    fuente = {"stream": imagen} if isinstance(imagen, (bytes, bytearray)) else {"filename": imagen}
    # insert_image trabaja en coordenadas sin rotar; compensamos la rotación de la página
    page.insert_image(rect, keep_proportion=True, rotate=(-page.rotation) % 360, overlay=True, **fuente)


def quitar_anotaciones(doc, num):
    page = doc[num]
    n = 0
    for a in list(page.annots()):
        page.delete_annot(a)
        n += 1
    return n


# ---------------------------------------------------------------- OCR
# OCR integrado: usa el motor Tesseract que ya viene dentro de PyMuPDF y los datos de
# idioma incluidos en la carpeta «tessdata» del programa. No requiere instalar nada.
def carpeta_tessdata():
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    ruta = os.path.join(base, "tessdata")
    if os.path.isdir(ruta) and any(f.endswith(".traineddata") for f in os.listdir(ruta)):
        return ruta
    return None


def buscar_tesseract():
    """Compatibilidad: devuelve la carpeta de datos del OCR integrado (o None si faltara)."""
    return carpeta_tessdata()


AJUSTES_OCR = {"dpi": 300, "idioma": "spa+eng", "nucleos": 0}   # los cambia la pestaña Configuración


def idiomas_ocr(tessdata):
    disp = {f[:-12] for f in os.listdir(tessdata) if f.endswith(".traineddata")}
    elegidos = [i for i in AJUSTES_OCR.get("idioma", "spa+eng").split("+") if i in disp]
    return "+".join(elegidos) if elegidos else sorted(disp)[0]


def _exigir():
    td = carpeta_tessdata()
    if not td:
        raise RuntimeError("Faltan los datos de idioma del OCR (carpeta «tessdata»). Vuelve a generar el programa.")
    return td, idiomas_ocr(td)


def pagina_tiene_texto(page):
    return len(page.get_text("text").strip()) > 20


def _palabras_ocr(page, td, lang, dpi):
    """Reconoce la página y devuelve renglones (x0, y0, x1, y1, texto) en coordenadas de la página
    tal como se ve en pantalla."""
    pix = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csRGB, alpha=False)
    datos = pix.pdfocr_tobytes(language=lang, tessdata=td)
    renglones = {}
    with pymupdf.open("pdf", datos) as o:
        op = o[0]
        fx = page.rect.width / op.rect.width
        fy = page.rect.height / op.rect.height
        for w in op.get_text("words"):
            clave = (w[5], w[6])                    # (bloque, renglón)
            r = renglones.setdefault(clave, [pymupdf.Rect(w[:4]), []])
            r[0] |= pymupdf.Rect(w[:4])
            r[1].append(w[4])
    salida = []
    for (rect, palabras) in renglones.values():
        salida.append((rect.x0 * fx, rect.y0 * fy, rect.x1 * fx, rect.y1 * fy, " ".join(palabras)))
    return salida


def _capa_invisible(page, renglones):
    """Agrega el texto reconocido como capa invisible (seleccionable y buscable) sin tocar el contenido."""
    rot = page.rotation
    for x0, y0, x1, y1, texto in renglones:
        alto = y1 - y0
        if alto <= 0 or not texto.strip():
            continue
        tam = max(1.0, alto * 0.82)
        largo = pymupdf.get_text_length(texto, fontname="helv", fontsize=tam) or 1
        esc = (x1 - x0) / largo
        base = pymupdf.Point(x0, y1 - alto * 0.2) * page.derotation_matrix
        try:
            # el estiramiento horizontal se aplica en la dirección en que se lee la página
            m = pymupdf.Matrix(-rot) * pymupdf.Matrix(esc, 1) * pymupdf.Matrix(rot)
            page.insert_text(base, texto, fontsize=tam, fontname="helv", render_mode=3, rotate=rot, morph=(base, m))
        except Exception:
            pass


# ---------------------------------------------------------------- OCR en paralelo
# Cada página se reconoce en un proceso aparte (uno por núcleo, dejando uno libre para la ventana).
_DOC_TRABAJADOR = None


def nucleos_ocr():
    n = os.cpu_count() or 2
    pedido = int(AJUSTES_OCR.get("nucleos") or 0)
    if pedido > 0:
        return max(1, min(pedido, n))
    return max(1, min(n - 1, 4))


def _iniciar_trabajador(datos, td, lang, dpi):
    global _DOC_TRABAJADOR
    _DOC_TRABAJADOR = (pymupdf.open("pdf", datos), td, lang, dpi)
    if sys.platform.startswith("win"):
        try:                                          # prioridad baja: la ventana sigue respondiendo
            import ctypes
            ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
        except Exception:
            pass


def _ocr_en_trabajador(num):
    doc, td, lang, dpi = _DOC_TRABAJADOR
    return num, _palabras_ocr(doc[num], td, lang, dpi)


def _reconocer(datos, paginas, td, lang, dpi, progreso, total):
    """Devuelve {página: renglones}. Usa varios núcleos si hay más de una página."""
    resultado = {}
    hechas = 0
    if progreso:                                    # la barra avanza sobre el total de páginas del PDF
        avisar, progreso = progreso, (lambda h, t: avisar(round(h * total / len(paginas)), total))
    trabajadores = min(nucleos_ocr(), len(paginas))
    if trabajadores > 1:
        try:
            import multiprocessing as mp
            from concurrent.futures import ProcessPoolExecutor, as_completed
            ctx = mp.get_context("spawn")
            with ProcessPoolExecutor(trabajadores, mp_context=ctx, initializer=_iniciar_trabajador,
                                     initargs=(datos, td, lang, dpi)) as pool:
                for fut in as_completed([pool.submit(_ocr_en_trabajador, n) for n in paginas]):
                    num, renglones = fut.result()
                    resultado[num] = renglones
                    hechas += 1
                    if progreso:
                        progreso(hechas, len(paginas))
            return resultado
        except Exception:
            resultado.clear()                       # si algo falla, se hace en un solo núcleo
            hechas = 0
    with pymupdf.open("pdf", datos) as doc:
        for num in paginas:
            resultado[num] = _palabras_ocr(doc[num], td, lang, dpi)
            hechas += 1
            if progreso:
                progreso(hechas, len(paginas))
    return resultado


def ocr_documento(doc, ruta_salida, dpi=None, progreso=None, solo_sin_texto=True):
    """Crea un PDF buscable: conserva cada página tal cual y le agrega el texto reconocido."""
    td, lang = _exigir()
    dpi = dpi or int(AJUSTES_OCR.get("dpi", 300))
    datos = doc.tobytes()
    salida = pymupdf.open("pdf", datos)
    paginas = [p.number for p in salida if not (solo_sin_texto and pagina_tiene_texto(p))]
    reconocido = _reconocer(datos, paginas, td, lang, dpi, progreso, len(salida)) if paginas else {}
    for num in paginas:
        _capa_invisible(salida[num], reconocido[num])
    salida.save(ruta_salida, garbage=3, deflate=True)
    salida.close()
    return len(paginas)


def ocr_texto_pagina(doc, num, dpi=None):
    td, lang = _exigir()
    dpi = dpi or int(AJUSTES_OCR.get("dpi", 300))
    page = doc[num]
    tp = page.get_textpage_ocr(dpi=dpi, full=True, language=lang, tessdata=td)
    return page.get_text("text", textpage=tp)


# ---------------------------------------------------------------- tamaño de página
def resumen_tamanos(doc):
    """Texto tipo «10 oficio · 2 carta» con los tamaños de página del documento."""
    import pdf_impresion as imp
    conteo = {}
    for p in doc:
        w, h = sorted((p.rect.width, p.rect.height))
        nombre = None
        for clave, (tam, _) in imp.PAPELES.items():
            if tam and abs(tam[0] - w) < 6 and abs(tam[1] - h) < 6:
                nombre = clave.split(" (")[0]
                break
        nombre = nombre or f"{w / 72 * 2.54:.1f} × {h / 72 * 2.54:.1f} cm"
        conteo[nombre] = conteo.get(nombre, 0) + 1
    return " · ".join(f"{n} {k}" for k, n in sorted(conteo.items(), key=lambda x: -x[1]))


def cambiar_tamano(doc, ancho, alto, margen_mm=0, paginas=None):
    """Devuelve un documento nuevo donde cada página (o solo las indicadas) queda en el tamaño
    ancho × alto (puntos), escalada para que quepa completa y centrada. Las hojas acostadas siguen
    acostadas. El texto sigue siendo texto (se puede buscar y copiar)."""
    src = pymupdf.open("pdf", doc.tobytes())
    try:
        src.bake(annots=True, widgets=True)             # comentarios y firmas quedan fijos en la página
    except Exception:
        pass
    import pdf_impresion
    pdf_impresion.enderezar_paginas(src)                # páginas con giro guardado: sin esto salen de lado
    nuevo = pymupdf.open()
    m = margen_mm * 72 / 25.4
    elegidas = set(range(len(src))) if paginas is None else set(paginas)
    for p in src:
        if p.number not in elegidas:
            nuevo.insert_pdf(src, from_page=p.number, to_page=p.number)
            continue
        r = p.rect                                       # ya considera la rotación
        tw, th = (alto, ancho) if r.width > r.height else (ancho, alto)
        hoja = nuevo.new_page(width=tw, height=th)
        hoja.show_pdf_page(pymupdf.Rect(m, m, tw - m, th - m), src, p.number, keep_proportion=True)
    src.close()
    return nuevo


# ---------------------------------------------------------------- contraseñas
def guardar_con_contrasena(doc, ruta, clave):
    """Guarda una copia que pide contraseña para abrirse (cifrado AES de 256 bits)."""
    doc.save(ruta, garbage=3, deflate=True, encryption=pymupdf.PDF_ENCRYPT_AES_256,
             user_pw=clave, owner_pw=clave)


def guardar_sin_contrasena(doc, ruta):
    doc.save(ruta, garbage=3, deflate=True, encryption=pymupdf.PDF_ENCRYPT_NONE)

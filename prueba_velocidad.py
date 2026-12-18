"""
Prueba de velocidad (Configuración › Rendimiento).

Mide con un PDF de prueba que siempre es el mismo (así se pueden comparar los resultados de un día
con otro, o de una computadora con otra):
  · cuánto tarda el programa en abrir (de los últimos arranques anotados),
  · abrir un PDF de 24 hojas y mostrar la primera,
  · cambiar de página,
  · preparar 24 hojas para imprimir: en un solo núcleo y con varios núcleos,
  · qué tan rápido escribe el disco (la impresora de Windows guarda ahí lo que se va a imprimir),
  · y datos del equipo (procesador, memoria libre).
Guarda cada resultado en ~/.lector_pdf_plus/prueba_velocidad.txt
"""
import io
import os
import sys
import tempfile
import time

import pymupdf

import arranque
import render_paralelo

CARPETA = os.path.join(os.path.expanduser("~"), ".lector_pdf_plus")
RUTA_REPORTE = os.path.join(CARPETA, "prueba_velocidad.txt")
RUTA_PDF = os.path.join(CARPETA, "cache", "pdf_prueba_v1.pdf")
HOJAS = 24


# ---------------------------------------------------------------- PDF de prueba (siempre el mismo)
def pdf_de_prueba():
    """24 hojas como las de la papelería: texto con tabla, hojas escaneadas en gris y fotos a color."""
    if os.path.exists(RUTA_PDF):
        return RUTA_PDF
    import random
    from PIL import Image, ImageDraw, ImageFilter
    rnd = random.Random(7)
    os.makedirs(os.path.dirname(RUTA_PDF), exist_ok=True)

    def escaneo(ancho, alto, color):
        im = Image.new("RGB" if color else "L", (ancho, alto), (238, 236, 230) if color else 236)
        d = ImageDraw.Draw(im)
        for y in range(160, alto - 160, 46):                       # renglones «escritos»
            x = 140
            while x < ancho - 200:
                largo = rnd.randint(40, 170)
                tono = (rnd.randint(20, 70),) * 3 if color else rnd.randint(20, 70)
                d.rectangle((x, y, x + largo, y + 18), fill=tono)
                x += largo + rnd.randint(14, 30)
        if color:                                                  # una «foto»
            for k in range(40):
                r = rnd.randint(40, 260)
                cx, cy = rnd.randint(200, ancho - 200), rnd.randint(300, alto // 2)
                d.ellipse((cx - r, cy - r, cx + r, cy + r),
                          fill=(rnd.randint(40, 255), rnd.randint(40, 255), rnd.randint(40, 255)))
        im = im.filter(ImageFilter.GaussianBlur(0.8))
        b = io.BytesIO()
        im.save(b, "JPEG", quality=80)
        return b.getvalue()

    gris = escaneo(1700, 2200, False)            # 200 ppp tamaño carta
    foto = escaneo(1700, 2200, True)
    doc = pymupdf.open()
    texto = ("La papelería La Goma imprime, copia, escanea y engargola. " * 6 + "\n") * 3
    for i in range(HOJAS):
        page = doc.new_page(width=612, height=792)
        tipo = i % 3
        if tipo == 0:
            page.insert_textbox(pymupdf.Rect(54, 54, 558, 420), f"Hoja {i + 1}\n\n" + texto, fontsize=10)
            for f in range(12):                    # una tabla
                for c in range(5):
                    r = pymupdf.Rect(54 + c * 100, 440 + f * 24, 154 + c * 100, 464 + f * 24)
                    page.draw_rect(r, color=(0.3, 0.3, 0.3), width=0.6)
                    page.insert_text((r.x0 + 4, r.y1 - 7), f"{f * 5 + c}", fontsize=9)
        else:
            page.insert_image(page.rect, stream=gris if tipo == 1 else foto)
    doc.save(RUTA_PDF, garbage=3, deflate=True)
    doc.close()
    return RUTA_PDF


# ---------------------------------------------------------------- datos del equipo
def datos_equipo():
    d = {"nucleos": os.cpu_count() or 1, "procesador": "", "ram_total": 0, "ram_libre": 0}
    if sys.platform.startswith("win"):
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
                d["procesador"] = winreg.QueryValueEx(k, "ProcessorNameString")[0].strip()
        except Exception:
            pass
        try:
            import ctypes

            class MEM(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            m = MEM()
            m.dwLength = ctypes.sizeof(MEM)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            d["ram_total"], d["ram_libre"] = m.ullTotalPhys, m.ullAvailPhys
        except Exception:
            pass
    else:
        try:
            with open("/proc/meminfo") as f:
                info = {l.split(":")[0]: int(l.split()[1]) * 1024 for l in f}
            d["ram_total"], d["ram_libre"] = info.get("MemTotal", 0), info.get("MemAvailable", 0)
            with open("/proc/cpuinfo") as f:
                d["procesador"] = next((l.split(":", 1)[1].strip() for l in f if l.startswith("model name")), "")
        except Exception:
            pass
    return d


# ---------------------------------------------------------------- las pruebas
def _vaciar_memoria():
    try:
        pymupdf.TOOLS.store_shrink(100)
    except Exception:
        pass


def correr(avisar=lambda texto, fraccion: None):
    """Corre todas las pruebas (tarda ~10–40 s). Devuelve una lista de (nombre, valor, unidad, nota)."""
    res = []
    avisar("Preparando el PDF de prueba…", 0.02)
    ruta = pdf_de_prueba()

    # 1. arranque (de lo anotado en los últimos arranques)
    ultimos = arranque.ultimos(5)
    if ultimos:
        res.append(("abrir_programa", arranque.tipico(5), "s",
                    f"programa instalado, lo normal en las últimas {len(ultimos)} veces"))
    else:
        todos = arranque.ultimos(5, solo_normales=False)
        if todos:
            t = sorted(x for _, x in todos)
            res.append(("abrir_programa", t[len(t) // 2], "s",
                        "copia de un solo archivo (sin instalar): instalado abre más rápido"))

    # 2. abrir un PDF y ver la primera hoja (como en el visor, a ~110 %)
    avisar("Abriendo un PDF de 24 hojas…", 0.08)
    t = time.perf_counter()
    doc = pymupdf.open(ruta)
    doc[0].get_pixmap(dpi=110, alpha=False)
    res.append(("abrir_pdf", time.perf_counter() - t, "s", "abrir y mostrar la primera hoja"))

    # 3. cambiar de página
    avisar("Cambiando de página…", 0.14)
    t = time.perf_counter()
    for i in range(1, 13):
        doc[i].get_pixmap(dpi=110, alpha=False)
    res.append(("cambiar_pagina", (time.perf_counter() - t) / 12 * 1000, "ms", "promedio por página"))

    # 4. preparar para imprimir (300 ppp, como «Normal»). Cada prueba empieza «en frío»: sin nada
    #    guardado en la memoria de la prueba anterior, para que la comparación sea justa.
    tareas = [(i, 300, i % 3 == 1, False) for i in range(HOJAS)]
    doc.close()
    _vaciar_memoria()
    doc = pymupdf.open(ruta)
    avisar("Preparando 24 hojas para imprimir en un núcleo…", 0.22)
    t = time.perf_counter()
    datos_mb = 0
    with render_paralelo.Preparador(doc, HOJAS, forzar=False, justo=False) as prep:
        for k, (p, w, h, modo, b) in enumerate(prep.hojas(tareas)):
            datos_mb += len(b) / 1e6
            avisar(f"Un núcleo: hoja {k + 1} de {HOJAS}", 0.22 + 0.3 * (k + 1) / HOJAS)
    un_nucleo = time.perf_counter() - t
    res.append(("imprimir_1_nucleo", un_nucleo, "s", f"1 núcleo ({datos_mb:.0f} MB de datos)"))

    n = render_paralelo.nucleos()
    doc.close()
    _vaciar_memoria()
    doc = pymupdf.open(ruta)
    avisar(f"Preparando 24 hojas con {n} núcleo(s) y calidad justa…", 0.55)
    t = time.perf_counter()
    datos_mb = 0
    with render_paralelo.Preparador(doc, HOJAS, forzar=n > 1, justo=True) as prep:
        modo_par = prep.paralelo
        for k, (p, w, h, modo, b) in enumerate(prep.hojas(tareas)):
            datos_mb += len(b) / 1e6
            avisar(f"Varios núcleos: hoja {k + 1} de {HOJAS}", 0.55 + 0.3 * (k + 1) / HOJAS)
    nuevo = time.perf_counter() - t
    res.append(("imprimir_nuevo", nuevo, "s",
                (f"{n} núcleos" if modo_par else "1 núcleo")
                + f" y calidad justa ({datos_mb:.0f} MB de datos)"))
    if nuevo > 0:
        res.append(("mejora_imprimir", un_nucleo / nuevo, "x", "más rápido que antes"))
    doc.close()

    # 5. disco (Windows guarda ahí lo que se manda a la impresora)
    avisar("Midiendo el disco…", 0.9)
    try:
        bloque = os.urandom(4 * 1024 * 1024)
        fd, tmp = tempfile.mkstemp(prefix="lagoma_", suffix=".tmp")
        t = time.perf_counter()
        with os.fdopen(fd, "wb") as f:
            for _ in range(16):                    # 64 MB
                f.write(bloque)
            f.flush()
            os.fsync(f.fileno())
        seg = time.perf_counter() - t
        os.remove(tmp)
        res.append(("disco", 64 / seg if seg else 0, "MB/s", "escribir en el disco"))
    except Exception:
        pass
    avisar("Listo", 1.0)
    return res


# ---------------------------------------------------------------- interpretar y guardar
UMBRALES = {                    # (bien hasta, regular hasta) — para decir «Bien / Regular / Lento»
    "abrir_programa": (1.5, 3.0), "abrir_pdf": (0.4, 1.0), "cambiar_pagina": (60, 150),
    "imprimir_nuevo": (8, 20), "imprimir_1_nucleo": (10, 25),
}
NOMBRES = {
    "abrir_programa": "Abrir el programa", "abrir_pdf": "Abrir un PDF", "cambiar_pagina": "Cambiar de página",
    "imprimir_1_nucleo": "Preparar 24 hojas (como antes)", "imprimir_nuevo": "Preparar 24 hojas (ahora)",
    "mejora_imprimir": "Mejora al imprimir", "disco": "Velocidad del disco",
}


def calificar(clave, valor):
    if clave == "disco":
        return "Bien" if valor >= 150 else "Regular" if valor >= 60 else "Lento"
    if clave == "mejora_imprimir":
        return "Bien" if valor >= 1.4 else "Regular" if valor >= 1.1 else "Igual"
    if clave in UMBRALES:
        b, r = UMBRALES[clave]
        return "Bien" if valor <= b else "Regular" if valor <= r else "Lento"
    return ""


def formato(valor, unidad):
    if unidad == "ms":
        return f"{valor:.0f} ms"
    if unidad == "MB/s":
        return f"{valor:.0f} MB/s"
    if unidad == "x":
        return f"{valor:.1f} veces"
    return f"{valor:.2f} s"


def guardar(resultados, version=""):
    eq = datos_equipo()
    lineas = [f"===== {time.strftime('%Y-%m-%d %H:%M')}  ·  Lector PDF La Goma v{version}",
              f"Equipo: {eq['procesador'] or '?'} · {eq['nucleos']} núcleos · memoria "
              f"{eq['ram_total'] / 2**30:.1f} GB ({eq['ram_libre'] / 2**30:.1f} GB libres)"]
    for clave, valor, unidad, nota in resultados:
        lineas.append(f"  {NOMBRES.get(clave, clave):<32} {formato(valor, unidad):>12}   "
                      f"{calificar(clave, valor):<8} {nota}")
    try:
        os.makedirs(CARPETA, exist_ok=True)
        with open(RUTA_REPORTE, "a", encoding="utf-8") as f:
            f.write("\n".join(lineas) + "\n\n")
    except Exception:
        pass
    return eq


def anterior():
    """Resultados de la prueba anterior {clave: valor}, para comparar."""
    try:
        with open(RUTA_REPORTE, encoding="utf-8") as f:
            bloques = f.read().strip().split("=====")
    except Exception:
        return {}
    if len(bloques) < 2:
        return {}
    inverso = {v: k for k, v in NOMBRES.items()}
    out = {}
    for l in bloques[-1].splitlines()[2:]:
        nombre = l[2:34].strip()
        if nombre in inverso:
            try:
                out[inverso[nombre]] = float(l[34:47].split()[0])
            except (ValueError, IndexError):
                pass
    return out

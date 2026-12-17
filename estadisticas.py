"""Contador del día (se muestra en el ticket «Hoy» de la pantalla de inicio)."""
import json
import os
import time

CARPETA = os.path.join(os.path.expanduser("~"), ".lector_pdf_plus")
RUTA = os.path.join(CARPETA, "hoy.json")
CLAVES = ("abiertos", "hojas_color", "hojas_bn", "trabajos", "convertidos")


def _hoy():
    return time.strftime("%Y-%m-%d")


def leer():
    try:
        with open(RUTA, encoding="utf-8") as f:
            datos = json.load(f)
        if datos.get("fecha") == _hoy():
            return datos
    except Exception:
        pass
    return {"fecha": _hoy(), **{k: 0 for k in CLAVES}}


AL_IMPRIMIR = []          # funciones que se llaman con (nombre_de_archivo) al terminar de imprimir


def impresos_hoy():
    """{nombre de archivo: [veces, «HH:MM» de la última vez]} de lo impreso hoy."""
    return leer().get("impresos", {})


def sumar(por_hora=0, impreso=None, **cuentas):
    """Suma al contador del día. por_hora: hojas que se anotan en la hora actual (gráfica del ticket).
    impreso: nombre del archivo que se acaba de imprimir (para marcar su pestaña «✓ Impreso»)."""
    datos = leer()
    for k, n in cuentas.items():
        datos[k] = int(datos.get(k, 0)) + int(n)
    if por_hora:
        horas = datos.setdefault("por_hora", {})
        h = str(time.localtime().tm_hour)
        horas[h] = int(horas.get(h, 0)) + int(por_hora)
    if impreso:
        imp = datos.setdefault("impresos", {})
        veces = int(imp.get(impreso, [0])[0]) + 1
        imp[impreso] = [veces, time.strftime("%H:%M")]
    try:
        os.makedirs(CARPETA, exist_ok=True)
        tmp = RUTA + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(datos, f)
        os.replace(tmp, RUTA)
    except Exception:
        pass


# ---------------------------------------------------------------- historial de impresiones
import csv

RUTA_HIST = os.path.join(CARPETA, "historial_impresiones.csv")
COLUMNAS = ["fecha", "hora", "archivo", "impresora", "hojas_color", "hojas_bn", "copias", "forma"]
MAX_RENGLONES = 100_000           # ~5 años de uso intenso; los más viejos se descartan


PRIVADO = "(documento privado)"
DISCRETO = False          # modo discreto: el historial no guarda el nombre del archivo


def anonimizar_historial(antes_de=None):
    """Quita los nombres de archivo del historial (las hojas y fechas se quedan para las cuentas).
    antes_de: 'AAAA-MM-DD' — solo renglones más viejos que esa fecha; None = todos."""
    filas = leer_historial()
    n = 0
    for r in filas:
        if r.get("archivo") not in ("", PRIVADO) and (antes_de is None or r.get("fecha", "") < antes_de):
            r["archivo"] = PRIVADO
            n += 1
    if n:
        tmp = RUTA_HIST + ".tmp"
        with open(tmp, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=COLUMNAS, extrasaction="ignore")
            w.writeheader()
            w.writerows(filas)
        os.replace(tmp, RUTA_HIST)
    return n


def registrar_impresion(archivo, impresora, hojas_color, hojas_bn, copias=1, forma="Normal"):
    """Anota un trabajo en el historial y lo suma al contador del día."""
    nombre = os.path.basename(archivo or "Documento")
    sumar(hojas_color=hojas_color, hojas_bn=hojas_bn, trabajos=1, por_hora=int(hojas_color) + int(hojas_bn),
          impreso=nombre)
    for f in list(AL_IMPRIMIR):
        try:
            f(nombre)
        except Exception:
            pass
    renglon = [time.strftime("%Y-%m-%d"), time.strftime("%H:%M"), PRIVADO if DISCRETO else nombre,
               impresora or "", int(hojas_color), int(hojas_bn), int(copias), forma]
    try:
        os.makedirs(CARPETA, exist_ok=True)
        nuevo = not os.path.exists(RUTA_HIST)
        with open(RUTA_HIST, "a", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            if nuevo:
                w.writerow(COLUMNAS)
            w.writerow(renglon)
        if os.path.getsize(RUTA_HIST) > 12_000_000:
            _recortar()
    except Exception:
        pass


def _recortar():
    filas = leer_historial()
    filas = filas[-MAX_RENGLONES // 2:]
    with open(RUTA_HIST, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNAS)
        w.writeheader()
        w.writerows(filas)


def leer_historial(desde=None, hasta=None):
    """Lista de diccionarios (del más viejo al más nuevo). desde/hasta: 'AAAA-MM-DD' inclusive."""
    if not os.path.exists(RUTA_HIST):
        return []
    filas = []
    try:
        with open(RUTA_HIST, newline="", encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                fecha = r.get("fecha", "")
                if (desde and fecha < desde) or (hasta and fecha > hasta):
                    continue
                for k in ("hojas_color", "hojas_bn", "copias"):
                    try:
                        r[k] = int(r.get(k) or 0)
                    except ValueError:
                        r[k] = 0
                filas.append(r)
    except Exception:
        return []
    return filas


def borrar_historial():
    try:
        os.remove(RUTA_HIST)
    except OSError:
        pass


def exportar_excel(filas, ruta, titulo="Historial de impresiones"):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    wb = Workbook()
    ws = wb.active
    ws.title = "Historial"
    ws.append([titulo])
    ws["A1"].font = Font(bold=True, size=14)
    ws.append([])
    enc = ["Fecha", "Hora", "Archivo", "Impresora", "Hojas a color", "Hojas en B/N", "Total de hojas", "Copias",
           "Forma"]
    ws.append(enc)
    for c in range(1, len(enc) + 1):
        celda = ws.cell(row=3, column=c)
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor="D6406C")
        celda.alignment = Alignment(horizontal="center")
    for i, r in enumerate(filas, start=4):
        ws.append([r["fecha"], r["hora"], r["archivo"], r["impresora"], r["hojas_color"], r["hojas_bn"],
                   None, r["copias"], r.get("forma", "")])
        ws.cell(row=i, column=7, value=f"=E{i}+F{i}")
    fin = 3 + len(filas)
    tot = fin + 1
    ws.cell(row=tot, column=4, value="TOTAL").font = Font(bold=True)
    for col in ("E", "F", "G"):
        ws[f"{col}{tot}"] = f"=SUM({col}4:{col}{fin})" if filas else 0
        ws[f"{col}{tot}"].font = Font(bold=True)
    for c, ancho in enumerate([12, 8, 40, 30, 14, 14, 15, 8, 14], start=1):
        ws.column_dimensions[get_column_letter(c)].width = ancho
    ws.freeze_panes = "A4"
    if filas:
        ws.auto_filter.ref = f"A3:I{fin}"
    wb.save(ruta)

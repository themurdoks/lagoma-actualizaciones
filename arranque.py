"""
Medición del arranque: anota cuánto tarda en abrir el programa (desde que Windows crea el proceso hasta
que la ventana queda lista) en ~/.lector_pdf_plus/arranque.log — se ve en el diagnóstico (Ctrl+Mayús+D).
11.0: sin la pantalla de bienvenida ni el precalentado del modo clásico.
"""
import os
import sys
import time

_T_PYTHON = time.time()            # momento en que empezó a correr el código del programa
_MARCAS = [("python", _T_PYTHON)]
CARPETA = os.path.join(os.path.expanduser("~"), ".lector_pdf_plus")
RUTA_LOG = os.path.join(CARPETA, "arranque.log")
MAX_LINEAS = 40


def _creacion_proceso():
    """Hora (time.time) en que Windows creó este proceso; None si no se puede saber."""
    if not sys.platform.startswith("win"):
        return None
    try:
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.windll.kernel32
        creado, salida, nucleo, usuario = (wintypes.FILETIME() for _ in range(4))
        if not k32.GetProcessTimes(k32.GetCurrentProcess(), ctypes.byref(creado), ctypes.byref(salida),
                                   ctypes.byref(nucleo), ctypes.byref(usuario)):
            return None
        n = (creado.dwHighDateTime << 32) | creado.dwLowDateTime     # centenas de ns desde 1601
        return n / 1e7 - 11644473600.0
    except Exception:
        return None


def marcar(nombre):
    _MARCAS.append((nombre, time.time()))


def resumen():
    """Texto corto con los tiempos de este arranque (en segundos)."""
    inicio = _creacion_proceso() or _T_PYTHON
    partes = []
    previo = inicio
    for nombre, t in _MARCAS:
        if nombre == "python" and inicio == _T_PYTHON:
            continue
        partes.append(f"{nombre} +{t - previo:.2f}")
        previo = t
    total = _MARCAS[-1][1] - inicio
    return total, " · ".join(partes)


def guardar(version, total=None, detalle=None):
    """Escribe una línea en arranque.log (se conservan las últimas MAX_LINEAS)."""
    try:
        if total is None:
            total, detalle = resumen()
        linea = f"{time.strftime('%Y-%m-%d %H:%M:%S')}  v{version}  total {total:.2f} s  ({detalle})"
        os.makedirs(CARPETA, exist_ok=True)
        lineas = []
        if os.path.exists(RUTA_LOG):
            with open(RUTA_LOG, encoding="utf-8", errors="replace") as f:
                lineas = f.read().splitlines()[-(MAX_LINEAS - 1):]
        lineas.append(linea)
        with open(RUTA_LOG, "w", encoding="utf-8") as f:
            f.write("\n".join(lineas) + "\n")
        return total
    except Exception:
        return None


def _fue_normal(linea):
    """False si en ese arranque hubo una pregunta o una actualización (p. ej. «cerrar la otra versión»
    o instalar el .exe nuevo): esos segundos no son lo que tarda en abrir normalmente."""
    if "portatil" in linea:                 # el .exe de un solo archivo: se descomprime cada vez (no es lo normal)
        return False
    i = linea.find("antes_de_ventana +")
    if i < 0:
        return True
    try:
        return float(linea[i + 18:].split(" ", 1)[0]) < 0.5
    except ValueError:
        return True


def ultimos(n=5, solo_normales=True):
    """Últimos tiempos totales registrados (segundos), del más viejo al más nuevo."""
    try:
        with open(RUTA_LOG, encoding="utf-8", errors="replace") as f:
            lineas = f.read().splitlines()
        res = []
        for l in lineas:
            i = l.find(" total ")
            if i >= 0 and (not solo_normales or _fue_normal(l)):
                res.append((l[:16], float(l[i + 7:].split(" s", 1)[0])))
        return res[-n:]
    except Exception:
        return []


def tipico(n=5):
    """Lo que «normalmente» tarda en abrir: la mediana de los últimos arranques normales
    (un arranque raro, como el primero del día, no la descompone)."""
    t = sorted(x for _, x in ultimos(n))
    if not t:
        return None
    m = len(t) // 2
    return t[m] if len(t) % 2 else (t[m - 1] + t[m]) / 2

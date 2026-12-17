"""
Medición del arranque y «precalentado» en segundo plano.

· Anota cuánto tarda en abrir el programa (desde que Windows crea el proceso hasta que la ventana
  queda lista) en ~/.lector_pdf_plus/arranque.log  — se ve en Configuración › Acerca de.
· Cuando la ventana ya está a la vista, carga en segundo plano lo que se usa después
  (impresoras, Pillow, ventanas de papelería…) para que el primer clic en Imprimir, Fotos o
  Convertir responda al instante en lugar de hacer esperar.
"""
import os
import sys
import threading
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


def guardar(version):
    """Escribe una línea en arranque.log (se conservan las últimas MAX_LINEAS)."""
    try:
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


def ultimos(n=5):
    """Últimos tiempos totales registrados (segundos), del más viejo al más nuevo."""
    try:
        with open(RUTA_LOG, encoding="utf-8", errors="replace") as f:
            lineas = f.read().splitlines()[-n:]
        res = []
        for l in lineas:
            i = l.find(" total ")
            if i >= 0:
                res.append((l[:16], float(l[i + 7:].split(" s", 1)[0])))
        return res
    except Exception:
        return []


# ------------------------------------------------------------------ precalentado
def _baja_prioridad():
    """Que el precalentado no le quite procesador a lo que el usuario está haciendo."""
    if sys.platform.startswith("win"):
        try:
            import ctypes
            k32 = ctypes.windll.kernel32
            k32.SetThreadPriority(k32.GetCurrentThread(), -2)     # THREAD_PRIORITY_LOWEST
        except Exception:
            pass


def precalentar(modulos, tareas=()):
    """Importa módulos y corre funciones en un hilo aparte, de a uno, sin bloquear la ventana."""
    def trabajo():
        _baja_prioridad()
        for m in modulos:
            try:
                __import__(m)
            except Exception:
                pass
            time.sleep(0.02)          # deja respirar a la ventana entre uno y otro
        for f in tareas:
            try:
                f()
            except Exception:
                pass
    h = threading.Thread(target=trabajo, name="precalentar", daemon=True)
    h.start()
    return h

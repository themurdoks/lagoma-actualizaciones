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


# ------------------------------------------------------------------ pantalla de bienvenida
PUERTO = None              # puerto de «ventana única» ya reservado (lo usa main)
PREPARADO = False
_BIENVENIDA = None


def _dpi():
    """Nitidez en pantallas con escala (debe ir antes de crear la primera ventana)."""
    if sys.platform.startswith("win"):
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("LaGoma.LectorPDF")
        except Exception:
            pass


def preparar():
    """Se llama al empezar, antes de cargar lo pesado: reserva la «ventana única» y, si este es el
    primer programa abierto, muestra el logo mientras termina de cargar."""
    global PUERTO, PREPARADO
    if PREPARADO or "--multiprocessing-fork" in sys.argv or "--desinstalar" in sys.argv:
        return
    PREPARADO = True
    _dpi()
    try:
        import instancia
        PUERTO = instancia.reservar()
    except Exception:
        PUERTO = None
    if PUERTO is None:
        if "--segundo-plano" in sys.argv:
            sys.exit(0)                # ya hay uno listo: no hace falta otro
        _pasar_a_la_abierta()          # ya hay una ventana (o está lista en segundo plano): que se muestre
        return                         # (si no se pudo, sigue el camino normal)
    if "--segundo-plano" in sys.argv:
        return                         # al prender Windows: sin logo, la ventana se queda escondida
    try:
        import config
        if not config.cargar().get("pantalla_bienvenida", True):
            return
        mostrar_bienvenida()
        marcar("logo")
    except Exception:
        cerrar_bienvenida()


def _pasar_a_la_abierta():
    """Atajo: si ya hay un Lector PDF abierto (o listo en segundo plano) de esta misma versión,
    se le manda el aviso y este proceso termina sin cargar la ventana ni nada pesado."""
    try:
        import instancia
        import instalador
        rutas = [os.path.abspath(a) for a in sys.argv[1:] if os.path.isfile(a)]
        if sys.platform.startswith("win"):
            try:                                      # que la ventana escondida pueda pasar al frente
                import ctypes
                ctypes.windll.user32.AllowSetForegroundWindow(-1)
            except Exception:
                pass
        if instancia.enviar_a_existente(rutas, instalador.VERSION, _creacion_proceso() or _T_PYTHON):
            sys.exit(0)
    except SystemExit:
        raise
    except Exception:
        pass


def mostrar_bienvenida():
    global _BIENVENIDA
    import tkinter as tk
    import ui_estilo as ui
    C = ui.C
    raiz = tk.Tk()
    raiz.withdraw()
    raiz.overrideredirect(True)
    clave = "#010203"                              # color que Windows vuelve transparente (esquinas redondas)
    es_win = sys.platform.startswith("win")
    fondo = clave if es_win else C["app"]
    if es_win:
        try:
            raiz.attributes("-transparentcolor", clave)
        except tk.TclError:
            fondo = C["app"]
    esc = max(1.0, raiz.winfo_fpixels("1i") / 96)
    # tarjeta color crema (el fondo del logo oficial) con el logo completo; igual en modo claro u oscuro
    crema, marino = ui.MARCA["crema"], ui.MARCA["marino"]
    w, h = int(380 * esc), int(330 * esc)
    raiz.configure(bg=fondo)
    cv = tk.Canvas(raiz, width=w, height=h, bg=fondo, highlightthickness=0)
    cv.pack()
    for i in (6, 4, 2):                            # sombra suave
        ui.rect_redondeado(cv, 8 - i // 2, 8 + i // 2, w - 8 + i // 2, h - 8 + i, ui.RADIO_GR + 2,
                           fill=ui.mezcla(C["app"], "#000000", 0.05 * (7 - i)), outline="")
    ui.rect_redondeado(cv, 8, 8, w - 8, h - 10, ui.RADIO_GR, fill=crema, outline=ui.mezcla(crema, marino, 0.1))
    # el logo ya viene escalado para cada tamaño de pantalla (así no hace falta cargar Pillow aquí)
    disp = (100, 125, 150, 175, 200)
    elegido = min(disp, key=lambda d: abs(d - esc * 100))
    try:
        foto = tk.PhotoImage(master=raiz, file=ui.ruta_marca(f"logo_{elegido}.png"))
        cv.create_image(w / 2, 28 * esc, image=foto, anchor="n")
        cv._foto = foto
    except tk.TclError:
        cv.create_text(w / 2, 110 * esc, text="La Goma", fill=ui.MARCA["rojo"],
                       font=("Arial", round(30), "bold"))
    familia = "Archivo" if es_win else "DejaVu Sans"
    try:
        import instalador
        ver = f"v{instalador.VERSION}"
    except Exception:
        ver = ""
    cv.create_text(w / 2, 250 * esc, text=f"Lector PDF  ·  {ver}", fill=ui.mezcla(marino, crema, 0.3),
                   font=(familia, 10))
    ui.rect_redondeado(cv, w / 2 - 60 * esc, 278 * esc, w / 2 + 60 * esc, 284 * esc, 3,
                       fill=ui.mezcla(crema, marino, 0.1), outline="")
    ui.rect_redondeado(cv, w / 2 - 60 * esc, 278 * esc, w / 2 - 10 * esc, 284 * esc, 3, fill=ui.MARCA["rojo"],
                       outline="")
    x = (raiz.winfo_screenwidth() - w) // 2
    y = (raiz.winfo_screenheight() - h) // 2
    raiz.geometry(f"{w}x{h}+{x}+{y}")
    raiz.deiconify()
    raiz.update()
    _BIENVENIDA = raiz
    # que el resto del programa no use esta ventana como «la principal»
    import tkinter
    tkinter._default_root = None
    return raiz


def avanzar_bienvenida(fraccion):
    """Mueve la barrita del logo (se llama entre los pasos del arranque)."""
    r = _BIENVENIDA
    if r is None:
        return
    try:
        import ui_estilo as ui
        cv = r.winfo_children()[0]
        esc = max(1.0, r.winfo_fpixels("1i") / 96)
        w = int(cv.cget("width"))
        x1 = w / 2 - 60 * esc
        cv.delete("avance")
        ui.rect_redondeado(cv, x1, 278 * esc, x1 + max(12, 120 * esc * fraccion), 284 * esc, 3,
                           fill=ui.MARCA["rojo"], outline="", tags="avance")
        r.update_idletasks()
        r.update()
    except Exception:
        pass


def cerrar_bienvenida():
    global _BIENVENIDA
    r, _BIENVENIDA = _BIENVENIDA, None
    if r is not None:
        try:
            r.destroy()
        except Exception:
            pass

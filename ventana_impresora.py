"""
11.6: la ventana «Propiedades de la impresora» del controlador, en un proceso aparte.

Antes se abría con win32print.DocumentProperties dentro del programa: pywin32 no suelta el candado de Python
(GIL) mientras esa ventana está abierta y, como además era «hija» de la ventana principal, las dos se quedaban
esperándose y Windows decía «No responde». Aquí el controlador corre solo: si se traba, el programa sigue.
"""
import base64
import json
import os
import struct
import subprocess
import sys
import tempfile
import threading
import time

BANDERA = "--ventana-impresora"
DM_OUT_BUFFER, DM_IN_PROMPT, DM_IN_BUFFER = 2, 4, 8

# DEVMODEW (wingdi.h) hasta dmPanningHeight: (nombre en pywin32, desplazamiento, formato)
_CAMPOS = [("SpecVersion", 64, "H"), ("DriverVersion", 66, "H"), ("Fields", 72, "I"),
           ("Orientation", 76, "h"), ("PaperSize", 78, "h"), ("PaperLength", 80, "h"), ("PaperWidth", 82, "h"),
           ("Scale", 84, "h"), ("Copies", 86, "h"), ("DefaultSource", 88, "h"), ("PrintQuality", 90, "h"),
           ("Color", 92, "h"), ("Duplex", 94, "h"), ("YResolution", 96, "h"), ("TTOption", 98, "h"),
           ("Collate", 100, "h"), ("LogPixels", 166, "H"), ("BitsPerPel", 168, "I"), ("PelsWidth", 172, "I"),
           ("PelsHeight", 176, "I"), ("DisplayFlags", 180, "I"), ("DisplayFrequency", 184, "I"),
           ("ICMMethod", 188, "I"), ("ICMIntent", 192, "I"), ("MediaType", 196, "I"), ("DitherType", 200, "I"),
           ("Reserved1", 204, "I"), ("Reserved2", 208, "I"), ("PanningWidth", 212, "I"), ("PanningHeight", 216, "I")]
_TAM = 220


def _texto(b):
    return b.decode("utf-16-le", "ignore").split("\0")[0]


def _ancho(t, letras=32):
    return (t or "").encode("utf-16-le")[:(letras - 1) * 2].ljust(letras * 2, b"\0")


def a_bytes(dm):
    """PyDEVMODE → los bytes de un DEVMODEW."""
    extra = bytes(dm.DriverData or b"")
    b = bytearray(_TAM)
    b[0:64] = _ancho(dm.DeviceName)
    b[102:166] = _ancho(dm.FormName)
    struct.pack_into("<HH", b, 68, _TAM, len(extra))
    for n, d, f in _CAMPOS:
        struct.pack_into("<" + f, b, d, getattr(dm, n))
    return bytes(b) + extra


def de_bytes(b):
    """Los bytes de un DEVMODEW → PyDEVMODE (para imprimir con pywin32)."""
    import pywintypes
    tam, extra = struct.unpack_from("<HH", b, 68)
    dm = pywintypes.DEVMODEType(extra)
    dm.DeviceName, dm.FormName = _texto(b[0:64]), _texto(b[102:166])
    for n, d, f in _CAMPOS:
        if d + struct.calcsize(f) <= tam:
            setattr(dm, n, struct.unpack_from("<" + f, b, d)[0])
    if extra:
        dm.DriverData = bytes(b[tam:tam + extra])
    return dm


# ------------------------------------------------------------------------------- en el programa
class Ventana:
    """Abre una ventana a la vez. `abrir` espera sin congelar nada; `cerrar` la quita aunque esté trabada."""

    def __init__(self):
        self._p = None
        self._candado = threading.Lock()
        self._cerrada = False

    def abierta(self):
        return self._p is not None and self._p.poll() is None

    def abrir(self, impresora, devmode=None):
        """Devuelve (estado, PyDEVMODE): estado = ok | cancelado | cerrada | ya_abierta."""
        with self._candado:
            if self.abierta():
                return "ya_abierta", None
            carpeta = tempfile.mkdtemp(prefix="lagoma_imp_")
            pedido, salida = os.path.join(carpeta, "pedido.json"), os.path.join(carpeta, "respuesta.json")
            with open(pedido, "w", encoding="utf-8") as f:
                json.dump({"impresora": impresora, "padre": os.getpid(), "salida": salida,
                           "devmode": base64.b64encode(a_bytes(devmode)).decode() if devmode is not None else None}, f)
            if getattr(sys, "frozen", False):
                orden = [sys.executable, BANDERA, pedido]
            else:
                orden = [sys.executable, os.path.abspath(__file__), BANDERA, pedido]
            self._cerrada = False
            self._p = subprocess.Popen(orden, close_fds=True)
            try:                                   # que la ventana nueva pueda salir al frente
                import ctypes
                ctypes.windll.user32.AllowSetForegroundWindow(self._p.pid)
            except Exception:
                pass
        try:
            self._p.wait()
            if self._cerrada:
                return "cerrada", None
            try:
                with open(salida, encoding="utf-8") as f:
                    r = json.load(f)
            except Exception:
                raise RuntimeError("el controlador de la impresora cerró su ventana con un error")
            if r.get("error"):
                raise RuntimeError(r["error"])
            if not r.get("devmode"):
                return "cancelado", None
            return "ok", de_bytes(base64.b64decode(r["devmode"]))
        finally:
            for a in (pedido, salida):
                try:
                    os.remove(a)
                except OSError:
                    pass
            try:
                os.rmdir(carpeta)
            except OSError:
                pass

    def cerrar(self):
        if self.abierta():
            self._cerrada = True
            self._p.kill()
        return True


# ------------------------------------------------------------------------------- en el proceso aparte
def _al_frente():
    """Trae al frente la ventana del controlador en cuanto aparece (no tiene ventana madre)."""
    import ctypes
    from ctypes import wintypes
    u = ctypes.WinDLL("user32")
    yo = os.getpid()
    tipo = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    u.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND] + [ctypes.c_int] * 4 + [wintypes.UINT]
    for _ in range(300):                            # hasta 60 s: hay controladores que tardan
        halladas = []

        def ver(h, _l):
            pid = wintypes.DWORD()
            u.GetWindowThreadProcessId(h, ctypes.byref(pid))
            if pid.value == yo and u.IsWindowVisible(h):
                halladas.append(h)
            return True
        u.EnumWindows(tipo(ver), 0)
        if halladas:
            h = halladas[0]
            # «siempre visible» un instante y se quita: así sale arriba aunque Windows no le dé el foco
            u.SetWindowPos(h, wintypes.HWND(-1), 0, 0, 0, 0, 0x43)
            u.SetWindowPos(h, wintypes.HWND(-2), 0, 0, 0, 0, 0x43)
            u.SetForegroundWindow(h)
            return
        time.sleep(0.2)


def _vigilar_padre(pid):
    """Si se cierra el programa, esta ventana no se queda huérfana."""
    import ctypes
    from ctypes import wintypes
    k = ctypes.WinDLL("kernel32")
    k.OpenProcess.restype = wintypes.HANDLE
    k.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    h = k.OpenProcess(0x00100000, False, int(pid))
    if h:
        k.WaitForSingleObject(h, 0xFFFFFFFF)
        os._exit(3)


def _mostrar(impresora, previo, banderas=DM_IN_PROMPT | DM_IN_BUFFER | DM_OUT_BUFFER):
    """Con ctypes (suelta el candado de Python). Devuelve los bytes elegidos, o None si se canceló."""
    import ctypes
    from ctypes import wintypes
    w = ctypes.WinDLL("winspool.drv", use_last_error=True)
    w.OpenPrinterW.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(wintypes.HANDLE), ctypes.c_void_p]
    w.ClosePrinter.argtypes = [wintypes.HANDLE]
    w.DocumentPropertiesW.argtypes = [wintypes.HWND, wintypes.HANDLE, wintypes.LPCWSTR, ctypes.c_void_p,
                                      ctypes.c_void_p, wintypes.DWORD]
    w.DocumentPropertiesW.restype = wintypes.LONG
    h = wintypes.HANDLE()
    if not w.OpenPrinterW(impresora, ctypes.byref(h), None):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        tam = w.DocumentPropertiesW(None, h, impresora, None, None, 0)
        if tam <= 0:
            raise RuntimeError("la impresora no contestó (¿está apagada o desconectada?)")
        cupo = max(tam, len(previo or b"")) + 1024
        entrada, salida = ctypes.create_string_buffer(cupo), ctypes.create_string_buffer(cupo)
        if previo:
            ctypes.memmove(entrada, previo, len(previo))
        elif w.DocumentPropertiesW(None, h, impresora, entrada, None, DM_OUT_BUFFER) < 0:
            raise RuntimeError("no se pudieron leer los ajustes de la impresora")
        r = w.DocumentPropertiesW(None, h, impresora, salida, entrada, banderas)
        if r < 0:
            raise RuntimeError("el controlador de la impresora no pudo abrir su ventana")
        if r != 1:                                  # 1 = Aceptar
            return None
        a, b = struct.unpack_from("<HH", salida.raw, 68)
        return salida.raw[:a + b]
    finally:
        w.ClosePrinter(h)


def proceso(pedido):
    with open(pedido, encoding="utf-8") as f:
        p = json.load(f)
    r = {}
    try:
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
        try:
            ctypes.windll.ole32.CoInitializeEx(None, 2)          # varios controladores (Epson, Canon) lo necesitan
        except Exception:
            pass
        threading.Thread(target=_vigilar_padre, args=(p["padre"],), daemon=True).start()
        threading.Thread(target=_al_frente, daemon=True).start()
        b = _mostrar(p["impresora"], base64.b64decode(p["devmode"]) if p.get("devmode") else None)
        r["devmode"] = base64.b64encode(b).decode() if b else None
    except Exception as ex:
        r["error"] = str(ex)
    with open(p["salida"] + ".tmp", "w", encoding="utf-8") as f:
        json.dump(r, f)
    os.replace(p["salida"] + ".tmp", p["salida"])
    os._exit(0)                                     # sin esperar hilos que deje vivos el controlador


if __name__ == "__main__" and BANDERA in sys.argv:
    proceso(sys.argv[sys.argv.index(BANDERA) + 1])

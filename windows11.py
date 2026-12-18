"""
Detalles de Windows 11 (versión 9.3). Todo es «si se puede»: en Windows viejo o fuera de Windows no hace
nada y nunca truena.

  • tono_de_fondo()       color promedio del fondo de pantalla, para teñir apenas el programa (efecto «Mica»).
  • barra_titulo(win)     barra de título del mismo color que el programa.
  • Progreso(root)        el ícono de la barra de tareas se llena en verde mientras imprime.
  • avisar(root, ...)     aviso de Windows (abajo a la derecha) aunque el programa esté minimizado.
  • lista_saltos(...)     clic derecho en el ícono de la barra de tareas: tareas y archivos recientes.
  • reciente(ruta)        anota un archivo en los recientes de Windows (no en modo discreto).
"""
import json
import os
import sys
import threading

ES_WIN = sys.platform.startswith("win")
APP_ID = "LaGoma.LectorPDF"
_CACHE = os.path.join(os.path.expanduser("~"), ".lector_pdf_plus", "cache", "tono_fondo.json")


def _hwnd(win):
    import ctypes
    win.update_idletasks()
    return ctypes.windll.user32.GetParent(win.winfo_id()) or win.winfo_id()


# ====================================================================== «Mica»: tono del fondo de pantalla
def _ruta_fondo():
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\Desktop") as k:
        ruta = winreg.QueryValueEx(k, "WallPaper")[0]
    if ruta and os.path.exists(ruta):
        return ruta
    t = os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "Themes", "TranscodedWallpaper")
    return t if os.path.exists(t) else None


def _color_solido():
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\Colors") as k:
        r, g, b = (int(x) for x in winreg.QueryValueEx(k, "Background")[0].split()[:3])
    return "#%02X%02X%02X" % (r, g, b)


def tono_de_fondo():
    """Color promedio del fondo de pantalla ("#RRGGBB") o None. Se guarda para no leer la imagen cada vez."""
    if not ES_WIN:
        return os.environ.get("LECTOR_TONO") or None             # para pruebas
    try:
        ruta = _ruta_fondo()
        firma = f"{ruta}|{os.path.getmtime(ruta):.0f}" if ruta else "solido"
        try:
            with open(_CACHE, encoding="utf-8") as f:
                g = json.load(f)
            if g.get("firma") == firma:
                return g.get("color")
        except (OSError, ValueError):
            pass
        if ruta:
            from PIL import Image, ImageStat
            with Image.open(ruta) as im:
                im.draft("RGB", (64, 64))
                im = im.convert("RGB")
                im.thumbnail((48, 48))
                r, g_, b = (int(v) for v in ImageStat.Stat(im).mean[:3])
            color = "#%02X%02X%02X" % (r, g_, b)
        else:
            color = _color_solido()
        os.makedirs(os.path.dirname(_CACHE), exist_ok=True)
        with open(_CACHE, "w", encoding="utf-8") as f:
            json.dump({"firma": firma, "color": color}, f)
        return color
    except Exception:
        return None


def _colorref(hex_):
    r, g, b = int(hex_[1:3], 16), int(hex_[3:5], 16), int(hex_[5:7], 16)
    return r | (g << 8) | (b << 16)


def barra_titulo(win, fondo, texto):
    """Barra de título del color del programa (Windows 11; en Windows 10 no hace nada)."""
    if not ES_WIN:
        return
    try:
        import ctypes
        hwnd = _hwnd(win)
        dwm = ctypes.windll.dwmapi
        for atributo, color in ((35, fondo), (36, texto)):          # DWMWA_CAPTION_COLOR / TEXT_COLOR
            v = ctypes.c_int(_colorref(color))
            dwm.DwmSetWindowAttribute(hwnd, atributo, ctypes.byref(v), ctypes.sizeof(v))
    except Exception:
        pass


# ====================================================================== progreso en la barra de tareas
class Progreso:
    """ITaskbarList3 por ctypes (sin programas extra). Se usa desde el hilo de la ventana."""
    NINGUNO, NORMAL, ERROR = 0, 2, 4

    def __init__(self, root):
        self.root, self._tb, self._hwnd = root, None, None
        if not ES_WIN:
            return
        try:
            import ctypes
            from ctypes import wintypes

            class GUID(ctypes.Structure):
                _fields_ = [("a", ctypes.c_ulong), ("b", ctypes.c_ushort), ("c", ctypes.c_ushort),
                            ("d", ctypes.c_ubyte * 8)]
            ole = ctypes.windll.ole32
            ole.CoInitialize(None)
            clsid, iid = GUID(), GUID()
            ole.CLSIDFromString("{56FDF344-FD6D-11d0-958A-006097C9A090}", ctypes.byref(clsid))
            ole.CLSIDFromString("{EA1AFB91-9E28-4B86-90E9-9E9F8A5EEFAF}", ctypes.byref(iid))
            p = ctypes.c_void_p()
            if ole.CoCreateInstance(ctypes.byref(clsid), None, 1, ctypes.byref(iid), ctypes.byref(p)) != 0:
                return
            vt = ctypes.cast(p, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
            proto = ctypes.WINFUNCTYPE
            proto(ctypes.HRESULT, ctypes.c_void_p)(vt[3])(p)                          # HrInit
            self._valor = proto(ctypes.HRESULT, ctypes.c_void_p, wintypes.HWND, ctypes.c_ulonglong,
                                ctypes.c_ulonglong)(vt[9])                             # SetProgressValue
            self._estado = proto(ctypes.HRESULT, ctypes.c_void_p, wintypes.HWND, ctypes.c_int)(vt[10])
            self._tb = p
        except Exception:
            self._tb = None

    def _h(self):
        if self._hwnd is None:
            self._hwnd = _hwnd(self.root)
        return self._hwnd

    def poner(self, fraccion):
        if self._tb is None:
            return
        try:
            self._estado(self._tb, self._h(), self.NORMAL)
            self._valor(self._tb, self._h(), int(max(0, min(1, fraccion)) * 1000), 1000)
        except Exception:
            pass

    def error(self):
        if self._tb is not None:
            try:
                self._estado(self._tb, self._h(), self.ERROR)
                self._valor(self._tb, self._h(), 1000, 1000)
                self.root.after(2500, self.quitar)
            except Exception:
                pass

    def quitar(self):
        if self._tb is not None:
            try:
                self._estado(self._tb, self._h(), self.NINGUNO)
            except Exception:
                pass


# ====================================================================== avisos de Windows
def _ruta_icono():
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    r = os.path.join(base, "icono.ico")
    return r if os.path.exists(r) else None


def esta_al_frente(root):
    try:
        return root.state() != "iconic" and root.focus_displayof() is not None
    except Exception:
        return True


def avisar(root, titulo, texto, solo_si_no_se_ve=True):
    """Aviso de Windows (globo / notificación). Si el programa está al frente no hace falta."""
    if not ES_WIN or (solo_si_no_se_ve and esta_al_frente(root)):
        return
    try:
        import win32con
        import win32gui
        hwnd = _hwnd(root)
        icono = _ruta_icono()
        hicon = win32gui.LoadImage(0, icono, win32con.IMAGE_ICON, 0, 0,
                                   win32con.LR_LOADFROMFILE | win32con.LR_DEFAULTSIZE) if icono else \
            win32gui.LoadIcon(0, win32con.IDI_APPLICATION)
        msg = win32con.WM_USER + 27
        win32gui.Shell_NotifyIcon(win32gui.NIM_ADD, (hwnd, 27, win32gui.NIF_ICON | win32gui.NIF_MESSAGE |
                                                     win32gui.NIF_TIP, msg, hicon, "Lector PDF La Goma"))
        win32gui.Shell_NotifyIcon(win32gui.NIM_MODIFY, (hwnd, 27, win32gui.NIF_INFO, msg, hicon,
                                                        "Lector PDF La Goma", texto[:250], 8000, titulo[:60],
                                                        win32gui.NIIF_INFO | win32gui.NIIF_NOSOUND))

        def quitar():
            try:
                win32gui.Shell_NotifyIcon(win32gui.NIM_DELETE, (hwnd, 27))
            except Exception:
                pass
        root.after(12000, quitar)
    except Exception:
        pass


# ====================================================================== lista de saltos
TAREAS = [("imprimir", "Imprimir un archivo…"), ("credencial", "Credencial por los dos lados"),
          ("fotosdoc", "Fotos para documentos"), ("juntar", "Juntar PDF")]


def lista_saltos(exe, con_recientes=True):
    """Clic derecho en el ícono: «Tareas» siempre y «Recientes» (si no está en modo discreto).
    Corre en su propio hilo (COM)."""
    if not ES_WIN or not exe:
        return

    def hacer():
        try:
            import pythoncom
            from win32com.propsys import propsys, pscon
            from win32com.shell import shell, shellcon
            pythoncom.CoInitialize()
            dl = pythoncom.CoCreateInstance(shell.CLSID_DestinationList, None, pythoncom.CLSCTX_INPROC_SERVER,
                                            shell.IID_ICustomDestinationList)
            dl.SetAppID(APP_ID)
            dl.BeginList()
            if con_recientes:
                dl.AppendKnownCategory(shellcon.KDC_RECENT)
            col = pythoncom.CoCreateInstance(shell.CLSID_EnumerableObjectCollection, None,
                                             pythoncom.CLSCTX_INPROC_SERVER, shell.IID_IObjectCollection)
            for clave, titulo in TAREAS:
                link = pythoncom.CoCreateInstance(shell.CLSID_ShellLink, None, pythoncom.CLSCTX_INPROC_SERVER,
                                                  shell.IID_IShellLink)
                link.SetPath(exe)
                link.SetArguments(f"--tarea={clave}")
                link.SetIconLocation(exe, 0)
                link.SetDescription(titulo)
                ps = link.QueryInterface(propsys.IID_IPropertyStore)
                ps.SetValue(pscon.PKEY_Title, propsys.PROPVARIANTType(titulo))
                ps.Commit()
                col.AddObject(link)
            dl.AddUserTasks(col)
            dl.CommitList()
        except Exception:
            pass
    threading.Thread(target=hacer, daemon=True).start()


def borrar_recientes_windows():
    """Al borrar rastros: también la lista de recientes del ícono."""
    if not ES_WIN:
        return
    try:
        import pythoncom
        from win32com.shell import shell
        pythoncom.CoInitialize()
        dl = pythoncom.CoCreateInstance(shell.CLSID_ApplicationDestinations, None,
                                        pythoncom.CLSCTX_INPROC_SERVER, shell.IID_IApplicationDestinations)
        dl.SetAppID(APP_ID)
        dl.RemoveAllDestinations()
    except Exception:
        pass


def reciente(ruta):
    if not ES_WIN or not ruta:
        return
    try:
        from win32com.shell import shell, shellcon
        shell.SHAddToRecentDocs(shellcon.SHARD_PATHW, ruta)
    except Exception:
        pass

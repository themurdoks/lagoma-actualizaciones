"""
Actualizar solo: busca en Descargas (y Escritorio, Documentos) un «LectorPDF codigo vX.Y.zip» más nuevo
que esta versión. Si lo hay, lo ofrece; al aceptar:
  1. lo descomprime en una carpeta propia (LOCALAPPDATA\\LaGoma\\actualizaciones\\vX.Y),
  2. compila el .exe en segundo plano con 1_CREAR_EXE.bat (se puede seguir trabajando),
  3. al terminar pregunta si cerrar y abrir la nueva: el .exe nuevo se instala solo encima
     (la configuración, impresoras y estadísticas viven en ~/.lector_pdf_plus y no se tocan).
"""
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import zipfile

PATRON = re.compile(r"lectorpdf.*?v(\d+(?:\.\d+)+)(?:\s*\(\d+\))?\.zip$", re.I)
SIN_VENTANA = 0x08000000


def _num(v):
    return tuple(int(x) for x in re.findall(r"\d+", str(v)))


def carpetas_busqueda():
    casa = os.path.expanduser("~")
    res = []
    for n in ("Downloads", "Descargas", "Desktop", "Escritorio", "Documents", "Documentos"):
        p = os.path.join(casa, n)
        if os.path.isdir(p) and p not in res:
            res.append(p)
    if sys.platform.startswith("win"):                       # Descargas movida a otra unidad
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders") as k:
                p = winreg.QueryValueEx(k, "{374DE290-123F-4565-9164-39C4925E467B}")[0]
                if os.path.isdir(p) and p not in res:
                    res.insert(0, p)
        except OSError:
            pass
    return res


def buscar(version_actual, ignorar=()):
    """(ruta_zip, version) del zip más nuevo encontrado, o None."""
    mejor = None
    for carpeta in carpetas_busqueda():
        try:
            nombres = os.listdir(carpeta)
        except OSError:
            continue
        for n in nombres:
            m = PATRON.search(n)
            if not m:
                continue
            v = m.group(1)
            if _num(v) <= _num(version_actual) or v in ignorar:
                continue
            ruta = os.path.join(carpeta, n)
            try:
                if not zipfile.is_zipfile(ruta):
                    continue
                with zipfile.ZipFile(ruta) as z:
                    if not any(x.endswith("1_CREAR_EXE.bat") for x in z.namelist()):
                        continue
            except Exception:
                continue
            if mejor is None or _num(v) > _num(mejor[1]):
                mejor = (ruta, v)
    return mejor


def carpeta_trabajo(version):
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return os.path.join(base, "LaGoma", "actualizaciones", f"v{version}")


class Compilacion:
    """Descomprime y compila en segundo plano. estado: preparando | compilando | listo | error."""

    PASOS = [("pip install", "Bajando lo necesario…", 0.25), ("PyInstaller", "Armando el programa…", 0.45),
             ("Building EXE", "Casi listo…", 0.85), ("LISTO", "Listo", 1.0)]

    def __init__(self, ruta_zip, version):
        self.zip, self.version = ruta_zip, version
        self.estado, self.texto, self.avance = "preparando", "Descomprimiendo…", 0.05
        self.exe = None
        self.error = ""
        self.inicio = time.time()
        threading.Thread(target=self._correr, daemon=True).start()

    def _correr(self):
        try:
            destino = carpeta_trabajo(self.version)
            shutil.rmtree(destino, ignore_errors=True)
            os.makedirs(destino, exist_ok=True)
            with zipfile.ZipFile(self.zip) as z:
                for info in z.infolist():                           # sin rutas raras fuera de la carpeta
                    nombre = os.path.normpath(info.filename)
                    if nombre.startswith("..") or os.path.isabs(nombre):
                        continue
                    z.extract(info, destino)
            bats = [os.path.join(r, "1_CREAR_EXE.bat") for r, _d, f in os.walk(destino) if "1_CREAR_EXE.bat" in f]
            if not bats:
                raise RuntimeError("El zip no trae 1_CREAR_EXE.bat")
            carpeta = os.path.dirname(bats[0])
            registro = os.path.join(carpeta, "registro_compilacion.txt")
            self.estado, self.texto, self.avance = "compilando", "Preparando la compilación…", 0.1
            if not sys.platform.startswith("win"):
                raise RuntimeError("La actualización automática solo funciona en Windows.")
            env = dict(os.environ, NOPAUSE="1")
            with open(registro, "w", encoding="utf-8", errors="replace") as log:
                proc = subprocess.Popen(["cmd", "/c", "1_CREAR_EXE.bat"], cwd=carpeta, stdout=log,
                                        stderr=subprocess.STDOUT, env=env, creationflags=SIN_VENTANA)
                while proc.poll() is None:
                    time.sleep(1.0)
                    self._leer_avance(registro)
            exe = os.path.join(carpeta, "Lector PDF La Goma.exe")
            if proc.returncode != 0 or not os.path.exists(exe):
                raise RuntimeError("No se pudo compilar. Revisa tu internet y el archivo:\n" + registro)
            self.exe, self.estado, self.texto, self.avance = exe, "listo", "Listo para instalar", 1.0
        except Exception as ex:
            self.estado, self.error = "error", str(ex)

    def _leer_avance(self, registro):
        try:
            with open(registro, encoding="utf-8", errors="replace") as f:
                txt = f.read()
        except OSError:
            return
        for clave, texto, av in self.PASOS:
            if clave in txt:
                self.texto, self.avance = texto, max(self.avance, av)
        # mientras tanto, avanza un poquito solo (la compilación tarda 1-3 minutos)
        self.avance = min(0.95, max(self.avance, 0.1 + (time.time() - self.inicio) / 200))


def abrir_nueva(exe):
    """Abre el .exe nuevo: cierra esta versión sin preguntar y se instala encima."""
    import instalador
    instalador.lanzar([exe, "--actualizar"])


def hay_internet(timeout=4):
    """¿Se alcanza el servidor de donde se bajan las piezas para compilar?"""
    import socket
    for host in ("pypi.org", "files.pythonhosted.org"):
        try:
            socket.create_connection((host, 443), timeout=timeout).close()
            return True
        except OSError:
            continue
    return False


def novedades(ruta_zip, version_actual, maximo=6):
    """Puntos («•») de las secciones NOVEDADES del LEEME del zip que son más nuevas que esta versión.
    Devuelve (lista, cuantos_mas)."""
    try:
        with zipfile.ZipFile(ruta_zip) as z:
            nombre = next((n for n in z.namelist() if n.endswith("LEEME.txt")), None)
            if not nombre:
                return [], 0
            texto = z.read(nombre).decode("utf-8", errors="replace")
    except Exception:
        return [], 0
    puntos, dentro = [], False
    for linea in texto.splitlines():
        m = re.match(r"\s*NOVEDADES\s+(\d+(?:\.\d+)*)", linea)
        if m:
            dentro = _num(m.group(1)) > _num(version_actual)
            continue
        if not dentro:
            continue
        if linea.strip().startswith("•"):
            puntos.append(linea.strip().lstrip("•").strip())
        elif puntos and linea.startswith("    ") and linea.strip():
            puntos[-1] += " " + linea.strip()
        elif not linea.strip():
            continue
    puntos = [p if len(p) <= 115 else p[:112].rstrip() + "…" for p in puntos]
    return puntos[:maximo], max(0, len(puntos) - maximo)


def tamano_mb(ruta):
    total = 0
    if os.path.isfile(ruta):
        return os.path.getsize(ruta) / 1e6
    for r, _d, fs in os.walk(ruta):
        for f in fs:
            try:
                total += os.path.getsize(os.path.join(r, f))
            except OSError:
                pass
    return total / 1e6


def carpetas_viejas(version_actual):
    """Carpetas de compilaciones de versiones anteriores (la de esta versión se deja: puede estar en uso)."""
    base = os.path.dirname(carpeta_trabajo("0"))
    res = []
    try:
        for n in os.listdir(base):
            m = re.match(r"v(\d+(?:\.\d+)*)$", n)
            if m and _num(m.group(1)) < _num(version_actual):
                res.append(os.path.join(base, n))
    except OSError:
        pass
    return res

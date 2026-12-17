"""
Actualizar solo. Dos caminos:
  A) GitHub (desde la 9.0): pregunta a github.com/themurdoks/lagoma-actualizaciones si hay una versión
     publicada más nueva; si la hay, baja el .exe ya compilado (lo compila GitHub) y se instala encima.
  B) Descargas (respaldo, sin internet de por medio): busca (y Escritorio, Documentos) un «LectorPDF codigo vX.Y.zip» más nuevo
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
    return novedades_de_texto(texto, version_actual, maximo)


def novedades_de_texto(texto, version_actual, maximo=6):
    puntos, dentro = [], False
    for linea in texto.splitlines():
        m = re.match(r"\s*NOVEDADES\s+(\d+(?:\.\d+)*)", linea)
        if m:
            dentro = _num(m.group(1)) > _num(version_actual)
            continue
        if not dentro:
            continue
        if linea.strip().startswith(("•", "- ", "* ")):
            puntos.append(linea.strip().lstrip("•-* ").strip())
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


# ====================================================================== GitHub
REPO = "themurdoks/lagoma-actualizaciones"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
PAGINA = f"https://github.com/{REPO}/releases/latest"


def _pedir(url, timeout=8):
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": "LectorPDF-LaGoma",
                                               "Accept": "application/vnd.github+json"})
    return urllib.request.urlopen(req, timeout=timeout)


ASSET = "Lector-PDF-La-Goma.exe"
API_LISTA = f"https://api.github.com/repos/{REPO}/releases?per_page=30"


def buscar_github(version_actual, ignorar=()):
    """dict con version, url, bytes, sha256, notas — o None (sin internet, sin versión nueva…).
    El repositorio también publica otros programas (punto de venta, app del celular): solo cuentan las
    versiones con etiqueta vX.Y[.Z] que traen «Lector-PDF-La-Goma.exe». No se usa «la más reciente»
    del repositorio para no depender de cuál programa se publicó al último."""
    import json
    try:
        with _pedir(API_LISTA) as r:
            lista = json.load(r)
    except Exception:
        return None
    mejor = None
    for datos in lista if isinstance(lista, list) else []:
        if datos.get("draft") or datos.get("prerelease"):
            continue
        etiqueta = str(datos.get("tag_name", ""))
        if not re.fullmatch(r"[vV]\d+(?:\.\d+)+", etiqueta):
            continue
        exe = next((a for a in datos.get("assets", []) if a.get("name") == ASSET), None)
        if not exe:
            continue
        v = etiqueta[1:]
        if _num(v) <= _num(version_actual) or v in ignorar:
            continue
        if mejor is None or _num(v) > _num(mejor[0]):
            mejor = (v, datos, exe)
    if not mejor:
        return None
    v, datos, exe = mejor
    digest = str(exe.get("digest") or "")
    return {"version": v, "url": exe.get("browser_download_url"), "bytes": int(exe.get("size") or 0),
            "sha256": digest.split(":", 1)[1].lower() if digest.startswith("sha256:") else "",
            "notas": datos.get("body") or "", "pagina": datos.get("html_url") or PAGINA}


class Descarga:
    """Baja el .exe publicado en GitHub en segundo plano. estado: bajando | listo | error."""

    def __init__(self, info):
        self.info, self.version = info, info["version"]
        self.zip = None
        self.estado, self.texto, self.avance = "bajando", "Bajando…", 0.0
        self.exe, self.error = None, ""
        threading.Thread(target=self._correr, daemon=True).start()

    def _correr(self):
        import hashlib
        try:
            carpeta = carpeta_trabajo(self.version)
            os.makedirs(carpeta, exist_ok=True)
            destino = os.path.join(carpeta, "Lector PDF La Goma.exe")
            parcial = destino + ".parte"
            total = self.info.get("bytes") or 0
            h = hashlib.sha256()
            hecho = 0
            with _pedir(self.info["url"], timeout=30) as r, open(parcial, "wb") as f:
                while True:
                    bloque = r.read(256 * 1024)
                    if not bloque:
                        break
                    f.write(bloque)
                    h.update(bloque)
                    hecho += len(bloque)
                    if total:
                        self.avance = min(0.99, hecho / total)
                        self.texto = f"Bajando… {hecho / 1e6:.0f} de {total / 1e6:.0f} MB"
            if total and hecho != total:
                raise RuntimeError("La descarga quedó incompleta. Revisa tu internet y vuelve a intentar.")
            if self.info.get("sha256") and h.hexdigest() != self.info["sha256"]:
                raise RuntimeError("El archivo bajado no coincide con el publicado (se descartó por seguridad).")
            os.replace(parcial, destino)
            self.exe, self.estado, self.texto, self.avance = destino, "listo", "Listo para instalar", 1.0
        except Exception as ex:
            self.estado = "error"
            self.error = str(ex) if isinstance(ex, RuntimeError) else \
                "No se pudo bajar la versión nueva. Revisa tu conexión a internet y vuelve a intentar."

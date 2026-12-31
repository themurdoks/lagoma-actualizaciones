"""
Actualizar solo: pregunta a github.com/themurdoks/lagoma-actualizaciones si hay una versión publicada más
nueva; si la hay, baja el .exe ya compilado (lo compila GitHub), comprueba su huella SHA-256 y se instala
encima. (Hasta la 9.1 también se buscaban zips de código en Descargas; se quitó: cualquier zip con ese
nombre se habría compilado y ejecutado.)

"""
import os
import re
import threading


def _num(v):
    return tuple(int(x) for x in re.findall(r"\d+", str(v)))


def carpeta_trabajo(version):
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return os.path.join(base, "LaGoma", "actualizaciones", f"v{version}")


def abrir_nueva(exe):
    """Abre el .exe nuevo: cierra esta versión sin preguntar y se instala encima."""
    import instalador
    instalador.lanzar([exe, "--actualizar"])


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
    cab = {"User-Agent": "LectorPDF-LaGoma"}
    if "api.github.com" in url:                 # el .exe se pide como archivo, no como JSON de la API
        cab["Accept"] = "application/vnd.github+json"
    req = urllib.request.Request(url, headers=cab)
    return urllib.request.urlopen(req, timeout=timeout)


def _mover(origen, destino):
    """Deja el .exe bajado en su lugar. El antivirus suele revisar el archivo recién escrito y lo tiene
    abierto unos segundos (Windows responde «acceso denegado» o «en uso»): se reintenta, y si el nombre
    sigue ocupado (p. ej. por un intento anterior) se usa otro."""
    import time
    base, ext = os.path.splitext(destino)
    nombres = [destino] + [f"{base} ({k}){ext}" for k in range(2, 6)]
    ultimo = None
    for intento in range(12):
        for nombre in nombres:
            try:
                if os.path.exists(nombre):
                    os.remove(nombre)
                os.replace(origen, nombre)
                return nombre
            except OSError as ex:
                ultimo = ex
        time.sleep(0.7)
    raise ultimo


ASSET = "Lector-PDF-La-Goma.exe"
ASSET_ZIP = "Lector-PDF-La-Goma.zip"   # 10.7.2: la carpeta del programa, sin .exe escondido dentro
API_LISTA = f"https://api.github.com/repos/{REPO}/releases?per_page=30"


def buscar_github(version_actual, ignorar=(), avisar_fallo=False):
    """dict con version, url, bytes, sha256, notas — o None (sin internet, sin versión nueva…).
    El repositorio también publica otros programas (punto de venta, app del celular): solo cuentan las
    versiones con etiqueta vX.Y[.Z] que traen «Lector-PDF-La-Goma.exe». No se usa «la más reciente»
    del repositorio para no depender de cuál programa se publicó al último."""
    import json
    try:
        with _pedir(API_LISTA) as r:
            lista = json.load(r)
    except Exception:
        if avisar_fallo:                  # 11.9: «no se pudo revisar» no es lo mismo que «tienes la más nueva»
            raise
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
    zip_ = next((a for a in datos.get("assets", []) if a.get("name") == ASSET_ZIP), None)
    if zip_:                                       # 10.7.2+: se prefiere el .zip (lo marcan menos los antivirus)
        exe = zip_
    digest = str(exe.get("digest") or "")
    return {"version": v, "url": exe.get("browser_download_url"), "bytes": int(exe.get("size") or 0),
            "sha256": digest.split(":", 1)[1].lower() if digest.startswith("sha256:") else "",
            "notas": datos.get("body") or "", "pagina": datos.get("html_url") or PAGINA,
            "zip": exe.get("name") == ASSET_ZIP}


def _extraer(zip_ruta, carpeta):
    """10.7.2: saca el programa del .zip (revisando que ningún archivo se salga de la carpeta) y devuelve el .exe."""
    import shutil
    import zipfile
    parcial = carpeta + ".parte"
    shutil.rmtree(parcial, ignore_errors=True)
    base = os.path.abspath(parcial)
    with zipfile.ZipFile(zip_ruta) as z:
        for n in z.namelist():
            destino = os.path.abspath(os.path.join(base, n))
            if not (destino == base or destino.startswith(base + os.sep)):
                raise RuntimeError("El archivo bajado no tiene la forma esperada (se descartó por seguridad).")
        z.extractall(base)
    exe = None
    for raiz, _d, archivos in os.walk(base):
        if "Lector PDF La Goma.exe" in archivos and os.path.isdir(os.path.join(raiz, "_internal")):
            exe = os.path.join(raiz, "Lector PDF La Goma.exe")
            break
    if not exe:
        raise RuntimeError("El archivo bajado no trae el programa (se descartó).")
    shutil.rmtree(carpeta, ignore_errors=True)
    os.replace(base, carpeta)
    try:
        os.remove(zip_ruta)
    except OSError:
        pass
    return os.path.join(carpeta, os.path.relpath(exe, base))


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
            es_zip = bool(self.info.get("zip"))
            destino = os.path.join(carpeta, ASSET_ZIP if es_zip else "Lector PDF La Goma.exe")
            parcial = destino + ".parte"
            total = self.info.get("bytes") or 0
            h = hashlib.sha256()
            hecho = 0
            with _pedir(self.info["url"], timeout=60) as r, open(parcial, "wb") as f:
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
            self.avance, self.texto = 1.0, "Revisando el archivo…"
            destino = _mover(parcial, destino)
            if es_zip:
                self.texto = "Preparando…"
                destino = _extraer(destino, os.path.join(carpeta, "programa"))
            self.exe, self.estado, self.texto, self.avance = destino, "listo", "Listo para instalar", 1.0
        except Exception as ex:
            self.estado = "error"
            if isinstance(ex, RuntimeError):
                self.error = str(ex)
            elif isinstance(ex, PermissionError) or getattr(ex, "winerror", None) in (5, 32):
                self.error = ("Se bajó, pero Windows no dejó guardarlo (lo tiene abierto el antivirus). "
                              f"Espera unos segundos y dale «Reintentar», o bájala desde la página. ({ex})")
            else:
                self.error = ("No se pudo bajar la versión nueva. Revisa tu conexión a internet y vuelve a "
                              f"intentar, o bájala desde la página. ({type(ex).__name__}: {ex})")

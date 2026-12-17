"""
Seguridad del Lector PDF La Goma:
  · correr_word(): abre Word por automatización con las MACROS DESACTIVADAS y sin escribir scripts
    en la carpeta temporal (el script va directo a PowerShell, codificado).
  · proteger()/desproteger(): cifra datos con la cuenta de Windows del usuario (DPAPI). Solo esa
    sesión de Windows puede leerlos — se usa para la firma guardada.
  · clave_local(): clave secreta para que solo el mismo programa pueda pedirle a la ventana abierta
    que abra archivos.
"""
import base64
import os
import secrets
import subprocess
import sys

CARPETA = os.path.join(os.path.expanduser("~"), ".lector_pdf_plus")
SIN_VENTANA = 0x08000000 if sys.platform.startswith("win") else 0

# Word.AutomationSecurity: 3 = msoAutomationSecurityForceDisable (ninguna macro se ejecuta).
# Por omisión, Word abierto por automatización EJECUTA las macros sin preguntar.
_WORD_INICIO = (
    "$ErrorActionPreference = 'Stop'\n"
    "$w = New-Object -ComObject Word.Application\n"
    "$w.Visible = $false; $w.DisplayAlerts = 0\n"
    "$w.AutomationSecurity = 3\n"
    "try {\n"
    "  $d = $w.Documents.Open($env:LAGOMA_ENTRADA, $false, $true, $false)\n")
_WORD_FIN = (
    "  $d.Close(0)\n"
    "} finally { $w.Quit() }\n")


def script_word(accion):
    """accion: la línea que guarda, usando $d y $env:LAGOMA_SALIDA."""
    return _WORD_INICIO + "  " + accion + "\n" + _WORD_FIN


def correr_word(accion, entrada, salida, timeout=300):
    """Ejecuta el script de Word sin archivo .ps1 (nada que otro programa pueda alterar en la carpeta
    temporal). Las rutas viajan como variables de entorno, así un nombre raro no se interpreta."""
    script = script_word(accion)
    codificado = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    entorno = dict(os.environ)
    entorno["LAGOMA_ENTRADA"] = os.path.abspath(entrada)
    entorno["LAGOMA_SALIDA"] = os.path.abspath(salida)
    return subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", codificado],
                          capture_output=True, text=True, timeout=timeout, creationflags=SIN_VENTANA,
                          env=entorno)


# ------------------------------------------------------------------ DPAPI (Windows)
def _dpapi(datos, cifrar):
    import ctypes
    from ctypes import wintypes

    class BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    buf = ctypes.create_string_buffer(datos, len(datos))
    ent = BLOB(len(datos), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    sal = BLOB()
    entropia = b"LectorPDFLaGoma-firma"
    ebuf = ctypes.create_string_buffer(entropia, len(entropia))
    ext = BLOB(len(entropia), ctypes.cast(ebuf, ctypes.POINTER(ctypes.c_char)))
    crypt = ctypes.windll.crypt32
    fn = crypt.CryptProtectData if cifrar else crypt.CryptUnprotectData
    ok = fn(ctypes.byref(ent), None, ctypes.byref(ext), None, None, 0x1, ctypes.byref(sal))  # 0x1: sin ventanas
    if not ok:
        raise OSError("Windows no pudo " + ("proteger" if cifrar else "leer") + " el archivo.")
    try:
        return ctypes.string_at(sal.pbData, sal.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(sal.pbData)


_MAGIA = b"LGOMA1"


def proteger(datos):
    if sys.platform.startswith("win"):
        return _MAGIA + _dpapi(datos, True)
    return datos                                   # (fuera de Windows no hay DPAPI: queda igual)


def desproteger(datos):
    if datos.startswith(_MAGIA):
        return _dpapi(datos[len(_MAGIA):], False)
    return datos


def guardar_protegido(ruta, datos):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    tmp = ruta + ".tmp"
    with open(tmp, "wb") as f:
        f.write(proteger(datos))
    os.replace(tmp, ruta)


def leer_protegido(ruta):
    with open(ruta, "rb") as f:
        return desproteger(f.read())


# ------------------------------------------------------------------ clave de la «ventana única»
RUTA_CLAVE = os.path.join(CARPETA, "instancia.clave")


def clave_local(crear=False):
    """Clave secreta (en la carpeta del usuario) que el programa abierto pide en cada mensaje."""
    try:
        with open(RUTA_CLAVE, encoding="ascii") as f:
            c = f.read().strip()
        if len(c) >= 32:
            return c
    except OSError:
        pass
    if not crear:
        return ""
    c = secrets.token_hex(24)
    try:
        os.makedirs(CARPETA, exist_ok=True)
        with open(RUTA_CLAVE, "w", encoding="ascii") as f:
            f.write(c)
    except OSError:
        pass
    return c


# ------------------------------------------------------------------ rastros de documentos de clientes
OPCIONES_RASTROS = [(1, "1 día"), (7, "7 días"), (30, "30 días"), (0, "Nunca borrar")]


def limpiar_rastros(dias=7, todo=False):
    """Borra lo que el programa guarda de los documentos de clientes:
       · miniaturas de la página de inicio (imágenes de la primera hoja),
       · archivos en la lista de recientes,
       · nombres de archivo en el historial de impresiones (las cuentas de hojas se conservan).
    todo=True: todo ya; si no, lo de más de «dias» días (0 = nunca). Devuelve cuántas cosas se quitaron."""
    import json
    import time
    if not todo and not dias:
        return 0
    limite = time.time() + 1 if todo else time.time() - dias * 86400
    quitados = 0
    carpeta = os.path.join(CARPETA, "miniaturas")
    if os.path.isdir(carpeta):
        for n in os.listdir(carpeta):
            p = os.path.join(carpeta, n)
            try:
                if os.path.getmtime(p) < limite:
                    os.remove(p)
                    quitados += 1
            except OSError:
                pass
    rec_ruta = os.path.join(CARPETA, "recientes.json")
    try:
        with open(rec_ruta, encoding="utf-8") as f:
            rec = json.load(f)
        quedan = [r for r in rec if r.get("t", 0) >= limite]
        if len(quedan) != len(rec):
            quitados += len(rec) - len(quedan)
            with open(rec_ruta, "w", encoding="utf-8") as f:
                json.dump(quedan, f, ensure_ascii=False, indent=1)
    except (OSError, ValueError):
        pass
    try:
        import estadisticas
        quitados += estadisticas.anonimizar_historial(None if todo else time.strftime(
            "%Y-%m-%d", time.localtime(limite)))
    except Exception:
        pass
    return quitados

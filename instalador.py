"""
Instalación en Windows desde el propio .exe (sin programas extra):
copia el programa a la carpeta de programas del usuario, crea accesos directos,
lo registra en «Abrir con» / «Aplicaciones predeterminadas» y en «Agregar o quitar programas».
No pide permisos de administrador (todo es por usuario).
"""
import os
import shutil
import subprocess
import sys

VERSION = "11.6.1"
BETA = False
NOMBRE = "Lector PDF La Goma"
EXE = f"{NOMBRE}.exe"
APP_ID = "LectorPDFLaGoma"
PROGID = "LaGoma.PDF"
CARPETA = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "Programs", APP_ID)
DESTINO = os.path.join(CARPETA, EXE)
CLAVE_DESINST = rf"Software\Microsoft\Windows\CurrentVersion\Uninstall\{APP_ID}"
CLAVE_CAP = r"Software\LaGoma\LectorPDF\Capabilities"
SIN_VENTANA = 0x08000000


def es_windows():
    return sys.platform.startswith("win")


def es_exe():
    return bool(getattr(sys, "frozen", False))


def esta_instalado():
    return es_windows() and os.path.exists(DESTINO)


def version_instalada():
    """Versión registrada de la copia instalada (o None)."""
    if not esta_instalado():
        return None
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CLAVE_DESINST) as k:
            return str(winreg.QueryValueEx(k, "DisplayVersion")[0])
    except OSError:
        return "anterior"


def cerrar_otras_ventanas(forzar=True):
    """Cierra otras ventanas abiertas del programa (otra versión). 10.7.2: primero les pide que se cierren
    solas; solo si no responden (versiones anteriores a la 10.7.2) y forzar=True, las cierra a la fuerza."""
    if not es_windows():
        return False
    import time
    try:
        import instancia
        if instancia.pedir_salir():
            return True
    except Exception:
        pass
    if not forzar:
        return False
    yo, padre = os.getpid(), os.getppid()
    r = subprocess.run(["taskkill", "/F", "/T", "/FI", f"IMAGENAME eq {EXE}",
                        "/FI", f"PID ne {yo}", "/FI", f"PID ne {padre}"],
                       capture_output=True, text=True, creationflags=SIN_VENTANA)
    time.sleep(1.2)
    return r.returncode == 0


def corriendo_instalado():
    return es_exe() and os.path.normcase(os.path.abspath(sys.executable)) == os.path.normcase(DESTINO)


def _ps(script):
    subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, creationflags=SIN_VENTANA)


def _escritorio():
    try:
        from win32com.shell import shell, shellcon
        return shell.SHGetFolderPath(0, shellcon.CSIDL_DESKTOPDIRECTORY, None, 0)
    except Exception:
        return os.path.join(os.path.expanduser("~"), "Desktop")


def _acceso_directo(ruta, descripcion=""):
    """10.7.2: el acceso directo se crea con la API de Windows (antes con PowerShell)."""
    import pythoncom
    import win32com.client
    pythoncom.CoInitialize()
    try:
        s = win32com.client.Dispatch("WScript.Shell").CreateShortcut(ruta)
        s.TargetPath, s.IconLocation, s.WorkingDirectory = DESTINO, DESTINO + ",0", CARPETA
        if descripcion:
            s.Description = descripcion
        s.Save()
    finally:
        pythoncom.CoUninitialize()


def _q(t):
    return "'" + t.replace("'", "''") + "'"


def _accesos(escritorio=True):
    inicio = os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs", f"{NOMBRE}.lnk")
    try:
        _acceso_directo(inicio, "Lector y editor de PDF de Papelería La Goma")
        if escritorio:
            _acceso_directo(os.path.join(_escritorio(), NOMBRE + ".lnk"))
        return
    except Exception:
        pass                                      # respaldo: como antes
    partes = [
        "$W = New-Object -ComObject WScript.Shell",
        f"$s = $W.CreateShortcut({_q(inicio)}); $s.TargetPath = {_q(DESTINO)}; $s.IconLocation = {_q(DESTINO + ',0')};"
        f" $s.WorkingDirectory = {_q(CARPETA)}; $s.Description = 'Lector y editor de PDF de Papelería La Goma'; $s.Save()",
    ]
    if escritorio:
        partes.append(
            "$d = [Environment]::GetFolderPath('Desktop');"
            f" $s = $W.CreateShortcut((Join-Path $d {_q(NOMBRE + '.lnk')})); $s.TargetPath = {_q(DESTINO)};"
            f" $s.IconLocation = {_q(DESTINO + ',0')}; $s.WorkingDirectory = {_q(CARPETA)}; $s.Save()")
    _ps("; ".join(partes))


def _registro():
    import winreg as R
    cmd = f'"{DESTINO}" "%1"'
    ico = f'"{DESTINO}",0'

    def poner(ruta, valores):
        with R.CreateKey(R.HKEY_CURRENT_USER, ruta) as k:
            for nombre, valor in valores.items():
                tipo = R.REG_DWORD if isinstance(valor, int) else R.REG_SZ
                R.SetValueEx(k, nombre, 0, tipo, valor)

    if not BETA:                   # (una beta no se registra para los PDF: no le quitaría nada a la estable)
        _registro_pdf(poner, cmd, ico)
    # «Agregar o quitar programas»
    _registro_desinstalar(poner)


def _registro_pdf(poner, cmd, ico):
    # tipo de archivo propio y «Abrir con»
    poner(rf"Software\Classes\{PROGID}", {"": "Documento PDF", "FriendlyTypeName": "Documento PDF"})
    poner(rf"Software\Classes\{PROGID}\DefaultIcon", {"": ico})
    poner(rf"Software\Classes\{PROGID}\shell\open\command", {"": cmd})
    poner(r"Software\Classes\.pdf\OpenWithProgids", {PROGID: ""})
    poner(rf"Software\Classes\Applications\{EXE}", {"FriendlyAppName": NOMBRE})
    poner(rf"Software\Classes\Applications\{EXE}\shell\open\command", {"": cmd})
    poner(rf"Software\Classes\Applications\{EXE}\SupportedTypes", {".pdf": ""})
    # aparecer en Configuración › Aplicaciones predeterminadas
    poner(CLAVE_CAP, {"ApplicationName": NOMBRE,
                      "ApplicationDescription": "Lector y editor de PDF de Papelería La Goma"})
    poner(CLAVE_CAP + r"\FileAssociations", {".pdf": PROGID})
    poner(r"Software\RegisteredApplications", {NOMBRE: CLAVE_CAP})


def _registro_desinstalar(poner):
    tam_kb = 0
    for raiz, _, archivos in os.walk(CARPETA):
        for a in archivos:
            try:
                tam_kb += os.path.getsize(os.path.join(raiz, a)) // 1024
            except OSError:
                pass
    poner(CLAVE_DESINST, {
        "DisplayName": NOMBRE, "DisplayVersion": VERSION, "Publisher": "Papelería La Goma",
        "DisplayIcon": DESTINO, "InstallLocation": CARPETA,
        "UninstallString": f'"{DESTINO}" --desinstalar', "QuietUninstallString": f'"{DESTINO}" --desinstalar',
        "NoModify": 1, "NoRepair": 1, "EstimatedSize": tam_kb,
    })
    try:
        import ctypes
        ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)   # refresca íconos y asociaciones
    except Exception:
        pass


def _lanzador_incluido():
    base = getattr(sys, "_MEIPASS", "")
    ruta = os.path.join(base, "lanzador_instalado.bin")
    if base and os.path.exists(ruta):
        return ruta
    # 10.7.2: versión en carpeta (la que viene en el .zip): el propio .exe es el lanzador y _internal está al lado
    if base and es_exe() and os.path.normcase(os.path.dirname(os.path.abspath(base))) == \
            os.path.normcase(os.path.dirname(os.path.abspath(sys.executable))):
        return sys.executable
    return None


def _copiar_en_carpeta(lanzador):
    """Instala la versión «en carpeta»: el lanzador + los archivos que el .exe portátil ya trae
    descomprimidos. Así el programa instalado abre en 1-2 s en vez de descomprimirse cada vez."""
    origen = sys._MEIPASS
    interna = os.path.join(CARPETA, "_internal")
    nueva = interna + ".nueva"
    shutil.rmtree(nueva, ignore_errors=True)
    shutil.copytree(origen, nueva, ignore=lambda d, nombres: ["lanzador_instalado.bin"]
                    if os.path.samefile(d, origen) else [])
    # 10.6.2: la versión vieja puede tardar unos segundos en soltar sus archivos al cerrarse (la ventana,
    # WebView2, el modo «quedarse lista»…). Se reintenta hasta ~15 s, cerrando a la fuerza lo que siga abierto.
    import time
    vieja = interna + ".vieja"
    for intento in range(10):
        try:
            if os.path.exists(nueva):                     # la carpeta nueva aún no entra
                if os.path.exists(interna):
                    shutil.rmtree(vieja, ignore_errors=True)
                    os.replace(interna, vieja)            # falla si el programa instalado sigue abierto
                os.replace(nueva, interna)
            shutil.copy2(lanzador, DESTINO)               # falla si el lanzador viejo sigue abierto
            shutil.rmtree(vieja, ignore_errors=True)
            return
        except OSError as ex:                             # PermissionError / «el archivo está en uso»
            if isinstance(ex, FileNotFoundError) or intento == 9:
                if os.path.exists(nueva) and not os.path.exists(interna) and os.path.exists(vieja):
                    try:
                        os.replace(vieja, interna)        # dejar la versión anterior funcionando
                    except OSError:
                        pass
                shutil.rmtree(nueva, ignore_errors=True)
                raise
            if intento in (0, 3, 6):
                cerrar_otras_ventanas(forzar=intento > 0)
            time.sleep(1.5)


def instalar(escritorio=True):
    """Instala (o actualiza) el programa en la carpeta de programas del usuario y lo registra.
    Devuelve la ruta instalada."""
    if not (es_windows() and es_exe()):
        raise RuntimeError("La instalación solo funciona desde el archivo .exe en Windows.")
    os.makedirs(CARPETA, exist_ok=True)
    if not corriendo_instalado():
        try:
            lanzador = _lanzador_incluido()
            if lanzador:
                _copiar_en_carpeta(lanzador)
            else:
                shutil.copy2(sys.executable, DESTINO)
        except OSError:
            raise RuntimeError(f"Cierra todas las ventanas de {NOMBRE} y vuelve a intentarlo.")
    _registro()
    _accesos(escritorio)
    return DESTINO


def desinstalar():
    import winreg as R

    def borrar_arbol(ruta):
        try:
            with R.OpenKey(R.HKEY_CURRENT_USER, ruta, 0, R.KEY_ALL_ACCESS) as k:
                while True:
                    try:
                        sub = R.EnumKey(k, 0)
                    except OSError:
                        break
                    borrar_arbol(ruta + "\\" + sub)
            R.DeleteKey(R.HKEY_CURRENT_USER, ruta)
        except OSError:
            pass

    for ruta in (rf"Software\Classes\{PROGID}", rf"Software\Classes\Applications\{EXE}",
                 r"Software\LaGoma\LectorPDF", CLAVE_DESINST):
        borrar_arbol(ruta)
    for ruta, valor in ((r"Software\Classes\.pdf\OpenWithProgids", PROGID), (r"Software\RegisteredApplications", NOMBRE),
                        (r"Software\Microsoft\Windows\CurrentVersion\Run", APP_ID)):
        try:
            with R.OpenKey(R.HKEY_CURRENT_USER, ruta, 0, R.KEY_SET_VALUE) as k:
                R.DeleteValue(k, valor)
        except OSError:
            pass
    for acceso in (os.path.join(_escritorio(), NOMBRE + ".lnk"),
                   os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs", NOMBRE + ".lnk")):
        try:
            os.remove(acceso)
        except OSError:
            pass
    # la carpeta se borra unos segundos después de cerrar el programa
    subprocess.Popen(f'cmd /c timeout /t 3 /nobreak >nul & rmdir /s /q "{CARPETA}"', cwd=os.environ.get("TEMP"),
                     creationflags=SIN_VENTANA | 0x00000008, close_fds=True)


def abrir_predeterminadas():
    try:
        os.startfile("ms-settings:defaultapps")
    except Exception:
        pass


def entorno_independiente():
    """Variables de entorno para abrir OTRA ventana del programa como proceso independiente.
    Sin esto, el .exe nuevo reutiliza la carpeta temporal (_MEI…) del que lo abrió y, al cerrarse este,
    Windows muestra «Failed to remove temporary directory»."""
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith(("_PYI", "_MEIPASS"))}
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    env.pop("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS", None)    # 11.0.8: cada ventana arma sus propias opciones de Edge
    return env


def lanzar(args):
    """Abre una ventana nueva e independiente del programa."""
    carpeta = os.path.dirname(args[0]) or None
    subprocess.Popen(list(args), close_fds=True, env=entorno_independiente(), cwd=carpeta)


def lanzar_instalado(args):
    lanzar([DESTINO] + list(args))


# ---------------------------------------------------------------- dejar listo al prender Windows
_CLAVE_RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"


def exe_para_inicio():
    """El .exe que debe arrancar con Windows: el instalado (o este mismo si no está instalado)."""
    instalado = os.path.join(CARPETA, EXE)
    if os.path.exists(instalado):
        return instalado
    return sys.executable if es_exe() else None


def inicio_con_windows(activar):
    """Agrega o quita el programa de los que arrancan al prender Windows (solo para este usuario,
    no pide permiso de administrador). Devuelve True si quedó como se pidió."""
    if not es_windows():
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _CLAVE_RUN, 0, winreg.KEY_SET_VALUE) as k:
            if activar:
                exe = exe_para_inicio()
                if not exe:
                    return False
                winreg.SetValueEx(k, APP_ID, 0, winreg.REG_SZ, f'"{exe}" --segundo-plano')
            else:
                try:
                    winreg.DeleteValue(k, APP_ID)
                except FileNotFoundError:
                    pass
        return True
    except Exception:
        return False

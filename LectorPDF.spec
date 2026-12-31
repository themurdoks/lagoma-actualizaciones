# -*- mode: python ; coding: utf-8 -*-
# Receta de compilación de «Lector PDF La Goma.exe» (ventana con pywebview; desde la 11.0 sin modo clásico Tk).
# Deja fuera todo lo que el programa no usa para que el .exe pese poco y abra rápido.
import os
import sys
from PyInstaller.utils.hooks import collect_all, collect_submodules

datas = [("icono.ico", "."), ("fuentes", "fuentes"), ("tessdata", "tessdata"), ("marca", "marca"), ("web", "web")]
binaries = []
hidden = ["win32com.client", "win32com.shell.shellcon", "win32print", "win32clipboard", "win32gui", "pywintypes", "papeleria", "convertir", "pdf_a_word", "estadisticas", "tareas", "render_paralelo", "seguridad", "formularios", "fotos_documentos", "credencial", "limpieza", "actualizar", "temporada", "windows11", "win32com.propsys", "win32com.shell", "pythoncom", "arranque", "instancia", "ventana_impresora", "webview", "webview.dom", "clr"]

for paquete in ("webview", "pythonnet", "clr_loader", "bottle", "proxy_tools"):
    try:
        d, b, h = collect_all(paquete)
        datas += d; binaries += b; hidden += h
    except Exception:
        pass
try:
    hidden += collect_submodules("pillow_heif")
except Exception:
    pass

EXCLUIR = [
    "numpy", "cv2", "scipy", "pandas", "matplotlib", "onnxruntime", "IPython", "jupyter",
    "pymupdf.layout", "pymupdf4llm", "fitz_new", "unittest", "pydoc_data", "test", "tkinter.test",
    "lib2to3", "win32ui", "pythonwin", "xmlrpc", "email.test",
    # (setuptools/distutils NO se excluyen: los pide cffi, que usa pywebview; excluirlos rompe la compilación)
    # partes de Python que el programa nunca usa (menos peso, abre más rápido)
    "pydoc", "doctest", "pdb", "ftplib", "turtle", "turtledemo", "tkinter.tix", "curses", "idlelib",
    "ensurepip", "venv", "sqlite3", "pyexpat.tests",      # (asyncio, http.server y wsgiref los usa pywebview)
    "PIL.ImageQt", "PyQt5", "PyQt6", "PySide2", "PySide6", "IPython", "matplotlib",
    # 11.0: sin modo clásico ya no se usan las ventanas Tk (menos peso: se va Tcl/Tk)
    "tkinter", "_tkinter", "tkinterdnd2", "PIL.ImageTk", "PIL._tkinter_finder",
]

a = Analysis(
    ["app_web.py"],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hidden,
    excludes=EXCLUIR,
    noarchive=False,
    optimize=1,
)


def _sobra(ruta):
    r = ruta.replace("\\", "/").lower()
    return ("pymupdf/layout/" in r or "pymupdf/mupdf-devel" in r or "/tests/" in r
            or "opencv" in r
            # pywebview: solo Windows con Edge (sin GTK, Qt, Cocoa ni Android)
            or "webview/platforms/android" in r or "webview/lib/runtimes/linux" in r
            or "webview/lib/runtimes/osx" in r or r.startswith("cv2/") or r.startswith("numpy")
            # arrastrar y soltar: solo hace falta la versión de Windows de 64 bits
            or ("tkinterdnd2/tkdnd/" in r and "/win-x64" not in r)
            # Tcl/Tk: zonas horarias, traducciones del reloj y demos que nunca se usan (~2 MB)
            or "_tcl_data/tzdata/" in r or "_tcl_data/msgs/" in r or "_tk_data/demos/" in r
            or "_tk_data/images/" in r or "_tk_data/msgs/" in r
            or "tcl/tzdata/" in r or "tk/demos/" in r)


a.datas = [x for x in a.datas if not _sobra(x[0])]
a.binaries = [x for x in a.binaries if not _sobra(x[0])]

pyz = PYZ(a.pure)

# 10.7.2: datos de autor y versión dentro del .exe (Propiedades › Detalles). Los antivirus desconfían
# menos de un programa que dice quién lo hizo y qué es.
import re as _re
_v = _re.search(r'VERSION = "([^"]+)"', open("instalador.py", encoding="utf-8").read()).group(1)
_n = tuple((list(map(int, _v.split("."))) + [0, 0, 0, 0])[:4])
from PyInstaller.utils.win32.versioninfo import (VSVersionInfo, FixedFileInfo, StringFileInfo, StringTable,
                                                  StringStruct, VarFileInfo, VarStruct)
datos_version = VSVersionInfo(
    ffi=FixedFileInfo(filevers=_n, prodvers=_n, mask=0x3F, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
    kids=[StringFileInfo([StringTable("080A04B0", [
        StringStruct("CompanyName", "Papelería La Goma"),
        StringStruct("FileDescription", "Lector PDF La Goma"),
        StringStruct("FileVersion", _v),
        StringStruct("InternalName", "LectorPDFLaGoma"),
        StringStruct("LegalCopyright", "© Papelería La Goma"),
        StringStruct("OriginalFilename", "Lector PDF La Goma.exe"),
        StringStruct("ProductName", "Lector PDF La Goma"),
        StringStruct("ProductVersion", _v)])]),
        VarFileInfo([VarStruct("Translation", [0x080A, 1200])])])

# 1) Versión «en carpeta» (la que se instala): abre mucho más rápido porque no tiene que
#    descomprimirse cada vez que se abre. Solo se compila el lanzador; sus archivos son los mismos
#    que lleva dentro el .exe portátil, y el instalador los copia de ahí.
lanzador = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="lanzador_instalado",
    icon="icono.ico",
    version=datos_version,
    console=False,
    debug=False,
    strip=False,
    upx=False,
)
ruta_lanzador = os.path.join(workpath, "lanzador_instalado" + (".exe" if sys.platform.startswith("win") else ""))

# 2) Versión portátil de un solo archivo (para copiar a otra PC y para instalar/actualizar).
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas + [("lanzador_instalado.bin", ruta_lanzador, "DATA")],
    [],
    name="Lector PDF La Goma",
    icon="icono.ico",
    version=datos_version,
    console=False,
    debug=False,
    strip=False,
    upx=False,
    runtime_tmpdir=None,
)

# 3) 10.7.2: la misma carpeta que se instala, para el .zip de la actualización (sin un .exe escondido dentro
#    de otro: eso es lo que más hace que los antivirus lo confundan con un virus).
carpeta = COLLECT(
    lanzador,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="carpeta_programa",
)

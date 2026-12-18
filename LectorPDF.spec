# -*- mode: python ; coding: utf-8 -*-
# Receta de compilación de «Lector PDF La Goma.exe».
# Deja fuera todo lo que el programa no usa para que el .exe pese poco y abra rápido.
import os
import sys
from PyInstaller.utils.hooks import collect_all, collect_submodules

datas = [("icono.ico", "."), ("fuentes", "fuentes"), ("tessdata", "tessdata"), ("marca", "marca")]
binaries = []
hidden = ["win32print", "win32gui", "pywintypes", "papeleria", "convertir", "pdf_a_word", "ventana_config", "estadisticas", "asistente", "tareas", "render_paralelo", "prueba_velocidad", "buscador", "menu_goma", "seguridad", "formularios", "fotos_documentos", "credencial", "limpieza", "actualizar", "temporada", "windows11", "win32com.propsys", "win32com.shell", "pythoncom"]

d, b, h = collect_all("tkinterdnd2")
datas += d; binaries += b; hidden += h
try:
    hidden += collect_submodules("pillow_heif")
except Exception:
    pass

EXCLUIR = [
    "numpy", "cv2", "scipy", "pandas", "matplotlib", "onnxruntime", "IPython", "jupyter",
    "pymupdf.layout", "pymupdf4llm", "fitz_new", "unittest", "pydoc_data", "test", "tkinter.test",
    "lib2to3", "win32ui", "pythonwin", "setuptools", "pkg_resources", "distutils", "xmlrpc", "email.test",
    # partes de Python que el programa nunca usa (menos peso, abre más rápido)
    "pydoc", "doctest", "pdb", "ftplib", "turtle", "turtledemo", "tkinter.tix", "curses", "idlelib",
    "ensurepip", "venv", "sqlite3", "asyncio", "http.server", "wsgiref", "pyexpat.tests",
    "PIL.ImageQt", "PyQt5", "PyQt6", "PySide2", "PySide6", "IPython", "matplotlib",
]

a = Analysis(
    ["lector_pdf.py"],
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
            or "opencv" in r or r.startswith("cv2/") or r.startswith("numpy")
            # arrastrar y soltar: solo hace falta la versión de Windows de 64 bits
            or ("tkinterdnd2/tkdnd/" in r and "/win-x64" not in r)
            # Tcl/Tk: zonas horarias, traducciones del reloj y demos que nunca se usan (~2 MB)
            or "_tcl_data/tzdata/" in r or "_tcl_data/msgs/" in r or "_tk_data/demos/" in r
            or "_tk_data/images/" in r or "_tk_data/msgs/" in r
            or "tcl/tzdata/" in r or "tk/demos/" in r)


a.datas = [x for x in a.datas if not _sobra(x[0])]
a.binaries = [x for x in a.binaries if not _sobra(x[0])]

pyz = PYZ(a.pure)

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
    console=False,
    debug=False,
    strip=False,
    upx=False,
    runtime_tmpdir=None,
)

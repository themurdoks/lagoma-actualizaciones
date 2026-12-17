"""
Sistema visual «La Goma» (versión minimalista y accesible):
fondos lisos y claros, mucho espacio, textos grandes con buen contraste (WCAG AA),
botones con texto además del ícono, rosa goma para la acción principal y azul pluma para
información; tipografía Archivo. El tamaño del texto se puede agrandar en Configuración.
"""
import os
import sys
import tkinter as tk
from tkinter import ttk, font as tkfont

# ------------------------------------------------------------------ paleta (igual al punto de venta)
C = {
    "app": "#F4F5F7",        # fondo liso, gris muy claro
    "barra": "#FFFFFF",      # tarjetas y barras
    "borde": "#E3E5EA",
    "suave": "#F0F1F4",
    "cuadro": "#E9EBF0",     # cuadrícula (opcional)
    "lienzo": "#ECEEF1",
    "texto": "#1B1F2A",      # tinta azul-negra (contraste 16:1)
    "texto2": "#525a69",     # texto secundario (contraste 7:1)
    "texto3": "#868D9B",     # solo para detalles no esenciales
    "hover": "#F0F1F4",
    "goma": "#D6406C", "goma_hover": "#C23560", "goma2": "#FCE9EF",
    "azul": "#2F5BD3", "azul2": "#EAF0FD",
    "ok": "#1F8A5B", "ok2": "#E6F5EE",
    "warn": "#B76E00", "warn2": "#FDF3E1",
    "bad": "#D33A3A",
    "violeta": "#6A4FC9", "violeta2": "#EFEAFC",
    "toast": "#1E2230", "sombra": "#DEDBD3", "panel": "#FBFAF8",
}
C.update({"campo": "#FFFFFF", "zona": "#FFF9FB", "zona_borde": "#F0B3C4", "sel_mini": "#F3A9BE",
          "pdf_gris": "#C9C7C1", "sombra1": "#ECEAE4", "sombra2": "#E2DFD8", "sombra3": "#D6D2CA",
          "scroll": "#D5D8DE", "scroll_hover": "#B9BDC6", "goma_press": "#A82D53"})
C.update({"panel": "#FAFBFC", "sombra": "#DADDE3", "zona": "#FFF8FA", "zona_borde": "#EFB0C2",
          "sombra1": "#EBEDF0", "sombra2": "#E0E3E8", "sombra3": "#D3D7DD"})

# modo oscuro (mismos tonos que el modo oscuro del punto de venta)
OSCURO = {
    "app": "#121318", "barra": "#1B1D24", "borde": "#2A2D37", "suave": "#22252E", "cuadro": "#191C25",
    "lienzo": "#0E0F13", "texto": "#F0F2F7", "texto2": "#AEB2BF", "texto3": "#737787", "hover": "#252833",
    "goma": "#E5547D", "goma_hover": "#F06A91", "goma2": "#3A2029", "azul": "#7EA0FF", "azul2": "#1D2540",
    "ok": "#4FD197", "ok2": "#16302A", "warn": "#F0A54A", "warn2": "#33270F", "bad": "#FF7070",
    "violeta": "#A891FF", "violeta2": "#29213F", "toast": "#2E313C", "sombra": "#2F323D", "panel": "#16181E",
    "campo": "#22252E", "zona": "#1F171B", "zona_borde": "#6B3445", "sel_mini": "#8A3A54",
    "pdf_gris": "#3A3D48", "sombra1": "#0F1014", "sombra2": "#0C0D10", "sombra3": "#08090B",
    "scroll": "#353845", "scroll_hover": "#4A4E5E", "goma_press": "#C9456C",
}


def windows_en_oscuro():
    if not sys.platform.startswith("win"):
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 0
    except Exception:
        return False


# ------------------------------------------------------------------ más temas de color
def _hex(c):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def mezcla(a, b, t):
    """Color entre a y b (t=0 → a, t=1 → b)."""
    x, y = _hex(a), _hex(b)
    return "#%02X%02X%02X" % tuple(round(x[i] + (y[i] - x[i]) * t) for i in range(3))


def _luminancia(c):
    def canal(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (canal(x) for x in _hex(c))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contraste(a, b):
    la, lb = sorted((_luminancia(a), _luminancia(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def legible(acento, fondo_texto="#FFFFFF", minimo=4.5):
    """Oscurece el color hasta que el texto blanco encima se lea bien (WCAG AA)."""
    c, t = acento, 0.0
    while contraste(c, fondo_texto) < minimo and t < 0.6:
        t += 0.04
        c = mezcla(acento, "#000000", t)
    return c


def _paleta(oscuro, fondo, acento, tinta, base=None):
    """Arma una paleta completa a partir de 3 colores (fondo, acento y tinta)."""
    P = dict(base or (OSCURO if oscuro else _CLARO))
    if not oscuro:
        acento = legible(acento)
    blanco, negro = "#FFFFFF", "#000000"
    if oscuro:
        barra = mezcla(fondo, blanco, 0.05)
        P.update({
            "app": fondo, "lienzo": fondo, "barra": barra, "panel": mezcla(fondo, blanco, 0.02),
            "suave": mezcla(fondo, blanco, 0.08), "hover": mezcla(fondo, blanco, 0.10),
            "borde": mezcla(fondo, blanco, 0.13), "cuadro": mezcla(fondo, acento, 0.06),
            "campo": mezcla(fondo, blanco, 0.08), "texto": tinta, "texto2": mezcla(tinta, fondo, 0.38),
            "texto3": mezcla(tinta, fondo, 0.6), "toast": mezcla(fondo, blanco, 0.16),
            "sombra": mezcla(fondo, blanco, 0.15), "sombra1": mezcla(fondo, negro, 0.2),
            "sombra2": mezcla(fondo, negro, 0.3), "sombra3": mezcla(fondo, negro, 0.45),
            "scroll": mezcla(fondo, blanco, 0.18), "scroll_hover": mezcla(fondo, blanco, 0.28),
            "goma": acento, "goma_hover": mezcla(acento, blanco, 0.15), "goma_press": mezcla(acento, negro, 0.12),
            "goma2": mezcla(acento, barra, 0.8), "sel_mini": mezcla(acento, barra, 0.45),
            "zona": mezcla(acento, fondo, 0.92), "zona_borde": mezcla(acento, fondo, 0.55),
        })
    else:
        barra = mezcla(fondo, blanco, 0.75)
        P.update({
            "app": fondo, "lienzo": fondo, "barra": barra, "panel": mezcla(fondo, blanco, 0.45),
            "suave": mezcla(fondo, tinta, 0.03), "hover": mezcla(fondo, tinta, 0.04),
            "borde": mezcla(fondo, tinta, 0.08), "cuadro": mezcla(fondo, acento, 0.10),
            "campo": blanco, "texto": tinta, "texto2": mezcla(tinta, fondo, 0.36),
            "texto3": mezcla(tinta, fondo, 0.65), "toast": tinta,
            "sombra": mezcla(fondo, tinta, 0.12), "sombra1": mezcla(fondo, tinta, 0.05),
            "sombra2": mezcla(fondo, tinta, 0.09), "sombra3": mezcla(fondo, tinta, 0.14),
            "scroll": mezcla(fondo, tinta, 0.13), "scroll_hover": mezcla(fondo, tinta, 0.22),
            "goma": acento, "goma_hover": mezcla(acento, negro, 0.1), "goma_press": mezcla(acento, negro, 0.2),
            "goma2": mezcla(acento, barra, 0.88), "sel_mini": mezcla(acento, barra, 0.5),
            "zona": mezcla(acento, barra, 0.95), "zona_borde": mezcla(acento, barra, 0.55),
        })
    return P


_CLARO = dict(C)

# clave: (nombre, oscuro, fondo, acento, tinta)
TEMAS = {
    "claro":     ("La Goma (claro)", False, None, None, None),
    "papel":     ("Papel antiguo", False, "#F3ECDF", "#C0623B", "#3B2E22"),
    "menta":     ("Menta", False, "#EEF5F1", "#1F9D74", "#17302A"),
    "cielo":     ("Cielo", False, "#EEF3FA", "#2F6FE0", "#1A2740"),
    "lavanda":   ("Lavanda", False, "#F3F0FA", "#7B55D6", "#251C3A"),
    "girasol":   ("Girasol", False, "#FBF6E6", "#D99100", "#33290F"),
    "coral":     ("Coral", False, "#FBF1EE", "#E5603F", "#36201A"),
    "grafito":   ("Grafito claro", False, "#F1F2F3", "#0F8C93", "#1F2326"),
    "oscuro":    ("La Goma (oscuro)", True, None, None, None),
    "noche":     ("Noche azul", True, "#0F1626", "#5B8CFF", "#E6ECF8"),
    "bosque":    ("Bosque", True, "#0F1A16", "#3CCB8F", "#E3F1EA"),
    "vino":      ("Vino", True, "#1A1014", "#E0577A", "#F3E6EA"),
    "uva":       ("Uva", True, "#16121F", "#A685FF", "#ECE6F8"),
    "carbon":    ("Carbón y naranja", True, "#141414", "#FF8A3D", "#EDEDED"),
    "oceano":    ("Océano", True, "#0C1A1F", "#22B8CF", "#E1F2F5"),
}


def paleta_de(clave):
    nombre, oscuro, fondo, acento, tinta = TEMAS.get(clave, TEMAS["claro"])
    if fondo is None:
        return dict(OSCURO_COMPLETO if oscuro else _CLARO), oscuro
    return _paleta(oscuro, fondo, acento, tinta), oscuro


def _tema_inicial():
    try:
        import config
        tema = config.cargar().get("tema", "auto")
    except Exception:
        tema = "auto"
    if os.environ.get("LECTOR_TEMA"):                                   # para pruebas
        tema = os.environ["LECTOR_TEMA"]
    if tema == "auto":
        tema = "oscuro" if windows_en_oscuro() else "claro"
    return tema if tema in TEMAS else "claro"


OSCURO_COMPLETO = dict(_CLARO)
OSCURO_COMPLETO.update(OSCURO)
TEMA_ACTUAL = _tema_inicial()
_P, MODO_OSCURO = paleta_de(TEMA_ACTUAL)
C.update(_P)
# «vidrio esmerilado»: paneles del inicio con un poco del fondo, como una transparencia ligera
C["vidrio"] = mezcla(C["barra"], C["app"], 0.0 if MODO_OSCURO else 0.32)
C["vidrio_borde"] = mezcla(C["borde"], "#FFFFFF", 0.0 if MODO_OSCURO else 0.35)

# compatibilidad con nombres anteriores
C["activo"], C["activo_txt"] = C["goma2"], C["goma"]
C["rojo"], C["azul_hover"] = C["goma"], ("#9AB5FF" if MODO_OSCURO else "#2449B0")

# categorías: (color fuerte, fondo suave) — mosaicos suaves como en el punto de venta
CAT = {
    "organizar": (C["azul"], C["azul2"]),
    "comentar": (C["warn"], C["warn2"]),
    "firmar": (C["goma"], C["goma2"]),
    "exportar": (C["ok"], C["ok2"]),
    "ocr": (C["violeta"], C["violeta2"]),
    "imprimir": (C["texto"], C["suave"]),
    "editar": (C["goma"], C["goma2"]),
}
COLORES_MARCADOR = [("Amarillo", "#FFE135", (1, 0.88, 0.21)), ("Verde", "#7CE07C", (0.49, 0.88, 0.49)),
                    ("Rosa goma", "#F59AB4", (0.96, 0.6, 0.71)), ("Azul pluma", "#8FB0F5", (0.56, 0.69, 0.96)),
                    ("Naranja", "#FFB357", (1, 0.7, 0.34))]

# ------------------------------------------------------------------ íconos (Segoe Fluent / MDL2; alternativa texto)
_ICONOS = {
    "menu": ("", "☰"), "abrir": ("", "📂"), "guardar": ("", "💾"),
    "imprimir": ("", "🖨"), "buscar": ("", "🔍"), "zoom_mas": ("", "+"),
    "zoom_menos": ("", "−"), "ajustar": ("", "⤢"), "rotar": ("", "↻"),
    "rotar_izq": ("", "↺"), "eliminar": ("", "🗑"), "resaltar": ("", "🖍"),
    "subrayar": ("", "U̲"), "nota": ("", "💬"), "texto": ("", "T"),
    "firma": ("", "✍"), "ver": ("", "🖐"), "cerrar": ("", "✕"),
    "arriba": ("", "▲"), "abajo": ("", "▼"), "izq": ("", "◀"), "der": ("", "▶"),
    "deshacer": ("", "↶"), "paginas": ("", "▦"), "herramientas": ("", "⊞"),
    "unir": ("", "⊕"), "dividir": ("", "✂"), "texto_ext": ("", "📄"),
    "tabla": ("", "▤"), "imagen": ("", "🖼"), "ocr": ("", "⌗"),
    "folleto": ("", "📖"), "recientes": ("", "🕘"), "ayuda": ("", "?"),
    "carpeta": ("", "📁"), "check": ("", "✓"), "agregar": ("", "+"),
    "mover": ("", "⇅"), "copiar": ("", "⧉"), "borrador": ("", "⌫"),
    "pagina": ("", "▯"), "inicio": ("", "⌂"),
    "config": ("", "⚙"),
    "candado": ("", "🔒"), "candado_abierto": ("", "🔓"),
    "lista": ("", "≡"),
    "word": ("", "W"),
    "calculadora": ("", "$"), "etiqueta": ("", "%"), "comprimir": ("", "⇲"),
}
_FUENTE_ICONOS = None
_FAMILIA = "Segoe UI"


def _carpeta_recursos():
    return getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))


def _cargar_archivo_windows():
    """Registra la tipografía Archivo (incluida) solo para este programa, sin instalarla."""
    if not sys.platform.startswith("win"):
        return
    try:
        import ctypes
        carpeta = os.path.join(_carpeta_recursos(), "fuentes")
        for f in ("Archivo-Regular.ttf", "Archivo-Bold.ttf"):
            ruta = os.path.join(carpeta, f)
            if os.path.exists(ruta):
                ctypes.windll.gdi32.AddFontResourceExW(ruta, 0x10, 0)   # FR_PRIVATE
    except Exception:
        pass


_cargar_archivo_windows()


def iniciar_fuentes(raiz):
    global _FUENTE_ICONOS, _FAMILIA

    class _Familias:
        """Pregunta por cada fuente en lugar de pedirle a Windows la lista completa
        (con Office instalado son cientos y tardaba una fracción de segundo al abrir)."""
        def __contains__(self, nombre):
            try:
                return tkfont.Font(root=raiz, family=nombre, size=10).actual("family").lower() == nombre.lower()
            except tk.TclError:
                return False
    familias = _Familias()
    for f in ("Segoe Fluent Icons", "Segoe MDL2 Assets"):
        if f in familias:
            _FUENTE_ICONOS = f
            break
    for f in ("Archivo", "Segoe UI", "DejaVu Sans"):
        if f in familias:
            _FAMILIA = f
            break
    for nombre in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont"):
        try:
            tkfont.nametofont(nombre).configure(family=_FAMILIA, size=10)
        except tk.TclError:
            pass
    return _FAMILIA


def icono(nombre):
    cod, alt = _ICONOS.get(nombre, ("", "•"))
    return cod if _FUENTE_ICONOS else alt


def _ajustes_iniciales():
    try:
        import config
        c = config.cargar()
    except Exception:
        c = {}
    tam = os.environ.get("LECTOR_TEXTO") or c.get("tamano_texto", "normal")
    return {"normal": 1.0, "grande": 1.15, "muy_grande": 1.3}.get(tam, 1.0), bool(c.get("fondo_cuadricula", False))


ESCALA_TEXTO, FONDO_CUADRICULA = _ajustes_iniciales()


def fuente_icono(tam=14):
    tam = round(tam * ESCALA_TEXTO)
    return (_FUENTE_ICONOS, tam) if _FUENTE_ICONOS else ("DejaVu Sans", tam - 2)


def F(tam=10, peso="normal"):
    return (_FAMILIA, round(tam * ESCALA_TEXTO), peso)


# ------------------------------------------------------------------ logotipo: goma de borrar
def imagen_logo(alto=22):
    """Goma de borrar rosa con funda azul (como en el punto de venta) — devuelve PhotoImage.
    Se dibuja una sola vez y se guarda en la carpeta del programa: las siguientes veces se carga
    directo (más rápido al abrir, sobre todo en discos lentos, porque no hace falta cargar Pillow)."""
    cache = os.path.join(os.path.expanduser("~"), ".lector_pdf_plus", "cache", f"logo_{alto}_v2.png")
    if os.path.exists(cache):
        try:
            return tk.PhotoImage(file=cache)
        except tk.TclError:
            pass
    import base64
    import io
    from PIL import Image, ImageDraw
    esc = 4
    w, h = int(alto * 1.55) * esc, alto * esc
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    r = int(h * 0.26)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=r, fill=(229, 84, 125, 255))
    corte = int(w * 0.62)
    capa = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(capa).rounded_rectangle((0, 0, w - 1, h - 1), radius=r, fill=(47, 91, 211, 255))
    mascara = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mascara).rectangle((corte, 0, w, h), fill=255)
    im.paste(capa, (0, 0), mascara)
    d.line((corte + 2 * esc, h * 0.28, corte + 2 * esc, h * 0.72), fill=(255, 255, 255, 140), width=esc)
    d.rounded_rectangle((int(w * 0.1), int(h * 0.22), int(w * 0.42), int(h * 0.36)), radius=esc * 2,
                        fill=(255, 255, 255, 90))
    im = im.resize((w // esc, h // esc), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "PNG")
    try:
        os.makedirs(os.path.dirname(cache), exist_ok=True)
        with open(cache, "wb") as f:
            f.write(buf.getvalue())
    except OSError:
        pass
    return tk.PhotoImage(data=base64.b64encode(buf.getvalue()).decode())


# ------------------------------------------------------------------ fondo cuadriculado
def cuadricula(canvas, ancho, alto, paso=22, tag="cuadro"):
    """Dibuja la hoja cuadriculada del punto de venta sobre un Canvas (si está activada)."""
    canvas.delete(tag)
    if not FONDO_CUADRICULA:
        return
    for x in range(0, int(ancho) + paso, paso):
        canvas.create_line(x, 0, x, alto, fill=C["cuadro"], tags=tag)
    for y in range(0, int(alto) + paso, paso):
        canvas.create_line(0, y, ancho, y, fill=C["cuadro"], tags=tag)
    canvas.tag_lower(tag)


# ------------------------------------------------------------------ tema ttk
def escala_pantalla(win):
    """Qué tanto más grande es la pantalla que una de 1366×768 (1.0 = laptop común, ~1.4 = Full HD)."""
    try:
        return max(1.0, min(win.winfo_screenwidth() / 1366, win.winfo_screenheight() / 768, 1.6))
    except Exception:
        return 1.0


def ventana_a_medida(win, ancho, alto, min_ancho=None, min_alto=None):
    """Da a una ventana un tamaño pensado para 1366×768 y lo agranda en pantallas mayores (Full HD),
    sin pasarse del 92 % de la pantalla, y la centra."""
    esc = escala_pantalla(win)
    if ancho < 900:                               # los cuadros pequeños crecen menos
        esc = 1 + (esc - 1) * 0.5
    sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
    w = min(int(ancho * esc), int(sw * 0.92))
    h = min(int(alto * esc), int(sh * 0.88))
    x = max(0, (sw - w) // 2)
    y = max(0, (sh - h) // 2 - 20)
    win.geometry(f"{w}x{h}+{x}+{y}")
    if min_ancho and min_alto:
        win.minsize(min(min_ancho, w), min(min_alto, h))


def aplicar_tema(raiz):
    st = ttk.Style(raiz)
    st.theme_use("clam")
    raiz.configure(bg=C["app"])
    blanco = C["barra"]
    st.configure(".", background=blanco, foreground=C["texto"], font=F(11), bordercolor=C["borde"],
                 lightcolor=blanco, darkcolor=blanco, troughcolor=C["suave"], focuscolor=C["goma"])
    st.configure("TFrame", background=blanco)
    st.configure("TLabel", background=blanco)
    st.configure("TLabelframe", background=blanco, bordercolor=C["borde"], relief="solid", borderwidth=1)
    st.configure("TLabelframe.Label", background=blanco, foreground=C["texto2"], font=F(9, "bold"))
    st.configure("TButton", padding=(14, 8), relief="flat", background=C["suave"], borderwidth=1,
                 bordercolor=C["borde"], foreground=C["texto"])
    st.map("TButton", background=[("pressed", C["borde"]), ("active", C["hover"]), ("disabled", C["suave"])],
           foreground=[("disabled", C["texto3"])])
    st.configure("Accent.TButton", background=C["goma"], foreground="white", bordercolor=C["goma"],
                 font=F(11, "bold"), padding=(18, 9))
    st.map("Accent.TButton", background=[("pressed", C["goma_press"]), ("active", C["goma_hover"]),
                                          ("disabled", C["zona_borde"])])
    for w in ("TCheckbutton", "TRadiobutton"):
        st.configure(w, background=blanco, foreground=C["texto"], indicatorbackground=C["campo"], indicatorforeground="white",
                     indicatormargin=(0, 0, 6, 0))
        st.map(w, background=[("active", blanco)],
               indicatorbackground=[("selected", C["goma"]), ("active", C["goma2"])])
    st.configure("TCombobox", padding=6, arrowsize=14, fieldbackground=C["campo"], background=blanco,
                 arrowcolor=C["texto2"], foreground=C["texto"])
    st.map("TCombobox", fieldbackground=[("readonly", C["campo"])], selectbackground=[("readonly", C["campo"])],
           selectforeground=[("readonly", C["texto"])], bordercolor=[("focus", C["goma"])])
    st.configure("TEntry", padding=6, fieldbackground=C["campo"], foreground=C["texto"], insertcolor=C["texto"])
    st.map("TEntry", bordercolor=[("focus", C["goma"])])
    st.configure("TSpinbox", padding=6, fieldbackground=C["campo"], arrowsize=12, arrowcolor=C["texto2"],
                 foreground=C["texto"], insertcolor=C["texto"])
    st.configure("Horizontal.TProgressbar", background=C["goma"], troughcolor=C["suave"], thickness=8,
                 bordercolor=C["suave"])
    for o in ("Vertical", "Horizontal"):
        st.configure(f"{o}.TScrollbar", background=C["scroll"], troughcolor=C["app"], arrowsize=0,
                     bordercolor=C["app"], relief="flat", gripcount=0, width=10)
        st.map(f"{o}.TScrollbar", background=[("active", C["scroll_hover"])])
    st.configure("Grande.TRadiobutton", font=F(12))
    st.configure("Grande.TCheckbutton", font=F(12))
    st.configure("Seg.TRadiobutton", font=F(11, "bold"), padding=(16, 8), background=C["suave"],
                 indicatorsize=0, indicatormargin=0, foreground=C["texto2"])
    st.map("Seg.TRadiobutton", background=[("selected", C["barra"]), ("active", C["hover"])],
           foreground=[("selected", C["goma"])])
    st.layout("Seg.TRadiobutton", [("Radiobutton.padding", {"sticky": "nswe", "children": [
        ("Radiobutton.label", {"sticky": "nswe"})]})])
    raiz.option_add("*TCombobox*Listbox.font", F(11))
    raiz.option_add("*TCombobox*Listbox.background", C["campo"])
    raiz.option_add("*TCombobox*Listbox.foreground", C["texto"])
    raiz.option_add("*TCombobox*Listbox.selectBackground", C["goma2"])
    raiz.option_add("*TCombobox*Listbox.selectForeground", C["goma"])
    raiz.option_add("*Menu.font", F(11))
    raiz.option_add("*Menu.background", C["barra"])
    raiz.option_add("*Menu.foreground", C["texto"])
    raiz.option_add("*Menu.activeBackground", C["goma2"])
    raiz.option_add("*Menu.activeForeground", C["goma"])
    raiz.option_add("*Menu.relief", "flat")
    raiz.option_add("*Menu.borderWidth", 1)
    return st


# ------------------------------------------------------------------ widgets
class Tooltip:
    def __init__(self, w, texto, lado="abajo"):
        self.w, self.texto, self.lado, self.win, self._id = w, texto, lado, None, None
        w.bind("<Enter>", self._programar, add="+")
        w.bind("<Leave>", self._ocultar, add="+")
        w.bind("<ButtonPress>", self._ocultar, add="+")

    def _programar(self, _):
        self._id = self.w.after(450, self._mostrar)

    def _mostrar(self):
        if self.win or not self.texto:
            return
        x, y = self.w.winfo_rootx(), self.w.winfo_rooty()
        self.win = tk.Toplevel(self.w)
        self.win.wm_overrideredirect(True)
        try:
            self.win.attributes("-topmost", True)
        except tk.TclError:
            pass
        tk.Label(self.win, text=self.texto, bg=C["toast"], fg="white", font=F(9), padx=9, pady=5).pack()
        self.win.update_idletasks()
        ww, wh = self.win.winfo_width(), self.win.winfo_height()
        W, H = self.w.winfo_width(), self.w.winfo_height()
        pos = {"derecha": (x + W + 6, y + (H - wh) // 2), "izquierda": (x - ww - 6, y + (H - wh) // 2),
               "arriba": (x + (W - ww) // 2, y - wh - 6)}.get(self.lado, (x + (W - ww) // 2, y + H + 6))
        self.win.geometry(f"+{pos[0]}+{pos[1]}")

    def _ocultar(self, _=None):
        if self._id:
            self.w.after_cancel(self._id)
            self._id = None
        if self.win:
            self.win.destroy()
            self.win = None


class BotonIcono(tk.Frame):
    """Botón plano con ícono (y texto opcional); activo = pastilla rosa goma como en el punto de venta."""

    def __init__(self, padre, nombre_icono, comando=None, tip=None, texto=None, tam=14, bg=None,
                 lado_tip="abajo", fg=None, padx=8, pady=6, vertical=False):
        self.bg = bg or padre.cget("bg")
        self.fg = fg or C["texto2"]
        super().__init__(padre, bg=self.bg, cursor="hand2", padx=padx, pady=pady)
        self.activo, self.habilitado, self.comando = False, True, comando
        self.ico = tk.Label(self, text=icono(nombre_icono), font=fuente_icono(tam), bg=self.bg, fg=self.fg)
        self.ico.pack(side="top" if vertical else "left")
        self.txt = None
        if texto:
            if vertical:                     # ícono arriba y su nombre abajo (riel de herramientas)
                self.txt = tk.Label(self, text=texto, font=F(8), bg=self.bg, fg=self.fg)
                self.txt.pack(side="top", pady=(1, 0))
            else:
                self.txt = tk.Label(self, text=texto, font=F(10, "bold"), bg=self.bg, fg=self.fg)
                self.txt.pack(side="left", padx=(7, 0))
        for w in self._hijos():
            w.bind("<Button-1>", self._clic)
            w.bind("<Enter>", self._entra)
            w.bind("<Leave>", self._sale)
        if tip:
            Tooltip(self, tip, lado_tip)

    def _hijos(self):
        return [self, self.ico] + ([self.txt] if self.txt else [])

    def _pintar(self, bg, fg=None):
        for h in self._hijos():
            h.configure(bg=bg)
            if fg and h is not self:
                h.configure(fg=fg)

    def _clic(self, _):
        if self.habilitado and self.comando:
            self.comando()

    def _entra(self, _):
        if self.habilitado and not self.activo:
            self._pintar(C["hover"], C["texto"])

    def _sale(self, e):
        x, y = self.winfo_pointerxy()
        if self.winfo_containing(x, y) in self._hijos():
            return
        if not self.activo:
            self._pintar(self.bg, self.fg if self.habilitado else C["texto3"])

    def set_activo(self, v):
        self.activo = v
        self._pintar(C["goma2"] if v else self.bg, C["goma"] if v else self.fg)

    def set_habilitado(self, v):
        self.habilitado = v
        self._pintar(self.bg, self.fg if v else C["texto3"])

    def set_texto(self, t):
        if self.txt:
            self.txt.configure(text=t)


class BotonPrimario(tk.Canvas):
    """Botón redondeado: rosa goma (principal) o papel (secundario)."""

    def __init__(self, padre, texto, comando, secundario=False, tam=11, radio=10, padx=20, pady=9, azul=False):
        bgp = padre.cget("bg")
        f = tkfont.Font(family=_FAMILIA, size=round(tam * ESCALA_TEXTO), weight="bold")
        w, h = f.measure(texto) + 2 * padx, f.metrics("linespace") + 2 * pady
        super().__init__(padre, width=w, height=h, bg=bgp, highlightthickness=0, cursor="hand2")
        if secundario:
            self.n, self.h_, self.fg, self.borde = C["barra"], C["suave"], C["texto"], C["borde"]
        elif azul:
            self.n, self.h_, self.fg, self.borde = C["azul"], C["azul_hover"], "white", None
        else:
            self.n, self.h_, self.fg, self.borde = C["goma"], C["goma_hover"], "white", None
        self.forma = self._redondo(1, 1, w - 1, h - 1, radio, fill=self.n, outline=self.borde or self.n)
        self.create_text(w / 2, h / 2, text=texto, fill=self.fg, font=f)
        self.bind("<Button-1>", lambda e: comando())
        self.bind("<Enter>", lambda e: self.itemconfigure(self.forma, fill=self.h_))
        self.bind("<Leave>", lambda e: self.itemconfigure(self.forma, fill=self.n))

    def _redondo(self, x1, y1, x2, y2, r, **kw):
        pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2,
               x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
        return self.create_polygon(pts, smooth=True, **kw)


class FilaHerramienta(tk.Frame):
    """Fila del panel «Todas las herramientas»: mosaico suave de color + nombre + descripción."""

    def __init__(self, padre, nombre_icono, titulo, desc, color, comando):
        fuerte, suave = color if isinstance(color, tuple) else (color, C["suave"])
        super().__init__(padre, bg=C["barra"], cursor="hand2", padx=10, pady=6)
        mos = tk.Label(self, text=icono(nombre_icono), font=fuente_icono(13), bg=suave, fg=fuerte,
                       width=3 if not _FUENTE_ICONOS else 2, pady=4 if _FUENTE_ICONOS else 2)
        mos.pack(side="left")
        cuerpo = tk.Frame(self, bg=C["barra"])
        cuerpo.pack(side="left", fill="x", expand=True, padx=(10, 0))
        t = tk.Label(cuerpo, text=titulo, font=F(10, "bold"), bg=C["barra"], fg=C["texto"], anchor="w")
        t.pack(fill="x")
        d = tk.Label(cuerpo, text=desc, font=F(9), bg=C["barra"], fg=C["texto2"], anchor="w",
                     justify="left", wraplength=190)
        d.pack(fill="x")
        self._partes = [self, cuerpo, t, d]
        for w in [self, mos, cuerpo, t, d]:
            w.bind("<Button-1>", lambda e: comando())
            w.bind("<Enter>", lambda e: self._pintar(C["hover"]))
            w.bind("<Leave>", lambda e: self._pintar(C["barra"]))

    def _pintar(self, bg):
        for w in self._partes:
            w.configure(bg=bg)


class Mosaico(tk.Frame):
    """Tarjeta blanca de herramienta (pantalla de inicio)."""

    def __init__(self, padre, nombre_icono, titulo, desc, color, comando):
        fuerte, suave = color if isinstance(color, tuple) else (color, C["suave"])
        super().__init__(padre, bg=C["barra"], highlightthickness=1, highlightbackground=C["borde"],
                         cursor="hand2", padx=12, pady=12, width=172, height=124)
        self.pack_propagate(False)
        ic = tk.Label(self, text=icono(nombre_icono), font=fuente_icono(16), bg=suave, fg=fuerte,
                      width=3 if not _FUENTE_ICONOS else 2, pady=5)
        ic.pack(anchor="w")
        t = tk.Label(self, text=titulo, font=F(10, "bold"), bg=C["barra"], fg=C["texto"], anchor="w")
        t.pack(fill="x", pady=(9, 0))
        d = tk.Label(self, text=desc, font=F(9), bg=C["barra"], fg=C["texto2"], anchor="nw", justify="left",
                     wraplength=148)
        d.pack(fill="x")
        for w in (self, ic, t, d):
            w.bind("<Button-1>", lambda e: comando())
            w.bind("<Enter>", lambda e: self.configure(highlightbackground=C["goma"]))
            w.bind("<Leave>", lambda e: self.configure(highlightbackground=C["borde"]))


class Toast:  # noqa
    """Aviso que aparece abajo deslizándose, con esquinas redondeadas, y se quita solo."""

    def __init__(self, raiz):
        self.raiz = raiz
        self.frame = Panel(raiz, bg=C["toast"], borde=False, sombra=True, radio=24, padx=18, pady=11)
        c = self.frame.cuerpo
        self.ico = tk.Label(c, bg=C["toast"], fg="#4FD197", font=fuente_icono(12))
        self.ico.pack(side="left", padx=(0, 10))
        self.lbl = tk.Label(c, bg=C["toast"], fg="white", font=F(10), wraplength=520, justify="left")
        self.lbl.pack(side="left")
        self._id = None
        self._anim = None

    def mostrar(self, texto, tipo="ok", ms=3200):
        colores = {"ok": ("check", "#4FD197"), "info": ("ayuda", "#7EA0FF"), "error": ("cerrar", "#FF7070")}
        n, col = colores.get(tipo, colores["info"])
        self.ico.configure(text=icono(n), fg=col)
        self.lbl.configure(text=texto[2:] if texto.startswith("✓ ") else texto)   # el ícono ya es la palomita
        self.frame.configure(bg=self.raiz.cget("bg"))
        self.frame._ultimo = None
        if self._anim:
            self.raiz.after_cancel(self._anim)
        self._deslizar(-40, -86)
        self.frame.tk.call("raise", self.frame._w)        # (en un Canvas, .lift() sube dibujos, no la ventana)
        if self._id:
            self.raiz.after_cancel(self._id)
        self._id = self.raiz.after(ms, self.ocultar)

    def _deslizar(self, y, destino, paso=0):
        self.frame.place(relx=0.5, rely=1.0, y=y, anchor="s")
        if y > destino:
            self._anim = self.raiz.after(14, lambda: self._deslizar(max(destino, y - 9), destino, paso + 1))
        else:
            self._anim = None

    def ocultar(self):
        self.frame.place_forget()
        self._id = None


def separador_v(padre, alto=22):
    f = tk.Frame(padre, bg=C["borde"], width=1, height=alto)
    f.pack(side="left", padx=6, pady=8)
    return f


def separador_h(padre, pady=6, padx=0):
    f = tk.Frame(padre, bg=C["borde"], height=1)
    f.pack(fill="x", pady=pady, padx=padx)
    return f


# ------------------------------------------------------------------ pantalla de inicio (estilo punto de venta)
class BotonRapido:
    """Botón grande de mostrador: tarjeta redondeada con ícono en círculo, título, descripción y su tecla."""

    def __new__(cls, padre, nombre_icono, titulo, desc, color, comando, tecla=""):
        fuerte, suave = color if isinstance(color, tuple) else (color, C["suave"])
        p = Panel(padre, bg=C["vidrio"], padx=14, pady=12, cursor="hand2")
        c = p.cuerpo
        arriba = tk.Frame(c, bg=p.bg_panel)
        arriba.pack(fill="x")
        cv = tk.Canvas(arriba, width=44, height=44, bg=p.bg_panel, highlightthickness=0)
        cv.pack(side="left")
        cv.create_oval(2, 2, 42, 42, fill=suave, outline="")
        cv.create_text(22, 22, text=icono(nombre_icono), font=fuente_icono(15), fill=fuerte)
        if tecla:
            k = tk.Canvas(arriba, width=40, height=20, bg=p.bg_panel, highlightthickness=0)
            k.pack(side="right", anchor="n")
            rect_redondeado(k, 1, 1, 39, 19, 7, fill=C["suave"], outline="")
            k.create_text(20, 10, text=tecla, fill=C["texto2"], font=F(8, "bold"))
        t = tk.Label(c, text=titulo, font=F(11, "bold"), bg=p.bg_panel, fg=C["texto"], anchor="w", width=1,
                     justify="left")
        t.pack(fill="x", pady=(10, 0))
        t.bind("<Configure>", lambda e: abs(int(t.cget("wraplength") or 0) - (e.width - 4)) > 2 and
               t.configure(wraplength=max(80, e.width - 4)))
        # width=1: la etiqueta no pide ancho propio (evita que el ajuste de renglones cambie el tamaño en bucle)
        d = tk.Label(c, text=desc, font=F(9), bg=p.bg_panel, fg=C["texto2"], anchor="nw", justify="left",
                     width=1, height=2)
        d.pack(fill="x")
        d.bind("<Configure>", lambda e: abs(int(d.cget("wraplength") or 0) - (e.width - 4)) > 2 and
               d.configure(wraplength=max(80, e.width - 4)))
        for w in p.partes():
            w.bind("<Button-1>", lambda e: comando())
            w.bind("<Enter>", lambda e: p.resaltar(fuerte))
            w.bind("<Leave>", lambda e: p.resaltar(None))
        return p


class Ticket(tk.Frame):
    """Panel blanco con forma de ticket: renglones, líneas punteadas y borde troquelado abajo."""

    def __init__(self, padre, ancho=300, **kw):
        super().__init__(padre, bg=padre["bg"], **kw)
        self.cuerpo = tk.Frame(self, bg=C["campo"], padx=20, pady=16, highlightthickness=0)
        self.cuerpo.pack(fill="x")
        self.dientes = tk.Canvas(self, height=10, bg=padre["bg"], highlightthickness=0)
        self.dientes.pack(fill="x")
        self.dientes.bind("<Configure>", self._troquel)

    def _troquel(self, e):
        c = self.dientes
        c.delete("all")
        paso, alto = 12, 9
        pts = [0, 0]
        x = 0
        while x < e.width:
            pts += [x + paso / 2, alto, x + paso, 0]
            x += paso
        pts += [e.width, 0]
        c.create_polygon(pts, fill=C["campo"], outline="")

    def titulo(self, texto, sub=""):
        tk.Label(self.cuerpo, text=texto, bg=C["campo"], fg=C["texto"], font=F(12, "bold"),
                 anchor="center").pack(fill="x")
        if sub:
            tk.Label(self.cuerpo, text=sub, bg=C["campo"], fg=C["texto2"], font=F(9), anchor="center").pack(fill="x")

    def linea(self):
        c = tk.Canvas(self.cuerpo, height=12, bg=C["campo"], highlightthickness=0)
        c.pack(fill="x")
        c.bind("<Configure>", lambda e: (c.delete("all"),
                                         c.create_line(0, 6, e.width, 6, fill=C["texto3"], dash=(3, 3))))

    def renglon(self, izq, der, fuerte=False, color=None):
        f = tk.Frame(self.cuerpo, bg=C["campo"])
        f.pack(fill="x", pady=1)
        fuente = F(11, "bold") if fuerte else F(10)
        tk.Label(f, text=izq, bg=C["campo"], fg=C["texto2"] if not fuerte else C["texto"], font=fuente,
                 anchor="w").pack(side="left")
        tk.Label(f, text=der, bg=C["campo"], fg=color or C["texto"], font=fuente, anchor="e").pack(side="right")
        return f

    def texto(self, t, color=None, tam=9):
        tk.Label(self.cuerpo, text=t, bg=C["campo"], fg=color or C["texto2"], font=F(tam), anchor="w",
                 justify="left", wraplength=260).pack(fill="x")

    def enlace(self, t, comando):
        l = tk.Label(self.cuerpo, text=t, bg=C["campo"], fg=C["azul"], font=F(9, "bold"), cursor="hand2",
                     anchor="w")
        l.pack(fill="x", pady=(6, 0))
        l.bind("<Button-1>", lambda e: comando())


# ------------------------------------------------------------------ estética: paneles redondeados
RADIO = 20


def _puntos_redondeados(x1, y1, x2, y2, r):
    r = max(1, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    return [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2,
            x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]


def rect_redondeado(cv, x1, y1, x2, y2, r=RADIO, **kw):
    return cv.create_polygon(_puntos_redondeados(x1, y1, x2, y2, r), smooth=True, **kw)


def vidrio(fondo_padre=None):
    """Color de «vidrio esmerilado»: el blanco del panel con un poco del fondo que tiene detrás."""
    return mezcla(C["barra"], fondo_padre or C["app"], 0.10 if not MODO_OSCURO else 0.0)


class Panel(tk.Canvas):
    """Tarjeta con esquinas redondeadas, sombra suave y fondo tipo vidrio. Lo de adentro va en .cuerpo.
    Se usa igual que un Frame: Panel(padre).pack(...); widgets dentro de panel.cuerpo."""

    def __init__(self, padre, bg=None, radio=RADIO, padx=16, pady=14, sombra=True, borde=True, llenar=False,
                 cursor="", **kw):
        fondo = padre.cget("bg")
        g0 = 2 + int(radio * 0.35)
        # tamaño inicial suficiente para que el contenido quede «visible» y Tk le avise su tamaño real
        super().__init__(padre, bg=fondo, highlightthickness=0, bd=0, cursor=cursor, height=2 * g0 + 12,
                         width=2 * g0 + 12, **kw)
        self.bg_panel = bg or C["barra"]
        self.radio, self.sombra, self.llenar = radio, 3 if sombra else 0, llenar
        self.borde_base = (C["vidrio_borde"] if self.bg_panel == C.get("vidrio") else C["borde"]) if borde \
            else self.bg_panel
        self.color_borde = self.borde_base
        self.grosor = 1
        self._m = 2                                   # margen para que la sombra no se corte
        self.cuerpo = tk.Frame(self, bg=self.bg_panel, padx=padx, pady=pady, cursor=cursor)
        self._win = self.create_window(self._m + int(radio * 0.35), self._m + int(radio * 0.35), window=self.cuerpo,
                                       anchor="nw")
        self._ultimo = None
        self._ancho_item = None
        self.bind("<Configure>", self._redibujar)
        self.cuerpo.bind("<Configure>", self._ajustar, add="+")
        self.after_idle(self._ajustar)

    def _hueco(self):
        """Espacio entre el borde del lienzo y el contenido (margen + parte de la esquina redonda)."""
        return self._m + int(self.radio * 0.35)

    def _ajustar(self, _=None):
        g = self._hueco()
        alto = self.cuerpo.winfo_reqheight() + 2 * g + self.sombra + 1
        ancho = self.cuerpo.winfo_reqwidth() + 2 * g
        if not self.llenar and abs(int(self.cget("height")) - alto) > 1:
            self.configure(height=alto)
        if abs(int(self.cget("width")) - ancho) > 1:    # ancho pedido = lo que mide el contenido
            self.configure(width=ancho)

    def _redibujar(self, e=None):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 4 or h < 4:
            return
        clave = (w, h, self.color_borde, self.grosor)
        if clave == self._ultimo:
            return
        self._ultimo = clave
        self.delete("fondo")
        m, s = self._m, self.sombra
        fondo = self.cget("bg")
        for i in range(s, 0, -1):                     # sombra suave hacia abajo
            rect_redondeado(self, m, m + i, w - m, h - s + i - 1, self.radio + 1,
                            fill=mezcla(fondo, "#000000", 0.035 if not MODO_OSCURO else 0.12), outline="",
                            tags="fondo")
        rect_redondeado(self, m, m, w - m, h - s - 1, self.radio, fill=self.bg_panel, outline=self.color_borde,
                        width=self.grosor, tags="fondo")
        self.tag_lower("fondo")
        g = self._hueco()
        self.coords(self._win, g, g)
        ancho_item = max(1, w - 2 * g)
        if self._ancho_item != ancho_item:
            self._ancho_item = ancho_item
            self.itemconfigure(self._win, width=ancho_item)
        if self.llenar:
            self.itemconfigure(self._win, height=max(1, h - s - 2 * g - 1))

    def resaltar(self, color=None, grosor=2):
        """Cambia el contorno (por ejemplo al pasar el mouse)."""
        self.color_borde, self.grosor = (color, grosor) if color else (self.borde_base, 1)
        self._ultimo = None
        self._redibujar()

    def partes(self):
        """El panel y todo lo de adentro (para enlazar clics y el mouse)."""
        res, pend = [self, self.cuerpo], list(self.cuerpo.winfo_children())
        while pend:
            w = pend.pop()
            res.append(w)
            pend.extend(w.winfo_children())
        return res


# ------------------------------------------------------------------ Windows 11: barra de título y esquinas
_DECORADAS = set()


def decorar_ventana(win):
    """Barra de título oscura en los temas oscuros y esquinas redondeadas (Windows 11)."""
    if not sys.platform.startswith("win"):
        return
    try:
        import ctypes
        win.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id()) or win.winfo_id()
        if hwnd in _DECORADAS:
            return
        _DECORADAS.add(hwnd)
        dwm = ctypes.windll.dwmapi
        valor = ctypes.c_int(1 if MODO_OSCURO else 0)
        for atributo in (20, 19):                     # DWMWA_USE_IMMERSIVE_DARK_MODE (nuevo y viejo)
            if dwm.DwmSetWindowAttribute(hwnd, atributo, ctypes.byref(valor), ctypes.sizeof(valor)) == 0:
                break
        esquinas = ctypes.c_int(2)                    # DWMWCP_ROUND
        dwm.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(esquinas), ctypes.sizeof(esquinas))
        try:                                          # color del borde de la ventana = color del tema
            r, g, b = _hex(C["barra"] if MODO_OSCURO else C["borde"])
            borde = ctypes.c_int(r | (g << 8) | (b << 16))
            dwm.DwmSetWindowAttribute(hwnd, 34, ctypes.byref(borde), ctypes.sizeof(borde))
        except Exception:
            pass
    except Exception:
        pass


def activar_decoracion(raiz):
    """Aplica decorar_ventana a la principal y a cada ventana nueva que se abra."""
    raiz.after(10, lambda: decorar_ventana(raiz))
    raiz.bind_class("Toplevel", "<Map>", lambda e: decorar_ventana(e.widget) if isinstance(e.widget, tk.Toplevel)
                    else None, add="+")

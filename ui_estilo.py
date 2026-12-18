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
    "contraste":       ("Alto contraste (claro)", False, "#FFFFFF", "#B0003A", "#000000"),
    "contraste_noche": ("Alto contraste (oscuro)", True, "#000000", "#2E7CF6", "#FFFFFF"),
}
# letras y bordes muy marcados: pensados para personas mayores o con poca vista
_AJUSTE_CONTRASTE = {
    "contraste": {"app": "#FFFFFF", "barra": "#FFFFFF", "panel": "#FFFFFF", "texto2": "#1A1A1A",
                  "texto3": "#383838", "borde": "#3C3C3C", "suave": "#EDEDED", "hover": "#E0E0E0",
                  "azul": "#0040B0", "ok": "#006B3C", "warn": "#8A4B00", "bad": "#B00000",
                  "campo": "#FFFFFF", "zona": "#FFF2F6", "zona_borde": "#B0003A", "toast": "#000000"},
    "contraste_noche": {"app": "#000000", "barra": "#000000", "panel": "#000000", "texto2": "#F0F0F0",
                        "texto3": "#CFCFCF", "borde": "#BDBDBD", "suave": "#1C1C1C", "hover": "#2A2A2A",
                        "azul": "#7DB4FF", "ok": "#5FE3A1", "warn": "#FFC266", "bad": "#FF8080",
                        "campo": "#0F0F0F", "zona": "#0A1426", "zona_borde": "#2E7CF6", "toast": "#1C1C1C"},
}


# color de acento elegido por el usuario: (nombre, versión para fondo claro, versión para fondo oscuro)
ACENTOS = {
    "tema":    ("El del tema", None, None),
    "rosa":    ("Rosa goma", "#D6406C", "#E5547D"),
    "azul":    ("Azul", "#2563D9", "#5B8CFF"),
    "verde":   ("Verde", "#178A5C", "#3CCB8F"),
    "morado":  ("Morado", "#7048D0", "#A685FF"),
    "naranja": ("Naranja", "#C8580F", "#FF8A3D"),
}


def _acento_guardado():
    if os.environ.get("LECTOR_ACENTO"):                                 # para pruebas
        return os.environ["LECTOR_ACENTO"]
    try:
        import config
        return config.cargar().get("acento", "tema")
    except Exception:
        return "tema"


ACENTO = _acento_guardado()


def _estilo_guardado():
    """«goma» (minimalista: papel y tinta, menos botones, buscador Ctrl+K) o «clasico» (el de antes)."""
    if os.environ.get("LECTOR_ESTILO"):                                 # para pruebas
        return os.environ["LECTOR_ESTILO"]
    try:
        import config
        return config.cargar().get("estilo", "goma")
    except Exception:
        return "goma"


ESTILO = _estilo_guardado()
GOMA = ESTILO != "clasico"
if GOMA:
    ACENTOS["tema"] = ("Rojo del logo", None, None)
# estilo La Goma: el tema claro es papel bond y tinta; el oscuro, una mesa de madera de noche
# colores del logo oficial: crema #FFF8EE, tinta azul marino #1E2A4A, rojo goma #E8505B, azul funda #3B82D6
MARCA = {"crema": "#FFF8EE", "marino": "#1E2A4A", "rojo": "#E8505B", "azul": "#3B82D6"}
_PAPEL_GOMA = {"claro": (False, "#FBF4EA", "#E8505B", "#1E2A4A"),
               "oscuro": (True, "#131A2B", "#EE5F69", "#F4EFE7")}


def con_acento(P, oscuro, clave):
    """Vuelve a pintar todo lo que usa el color principal (botones, selección, marcas, zona de soltar…)."""
    if clave not in ACENTOS or clave == "tema":
        return P
    acento = ACENTOS[clave][2 if oscuro else 1]
    blanco, negro = "#FFFFFF", "#000000"
    fondo, barra = P["app"], P["barra"]
    if not oscuro:
        acento = legible(acento)
    P = dict(P)
    if oscuro:
        P.update({"goma": acento, "goma_hover": mezcla(acento, blanco, 0.15),
                  "goma_press": mezcla(acento, negro, 0.12), "goma2": mezcla(acento, barra, 0.8),
                  "sel_mini": mezcla(acento, barra, 0.45), "zona": mezcla(acento, fondo, 0.92),
                  "zona_borde": mezcla(acento, fondo, 0.55), "cuadro": mezcla(fondo, acento, 0.06)})
    else:
        P.update({"goma": acento, "goma_hover": mezcla(acento, negro, 0.1),
                  "goma_press": mezcla(acento, negro, 0.2), "goma2": mezcla(acento, barra, 0.88),
                  "sel_mini": mezcla(acento, barra, 0.5), "zona": mezcla(acento, barra, 0.95),
                  "zona_borde": mezcla(acento, barra, 0.55), "cuadro": mezcla(fondo, acento, 0.10)})
    return P


def paleta_de(clave, acento=None):
    nombre, oscuro, fondo, acento_tema, tinta = TEMAS.get(clave, TEMAS["claro"])
    acento = ACENTO if acento is None else acento
    if GOMA and clave in _PAPEL_GOMA:
        oscuro, fondo, acento_tema, tinta = _PAPEL_GOMA[clave]
        P = _paleta(oscuro, fondo, acento_tema, tinta)
        if not oscuro:
            P.update({"barra": "#FFFDF9", "campo": "#FFFFFF", "texto2": "#4F5870", "texto3": "#858B9B",
                      "suave": "#F3EADD", "hover": "#EEE3D3", "borde": "#E6DCCD", "lienzo": "#F1E8DA",
                      "toast": MARCA["marino"], "panel": "#FDF8F0", "azul": "#2B6CC4"})
        else:
            P.update({"azul": "#6FA6EC"})
        return con_acento(P, oscuro, acento), oscuro
    if fondo is None:
        return con_acento(dict(OSCURO_COMPLETO if oscuro else _CLARO), oscuro, acento), oscuro
    P = _paleta(oscuro, fondo, acento_tema, tinta)
    if clave in _AJUSTE_CONTRASTE:
        P.update(_AJUSTE_CONTRASTE[clave])
        P["lienzo"] = P["app"]
    return con_acento(P, oscuro, acento), oscuro


def tema_por_hora(cfg, hora=None):
    """«Según la hora»: el tema de día de 7:00 a 18:59 y el de noche el resto."""
    import time
    h = time.localtime().tm_hour if hora is None else hora
    clave = cfg.get("tema_dia", "claro") if 7 <= h < 19 else cfg.get("tema_noche", "oscuro")
    return clave if clave in TEMAS else ("claro" if 7 <= h < 19 else "oscuro")


def _tema_inicial():
    cfg = {}
    try:
        import config
        cfg = config.cargar()
        tema = cfg.get("tema", "auto")
    except Exception:
        tema = "auto"
    if os.environ.get("LECTOR_TEMA"):                                   # para pruebas
        tema = os.environ["LECTOR_TEMA"]
    if tema == "hora":
        return tema_por_hora(cfg)
    if tema == "auto":
        tema = "oscuro" if windows_en_oscuro() else "claro"
    return tema if tema in TEMAS else "claro"


OSCURO_COMPLETO = dict(_CLARO)
OSCURO_COMPLETO.update(OSCURO)
TEMA_ACTUAL = _tema_inicial()
_P, MODO_OSCURO = paleta_de(TEMA_ACTUAL)
C.update(_P)


def _aplicar_tono_de_fondo():
    """Efecto «Mica» (9.3): el fondo del programa toma apenas el color del fondo de pantalla de Windows,
    como hace Windows 11 con sus propias ventanas. Se calcula al abrir. Se apaga en Configuración."""
    try:
        import config
        if not config.cargar().get("mica", True):
            return None
    except Exception:
        pass
    try:
        import windows11
        tono = windows11.tono_de_fondo()
    except Exception:
        tono = None
    if not tono:
        return None
    k = 0.09 if MODO_OSCURO else 0.06
    for clave, f in (("app", 1), ("lienzo", 1), ("barra", .7), ("cuadro", 1.2), ("suave", .8), ("hover", .8),
                     ("panel", .7), ("vidrio", .6)):
        if clave in C:
            C[clave] = mezcla(C[clave], tono, k * f)
    return tono


TONO_FONDO = _aplicar_tono_de_fondo()
# «vidrio esmerilado»: paneles del inicio con un poco del fondo, como una transparencia ligera
C["vidrio"] = mezcla(C["barra"], C["app"], 0.0 if MODO_OSCURO else 0.32)
C["vidrio_borde"] = mezcla(C["borde"], "#FFFFFF", 0.0 if MODO_OSCURO else 0.35)
if GOMA:                                              # La Goma: tarjetas de papel blanco, sin contorno
    C["vidrio"] = C["barra"]
    C["vidrio_borde"] = C["barra"]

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
    "mas": ("\ue712", "⋯"),
    "menu": ("", "☰"), "actualizar": ("", "⇩"), "estrella": ("", "★"), "abrir": ("", "📂"), "guardar": ("", "💾"),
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
        for f in ("Archivo-Regular.ttf", "Archivo-Bold.ttf", "BricolageGrotesque-Bold.ttf"):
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
    global _FAMILIA_TIT
    _FAMILIA_TIT = "Bricolage Grotesque" if (GOMA and "Bricolage Grotesque" in familias) else _FAMILIA
    for nombre in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont"):
        try:
            tkfont.nametofont(nombre).configure(family=_FAMILIA, size=10)
        except tk.TclError:
            pass
    return _FAMILIA


def icono(nombre):
    cod, alt = _ICONOS.get(nombre, ("", "•"))
    return cod if _FUENTE_ICONOS else alt


# tamaño de letra: (nombre, escala)
TAMANOS_TEXTO = {"pequeno": ("Pequeño", 0.9), "normal": ("Normal", 1.0), "grande": ("Grande", 1.15),
                 "muy_grande": ("Muy grande", 1.3)}


def _ajustes_iniciales():
    try:
        import config
        c = config.cargar()
    except Exception:
        c = {}
    tam = os.environ.get("LECTOR_TEXTO") or c.get("tamano_texto", "normal")
    compacta = os.environ.get("LECTOR_COMPACTA", "") == "1" or bool(c.get("vista_compacta", False))
    return (TAMANOS_TEXTO.get(tam, (None, 1.0))[1], bool(c.get("fondo_cuadricula", False)),
            compacta, bool(c.get("animaciones", True)))


ESCALA_TEXTO, FONDO_CUADRICULA, COMPACTA, ANIMAR = _ajustes_iniciales()


def E(n):
    """Espacio entre elementos: en «vista compacta» se reduce para que quepa más sin desplazar."""
    return max(0, round(n * 0.62)) if COMPACTA else n


def fuente_icono(tam=14):
    tam = round(tam * ESCALA_TEXTO)
    return (_FUENTE_ICONOS, tam) if _FUENTE_ICONOS else ("DejaVu Sans", tam - 2)


def F(tam=10, peso="normal"):
    return (_FAMILIA, round(tam * ESCALA_TEXTO), peso)


_FAMILIA_TIT = None


def FT(tam=16):
    """Letra de títulos y números grandes (Bricolage Grotesque en el estilo La Goma)."""
    return (_FAMILIA_TIT or _FAMILIA, round(tam * ESCALA_TEXTO), "bold")


def FM(tam=10, peso="normal"):
    """Letra de caja registradora para el ticket del día (estilo La Goma)."""
    fam = "Consolas" if sys.platform.startswith("win") else "DejaVu Sans Mono"
    return (fam, round(tam * ESCALA_TEXTO), peso)


# ------------------------------------------------------------------ logotipo: goma de borrar
def ruta_marca(nombre):
    """Archivo de la carpeta «marca» (logo oficial de la papelería), junto al programa."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "marca", nombre)


def imagen_logo(alto=22):
    """La goma del logo oficial (roja con funda azul), al alto pedido — devuelve PhotoImage.
    Se escala una sola vez y se guarda: las siguientes veces se carga directo, sin Pillow."""
    cache = os.path.join(os.path.expanduser("~"), ".lector_pdf_plus", "cache", f"logo_{alto}_oficial1.png")
    if os.path.exists(cache):
        try:
            return tk.PhotoImage(file=cache)
        except tk.TclError:
            pass
    from PIL import Image
    im = Image.open(ruta_marca("goma.png"))
    h = round(alto * 1.25)
    im = im.resize((round(im.width * h / im.height), h), Image.LANCZOS)
    try:
        os.makedirs(os.path.dirname(cache), exist_ok=True)
        im.save(cache)
        return tk.PhotoImage(file=cache)
    except (OSError, tk.TclError):
        return foto_de_pil(im)


def imagen_logo_completo(alto=160):
    """Logo completo (goma + «Papelería La Goma» + Iztapalapa · CDMX) para la bienvenida y «Acerca de»."""
    cache = os.path.join(os.path.expanduser("~"), ".lector_pdf_plus", "cache", f"logo_completo_{alto}_1.png")
    if not os.path.exists(cache):
        from PIL import Image
        im = Image.open(ruta_marca("logo_completo.png"))
        im = im.resize((round(im.width * alto / im.height), alto), Image.LANCZOS)
        os.makedirs(os.path.dirname(cache), exist_ok=True)
        im.save(cache)
    return tk.PhotoImage(file=cache)


# ------------------------------------------------------------------ fondo cuadriculado
def foto_de_pix(pix, master=None):
    """Pixmap de PyMuPDF → imagen de Tk. Copiando los puntos directo (Pillow) es ~40 % más rápido que
    pasarlo como texto PPM, y es lo que más tarda al cambiar de página."""
    try:
        from PIL import Image, ImageTk
        modo = {1: "L", 3: "RGB", 4: "RGBA"}[pix.n]
        im = Image.frombuffer(modo, (pix.width, pix.height), pix.samples, "raw", modo, pix.stride, 1)
        return ImageTk.PhotoImage(im, master=master)
    except Exception:
        return tk.PhotoImage(data=pix.tobytes("ppm"), master=master)


def foto_de_pil(im, master=None):
    try:
        from PIL import ImageTk
        return ImageTk.PhotoImage(im, master=master)
    except Exception:
        import io
        import base64
        buf = io.BytesIO()
        im.save(buf, "PNG")
        return tk.PhotoImage(data=base64.b64encode(buf.getvalue()).decode(), master=master)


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
    # tablas (listas de archivos, historial): filas cómodas, encabezado plano, selección rosa goma
    st.configure("Treeview", background=C["campo"], fieldbackground=C["campo"], foreground=C["texto"],
                 rowheight=int(F(11)[1] * 2.6), borderwidth=0, relief="flat", font=F(10))
    st.map("Treeview", background=[("selected", C["goma2"])], foreground=[("selected", C["goma"])])
    st.configure("Treeview.Heading", background=C["campo"], foreground=C["texto2"], font=F(9, "bold"),
                 relief="flat", borderwidth=0, padding=(8, 6), lightcolor=C["campo"], darkcolor=C["campo"],
                 bordercolor=C["borde"])
    st.map("Treeview.Heading", background=[("active", C["hover"])])
    st.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
    st.configure("Grande.TRadiobutton", font=F(12))
    st.configure("Grande.TCheckbutton", font=F(12))
    st.configure("Seg.TRadiobutton", font=F(11, "bold"), padding=(16, 8), background=C["suave"],
                 indicatorsize=0, indicatormargin=0, foreground=C["texto2"])
    st.map("Seg.TRadiobutton", background=[("selected", C["barra"]), ("active", C["hover"])],
           foreground=[("selected", C["goma"])])
    st.layout("Seg.TRadiobutton", [("Radiobutton.padding", {"sticky": "nswe", "children": [
        ("Radiobutton.label", {"sticky": "nswe"})]})])
    try:
        estilo_redondeado(raiz, st)
    except Exception:
        pass                                          # si algo falla, quedan los controles rectos de siempre
    # selector chico (p. ej. Diseño en la ventana de imprimir: 5 opciones en un solo renglón)
    st.layout("SegChico.TRadiobutton", st.layout("Seg.TRadiobutton"))
    st.configure("SegChico.TRadiobutton", font=F(9, "bold"), padding=(9, 5), background=C["suave"],
                 indicatorsize=0, indicatormargin=0, foreground=C["texto2"])
    st.map("SegChico.TRadiobutton", background=[("selected", C["barra"]), ("active", C["hover"])],
           foreground=[("selected", C["goma"])])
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


# ------------------------------------------------------------------ controles redondeados (botones, campos, marcos)
_IMG_TTK = []          # referencias a las imágenes (si no, Tk las borra)


def _png_redondeado(ancho, alto, r, relleno, contorno, grosor=1, fondo=None):
    """PNG con esquinas redondeadas y suavizadas (se dibuja 4 veces más grande y se reduce).
    Las esquinas se «pintan» ya con el color del fondo (imagen opaca): Tk dibuja muchísimo más rápido
    una imagen sin transparencias. Se guarda en la caché: la próxima vez se carga directo, sin Pillow."""
    import hashlib
    fondo = fondo or C["barra"]
    clave = hashlib.md5(f"{ancho}x{alto}r{r}{relleno}{contorno}{grosor}{fondo}v2".encode()).hexdigest()[:16]
    ruta = os.path.join(os.path.expanduser("~"), ".lector_pdf_plus", "cache", "ctl", clave + ".png")
    if os.path.exists(ruta):
        return ruta
    from PIL import Image, ImageDraw
    k = 4
    im = Image.new("RGBA", (ancho * k, alto * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, ancho * k - 1, alto * k - 1), radius=r * k, fill=contorno)
    g = grosor * k
    d.rounded_rectangle((g, g, ancho * k - 1 - g, alto * k - 1 - g), radius=max(1, (r - grosor) * k), fill=relleno)
    im = im.resize((ancho, alto), Image.LANCZOS)
    base = Image.new("RGB", (ancho, alto), fondo)
    base.paste(im, (0, 0), im)
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    base.save(ruta)
    return ruta


def _png_flecha(tam, color, arriba=False, fondo=None):
    """Flechita (chevron) suavizada sobre el color del campo, para listas desplegables y números."""
    import hashlib
    fondo = fondo or C["campo"]
    clave = hashlib.md5(f"flecha{tam}{color}{arriba}{fondo}v2".encode()).hexdigest()[:16]
    ruta = os.path.join(os.path.expanduser("~"), ".lector_pdf_plus", "cache", "ctl", clave + ".png")
    if os.path.exists(ruta):
        return ruta
    from PIL import Image, ImageDraw
    k = 4
    w, h = tam * k, tam * k
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    y1, y2 = (0.62, 0.38) if arriba else (0.38, 0.62)
    d.line([(w * 0.25, h * y1), (w * 0.5, h * y2), (w * 0.75, h * y1)], fill=color, width=int(1.8 * k),
           joint="curve")
    im = im.resize((tam, tam), Image.LANCZOS)
    base = Image.new("RGB", (tam, tam), fondo)
    base.paste(im, (0, 0), im)
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    base.save(ruta)
    return ruta


def _png_pildora(dims, grosor, color, fondo, vertical=True):
    """Barra delgada con puntas redondas (la parte que se arrastra de la barra de desplazamiento)."""
    import hashlib
    ancho, alto = dims
    clave = hashlib.md5(f"pild{ancho}x{alto}{grosor}{color}{fondo}{vertical}v1".encode()).hexdigest()[:16]
    ruta = os.path.join(os.path.expanduser("~"), ".lector_pdf_plus", "cache", "ctl", clave + ".png")
    if os.path.exists(ruta):
        return ruta
    from PIL import Image, ImageDraw
    k = 4
    im = Image.new("RGB", (ancho * k, alto * k), fondo)
    d = ImageDraw.Draw(im)
    if vertical:
        x0 = (ancho - grosor) / 2 * k
        d.rounded_rectangle((x0, 1 * k, x0 + grosor * k, alto * k - 1 * k), radius=grosor * k / 2, fill=color)
    else:
        y0 = (alto - grosor) / 2 * k
        d.rounded_rectangle((1 * k, y0, ancho * k - 1 * k, y0 + grosor * k), radius=grosor * k / 2, fill=color)
    im = im.resize((ancho, alto), Image.LANCZOS)
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    im.save(ruta)
    return ruta


def _foto(raiz, *args, **kw):
    img = tk.PhotoImage(master=raiz, file=_png_redondeado(*args, **kw))
    _IMG_TTK.append(img)
    return img


def estilo_redondeado(raiz, st):
    """Botones, campos de texto, listas desplegables y marcos con esquinas redondeadas en TODAS las ventanas."""
    esc = max(1.0, raiz.winfo_fpixels("1i") / 96)
    r = round(RADIO_CH * esc)
    n = 2 * r + 6
    b = r + 2                                         # borde que no se estira (las esquinas)

    # imágenes grandes: el centro se repite poco al estirarse (Tk lo dibuja en mosaico), así es rápido
    W, H = round(220 * esc), round(52 * esc)

    def imgs(pares, grosor=1, fondo=None):
        return [_foto(raiz, W, H, r, rel, con, grosor, fondo) for rel, con in pares]

    # --- botones normales y principales
    normal, activo, presion, apagado = imgs([(C["suave"], C["borde"]), (C["hover"], mezcla(C["borde"], C["texto"], 0.15)),
                                             (C["borde"], C["borde"]), (C["suave"], C["suave"])])
    enfoque = _foto(raiz, W, H, r, C["suave"], C["goma"], 2, None)        # al llegar con la tecla Tab
    st.element_create("Redondo.border", "image", normal, ("disabled", apagado), ("pressed", presion),
                      ("active", activo), ("focus", enfoque), border=b, sticky="nsew", width=2 * b + 2, height=2 * b + 2, padding=(2, 1))
    st.layout("TButton", [("Redondo.border", {"sticky": "nsew", "children": [
        ("Button.padding", {"sticky": "nsew", "children": [("Button.label", {"sticky": "nsew"})]})]})])
    st.configure("TButton", background=C["barra"])       # color de las esquinas = el de la ventana
    st.map("TButton", background=[])
    a_n, a_a, a_p, a_d = imgs([(C["goma"], C["goma"]), (C["goma_hover"], C["goma_hover"]),
                               (C["goma_press"], C["goma_press"]), (C["zona_borde"], C["zona_borde"])])
    anillo = mezcla(C["goma"], C["texto"], 0.55)       # contorno visible sobre el botón de color
    a_f = _foto(raiz, W, H, r, C["goma"], anillo, 2, None)
    st.element_create("RedondoAcento.border", "image", a_n, ("disabled", a_d), ("pressed", a_p),
                      ("active", a_a), ("focus", a_f), border=b, sticky="nsew", width=2 * b + 2, height=2 * b + 2, padding=(2, 1))
    st.layout("Accent.TButton", [("RedondoAcento.border", {"sticky": "nsew", "children": [
        ("Button.padding", {"sticky": "nsew", "children": [("Button.label", {"sticky": "nsew"})]})]})])
    st.configure("Accent.TButton", background=C["barra"])
    st.map("Accent.TButton", background=[])

    # --- campos: texto, listas desplegables y números
    f_n, f_f, f_d = imgs([(C["campo"], C["borde"]), (C["campo"], C["goma"]), (C["suave"], C["borde"])])
    f_f2 = _foto(raiz, W, H, r, C["campo"], C["goma"], 2, None)
    st.element_create("Campo.field", "image", f_n, ("disabled", f_d), ("focus", f_f2), ("hover", f_f),
                      border=b, sticky="nsew", width=2 * b + 2, height=2 * b + 2, padding=(r // 2 + 2, 2))
    st.layout("TEntry", [("Campo.field", {"sticky": "nsew", "children": [
        ("Entry.padding", {"sticky": "nsew", "children": [("Entry.textarea", {"sticky": "nsew"})]})]})])
    ft = round(16 * esc)
    abajo = tk.PhotoImage(master=raiz, file=_png_flecha(ft, C["texto2"]))
    arriba_ = tk.PhotoImage(master=raiz, file=_png_flecha(round(12 * esc), C["texto2"], arriba=True))
    abajo_ch = tk.PhotoImage(master=raiz, file=_png_flecha(round(12 * esc), C["texto2"]))
    _IMG_TTK.extend([abajo, arriba_, abajo_ch])
    st.element_create("Campo.flecha", "image", abajo, sticky="", padding=(4, 0))
    st.element_create("Campo.uparrow", "image", arriba_, sticky="")
    st.element_create("Campo.downarrow", "image", abajo_ch, sticky="")
    st.layout("TCombobox", [("Campo.field", {"sticky": "nsew", "children": [
        ("Campo.flecha", {"side": "right", "sticky": "ns"}),
        ("Combobox.padding", {"sticky": "nsew", "children": [("Combobox.textarea", {"sticky": "nsew"})]})]})])
    st.configure("TCombobox", background=C["barra"], padding=(2, 4))
    st.map("TCombobox", background=[])
    st.configure("TEntry", padding=(2, 4))
    st.layout("TSpinbox", [("Campo.field", {"sticky": "nsew", "children": [
        ("null", {"side": "right", "sticky": "ns", "children": [
            ("Campo.uparrow", {"side": "top", "sticky": "e"}),
            ("Campo.downarrow", {"side": "bottom", "sticky": "e"})]}),
        ("Spinbox.padding", {"sticky": "nsew", "children": [("Spinbox.textarea", {"sticky": "nsew"})]})]})])
    st.configure("TSpinbox", background=C["barra"], padding=(2, 4))

    # botones sobre el fondo de la ventana principal (no sobre una tarjeta): esquinas del color del fondo
    pares_b = [(C["suave"], C["borde"]), (C["hover"], mezcla(C["borde"], C["texto"], 0.15)),
               (C["borde"], C["borde"]), (C["suave"], C["suave"])]
    n2, ac2, pr2, ap2 = imgs(pares_b, fondo=C["app"])
    fo2 = _foto(raiz, W, H, r, C["suave"], C["goma"], 2, C["app"])
    st.element_create("RedondoApp.border", "image", n2, ("disabled", ap2), ("pressed", pr2), ("active", ac2),
                      ("focus", fo2), border=b, sticky="nsew", width=2 * b + 2, height=2 * b + 2, padding=(2, 1))
    st.layout("App.TButton", [("RedondoApp.border", {"sticky": "nsew", "children": [
        ("Button.padding", {"sticky": "nsew", "children": [("Button.label", {"sticky": "nsew"})]})]})])
    pares_a = [(C["goma"], C["goma"]), (C["goma_hover"], C["goma_hover"]), (C["goma_press"], C["goma_press"]),
               (C["zona_borde"], C["zona_borde"])]
    n3, ac3, pr3, ap3 = imgs(pares_a, fondo=C["app"])
    fo3 = _foto(raiz, W, H, r, C["goma"], anillo, 2, C["app"])
    st.element_create("RedondoAppAcento.border", "image", n3, ("disabled", ap3), ("pressed", pr3),
                      ("active", ac3), ("focus", fo3), border=b, sticky="nsew", width=2 * b + 2, height=2 * b + 2, padding=(2, 1))
    st.layout("App.Accent.TButton", [("RedondoAppAcento.border", {"sticky": "nsew", "children": [
        ("Button.padding", {"sticky": "nsew", "children": [("Button.label", {"sticky": "nsew"})]})]})])
    for estilo in ("App.TButton", "App.Accent.TButton"):
        st.configure(estilo, background=C["app"])
        st.map(estilo, background=[])

    # --- marcos con título (secciones de la ventana de imprimir, etc.)
    marco = _foto(raiz, round(420 * esc), round(200 * esc), round(RADIO_MED * esc), C["barra"], C["borde"])
    st.element_create("Marco.border", "image", marco, border=r + 6, sticky="nsew", width=2 * r + 14, height=2 * r + 14, padding=(4, 3))
    st.layout("TLabelframe", [("Marco.border", {"sticky": "nsew"})])

    # --- barras de desplazamiento delgadas y redondeadas (se engrosan un poco al pasar el mouse)
    ancho_sb = round(12 * esc)
    for o in ("Vertical", "Horizontal"):
        vert = o == "Vertical"
        largo = round(60 * esc)
        dims = (ancho_sb, largo) if vert else (largo, ancho_sb)
        normal_sb = tk.PhotoImage(master=raiz, file=_png_pildora(dims, round(5 * esc), C["scroll"], C["app"], vert))
        activo_sb = tk.PhotoImage(master=raiz, file=_png_pildora(dims, round(8 * esc), C["scroll_hover"], C["app"],
                                                                vert))
        _IMG_TTK.extend([normal_sb, activo_sb])
        borde_sb = (0, ancho_sb // 2 + 1) if vert else (ancho_sb // 2 + 1, 0)
        st.element_create(f"Fina.{o}.Scrollbar.thumb", "image", normal_sb, ("active", activo_sb),
                          ("pressed", activo_sb), border=borde_sb, sticky="nswe",
                          width=ancho_sb if vert else ancho_sb + 2, height=ancho_sb + 2 if vert else ancho_sb)
        st.layout(f"{o}.TScrollbar", [(f"{o}.Scrollbar.trough", {"sticky": "ns" if vert else "we", "children": [
            (f"Fina.{o}.Scrollbar.thumb", {"expand": "1", "sticky": "nswe"})]})])
        st.configure(f"{o}.TScrollbar", troughcolor=C["app"], bordercolor=C["app"], lightcolor=C["app"],
                     darkcolor=C["app"], width=ancho_sb, arrowsize=0)

    # --- selector «Sencillo / Todas las opciones»: la opción elegida es una píldora
    s_n, s_sel, s_hov = imgs([(C["suave"], C["suave"]), (C["barra"], C["borde"]), (C["hover"], C["hover"])],
                             fondo=C["suave"])
    st.element_create("Pildora.border", "image", s_n, ("selected", s_sel), ("active", s_hov), border=b,
                      sticky="nsew", padding=(1, 1), width=2 * b + 2, height=2 * b + 2)
    st.layout("Seg.TRadiobutton", [("Pildora.border", {"sticky": "nsew", "children": [
        ("Radiobutton.padding", {"sticky": "nswe", "children": [("Radiobutton.label", {"sticky": "nswe"})]})]})])


# ------------------------------------------------------------------ widgets
class Tooltip:
    def __init__(self, w, texto, lado="abajo"):
        self.w, self.texto, self.lado, self.win, self._id = w, texto, lado, None, None
        w.bind("<Enter>", self._programar, add="+")
        w.bind("<Leave>", self._ocultar, add="+")
        w.bind("<ButtonPress>", self._ocultar, add="+")
        w.bind("<Unmap>", self._ocultar, add="+")
        w.bind("<Destroy>", self._ocultar, add="+")

    def _programar(self, _):
        if self._id:
            self.w.after_cancel(self._id)
        self._id = self.w.after(450, self._mostrar)

    def _encima(self):
        """¿El mouse sigue sobre el widget (o algo dentro de él) y el widget se ve?"""
        try:
            if not self.w.winfo_viewable():
                return False
            px, py = self.w.winfo_pointerxy()
            x, y = self.w.winfo_rootx(), self.w.winfo_rooty()
            return x <= px < x + self.w.winfo_width() and y <= py < y + self.w.winfo_height()
        except tk.TclError:
            return False

    def _vigilar(self):
        """Si el widget desaparece sin «Leave» (cambio de vista, se cerró el documento…) se quita el globo."""
        if not self.win:
            return
        if not self._encima():
            self._ocultar()
            return
        self.w.after(300, self._vigilar)

    def _mostrar(self):
        self._id = None
        if self.win or not self.texto or not self._encima():
            return
        x, y = self.w.winfo_rootx(), self.w.winfo_rooty()
        self.win = tk.Toplevel(self.w)
        self.win.wm_overrideredirect(True)
        try:
            self.win.attributes("-topmost", True)
        except tk.TclError:
            pass
        tk.Label(self.win, text=self.texto, bg=C["toast"], fg="white", font=F(9), padx=9, pady=5,
                 wraplength=round(330 * ESCALA_TEXTO), justify="left").pack()
        self.win.update_idletasks()
        ww, wh = self.win.winfo_width(), self.win.winfo_height()
        W, H = self.w.winfo_width(), self.w.winfo_height()
        pos = {"derecha": (x + W + 6, y + (H - wh) // 2), "izquierda": (x - ww - 6, y + (H - wh) // 2),
               "arriba": (x + (W - ww) // 2, y - wh - 6)}.get(self.lado, (x + (W - ww) // 2, y + H + 6))
        self.win.geometry(f"+{pos[0]}+{pos[1]}")
        self.w.after(300, self._vigilar)

    def _ocultar(self, _=None):
        if self._id:
            try:
                self.w.after_cancel(self._id)
            except tk.TclError:
                pass
            self._id = None
        if self.win:
            try:
                self.win.destroy()
            except tk.TclError:
                pass
            self.win = None


class BotonIcono:
    """Botón plano con ícono (y texto opcional). Al pasar el mouse o estar activo se resalta con una
    forma de esquinas suaves (estilo Windows 11), no con un cuadro recto.
    Se usa como un widget: .pack/.grid/.place/.destroy pasan al panel redondeado de adentro."""

    def __init__(self, padre, nombre_icono, comando=None, tip=None, texto=None, tam=14, bg=None,
                 lado_tip="abajo", fg=None, padx=8, pady=6, vertical=False):
        self.bg = bg or padre.cget("bg")
        self.fg = fg or C["texto2"]
        radio = RADIO_MED if vertical else RADIO_CH
        g = 2 + int(radio * 0.35)                        # lo que ya agrega la esquina del panel
        self.panel = Panel(padre, bg=self.bg, radio=radio, padx=max(0, padx - g + 2),
                           pady=max(0, pady - g + 2), sombra=False, borde=False, cursor="hand2")
        c = self.panel.cuerpo
        self.activo, self.habilitado, self.comando = False, True, comando
        self.ico = tk.Label(c, text=icono(nombre_icono), font=fuente_icono(tam), bg=self.bg, fg=self.fg)
        self.ico.pack(side="top" if vertical else "left")
        self.txt = None
        if texto:
            if vertical:                     # ícono arriba y su nombre abajo (riel de herramientas)
                self.txt = tk.Label(c, text=texto, font=F(8), bg=self.bg, fg=self.fg)
                self.txt.pack(side="top", pady=(1, 0))
            else:
                self.txt = tk.Label(c, text=texto, font=F(10, "bold"), bg=self.bg, fg=self.fg)
                self.txt.pack(side="left", padx=(7, 0))
        for w in self._hijos():
            w.bind("<Button-1>", self._clic)
            w.bind("<Enter>", self._entra)
            w.bind("<Leave>", self._sale)
        if tip:
            Tooltip(self.panel, tip, lado_tip)

    # se comporta como widget
    def __getattr__(self, nombre):
        panel = self.__dict__.get("panel")
        if panel is None:
            raise AttributeError(nombre)
        return getattr(panel, nombre)

    def __str__(self):
        return str(self.panel)

    def _hijos(self):
        return [self.panel, self.panel.cuerpo, self.ico] + ([self.txt] if self.txt else [])

    def _pintar(self, bg, fg=None):
        self.panel.configure_fondo(bg)
        if fg:
            for h in (self.ico, self.txt):
                if h is not None:
                    h.configure(fg=fg)

    def _clic(self, _):
        if self.habilitado and self.comando:
            self.comando()

    def _entra(self, _):
        if self.habilitado and not self.activo:
            self._pintar(C["hover"], C["texto"])

    def _sale(self, e):
        x, y = self.panel.winfo_pointerxy()
        if self.panel.winfo_containing(x, y) in self._hijos():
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


class BotonBuscar(tk.Canvas):
    """Píldora «¿Qué quieres hacer?  Ctrl K» de la barra de arriba: abre el buscador de acciones."""

    def __init__(self, padre, comando, texto="¿Qué quieres hacer?", ancho=270):
        fondo = padre.cget("bg")
        self.fuente = tkfont.Font(family=_FAMILIA, size=round(10 * ESCALA_TEXTO))
        self.fk = tkfont.Font(family=_FAMILIA, size=round(8 * ESCALA_TEXTO), weight="bold")
        h = self.fuente.metrics("linespace") + 18
        w = round(ancho * ESCALA_TEXTO)
        super().__init__(padre, width=w, height=h, bg=fondo, highlightthickness=0, bd=0, cursor="hand2")
        self.texto, self.comando = texto, comando
        self._pintar(C["suave"])
        self.bind("<Button-1>", lambda e: comando())
        self.bind("<Enter>", lambda e: self._pintar(C["hover"]))
        self.bind("<Leave>", lambda e: self._pintar(C["suave"]))

    def _pintar(self, relleno):
        self.delete("all")
        w, h = int(self.cget("width")), int(self.cget("height"))
        rect_redondeado(self, 0, 0, w, h, PILDORA, fill=relleno, outline="")
        self.create_text(16, h / 2, text=icono("buscar"), font=fuente_icono(10), fill=C["texto2"], anchor="w")
        self.create_text(40, h / 2, text=self.texto, font=self.fuente, fill=C["texto2"], anchor="w")
        self.create_text(w - 16, h / 2, text="Ctrl K", font=self.fk, fill=C["texto3"], anchor="e")


class Info(tk.Canvas):
    """Circulito «i»: al pasar el mouse muestra la explicación (en lugar de un párrafo fijo que ocupa lugar)."""

    def __init__(self, padre, texto, lado="derecha"):
        try:
            fondo = padre.cget("bg")
        except tk.TclError:
            fondo = C["barra"]
        d = round(16 * ESCALA_TEXTO)
        super().__init__(padre, width=d + 2, height=d + 2, bg=fondo, highlightthickness=0, bd=0, cursor="question_arrow")
        self.create_oval(1, 1, d, d, fill=C["suave"], outline=C["borde"])
        self.create_text(d / 2 + 0.5, d / 2 + 0.5, text="i", fill=C["texto2"],
                         font=(_FAMILIA, max(7, round(8 * ESCALA_TEXTO)), "bold"))
        Tooltip(self, texto, lado)


class Pildora(tk.Canvas):
    """Etiqueta en forma de píldora (bordes totalmente redondos): «✓ Impreso», «+3 ▾», teclas F2…"""

    def __init__(self, padre, texto, fg=None, bg=None, tam=8, padx=8, pady=2, cursor="", comando=None):
        try:
            fondo = padre.cget("bg")
        except tk.TclError:
            fondo = C["barra"]
        self.fuente = tkfont.Font(family=_FAMILIA, size=round(tam * ESCALA_TEXTO), weight="bold")
        self.padx, self.pady = padx, pady
        self.fg, self.relleno = fg or C["texto2"], bg or C["suave"]
        super().__init__(padre, bg=fondo, highlightthickness=0, bd=0, cursor=cursor)
        self.texto(texto)
        if comando:
            self.bind("<Button-1>", lambda e: comando())

    def texto(self, t):
        self._t = t
        w = self.fuente.measure(t) + 2 * self.padx
        h = self.fuente.metrics("linespace") + 2 * self.pady
        self.configure(width=w, height=h)
        self.delete("all")
        rect_redondeado(self, 0, 0, w, h, PILDORA, fill=self.relleno, outline="")
        self.create_text(w / 2, h / 2, text=t, font=self.fuente, fill=self.fg)

    def colores(self, fg=None, bg=None):
        self.fg, self.relleno = fg or self.fg, bg or self.relleno
        self.texto(self._t)


class BotonPrimario(tk.Canvas):
    """Botón redondeado: rosa goma (principal) o papel (secundario)."""

    def __init__(self, padre, texto, comando, secundario=False, tam=11, radio=8, padx=20, pady=9, azul=False):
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
        if r >= PILDORA:
            return rect_redondeado(self, x1, y1, x2, y2, r, **kw)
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
        self.frame = Panel(raiz, bg=C["toast"], borde=False, sombra=True, radio=PILDORA, padx=20, pady=11)
        c = self.frame.cuerpo
        self.ico = tk.Label(c, bg=C["toast"], fg="#4FD197", font=fuente_icono(12))
        self.ico.pack(side="left", padx=(0, 10))
        self.lbl = tk.Label(c, bg=C["toast"], fg="white", font=F(10), wraplength=520, justify="left")
        self.lbl.pack(side="left")
        self._id = None
        self._anim = None
        self.fondo = None                 # función(frame) → color de lo que tiene detrás

    def mostrar(self, texto, tipo="ok", ms=3200):
        colores = {"ok": ("check", "#4FD197"), "info": ("ayuda", "#7EA0FF"), "error": ("cerrar", "#FF7070")}
        n, col = colores.get(tipo, colores["info"])
        self.ico.configure(text=icono(n), fg=col)
        self.lbl.configure(text=texto[2:] if texto.startswith("✓ ") else texto)   # el ícono ya es la palomita
        self.frame.configure(bg=self.raiz.cget("bg"))
        self.frame._ultimo = None
        self.frame.reajustar()                        # que el aviso mida lo que mide el texto nuevo
        if self._anim:
            self.raiz.after_cancel(self._anim)
        self._deslizar(-40, -86)
        self.frame.tk.call("raise", self.frame._w)        # (en un Canvas, .lift() sube dibujos, no la ventana)
        if self._id:
            self.raiz.after_cancel(self._id)
        self._id = self.raiz.after(ms, self.ocultar)

    def _deslizar(self, y, destino, paso=0):
        if not ANIMAR:
            y = destino
        self.frame.place(relx=0.5, rely=1.0, y=y, anchor="s")
        if y > destino:
            self._anim = self.raiz.after(14, lambda: self._deslizar(max(destino, y - 9), destino, paso + 1))
        else:
            self._anim = None
            fondo = getattr(self, "fondo", None)          # lo que queda detrás (hoja blanca o mesa)
            if fondo:
                self.raiz.update_idletasks()
                try:
                    self.frame.fondo_detras(fondo(self.frame))
                except Exception:
                    pass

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
def _salir_de(panel, e):
    """Baja la tarjeta solo si el mouse de verdad salió de ella (no al pasar de un hijo a otro)."""
    def revisar():
        try:
            x, y = panel.winfo_pointerxy()
            w = panel.winfo_containing(x, y)
        except (tk.TclError, KeyError):
            w = None
        while w is not None and w is not panel:
            w = getattr(w, "master", None)
        if w is None:
            panel.elevar(None)
    panel.after(10, revisar)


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
        p.icono_cv = cv                       # aquí se dibujan los adornos de temporada (gorrito…)
        if tecla:
            k = tk.Canvas(arriba, width=40, height=20, bg=p.bg_panel, highlightthickness=0)
            k.pack(side="right", anchor="n")
            rect_redondeado(k, 1, 1, 39, 19, PILDORA, fill=C["suave"], outline="")
            k.create_text(20, 10, text=tecla, fill=C["texto2"], font=F(8, "bold"))
        t = tk.Label(c, text=titulo, font=F(11, "bold"), bg=p.bg_panel, fg=C["texto"], anchor="w", width=1,
                     justify="left")
        t.pack(fill="x", pady=(E(10), 0))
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
            w.bind("<Enter>", lambda e: p.elevar(fuerte))
            w.bind("<Leave>", lambda e: _salir_de(p, e))
        return p


class Ticket(tk.Frame):
    """Panel blanco con forma de ticket: renglones, líneas punteadas y borde troquelado abajo."""

    def __init__(self, padre, ancho=300, **kw):
        super().__init__(padre, bg=padre["bg"], **kw)
        self.cuerpo = tk.Frame(self, bg=C["campo"], padx=E(20), pady=E(16), highlightthickness=0)
        self.cuerpo.pack(fill="x")
        self.dientes = tk.Canvas(self, height=10, width=1, bg=padre["bg"], highlightthickness=0)
        self.dientes.pack(fill="x")
        self.dientes.bind("<Configure>", self._troquel)

    @staticmethod
    def _f(tam, peso="normal"):
        """Estilo La Goma: letra de caja registradora, como un ticket de verdad."""
        return FM(tam, peso) if GOMA else F(tam, peso)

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
        tk.Label(self.cuerpo, text=texto, bg=C["campo"], fg=C["texto"], font=self._f(12, "bold"),
                 anchor="center").pack(fill="x")
        if sub:
            tk.Label(self.cuerpo, text=sub, bg=C["campo"], fg=C["texto2"], font=self._f(9),
                     anchor="center").pack(fill="x")

    def linea(self):
        c = tk.Canvas(self.cuerpo, height=12, width=1, bg=C["campo"], highlightthickness=0)
        c.pack(fill="x")
        c.bind("<Configure>", lambda e: (c.delete("all"),
                                         c.create_line(0, 6, e.width, 6, fill=C["texto3"], dash=(3, 3))))

    def renglon(self, izq, der, fuerte=False, color=None):
        f = tk.Frame(self.cuerpo, bg=C["campo"])
        f.pack(fill="x", pady=1)
        fuente = self._f(11, "bold") if fuerte else self._f(10)
        tk.Label(f, text=izq, bg=C["campo"], fg=C["texto2"] if not fuerte else C["texto"], font=fuente,
                 anchor="w").pack(side="left")
        tk.Label(f, text=der, bg=C["campo"], fg=color or C["texto"], font=fuente, anchor="e").pack(side="right")
        return f

    def texto(self, t, color=None, tam=9):
        tk.Label(self.cuerpo, text=t, bg=C["campo"], fg=color or C["texto2"], font=self._f(tam), anchor="w",
                 justify="left", wraplength=260).pack(fill="x")

    def numero_grande(self, n, texto):
        """El dato principal del día, grande, para verlo de lejos."""
        f = tk.Frame(self.cuerpo, bg=C["campo"])
        f.pack(fill="x", pady=(4, 2))
        tk.Label(f, text=f"{n:,}".replace(",", " "), bg=C["campo"], fg=C["goma"],
                 font=FT(40) if GOMA else F(34, "bold")).pack(side="left")
        tk.Label(f, text=texto, bg=C["campo"], fg=C["texto2"], font=self._f(10), justify="left",
                 wraplength=110).pack(side="left", padx=(10, 0), pady=(12, 0))

    def barra_color(self, color, bn):
        """Barra partida: cuánto fue a color y cuánto en blanco y negro."""
        cv = tk.Canvas(self.cuerpo, height=34, bg=C["campo"], highlightthickness=0)
        cv.pack(fill="x", pady=(2, 4))

        def dibujar(e=None):
            cv.delete("all")
            w = max(cv.winfo_width(), 40)
            total = color + bn
            rect_redondeado(cv, 0, 4, w, 14, 5, fill=C["suave"], outline="")
            if total:
                xc = max(10 if color else 0, w * color / total)
                if color:
                    rect_redondeado(cv, 0, 4, max(10, xc), 14, 5, fill=C["goma"], outline="")
                if bn:
                    rect_redondeado(cv, min(xc, w - 10), 4, w, 14, 5, fill=C["texto2"], outline="")
            cv.create_text(0, 26, text=f"● Color {color}", anchor="w", fill=C["goma"], font=F(8, "bold"))
            cv.create_text(w, 26, text=f"B/N {bn} ●", anchor="e", fill=C["texto2"], font=F(8, "bold"))
        cv.bind("<Configure>", dibujar)

    def grafica_horas(self, por_hora):
        """Mini gráfica de hojas por hora (de 8 a 21 h, o las horas en que hubo trabajo)."""
        datos = {int(h): int(n) for h, n in (por_hora or {}).items() if str(h).isdigit()}
        horas = list(range(min([8] + list(datos)), max([21] + list(datos)) + 1))
        cv = tk.Canvas(self.cuerpo, height=74, bg=C["campo"], highlightthickness=0)
        cv.pack(fill="x", pady=(2, 0))
        import time as _t
        ahora = _t.localtime().tm_hour

        def dibujar(e=None):
            cv.delete("all")
            w = max(cv.winfo_width(), 60)
            alto, base = 46, 54
            maximo = max(datos.values(), default=0) or 1
            paso = w / len(horas)
            ancho = max(3, paso * 0.62)
            for k, h in enumerate(horas):
                n = datos.get(h, 0)
                x = k * paso + (paso - ancho) / 2
                alto_b = max(3, alto * n / maximo) if n else 3
                col = C["goma"] if h == ahora else (mezcla(C["goma"], C["campo"], 0.45) if n else C["suave"])
                rect_redondeado(cv, x, base - alto_b, x + ancho, base, min(3, ancho / 2), fill=col, outline="")
                if h % 3 == 0 or h == ahora:
                    cv.create_text(x + ancho / 2, base + 10, text=f"{h}", fill=C["goma"] if h == ahora
                                   else C["texto3"], font=F(7, "bold" if h == ahora else "normal"))
            if not datos:
                cv.create_text(w / 2, base - alto / 2, text="Aquí verás tus horas con más trabajo",
                               fill=C["texto3"], font=F(8))
        cv.bind("<Configure>", dibujar)

    def enlace(self, t, comando):
        l = tk.Label(self.cuerpo, text=t, bg=C["campo"], fg=C["azul"], font=F(9, "bold"), cursor="hand2",
                     anchor="w")
        l.pack(fill="x", pady=(6, 0))
        l.bind("<Button-1>", lambda e: comando())


# ------------------------------------------------------------------ estética: paneles redondeados
# Solo TRES tamaños de esquina en todo el programa (antes había 8, 10, 12, 14, 16, 18, 24 y 26):
RADIO_CH = 8          # chico: botones, campos, listas, casillas
RADIO_MED = 14        # mediano: tarjetas, filas de configuración, miniatura elegida, ticket, recientes
RADIO_GR = 22         # grande: paneles grandes (inicio, configuración, vista previa, bienvenida)
PILDORA = 999         # totalmente redondo (se ajusta a la mitad del alto): pestañas, etiquetas, avisos
RADIO = RADIO_MED


def _puntos_redondeados(x1, y1, x2, y2, r):
    r = max(1, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    return [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2,
            x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]


def _puntos_pildora(x1, y1, x2, y2):
    """Contorno de una píldora de verdad: dos medios círculos unidos (el polígono «suave» de las esquinas
    normales se queda corto y parece un rectángulo redondeado)."""
    import math
    w, h = x2 - x1, y2 - y1
    pts = []
    if w >= h:
        r = h / 2
        for cx, a0 in ((x2 - r, -90), (x1 + r, 90)):
            for k in range(13):
                a = math.radians(a0 + 15 * k)
                pts += [cx + r * math.cos(a), y1 + r + r * math.sin(a)]
    else:
        r = w / 2
        for cy, a0 in ((y2 - r, 0), (y1 + r, 180)):
            for k in range(13):
                a = math.radians(a0 + 15 * k)
                pts += [x1 + r + r * math.cos(a), cy + r * math.sin(a)]
    return pts


def rect_redondeado(cv, x1, y1, x2, y2, r=RADIO, **kw):
    if r >= PILDORA and x2 - x1 > 2 and y2 - y1 > 2:
        return cv.create_polygon(_puntos_pildora(x1, y1, x2, y2), **kw)
    return cv.create_polygon(_puntos_redondeados(x1, y1, x2, y2, r), smooth=True, **kw)


def vidrio(fondo_padre=None):
    """Color de «vidrio esmerilado»: el blanco del panel con un poco del fondo que tiene detrás."""
    return mezcla(C["barra"], fondo_padre or C["app"], 0.10 if not MODO_OSCURO else 0.0)


class Panel(tk.Canvas):
    """Tarjeta con esquinas redondeadas, sombra suave y fondo tipo vidrio. Lo de adentro va en .cuerpo.
    Se usa igual que un Frame: Panel(padre).pack(...); widgets dentro de panel.cuerpo."""

    def __init__(self, padre, bg=None, radio=RADIO, padx=16, pady=14, sombra=True, borde=True, llenar=False,
                 cursor="", **kw):
        try:
            fondo = padre.cget("bg")
        except tk.TclError:                           # padre ttk (no tiene «bg»): el fondo de las ventanas
            fondo = C["barra"]
        padx, pady = E(padx), E(pady)
        radio = max(1, radio)
        g0 = 2 + int(min(radio, 24) * 0.35)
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
        self._win = self.create_window(self._m + int(min(radio, 24) * 0.35), self._m + int(min(radio, 24) * 0.35),
                                       window=self.cuerpo, anchor="nw")
        self._ultimo = None
        self._ancho_item = None
        self._id_dib = None
        self.bind("<Configure>", self._pedir_dibujo)
        self.cuerpo.bind("<Configure>", self._ajustar, add="+")
        self.after_idle(self._ajustar)

    # En un Canvas, lift/lower mueven dibujos; aquí deben subir/bajar la tarjeta completa (paneles flotantes)
    def lift(self, *args):
        tk.Misc.tkraise(self, *args)

    def lower(self, *args):
        tk.Misc.lower(self, *args)

    def _hueco(self):
        """Espacio entre el borde del lienzo y el contenido (margen + parte de la esquina redonda)."""
        return self._m + int(min(self.radio, 24) * 0.35)

    def _ajustar(self, _=None):
        g = self._hueco()
        alto = self.cuerpo.winfo_reqheight() + 2 * g + self.sombra + 1
        ancho = self.cuerpo.winfo_reqwidth() + 2 * g
        if not self.llenar and abs(int(self.cget("height")) - alto) > 1:
            self.configure(height=alto)
        if abs(int(self.cget("width")) - ancho) > 1:    # ancho pedido = lo que mide el contenido
            self.configure(width=ancho)

    def _pedir_dibujo(self, e=None):
        """Al acomodarse la ventana llegan varios avisos de tamaño seguidos: se dibuja una sola vez,
        con el tamaño final (antes se dibujaba en cada aviso)."""
        if self._id_dib is None:
            self._id_dib = self.after_idle(self._dibujar_pendiente)

    def _dibujar_pendiente(self):
        self._id_dib = None
        self._redibujar()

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
        fuerza = (0.035 if not MODO_OSCURO else 0.12) * (1 + 1.6 * getattr(self, "_elev", 0.0))
        for i in range(s, 0, -1):                     # sombra suave hacia abajo (más marcada si está «elevada»)
            rect_redondeado(self, m, m + i, w - m, h - s + i - 1, self.radio + 1,
                            fill=mezcla(fondo, "#000000", min(0.5, fuerza * (1.25 if i == 1 else 1))), outline="",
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

    def fondo_detras(self, color):
        """Color de lo que queda detrás de la tarjeta (sus esquinas y su sombra se pintan de ese color)."""
        if self.cget("bg") != color:
            self.configure(bg=color)
            self._ultimo = None
            self._pedir_dibujo()

    def configure_fondo(self, color):
        """Cambia el color de la tarjeta (y de lo que está directo adentro con el mismo fondo)."""
        anterior, self.bg_panel = self.bg_panel, color
        for w in [self.cuerpo] + list(self.cuerpo.winfo_children()):
            try:
                if w.cget("bg") == anterior:
                    w.configure(bg=color)
            except tk.TclError:
                pass
        if self.borde_base == anterior:
            self.borde_base = color
        self._ultimo = None
        self._redibujar()

    def resaltar(self, color=None, grosor=2):
        """Cambia el contorno (por ejemplo al pasar el mouse)."""
        self.color_borde, self.grosor = (color, grosor) if color else (self.borde_base, 1)
        self._ultimo = None
        self._redibujar()

    def elevar(self, color=None):
        """Al pasar el mouse: la tarjeta «se levanta» (sombra más marcada) y toma el color de su categoría.
        La animación son 3 cuadros cortos: no le pesa a la computadora."""
        arriba = color is not None
        if getattr(self, "_arriba", False) == arriba:
            return
        self._arriba = arriba
        if getattr(self, "_anim_id", None):
            self.after_cancel(self._anim_id)
            self._anim_id = None
        destino = 1.0 if arriba else 0.0
        if color:
            self._color_elev = color
        pasos = [destino] if not ANIMAR else [getattr(self, "_elev", 0.0) + (destino - getattr(self, "_elev", 0.0))
                                                * k / 3 for k in (1, 2, 3)]

        def paso(i=0):
            self._elev = pasos[i]
            col = getattr(self, "_color_elev", C["goma"])
            self.color_borde = mezcla(self.borde_base, col, self._elev) if self._elev > 0.02 else self.borde_base
            self.grosor = 2 if self._elev > 0.5 else 1
            self._ultimo = None
            self._redibujar()
            if i + 1 < len(pasos):
                self._anim_id = self.after(16, lambda: paso(i + 1))
            else:
                self._anim_id = None
        paso()

    def reajustar(self):
        """Vuelve a medir el contenido (p. ej. si cambió un texto y ahora es más largo)."""
        self.cuerpo.update_idletasks()
        self._ancho_item = None
        self.itemconfigure(self._win, width=self.cuerpo.winfo_reqwidth())
        self._ajustar()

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
        try:                                          # barra de título del mismo color que el programa
            import windows11
            if win is getattr(win, "_root", lambda: None)():
                windows11.barra_titulo(win, C["app"], C["texto"])
            else:
                windows11.barra_titulo(win, C.get("barra", C["app"]), C["texto"])
        except Exception:
            pass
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


# ------------------------------------------------------------------ barras de progreso que avanzan suave
def progreso_suave(barra, valor, pasos=5):
    """En lugar de saltar, la barra llega al nuevo valor en unos cuantos cuadros (≈80 ms)."""
    try:
        actual = float(barra["value"])
    except (tk.TclError, ValueError):
        actual = 0.0
    if getattr(barra, "_anim_prog", None):
        barra.after_cancel(barra._anim_prog)
        barra._anim_prog = None
    if not ANIMAR or valor <= actual:
        barra["value"] = valor
        return

    def paso(k=1):
        try:
            barra["value"] = actual + (valor - actual) * (1 - (1 - k / pasos) ** 2)
        except tk.TclError:
            return
        barra._anim_prog = barra.after(16, lambda: paso(k + 1)) if k < pasos else None
    paso()


# ------------------------------------------------------------------ dibujos para pantallas vacías
def ilustracion(padre, tipo, titulo, texto="", bg=None, ancho=200, alto=120):
    """Dibujo sencillo + mensaje amable, para cuando una lista está vacía (en lugar de un hueco en blanco)."""
    bg = bg or padre.cget("bg")
    f = tk.Frame(padre, bg=bg)
    cv = tk.Canvas(f, width=ancho, height=alto, bg=bg, highlightthickness=0)
    cv.pack(pady=(E(10), 4))
    cx, cy = ancho / 2, alto / 2
    hoja, linea, acento = C["campo"], C["borde"], C["goma"]
    suave = mezcla(acento, bg, 0.82)
    cv.create_oval(cx - 78, cy - 52, cx + 78, cy + 56, fill=suave, outline="")        # mancha de fondo
    if tipo == "recientes":                         # hojas apiladas y una goma
        for dx, dy, ang in ((-18, 6, 0), (-6, -2, 0), (8, -10, 0)):
            rect_redondeado(cv, cx - 34 + dx, cy - 40 + dy, cx + 26 + dx, cy + 34 + dy, 6, fill=hoja,
                            outline=linea)
        for i in range(5):
            cv.create_line(cx - 18, cy - 20 + i * 10, cx + 22 - (i % 2) * 14, cy - 20 + i * 10, fill=linea,
                           width=3, capstyle="round")
        rect_redondeado(cv, cx + 18, cy + 14, cx + 62, cy + 36, 7, fill="#E5547D", outline="")   # goma
        rect_redondeado(cv, cx + 44, cy + 14, cx + 62, cy + 36, 7, fill="#2F5BD3", outline="")
    elif tipo == "historial":                       # ticket con reloj
        rect_redondeado(cv, cx - 30, cy - 44, cx + 30, cy + 40, 6, fill=hoja, outline=linea)
        for i in range(4):
            cv.create_line(cx - 18, cy - 26 + i * 12, cx + 18 - (i % 2) * 10, cy - 26 + i * 12, fill=linea,
                           width=3, capstyle="round")
        cv.create_oval(cx + 12, cy + 6, cx + 52, cy + 46, fill=acento, outline="")
        cv.create_line(cx + 32, cy + 26, cx + 32, cy + 14, fill="white", width=3, capstyle="round")
        cv.create_line(cx + 32, cy + 26, cx + 42, cy + 30, fill="white", width=3, capstyle="round")
    elif tipo == "busqueda":                        # lupa sobre una hoja
        rect_redondeado(cv, cx - 40, cy - 42, cx + 20, cy + 40, 6, fill=hoja, outline=linea)
        for i in range(4):
            cv.create_line(cx - 28, cy - 24 + i * 12, cx + 6, cy - 24 + i * 12, fill=linea, width=3,
                           capstyle="round")
        cv.create_oval(cx - 4, cy - 10, cx + 40, cy + 34, outline=acento, width=6, fill=suave)
        cv.create_line(cx + 34, cy + 28, cx + 54, cy + 48, fill=acento, width=8, capstyle="round")
    else:                                           # «lista»: carpeta con flecha que entra
        rect_redondeado(cv, cx - 50, cy - 24, cx - 8, cy - 8, 5, fill=mezcla(acento, hoja, 0.4), outline="")
        rect_redondeado(cv, cx - 50, cy - 16, cx + 50, cy + 40, 8, fill=mezcla(acento, hoja, 0.25), outline="")
        cv.create_line(cx, cy - 50, cx, cy + 10, fill=acento, width=6, capstyle="round")
        cv.create_line(cx - 14, cy - 4, cx, cy + 12, cx + 14, cy - 4, fill=acento, width=6, capstyle="round",
                       joinstyle="round")
    tk.Label(f, text=titulo, bg=bg, fg=C["texto"], font=F(12, "bold")).pack()
    if texto:
        tk.Label(f, text=texto, bg=bg, fg=C["texto2"], font=F(10), justify="center", wraplength=360).pack(
            pady=(2, E(12)))
    return f


# ------------------------------------------------------------------ «imprimiendo…»: hojita que sale de la impresora
class AnimacionImpresion(Panel):
    """Tarjeta redondeada que se pone encima de la ventana mientras se manda el trabajo: una impresora
    dibujada de la que va saliendo una hoja. Ligera: un solo lienzo y ~30 cuadros por segundo."""

    def __init__(self, padre, titulo="Mandando a la impresora…"):
        # «velo» que tapa la ventana mientras se manda (así no se cambian opciones a medio envío)
        self.velo = tk.Frame(padre, bg=C["app"])
        self.velo.place(x=0, y=0, relwidth=1, relheight=1)
        super().__init__(self.velo, bg=C["barra"], radio=RADIO_GR, padx=40, pady=22)
        c = self.cuerpo
        self.cv = tk.Canvas(c, width=220, height=170, bg=C["barra"], highlightthickness=0)
        self.cv.pack(pady=(0, 6))
        self.lbl = tk.Label(c, text=titulo, bg=C["barra"], fg=C["texto"], font=F(13, "bold"))
        self.lbl.pack()
        self.sub = tk.Label(c, text="", bg=C["barra"], fg=C["texto2"], font=F(10), width=34)
        self.sub.pack(pady=(2, 0))
        self._t = 0
        self._id = None
        self._listo = False
        self._dibujar_impresora()
        self.place(relx=0.5, rely=0.5, anchor="center")
        self.velo.lift()
        self._cuadro()

    def _dibujar_impresora(self):
        cv = self.cv
        cuerpo = mezcla(C["texto2"], C["barra"], 0.55)
        oscuro = mezcla(C["texto"], C["barra"], 0.25)
        rect_redondeado(cv, 60, 18, 160, 56, 8, fill=C["campo"], outline=C["borde"], tags="bandeja")   # hojas arriba
        rect_redondeado(cv, 30, 50, 190, 112, 16, fill=cuerpo, outline="", tags="cuerpo")
        cv.create_rectangle(58, 100, 162, 108, fill=oscuro, outline="", tags="ranura")
        cv.create_oval(160, 64, 170, 74, fill="#4FD197", outline="", tags="luz")
        rect_redondeado(cv, 46, 108, 174, 120, 6, fill=mezcla(cuerpo, "#000000", 0.15), outline="", tags="base")

    def progreso(self, texto):
        self.sub.configure(text=texto)

    def _cuadro(self):
        if not self.winfo_exists():
            return
        cv = self.cv
        cv.delete("hoja")
        dur = 34                                        # cuadros que tarda en salir una hoja
        k = (self._t % dur) / dur if not self._listo else 1.0
        y0 = 104
        largo = 60 * k                                  # cuánto ha salido
        if largo > 1:
            cv.create_rectangle(66, y0, 154, y0 + largo, fill=C["campo"], outline=C["borde"], tags="hoja")
            for i in range(int(largo // 10)):
                cv.create_line(76, y0 + 8 + i * 10, 144 - (i % 2) * 22, y0 + 8 + i * 10, fill=C["goma"]
                               if i == 0 else C["borde"], width=3, capstyle="round", tags="hoja")
        cv.tag_raise("ranura")
        cv.tag_raise("base")
        cv.itemconfigure("luz", fill="#4FD197" if (self._t // 8) % 2 == 0 or self._listo else C["borde"])
        self._t += 1
        if not self._listo:
            self._id = self.after(30, self._cuadro)

    def terminar(self, texto="¡Listo!", al_final=None, ms=650):
        """Muestra la palomita y, tras un instante, llama a al_final (p. ej. cerrar la ventana)."""
        self._listo = True
        if self._id:
            self.after_cancel(self._id)
        self._cuadro()
        cv = self.cv
        cv.create_oval(150, 118, 194, 162, fill=C["ok"], outline=C["barra"], width=3)
        cv.create_line(162, 140, 170, 148, 184, 130, fill="white", width=4, capstyle="round", joinstyle="round")
        self.lbl.configure(text=texto)
        if al_final:
            self.after(ms if ANIMAR else 0, al_final)

    def quitar(self):
        if self._id:
            self.after_cancel(self._id)
        try:
            self.velo.destroy()
        except tk.TclError:
            pass


def sonido_listo():
    """Aviso corto de Windows (el de «información»). No hace esperar: suena en segundo plano."""
    if sys.platform.startswith("win"):
        try:
            import winsound
            winsound.MessageBeep(0x40)
        except Exception:
            pass
    else:
        try:
            tk._default_root.bell()
        except Exception:
            pass


# ------------------------------------------------------------------ hoja con sombra (visor y vista previa)
def sombra_hoja(cv, x, y, w, h, fondo=None, capas=6):
    """Sombra suave y difusa debajo de una página, como una hoja real sobre la mesa."""
    fondo = fondo or cv.cget("bg")
    base = 0.05 if not MODO_OSCURO else 0.22
    for i in range(capas, 0, -1):
        t = base * (capas - i + 1) / capas
        cv.create_rectangle(x - i + 1, y - i + 3, x + w + i - 1, y + h + i + 2,
                            fill=mezcla(fondo, "#000000", t), outline="")
    cv.create_rectangle(x - 1, y - 1, x + w, y + h, outline=mezcla(fondo, "#000000", base * 1.6))


def marco_tabla(padre, bg_padre=None):
    """Caja redondeada para una tabla (Treeview + barra de desplazamiento). Devuelve (panel, interior)."""
    p = Panel(padre, bg=C["campo"], padx=6, pady=6, radio=RADIO_MED, llenar=True)
    return p, p.cuerpo

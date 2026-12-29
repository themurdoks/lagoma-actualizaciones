"""
Catálogo único de tareas: el mismo nombre, ícono y color en Acciones rápidas, el asistente
«¿Qué quieres hacer?» y el modo fácil.
"""
import json
import os
import re

CARPETA = os.path.join(os.path.expanduser("~"), ".lector_pdf_plus")
RUTA_USO = os.path.join(CARPETA, "uso_tareas.json")

T_PDF = [("PDF", "*.pdf")]
T_TODO = [("PDF, Word e imágenes", "*.pdf *.docx *.doc *.rtf *.odt *.jpg *.jpeg *.png *.heic *.heif *.webp *.bmp"),
          ("Todos", "*.*")]
T_FOTOS = [("Fotos e imágenes", "*.jpg *.jpeg *.png *.heic *.heif *.webp *.bmp *.tif *.tiff"), ("Todos", "*.*")]
T_WORD_IMG = [("Word e imágenes", "*.docx *.doc *.rtf *.odt *.txt *.jpg *.jpeg *.png *.heic *.heif *.webp *.bmp"),
              ("Todos", "*.*")]

GRUPOS = [("imprimir", "Imprimir"), ("convertir", "Convertir"), ("organizar", "Organizar"),
          ("firmar", "Firmar y proteger")]


class Tarea:
    def __init__(self, clave, grupo, icono, color, nombre, desc, pasos, boton, varios, tipos):
        self.clave, self.grupo, self.icono, self.color = clave, grupo, icono, color
        self.nombre, self.desc, self.pasos, self.boton = nombre, desc, pasos, boton
        self.varios, self.tipos = varios, tipos


TAREAS = [
    # --- imprimir
    Tarea("imprimir", "imprimir", "imprimir", "exportar", "Imprimir", "Un PDF, Word o foto, a la impresora",
          ["Elige el archivo.", "Se abre la ventana de imprimir con las preguntas básicas.",
           "Revisa la vista previa y presiona «Imprimir»."], "Elegir el archivo…", False, T_TODO),
    Tarea("varios", "imprimir", "copiar", "exportar", "Imprimir varios", "Muchos archivos de una sola vez",
          ["Elige todos los archivos (con Ctrl puedes marcar varios).", "Elige impresora y opciones una sola vez.",
           "Presiona «Imprimir todo»."], "Elegir los archivos…", True, T_TODO),
    Tarea("folleto", "imprimir", "folleto", "exportar", "Imprimir folleto", "Hojas dobladas a la mitad, para grapar",
          ["Elige el PDF.", "El programa acomoda las páginas en orden de folleto.",
           "Imprime por los dos lados, dobla y grapa."], "Elegir el PDF…", False, T_PDF),
    Tarea("poster", "imprimir", "ajustar", "exportar", "Imprimir póster", "Una página en varias hojas (2×2 a 12×12)",
          ["Elige el PDF.", "Escoge en cuántas hojas se divide.", "Imprime, recorta y pega las hojas."],
          "Elegir el PDF…", False, T_PDF),
    Tarea("fotosdoc", "imprimir", "imagen", "exportar", "Fotos para documentos",
          "Infantil, pasaporte o visa, varias por hoja",
          ["Elige la foto (o las de varias personas).", "Acomoda cada cara en la silueta y elige tamaño y cuántas.",
           "Revisa la hoja y presiona «Imprimir»."], "Elegir la foto…", True, T_FOTOS),
    Tarea("credencial", "imprimir", "imagen", "exportar", "Credencial por los dos lados",
          "INE, licencia o credencial, a tamaño real",
          ["Elige la foto del frente y luego la de la vuelta.", "Se enderezan y recortan solas; elige cuántas.",
           "Presiona «Imprimir» (sale a tamaño real)."], "Elegir las fotos…", True, T_FOTOS),
    # --- convertir
    Tarea("convertir", "convertir", "word", "organizar", "Word o imágenes a PDF", "Convierte y junta en un solo PDF",
          ["Elige los documentos de Word o las imágenes.", "Ordénalos si hace falta.", "Presiona «Crear PDF»."],
          "Elegir los archivos…", True, T_WORD_IMG),
    Tarea("fotos", "convertir", "imagen", "ocr", "Fotos del celular a PDF", "Endereza y limpia fotos de hojas",
          ["Elige las fotos.", "El programa recorta y endereza cada hoja.", "Revisa y crea el PDF."],
          "Elegir las fotos…", True, T_FOTOS),
    Tarea("aword", "convertir", "word", "comentar", "PDF a Word", "Para poder editar el texto",
          ["Elige el PDF.", "Escoge dónde guardar el Word.", "Ábrelo en Word para editarlo."], "Elegir el PDF…",
          False, T_PDF),
    # --- organizar
    Tarea("juntar", "organizar", "unir", "firmar", "Juntar PDF", "Une varios PDF en uno, en el orden que elijas",
          ["Elige los PDF en el orden en que los quieres.", "Se crea un solo documento.",
           "Guárdalo o imprímelo."], "Elegir los PDF…", True, T_PDF),
    Tarea("separar", "organizar", "dividir", "organizar", "Separar páginas", "Saca algunas páginas a un PDF nuevo",
          ["Elige el PDF.", "Escribe qué páginas quieres (por ejemplo 3-5).", "Se guarda como un PDF nuevo."],
          "Elegir el PDF…", False, T_PDF),
    Tarea("tamano", "organizar", "ajustar", "organizar", "Cambiar tamaño de hoja", "Todo a carta, oficio o A4",
          ["Elige el PDF.", "Escoge el nuevo tamaño.", "Las páginas se acomodan sin cortarse."], "Elegir el PDF…",
          False, T_PDF),
    Tarea("ligero", "organizar", "comprimir", "exportar", "Hacer más ligero", "Para correo, SAT o portales",
          ["Elige el PDF.", "Escoge qué tanto reducirlo.", "Se guarda una copia más ligera."], "Elegir el PDF…",
          False, T_PDF),
    # --- firmar y proteger
    Tarea("firmar", "firmar", "firma", "comentar", "Firmar", "Pon tu firma en un PDF",
          ["Elige el PDF.", "Dibuja o carga tu firma.", "Arrastra un recuadro donde va la firma y guarda."],
          "Elegir el PDF…", False, T_PDF),
    Tarea("proteger", "firmar", "candado", "ocr", "Poner contraseña", "El PDF pedirá contraseña para abrirse",
          ["Elige el PDF.", "Escribe la contraseña dos veces.", "Se guarda una copia protegida."], "Elegir el PDF…",
          False, T_PDF),
    Tarea("quitar", "firmar", "candado_abierto", "ocr", "Quitar contraseña", "Si conoces la contraseña del PDF",
          ["Elige el PDF y escribe su contraseña.", "Escoge dónde guardar.", "Se guarda una copia sin contraseña."],
          "Elegir el PDF…", False, T_PDF),
]
POR_CLAVE = {t.clave: t for t in TAREAS}
PREDETERMINADAS = ["imprimir", "varios", "convertir", "fotos", "juntar", "ligero", "aword", "folleto"]
TECLAS = ["F2", "F4", "F5", "F6", "F7", "F8", "F9", "F12"]      # F3 = siguiente resultado de búsqueda
MAX_RAPIDAS = 8
MAX_ELEGIDAS = 12          # 11.3: si la persona elige sus tareas, pueden ser hasta 12
_TECLA_OK = re.compile(r"^(Ctrl\+)?(Alt\+)?(Mayús\+)?(F([1-9]|1[0-2])|[A-Z0-9])$")


def teclas_de(cfg, claves):
    """Tecla de cada tarea del Inicio. Sin personalizar: F2, F4… según el lugar (como siempre)."""
    at = cfg.get("atajos_tareas")
    if isinstance(at, dict):
        return {c: at.get(c, "") for c in claves}
    return {c: (TECLAS[i] if i < len(TECLAS) else "") for i, c in enumerate(claves)}


def tecla_valida(t):
    return bool(t) and bool(_TECLA_OK.match(t))


# ------------------------------------------------------------------ uso (para «Automático»)
def leer_uso():
    try:
        with open(RUTA_USO, encoding="utf-8") as f:
            return {k: int(v) for k, v in json.load(f).items()}
    except Exception:
        return {}


def contar_uso(clave):
    uso = leer_uso()
    uso[clave] = uso.get(clave, 0) + 1
    try:
        os.makedirs(CARPETA, exist_ok=True)
        with open(RUTA_USO, "w", encoding="utf-8") as f:
            json.dump(uso, f)
    except Exception:
        pass


def acciones_rapidas(cfg):
    """Las 8 tareas de Acciones rápidas: las que eligió la persona, o (en automático) las más usadas.
    En automático se muestran en el orden del catálogo para que no cambien de lugar a cada rato."""
    elegidas = [c for c in cfg.get("acciones_rapidas") or [] if c in POR_CLAVE]
    if elegidas:
        return elegidas[:MAX_ELEGIDAS]
    uso = leer_uso()
    mas_usadas = [c for c, n in sorted(uso.items(), key=lambda x: -x[1]) if c in POR_CLAVE and n >= 3]
    conjunto = []
    for c in mas_usadas + PREDETERMINADAS:
        if c not in conjunto:
            conjunto.append(c)
        if len(conjunto) == MAX_RAPIDAS:
            break
    orden = [t.clave for t in TAREAS]
    return sorted(conjunto, key=orden.index)


def mas_usadas(cfg, n=4):
    uso = leer_uso()
    lista = [c for c, k in sorted(uso.items(), key=lambda x: -x[1]) if c in POR_CLAVE and k > 0]
    for c in acciones_rapidas(cfg):
        if c not in lista:
            lista.append(c)
    return lista[:n]

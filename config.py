"""Configuración guardada del programa (se edita en la pestaña «Configuración»)."""
import json
import os

CARPETA = os.path.join(os.path.expanduser("~"), ".lector_pdf_plus")
RUTA = os.path.join(CARPETA, "config.json")

DEFECTO = {
    # general
    "tema": "auto",                     # auto | hora | una clave de ui_estilo.TEMAS
    "acento": "tema",                   # color principal: tema | rosa | azul | verde | morado | naranja
    "tema_dia": "claro",                # con «según la hora»: tema de 7:00 a 19:00
    "tema_noche": "oscuro",             # … y el resto del día
    "vista_compacta": False,            # menos espacio entre elementos (laptops y pantallas chicas)
    "animaciones": True,                # movimientos suaves (se pueden apagar en equipos muy lentos)
    "pantalla_bienvenida": True,        # logo mientras abre
    "abrir_maximizado": True,
    "asistente_al_iniciar": False,
    "modo_facil": False,                # inicio con tarjetas grandes de todas las tareas (sin ticket)
    "acciones_rapidas": [],             # [] = automático (las más usadas)      # mostrar «¿Qué quieres hacer?» al abrir el programa
    "tamano_texto": "normal",           # pequeno | normal | grande | muy_grande
    "fondo_cuadricula": False,          # hoja cuadriculada de fondo (estilo cuaderno)
    "imprimir_sencillo": True,          # la ventana de imprimir abre en la vista «Sencillo»
    "zoom_inicial": "ancho",            # ancho | pagina | 100
    "mostrar_miniaturas": True,
    "mostrar_herramientas": True,
    "mostrar_herramientas_goma": False,  # en el estilo La Goma el panel derecho empieza escondido
    "estilo": "goma",                   # goma (minimalista) | clasico
    "rastros_dias": 7,                  # borrar miniaturas, recientes y nombres del historial (0 = nunca)
    "modo_discreto": False,             # no guardar recientes ni nombres de archivo en el historial
    "no_preguntar_instalar": False,
    # impresión (valores con que abre la ventana de imprimir)
    "impresora_pred": "",               # "" = la predeterminada de Windows
    "impresora_bn_pred": "",
    "papel_pred": "Carta (21.6 × 27.9 cm)",
    "orientacion_pred": "auto",         # auto | vertical | horizontal
    "calidad_pred": "Normal (300 ppp)",
    "color_pred": "Todo a color",
    "margen_pred": 5,
    "numerar_pred": False,
    "intercalar_pred": True,
    "sensibilidad_color": "detalles",   # cualquiera | detalles
    "cerrar_al_imprimir": True,
    "sonido_imprimir": True,            # sonido corto al terminar de mandar a la impresora
    "residente": False,                 # dejar listo al prender Windows (abre al instante; queda escondido)
    "imprimir_paralelo": True,          # preparar las hojas en varios núcleos mientras se imprimen
    "calidad_justa": True,              # hojas escaneadas: no convertirlas a más resolución de la que tienen
    "impresoras_solo_bn": [],           # impresoras de color que se usan siempre en blanco y negro
    "reparto_color": [],                # «color|Epson L5590»: color de cada impresora al repartir
    "impresoras_reparto": [],           # impresoras que se usan al repartir varios archivos
    # OCR
    "ocr_dpi": 300,
    "ocr_idioma": "spa+eng",
    "ocr_nucleos": 0,                   # 0 = automático
    # Word e imágenes a PDF
    "conv_papel": "Carta",
    "conv_margen": 5,
    # rendimiento
    "mem_deshacer_mb": 200,
    "cache_paginas_mb": 120,
}


def cargar():
    datos = json.loads(json.dumps(DEFECTO))
    try:
        with open(RUTA, encoding="utf-8") as f:
            guardado = json.load(f)
        for k, v in guardado.items():
            if isinstance(v, dict) and isinstance(datos.get(k), dict):
                datos[k].update(v)
            else:
                datos[k] = v
    except Exception:
        pass
    return datos


def guardar(datos):
    try:
        os.makedirs(CARPETA, exist_ok=True)
        tmp = RUTA + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(datos, f, ensure_ascii=False, indent=1)
        os.replace(tmp, RUTA)
    except Exception:
        pass


def restablecer(datos):
    """Vuelve a los valores de fábrica (conserva lo que no es una opción, p. ej. no preguntar instalar)."""
    for k, v in json.loads(json.dumps(DEFECTO)).items():
        datos[k] = v
    datos.pop("tarifas", None)

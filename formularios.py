"""
Llenar formularios PDF (los que traen campos: SAT, IMSS, escuelas, solicitudes…).
Los campos se ven con un recuadro azul claro sobre la hoja; con la herramienta «Mover» un clic:
  · en un campo de texto abre una cajita para escribir (Enter o Tab = siguiente campo, Esc = cancelar);
  · en una casilla la marca o desmarca; en una opción redonda la elige;
  · en una lista abre sus opciones.
Lo escrito queda guardado DENTRO del PDF (otros programas lo ven igual) y se puede deshacer con Ctrl+Z.
"""


import pymupdf


TEXTO = pymupdf.PDF_WIDGET_TYPE_TEXT
CASILLA = pymupdf.PDF_WIDGET_TYPE_CHECKBOX
OPCION = pymupdf.PDF_WIDGET_TYPE_RADIOBUTTON
LISTA = (pymupdf.PDF_WIDGET_TYPE_COMBOBOX, pymupdf.PDF_WIDGET_TYPE_LISTBOX)
EDITABLES = (TEXTO, CASILLA, OPCION) + LISTA
MULTILINEA = 1 << 12           # bandera del campo de texto de varios renglones
SOLO_LECTURA = 1


class Campo:
    __slots__ = ("pagina", "xref", "tipo", "rect", "nombre", "valor", "opciones", "multilinea", "tope")

    def __init__(self, pagina, w):
        self.pagina, self.xref, self.tipo = pagina, w.xref, w.field_type
        self.rect = pymupdf.Rect(w.rect)
        self.nombre = w.field_label or w.field_name or ""
        self.valor = w.field_value
        self.opciones = list(w.choice_values or []) if w.field_type in LISTA else []
        self.multilinea = bool(w.field_type == TEXTO and (w.field_flags or 0) & MULTILINEA)
        self.tope = w.text_maxlen or 0

    def lleno(self):
        if self.tipo in (CASILLA, OPCION):
            return self.valor not in (False, None, "", "Off")
        return bool(str(self.valor or "").strip())


def campos_de_pagina(doc, num):
    """Campos que se pueden llenar en esa página, en orden de lectura (arriba→abajo, izq→der)."""
    try:
        page = doc[num]
        ws = [Campo(num, w) for w in page.widgets()
              if w.field_type in EDITABLES and not ((w.field_flags or 0) & SOLO_LECTURA)]
    except Exception:
        return []
    ws.sort(key=lambda c: (round(c.rect.y0 / 6), c.rect.x0))
    return ws


def contar(doc):
    try:
        return int(doc.is_form_pdf or 0)
    except Exception:
        return 0

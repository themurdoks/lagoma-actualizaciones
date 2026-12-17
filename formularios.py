"""
Llenar formularios PDF (los que traen campos: SAT, IMSS, escuelas, solicitudes…).
Los campos se ven con un recuadro azul claro sobre la hoja; con la herramienta «Mover» un clic:
  · en un campo de texto abre una cajita para escribir (Enter o Tab = siguiente campo, Esc = cancelar);
  · en una casilla la marca o desmarca; en una opción redonda la elige;
  · en una lista abre sus opciones.
Lo escrito queda guardado DENTRO del PDF (otros programas lo ven igual) y se puede deshacer con Ctrl+Z.
"""
import tkinter as tk


import pymupdf

import ui_estilo as ui
from ui_estilo import C, F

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


class Formularios:
    """Se engancha al visor del programa (app): dibuja los campos y los edita."""

    def __init__(self, app):
        self.app = app
        self.editor = None          # (ventana_en_lienzo, widget, campo)
        self._cache = {}            # (id(doc), página, versión) -> [Campo]

    # ------------------------------------------------------------------ datos
    def campos(self, num=None):
        app = self.app
        num = app.pagina if num is None else num
        clave = (id(app.doc), num, getattr(app.actual, "version", 0), len(app.deshacer))
        if clave not in self._cache:
            if len(self._cache) > 64:
                self._cache.clear()
            self._cache[clave] = campos_de_pagina(app.doc, num)
        return self._cache[clave]

    def olvidar(self):
        self._cache.clear()

    # ------------------------------------------------------------------ dibujo
    def dibujar(self):
        cv = self.app.cv
        cv.delete("campo")
        if not self.app.doc or not contar(self.app.doc):
            return
        relleno = ui.mezcla(C["azul"], "#FFFFFF", 0.82)
        for c in self.campos():
            x0, y0, x1, y1 = self.app._a_lienzo(c.rect)
            if c.tipo in (CASILLA, OPCION) or c.lleno():
                # ya escrito: solo el contorno, para que el texto se lea limpio
                cv.create_rectangle(x0, y0, x1, y1, outline=C["azul"], width=1, tags="campo")
            else:
                # azul muy claro (punteado: Tk no tiene transparencia) + contorno, como en Acrobat
                cv.create_rectangle(x0, y0, x1, y1, outline=C["azul"], fill=relleno, stipple="gray25",
                                    width=1, tags="campo")
        cv.tag_raise("campo", "hoja_img")

    def bajo(self, x, y):
        """Campo bajo el punto (coordenadas del lienzo), o None."""
        if not self.app.doc or not contar(self.app.doc):
            return None
        p = self.app._a_pagina(x, y)
        for c in self.campos():
            if p in c.rect:
                return c
        return None

    # ------------------------------------------------------------------ editar
    def clic(self, x, y):
        """Devuelve True si el clic fue en un campo (y ya se atendió)."""
        c = self.bajo(x, y)
        if c is None:
            self.cerrar_editor(guardar=True)
            return False
        self.cerrar_editor(guardar=True)
        if c.tipo == CASILLA:
            self._poner(c, "Off" if c.lleno() else True)
        elif c.tipo == OPCION:
            if not c.lleno():
                self._poner(c, True)
        elif c.tipo in LISTA:
            self._lista(c)
        else:
            self._texto(c)
        return True

    def _widget(self, c):
        """(página, campo). La página se devuelve también: si se suelta, el campo queda «huérfano»
        y PyMuPDF no guarda el cambio."""
        page = self.app.doc[c.pagina]
        for w in page.widgets():
            if w.xref == c.xref:
                return page, w
        return page, None

    def _poner(self, c, valor):
        app = self.app
        page, w = self._widget(c)
        if w is None:
            return
        actual = w.field_value
        if str(actual) == str(valor) or (valor is True and actual not in (False, None, "", "Off")):
            return
        app._instantanea()
        try:
            if valor is True and c.tipo in (CASILLA, OPCION):
                valor = w.on_state() or True
            w.field_value = valor
            w.update()
        except Exception as ex:
            app.deshacer.pop()
            app.aviso(f"No se pudo escribir en ese campo: {ex}", "error")
            return
        del page
        self.olvidar()
        app._tras_anotar()

    def _texto(self, c):
        app, cv = self.app, self.app.cv
        x0, y0, x1, y1 = app._a_lienzo(c.rect)
        alto_pt = max(6.0, min(c.rect.height * 0.62, 14)) if not c.multilinea else 10
        tam = max(8, round(alto_pt * app.zoom * 0.75))
        if c.multilinea:
            w = tk.Text(cv, font=F(tam), relief="flat", bd=0, wrap="word", bg=C["campo"], fg=C["texto"],
                        insertbackground=C["goma"], highlightthickness=2, highlightcolor=C["goma"],
                        highlightbackground=C["goma"], padx=3, pady=1)
            w.insert("1.0", str(c.valor or ""))
        else:
            w = tk.Entry(cv, font=F(tam), relief="flat", bd=0, bg=C["campo"], fg=C["texto"],
                         insertbackground=C["goma"], highlightthickness=2, highlightcolor=C["goma"],
                         highlightbackground=C["goma"])
            w.insert(0, str(c.valor or ""))
            w.select_range(0, "end")
        item = cv.create_window(x0, y0, window=w, anchor="nw", width=max(40, x1 - x0),
                                height=max(22, y1 - y0) if c.multilinea else max(22, y1 - y0, tam * 2),
                                tags="editor_campo")
        self.editor = (item, w, c)
        w.focus_set()
        w.bind("<Escape>", lambda e: (self.cerrar_editor(guardar=False), "break")[1])
        w.bind("<Tab>", lambda e: (self.siguiente(1), "break")[1])
        w.bind("<Shift-Tab>", lambda e: (self.siguiente(-1), "break")[1])
        if not c.multilinea:
            w.bind("<Return>", lambda e: (self.siguiente(1), "break")[1])
            w.bind("<KP_Enter>", lambda e: (self.siguiente(1), "break")[1])
        else:
            w.bind("<Control-Return>", lambda e: (self.siguiente(1), "break")[1])
        w.bind("<FocusOut>", lambda e: w.after(80, self._si_perdio_foco))
        if c.nombre:
            app.aviso(f"Campo: {c.nombre}" + ("  ·  Ctrl+Enter para terminar" if c.multilinea else ""), "info")

    def _lista(self, c):
        app = self.app
        if not c.opciones:
            return self._texto(c)
        m = tk.Menu(app, tearoff=0, font=F(10))
        for op in c.opciones:
            texto = op[1] if isinstance(op, (list, tuple)) else op
            valor = op[0] if isinstance(op, (list, tuple)) else op
            m.add_radiobutton(label=texto, value=valor, variable=tk.StringVar(value=str(c.valor)),
                              command=lambda v=valor: self._poner(c, v))
        x0, y0, x1, y1 = app._a_lienzo(c.rect)
        sx = app.cv.winfo_rootx() + int(x0 - app.cv.canvasx(0))
        sy = app.cv.winfo_rooty() + int(y1 - app.cv.canvasy(0))
        m.tk_popup(sx, sy)

    def _si_perdio_foco(self):
        if self.editor is None:
            return
        try:
            foco = self.app.focus_get()
        except (KeyError, tk.TclError):
            foco = None
        if foco is not self.editor[1]:
            self.cerrar_editor(guardar=True)

    def cerrar_editor(self, guardar=True):
        if self.editor is None:
            return
        item, w, c = self.editor
        self.editor = None
        try:
            texto = w.get("1.0", "end-1c") if isinstance(w, tk.Text) else w.get()
        except tk.TclError:
            texto = None
        try:
            self.app.cv.delete(item)
            w.destroy()
        except tk.TclError:
            pass
        if guardar and texto is not None and texto != str(c.valor or ""):
            if c.tope and len(texto) > c.tope:
                texto = texto[:c.tope]
                self.app.aviso(f"Ese campo admite máximo {c.tope} caracteres: se recortó.", "info")
            self._poner(c, texto)

    def siguiente(self, paso=1):
        """Guarda y salta al siguiente campo de texto o lista (también a la página siguiente)."""
        app = self.app
        actual = self.editor[2] if self.editor else None
        self.cerrar_editor(guardar=True)
        orden = []
        for n in range(len(app.doc)):
            orden += [c for c in campos_de_pagina(app.doc, n) if c.tipo == TEXTO or c.tipo in LISTA]
        if not orden:
            return
        i = 0
        if actual is not None:
            i = next((k for k, c in enumerate(orden) if c.xref == actual.xref and c.pagina == actual.pagina), -1)
            i = (i + paso) % len(orden)
        self.ir_a(orden[i])

    def ir_a(self, c):
        app = self.app
        if app.pagina != c.pagina:
            app.ir(c.pagina)
            app.update_idletasks()
        # que el campo quede a la vista
        x0, y0, x1, y1 = app._a_lienzo(c.rect)
        alto = app.cv.winfo_height()
        top, bottom = app.cv.canvasy(0), app.cv.canvasy(alto)
        if y0 < top + 20 or y1 > bottom - 60:
            region = app.cv.cget("scrollregion").split()
            total = float(region[3]) if len(region) == 4 else 1
            app.cv.yview_moveto(max(0.0, (y0 - alto / 3) / max(1.0, total)))
            app.update_idletasks()
        if c.tipo in LISTA:
            self._lista(c)
        else:
            self._texto(c)

    # ------------------------------------------------------------------ acciones del menú
    def llenar(self):
        app = self.app
        if not app.doc or not contar(app.doc):
            app.aviso("Este PDF no tiene campos para llenar.", "info")
            return
        app.set_modo("ver")
        for n in range(len(app.doc)):
            for c in campos_de_pagina(app.doc, n):
                if (c.tipo == TEXTO or c.tipo in LISTA) and not c.lleno():
                    return self.ir_a(c)
        self.siguiente(1)

    def borrar_todo(self):
        app = self.app
        if not app.doc or not contar(app.doc):
            return
        app._instantanea()
        n = 0
        for page in app.doc:
            for w in page.widgets():
                if w.field_type not in EDITABLES or ((w.field_flags or 0) & SOLO_LECTURA):
                    continue
                try:
                    w.field_value = "Off" if w.field_type in (CASILLA, OPCION) else ""
                    w.update()
                    n += 1
                except Exception:
                    pass
        self.olvidar()
        app._tras_anotar()
        app.aviso(f"Se borró lo escrito en {n} campo(s). Ctrl+Z para regresarlo.")

    def aplanar(self):
        """Convierte lo escrito en parte fija de la hoja (ya no se puede cambiar): útil para mandarlo."""
        app = self.app
        if not app.doc or not contar(app.doc):
            app.aviso("Este PDF no tiene campos.", "info")
            return
        app._instantanea()
        try:
            app.doc.bake(annots=False, widgets=True)
        except Exception as ex:
            app.deshacer.pop()
            app.aviso(f"No se pudo fijar el formulario: {ex}", "error")
            return
        self.olvidar()
        app._tras_anotar()
        app.aviso("Listo: lo escrito ya es parte de la hoja. Guarda con «Guardar como» para conservar el original.")

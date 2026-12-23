"""
Lector PDF La Goma — visor y editor de PDF con la identidad del Punto de Venta La Goma
(distribución tipo Acrobat).
Inicio con recientes · pestañas · barra de herramientas rápidas · panel «Todas las herramientas»
Buscar y resaltar · organizar páginas · extraer texto/tablas · anotar y firmar · OCR · imprimir/folleto
"""
if __name__ == "__main__":
    # Los procesos de ayuda (imprimir y OCR en varios núcleos) arrancan este mismo .exe: aquí se
    # desvían a su tarea ANTES de cargar la ventana y todo lo demás, así empiezan a trabajar mucho antes.
    import multiprocessing
    multiprocessing.freeze_support()
import arranque                    # primero que todo: mide cuánto tarda en abrir
if __name__ == "__main__":
    arranque.preparar()            # «ventana única» + logo de bienvenida mientras carga lo demás
import json
import os
import sys
import tempfile
import threading
import time
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog

import pymupdf
import pdf_core as core
import ui_estilo as ui
from ui_estilo import C, F, icono, fuente_icono
from ventana_imprimir import VentanaImprimir
import config
import instalador
import instancia
import estadisticas
import formularios
import limpieza
import windows11
from ventanas_papeleria import (VentanaFotos, VentanaComprimir, VentanaTemas, VentanaConvertir, VentanaLote,
                                 VentanaTamano, VentanaContrasena, VentanaAWord)
from ventana_config import PanelConfig

arranque.marcar("modulos_cargados")
arranque.avanzar_bienvenida(0.55)

try:                                    # arrastrar y soltar archivos (opcional)
    from tkinterdnd2 import TkinterDnD, DND_FILES
    _MixinDnD = TkinterDnD.DnDWrapper
except Exception:                       # pragma: no cover
    TkinterDnD, DND_FILES = None, None

    class _MixinDnD:
        pass


class Base(tk.Tk, _MixinDnD):
    """Ventana principal. Si la librería de arrastrar y soltar no carga en este equipo,
    el programa abre igual (solo sin esa función) en lugar de cerrarse."""

    def __init__(self):
        super().__init__()
        self.dnd_disponible = False
        if TkinterDnD is not None:
            try:
                self.TkdndVersion = TkinterDnD._require(self)
                self.dnd_disponible = True
            except Exception:
                self.dnd_disponible = False

APP = "Lector PDF La Goma"
VERSION = instalador.VERSION
CARPETA_CONFIG = os.path.join(os.path.expanduser("~"), ".lector_pdf_plus")
RUTA_FIRMA_VIEJA = os.path.join(CARPETA_CONFIG, "firma.png")       # antes de la 8.4 (sin proteger)
RUTA_FIRMA = os.path.join(CARPETA_CONFIG, "firma.goma")             # cifrada con tu cuenta de Windows
RUTA_RECIENTES = os.path.join(CARPETA_CONFIG, "recientes.json")
MARGEN = 24
EXT_WORD = (".docx", ".doc", ".rtf", ".odt", ".docm", ".dotx")
EXT_FOTOS = (".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp", ".bmp", ".tif", ".tiff")
MAX_DESHACER = 15
MAX_MINIATURAS = 3000
MAX_DESHACER_MB = 200                 # pensado para equipos de 8 GB
CACHE_PAGINAS_MB = 120                # páginas ya dibujadas que se guardan por documento

MODOS = [("ver", "ver", "Seleccionar y desplazar  (Esc)", "Mover"),
         ("resaltar", "resaltar", "Resaltar texto", "Resaltar"),
         ("subrayar", "subrayar", "Subrayar texto", "Subrayar"),
         ("nota", "nota", "Agregar comentario", "Nota"),
         ("texto", "texto", "Agregar texto", "Texto"),
         ("firma", "firma", "Firmar", "Firmar")]
AYUDAS_MODO = {
    "resaltar": "Arrastra sobre el texto para resaltarlo",
    "subrayar": "Arrastra sobre el texto para subrayarlo",
    "nota": "Haz clic donde quieras dejar un comentario",
    "texto": "Arrastra un recuadro y escribe el texto",
    "firma": "Arrastra un recuadro donde irá tu firma",
}


class Documento:
    """Todo lo que pertenece a una pestaña."""

    def __init__(self, doc, ruta):
        self.doc, self.ruta = doc, ruta
        self.pagina, self.zoom = 0, 1.0
        self.modificado = False
        self.deshacer = []
        self.resultados, self.idx_resultado = [], -1
        self.mini = None            # miniaturas ya dibujadas (caché)
        self.version = 0            # cambia cada vez que se modifica el documento
        self.cache_pag = {}         # páginas ya dibujadas: (página, zoom, versión) -> (imagen, tamaño)
        self.vista = (0.0, 0.0)     # posición de desplazamiento
        self.cifrado = None         # contraseña con que estaba protegido (se conserva al guardar)


_TRAZA_VISOR = None       # (pruebas) qué atributo provocó armar el visor
SEGUNDO_PLANO = False     # arrancó con Windows («--segundo-plano»): la ventana empieza escondida
AYUDANTE = False          # beta 10: proceso escondido que abre las herramientas clásicas para la ventana web


class LectorPDF(Base):
    def __init__(self, ruta_inicial=None):
        super().__init__()
        self.title(APP)
        self.minsize(1080, 680)
        ui.activar_decoracion(self)
        self.cfg = config.cargar()
        self._aplicar_ajustes_modulos()
        self._esc_ui = 1 + (ui.escala_pantalla(self) - 1) * 0.5     # ~1.2 en Full HD
        if self.cfg.get("abrir_maximizado", True) and self.winfo_screenwidth() >= 1366:
            ui.ventana_a_medida(self, 1320, 840)
            try:
                self.state("zoomed")              # Full HD o más: aprovecha toda la pantalla
            except tk.TclError:
                pass
        else:
            self.geometry("1320x840")
        arranque.marcar("ventana_base")
        ui.iniciar_fuentes(self)
        ui.aplicar_tema(self)
        arranque.marcar("tema")
        try:
            ico = os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), "icono.ico")
            if sys.platform.startswith("win") and os.path.exists(ico):
                self.iconbitmap(ico)
        except Exception:
            pass

        self.docs, self.actual = [], None
        self.modo = tk.StringVar(value="ver")
        self.color_idx = 0
        self._img_pagina, self._miniaturas, self._pos_mini = None, [], []
        self._arrastre, self._arr_mini = None, None
        self._migrar_firma()
        self._ruta_firma = RUTA_FIRMA if os.path.exists(RUTA_FIRMA) else None
        self._firma_permitida = set()          # documentos donde ya confirmaste poner tu firma guardada
        self.form = formularios.Formularios(self)   # llenar formularios PDF (campos azules)
        self._origen = (0, 0)
        self._tam_pix = (0, 0)
        self.vista_actual = None
        self.f_config = None

        self._barra_superior()
        self.contenedor = tk.Frame(self, bg=C["app"])
        self.contenedor.pack(fill="both", expand=True)
        arranque.marcar("barra")
        self._construir_inicio()
        arranque.marcar("inicio")
        # el visor (≈300 controles) se arma después de que la ventana ya se ve, o en cuanto se necesite
        self._visor_listo = False
        self._construir_menu()
        self.toast = ui.Toast(self)
        self.toast.fondo = self._fondo_toast
        estadisticas.AL_IMPRIMIR.append(self._al_imprimir)       # pestaña «✓ Impreso»
        self._atajos()
        self._activar_soltar()
        self.protocol("WM_DELETE_WINDOW", self.salir)
        self.bind("<Control-comma>", lambda e: self.configuracion())
        self.bind("<Control-h>", lambda e: self.historial())
        self.mostrar("inicio")
        self._en_reposo = False
        self._dia_inicio = time.strftime("%Y-%m-%d")
        if self.cfg.get("asistente_al_iniciar", False) and not SEGUNDO_PLANO:
            self.after(600, self.asistente)
        if ruta_inicial:
            self.after(150, lambda: self.abrir(ruta_inicial))

    # ================================================================ visor «a pedido»
    def _asegurar_visor(self):
        if self.__dict__.get("_visor_listo", True) or self.__dict__.get("_armando_visor"):
            return
        self._armando_visor = True
        try:
            self._construir_visor()
            if not self.cfg.get("mostrar_miniaturas", True):
                self.alternar_miniaturas()
            clave = "mostrar_herramientas_goma" if ui.GOMA else "mostrar_herramientas"
            if not self.cfg.get(clave, not ui.GOMA):
                self.alternar_herramientas()
        finally:
            self._armando_visor = False
            self._visor_listo = True

    def __getattr__(self, nombre):
        # Si algo pide una parte del visor antes de que exista, se arma en ese momento.
        d = self.__dict__
        if not nombre.startswith("__") and not d.get("_visor_listo", True) and not d.get("_armando_visor"):
            if _TRAZA_VISOR is not None:
                _TRAZA_VISOR.append(nombre)
            self._asegurar_visor()
            return getattr(self, nombre)
        return super().__getattr__(nombre)

    # ================================================================ barra superior y pestañas
    def _barra_superior(self):
        if ui.GOMA:
            return self._barra_superior_goma()
        self.BG_BARRA = C["barra"]
        b = tk.Frame(self, bg=C["barra"], height=int((48 if ui.COMPACTA else 58) * ui.ESCALA_TEXTO))
        b.pack(side="top", fill="x")
        b.pack_propagate(False)
        tk.Frame(self, bg=C["borde"], height=1).pack(side="top", fill="x")

        self.btn_menu = ui.BotonIcono(b, "menu", self._abrir_menu, tip="Menú", bg=C["barra"])
        self.btn_menu.pack(side="left", padx=(8, 4))
        logo = tk.Frame(b, bg=C["barra"])
        logo.pack(side="left", padx=(4, 18))
        try:
            self._img_logo = ui.imagen_logo(22)
            tk.Label(logo, image=self._img_logo, bg=C["barra"]).pack(side="left", padx=(0, 9))
        except Exception:
            tk.Label(logo, text="  ", bg=C["goma"]).pack(side="left", padx=(0, 9))
        marca = tk.Frame(logo, bg=C["barra"])
        marca.pack(side="left")
        logo.configure(cursor="hand2")
        fila_m = tk.Frame(marca, bg=C["barra"])
        fila_m.pack(anchor="w")
        tk.Label(fila_m, text="La", bg=C["barra"], fg=C["texto"], font=F(13, "bold")).pack(side="left")
        tk.Label(fila_m, text="Goma", bg=C["barra"], fg=ui.MARCA["rojo"], font=F(13, "bold")).pack(side="left")
        tk.Label(marca, text=f"Lector PDF · v{VERSION}", bg=C["barra"], fg=C["texto2"], font=F(8)).pack(anchor="w")
        for w in [logo, marca, fila_m] + list(logo.winfo_children()) + list(marca.winfo_children()) + \
                list(fila_m.winfo_children()):
            w.bind("<Button-1>", lambda e: self.mostrar("inicio"))      # clic en el logo = página principal

        # los botones de la derecha se acomodan PRIMERO: así siempre se ven, aunque haya muchas pestañas
        der = tk.Frame(b, bg=C["barra"])
        der.pack(side="right", padx=8)
        self.pestanas = tk.Frame(b, bg=C["barra"])
        self.pestanas.pack(side="left", fill="both", expand=True)
        self.tab_inicio = self._pestana("inicio", "Inicio", self.ir_inicio)
        self.tab_inicio.pack(side="left", fill="y")
        ui.Tooltip(self.tab_inicio.partes[1], "Página principal  (Ctrl+I  o  Alt+Inicio)")
        self.tabs_docs = []
        self._id_tabs = None
        self._ancho_tabs = 0
        self.pestanas.bind("<Configure>", self._al_cambiar_ancho_tabs)
        self.tab_config = self._pestana("config", "Configuración", self.configuracion, padre=der)
        self.tab_config.pack(side="right", fill="y", padx=(6, 0))
        tk.Frame(der, bg=C["borde"], width=1, height=22).pack(side="right", padx=6, pady=8)
        self.btns_doc = []
        for nombre, cmd, tip, texto in (("deshacer", self.deshacer_accion, "Deshacer  (Ctrl+Z)", "Deshacer"),
                                        ("guardar", self.guardar, "Guardar  (Ctrl+S)", "Guardar"),
                                        ("imprimir", self.atajo_imprimir, "Imprimir  (Ctrl+P)", "Imprimir")):
            bt = ui.BotonIcono(der, nombre, cmd, tip=tip, bg=C["barra"], texto=texto)
            bt.pack(side="left", padx=1)
            self.btns_doc.append(bt)
        ui.separador_v(der)
        ui.BotonIcono(der, "abrir", self.abrir, tip="Abrir archivo  (Ctrl+O)", texto="Abrir",
                      bg=C["barra"]).pack(side="left")

    def _barra_superior_goma(self):
        """Estilo La Goma: logo, pestañas y, a la derecha, solo el buscador (Ctrl+K), Imprimir y «⋯».
        Sin línea divisoria: la barra es parte del mismo papel."""
        bgb = self.BG_BARRA = C["app"]
        b = tk.Frame(self, bg=bgb, height=int((50 if ui.COMPACTA else 60) * ui.ESCALA_TEXTO))
        b.pack(side="top", fill="x")
        b.pack_propagate(False)
        logo = tk.Frame(b, bg=bgb, cursor="hand2")
        logo.pack(side="left", padx=(20, 18))
        try:
            self._img_logo = ui.imagen_logo(22)
            self.lbl_logo = tk.Label(logo, image=self._img_logo, bg=bgb)
            self.lbl_logo.pack(side="left", padx=(0, 10))
        except Exception:
            tk.Label(logo, text="  ", bg=C["goma"]).pack(side="left", padx=(0, 9))
        # la marca como en el logo oficial: «La» en tinta y «Goma» en el rojo de la goma
        tk.Label(logo, text="La", bg=bgb, fg=C["texto"], font=ui.FT(15)).pack(side="left")
        tk.Label(logo, text="Goma", bg=bgb, fg=ui.MARCA["rojo"], font=ui.FT(15)).pack(side="left", padx=(5, 0))
        for w in [logo] + list(logo.winfo_children()):
            w.bind("<Button-1>", lambda e: self.mostrar("inicio"))      # clic en el logo = página principal
        ui.Tooltip(logo, f"Página principal  (Ctrl+I)\nLector PDF La Goma · v{VERSION}")

        der = tk.Frame(b, bg=bgb)
        der.pack(side="right", padx=(8, 14))
        self.pild_discreto = ui.Pildora(b, "Modo discreto", fg=C["texto"], bg=C["suave"], tam=8, padx=10, pady=3,
                                        cursor="hand2", comando=self.alternar_discreto)
        ui.Tooltip(self.pild_discreto, "No se guardan recientes ni nombres en el historial. Clic para apagarlo.")
        self.pestanas = tk.Frame(b, bg=bgb)
        self.pestanas.pack(side="left", fill="both", expand=True)
        self.tab_inicio = self._pestana("inicio", "Inicio", self.ir_inicio)
        self.tab_inicio.pack(side="left", fill="y")
        ui.Tooltip(self.tab_inicio.partes[1], "Página principal  (Ctrl+I  o  Alt+Inicio)")
        self.tabs_docs = []
        self._id_tabs = None
        self._ancho_tabs = 0
        self.pestanas.bind("<Configure>", self._al_cambiar_ancho_tabs)
        self.tab_config = None
        self.btns_doc = []
        self.after_idle(self._aplicar_discreto)
        self.btn_buscar_acc = ui.BotonBuscar(der, self.buscador_acciones)
        self.btn_buscar_acc.pack(side="left", padx=(0, 10))
        self.btn_imprimir_top = ui.BotonPrimario(der, "Imprimir", self.atajo_imprimir, tam=10, padx=18, pady=7,
                                                 radio=ui.PILDORA)
        ui.Tooltip(self.btn_imprimir_top, "Imprimir  (Ctrl+P)")
        self.btn_menu = ui.BotonIcono(der, "mas", self._abrir_menu, tip="Más: abrir, guardar, configuración…",
                                      bg=bgb, tam=13)
        self.btn_menu.pack(side="right", padx=(6, 0))

    def _pestana(self, ico, texto, cmd, al_cerrar=None, padre=None, marca=None, padx=12):
        """Pestaña en forma de píldora: la activa se rellena con el color de acento suave, las demás
        quedan sin fondo (se ilumina al pasar el mouse)."""
        f = tk.Frame(padre or self.pestanas, bg=self.BG_BARRA, cursor="hand2", padx=2)
        pan = ui.Panel(f, bg=self.BG_BARRA, radio=ui.PILDORA, padx=max(2, padx - 6), pady=1, sombra=False,
                       borde=False, cursor="hand2")
        pan.pack(fill="x", expand=True, pady=6)
        cuerpo = pan.cuerpo
        i = tk.Label(cuerpo, text=icono(ico), font=fuente_icono(11), bg=self.BG_BARRA, fg=C["texto2"])
        i.pack(side="left", pady=3)
        t = tk.Label(cuerpo, text=texto, font=F(10, "bold"), bg=self.BG_BARRA, fg=C["texto2"])
        t.pack(side="left", padx=(6, 0))
        partes = [f, cuerpo, i, t, pan]
        f.marca = None
        if marca:                                  # «✓ Impreso»: ya salió por la impresora (etiqueta píldora)
            m = ui.Pildora(cuerpo, marca, fg="white", bg=C["ok"], tam=8, padx=5, pady=1, cursor="hand2",
                           comando=cmd)
            m.pack(side="left", padx=(8, 0))
            f.marca = m
        if al_cerrar:
            x = tk.Label(cuerpo, text=icono("cerrar"), font=fuente_icono(8), bg=self.BG_BARRA, fg=C["texto3"],
                         padx=4, cursor="hand2")
            x.pack(side="left", padx=(8, 0))
            x.bind("<Button-1>", lambda e: (al_cerrar(), "break")[1])
            x.bind("<Enter>", lambda e: x.configure(fg=C["rojo"]))
            x.bind("<Leave>", lambda e: x.configure(fg=C["texto3"]))
        f.activa = False

        def entra(_):
            if not f.activa:
                pan.configure_fondo(C["hover"])

        def sale(_):
            x_, y_ = f.winfo_pointerxy()
            dentro = f.winfo_containing(x_, y_)
            if not f.activa and not (dentro is not None and str(dentro).startswith(str(f))):
                pan.configure_fondo(self.BG_BARRA)
        for w in partes:
            w.bind("<Button-1>", lambda e: cmd())
            w.bind("<Enter>", entra, add="+")
            w.bind("<Leave>", sale, add="+")
        f.partes, f.lbl, f.panel = partes, t, pan
        return f

    def _activar_pestana(self, tab, activa):
        tab.activa = activa
        tab.panel.configure_fondo(C["goma2"] if activa else self.BG_BARRA)
        for w in tab.partes[2:4]:
            w.configure(fg=C["goma"] if activa else C["texto2"])

    # ---------------------------------------------------------------- pestañas de documentos
    def _nombre_doc(self, d):
        return os.path.basename(d.ruta) if d.ruta else f"{getattr(d, 'sugerido', None) or 'Sin título'}.pdf"

    def _marca_impreso(self, d, corta=False):
        info = estadisticas.impresos_hoy().get(self._nombre_doc(d)) if estadisticas else None
        if not info:
            return None, None
        veces, hora = int(info[0]), info[1]
        if corta:
            texto = "✓" if veces == 1 else f"✓{veces}"
        else:
            texto = "✓ Impreso" if veces == 1 else f"✓ Impreso ×{veces}"
        return texto, f"Impreso hoy a las {hora}" + (f" ({veces} veces)" if veces > 1 else "")

    def _al_cambiar_ancho_tabs(self, e):
        if abs(e.width - self._ancho_tabs) < 8:
            return
        self._ancho_tabs = e.width
        if self._id_tabs is None:
            self._id_tabs = self.after_idle(self._marcar_pestanas)

    def _medir_pestana(self, texto, marca, fuente):
        """Ancho aproximado de una pestaña (sin crearla): margen + ícono + texto + marca + tache."""
        ancho = 2 * 2 + 2 * self._pad_tab + 22 + 6 + fuente.measure(texto) + 28 + 10
        if marca:
            ancho += 8 + 10 + fuente.measure(marca) * 0.85
        return ancho

    def _marcar_pestanas(self):
        """Pestañas de los documentos abiertos. Si no caben todas, se acortan los nombres y, si aún no
        caben, se muestran las más cercanas a la actual y un botón «+N» con el resto."""
        self._id_tabs = None
        for t in self.tabs_docs:
            t.destroy()
        self.tabs_docs = []
        if getattr(self, "btn_mas_tabs", None) is not None:
            self.btn_mas_tabs.destroy()
            self.btn_mas_tabs = None
        import tkinter.font as tkfont
        fuente = tkfont.Font(font=F(10, "bold"))
        disponible = self.pestanas.winfo_width()
        if disponible <= 1:
            disponible = max(400, self.winfo_width() - 900)
        disponible -= self.tab_inicio.winfo_reqwidth() + 70        # Inicio + lugar para «+N»
        docs = list(self.docs)
        elegido = None
        for largo, pad, corta in ((24, 12, False), (16, 9, False), (11, 6, True)):
            self._pad_tab = pad
            textos = []
            for d in docs:
                nombre = self._nombre_doc(d)
                if len(nombre) > largo:
                    nombre = nombre[:largo - 1] + "…"
                marca, tip = self._marca_impreso(d, corta=True)     # la leyenda completa va en la cápsula
                textos.append((("● " if d.modificado else "") + nombre, marca, tip))
            anchos = [self._medir_pestana(t, m, fuente) for t, m, _ in textos]
            elegido = (largo, pad, corta, textos, anchos)
            if sum(anchos) <= disponible + 60:
                break
        largo, pad, corta, textos, anchos = elegido
        visibles = list(range(len(docs)))
        if sum(anchos) > disponible + 60 and docs:
            # caben solo algunas: la actual y las de alrededor
            act = docs.index(self.actual) if self.actual in docs else 0
            visibles, total = [act], anchos[act]
            izq, der = act - 1, act + 1
            while izq >= 0 or der < len(docs):
                for k in (der, izq):
                    if 0 <= k < len(docs) and k not in visibles and total + anchos[k] <= disponible:
                        visibles.append(k)
                        total += anchos[k]
                if (izq < 0 or anchos[izq] + total > disponible) and (der >= len(docs) or anchos[der] + total > disponible):
                    break
                izq, der = izq - 1, der + 1
            visibles.sort()
        for k in visibles:
            d = docs[k]
            texto, marca, tip = textos[k]
            t = self._pestana("pagina", texto, lambda d=d: self.activar(d),
                              al_cerrar=lambda d=d: self.cerrar_documento(d), marca=marca, padx=pad)
            t.pack(side="left", fill="y")
            ui.Tooltip(t.partes[1], (d.ruta or "Documento sin guardar") + (f"\n✓ {tip}" if tip else ""))
            t.doc_ref = d
            self.tabs_docs.append(t)
        ocultas = [docs[k] for k in range(len(docs)) if k not in visibles]
        if ocultas:
            self.btn_mas_tabs = ui.Pildora(self.pestanas, f"+{len(ocultas)} ▾", fg=C["texto"], bg=C["suave"],
                                           tam=10, padx=12, pady=5, cursor="hand2",
                                           comando=lambda: self._menu_mas_tabs(ocultas))
            self.btn_mas_tabs.pack(side="left", padx=(6, 0), pady=12)
            ui.Tooltip(self.btn_mas_tabs, "Más documentos abiertos")
        pares = [(self.tab_inicio, self.vista_actual == "inicio")] + \
                ([(self.tab_config, self.vista_actual == "config")] if self.tab_config is not None else []) + \
                [(t, self.vista_actual == "visor" and t.doc_ref is self.actual) for t in self.tabs_docs]
        for tab, activa in pares:
            self._activar_pestana(tab, activa)
        for bt in self.btns_doc:
            bt.set_habilitado(bool(self.doc))
        if getattr(self, "btn_imprimir_top", None) is not None:          # estilo La Goma
            if self.doc and self.vista_actual == "visor":
                if not self.btn_imprimir_top.winfo_manager():
                    self.btn_imprimir_top.pack(side="left", padx=(0, 4), before=self.btn_menu.panel)
            else:
                self.btn_imprimir_top.pack_forget()

    def _menu_mas_tabs(self, ocultas):
        m = tk.Menu(self, tearoff=0)
        for d in ocultas:
            marca, _ = self._marca_impreso(d, corta=True)
            m.add_command(label=("● " if d.modificado else "") + self._nombre_doc(d) + (f"   {marca} impreso" if marca
                                                                                        else ""),
                          command=lambda d=d: self.activar(d))
        b = self.btn_mas_tabs
        try:
            m.tk_popup(b.winfo_rootx(), b.winfo_rooty() + b.winfo_height())
        finally:
            m.grab_release()

    def _al_imprimir(self, nombre):
        """Se acaba de imprimir un archivo: su pestaña muestra «✓ Impreso»."""
        if any(self._nombre_doc(d) == nombre for d in self.docs):
            self.after(0, self._marcar_pestanas)
            self.after(0, self._actualizar_pastilla)

    def activar(self, d, nuevo=False):
        if self.actual is not None and self.actual is not d and self._img_pagina is not None:
            self.actual.vista = (self.cv.xview()[0], self.cv.yview()[0])
        self.actual = d
        self._cerrar_flotantes()
        self.mostrar("visor")
        self.set_modo("ver")
        self.update_idletasks()
        if nuevo:
            self._ajustar_inicial()
            self._refrescar(miniaturas=True)
            self.after(700, lambda dd=d: self._revisar_blancas(dd))
            n = formularios.contar(self.doc)
            if n:
                self.after(400, lambda: self.aviso(
                    f"Este PDF es un formulario ({n} campos): haz clic en los recuadros azules para "
                    "llenarlo. Tab pasa al siguiente."))
        else:
            self._refrescar()
            self._crear_miniaturas(usar_cache=True)
            self._marcar_miniatura()
            self.cv.xview_moveto(d.vista[0])
            self.cv.yview_moveto(d.vista[1])
        self._colocar_pastilla()

    def _cerrar_flotantes(self):
        if getattr(self, "f_blancas", None) is not None:
            self.f_blancas.place_forget()
        if getattr(self, "_rec", None) is not None:
            self._cerrar_recorte()
        self.f_busq.place_forget()
        self._busq_vis = False
        self.lbl_busq.configure(text="")

    def ir_inicio(self):
        """Ir a la página principal; si ya estás ahí y hay un PDF abierto, regresar a él."""
        if self.vista_actual == "inicio" and self.actual is not None and self.actual in self.docs:
            self.activar(self.actual)
        else:
            if self.vista_actual == "config":
                self.cerrar_configuracion()
            self.mostrar("inicio")

    def siguiente_pestana(self, paso=1):
        if not self.docs:
            return
        if self.actual not in self.docs or self.vista_actual != "visor":
            self.activar(self.docs[0])
            return
        i = (self.docs.index(self.actual) + paso) % len(self.docs)
        self.activar(self.docs[i])

    def mostrar(self, vista):
        if vista == "visor" and not self.doc:
            vista = "inicio"
        anterior, self.vista_actual = self.vista_actual, vista
        self.f_inicio.place_forget()
        if self.__dict__.get("f_visor") is not None:
            self.f_visor.place_forget()
        if getattr(self, "f_config", None) is not None:
            self.f_config.destroy()
            self.f_config = None
        if vista == "inicio":
            self._llenar_recientes()
            nuevo = self.f_inicio
        elif vista == "config":
            nuevo = self.f_config = PanelConfig(self.contenedor, self)
        else:
            nuevo = self.f_visor
        nuevo.place(x=0, y=0, relwidth=1, relheight=1)
        if anterior is not None and anterior != vista:
            self._transicion(nuevo)
        dec = getattr(self, "temporada", None)
        if dec is not None and anterior != vista:
            if vista == "inicio":
                self.after(450, dec.al_mostrar_inicio)
            elif anterior == "inicio":
                dec.al_salir_inicio()
        self._marcar_pestanas()
        self._titulo()

    def _transicion(self, vista, paso=0):
        """La pantalla nueva entra deslizándose un poco hacia arriba (≈100 ms). Solo se mueve la ventana
        ya dibujada: no se vuelve a acomodar nada, así que no le pesa a la computadora."""
        if getattr(self, "_id_trans", None):
            self.after_cancel(self._id_trans)
            self._id_trans = None
        if not ui.ANIMAR:
            return
        desplaz = [22, 12, 6, 2, 0]
        try:
            vista.place_configure(y=desplaz[paso])
        except tk.TclError:
            return
        if paso + 1 < len(desplaz):
            self._id_trans = self.after(16, lambda: self._transicion(vista, paso + 1))

    # ================================================================ menú (hamburguesa)
    def _construir_menu(self):
        m = tk.Menu(self, tearoff=0)
        m.add_command(label="Abrir…", accelerator="Ctrl+O", command=self.abrir)
        self.menu_rec = tk.Menu(m, tearoff=0)
        m.add_cascade(label="Abrir reciente", menu=self.menu_rec)
        m.add_command(label="Guardar", accelerator="Ctrl+S", command=self.guardar)
        m.add_command(label="Guardar como…", accelerator="Ctrl+Mayús+S", command=self.guardar_como)
        m.add_command(label="Página principal", accelerator="Ctrl+I", command=self.ir_inicio)
        m.add_command(label="Imprimir…", accelerator="Ctrl+P", command=self.atajo_imprimir)
        m.add_command(label="Cerrar documento", accelerator="Ctrl+W", command=self.cerrar_documento)
        m.add_separator()
        p = tk.Menu(m, tearoff=0)
        p.add_command(label="Rotar a la derecha", accelerator="Ctrl+R", command=lambda: self.rotar(90))
        p.add_command(label="Rotar a la izquierda", command=lambda: self.rotar(-90))
        p.add_command(label="Rotar todas las páginas", command=self.rotar_todas)
        p.add_separator()
        p.add_command(label="Mover página arriba", accelerator="Alt+↑", command=lambda: self.mover(-1))
        p.add_command(label="Mover página abajo", accelerator="Alt+↓", command=lambda: self.mover(1))
        p.add_command(label="Mover a posición…", command=self.mover_a)
        p.add_command(label="Eliminar página", accelerator="Supr", command=self.eliminar)
        p.add_separator()
        p.add_command(label="Combinar: agregar PDFs al final…", command=self.unir)
        p.add_command(label="Dividir: extraer páginas…", command=self.extraer_paginas)
        p.add_command(label="Dividir: una página por archivo…", command=self.dividir_todo)
        m.add_cascade(label="Organizar páginas", menu=p)
        e = tk.Menu(m, tearoff=0)
        e.add_command(label="Texto a .txt…", command=self.extraer_texto)
        e.add_command(label="Tablas a Excel…", command=self.extraer_tablas)
        e.add_command(label="Copiar texto de la página", command=self.copiar_texto)
        e.add_command(label="Página como imagen PNG…", command=self.pagina_png)
        m.add_cascade(label="Exportar", menu=e)
        n = tk.Menu(m, tearoff=0)
        n.add_command(label="Dibujar mi firma…", command=self.dibujar_firma)
        n.add_command(label="Usar imagen de firma o sello…", command=self.elegir_firma)
        n.add_command(label="Quitar comentarios de esta página", command=self.quitar_anotaciones)
        m.add_cascade(label="Comentarios y firma", menu=n)
        pp = tk.Menu(m, tearoff=0)
        pp.add_command(label="Asistente: ¿Qué quieres hacer?", command=self.asistente)
        pp.add_command(label="Historial de impresiones…", command=self.historial)
        pp.add_separator()
        pp.add_command(label="Imprimir varios archivos…", command=self.imprimir_varios)
        pp.add_command(label="Word e imágenes a PDF…", command=self.convertir_a_pdf)
        pp.add_command(label="PDF a Word…", command=lambda: self._con_doc(self.a_word))
        pp.add_command(label="Cambiar tamaño de páginas…", command=lambda: self._con_doc(self.cambiar_tamano))
        pp.add_separator()
        pp.add_command(label="Proteger con contraseña…", command=lambda: self._con_doc(self.proteger))
        pp.add_command(label="Quitar contraseña…", command=lambda: self._con_doc(self.quitar_contrasena))
        pp.add_separator()
        pp.add_command(label="Fotos del celular a PDF…", command=self.fotos_a_pdf)
        pp.add_command(label="Comprimir PDF…", command=lambda: self._con_doc(self.comprimir))
        m.add_cascade(label="Papelería", menu=pp)
        o = tk.Menu(m, tearoff=0)
        o.add_command(label="Hacer PDF buscable (OCR)…", command=self.ocr_documento)
        o.add_command(label="Leer texto de esta página (OCR)", command=self.ocr_pagina)
        m.add_cascade(label="Reconocer texto (OCR)", menu=o)
        m.add_separator()
        m.add_command(label="Configuración…", accelerator="Ctrl+,", command=self.configuracion)
        m.add_command(label="Apariencia y colores…", command=self.apariencia)
        if instalador.es_windows() and instalador.es_exe():
            if instalador.corriendo_instalado():
                m.add_command(label="Usar como visor de PDF predeterminado…", command=instalador.abrir_predeterminadas)
                m.add_command(label="Desinstalar…", command=self.desinstalar)
            else:
                m.add_command(label="Instalar en este equipo…", command=self.instalar)
        m.add_command(label="Guía rápida", accelerator="F1", command=self.ayuda)
        if self.cfg.get("web_usar_clasico"):         # 10.1: se eligió «abrir siempre en modo clásico»
            m.add_command(label="Volver a la ventana nueva", command=self._volver_ventana_nueva)
        m.add_command(label="Salir", command=self.salir)
        m.add_command(label="Salir del todo (no dejar listo)", command=lambda: self.salir(del_todo=True))
        self._idx_salir_todo = m.index("end")
        self.menu = m

    def _volver_ventana_nueva(self):
        self.cfg["web_usar_clasico"] = False
        config.guardar(self.cfg)
        if any(d.modificado for d in self.docs):
            self.aviso("Listo: la próxima vez que lo abras será la ventana nueva.")
            return
        try:
            exe = instalador.DESTINO if instalador.corriendo_instalado() else sys.executable
            instalador.lanzar([exe] if instalador.es_exe() else [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "app_web.py")])
        except Exception:
            pass
        self.salir(del_todo=True)

    def _abrir_menu(self):
        if ui.GOMA:                                   # tarjeta propia en vez del menú nativo de Windows
            import menu_goma
            actual = self.__dict__.get("_menu_goma")
            if actual is not None:
                actual.cerrar()
                return
            self._menu_goma = menu_goma.MenuGoma(self)
            return
        try:                                          # «Salir del todo» solo tiene sentido si queda listo
            self.menu.entryconfigure(self._idx_salir_todo,
                                     state="normal" if self.cfg.get("residente", False) else "disabled")
        except tk.TclError:
            pass
        self.menu_rec.delete(0, "end")
        rec = self._recientes()
        if not rec:
            self.menu_rec.add_command(label="(vacío)", state="disabled")
        for r in rec[:10]:
            self.menu_rec.add_command(label=os.path.basename(r["ruta"]), command=lambda p=r["ruta"]: self.abrir(p))
        x, y = self.btn_menu.winfo_rootx(), self.btn_menu.winfo_rooty() + self.btn_menu.winfo_height()
        if ui.GOMA:                                   # el «⋯» está a la derecha: el menú se abre hacia la izquierda
            self.menu.update_idletasks()
            x = max(0, x + self.btn_menu.winfo_width() - self.menu.winfo_reqwidth())
        self.menu.tk_popup(x, y)

    # ================================================================ pantalla de inicio
    # ================================================================ pantalla de inicio (mostrador)
    def _folleto(self):
        self.imprimir(modo="folleto")

    def _construir_inicio(self):
        if ui.GOMA:
            return self._construir_inicio_goma()
        f = self.f_inicio = tk.Frame(self.contenedor, bg=C["app"])
        self.cv_inicio = cv = tk.Canvas(f, bg=C["app"], highlightthickness=0)
        sb = ttk.Scrollbar(f, orient="vertical", command=cv.yview)
        cv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        cv.pack(side="left", fill="both", expand=True)
        centro = tk.Frame(cv, bg=C["app"])
        self._win_inicio = cv.create_window(0, 0, window=centro, anchor="n")

        def ajustar(_=None):
            w = cv.winfo_width()
            ancho = min(int(w * 0.9), 1500)
            cv.itemconfigure(self._win_inicio, width=ancho)
            cv.coords(self._win_inicio, w // 2, 22)
            alto = max(cv.winfo_height(), centro.winfo_reqheight() + 50)
            cv.configure(scrollregion=(0, 0, w, alto))
            ui.cuadricula(cv, w, alto)
        cv.bind("<Configure>", ajustar)
        centro.bind("<Configure>", ajustar)

        def rueda(e):
            if centro.winfo_reqheight() + 50 > cv.winfo_height():
                arriba = getattr(e, "delta", 0) > 0 or getattr(e, "num", 0) == 4
                cv.yview_scroll(-2 if arriba else 2, "units")
        self._rueda_inicio = rueda

        # --- 1. saludo + barra para abrir (como la barra de escaneo del punto de venta)
        panel_hero = ui.Panel(centro, bg=C["vidrio"], padx=26, pady=20, radio=ui.RADIO_GR)
        panel_hero.pack(fill="x")
        hero = panel_hero.cuerpo
        fila = tk.Frame(hero, bg=C["vidrio"])
        fila.pack(fill="x")
        try:
            self._logo_inicio = ui.imagen_logo(40)
            tk.Label(fila, image=self._logo_inicio, bg=C["vidrio"]).pack(side="left", padx=(0, 16))
        except Exception:
            pass
        txt = tk.Frame(fila, bg=C["vidrio"])
        txt.pack(side="left", fill="x", expand=True)
        self.lbl_saludo = tk.Label(txt, text="", bg=C["vidrio"], fg=C["texto"], font=F(20, "bold"), anchor="w")
        self.lbl_saludo.pack(fill="x")
        self.lbl_fecha = tk.Label(txt, text="", bg=C["vidrio"], fg=C["texto2"], font=F(11), anchor="w")
        self.lbl_fecha.pack(fill="x")
        angosta = self.winfo_screenwidth() < 1600 or ui.ESCALA_TEXTO > 1.05
        if angosta:                                   # pantallas chicas o letra grande: botones abajo
            caja_btn = tk.Frame(hero, bg=C["vidrio"])
            caja_btn.pack(fill="x", pady=(ui.E(14), 0))
            lado = "left"
        else:
            caja_btn, lado = fila, "right"
        orden = [("Abrir archivo   Ctrl+O", self.abrir, False), ("¿Qué quieres hacer?", self.asistente, True)]
        for texto, cmd, sec in (orden if lado == "right" else orden):
            ui.BotonPrimario(caja_btn, texto, cmd, secundario=sec, tam=11, padx=22 if not sec else 20,
                             pady=10).pack(side=lado, padx=(0, 10) if lado == "left" or sec else 0)

        self.zona = tk.Canvas(hero, bg=C["vidrio"], highlightthickness=0, height=max(60, ui.E(86)), cursor="hand2")
        self.zona.pack(fill="x", pady=(ui.E(18), 0))
        dentro = tk.Frame(self.zona, bg=C["zona"])
        self._zona_win = self.zona.create_window(0, 0, window=dentro, anchor="center")
        tk.Label(dentro, text=icono("abrir"), font=fuente_icono(22), bg=C["zona"], fg=C["goma"]).pack(side="left",
                                                                                                     padx=(0, 16))
        t = tk.Frame(dentro, bg=C["zona"])
        t.pack(side="left")
        tk.Label(t, text="Suelta aquí lo que te mandó el cliente", bg=C["zona"], fg=C["texto"], font=F(13, "bold"),
                 anchor="w").pack(fill="x")
        tk.Label(t, text="PDF, Word (.docx) o fotos — o haz clic para buscarlo en tu equipo", bg=C["zona"],
                 fg=C["texto2"], font=F(10), anchor="w").pack(fill="x")
        self._zona_activa = False
        self.zona.bind("<Configure>", lambda e: self._dibujar_zona())
        for w in (self.zona, dentro, t) + tuple(t.winfo_children()) + tuple(dentro.winfo_children()):
            w.bind("<Button-1>", lambda e: self.abrir())

        # --- 2. acciones rápidas (tus atajos) — o, en modo fácil, todas las tareas con tarjetas grandes
        if self.cfg.get("modo_facil", False):
            from asistente import catalogo
            caja = catalogo(centro, lambda t: self.asistente(t.clave), self.cfg,
                            3 if self.winfo_screenwidth() >= 1600 else 2, bg=C["app"])
            caja.pack(fill="x", pady=(6, 0))
            self.rejilla_acc = None
        else:
            cab_acc = tk.Frame(centro, bg=C["app"])
            cab_acc.pack(fill="x", pady=(ui.E(20), 6))
            tk.Label(cab_acc, text="ACCIONES RÁPIDAS", bg=C["app"], fg=C["texto2"], font=F(9, "bold"),
                     anchor="w").pack(side="left")
            pers = tk.Label(cab_acc, text="✎ Personalizar", bg=C["app"], fg=C["azul"], font=F(9, "bold"),
                            cursor="hand2")
            pers.pack(side="right")
            pers.bind("<Button-1>", lambda e: self.personalizar_acciones())
            todo = tk.Label(cab_acc, text="Ver todas las tareas  ›", bg=C["app"], fg=C["azul"], font=F(9, "bold"),
                            cursor="hand2")
            todo.pack(side="right", padx=16)
            todo.bind("<Button-1>", lambda e: self.asistente())
            self.rejilla_acc = tk.Frame(centro, bg=C["app"])
            self.rejilla_acc.pack(fill="x")
            self._llenar_acciones()

        # --- 3. recientes (con miniatura) + ticket del día
        abajo = tk.Frame(centro, bg=C["app"])
        abajo.pack(fill="x", pady=(ui.E(14), 0))
        abajo.grid_columnconfigure(0, weight=1)
        panel_rec = ui.Panel(abajo, bg=C["vidrio"], padx=20, pady=16, radio=ui.RADIO_GR)
        panel_rec.grid(row=0, column=0, sticky="new")
        izq = panel_rec.cuerpo
        cab = tk.Frame(izq, bg=C["vidrio"])
        cab.pack(fill="x", pady=(0, 10))
        tk.Label(cab, text="Recientes", bg=C["vidrio"], fg=C["texto"], font=F(13, "bold")).pack(side="left")
        lim = tk.Label(cab, text="Borrar lista", bg=C["vidrio"], fg=C["azul"], font=F(9, "bold"), cursor="hand2")
        lim.pack(side="right")
        lim.bind("<Button-1>", lambda e: self._borrar_recientes())
        self.lista_rec = tk.Frame(izq, bg=C["vidrio"])
        self.lista_rec.pack(fill="both", expand=True)

        der = tk.Frame(abajo, bg=C["app"], width=320)
        der.grid(row=0, column=1, sticky="n", padx=(16, 0))
        self.caja_ticket = der
        if self.cfg.get("modo_facil", False):
            der.grid_remove()                         # en modo fácil no se muestra el ticket
        for w in (cv, centro, panel_hero, hero, fila, abajo, panel_rec, izq, self.lista_rec):
            w.bind("<MouseWheel>", rueda, add="+")
            w.bind("<Button-4>", rueda, add="+")
            w.bind("<Button-5>", rueda, add="+")
        self._teclas_inicio()

    def _construir_inicio_goma(self):
        """Inicio del estilo La Goma: saludo grande, zona para soltar, atajos, recientes como hojas
        y el ticket del día a la derecha. Sin tarjetas alrededor de todo: el fondo es el papel.
        Cada bloque es una «ventana» propia dentro del lienzo (no un solo marco que tape todo): así entre
        bloque y bloque se ve el lienzo, donde cae la decoración de temporada (nieve, confeti…)."""
        bg = C["app"]
        f = self.f_inicio = tk.Frame(self.contenedor, bg=bg)
        self.cv_inicio = cv = tk.Canvas(f, bg=bg, highlightthickness=0)
        sb = ttk.Scrollbar(f, orient="vertical", command=cv.yview)
        cv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        cv.pack(side="left", fill="both", expand=True)
        def rueda(e):
            if self._alto_inicio > cv.winfo_height():
                arriba = getattr(e, "delta", 0) > 0 or getattr(e, "num", 0) == 4
                cv.yview_scroll(-2 if arriba else 2, "units")
        self._rueda_inicio = rueda
        self._alto_inicio = 0
        self._pila = []                                  # (widget, item, espacio_arriba)
        self._margen_arriba = 0                          # crece si la temporada trae guirnalda

        def apilar(w, arriba=0):
            item = cv.create_window(0, 0, window=w, anchor="nw")
            self._pila.append((w, item, arriba))
            w.bind("<Configure>", lambda e: self._pedir_acomodo(), add="+")
            return w

        facil = self.cfg.get("modo_facil", False)
        der = tk.Frame(cv, bg=bg, width=290)
        self._item_der = cv.create_window(0, 0, window=der, anchor="nw")
        der.bind("<Configure>", lambda e: self._pedir_acomodo(), add="+")
        self.caja_ticket = der
        self._con_ticket = not facil

        # --- saludo
        self.lbl_saludo = apilar(tk.Label(cv, text="", bg=bg, fg=C["texto"], font=ui.FT(34), anchor="w"))
        self.lbl_fecha = apilar(tk.Label(cv, text="", bg=bg, fg=C["texto2"], font=F(12), anchor="w"), 2)
        self.lbl_temporada = tk.Label(cv, text="", bg=bg, fg=C["goma"], font=F(9, "bold"), anchor="w")
        self._item_temporada = None

        # --- zona para soltar: hoja con borde punteado rosa
        self.zona = apilar(tk.Canvas(cv, bg=bg, highlightthickness=0, height=max(84, ui.E(124)), cursor="hand2"),
                           ui.E(24))
        fz = C["barra"]
        dentro = tk.Frame(self.zona, bg=fz)
        self._zona_win = self.zona.create_window(0, 0, window=dentro, anchor="center")
        tk.Label(dentro, text=icono("abrir"), font=fuente_icono(24), bg=fz, fg=C["goma"]).pack(side="left",
                                                                                              padx=(0, 18))
        t = tk.Frame(dentro, bg=fz)
        t.pack(side="left")
        tk.Label(t, text="Suelta aquí el archivo del cliente", bg=fz, fg=C["texto"], font=ui.FT(16),
                 anchor="w").pack(fill="x")
        tk.Label(t, text="PDF, Word o fotos · o haz clic para buscarlo", bg=fz, fg=C["texto2"], font=F(11),
                 anchor="w").pack(fill="x")
        self._zona_activa = False
        self.zona.bind("<Configure>", lambda e: self._dibujar_zona(), add="+")
        for w in (self.zona, dentro, t) + tuple(t.winfo_children()) + tuple(dentro.winfo_children()):
            w.bind("<Button-1>", lambda e: self.abrir())

        # --- tus atajos — o, en modo fácil, todas las tareas
        cabs = []
        if facil:
            from asistente import catalogo
            caja = catalogo(cv, lambda t: self.asistente(t.clave), self.cfg,
                            3 if self.winfo_screenwidth() >= 1600 else 2, bg=bg)
            apilar(caja, ui.E(20))
            self.rejilla_acc = None
        else:
            cab = apilar(tk.Frame(cv, bg=bg), ui.E(22))
            cabs.append(cab)
            for texto, cmd in (("✎ Personalizar", self.personalizar_acciones),
                               ("Más tareas  Ctrl+K", self.buscador_acciones)):
                l = tk.Label(cab, text=texto, bg=bg, fg=C["texto3"], font=F(9, "bold"), cursor="hand2")
                l.pack(side="right", padx=(14, 0))
                l.bind("<Button-1>", lambda e, c=cmd: c())
                l.bind("<Enter>", lambda e, w=l: w.configure(fg=C["goma"]))
                l.bind("<Leave>", lambda e, w=l: w.configure(fg=C["texto3"]))
            tk.Frame(cab, bg=bg, height=1).pack(side="left")
            self.rejilla_acc = apilar(tk.Frame(cv, bg=bg), 8)
            self._llenar_acciones()

        # --- recientes como hojas de papel
        cab = apilar(tk.Frame(cv, bg=bg), ui.E(26))
        cabs.append(cab)
        tk.Label(cab, text="Recientes", bg=bg, fg=C["texto"], font=ui.FT(16)).pack(side="left")
        lim = tk.Label(cab, text="Borrar lista", bg=bg, fg=C["texto3"], font=F(9, "bold"), cursor="hand2")
        lim.pack(side="right")
        lim.bind("<Button-1>", lambda e: self._borrar_recientes())
        self.lista_rec = apilar(tk.Frame(cv, bg=bg), 10)

        cv.bind("<Configure>", lambda e: self._acomodar_inicio(), add="+")

        for w in [cv, der, self.lista_rec, self.lbl_saludo, self.lbl_fecha] + cabs:
            w.bind("<MouseWheel>", rueda, add="+")
            w.bind("<Button-4>", rueda, add="+")
            w.bind("<Button-5>", rueda, add="+")
        self._teclas_inicio()
        try:
            import temporada
            self.temporada = temporada.Decoracion(self)
        except Exception:
            self.temporada = None

    def _pedir_acomodo(self):
        if getattr(self, "_id_acomodo", None) is None:
            self._id_acomodo = self.after_idle(self._acomodar_inicio)

    def _acomodar_inicio(self):
        """Coloca los bloques del Inicio uno debajo de otro (columna izquierda) y el ticket a la derecha."""
        self._id_acomodo = None
        cv = self.cv_inicio
        w = cv.winfo_width()
        if w < 50:
            return
        ancho = min(int(w * 0.88), 1280)
        x0 = (w - ancho) // 2
        ticket = 290 if self._con_ticket else 0
        hueco = ui.E(48) if ticket else 0
        col = ancho - ticket - hueco
        y = ui.E(34) + self._margen_arriba
        y_inicio = y
        for widget, item, arriba in self._pila:
            y += arriba
            cv.coords(item, x0, y)
            cv.itemconfigure(item, width=col)
            y += widget.winfo_reqheight()
            if widget is self.lbl_fecha and self._item_temporada is not None:
                cv.coords(self._item_temporada, x0, y + 2)
                cv.itemconfigure(self._item_temporada, width=col)
                y += self.lbl_temporada.winfo_reqheight() + 2
        if ticket:
            cv.itemconfigure(self._item_der, state="normal", width=ticket)
            cv.coords(self._item_der, x0 + col + hueco, y_inicio + ui.E(96))
            y = max(y, y_inicio + ui.E(96) + self.caja_ticket.winfo_reqheight())
        else:
            cv.itemconfigure(self._item_der, state="hidden")
        alto = max(cv.winfo_height(), y + 60)
        self._alto_inicio = y + 60
        cv.configure(scrollregion=(0, 0, w, alto))
        clave = (w, alto)
        if getattr(self, "_cuadro_hecho", None) != clave:
            self._cuadro_hecho = clave
            ui.cuadricula(cv, w, alto)
            cv.delete("papel")                    # el centro es papel liso, como antes
            cv.create_rectangle(x0 - 12, 0, x0 + ancho + 12, alto, fill=C["app"], outline="", tags="papel")
            cv.tag_lower("papel")
            if cv.find_withtag("cuadro"):
                cv.tag_lower("cuadro")
        self._geo_inicio = (x0, ancho, col)
        if getattr(self, "temporada", None) is not None:
            self.temporada.al_acomodar()

    def _teclas_inicio(self):
        pass                                          # las teclas F se asignan en _llenar_acciones

    def _llenar_acciones(self):
        """Acciones rápidas desde el catálogo único (tareas.py), con su tecla F."""
        import tareas
        rej = self.rejilla_acc
        if rej is None:
            return
        for w in rej.winfo_children():
            w.destroy()
        for tecla in tareas.TECLAS:
            self.unbind(f"<{tecla}>")
        claves = tareas.acciones_rapidas(self.cfg)
        por_fila = 8 if self.winfo_screenwidth() >= 1600 else 4
        if ui.GOMA:                                   # 4 por renglón; si eliges más, bajan al segundo
            por_fila = 4
        for i, clave in enumerate(claves):
            t = tareas.POR_CLAVE[clave]
            tecla = tareas.TECLAS[i]
            b = ui.BotonRapido(rej, t.icono, t.nombre, t.desc, ui.CAT[t.color],
                               lambda c=clave: self.ejecutar_tarea(c), tecla)
            b.grid(row=i // por_fila, column=i % por_fila, padx=(0 if i % por_fila == 0 else ui.E(10), 0),
                   pady=(0, ui.E(10)),
                   sticky="nsew")
            self.bind(f"<{tecla}>", lambda e, c=clave: self.ejecutar_tarea(c))
        for c in range(por_fila):
            rej.grid_columnconfigure(c, weight=1, uniform="acc")
        for w in [rej] + list(rej.winfo_children()):
            w.bind("<MouseWheel>", self._rueda_inicio, add="+")

    def personalizar_acciones(self):
        from asistente import VentanaPersonalizar
        VentanaPersonalizar(self)

    def reconstruir_inicio(self):
        """Vuelve a armar la pantalla de inicio (tras personalizar o cambiar el modo fácil)."""
        vista = self.vista_actual
        self.f_inicio.destroy()
        self._construir_inicio()
        if vista == "inicio":
            self.vista_actual = None
            self.mostrar("inicio")

    def _saludar(self):
        h = time.localtime()
        saludo = ("¡Buenas noches!" if h.tm_hour < 5 or h.tm_hour >= 19 else
                  "¡Buenos días!" if h.tm_hour < 12 else "¡Buenas tardes!")
        dias = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
        meses = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
                 "noviembre", "diciembre"]
        if ui.GOMA:
            corto = saludo.strip("¡!")
            self.lbl_saludo.config(text=f"{corto}.")
            dec = getattr(self, "temporada", None)
            extra = (dec.saludo() if dec is not None else None) or "¿Qué te trajeron hoy?"
            self.lbl_fecha.config(text=f"{dias[h.tm_wday].capitalize()} {h.tm_mday} de {meses[h.tm_mon - 1]} · "
                                       + extra)
            return
        self.lbl_saludo.config(text=f"{saludo} ¿Qué trabajamos hoy?")
        self.lbl_fecha.config(text=f"{dias[h.tm_wday].capitalize()} {h.tm_mday} de {meses[h.tm_mon - 1]} · "
                                   "Papelería La Goma")

    def _dibujar_zona(self):
        z = self.zona
        w, h = z.winfo_width(), z.winfo_height()
        z.delete("marco")
        col = C["goma"] if self._zona_activa else C["zona_borde"]
        r, x1, y1, x2, y2 = (20 if ui.GOMA else 12), 2, 2, w - 2, h - 2
        pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2,
               x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
        z.create_polygon(pts, smooth=True, fill=C["barra"] if ui.GOMA else C["zona"], outline=col, width=2,
                         dash=(7, 5), tags="marco")
        z.tag_lower("marco")
        z.coords(self._zona_win, w / 2, h / 2)

    def _llenar_ticket(self):
        import estadisticas
        for w in self.caja_ticket.winfo_children():
            w.destroy()
        if self.cfg.get("modo_facil", False):
            return
        hoy = estadisticas.leer()
        if ui.GOMA:
            return self._ticket_goma(hoy)
        tk_ = ui.Ticket(self.caja_ticket)
        tk_.pack(fill="x")
        tk_.titulo("HOY EN EL MOSTRADOR", time.strftime("%d/%m/%Y"))
        tk_.linea()
        total = int(hoy.get("hojas_color", 0)) + int(hoy.get("hojas_bn", 0))
        tk_.numero_grande(total, "hojas impresas hoy")
        tk_.barra_color(int(hoy.get("hojas_color", 0)), int(hoy.get("hojas_bn", 0)))
        tk_.grafica_horas(hoy.get("por_hora", {}))
        tk_.linea()
        tk_.renglon("Archivos abiertos", str(hoy.get("abiertos", 0)))
        tk_.renglon("Trabajos mandados", str(hoy.get("trabajos", 0)))
        tk_.renglon("Convertidos", str(hoy.get("convertidos", 0)))
        tk_.enlace("Ver historial de impresiones →", self.historial)
        tk_.linea()
        imp_c = self.cfg.get("impresora_pred") or "La de Windows"
        imp_bn = self.cfg.get("impresora_bn_pred") or "—"
        tk_.texto("IMPRESORAS", C["texto3"], 8)
        tk_.renglon("Color", imp_c if len(imp_c) < 26 else imp_c[:24] + "…")
        tk_.renglon("B/N", imp_bn if len(imp_bn) < 26 else imp_bn[:24] + "…")
        tk_.enlace("Cambiar en Configuración →", self.configuracion)
        tk_.linea()
        tk_.texto(f"Lector PDF La Goma · v{VERSION}", C["texto3"], 8)
        for w in [tk_, tk_.cuerpo] + list(tk_.cuerpo.winfo_children()):
            w.bind("<MouseWheel>", self._rueda_inicio, add="+")

    def _ticket_goma(self, hoy):
        """Ticket del día como uno de caja de verdad: letra de caja registradora y borde troquelado."""
        tk_ = ui.Ticket(self.caja_ticket)
        tk_.pack(fill="x")
        tk_.titulo("PAPELERÍA LA GOMA", "Hoy · " + time.strftime("%d/%m/%Y"))
        tk_.linea()
        color, bn = int(hoy.get("hojas_color", 0)), int(hoy.get("hojas_bn", 0))
        tk_.numero_grande(color + bn, "hojas\nimpresas")
        tk_.linea()
        tk_.renglon("A color", str(color))
        tk_.renglon("Blanco y negro", str(bn))
        tk_.renglon("Trabajos", str(hoy.get("trabajos", 0)))
        tk_.renglon("Convertidos", str(hoy.get("convertidos", 0)))
        tk_.enlace("Ver historial →", self.historial)
        tk_.linea()
        l = tk.Label(tk_.cuerpo, text="¡Gracias por su preferencia!", bg=C["campo"], fg=C["texto3"],
                     font=ui.FM(9), anchor="center")
        l.pack(fill="x")
        for w in [tk_, tk_.cuerpo] + list(tk_.cuerpo.winfo_children()):
            w.bind("<MouseWheel>", self._rueda_inicio, add="+")

    def _llenar_recientes(self):
        self._saludar()
        self._llenar_ticket()
        lr = self.lista_rec
        for w in lr.winfo_children():
            w.destroy()
        rec = [r for r in self._recientes()][:10]
        if not rec:
            ui.ilustracion(lr, "recientes", "Aún no has abierto archivos",
                           "Los que abras aparecerán aquí con su vista previa.\n"
                           "Arrastra un archivo a la zona de arriba para empezar.",
                           bg=lr.cget("bg")).pack(fill="x")
            return
        self._img_rec = {}
        self._tarjetas_rec = [self._tarjeta_reciente(lr, r) for r in rec]
        self._por_fila_rec = None
        self._acomodar_recientes()
        lr.bind("<Configure>", lambda e: self._acomodar_recientes())
        self.after(60, lambda: self._miniaturas_recientes(rec))

    def _acomodar_recientes(self):
        ancho = self.lista_rec.winfo_width()
        if ancho < 200:
            ancho = min(self.cv_inicio.winfo_width() * 0.9, 1500) - 380
        por_fila = max(2, int(ancho // 182))
        if por_fila == self._por_fila_rec:
            return
        self._por_fila_rec = por_fila
        for k, t in enumerate(self._tarjetas_rec):
            t.grid(row=k // por_fila, column=k % por_fila, padx=(0, 12), pady=(0, 12), sticky="nw")

    def _tarjeta_reciente(self, padre, r):
        existe = os.path.exists(r["ruta"])
        panel = ui.Panel(padre, bg=C["barra"], padx=8, pady=8, radio=ui.RADIO_MED, cursor="hand2" if existe else "")
        f = panel.cuerpo
        lienzo = tk.Canvas(f, width=150, height=150, bg=C["barra"], highlightthickness=0)
        lienzo.pack()
        ui.rect_redondeado(lienzo, 1, 1, 149, 149, ui.RADIO_CH, fill=C["suave"], outline="", tags="hoja")
        lienzo.create_text(75, 75, text="PDF" if existe else "Ya no\nestá aquí", fill=C["texto3"],
                           font=F(12 if existe else 9, "bold"), justify="center", tags="txt")
        nombre = os.path.basename(r["ruta"])
        corto = nombre if len(nombre) <= 22 else nombre[:20] + "…"
        tk.Label(f, text=corto, bg=C["barra"], fg=C["texto"] if existe else C["texto3"], font=F(9, "bold"),
                 anchor="w", width=20).pack(fill="x", pady=(6, 0))
        if existe:
            info = tk.Label(f, text=self._hace(r.get("t", 0)), bg=C["barra"], fg=C["texto2"], font=F(8),
                            anchor="w")
            info.pack(fill="x")
        else:   # se movió, se borró o estaba en una USB: se ve apagada y se puede quitar de la lista
            fila = tk.Frame(f, bg=C["barra"])
            fila.pack(fill="x")
            info = tk.Label(fila, text="Se movió o se borró · ", bg=C["barra"], fg=C["texto3"], font=F(8),
                            anchor="w")
            info.pack(side="left")
            q = tk.Label(fila, text="Quitar", bg=C["barra"], fg=C["goma"], font=F(8, "bold"), cursor="hand2")
            q.pack(side="left")
            q.bind("<Button-1>", lambda e, p=r["ruta"]: self._quitar_reciente(p))
            ui.Tooltip(lienzo, r["ruta"])
        panel._lienzo, panel._info, panel._ruta = lienzo, info, r["ruta"]
        if existe:
            ui.Tooltip(panel, r["ruta"])
            for w in panel.partes():
                w.bind("<Button-1>", lambda e, p=r["ruta"]: self.abrir(p))
                w.bind("<Enter>", lambda e: panel.elevar(C["goma"]))
                w.bind("<Leave>", lambda e: ui._salir_de(panel, e))
        for w in panel.partes():
            w.bind("<MouseWheel>", self._rueda_inicio, add="+")
        self._img_rec[r["ruta"]] = panel
        return panel

    def _miniaturas_recientes(self, rec):
        """Vista previa de la primera página de cada reciente (se guarda en caché para la próxima vez)."""
        import hashlib
        carpeta = os.path.join(CARPETA_CONFIG, "miniaturas")
        pendientes = []
        for r in rec:
            ruta = r["ruta"]
            try:
                st = os.stat(ruta)
            except OSError:
                continue
            clave = hashlib.sha1(f"{ruta}|{st.st_mtime}|{st.st_size}".encode("utf-8")).hexdigest()[:20]
            png, meta = os.path.join(carpeta, clave + ".png"), os.path.join(carpeta, clave + ".json")
            if os.path.exists(png):
                self._poner_miniatura(ruta, png, meta)
            else:
                pendientes.append((ruta, png, meta))
        if not pendientes:
            return

        def trabajo():
            os.makedirs(carpeta, exist_ok=True)
            for ruta, png, meta in pendientes:
                try:
                    with pymupdf.open(ruta) as d:
                        if d.needs_pass:
                            info = {"paginas": 0, "protegido": True}
                        else:
                            p = d[0]
                            z = 150 / max(p.rect.width, p.rect.height)
                            p.get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False).save(png)
                            info = {"paginas": len(d)}
                    with open(meta, "w", encoding="utf-8") as fm:
                        json.dump(info, fm)
                except Exception:
                    continue
                self.after(0, lambda r=ruta, a=png, m=meta: self._poner_miniatura(r, a, m))
        threading.Thread(target=trabajo, daemon=True).start()

    def _poner_miniatura(self, ruta, png, meta):
        f = getattr(self, "_img_rec", {}).get(ruta)
        if f is None or not f.winfo_exists():
            return
        try:
            with open(meta, encoding="utf-8") as fm:
                info = json.load(fm)
        except Exception:
            info = {}
        if info.get("protegido"):
            f._lienzo.itemconfigure("txt", text="🔒\nProtegido")
        elif os.path.exists(png):
            try:
                img = tk.PhotoImage(file=png)
            except tk.TclError:
                return
            f._img = img
            f._lienzo.delete("txt")
            f._lienzo.create_image(75, 75, image=img)
        if info.get("paginas"):
            base = getattr(f, "_info_base", None) or f._info.cget("text")
            f._info_base = base
            f._info.config(text=f"{info['paginas']} pág. · {base}")

    @staticmethod
    def _hace(t):
        s = time.time() - t
        if s < 3600:
            return "Hace unos minutos"
        if s < 86400:
            return f"Hace {int(s // 3600)} h"
        if s < 86400 * 7:
            return f"Hace {int(s // 86400)} día(s)"
        return time.strftime("%d/%m/%Y", time.localtime(t))

    def _recientes(self):
        try:
            with open(RUTA_RECIENTES, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []

    def _agregar_reciente(self, ruta):
        if self.cfg.get("modo_discreto", False):            # modo discreto: no queda rastro
            return
        ruta = os.path.abspath(ruta)
        rec = [r for r in self._recientes() if os.path.normcase(r["ruta"]) != os.path.normcase(ruta)]
        rec.insert(0, {"ruta": ruta, "t": time.time()})
        windows11.reciente(ruta)                            # también en el clic derecho del ícono (Windows)
        try:
            os.makedirs(CARPETA_CONFIG, exist_ok=True)
            with open(RUTA_RECIENTES, "w", encoding="utf-8") as f:
                json.dump(rec[:20], f, ensure_ascii=False, indent=1)
        except Exception:
            pass

    def _quitar_reciente(self, ruta):
        """Quita un archivo de la lista (el archivo no se toca)."""
        rec = [r for r in self._recientes() if os.path.normcase(r["ruta"]) != os.path.normcase(ruta)]
        try:
            with open(RUTA_RECIENTES, "w", encoding="utf-8") as f:
                json.dump(rec, f, ensure_ascii=False, indent=1)
        except Exception:
            pass
        if getattr(self, "lista_rec", None) is not None and self.lista_rec.winfo_exists():
            self._llenar_recientes()

    def _mini_reciente(self, ruta, alto=34):
        """Miniatura chiquita de la primera página (de la caché del inicio), o None si aún no existe."""
        import hashlib
        try:
            st = os.stat(ruta)
        except OSError:
            return None
        clave = hashlib.sha1(f"{ruta}|{st.st_mtime}|{st.st_size}".encode("utf-8")).hexdigest()[:20]
        png = os.path.join(CARPETA_CONFIG, "miniaturas", clave + ".png")
        cache = self.__dict__.setdefault("_minis_menu", {})
        if png in cache:
            return cache[png]
        if not os.path.exists(png):
            return None
        try:
            from PIL import Image, ImageTk
            im = Image.open(png)
            im.thumbnail((round(alto * 0.8 * ui.ESCALA_TEXTO), round(alto * ui.ESCALA_TEXTO)))
            foto = ImageTk.PhotoImage(im, master=self)
        except Exception:
            return None
        cache[png] = foto
        return foto

    def _borrar_recientes(self):
        try:
            os.remove(RUTA_RECIENTES)
        except OSError:
            pass
        self._llenar_recientes()

    def _con_doc(self, accion):
        """Si no hay documento abierto, pide uno y luego ejecuta la acción."""
        if not self.doc and not self.abrir():
            return
        accion()

    def unir_desde_inicio(self, rutas=None):
        rutas = rutas or filedialog.askopenfilenames(title="Elige los PDF a combinar (en orden)",
                                                     filetypes=[("PDF", "*.pdf")])
        if not rutas:
            return
        if len(rutas) == 1:
            self.abrir(rutas[0])
            return
        nuevo = pymupdf.open()
        try:
            core.unir(nuevo, rutas)
        except Exception as ex:
            messagebox.showerror(APP, f"No se pudo combinar:\n{ex}")
            return
        self._cargar_doc(nuevo, None)
        self.actual.sugerido = "Combinado"
        self.modificado = True
        self._marcar_pestanas()
        self.aviso(f"Se combinaron {len(rutas)} archivos ({len(nuevo)} páginas). Usa Guardar para crear el PDF.")

    # ================================================================ visor
    def _construir_visor(self):
        v = self.f_visor = tk.Frame(self.contenedor, bg=C["app"])

        # riel izquierdo: herramientas rápidas (estilo La Goma: solo íconos, sobre el mismo papel)
        goma = ui.GOMA
        bg_riel = C["app"] if goma else C["barra"]
        riel = tk.Frame(v, bg=bg_riel, width=int((64 if goma else 78) * ui.ESCALA_TEXTO))
        riel.pack(side="left", fill="y")
        riel.pack_propagate(False)
        if not goma:
            tk.Frame(v, bg=C["borde"], width=1).pack(side="left", fill="y")
        self.btn_modos = {}
        tk.Frame(riel, bg=bg_riel, height=8).pack()
        kw_riel = dict(bg=bg_riel, vertical=True, lado_tip="derecha", tam=15, padx=6, pady=(9 if goma else 6))
        for clave, ic, tip, nombre in MODOS:
            b = ui.BotonIcono(riel, ic, lambda c=clave: self.set_modo(c), tip=tip if not goma else f"{nombre} · {tip}",
                              texto=None if goma else nombre, **kw_riel)
            b.pack(pady=1, fill="x", padx=(8 if goma else 6))
            self.btn_modos[clave] = b
        ui.separador_h(riel, pady=6, padx=(18 if goma else 10))
        self.btn_panel_pags = ui.BotonIcono(riel, "paginas", self.alternar_miniaturas, tip="Miniaturas de página",
                                            texto=None if goma else "Páginas", **kw_riel)
        self.btn_panel_pags.pack(pady=1, fill="x", padx=(8 if goma else 6))
        self.btn_panel_pags.set_activo(True)
        ui.BotonIcono(riel, "buscar", self.abrir_busqueda, tip="Buscar en el documento  (Ctrl+F)",
                      texto=None if goma else "Buscar", **kw_riel).pack(pady=1, fill="x", padx=(8 if goma else 6))
        if goma:
            # el panel «Todas las herramientas» y la guía bajan al riel izquierdo (no hay riel derecho)
            self.btn_panel_her = ui.BotonIcono(riel, "herramientas", self.alternar_herramientas,
                                               tip="Todas las herramientas", **kw_riel)
            self.btn_panel_her.pack(pady=1, fill="x", padx=8)
            ui.BotonIcono(riel, "ayuda", self.ayuda, tip="Guía rápida  (F1)", **kw_riel).pack(
                side="bottom", pady=10, fill="x", padx=8)

        # panel de miniaturas
        self.panel_pags = tk.Frame(v, bg=C["panel"], width=int(196 * self._esc_ui))
        self.panel_pags.pack(side="left", fill="y")
        self.panel_pags.pack_propagate(False)
        self.sep_pags = tk.Frame(v, bg=C["borde"], width=1)
        self.sep_pags.pack(side="left", fill="y")
        cab = tk.Frame(self.panel_pags, bg=C["panel"])
        cab.pack(fill="x", padx=(12, 4), pady=(10, 2))
        tk.Label(cab, text="Páginas", bg=C["panel"], fg=C["texto"], font=F(10, "bold")).pack(side="left")
        for ic, cmd, tip in (("eliminar", self.eliminar, "Eliminar página"),
                             ("rotar", lambda: self.rotar(90), "Rotar página"),
                             ("agregar", self.unir, "Insertar PDF al final")):
            ui.BotonIcono(cab, ic, cmd, tip=tip, bg=C["panel"], tam=11, padx=5, pady=3).pack(side="right")
        tk.Label(self.panel_pags, text="Arrastra para reordenar.\nClic derecho para más opciones.", bg=C["panel"],
                 fg=C["texto3"], font=F(8), justify="left").pack(anchor="w", padx=12)
        cont = tk.Frame(self.panel_pags, bg=C["panel"])
        cont.pack(fill="both", expand=True, pady=(6, 0))
        self.cv_mini = tk.Canvas(cont, bg=C["panel"], highlightthickness=0, width=int(180 * self._esc_ui))
        sb = ttk.Scrollbar(cont, orient="vertical", command=self.cv_mini.yview)
        self.cv_mini.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.cv_mini.pack(side="left", fill="both", expand=True)
        self.cv_mini.bind("<MouseWheel>", lambda e: self.cv_mini.yview_scroll(-e.delta // 120, "units"))
        self.cv_mini.bind("<Button-4>", lambda e: self.cv_mini.yview_scroll(-1, "units"))
        self.cv_mini.bind("<Button-5>", lambda e: self.cv_mini.yview_scroll(1, "units"))
        self.cv_mini.bind("<ButtonPress-1>", self._mini_abajo)
        self.cv_mini.bind("<B1-Motion>", self._mini_mueve)
        self.cv_mini.bind("<ButtonRelease-1>", self._mini_arriba)
        self.cv_mini.bind("<Button-3>", self._mini_menu)

        # riel derecho + panel de herramientas (el estilo La Goma no tiene riel derecho)
        if not goma:
            rdcho = tk.Frame(v, bg=C["barra"], width=50)
            rdcho.pack(side="right", fill="y")
            rdcho.pack_propagate(False)
            tk.Frame(v, bg=C["borde"], width=1).pack(side="right", fill="y")
            tk.Frame(rdcho, bg=C["barra"], height=8).pack()
            self.btn_panel_her = ui.BotonIcono(rdcho, "herramientas", self.alternar_herramientas,
                                               tip="Todas las herramientas", bg=C["barra"], lado_tip="izquierda",
                                               tam=15, padx=10, pady=9)
            self.btn_panel_her.pack(pady=2)
            ui.BotonIcono(rdcho, "imprimir", self.imprimir, tip="Imprimir", bg=C["barra"], lado_tip="izquierda",
                          tam=15, padx=10, pady=9).pack(pady=2)
            ui.BotonIcono(rdcho, "ayuda", self.ayuda, tip="Guía rápida  (F1)", bg=C["barra"], lado_tip="izquierda",
                          tam=15, padx=10, pady=9).pack(side="bottom", pady=8)
        self.btn_panel_her.set_activo(True)
        self.panel_her = tk.Frame(v, bg=C["barra"], width=int(292 * self._esc_ui))
        self.panel_her.pack(side="right", fill="y")
        self.panel_her.pack_propagate(False)
        self.sep_her = tk.Frame(v, bg=C["borde"], width=1)
        self.sep_her.pack(side="right", fill="y")
        self._llenar_herramientas()

        # centro: lienzo + controles flotantes
        self.centro = tk.Frame(v, bg=C["lienzo"])
        self.centro.pack(side="left", fill="both", expand=True)
        self.cv = tk.Canvas(self.centro, bg=C["lienzo"], highlightthickness=0)
        sx = ttk.Scrollbar(self.centro, orient="horizontal", command=self.cv.xview)
        sy = ttk.Scrollbar(self.centro, orient="vertical", command=self.cv.yview)
        self.cv.configure(xscrollcommand=lambda a, b: (sx.set(a, b), self._fondo_flotantes()),
                          yscrollcommand=lambda a, b: (sy.set(a, b), self._fondo_flotantes()))
        sy.pack(side="right", fill="y")
        sx.pack(side="bottom", fill="x")
        self.cv.pack(side="left", fill="both", expand=True)
        self.cv.bind("<ButtonPress-1>", self._raton_abajo)
        self.cv.bind("<B1-Motion>", self._raton_mueve)
        self.cv.bind("<ButtonRelease-1>", self._raton_arriba)
        self.cv.bind("<MouseWheel>", self._rueda)
        self.cv.bind("<Button-4>", lambda e: self._rueda(e, 120))
        self.cv.bind("<Button-5>", lambda e: self._rueda(e, -120))
        self.cv.bind("<Button-3>", self._menu_lienzo)
        self.cv.bind("<Motion>", self._sobre_lienzo)
        self.cv.bind("<Configure>", lambda e: self._recentrar())

        self._pastilla()
        self._barra_busqueda()
        self._barra_propiedades()
        self._barra_recorte()
        self._tarjeta_blancas()
        self._rec = None

    def _llenar_herramientas(self):
        p = self.panel_her
        cab = tk.Frame(p, bg=C["barra"])
        cab.pack(fill="x", padx=(16, 6), pady=(12, 4))
        tk.Label(cab, text="Todas las herramientas", bg=C["barra"], fg=C["texto"], font=F(11, "bold")).pack(side="left")
        ui.BotonIcono(cab, "cerrar", self.alternar_herramientas, tip="Ocultar panel", bg=C["barra"], tam=9,
                      padx=6, pady=4).pack(side="right")
        cont = tk.Frame(p, bg=C["barra"])
        cont.pack(fill="both", expand=True)
        cv = tk.Canvas(cont, bg=C["barra"], highlightthickness=0)
        sb = ttk.Scrollbar(cont, orient="vertical", command=cv.yview)
        lista = tk.Frame(cv, bg=C["barra"])
        lista.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))
        win = cv.create_window(0, 0, window=lista, anchor="nw")
        cv.bind("<Configure>", lambda e: cv.itemconfigure(win, width=e.width))
        cv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        cv.pack(side="left", fill="both", expand=True)

        def rueda(e):
            arriba = getattr(e, "delta", 0) > 0 or getattr(e, "num", 0) == 4
            cv.yview_scroll(-2 if arriba else 2, "units")

        # Imprimir va primero: es lo que más se usa en el mostrador
        principal = ui.BotonPrimario(lista, "Imprimir   Ctrl+P", self.imprimir, tam=12, padx=26, pady=10)
        principal.pack(anchor="w", padx=16, pady=(10, 2))
        ui.Tooltip(principal, "Imprimir el documento abierto, con vista previa y opciones")
        secciones = [
            ("IMPRIMIR", ui.CAT["imprimir"], [
                ("imprimir", "Imprimir", "Con vista previa y opciones", self.imprimir),
                ("copiar", "Imprimir varios archivos", "PDF, Word e imágenes de una vez", self.imprimir_varios),
                ("lista", "Historial de impresiones", "Qué se imprimió, cuándo y cuántas hojas", self.historial),
                ("folleto", "Imprimir folleto", "Doblar a la mitad y grapar", lambda: self.imprimir(modo="folleto")),
                ("paginas", "Varias por hoja", "2, 4, 6, 9 o 16 páginas", lambda: self.imprimir(modo="nup")),
                ("texto_ext", "Libro 2 en 1", "Dos páginas por hoja, como libro abierto", lambda: self.imprimir(modo="libro")),
                ("ajustar", "Póster", "Amplía una página de 2×2 hasta 12×12 hojas", lambda: self.imprimir(modo="poster")),
            ]),
            ("PAPELERÍA", ui.CAT["firmar"], [
                ("word", "Word e imágenes a PDF", "Convierte .docx, fotos e imágenes", self.convertir_a_pdf),
                ("word", "PDF a Word", "Para editar el documento en Word", self.a_word),
                ("imagen", "Fotos a PDF", "Fotos del celular a un PDF limpio", self.fotos_a_pdf),
                ("comprimir", "Comprimir PDF", "Reduce el tamaño del archivo", self.comprimir),
                ("config", "Configuración", "Impresión, OCR, apariencia…", self.configuracion),
            ]),
            ("ORGANIZAR PÁGINAS", ui.CAT["organizar"], [
                ("unir", "Combinar archivos", "Agrega otros PDF al final", self.unir),
                ("dividir", "Extraer páginas", "Guarda un rango como PDF nuevo", self.extraer_paginas),
                ("copiar", "Dividir en archivos", "Una página por archivo", self.dividir_todo),
                ("rotar", "Rotar todas", "Gira el documento completo", self.rotar_todas),
                ("mover", "Mover página a…", "Cambia la posición de la página actual", self.mover_a),
                ("ajustar", "Cambiar tamaño de páginas", "Todo a carta, oficio, A4…", self.cambiar_tamano),
            ]),
            ("PROTEGER", ui.CAT["ocr"], [
                ("candado", "Proteger con contraseña", "Copia que pide contraseña al abrir", self.proteger),
                ("candado_abierto", "Quitar contraseña", "Si sabes la contraseña del PDF", self.quitar_contrasena),
            ]),
            ("COMENTAR", ui.CAT["comentar"], [
                ("resaltar", "Resaltar", "Marca texto con color", lambda: self.set_modo("resaltar")),
                ("subrayar", "Subrayar", "Línea roja bajo el texto", lambda: self.set_modo("subrayar")),
                ("nota", "Comentario", "Nota adhesiva en la página", lambda: self.set_modo("nota")),
                ("texto", "Agregar texto", "Escribe sobre el PDF", lambda: self.set_modo("texto")),
                ("borrador", "Quitar comentarios", "De la página actual", self.quitar_anotaciones),
            ]),
            ("RELLENAR Y FIRMAR", ui.CAT["firmar"], [
                ("firma", "Firmar", "Coloca tu firma guardada", lambda: self.set_modo("firma")),
                ("texto", "Dibujar firma", "Crea o cambia tu firma", self.dibujar_firma),
                ("imagen", "Firma desde imagen", "Usa un PNG o JPG (sello)", self.elegir_firma),
            ]),
            ("EXPORTAR", ui.CAT["exportar"], [
                ("tabla", "Tablas a Excel", "Una hoja por tabla detectada", self.extraer_tablas),
                ("texto_ext", "Texto a .txt", "Todo el texto del documento", self.extraer_texto),
                ("copiar", "Copiar texto", "De la página actual", self.copiar_texto),
                ("imagen", "Página a imagen", "PNG de alta resolución", self.pagina_png),
            ]),
            ("RECONOCER TEXTO (OCR)", ui.CAT["ocr"], [
                ("ocr", "Hacer PDF buscable", "Para documentos escaneados", self.ocr_documento),
                ("buscar", "Leer esta página", "Muestra el texto reconocido", self.ocr_pagina),
            ]),
        ]
        for titulo, color, filas in secciones:
            tk.Label(lista, text=titulo, bg=C["barra"], fg=C["texto3"], font=F(8, "bold"),
                     anchor="w").pack(fill="x", padx=16, pady=(12, 2))
            for ic, t, d, cmd in filas:
                ui.FilaHerramienta(lista, ic, t, d, color, cmd).pack(fill="x", padx=6)
        self._bind_rueda_rec(cv, rueda)

    def _bind_rueda_rec(self, w, f):
        w.bind("<MouseWheel>", f, add="+")
        w.bind("<Button-4>", f, add="+")
        w.bind("<Button-5>", f, add="+")
        for h in w.winfo_children():
            self._bind_rueda_rec(h, f)

    def alternar_herramientas(self):
        if self.panel_her.winfo_manager():
            self.panel_her.pack_forget()
            self.sep_her.pack_forget()
            self.btn_panel_her.set_activo(False)
        else:
            self.centro.pack_forget()
            self.sep_her.pack(side="right", fill="y")
            self.panel_her.pack(side="right", fill="y")
            self.centro.pack(side="left", fill="both", expand=True)
            self.btn_panel_her.set_activo(True)
        self.after(30, self._recentrar)

    def alternar_miniaturas(self):
        if self.panel_pags.winfo_manager():
            self.panel_pags.pack_forget()
            self.sep_pags.pack_forget()
            self.btn_panel_pags.set_activo(False)
        else:
            self.centro.pack_forget()
            self.panel_pags.pack(side="left", fill="y")
            self.sep_pags.pack(side="left", fill="y")
            self.centro.pack(side="left", fill="both", expand=True)
            self.btn_panel_pags.set_activo(True)
        self.after(30, self._recentrar)

    # --- pastilla flotante de navegación / zoom
    def _pastilla(self):
        """Cápsula flotante de abajo: [✓ Impreso 20:36] · páginas · zoom · ajustar.
        Lo que no aplica se esconde (sin impresión hoy, o un PDF de una sola hoja)."""
        self.pastilla = ui.Panel(self.centro, bg=C["barra"], radio=ui.PILDORA, padx=10, pady=3, sombra=True,
                                 borde=True)
        p = self.pastilla.cuerpo
        kw = dict(bg=C["barra"], tam=12, padx=8, pady=6, lado_tip="arriba")
        # leyenda de impreso (solo si ya salió hoy)
        self.f_impreso = tk.Frame(p, bg=C["barra"])
        self.pil_impreso = ui.Pildora(self.f_impreso, "✓ Impreso", fg=C["ok"], bg=C["ok2"], tam=9, padx=10,
                                      pady=3, cursor="hand2", comando=self.atajo_imprimir)
        self.pil_impreso.pack(side="left", padx=(4, 0))
        self.tip_impreso = ui.Tooltip(self.pil_impreso, "", "arriba")
        tk.Frame(self.f_impreso, bg=C["borde"], width=1, height=22).pack(side="left", padx=(10, 4))
        # páginas (solo si hay más de una)
        self.f_nav_pag = tk.Frame(p, bg=C["barra"])
        n = self.f_nav_pag
        ui.BotonIcono(n, "arriba", lambda: self.ir(self.pagina - 1), tip="Página anterior  (RePág)", **kw).pack(side="left")
        self.var_pag = tk.StringVar(value="1")
        e = tk.Entry(n, textvariable=self.var_pag, width=3, justify="center", relief="flat", bg=C["suave"],
                     font=F(11, "bold"), highlightthickness=1, highlightbackground=C["borde"],
                     highlightcolor=C["goma"], fg=C["texto"], insertbackground=C["texto"])
        e.pack(side="left", padx=(2, 0), ipady=4)
        e.bind("<Return>", lambda ev: (self._ir_entrada(), self.cv.focus_set()))
        e.bind("<FocusIn>", lambda ev: e.select_range(0, "end"))
        self.lbl_total = tk.Label(n, text="de 1", bg=C["barra"], fg=C["texto2"], font=F(10))
        self.lbl_total.pack(side="left", padx=(6, 0))
        ui.BotonIcono(n, "abajo", lambda: self.ir(self.pagina + 1), tip="Página siguiente  (AvPág)", **kw).pack(side="left")
        tk.Frame(n, bg=C["borde"], width=1, height=22).pack(side="left", padx=4)
        # zoom
        self.f_zoom = tk.Frame(p, bg=C["barra"])
        z = self.f_zoom
        ui.BotonIcono(z, "zoom_menos", lambda: self.set_zoom(self.zoom / 1.2), tip="Alejar  (Ctrl −)", **kw).pack(side="left")
        self.lbl_zoom = tk.Label(z, text="100% ▾", bg=C["barra"], fg=C["texto"], font=F(10, "bold"), width=7,
                                 cursor="hand2", pady=4)
        self.lbl_zoom.pack(side="left")
        self.lbl_zoom.bind("<Button-1>", self._menu_zoom)
        self.lbl_zoom.bind("<Enter>", lambda ev: self.lbl_zoom.configure(bg=C["hover"]))
        self.lbl_zoom.bind("<Leave>", lambda ev: self.lbl_zoom.configure(bg=C["barra"]))
        ui.Tooltip(self.lbl_zoom, "Elegir zoom, ajustar al ancho o ver la página completa", "arriba")
        ui.BotonIcono(z, "zoom_mas", lambda: self.set_zoom(self.zoom * 1.2), tip="Acercar  (Ctrl +)", **kw).pack(side="left")
        ui.BotonIcono(z, "ajustar", self.alternar_ajuste,
                      tip="Ajustar: al ancho ↔ página completa  (Ctrl+0)", **kw).pack(side="left", padx=(0, 2))
        self.f_nav_pag.pack(side="left")
        self.f_zoom.pack(side="left")
        self._ajuste = None

    def alternar_ajuste(self):
        """Un solo botón: si ya está al ancho, muestra la página completa (y al revés)."""
        if self._ajuste is None and self.doc:            # recién abierto: ¿el zoom ya es «al ancho»?
            ancho = (self.cv.winfo_width() - 2 * MARGEN - 20) / self.doc[self.pagina].rect.width
            self._ajuste = "ancho" if abs(self.zoom - ancho) / ancho < 0.08 else "pagina"
        if self._ajuste == "ancho":
            self.ajustar_pagina()
            self._ajuste = "pagina"
        else:
            self.ajustar_ancho()
            self._ajuste = "ancho"

    def _actualizar_pastilla(self):
        """Muestra u oculta las partes de la cápsula según el documento actual."""
        if not self.doc:
            return
        antes = (self.f_nav_pag.winfo_manager(), self.f_impreso.winfo_manager(), self.pil_impreso._t)
        self._partes_pastilla()
        if antes != (self.f_nav_pag.winfo_manager(), self.f_impreso.winfo_manager(), self.pil_impreso._t):
            self.pastilla._ultimo = None
            self.pastilla.reajustar()                   # la cápsula mide lo que ahora tiene adentro
            self.after_idle(self._colocar_pastilla)

    def _partes_pastilla(self):
        varias = len(self.doc) > 1
        if varias and not self.f_nav_pag.winfo_manager():
            self.f_nav_pag.pack(side="left", before=self.f_zoom)
        elif not varias and self.f_nav_pag.winfo_manager():
            self.f_nav_pag.pack_forget()
        texto, tip = self._marca_impreso(self.actual) if self.actual is not None else (None, None)
        if texto:
            info = estadisticas.impresos_hoy().get(self._nombre_doc(self.actual))
            veces, hora = int(info[0]), info[1]
            leyenda = f"✓ Impreso {hora}" + (f" · ×{veces}" if veces > 1 else "")
            if self.pil_impreso._t != leyenda:
                self.pil_impreso.texto(leyenda)
            self.tip_impreso.texto = tip + "\nClic para imprimir otra vez"
            if not self.f_impreso.winfo_manager():
                self.f_impreso.pack(side="left", before=self.f_nav_pag if varias else self.f_zoom)
        elif self.f_impreso.winfo_manager():
            self.f_impreso.pack_forget()

    def _menu_zoom(self, e):
        m = tk.Menu(self, tearoff=0)
        for z in (50, 75, 100, 125, 150, 200, 300):
            m.add_command(label=f"{z}%", command=lambda z=z: self.set_zoom(z / 100))
        m.add_separator()
        m.add_command(label="Ajustar al ancho", command=self.ajustar_ancho)
        m.add_command(label="Página completa", command=self.ajustar_pagina)
        self.update_idletasks()
        m.tk_popup(self.lbl_zoom.winfo_rootx(), self.lbl_zoom.winfo_rooty() - m.winfo_reqheight() - 6)

    # --- barra de búsqueda flotante
    def _barra_busqueda(self):
        self.f_busq = ui.Panel(self.centro, bg=C["barra"], radio=ui.RADIO_MED, padx=2, pady=2,
                                 sombra=True, borde=True)          # tarjeta flotante con sombra
        b = self.f_busq.cuerpo
        tk.Label(b, text=icono("buscar"), font=fuente_icono(11), bg=C["barra"], fg=C["texto2"]).pack(side="left", padx=(4, 6))
        self.var_buscar = tk.StringVar()
        self.ent_buscar = tk.Entry(b, textvariable=self.var_buscar, width=26, relief="flat", font=F(10),
                                   bg=C["suave"], highlightthickness=1, highlightbackground=C["borde"],
                                   highlightcolor=C["goma"], fg=C["texto"], insertbackground=C["texto"])
        self.ent_buscar.pack(side="left", ipady=4)
        self.ent_buscar.bind("<Return>", lambda e: self.siguiente_resultado(1) if self.resultados else self.buscar())
        self.ent_buscar.bind("<Shift-Return>", lambda e: self.siguiente_resultado(-1))
        self.ent_buscar.bind("<Escape>", lambda e: self.cerrar_busqueda())
        self.var_buscar.trace_add("write", lambda *a: self._busqueda_cambio())
        self.lbl_busq = tk.Label(b, text="", bg=C["barra"], fg=C["texto2"], font=F(9), width=12)
        self.lbl_busq.pack(side="left", padx=4)
        kw = dict(bg=C["barra"], tam=10, padx=5, pady=3)
        ui.BotonIcono(b, "arriba", lambda: self.siguiente_resultado(-1), tip="Anterior  (Mayús+Enter)", **kw).pack(side="left")
        ui.BotonIcono(b, "abajo", lambda: self.siguiente_resultado(1), tip="Siguiente  (Enter / F3)", **kw).pack(side="left")
        ui.BotonIcono(b, "resaltar", self.resaltar_todos, tip="Resaltar todas las coincidencias",
                      texto="Resaltar todo", bg=C["barra"], tam=10, padx=6, pady=3).pack(side="left", padx=4)
        ui.BotonIcono(b, "cerrar", self.cerrar_busqueda, tip="Cerrar  (Esc)", **kw).pack(side="left")

    def abrir_busqueda(self):
        if not self._necesita_doc():
            return
        self.mostrar("visor")
        self._colocar_flotantes(busqueda=True)
        self.ent_buscar.focus_set()
        self.ent_buscar.select_range(0, "end")

    def _colocar_flotantes(self, busqueda=None, propiedades=None):
        """La barra de herramienta va arriba; si la búsqueda también está abierta, va debajo."""
        if busqueda is not None:
            self._busq_vis = busqueda
        if propiedades is not None:
            self._prop_vis = propiedades
        busqueda = getattr(self, "_busq_vis", False)
        propiedades = getattr(self, "_prop_vis", False)
        if propiedades:
            self.f_prop.place(relx=0.5, y=14, anchor="n")
            self.f_prop.lift()
        if busqueda:
            self.f_busq.place(relx=1.0, x=-24, y=66 if propiedades else 14, anchor="ne")
            self.f_busq.lift()
        self.after(30, self._fondo_flotantes)

    def cerrar_busqueda(self):
        self._busq_vis = False
        self.f_busq.place_forget()
        self.resultados, self.idx_resultado = [], -1
        self.lbl_busq.configure(text="")
        if self.doc:
            self._refrescar()
        self.cv.focus_set()

    def _busqueda_cambio(self):
        self.resultados, self.idx_resultado = [], -1
        self.lbl_busq.configure(text="")

    # --- barra contextual de herramienta (color, ayuda, listo)
    def _barra_propiedades(self):
        self.f_prop = ui.Panel(self.centro, bg=C["barra"], radio=ui.RADIO_MED, padx=6, pady=2,
                                 sombra=True, borde=True)          # tarjeta flotante con sombra
        b = self.f_prop.cuerpo
        self.lbl_prop_ico = tk.Label(b, font=fuente_icono(12), bg=C["goma2"], fg=C["goma"], padx=5, pady=2)
        self.lbl_prop_ico.pack(side="left")
        self.lbl_prop = tk.Label(b, text="", bg=C["barra"], fg=C["texto"], font=F(10))
        self.lbl_prop.pack(side="left", padx=(8, 10))
        self.f_colores = tk.Frame(b, bg=C["barra"])
        self.muestras = []
        for i, (nombre, hexa, _) in enumerate(ui.COLORES_MARCADOR):
            c = tk.Canvas(self.f_colores, width=24, height=24, bg=C["barra"], highlightthickness=0, cursor="hand2")
            c.pack(side="left", padx=1)
            c.bind("<Button-1>", lambda e, k=i: self._elegir_color(k))
            ui.Tooltip(c, nombre)
            self.muestras.append((c, hexa))
        self.f_firma_ops = tk.Frame(b, bg=C["barra"])
        cambiar = tk.Label(self.f_firma_ops, text="Cambiar firma", bg=C["barra"], fg=C["azul"], font=F(9, "bold"), cursor="hand2")
        cambiar.pack(side="left")
        cambiar.bind("<Button-1>", lambda e: self.dibujar_firma())
        self.btn_listo = ui.BotonPrimario(b, "Listo", lambda: self.set_modo("ver"), tam=9, padx=14, pady=4, radio=ui.RADIO_CH)
        self.btn_listo.pack(side="right", padx=(10, 0))
        self._pintar_muestras()

    def _pintar_muestras(self):
        for i, (c, hexa) in enumerate(self.muestras):
            c.delete("all")
            if i == self.color_idx:
                c.create_oval(1, 1, 23, 23, outline=C["goma"], width=2)
            c.create_oval(5, 5, 19, 19, fill=hexa, outline="#BDBDBD")

    def _elegir_color(self, k):
        self.color_idx = k
        self._pintar_muestras()

    def _color(self):
        return ui.COLORES_MARCADOR[self.color_idx][2]

    def set_modo(self, m):
        if not self.doc:
            return
        if self.vista_actual != "visor":
            self.mostrar("visor")
        self.modo.set(m)
        for k, b in self.btn_modos.items():
            b.set_activo(k == m)
        cursores = {"ver": "", "nota": "hand2", "texto": "xterm"}
        self.cv.config(cursor=cursores.get(m, "crosshair"))
        if m == "ver":
            self.f_prop.place_forget()
            self._colocar_flotantes(propiedades=False)
            return
        self.lbl_prop_ico.configure(text=icono(m))
        self.lbl_prop.configure(text=AYUDAS_MODO[m])
        self.f_colores.pack_forget()
        self.f_firma_ops.pack_forget()
        if m == "resaltar":
            self.f_colores.pack(side="left", after=self.lbl_prop)
        if m == "firma":
            self.f_firma_ops.pack(side="left", after=self.lbl_prop)
        self._colocar_flotantes(propiedades=True)
        if m == "firma" and not self._ruta_firma:
            self.dibujar_firma()

    # ================================================================ atajos y soltar archivos
    def buscador_acciones(self):
        """Ctrl+K: escribe lo que necesitas («folleto», «a word», un archivo…) y Enter lo hace."""
        import buscador
        actual = self.__dict__.get("_buscador")
        if actual is not None:
            actual.cerrar()
            return
        acciones = buscador.acciones_de(self)
        self._buscador = buscador.BuscadorAcciones(self, acciones, buscador.sugeridas_de(self, acciones))

    def _atajos(self):
        def b(secuencia, accion):
            """Registra el atajo también en mayúscula: así funciona aunque esté activado Bloq Mayús."""
            self.bind(secuencia, accion)
            if secuencia.startswith("<Control-") and len(secuencia) == 11 and secuencia[9].islower():
                self.bind(secuencia[:9] + secuencia[9].upper() + ">", accion)
        b("<Control-o>", lambda e: self.abrir())
        b("<Control-k>", lambda e: (self.buscador_acciones(), "break")[1])     # buscador de acciones
        # página principal: Ctrl+I (de «Inicio») o Alt+Inicio, como en el navegador; otra vez = volver al PDF
        b("<Control-i>", lambda e: (self.ir_inicio(), "break")[1])
        self.bind("<Alt-Home>", lambda e: (self.ir_inicio(), "break")[1])
        # Ctrl+S guarda; Ctrl+Shift+S «Guardar como» (con Bloq Mayús, Ctrl+S sigue siendo Guardar)
        self.bind("<Control-s>", lambda e: self.guardar())
        self.bind("<Control-S>", lambda e: self.guardar_como() if e.state & 0x1 else self.guardar())
        b("<Control-p>", lambda e: self.atajo_imprimir())
        b("<Control-w>", lambda e: self.cerrar_documento())
        b("<Control-Tab>", lambda e: self.siguiente_pestana(1))
        b("<Control-Shift-Tab>", lambda e: self.siguiente_pestana(-1))
        try:
            b("<Control-ISO_Left_Tab>", lambda e: self.siguiente_pestana(-1))
        except tk.TclError:
            pass
        b("<Control-z>", lambda e: None if self._escribiendo() else self.deshacer_accion())
        b("<Control-f>", lambda e: self.abrir_busqueda())
        b("<Control-r>", lambda e: self.rotar(90))
        b("<Control-plus>", lambda e: self.set_zoom(self.zoom * 1.2))
        b("<Control-equal>", lambda e: self.set_zoom(self.zoom * 1.2))
        b("<Control-minus>", lambda e: self.set_zoom(self.zoom / 1.2))
        b("<Control-0>", lambda e: self.alternar_ajuste())
        b("<Prior>", lambda e: self.ir(self.pagina - 1))
        b("<Next>", lambda e: self.ir(self.pagina + 1))
        b("<Home>", lambda e: None if self._escribiendo() else self.ir(0))
        b("<End>", lambda e: None if self._escribiendo() else self.ir(len(self.doc) - 1 if self.doc else 0))
        b("<Alt-Up>", lambda e: self.mover(-1))
        b("<Alt-Down>", lambda e: self.mover(1))
        b("<Delete>", lambda e: None if self._escribiendo() else self.eliminar())
        b("<F3>", lambda e: self.siguiente_resultado(1))
        b("<F1>", lambda e: self.ayuda())
        b("<Escape>", lambda e: self.cerrar_configuracion() if self.vista_actual == "config" else
          (self.set_modo("ver") if self.doc else None))

    def _escribiendo(self):
        return isinstance(self.focus_get(), (tk.Entry, ttk.Entry, tk.Text, ttk.Spinbox))

    def _activar_soltar(self):
        if not DND_FILES or not getattr(self, "dnd_disponible", False):
            return
        try:
            self.drop_target_register(DND_FILES)
            self.dnd_bind("<<Drop>>", self._soltar)
            self.dnd_bind("<<DropEnter>>", lambda e: (setattr(self, "_zona_activa", True), self._dibujar_zona(), e.action)[2])
            self.dnd_bind("<<DropLeave>>", lambda e: (setattr(self, "_zona_activa", False), self._dibujar_zona(), e.action)[2])
        except Exception:
            pass

    def _soltar(self, e):
        self._zona_activa = False
        self._dibujar_zona()
        todas = list(self.tk.splitlist(e.data))
        if not any(r.lower().endswith((".pdf",) + EXT_FOTOS + EXT_WORD) for r in todas):
            self.aviso("Solo se pueden abrir PDF, documentos de Word o fotos.", "error")
            return e.action
        self._abrir_varios(todas)
        return e.action

    def recibir_rutas(self, rutas):
        """Archivos enviados desde otra ventana (doble clic en un PDF con el programa abierto)."""
        t0 = getattr(getattr(self, "servidor", None), "ultimo_t0", None)

        if "lagoma:solo-dialogo" in rutas:        # beta 10: solo la herramienta, sin la ventana principal
            self.after(0, lambda: self._solo_dialogo(rutas))
            return

        def hacer():
            try:
                if self._en_reposo:
                    self._despertar(t0)
                self.deiconify()
                self.lift()
                self.focus_force()
                self.attributes("-topmost", True)
                self.after(300, lambda: self.attributes("-topmost", False))
            except tk.TclError:
                pass
            self._abrir_varios([r for r in rutas if os.path.isfile(r)])
            for r in rutas:
                if r.startswith("lagoma:tarea:"):
                    self.after(300, lambda c=r[13:]: self._tarea_externa(c))
        self.after(0, hacer)

    # ---------------------------------------------------------------- beta 10: herramientas para la ventana web
    def _sueltas(self):
        return [w for w in self.winfo_children() if isinstance(w, tk.Toplevel)]

    def _solo_dialogo(self, rutas):
        """Abre la herramienta pedida (imprimir, credencial…) como ventana propia, sin mostrar la principal."""
        antes = set(self._sueltas())
        self._en_reposo = False
        archivos = [r for r in rutas if os.path.isfile(r)]
        if archivos:
            self._abrir_varios(archivos)
        tareas_ = [r[13:] for r in rutas if r.startswith("lagoma:tarea:")]
        for c in tareas_:
            self._tarea_externa(c)

        def soltar(intento=0):
            nuevas = [w for w in self._sueltas() if w not in antes]
            for w in nuevas:
                try:
                    w.tk.call("wm", "transient", w._w, "")     # que no dependa de la principal escondida
                    w.deiconify()
                    w.lift()
                    w.attributes("-topmost", True)
                    w.after(400, lambda w=w: w.attributes("-topmost", False))
                    w.focus_force()
                except tk.TclError:
                    pass
            if nuevas:
                self.after(1500, self._vigilar_ayudante)
            elif intento < 8:
                self.after(150, lambda: soltar(intento + 1))
            elif self.state() == "withdrawn" and (tareas_ or archivos):
                # la tarea trabaja en la ventana principal (o abrió un diálogo de Windows): se muestra
                try:
                    self.deiconify()
                    self.lift()
                    self.focus_force()
                except tk.TclError:
                    pass
        self.after(120, soltar)

    def _vigilar_ayudante(self):
        """Cuando se cierra la herramienta y la principal sigue escondida: suelta documentos y memoria."""
        try:
            if self.state() != "withdrawn":
                return
            if any(w.winfo_exists() and w.state() != "withdrawn" for w in self._sueltas()):
                self.after(1500, self._vigilar_ayudante)
                return
        except tk.TclError:
            return
        self._a_reposo()

    def _abrir_varios(self, rutas):
        word = [r for r in rutas if r.lower().endswith(EXT_WORD)]
        fotos = [r for r in rutas if r.lower().endswith(EXT_FOTOS)]
        for r in rutas:
            if r.lower().endswith(".pdf"):
                self.abrir(r)
        if word:                                   # Word (y las fotos que vengan con él) → convertir
            self.convertir_a_pdf(word + fotos)
        elif fotos:
            self.fotos_a_pdf(fotos)

    # ================================================================ utilidades
    def aviso(self, texto, tipo="ok"):
        self.toast.mostrar(texto, tipo)

    def _titulo(self):
        if self.doc:
            nombre = os.path.basename(self.ruta) if self.ruta else "Sin título"
            self.title(f"{'● ' if self.modificado else ''}{nombre} — {APP}")
        else:
            self.title(APP)

    def _necesita_doc(self):
        if not self.doc:
            self.aviso("Primero abre un PDF.", "info")
            return False
        return True

    # ================================================================ archivo
    def _confirmar_cambios(self):
        if self.doc and self.modificado:
            r = messagebox.askyesnocancel(APP, "Hay cambios sin guardar. ¿Quieres guardarlos?")
            if r is None:
                return False
            if r:
                return self.guardar()
        return True

    def abrir(self, ruta=None):
        if not ruta:
            ruta = filedialog.askopenfilename(
                title="Abrir", filetypes=[("PDF", "*.pdf"), ("Word (se convierte a PDF)", " ".join("*" + e for e in EXT_WORD)),
                                          ("Todos", "*.*")])
            if not ruta:
                return False
        if ruta.lower().endswith(EXT_WORD):
            self.convertir_a_pdf([ruta])
            return True
        for d in self.docs:
            if d.ruta and os.path.normcase(os.path.abspath(d.ruta)) == os.path.normcase(os.path.abspath(ruta)):
                self.activar(d)
                return True
        try:
            with open(ruta, "rb") as f:
                doc = pymupdf.open("pdf", f.read())       # desde memoria: no bloquea el archivo
        except Exception as ex:
            messagebox.showerror(APP, f"No se pudo abrir el archivo:\n{ex}")
            return False
        if doc.needs_pass:
            for _ in range(3):
                clave = simpledialog.askstring(APP, "Este PDF está protegido. Escribe la contraseña:",
                                               show="•", parent=self)
                if clave is None:
                    return False
                if doc.authenticate(clave):
                    break
            else:
                messagebox.showerror(APP, "Contraseña incorrecta.")
                return False
            # se trabaja sin cifrar en memoria; al guardar se vuelve a poner la misma contraseña
            doc = pymupdf.open("pdf", doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_NONE))
            self._cargar_doc(doc, ruta)
            self.actual.cifrado = clave
            self._agregar_reciente(ruta)
            estadisticas.sumar(abiertos=1)
            self.aviso("PDF protegido: al guardarlo conserva su contraseña. Para quitarla: Papelería › Quitar contraseña.",
                       "info")
            return True
        self._cargar_doc(doc, ruta)
        self._agregar_reciente(ruta)
        estadisticas.sumar(abiertos=1)
        sin_texto = all(not p.get_text("text").strip() for p in doc.pages(0, min(3, len(doc))))
        if sin_texto:
            self.aviso("Este PDF parece escaneado. Usa «Reconocer texto (OCR)» para poder buscar y copiar.", "info")
        return True

    def _cargar_doc(self, doc, ruta):
        d = Documento(doc, ruta)
        self.docs.append(d)
        self.activar(d, nuevo=True)

    def cerrar_documento(self, d=None):
        d = d or self.actual
        if d is None:
            return
        if d.modificado:
            if d is not self.actual:
                self.activar(d)
            if not self._confirmar_cambios():
                return
        i = self.docs.index(d)
        self.docs.remove(d)
        d.doc.close()
        if d is self.actual:
            self.actual = None
            self._img_pagina = None
            self.cv.delete("all")
            self.cv_mini.delete("all")
            for f in (self.f_busq, self.f_prop, self.pastilla):
                f.place_forget()
            self._busq_vis = self._prop_vis = False
            if self.docs:
                self.activar(self.docs[min(i, len(self.docs) - 1)])
                return
            self.mostrar("inicio")
        else:
            self._marcar_pestanas()

    def guardar(self):
        if not self._necesita_doc():
            return False
        if not self.ruta:
            return self.guardar_como()
        return self._guardar_en(self.ruta)

    def guardar_como(self):
        if not self._necesita_doc():
            return False
        base = os.path.splitext(os.path.basename(self.ruta or "documento.pdf"))[0]
        ruta = filedialog.asksaveasfilename(title="Guardar como", defaultextension=".pdf",
                                            initialfile=f"{base}_editado.pdf" if self.ruta else
                                            f"{getattr(self.actual, 'sugerido', None) or 'Combinado'}.pdf",
                                            filetypes=[("PDF", "*.pdf")])
        if not ruta:
            return False
        if self._guardar_en(ruta):
            self.ruta = ruta
            self._agregar_reciente(ruta)
            self._marcar_pestanas()
            self._titulo()
            return True
        return False

    def _guardar_en(self, ruta):
        try:
            fd, tmp = tempfile.mkstemp(suffix=".pdf", dir=os.path.dirname(os.path.abspath(ruta)))
            os.close(fd)
            if self.actual.cifrado:
                core.guardar_con_contrasena(self.doc, tmp, self.actual.cifrado)
            else:
                self.doc.save(tmp, garbage=3, deflate=True)
            os.replace(tmp, ruta)
        except PermissionError:
            messagebox.showerror(APP, "No se pudo guardar: el archivo está abierto en otro programa "
                                      "(Acrobat, navegador…). Ciérralo o usa «Guardar como».")
            return False
        except Exception as ex:
            messagebox.showerror(APP, f"No se pudo guardar:\n{ex}")
            return False
        self.modificado = False
        self._marcar_pestanas()
        self._titulo()
        self.aviso(f"Guardado: {os.path.basename(ruta)}")
        return True

    def _ventana_lista(self):
        """La ventana ya se ve: anota el tiempo de arranque y prepara en segundo plano lo demás."""
        arranque.marcar("ventana_visible")
        arranque.cerrar_bienvenida()
        self.after(6000, self._lista_saltos)
        if not SEGUNDO_PLANO:                         # escondido al prender Windows: no es «abrir»
            portatil = instalador.es_exe() and not instalador.corriendo_instalado()
            if portatil:
                total, detalle = arranque.resumen()
                self.tiempo_arranque = arranque.guardar(VERSION, total, detalle + " · portatil")
            else:
                self.tiempo_arranque = arranque.guardar(VERSION)
        else:
            self.tiempo_arranque = None
            self.after(3000, self._liberar_memoria)
        self.after(120, self._asegurar_visor)        # el visor se arma ya con la ventana a la vista
        if not SEGUNDO_PLANO:
            self._iniciar_actualizaciones()
            if "--actualizar" in sys.argv:
                self.after(1500, lambda: self.aviso(f"✓ Ya tienes la versión {VERSION} · tus impresoras y "
                                                    "ajustes siguen igual."))
        if self.cfg.get("residente", False):          # por si se movió el programa: que siga en el inicio
            self.after(2500, lambda: instalador.inicio_con_windows(True))
        import pdf_impresion as _imp

        def impresoras():                      # corre en el hilo de precalentado
            if _imp.hay_impresion_directa():
                _imp.listar_impresoras(usar_cache=False)
        self.after(400, lambda: arranque.precalentar(
            ["PIL.Image", "papeleria", "asistente", "tareas", "convertir", "pdf_a_word"], [impresoras]))
        self.after(6000, self._limpiar_rastros)
        self._aplicar_discreto()

    def _limpiar_rastros(self):
        """Borra en segundo plano lo guardado de documentos de clientes que ya pasó los días elegidos."""
        dias = int(self.cfg.get("rastros_dias", 7) or 0)
        if dias:
            import seguridad
            threading.Thread(target=seguridad.limpiar_rastros, args=(dias,), daemon=True).start()

    def alternar_discreto(self):
        """Modo discreto: mientras está encendido no se guardan recientes, miniaturas del inicio
        ni nombres de archivo en el historial (las cuentas de hojas sí)."""
        self.cfg["modo_discreto"] = not self.cfg.get("modo_discreto", False)
        self.guardar_config()
        self._aplicar_discreto()
        if self.cfg["modo_discreto"]:
            self.aviso("Modo discreto encendido: no se guardan recientes ni nombres en el historial.")
        else:
            self.aviso("Modo discreto apagado.")

    def borrar_rastros_ya(self):
        if not messagebox.askyesno(APP, "¿Borrar ahora los rastros de documentos de clientes?\n\n"
                                        "• Miniaturas y lista de recientes\n"
                                        "• Nombres de archivo del historial de impresiones\n\n"
                                        "Las cuentas de hojas impresas se conservan. Tus archivos no se tocan.",
                                   parent=self):
            return
        import seguridad
        n = seguridad.limpiar_rastros(todo=True)
        windows11.borrar_recientes_windows()
        if getattr(self, "lista_rec", None) is not None and self.lista_rec.winfo_exists():
            self._llenar_recientes()
        self.aviso(f"Listo: se borraron {n} rastro(s)." if n else "No había rastros que borrar.")

    def _tarea_externa(self, clave):
        """Una tarea pedida desde el clic derecho del ícono en la barra de tareas."""
        import tareas
        if clave in tareas.POR_CLAVE:
            self.ejecutar_tarea(clave)

    def progreso_tareas(self, fraccion=None, error=False):
        """Ícono de la barra de tareas: se llena mientras imprime (None = quitarlo)."""
        if getattr(self, "_barra_tareas", None) is None:
            self._barra_tareas = windows11.Progreso(self)
        if error:
            self._barra_tareas.error()
        elif fraccion is None:
            self._barra_tareas.quitar()
        else:
            self._barra_tareas.poner(fraccion)

    def _lista_saltos(self):
        exe = instalador.DESTINO if os.path.exists(instalador.DESTINO) else (
            sys.executable if instalador.es_exe() else None)
        windows11.lista_saltos(exe, con_recientes=not self.cfg.get("modo_discreto", False))

    def alternar_temporada(self):
        """Encender o apagar la decoración de temporada (nieve, confeti… en el Inicio)."""
        self.cfg["temporada"] = not self.cfg.get("temporada", True)
        self.guardar_config()
        dec = getattr(self, "temporada", None)
        if dec is not None:
            dec.refrescar()
            if self.cfg["temporada"]:
                dec.ultima_lluvia = 0
                dec.al_mostrar_inicio()
        self.aviso("Decoración de temporada encendida." if self.cfg["temporada"] else
                   "Decoración de temporada apagada.", "info")

    def _aplicar_discreto(self):
        if getattr(self, "_discreto_saltos", None) is not None and \
                self._discreto_saltos != self.cfg.get("modo_discreto", False):
            self.after(500, self._lista_saltos)
        self._discreto_saltos = self.cfg.get("modo_discreto", False)
        dec = getattr(self, "temporada", None)
        if dec is not None and getattr(self, "_discreto_previo", None) != self.cfg.get("modo_discreto", False):
            self._discreto_previo = self.cfg.get("modo_discreto", False)
            self.after_idle(dec.refrescar)
        on = bool(self.cfg.get("modo_discreto", False))
        if estadisticas:
            estadisticas.DISCRETO = on
        p = getattr(self, "pild_discreto", None)
        if p is not None:
            if on and not p.winfo_manager():
                p.pack(side="left", padx=(0, 12), before=self.pestanas)
            elif not on:
                p.pack_forget()

    # ---------------------------------------------------------------- actualizar solo
    def _iniciar_actualizaciones(self):
        """Revisa en GitHub si hay versión nueva a los 3 s de abrir y otra vez (cada 30 min como mucho)
        cuando vuelves al programa."""
        self._act_pendiente = None              # (ruta_zip, versión) encontrada pero con «Más tarde»
        self._ult_revision = 0
        if getattr(instalador, "BETA", False):   # la beta no se actualiza sola ni revisa GitHub
            return
        self.after(3000, self._buscar_actualizacion)
        self.bind("<FocusIn>", self._al_volver, add="+")
        self.after(4000, self._ofrecer_limpieza)

    def _al_volver(self, e):
        if e.widget is not self or time.time() - getattr(self, "_ult_revision", 0) < 20:
            return
        if getattr(self, "f_act", None) is not None or getattr(self, "_compilacion", None) is not None:
            return
        self.after(400, lambda: self._buscar_actualizacion(silencioso=True))

    def _buscar_actualizacion(self, avisar_si_no=False, silencioso=False):
        """silencioso: si ya se había dicho «Más tarde» a esa misma versión, solo se deja el punto rojo."""
        self._ult_revision = time.time()
        if getattr(self, "_compilacion", None) is not None:
            return
        import actualizar
        lista = self.cfg.get("actualizacion_lista")
        if isinstance(lista, list) and len(lista) >= 2 and os.path.exists(lista[0]) and \
                actualizar._num(lista[1]) > actualizar._num(VERSION):
            if not silencioso or avisar_si_no:
                self._tarjeta_act(None, lista[1], exe=lista[0])
            self._punto_act(True)
            return
        # (desde la 9.2 ya no se buscan zips en Descargas: solo versiones publicadas en GitHub)
        # en internet (GitHub): en segundo plano y no más de una vez cada 30 min (salvo que lo pidas)
        if not avisar_si_no and time.time() - getattr(self, "_ult_github", 0) < 1800:
            if getattr(self, "_gh_pendiente", None) is None:
                self._act_pendiente = None
                self._punto_act(False)
            elif not silencioso:
                self._tarjeta_act(None, self._gh_pendiente["version"], gh=self._gh_pendiente)
            return
        self._ult_github = time.time()
        import threading

        def consultar():
            info = actualizar.buscar_github(VERSION, ignorar=self.cfg.get("actualizacion_ignorar", []))
            self.after(0, lambda: listo(info))

        def listo(info):
            self._gh_pendiente = info
            if info:
                if silencioso and getattr(self, "_act_pendiente", None) == ("github", info["version"]):
                    self._punto_act(True)
                else:
                    self._tarjeta_act(None, info["version"], gh=info)
                return
            self._act_pendiente = None
            self._punto_act(False)
            if avisar_si_no:
                self.aviso(f"Tienes la versión más nueva ({VERSION}).", "info")
        threading.Thread(target=consultar, daemon=True).start()

    def _punto_act(self, ver):
        """Puntito rojo en «⋯» mientras haya una actualización esperando."""
        boton = getattr(self, "btn_menu", None)
        panel = getattr(boton, "panel", None) if boton is not None else None
        if panel is None:
            return
        if ver:
            if getattr(self, "_punto", None) is None:
                self._punto = tk.Canvas(panel, width=10, height=10, bg=panel.cget("bg"), highlightthickness=0)
                self._punto.create_oval(1, 1, 9, 9, fill=C["goma"], outline="white", width=1.5)
                self._punto.bind("<Button-1>", lambda e: self._abrir_menu())
            self._punto.place(relx=1.0, x=-2, y=2, anchor="ne")
        elif getattr(self, "_punto", None) is not None:
            self._punto.place_forget()

    def mostrar_actualizacion(self):
        """Desde el menú ⋯: vuelve a mostrar la tarjeta (o busca)."""
        self._buscar_actualizacion(avisar_si_no=True)

    def _tarjeta_act(self, ruta_zip, version, exe=None, gh=None):
        import actualizar
        if getattr(self, "f_act", None) is not None:
            self.f_act.destroy()
        self._act_pendiente = (ruta_zip, version) if ruta_zip else (("github", version) if gh else None)
        self._punto_act(True)
        self.f_act = f = ui.Panel(self, bg=C["barra"], radio=ui.RADIO_GR, padx=20, pady=16, sombra=True, borde=True)
        b = f.cuerpo
        fila = tk.Frame(b, bg=C["barra"])
        fila.pack(fill="x")
        try:
            self._logo_act = ui.imagen_logo(38)
            tk.Label(fila, image=self._logo_act, bg=C["barra"]).pack(side="left", padx=(0, 12), anchor="n")
        except Exception:
            pass
        col = tk.Frame(fila, bg=C["barra"])
        col.pack(side="left", fill="x", expand=True)
        self.lbl_act = tk.Label(col, text=f"Hay una versión nueva: {version}", bg=C["barra"], fg=C["texto"],
                                font=F(12, "bold"), anchor="w")
        self.lbl_act.pack(fill="x")
        donde = os.path.basename(os.path.dirname(ruta_zip)) if ruta_zip else ""
        if gh:
            texto2 = f"Publicada en internet · {gh['bytes'] / 1e6:.0f} MB · ya viene compilada"
        elif ruta_zip and not exe:
            texto2 = f"La encontré en {donde} · {os.path.basename(ruta_zip)}"
        else:
            texto2 = "Ya está lista para instalar."
        self.lbl_act2 = tk.Label(col, text=texto2,
                                 bg=C["barra"], fg=C["texto2"], font=F(9), anchor="w", wraplength=400, justify="left")
        self.lbl_act2.pack(fill="x", pady=(2, 0))
        # qué trae
        self.f_nov = tk.Frame(b, bg=C["barra"])
        if gh:
            puntos, mas = actualizar.novedades_de_texto(gh.get("notas", ""), VERSION)
        else:
            puntos, mas = [], 0
        if puntos:
            self.f_nov.pack(fill="x", pady=(12, 0))
            tk.Label(self.f_nov, text="QUÉ TRAE", bg=C["barra"], fg=C["texto3"], font=F(8, "bold"),
                     anchor="w").pack(fill="x")
            for pnt in puntos:
                fl = tk.Frame(self.f_nov, bg=C["barra"])
                fl.pack(fill="x", pady=(3, 0))
                tk.Label(fl, text="•", bg=C["barra"], fg=C["goma"], font=F(10, "bold")).pack(side="left", anchor="n")
                tk.Label(fl, text=pnt, bg=C["barra"], fg=C["texto"], font=F(9), anchor="w", justify="left",
                         wraplength=430).pack(side="left", fill="x", padx=(6, 0))
            if mas:
                tk.Label(self.f_nov, text=f"…y {mas} cosa{'s' if mas > 1 else ''} más (en el LEEME)",
                         bg=C["barra"], fg=C["texto3"], font=F(8), anchor="w").pack(fill="x", pady=(3, 0))
        self.f_act_btn = tk.Frame(b, bg=C["barra"])
        self.f_act_btn.pack(fill="x", pady=(14, 0))
        self.cv_act = tk.Canvas(b, height=10, width=400, bg=C["barra"], highlightthickness=0)
        if exe:
            self._botones_act([("Cerrar y abrir la nueva", lambda: self._abrir_nueva(exe, ruta_zip)),
                               ("Después", self._cerrar_tarjeta_act)])
        elif gh:
            self._botones_act([("Actualizar ahora", lambda: self._descargar(gh)),
                               ("Más tarde", self._cerrar_tarjeta_act),
                               ("No avisar de esta", lambda: self._ignorar_act(version))])
        f.place(relx=1.0, x=-22, y=70, anchor="ne")
        f.tk.call("raise", f._w)

    def _botones_act(self, botones):
        for w in self.f_act_btn.winfo_children():
            w.destroy()
        for i, (t, cmd) in enumerate(botones):
            if i < 2:
                ui.BotonPrimario(self.f_act_btn, t, cmd, secundario=i > 0, tam=10, padx=14, pady=7).pack(
                    side="left", padx=(0, 8))
            else:
                l = tk.Label(self.f_act_btn, text=t, bg=C["barra"], fg=C["texto3"], font=F(9), cursor="hand2")
                l.pack(side="left", padx=6)
                l.bind("<Button-1>", lambda e, c=cmd: c())
        self.f_act.reajustar()

    def _cerrar_tarjeta_act(self):
        if getattr(self, "f_act", None) is not None:
            self.f_act.destroy()
            self.f_act = None
        if getattr(self, "_act_pendiente", None) or self.cfg.get("actualizacion_lista"):
            self._punto_act(True)
            self.aviso("La actualización queda en el menú ⋯ (punto rojo).", "info")

    def _ignorar_act(self, version):
        ign = list(self.cfg.get("actualizacion_ignorar", []))
        self.cfg["actualizacion_ignorar"] = ign + [version]
        self.guardar_config()
        self._act_pendiente = None
        if getattr(self, "f_act", None) is not None:
            self.f_act.destroy()
            self.f_act = None
        self._punto_act(False)

    def _descargar(self, info):
        import actualizar
        for w in self.f_act_btn.winfo_children():
            w.destroy()
        if self.f_nov.winfo_manager():
            self.f_nov.pack_forget()
        self._compilacion = actualizar.Descarga(info)
        self.cv_act.pack(fill="x", pady=(12, 0))
        self.lbl_act2.configure(text="Puedes seguir trabajando mientras tanto.")
        self.f_act.reajustar()
        self._vigilar_compilacion()

    def _vigilar_compilacion(self):
        c = getattr(self, "_compilacion", None)
        if c is None or getattr(self, "f_act", None) is None:
            return
        cv = self.cv_act
        w = max(100, cv.winfo_width())
        cv.delete("all")
        ui.rect_redondeado(cv, 0, 0, w, 10, 5, fill=C["suave"], outline="")
        ui.rect_redondeado(cv, 0, 0, max(10, w * c.avance), 10, 5, fill=C["goma"], outline="")
        if c.estado == "error":
            self._compilacion = None
            self.lbl_act.configure(text="No se pudo actualizar")
            self.lbl_act2.configure(text=c.error[:300])
            self.cv_act.pack_forget()
            self._botones_act([("Reintentar", lambda: self._descargar(c.info)), ("Cerrar", self._cerrar_tarjeta_act)])
            return
        if c.estado == "listo":
            self._compilacion = None
            self.cfg["actualizacion_lista"] = [c.exe, c.version, c.zip or ""]
            self.guardar_config()
            self.lbl_act.configure(text=f"✓ Lista la versión {c.version}")
            self.lbl_act2.configure(text="Se cierra este programa, se instala la nueva y vuelve a abrir. "
                                         "Tu configuración e impresoras no se tocan.")
            self.cv_act.pack_forget()
            self._botones_act([("Cerrar y abrir la nueva", lambda: self._abrir_nueva(c.exe, c.zip)),
                               ("Después", self._cerrar_tarjeta_act)])
            return
        self.lbl_act.configure(text=f"Versión {c.version} · {c.texto}")
        self.after(500, self._vigilar_compilacion)

    def _abrir_nueva(self, exe, ruta_zip=None):
        import actualizar
        for d in list(self.docs):
            if d.modificado:
                self.activar(d)
                if not self._confirmar_cambios():
                    return
        lista = self.cfg.pop("actualizacion_lista", None)
        version = lista[1] if isinstance(lista, list) and len(lista) > 1 else ""
        # la versión nueva ofrecerá borrar el zip y las compilaciones viejas
        self.cfg["limpiar_tras_actualizar"] = {"zip": ruta_zip or "", "version": version}
        self.guardar_config()
        try:
            actualizar.abrir_nueva(exe)
        except Exception as ex:
            messagebox.showerror(APP, f"No se pudo abrir la versión nueva:\n{ex}")
            return
        if getattr(self, "servidor", None):
            self.servidor.cerrar()
        self.destroy()

    def _ofrecer_limpieza(self):
        """Ya en la versión nueva: ofrece borrar lo que quedó de actualizaciones anteriores."""
        import actualizar
        info = self.cfg.get("limpiar_tras_actualizar")
        if not isinstance(info, dict):
            return
        if info.get("version") and actualizar._num(info["version"]) > actualizar._num(VERSION):
            return                                  # todavía es la vieja (no se instaló): se espera
        zip_ = info.get("zip") or ""
        viejas = actualizar.carpetas_viejas(VERSION)
        cosas = ([zip_] if zip_ and os.path.exists(zip_) else []) + viejas
        if not cosas:
            self.cfg.pop("limpiar_tras_actualizar", None)
            self.guardar_config()
            return
        mb = sum(actualizar.tamano_mb(c) for c in cosas)
        if getattr(self, "f_act", None) is not None:
            self.f_act.destroy()
        self.f_act = f = ui.Panel(self, bg=C["barra"], radio=ui.RADIO_GR, padx=20, pady=16, sombra=True, borde=True)
        b = f.cuerpo
        tk.Label(b, text=f"✓ Ya tienes la versión {VERSION}", bg=C["barra"], fg=C["texto"], font=F(12, "bold"),
                 anchor="w").pack(fill="x")
        partes = []
        if zip_ and os.path.exists(zip_):
            partes.append(f"el zip de {os.path.basename(os.path.dirname(zip_))}")
        if viejas:
            partes.append(f"{len(viejas)} compilación{'es' if len(viejas) > 1 else ''} vieja{'s' if len(viejas) > 1 else ''}")
        tk.Label(b, text=f"¿Borrar {' y '.join(partes)}? Libera {mb:,.0f} MB. Ya no se necesitan.",
                 bg=C["barra"], fg=C["texto2"], font=F(9), anchor="w", wraplength=420, justify="left").pack(
            fill="x", pady=(4, 0))
        self.f_act_btn = tk.Frame(b, bg=C["barra"])
        self.f_act_btn.pack(fill="x", pady=(14, 0))

        def borrar():
            import shutil
            for c in cosas:
                try:
                    if os.path.isdir(c):
                        shutil.rmtree(c, ignore_errors=True)
                    else:
                        os.remove(c)
                except OSError:
                    pass
            terminar()
            self.aviso(f"Listo: se liberaron {mb:,.0f} MB.")

        def terminar():
            self.cfg.pop("limpiar_tras_actualizar", None)
            self.guardar_config()
            if getattr(self, "f_act", None) is not None:
                self.f_act.destroy()
                self.f_act = None
        self._botones_act([("Borrar", borrar), ("Dejarlos", terminar)])
        f.place(relx=1.0, x=-22, y=70, anchor="ne")
        f.tk.call("raise", f._w)

    def salir(self, del_todo=False):
        for d in list(self.docs):
            if d.modificado:
                self.activar(d)
                if not self._confirmar_cambios():
                    return
        if (self.cfg.get("residente", False) or AYUDANTE) and not del_todo and getattr(self, "servidor", None) \
                and self.servidor.activo():
            self._a_reposo()
            return
        if getattr(self, "servidor", None):
            self.servidor.cerrar()
        self.destroy()

    # ---------------------------------------------------------------- «listo en segundo plano»
    def _a_reposo(self):
        """En lugar de cerrar: se esconde, cierra los documentos y suelta memoria. La próxima vez que
        se abra (acceso directo o doble clic en un PDF) aparece al instante."""
        for d in list(self.docs):
            d.modificado = False                     # ya se preguntó qué hacer con los cambios
            self.cerrar_documento(d)
        for w in self.winfo_children():              # ventanas sueltas (imprimir, historial…)
            if isinstance(w, tk.Toplevel):
                try:
                    w.destroy()
                except tk.TclError:
                    pass
        self.withdraw()
        self._en_reposo = True
        self.after(1500, self._liberar_memoria)

    def _liberar_memoria(self):
        if not self._en_reposo:
            return
        import gc
        try:
            pymupdf.TOOLS.store_shrink(100)
        except Exception:
            pass
        gc.collect()
        if sys.platform.startswith("win"):            # devolverle a Windows la memoria que no se usa
            try:
                import ctypes
                k = ctypes.windll.kernel32
                k.SetProcessWorkingSetSize(k.GetCurrentProcess(), ctypes.c_size_t(-1), ctypes.c_size_t(-1))
            except Exception:
                pass

    def _despertar(self, t0=None):
        """Volver a mostrarse: al día (recientes, ticket y saludo) y maximizada si así se usa."""
        self._en_reposo = False
        hoy = time.strftime("%Y-%m-%d")
        if self._dia_inicio != hoy:
            self.reconstruir_inicio()                # otro día: saludo, fecha y ticket nuevos
        else:
            self.mostrar("inicio")
            try:
                self._saludar()
                self._llenar_ticket()
            except Exception:
                pass
        self._dia_inicio = hoy
        if self.cfg.get("abrir_maximizado", True) and self.winfo_screenwidth() >= 1366:
            try:
                self.state("zoomed")
            except tk.TclError:
                pass
        if t0:                                       # cuánto tardó desde el doble clic
            def medir():
                total = time.time() - float(t0)
                if 0 < total < 30:
                    arranque.guardar(VERSION, total, "desde «listo en segundo plano»")
                    self.tiempo_arranque = total
            self.after_idle(lambda: self.after(0, medir))

    # ================================================================ deshacer
    def _instantanea(self):
        self.deshacer.append((self.doc.tobytes(), self.pagina))
        # máximo de pasos, y sin pasar de cierta memoria (PDF grandes guardan menos pasos)
        while len(self.deshacer) > 1 and (len(self.deshacer) > MAX_DESHACER or
                                          sum(len(d) for d, _ in self.deshacer) > int(self.cfg.get('mem_deshacer_mb', MAX_DESHACER_MB)) * 1024 * 1024):
            self.deshacer.pop(0)

    def _invalidar(self):
        if self.actual is not None:
            self.actual.version += 1
            self.actual.cache_pag.clear()

    def _cambio(self, miniaturas=False):
        self._invalidar()
        self.modificado = True
        self._marcar_pestanas()
        self._titulo()
        self._refrescar(miniaturas=miniaturas)

    def deshacer_accion(self):
        if not self.doc:
            return
        if not self.deshacer:
            self.aviso("No hay nada que deshacer.", "info")
            return
        datos, pag = self.deshacer.pop()
        self.doc.close()
        self.doc = pymupdf.open("pdf", datos)
        self.pagina = min(pag, len(self.doc) - 1)
        self.resultados = []
        self._cambio(miniaturas=True)
        self.aviso("Acción deshecha.")

    # ================================================================ dibujo de la página
    def _refrescar(self, miniaturas=False):
        if not self.doc:
            return
        self.pagina = max(0, min(self.pagina, len(self.doc) - 1))
        self.var_pag.set(str(self.pagina + 1))
        self.lbl_total.config(text=f"de {len(self.doc)}")
        self.lbl_zoom.config(text=f"{round(self.zoom * 100)}% ▾")
        self._actualizar_pastilla()
        if self.form.editor is not None:                 # cambió la página o el zoom: se guarda lo escrito
            self.form.cerrar_editor(guardar=True)
        antes = (self._tam_pix, self.cv.winfo_width()) if self._img_pagina is not None else None
        self._img_pagina, self._tam_pix = self._render(self.pagina)
        hoja = self.cv.find_withtag("hoja_img")
        if hoja and antes == (self._tam_pix, self.cv.winfo_width()):
            # misma medida que la anterior (lo normal): solo se cambia la imagen; la sombra, la cuadrícula
            # y el tamaño del lienzo se quedan como están
            self.cv.itemconfigure(hoja[0], image=self._img_pagina)
            self.cv.delete("res")
            self._dibujar_resultados()
            self.form.dibujar()
            self._dibujar_recorte()
        else:
            self.cv.delete("all")
            self._dibujar_pagina()
        if miniaturas:
            self._crear_miniaturas()
        self._marcar_miniatura()
        self._programar_precarga()

    def _render(self, n):
        """Dibuja la página n al zoom actual, reutilizando lo ya dibujado si no ha cambiado."""
        d = self.actual
        clave = (n, round(self.zoom, 4), d.version)
        if clave in d.cache_pag:
            valor = d.cache_pag.pop(clave)
            d.cache_pag[clave] = valor                 # la más reciente al final
            return valor
        pix = self.doc[n].get_pixmap(matrix=pymupdf.Matrix(self.zoom, self.zoom), annots=True)
        valor = (ui.foto_de_pix(pix, self), (pix.width, pix.height))
        d.cache_pag[clave] = valor
        limite = int(self.cfg.get('cache_paginas_mb', CACHE_PAGINAS_MB)) * 1024 * 1024 // 4   # tk guarda 4 bytes por punto
        while len(d.cache_pag) > 3 and (len(d.cache_pag) > 8 or
                                        sum(w * h for _, (w, h) in d.cache_pag.values()) > limite):
            d.cache_pag.pop(next(iter(d.cache_pag)))
        return valor

    def _programar_precarga(self):
        """Mientras lees, prepara en segundo plano la página siguiente y la anterior."""
        if getattr(self, "_id_precarga", None):
            self.after_cancel(self._id_precarga)
        self._id_precarga = self.after(120, self._precargar)

    def _precargar(self):
        self._id_precarga = None
        if not self.doc:
            return
        for n in (self.pagina + 1, self.pagina - 1):
            if 0 <= n < len(self.doc):
                self._render(n)

    def _dibujar_pagina(self):
        w, h = self._tam_pix
        ancho_cv = max(self.cv.winfo_width(), w + 2 * MARGEN)
        x0 = (ancho_cv - w) // 2
        self._origen = (x0, MARGEN)
        ui.sombra_hoja(self.cv, x0, MARGEN, w, h, capas=8)          # como una hoja real sobre la mesa
        self.cv.create_image(x0, MARGEN, image=self._img_pagina, anchor="nw", tags="hoja_img")
        alto_total = max(h + 2 * MARGEN + 64, self.cv.winfo_height())
        self.cv.configure(scrollregion=(0, 0, ancho_cv, alto_total))
        ui.cuadricula(self.cv, ancho_cv, alto_total)
        self._dibujar_resultados()
        self.form.dibujar()
        self._dibujar_recorte()

    def _recentrar(self):
        if self.doc and self._img_pagina is not None and self.vista_actual == "visor":
            self.cv.delete("all")
            self._dibujar_pagina()
        self._colocar_pastilla()

    def _colocar_pastilla(self):
        if self.doc:
            self.pastilla.place(relx=0.5, rely=1.0, y=-26, anchor="s")
            self.pastilla.lift()
            self.after_idle(self._fondo_flotantes)

    # ================================================================ hojas en blanco
    def _tarjeta_blancas(self):
        self.f_blancas = ui.Panel(self.centro, bg=C["barra"], radio=ui.RADIO_MED, padx=16, pady=12, sombra=True,
                                  borde=True)
        b = self.f_blancas.cuerpo
        self.lbl_blancas = tk.Label(b, text="", bg=C["barra"], fg=C["texto"], font=F(11, "bold"), anchor="w",
                                    justify="left")
        self.lbl_blancas.pack(fill="x")
        self.lbl_blancas2 = tk.Label(b, text="", bg=C["barra"], fg=C["texto2"], font=F(9), anchor="w",
                                     justify="left")
        self.lbl_blancas2.pack(fill="x", pady=(2, 10))
        fila = tk.Frame(b, bg=C["barra"])
        fila.pack(fill="x")
        self.btn_quitar_blancas = ui.BotonPrimario(fila, "Quitarlas", self.quitar_blancas, tam=10, padx=14, pady=6)
        self.btn_quitar_blancas.pack(side="left")
        ui.BotonPrimario(fila, "Dejarlas", self._ocultar_blancas, secundario=True, tam=10, padx=14,
                         pady=6).pack(side="left", padx=8)

    def _revisar_blancas(self, d):
        """Al abrir: busca hojas en blanco (en segundo plano) y, si hay, lo ofrece en una tarjeta."""
        import threading
        try:
            datos = d.doc.tobytes() if len(d.doc) <= 400 else None
        except Exception:
            return
        if not datos:
            return

        def trabajo():
            try:
                doc = pymupdf.open("pdf", datos)
                vacias = limpieza.hojas_en_blanco(doc)
                doc.close()
            except Exception:
                vacias = []
            if vacias:
                self.after(0, lambda: self._ofrecer_blancas(d, vacias))
        threading.Thread(target=trabajo, daemon=True).start()

    def _ofrecer_blancas(self, d, vacias):
        if d is not self.actual or self.vista_actual != "visor" or self.cfg.get("no_buscar_blancas"):
            return
        self._blancas = (d, vacias)
        n = len(vacias)
        lista = ", ".join(str(i + 1) for i in vacias[:8]) + ("…" if n > 8 else "")
        self.lbl_blancas.configure(text=f"Este PDF trae {n} hoja{'s' if n > 1 else ''} en blanco")
        self.lbl_blancas2.configure(text=f"Página{'s' if n > 1 else ''} {lista} · quitarla{'s' if n > 1 else ''} "
                                         f"ahorra {n} hoja{'s' if n > 1 else ''} al imprimir")
        self.btn_quitar_blancas.texto(f"Quitarla{'s' if n > 1 else ''}") if hasattr(self.btn_quitar_blancas,
                                                                                    "texto") else None
        self.f_blancas.reajustar()
        self.f_blancas.place(relx=1.0, x=-24, y=14, anchor="ne")
        self.f_blancas.lift()
        self.after(30, self._fondo_flotantes)

    def _ocultar_blancas(self):
        self.f_blancas.place_forget()
        self._blancas = None

    def quitar_blancas(self):
        d, vacias = getattr(self, "_blancas", None) or (None, [])
        self._ocultar_blancas()
        if d is not self.actual or not vacias:
            return
        self._instantanea()
        for i in sorted(vacias, reverse=True):
            if len(self.doc) > 1:
                self.doc.delete_page(i)
        self.resultados = []
        self._cambio(miniaturas=True)
        n = len(vacias)
        self.aviso(f"Se quitaron {n} hoja{'s' if n > 1 else ''} en blanco · Ctrl+Z para recuperarlas.")

    def buscar_blancas(self):
        """Desde el menú o Ctrl+K: revisar ahora el documento actual."""
        if not self._necesita_doc():
            return
        vacias = limpieza.hojas_en_blanco(self.doc)
        if not vacias:
            self.aviso("No encontré hojas en blanco en este PDF.", "info")
            return
        self._ofrecer_blancas(self.actual, vacias)

    # ================================================================ recortar a lo útil
    def _barra_recorte(self):
        self.f_rec = ui.Panel(self.centro, bg=C["barra"], radio=ui.RADIO_MED, padx=12, pady=8, sombra=True,
                              borde=True)
        b = self.f_rec.cuerpo
        tk.Label(b, text="✂", font=F(14), bg=C["goma2"], fg=C["goma"], padx=6).pack(side="left")
        self.lbl_rec = tk.Label(b, text="Recortar a lo útil · arrastra las orillas para ajustar", bg=C["barra"],
                                fg=C["texto"], font=F(10), padx=10)
        self.lbl_rec.pack(side="left")
        self.f_rec_a = tk.Frame(b, bg=C["barra"])
        self.f_rec_a.pack(side="left")
        ui.BotonPrimario(self.f_rec_a, "Recortar esta hoja", lambda: self._aplicar_recorte(False), tam=10,
                         padx=12, pady=6).pack(side="left")
        ui.BotonPrimario(self.f_rec_a, "Todas las hojas", lambda: self._aplicar_recorte(True), secundario=True,
                         tam=10, padx=12, pady=6).pack(side="left", padx=(6, 0))
        ui.BotonPrimario(self.f_rec_a, "Cancelar", self._cerrar_recorte, secundario=True, tam=10, padx=12,
                         pady=6).pack(side="left", padx=(6, 0))
        self.f_rec_b = tk.Frame(b, bg=C["barra"])
        ui.BotonPrimario(self.f_rec_b, "Imprimir 2 por hoja", lambda: (self._cerrar_recorte(),
                                                                       self.imprimir(modo="nup")),
                         tam=10, padx=12, pady=6).pack(side="left")
        ui.BotonPrimario(self.f_rec_b, "Listo", self._cerrar_recorte, secundario=True, tam=10, padx=12,
                         pady=6).pack(side="left", padx=(6, 0))

    def recortar_util(self):
        if not self._necesita_doc():
            return
        self.mostrar("visor")
        self.set_modo("ver")
        page = self.doc[self.pagina]
        caja = limpieza.caja_util(page)
        if caja.width > page.rect.width * 0.96 and caja.height > page.rect.height * 0.96:
            caja = page.rect + (page.rect.width * .04, page.rect.height * .04,
                                -page.rect.width * .04, -page.rect.height * .04)
        self._rec = {"rect": caja, "pagina": self.pagina}
        self.lbl_rec.configure(text="Recortar a lo útil · arrastra las orillas para ajustar")
        self.f_rec_b.pack_forget()
        self.f_rec_a.pack(side="left")
        self.f_rec.reajustar()
        self.f_rec.place(relx=0.5, y=14, anchor="n")
        self.f_rec.lift()
        self._refrescar()
        self.after(30, self._fondo_flotantes)

    def _cerrar_recorte(self):
        self._rec = None
        self.f_rec.place_forget()
        self.cv.delete("recorte")
        self.cv.configure(cursor="")

    def _rec_canvas(self):
        r = self._rec["rect"]
        x0, y0 = self._origen
        z = self.zoom
        return x0 + r.x0 * z, y0 + r.y0 * z, x0 + r.x1 * z, y0 + r.y1 * z

    def _dibujar_recorte(self):
        self.cv.delete("recorte")
        if self._rec is None or not self.doc or self._img_pagina is None:
            return
        if self._rec["pagina"] != self.pagina:
            self._rec["pagina"] = self.pagina
            self._rec["rect"] = limpieza.caja_util(self.doc[self.pagina])
        a, b, c, d = self._rec_canvas()
        px, py = self._origen
        tw, th = self._tam_pix
        velo = dict(fill=C["texto"], stipple="gray50", outline="", tags="recorte")
        self.cv.create_rectangle(px, py, px + tw, b, **velo)
        self.cv.create_rectangle(px, d, px + tw, py + th, **velo)
        self.cv.create_rectangle(px, b, a, d, **velo)
        self.cv.create_rectangle(c, b, px + tw, d, **velo)
        self.cv.create_rectangle(a, b, c, d, outline=C["goma"], width=2, dash=(6, 4), tags="recorte")
        for x, y in ((a, b), (c, b), (a, d), (c, d), ((a + c) / 2, b), ((a + c) / 2, d), (a, (b + d) / 2),
                     (c, (b + d) / 2)):
            self.cv.create_rectangle(x - 5, y - 5, x + 5, y + 5, fill="white", outline=C["goma"], width=2,
                                     tags="recorte")

    def _rec_lado(self, x, y):
        """Qué orilla del recuadro hay bajo el mouse: «l», «r», «t», «b», esquinas («lt»…) o «m» (adentro)."""
        if self._rec is None or self._img_pagina is None:
            return None
        a, b, c, d = self._rec_canvas()
        tol = 9
        lado = ""
        if b - tol <= y <= d + tol:
            if abs(x - a) <= tol:
                lado += "l"
            elif abs(x - c) <= tol:
                lado += "r"
        if a - tol <= x <= c + tol:
            if abs(y - b) <= tol:
                lado += "t"
            elif abs(y - d) <= tol:
                lado += "b"
        if lado:
            return lado
        if a < x < c and b < y < d:
            return "m"
        return None

    def _rec_arrastrar(self, x, y):
        _, lado, x0, y0, r0 = self._arrastre
        dx, dy = (x - x0) / self.zoom, (y - y0) / self.zoom
        r = pymupdf.Rect(r0)
        lim = self.doc[self.pagina].rect
        if lado == "m":
            dx = max(lim.x0 - r0.x0, min(dx, lim.x1 - r0.x1))
            dy = max(lim.y0 - r0.y0, min(dy, lim.y1 - r0.y1))
            r = r0 + (dx, dy, dx, dy)
        else:
            if "l" in lado:
                r.x0 = max(lim.x0, min(r0.x0 + dx, r.x1 - 20))
            if "r" in lado:
                r.x1 = min(lim.x1, max(r0.x1 + dx, r.x0 + 20))
            if "t" in lado:
                r.y0 = max(lim.y0, min(r0.y0 + dy, r.y1 - 20))
            if "b" in lado:
                r.y1 = min(lim.y1, max(r0.y1 + dy, r.y0 + 20))
        self._rec["rect"] = r
        self._dibujar_recorte()

    def _aplicar_recorte(self, todas):
        if self._rec is None:
            return
        self._instantanea()
        n = 0
        try:
            if todas:
                for i in range(len(self.doc)):
                    page = self.doc[i]
                    caja = self._rec["rect"] if i == self.pagina else limpieza.caja_util(page)
                    if caja.width < page.rect.width * 0.97 or caja.height < page.rect.height * 0.97:
                        limpieza.recortar(page, caja)
                        n += 1
            else:
                limpieza.recortar(self.doc[self.pagina], self._rec["rect"])
                n = 1
        except Exception as ex:
            self.deshacer.pop()
            messagebox.showerror(APP, f"No se pudo recortar:\n{ex}")
            return
        self._rec = None
        self.cv.delete("recorte")
        self._cambio(miniaturas=True)
        self.ajustar_pagina()
        self.lbl_rec.configure(text=f"✓ Recortada{'s' if n > 1 else ''} {n} hoja{'s' if n > 1 else ''} · "
                                    "¿varias en una hoja?")
        self.f_rec_a.pack_forget()
        self.f_rec_b.pack(side="left")
        self.f_rec.reajustar()
        self.after(30, self._fondo_flotantes)
        self.aviso("Recortada · Ctrl+Z para deshacer.")

    def _fondo_toast(self, frame):
        """Color detrás del aviso (sus esquinas redondas): la hoja blanca, la mesa o el fondo de la ventana."""
        if self.vista_actual != "visor" or not self.doc or self._img_pagina is None:
            return self.cget("bg")
        try:
            x = frame.winfo_rootx() - self.cv.winfo_rootx()
            y = frame.winfo_rooty() - self.cv.winfo_rooty()
            w, h = frame.winfo_reqwidth(), frame.winfo_reqheight()
            if x < 0 or y < 0 or x + w > self.cv.winfo_width() or y + h > self.cv.winfo_height():
                return self.cget("bg")
            px, py = self._origen
            tx, ty = self._tam_pix
            cx, cy = self.cv.canvasx(x), self.cv.canvasy(y)
            if px <= cx and cx + w <= px + tx and py <= cy and cy + h <= py + ty:
                return "#FFFFFF"
            if cx + w < px or cx > px + tx or cy + h < py or cy > py + ty:
                return C["lienzo"]
        except (tk.TclError, TypeError):
            pass
        return C["lienzo"]

    def _fondo_flotantes(self):
        """Las tarjetas flotantes (cápsula de zoom, buscar, resaltar) son redondas: lo que se ve en sus
        esquinas debe ser lo que tienen detrás — la hoja blanca o la mesa gris."""
        tam = getattr(self, "_tam_pix", None)
        origen = getattr(self, "_origen", None)
        for f in (getattr(self, "pastilla", None), getattr(self, "f_busq", None), getattr(self, "f_prop", None),
                  getattr(self, "f_rec", None), getattr(self, "f_blancas", None)):
            if f is None or not f.winfo_ismapped():
                continue
            color = C["lienzo"]
            if tam and origen and self._img_pagina is not None:
                x = self.cv.canvasx(f.winfo_x())
                y = self.cv.canvasy(f.winfo_y())
                w, h = f.winfo_width(), f.winfo_height()
                px, py = origen
                if px <= x and x + w <= px + tam[0] and py <= y and y + h <= py + tam[1]:
                    color = "#FFFFFF"                      # encima de la hoja
            f.fondo_detras(color)

    def _a_lienzo(self, rect):
        page = self.doc[self.pagina]
        r = rect * page.rotation_matrix * pymupdf.Matrix(self.zoom, self.zoom)
        x0, y0 = self._origen
        return r.x0 + x0, r.y0 + y0, r.x1 + x0, r.y1 + y0

    def _a_pagina(self, x, y):
        page = self.doc[self.pagina]
        x0, y0 = self._origen
        return pymupdf.Point((x - x0) / self.zoom, (y - y0) / self.zoom) * page.derotation_matrix

    def _dibujar_resultados(self):
        for i, (num, r) in enumerate(self.resultados):
            if num != self.pagina:
                continue
            x0, y0, x1, y1 = self._a_lienzo(r)
            if i == self.idx_resultado:
                self.cv.create_rectangle(x0 - 2, y0 - 2, x1 + 2, y1 + 2, outline=C["azul"], width=3, tags="res")
            else:
                self.cv.create_rectangle(x0 - 1, y0 - 1, x1 + 1, y1 + 1, outline="#F5A623", width=2,
                                         tags="res")

    # ================================================================ miniaturas
    def _tam_mini(self, n):
        r = self.doc[n].rect
        esc = 110 * self._esc_ui / max(r.width, r.height * 0.77, 1)
        return esc, max(1, int(r.width * esc)), max(1, int(r.height * esc))

    def _crear_miniaturas(self, usar_cache=False):
        """Dibuja el panel de miniaturas al instante con marcos vacíos y las va llenando poco a poco,
        empezando por las cercanas a la página actual (así un PDF grande abre sin esperar)."""
        self.cv_mini.delete("all")
        self._mini_marcada = None
        n = len(self.doc)
        cache = self.actual.mini if (usar_cache and self.actual and self.actual.mini
                                     and len(self.actual.mini) == n) else None
        imgs = list(cache) if cache else [None] * n
        self._miniaturas, self._pos_mini = imgs, []
        AN = int(180 * self._esc_ui)
        CX = AN // 2
        y = 10
        if n > MAX_MINIATURAS:
            for i in range(n):
                self.cv_mini.create_rectangle(10, y, AN - 10, y + 24, fill=C["panel"], outline="", tags=(f"borde{i}",))
                self.cv_mini.create_text(CX, y + 12, text=f"Página {i + 1}", font=F(9), tags=(f"num{i}",))
                self._pos_mini.append((y, y + 24))
                y += 28
        else:
            cv = self.cv_mini
            sombra = ui.mezcla(C["panel"], "#000000", 0.07 if not ui.MODO_OSCURO else 0.3)
            fuente_num = F(8, "bold")
            for i in range(n):
                _, tw, th = self._tam_mini(i)
                x = (AN - tw) // 2
                # fondo de selección redondeado (invisible hasta que la página es la actual)
                ui.rect_redondeado(cv, x - 8, y - 8, x + tw + 8, y + th + 30, ui.RADIO_MED, outline="", fill=C["panel"],
                                   tags=(f"borde{i}",))
                cv.create_rectangle(x, y + 2, x + tw + 2, y + th + 3, fill=sombra, outline="",
                                    tags=(f"sombra{i}",))
                cv.create_rectangle(x - 1, y - 1, x + tw, y + th, outline=ui.mezcla(C["panel"], "#000000", 0.12),
                                    fill="white", tags=(f"marco{i}",))
                cv.create_image(x, y, anchor="nw", tags=(f"im{i}",))
                if imgs[i] is not None:
                    cv.itemconfigure(f"im{i}", image=imgs[i])
                ancho_p = 12 + 7 * len(str(i + 1))                    # número de página en una «píldora»
                ui.rect_redondeado(cv, CX - ancho_p / 2, y + th + 8, CX + ancho_p / 2, y + th + 24, ui.PILDORA,
                                   fill=C["suave"], outline="", tags=(f"pill{i}",))
                cv.create_text(CX, y + th + 16, text=str(i + 1), font=fuente_num,
                               fill=C["texto2"], tags=(f"num{i}",))
                self._pos_mini.append((y - 8, y + th + 30))
                y += th + 42
        self.cv_mini.configure(scrollregion=(0, 0, AN, y))
        if self.actual is not None:
            self.actual.mini = imgs
        self._gen_mini = getattr(self, "_gen_mini", 0) + 1
        if n <= MAX_MINIATURAS and any(im is None for im in imgs):
            orden = sorted(range(n), key=lambda k: abs(k - self.pagina))
            self.after(30, lambda g=self._gen_mini, o=orden: self._llenar_minis(g, o, 0))

    def _llenar_minis(self, gen, orden, k):
        if gen != getattr(self, "_gen_mini", 0) or not self.doc or self._miniaturas is not getattr(self.actual, "mini", None):
            return
        inicio = time.perf_counter()
        while k < len(orden) and time.perf_counter() - inicio < 0.025:   # trocitos cortos: la ventana no se congela
            i = orden[k]
            k += 1
            if i < len(self._miniaturas) and self._miniaturas[i] is None:
                self._pintar_mini(i)
        if k < len(orden):
            self.after(1, lambda: self._llenar_minis(gen, orden, k))

    def _pintar_mini(self, i):
        esc, _, _ = self._tam_mini(i)
        pix = self.doc[i].get_pixmap(matrix=pymupdf.Matrix(esc, esc), annots=True)
        self._miniaturas[i] = ui.foto_de_pix(pix, self)
        self.cv_mini.itemconfigure(f"im{i}", image=self._miniaturas[i])

    def _actualizar_miniatura(self):
        if len(self.doc) > MAX_MINIATURAS or self.pagina >= len(self._miniaturas):
            return
        self._pintar_mini(self.pagina)

    def _marcar_miniatura(self):
        if not self._pos_mini:
            return
        cv = self.cv_mini
        previa = getattr(self, "_mini_marcada", None)
        # solo se desmarca la anterior (antes se recorrían TODAS: lento en PDF de cientos de páginas)
        for i in ({previa} if previa is not None and previa < len(self._pos_mini) else range(len(self._pos_mini))):
            cv.itemconfigure(f"borde{i}", fill=C["panel"], outline="", width=1)
            cv.itemconfigure(f"pill{i}", fill=C["suave"])
            cv.itemconfigure(f"num{i}", fill=C["texto2"])
        p = self.pagina
        cv.itemconfigure(f"borde{p}", fill=ui.mezcla(C["goma"], C["panel"], 0.86), outline=C["goma"], width=2)
        cv.itemconfigure(f"pill{p}", fill=C["goma"])
        cv.itemconfigure(f"num{p}", fill="white" if cv.find_withtag(f"pill{p}") else C["goma"])
        self._mini_marcada = p
        y0, y1 = self._pos_mini[self.pagina]
        total = float(self.cv_mini.cget("scrollregion").split()[3] or 1)
        vis0, vis1 = self.cv_mini.yview()
        if y0 / total < vis0 or y1 / total > vis1:
            self.cv_mini.yview_moveto(max(0, (y0 - 20) / total))

    def _indice_mini(self, y):
        y = self.cv_mini.canvasy(y)
        for i, (a, b) in enumerate(self._pos_mini):
            if a <= y <= b + 10:
                return i
        return len(self._pos_mini) - 1 if self._pos_mini and y > self._pos_mini[-1][1] else None

    def _mini_abajo(self, e):
        i = self._indice_mini(e.y)
        self._arr_mini = (i, e.y, False) if i is not None else None

    def _mini_mueve(self, e):
        if not self._arr_mini:
            return
        i, y0, mov = self._arr_mini
        if not mov and abs(e.y - y0) < 8:
            return
        self._arr_mini = (i, y0, True)
        self.cv_mini.config(cursor="fleur")
        self.cv_mini.delete("guia")
        j = self._indice_mini(e.y)
        if j is not None:
            a, b = self._pos_mini[j]
            yy = a - 4 if j <= i else b + 2
            self.cv_mini.create_line(14, yy, 166, yy, fill=C["goma"], width=3, tags="guia")
        if e.y < 20:
            self.cv_mini.yview_scroll(-1, "units")
        elif e.y > self.cv_mini.winfo_height() - 20:
            self.cv_mini.yview_scroll(1, "units")

    def _mini_arriba(self, e):
        self.cv_mini.config(cursor="")
        self.cv_mini.delete("guia")
        if not self._arr_mini:
            return
        i, _, mov = self._arr_mini
        self._arr_mini = None
        if not mov:
            self.ir(i)
            return
        j = self._indice_mini(e.y)
        if j is None or j == i:
            return
        self._instantanea()
        core.mover(self.doc, i, j)
        self.pagina = j
        self._cambio(miniaturas=True)
        self.aviso(f"Página {i + 1} movida a la posición {j + 1}.")

    def _mini_menu(self, e):
        i = self._indice_mini(e.y)
        if i is None:
            return
        self.ir(i)
        m = tk.Menu(self, tearoff=0)
        m.add_command(label="Rotar a la derecha", command=lambda: self.rotar(90))
        m.add_command(label="Rotar a la izquierda", command=lambda: self.rotar(-90))
        m.add_separator()
        m.add_command(label="Mover arriba", command=lambda: self.mover(-1))
        m.add_command(label="Mover abajo", command=lambda: self.mover(1))
        m.add_command(label="Mover a posición…", command=self.mover_a)
        m.add_separator()
        m.add_command(label="Extraer esta página…", command=lambda: self._extraer_lista([i]))
        m.add_command(label="Imprimir esta página…", command=lambda: self.imprimir(rango="actual"))
        m.add_separator()
        m.add_command(label="Eliminar página", command=self.eliminar)
        m.tk_popup(e.x_root, e.y_root)

    def _sobre_lienzo(self, e):
        """Cursor de texto o de mano al pasar sobre un campo de formulario (con «Mover»)."""
        if self.doc and self._rec is not None and not self._arrastre:
            lado = self._rec_lado(self.cv.canvasx(e.x), self.cv.canvasy(e.y))
            cur = {"l": "sb_h_double_arrow", "r": "sb_h_double_arrow", "t": "sb_v_double_arrow",
                   "b": "sb_v_double_arrow", "m": "fleur"}.get(lado[-1:] if lado and len(lado) == 1 else lado,
                                                              "sizing" if lado else "")
            if self.cv.cget("cursor") != cur:
                self.cv.configure(cursor=cur)
            return
        if not self.doc or self.modo.get() != "ver" or self._arrastre or not formularios.contar(self.doc):
            return
        c = self.form.bajo(self.cv.canvasx(e.x), self.cv.canvasy(e.y))
        cursor = "" if c is None else ("xterm" if c.tipo == formularios.TEXTO else "hand2")
        if self.cv.cget("cursor") != cursor:
            self.cv.configure(cursor=cursor)

    def llenar_formulario(self):
        if self._necesita_doc():
            self.form.llenar()

    def borrar_formulario(self):
        if self._necesita_doc():
            self.form.borrar_todo()

    def aplanar_formulario(self):
        if self._necesita_doc():
            self.form.aplanar()

    def _menu_lienzo(self, e):
        if not self.doc:
            return
        m = tk.Menu(self, tearoff=0)
        m.add_command(label="Copiar texto de la página", command=self.copiar_texto)
        m.add_command(label="Buscar…", accelerator="Ctrl+F", command=self.abrir_busqueda)
        m.add_separator()
        m.add_command(label="Resaltar", command=lambda: self.set_modo("resaltar"))
        m.add_command(label="Agregar comentario", command=lambda: self.set_modo("nota"))
        m.add_command(label="Firmar", command=lambda: self.set_modo("firma"))
        if formularios.contar(self.doc):
            m.add_separator()
            m.add_command(label="Llenar formulario", command=self.llenar_formulario)
            m.add_command(label="Borrar lo escrito en el formulario", command=self.borrar_formulario)
            m.add_command(label="Fijar formulario (ya no editable)", command=self.aplanar_formulario)
        m.add_separator()
        m.add_command(label="Recortar a lo útil…", command=self.recortar_util)
        m.add_command(label="Buscar hojas en blanco", command=self.buscar_blancas)
        m.add_command(label="Rotar página", accelerator="Ctrl+R", command=lambda: self.rotar(90))
        m.add_command(label="Imprimir…", accelerator="Ctrl+P", command=self.atajo_imprimir)
        m.tk_popup(e.x_root, e.y_root)

    # ================================================================ navegación y zoom
    def ir(self, n, arriba=True):
        if not self.doc:
            return
        n = max(0, min(n, len(self.doc) - 1))
        if n != self.pagina:
            self.pagina = n
            self._refrescar()
            self.cv.yview_moveto(0 if arriba else 1)
        else:
            self._marcar_miniatura()

    def _ir_entrada(self):
        try:
            self.ir(int(self.var_pag.get()) - 1)
        except ValueError:
            self.var_pag.set(str(self.pagina + 1))

    def set_zoom(self, z):
        if not self.doc:
            return
        self.zoom = max(0.25, min(z, 6.0))
        self._refrescar()

    def _ajustar_inicial(self):
        page = self.doc[0]
        modo = self.cfg.get("zoom_inicial", "ancho")
        if modo == "100":
            self.zoom = 1.0
            return
        if modo == "pagina":
            r = page.rect
            self.zoom = max(0.25, min((max(self.cv.winfo_width(), 600) - 2 * MARGEN) / r.width,
                                      (max(self.cv.winfo_height(), 400) - 2 * MARGEN - 60) / r.height))
            return
        ancho = max(self.cv.winfo_width(), 600) - 2 * MARGEN - 20
        self.zoom = max(0.25, min(ancho / page.rect.width, 1.6 * ui.escala_pantalla(self) ** 0.5))

    def ajustar_ancho(self):
        self._ajuste = "ancho"
        if self.doc:
            self.set_zoom((self.cv.winfo_width() - 2 * MARGEN - 20) / self.doc[self.pagina].rect.width)

    def ajustar_pagina(self):
        self._ajuste = "pagina"
        if self.doc:
            r = self.doc[self.pagina].rect
            self.set_zoom(min((self.cv.winfo_width() - 2 * MARGEN) / r.width,
                              (self.cv.winfo_height() - 2 * MARGEN - 60) / r.height))

    def _rueda(self, e, delta=None):
        if not self.doc:
            return
        d = delta if delta is not None else e.delta
        if e.state & 0x0004:
            self.set_zoom(self.zoom * (1.1 if d > 0 else 1 / 1.1))
            return
        y0, y1 = self.cv.yview()
        if d < 0 and y1 >= 0.999:
            self.ir(self.pagina + 1, arriba=True)
        elif d > 0 and y0 <= 0.001:
            if self.pagina > 0:
                self.ir(self.pagina - 1, arriba=False)
        else:
            self.cv.yview_scroll(-2 if d > 0 else 2, "units")

    # ================================================================ búsqueda
    def buscar(self):
        if not self._necesita_doc():
            return
        texto = self.var_buscar.get().strip()
        if not texto:
            return
        self.resultados = core.buscar(self.doc, texto)
        self.idx_resultado = -1
        if not self.resultados:
            self.lbl_busq.config(text="Sin resultados", fg=C["bad"])
            self._refrescar()
            return
        self.lbl_busq.config(fg=C["texto2"])
        for i, (num, _) in enumerate(self.resultados):
            if num >= self.pagina:
                self.idx_resultado = i - 1
                break
        self.siguiente_resultado(1)

    def siguiente_resultado(self, paso):
        if not self.resultados:
            if self.var_buscar.get().strip():
                self.buscar()
            return
        self.idx_resultado = (self.idx_resultado + paso) % len(self.resultados)
        num, r = self.resultados[self.idx_resultado]
        self.lbl_busq.config(text=f"{self.idx_resultado + 1} de {len(self.resultados)}")
        self.pagina = num
        self._refrescar()
        x0, y0, _, _ = self._a_lienzo(r)
        region = [float(v) for v in self.cv.cget("scrollregion").split()]
        self.cv.yview_moveto(max(0, (y0 - self.cv.winfo_height() / 3) / (region[3] or 1)))
        self.cv.xview_moveto(max(0, (x0 - self.cv.winfo_width() / 3) / (region[2] or 1)))

    def resaltar_todos(self):
        if not self._necesita_doc():
            return
        if not self.resultados:
            self.buscar()
            if not self.resultados:
                return
        self._instantanea()
        n = core.resaltar_resultados(self.doc, self.resultados, self._color())
        self.resultados = []
        self.lbl_busq.config(text="")
        self._cambio(miniaturas=True)
        self.aviso(f"Se resaltaron {n} coincidencias. Recuerda guardar.")

    # ================================================================ páginas
    def rotar(self, grados):
        if not self._necesita_doc():
            return
        self._instantanea()
        core.rotar(self.doc, self.pagina, grados)
        self._cambio(miniaturas=True)
        self.ajustar_ancho()

    def rotar_todas(self):
        if not self._necesita_doc():
            return
        self._instantanea()
        for n in range(len(self.doc)):
            core.rotar(self.doc, n, 90)
        self._cambio(miniaturas=True)
        self.ajustar_ancho()

    def mover(self, paso):
        if not self._necesita_doc():
            return
        destino = self.pagina + paso
        if not 0 <= destino < len(self.doc):
            return
        self._instantanea()
        core.mover(self.doc, self.pagina, destino)
        self.pagina = destino
        self._cambio(miniaturas=True)

    def mover_a(self):
        if not self._necesita_doc():
            return
        n = simpledialog.askinteger(APP, f"Mover la página {self.pagina + 1} a la posición (1-{len(self.doc)}):",
                                    minvalue=1, maxvalue=len(self.doc), parent=self)
        if not n:
            return
        self._instantanea()
        core.mover(self.doc, self.pagina, n - 1)
        self.pagina = n - 1
        self._cambio(miniaturas=True)

    def eliminar(self):
        if not self._necesita_doc():
            return
        if len(self.doc) <= 1:
            self.aviso("El PDF debe conservar al menos una página.", "error")
            return
        self._instantanea()
        core.eliminar(self.doc, self.pagina)
        self.resultados = []
        self._cambio(miniaturas=True)
        self.aviso("Página eliminada · Ctrl+Z para recuperarla.")

    def unir(self):
        if not self._necesita_doc():
            return
        rutas = filedialog.askopenfilenames(title="Elige los PDF a agregar (en orden)", filetypes=[("PDF", "*.pdf")])
        if rutas:
            self._unir_rutas(rutas)

    def _unir_rutas(self, rutas):
        antes = len(self.doc)
        self._instantanea()
        try:
            core.unir(self.doc, rutas)
        except Exception as ex:
            self.deshacer.pop()
            messagebox.showerror(APP, f"No se pudo combinar:\n{ex}")
            return
        self._cambio(miniaturas=True)
        self.aviso(f"Se agregaron {len(self.doc) - antes} páginas. Usa «Guardar como» para crear el PDF combinado.")

    def extraer_paginas(self):
        if not self._necesita_doc():
            return
        txt = simpledialog.askstring(APP, f"Páginas a extraer (ej. 1-3, 5, 8-{len(self.doc)}):", parent=self)
        if not txt:
            return
        try:
            paginas = core.parsear_rangos(txt, len(self.doc))
        except ValueError as ex:
            messagebox.showerror(APP, str(ex))
            return
        self._extraer_lista(paginas)

    def _extraer_lista(self, paginas):
        base = os.path.splitext(os.path.basename(self.ruta or "documento"))[0]
        ruta = filedialog.asksaveasfilename(defaultextension=".pdf", initialfile=f"{base}_extracto.pdf",
                                            filetypes=[("PDF", "*.pdf")])
        if ruta:
            core.extraer_paginas(self.doc, paginas, ruta)
            self.aviso(f"Se guardaron {len(paginas)} página(s) en {os.path.basename(ruta)}")

    def dividir_todo(self):
        if not self._necesita_doc():
            return
        carpeta = filedialog.askdirectory(title="Carpeta donde guardar una página por archivo")
        if not carpeta:
            return
        base = os.path.splitext(os.path.basename(self.ruta or "documento"))[0]
        rutas = core.dividir_cada_pagina(self.doc, carpeta, base)
        self.aviso(f"Se crearon {len(rutas)} archivos en {carpeta}")

    # ================================================================ exportar
    def extraer_texto(self):
        if not self._necesita_doc():
            return
        base = os.path.splitext(os.path.basename(self.ruta or "documento"))[0]
        ruta = filedialog.asksaveasfilename(defaultextension=".txt", initialfile=f"{base}.txt",
                                            filetypes=[("Texto", "*.txt")])
        if not ruta:
            return
        core.extraer_texto(self.doc, ruta)
        if os.path.getsize(ruta) < 30 * len(self.doc):
            self.aviso("El texto salió casi vacío: el PDF parece escaneado. Aplica OCR primero.", "info")
        else:
            self.aviso(f"Texto guardado en {os.path.basename(ruta)}")

    def extraer_tablas(self):
        if not self._necesita_doc():
            return
        base = os.path.splitext(os.path.basename(self.ruta or "documento"))[0]
        ruta = filedialog.asksaveasfilename(defaultextension=".xlsx", initialfile=f"{base}_tablas.xlsx",
                                            filetypes=[("Excel", "*.xlsx")])
        if not ruta:
            return
        self.config(cursor="watch")
        self.update_idletasks()
        try:
            n = core.extraer_tablas(self.doc, ruta)
        except PermissionError:
            messagebox.showerror(APP, "No se pudo guardar: ese Excel está abierto. Ciérralo e intenta de nuevo.")
            return
        finally:
            self.config(cursor="")
        if n:
            if messagebox.askyesno(APP, f"Se encontraron {n} tabla(s).\n¿Abrir el Excel ahora?"):
                self._abrir_externo(ruta)
        else:
            self.aviso("No se detectaron tablas. Si el PDF es escaneado, aplica OCR primero.", "info")

    def copiar_texto(self):
        if not self._necesita_doc():
            return
        t = self.doc[self.pagina].get_text("text")
        if not t.strip():
            self.aviso("Esta página no tiene texto. Prueba «Leer esta página (OCR)».", "info")
            return
        self.clipboard_clear()
        self.clipboard_append(t)
        self.aviso(f"Texto de la página {self.pagina + 1} copiado.")

    def pagina_png(self):
        if not self._necesita_doc():
            return
        base = os.path.splitext(os.path.basename(self.ruta or "documento"))[0]
        ruta = filedialog.asksaveasfilename(defaultextension=".png", initialfile=f"{base}_pag{self.pagina + 1}.png",
                                            filetypes=[("PNG", "*.png")])
        if ruta:
            self.doc[self.pagina].get_pixmap(dpi=200).save(ruta)
            self.aviso(f"Imagen guardada: {os.path.basename(ruta)}")

    # ================================================================ comentarios (ratón)
    def _raton_abajo(self, e):
        if not self.doc:
            return
        self.cv.focus_set()
        x, y = self.cv.canvasx(e.x), self.cv.canvasy(e.y)
        m = self.modo.get()
        if self._rec is not None:
            lado = self._rec_lado(x, y)
            if lado:
                self._arrastre = ("rec", lado, x, y, pymupdf.Rect(self._rec["rect"]))
                return
        if m == "ver" and self.form.clic(x, y):          # clic en un campo de formulario: llenarlo
            return
        if m == "ver":
            self.cv.scan_mark(e.x, e.y)
            self._arrastre = ("ver",)
        elif m == "nota":
            texto = simpledialog.askstring(APP, "Escribe tu comentario:", parent=self)
            if texto:
                self._instantanea()
                core.anotar_nota(self.doc, self.pagina, self._a_pagina(x, y), texto)
                self._tras_anotar()
        else:
            col = {"resaltar": ui.COLORES_MARCADOR[self.color_idx][1], "subrayar": C["rojo"]}.get(m, C["azul"])
            self._arrastre = (x, y, self.cv.create_rectangle(x, y, x, y, outline=col, dash=(4, 2), width=2))

    def _raton_mueve(self, e):
        if not self._arrastre:
            return
        if self._arrastre[0] == "rec":
            self._rec_arrastrar(self.cv.canvasx(e.x), self.cv.canvasy(e.y))
            return
        if self._arrastre[0] == "ver":
            self.cv.config(cursor="fleur")
            self.cv.scan_dragto(e.x, e.y, gain=1)
            return
        x0, y0, item = self._arrastre
        self.cv.coords(item, x0, y0, self.cv.canvasx(e.x), self.cv.canvasy(e.y))

    def _raton_arriba(self, e):
        if self._arrastre and self._arrastre[0] == "rec":
            self._arrastre = None
            return
        if not self._arrastre or self._arrastre[0] == "ver":
            self._arrastre = None
            if self.modo.get() == "ver":
                self.cv.config(cursor="")
            return
        x0, y0, item = self._arrastre
        self._arrastre = None
        self.cv.delete(item)
        x1, y1 = self.cv.canvasx(e.x), self.cv.canvasy(e.y)
        if abs(x1 - x0) < 5 or abs(y1 - y0) < 5:
            return
        p0, p1 = self._a_pagina(x0, y0), self._a_pagina(x1, y1)
        rect = pymupdf.Rect(min(p0.x, p1.x), min(p0.y, p1.y), max(p0.x, p1.x), max(p0.y, p1.y))
        m = self.modo.get()
        try:
            if m == "resaltar":
                self._instantanea()
                core.anotar_resaltado(self.doc, self.pagina, rect, self._color())
            elif m == "subrayar":
                self._instantanea()
                core.anotar_subrayado(self.doc, self.pagina, rect)
            elif m == "texto":
                texto = simpledialog.askstring(APP, "Texto a escribir en el recuadro:", parent=self)
                if not texto:
                    return
                self._instantanea()
                core.anotar_texto_libre(self.doc, self.pagina, rect, texto)
            elif m == "firma":
                if not self._ruta_firma:
                    self.dibujar_firma()
                    return
                imagen = self._ruta_firma
                if self._ruta_firma == RUTA_FIRMA:      # tu firma guardada: se confirma una vez por documento
                    if id(self.doc) not in self._firma_permitida:
                        if not messagebox.askyesno(APP, f"¿Poner TU firma guardada en «{self._nombre_doc(self.actual)}»?",
                                                   parent=self):
                            return
                        self._firma_permitida.add(id(self.doc))
                    import seguridad
                    try:
                        imagen = seguridad.leer_protegido(RUTA_FIRMA)
                    except Exception:
                        self.aviso("No se pudo leer tu firma guardada (¿otra cuenta de Windows?). "
                                   "Dibújala de nuevo.", "error")
                        self._ruta_firma = None
                        return
                self._instantanea()
                core.poner_imagen(self.doc, self.pagina, rect, imagen)
        except ValueError as ex:
            if self.deshacer:
                self.deshacer.pop()
            self.aviso(str(ex), "error")
            return
        self._tras_anotar()

    def _tras_anotar(self):
        self._invalidar()
        self.modificado = True
        self._marcar_pestanas()
        self._titulo()
        self._refrescar()
        self._actualizar_miniatura()

    def quitar_anotaciones(self):
        if not self._necesita_doc():
            return
        self._instantanea()
        n = core.quitar_anotaciones(self.doc, self.pagina)
        if n:
            self._cambio(miniaturas=True)
            self.aviso(f"Se quitaron {n} comentario(s) de esta página.")
        else:
            self.deshacer.pop()
            self.aviso("Esta página no tiene comentarios.", "info")

    # ================================================================ firma
    def elegir_firma(self):
        ruta = filedialog.askopenfilename(title="Imagen de firma o sello",
                                          filetypes=[("Imágenes", "*.png *.jpg *.jpeg"), ("Todos", "*.*")])
        if ruta:
            self._ruta_firma = ruta
            self.set_modo("firma")
            self.aviso("Firma lista: arrastra un recuadro en la página para colocarla.")

    def _migrar_firma(self):
        """La firma de versiones anteriores (imagen sin proteger) se cifra y se borra la copia abierta."""
        if os.path.exists(RUTA_FIRMA_VIEJA) and not os.path.exists(RUTA_FIRMA):
            try:
                import seguridad
                with open(RUTA_FIRMA_VIEJA, "rb") as f:
                    seguridad.guardar_protegido(RUTA_FIRMA, f.read())
                os.remove(RUTA_FIRMA_VIEJA)
            except Exception:
                pass

    def dibujar_firma(self):
        VentanaFirma(self, self._firma_guardada)

    def _firma_guardada(self, ruta):
        self._ruta_firma = ruta
        if self.doc:
            self.set_modo("firma")
        self.aviso("Firma guardada: arrastra un recuadro en la página para colocarla.")

    # ================================================================ OCR
    def ocr_documento(self):
        if not self._necesita_doc():
            return
        if not core.buscar_tesseract():
            self._falta_tesseract()
            return
        base = os.path.splitext(os.path.basename(self.ruta or "documento"))[0]
        ruta = filedialog.asksaveasfilename(title="Guardar PDF buscable", defaultextension=".pdf",
                                            initialfile=f"{base}_OCR.pdf", filetypes=[("PDF", "*.pdf")])
        if not ruta:
            return
        datos = self.doc.tobytes()
        prog = VentanaProgreso(self, "Reconociendo texto…", len(self.doc))
        res = {}

        def trabajo():
            try:
                with pymupdf.open("pdf", datos) as copia:
                    res["hechas"] = core.ocr_documento(copia, ruta,
                                                       progreso=lambda i, t: self.after(0, prog.avanzar, i))
            except Exception as ex:
                res["error"] = ex
            self.after(0, fin)

        def fin():
            prog.destroy()
            if "error" in res:
                messagebox.showerror(APP, f"Error en OCR:\n{res['error']}")
            elif res["hechas"] == 0:
                messagebox.showinfo(APP, "Todas las páginas ya tenían texto: no hizo falta reconocer nada.\n"
                                         f"Se guardó una copia en:\n{ruta}")
            elif messagebox.askyesno(APP, f"Listo: se reconoció el texto de {res['hechas']} página(s).\n"
                                          f"Ahora puedes buscar, copiar y extraer tablas.\n\n{ruta}\n\n¿Abrirlo ahora?"):
                self.abrir(ruta)

        threading.Thread(target=trabajo, daemon=True).start()

    def ocr_pagina(self):
        if not self._necesita_doc():
            return
        if not core.buscar_tesseract():
            self._falta_tesseract()
            return
        self.config(cursor="watch")
        self.update_idletasks()
        try:
            texto = core.ocr_texto_pagina(self.doc, self.pagina)
        except Exception as ex:
            messagebox.showerror(APP, f"Error en OCR:\n{ex}")
            return
        finally:
            self.config(cursor="")
        VentanaTexto(self, f"Texto reconocido — página {self.pagina + 1}", texto)

    def _falta_tesseract(self):
        messagebox.showerror(APP, "No se encontraron los datos de idioma del OCR (carpeta «tessdata»).\n"
                                  "Vuelve a generar el programa con 1_CREAR_EXE.bat.")

    # ================================================================ papelería
    # ================================================================ asistente e historial
    def asistente(self, tarea=None):
        from asistente import VentanaAsistente
        VentanaAsistente(self, tarea)

    def historial(self):
        from ventanas_papeleria import VentanaHistorial
        VentanaHistorial(self)

    def ejecutar_tarea(self, clave):
        """Acción directa (Acciones rápidas o «Usar el documento abierto» del asistente)."""
        import tareas
        tareas.contar_uso(clave)
        directas = {
            "imprimir": self.atajo_imprimir,
            "varios": self.imprimir_varios,
            "convertir": self.convertir_a_pdf,
            "fotos": self.fotos_a_pdf,
            "fotosdoc": self.fotos_documentos,
            "credencial": self.credencial,
            "juntar": self.unir_desde_inicio,
        }
        con_doc = {
            "folleto": lambda: self.imprimir(modo="folleto"),
            "poster": lambda: self.imprimir(modo="poster"),
            "aword": self.a_word,
            "separar": self.extraer_paginas,
            "tamano": self.cambiar_tamano,
            "ligero": self.comprimir,
            "firmar": self._empezar_firma,
            "proteger": self.proteger,
            "quitar": self.quitar_contrasena,
        }
        if clave in directas:
            directas[clave]()
        elif clave in con_doc:
            if self.doc and self.vista_actual != "visor":
                self.mostrar("visor")
            self._con_doc(con_doc[clave])

    def _empezar_firma(self):
        self.set_modo("firma")
        self.aviso("Arrastra un recuadro donde quieras la firma. Luego presiona «Guardar».", "info")

    def hacer_tarea(self, clave, rutas):
        """Lo que hace el asistente después de que la persona eligió sus archivos."""
        import convertir
        import tareas
        tareas.contar_uso(clave)
        if clave == "imprimir":
            ruta = rutas[0]
            if convertir.tipo_de(ruta) == "pdf":
                if self.abrir(ruta):
                    self.imprimir()
            else:                                   # Word o foto: se convierte y se abre para imprimir
                self.config(cursor="watch")
                self.update()
                try:
                    doc, avisos = convertir.convertir_lista([ruta])
                finally:
                    self.config(cursor="")
                if not len(doc):
                    messagebox.showerror(APP, "No se pudo abrir el archivo:\n" + "\n".join(avisos))
                    return
                self._convertido(doc, os.path.splitext(os.path.basename(ruta))[0], avisos)
                self.imprimir()
        elif clave == "varios":
            self.imprimir_varios(rutas)
        elif clave == "fotos":
            self.fotos_a_pdf(rutas)
        elif clave == "fotosdoc":
            self.fotos_documentos(rutas)
        elif clave == "credencial":
            self.credencial(rutas)
        elif clave == "convertir":
            self.convertir_a_pdf(rutas)
        elif clave == "juntar":
            self.unir_desde_inicio(rutas)
        else:                                       # tareas sobre un PDF: se abre y se hace
            if not self.abrir(rutas[0]):
                return
            acciones = {"folleto": lambda: self.imprimir(modo="folleto"),
                        "poster": lambda: self.imprimir(modo="poster"), "aword": self.a_word,
                        "separar": self.extraer_paginas, "tamano": self.cambiar_tamano, "ligero": self.comprimir,
                        "firmar": self._empezar_firma, "proteger": self.proteger,
                        "quitar": self.quitar_contrasena}
            if clave in acciones:
                acciones[clave]()

    # ================================================================ nuevas herramientas de papelería
    def imprimir_varios(self, rutas=None):
        VentanaLote(self, rutas, cfg=self.cfg)

    def a_word(self):
        if not self._necesita_doc():
            return
        VentanaAWord(self, self.doc, self.ruta if not self.actual.cifrado else None,
                     al_terminar=self._word_listo)
        
    def _word_listo(self, ruta):
        estadisticas.sumar(convertidos=1)
        self.aviso(f"✓ Word creado: {os.path.basename(ruta)}")
        if messagebox.askyesno(APP, f"Se creó el documento de Word:\n{ruta}\n\n¿Abrirlo ahora?"):
            try:
                os.startfile(ruta)
            except Exception:
                pass

    def cambiar_tamano(self):
        if not self._necesita_doc():
            return
        VentanaTamano(self, self.doc, al_aplicar=self._tamano_listo)

    def _tamano_listo(self, nuevo, texto):
        self._instantanea()
        self.doc.close()
        self.doc = nuevo
        self._cambio(miniaturas=True)
        self.ajustar_ancho()
        self.aviso(f"✓ {texto}. Guárdalo con Ctrl+S (Ctrl+Z para deshacer).")

    def proteger(self):
        if not self._necesita_doc():
            return
        VentanaContrasena(self, al_aceptar=self._proteger_guardar)

    def _proteger_guardar(self, clave):
        base = os.path.splitext(os.path.basename(self.ruta or "documento.pdf"))[0]
        ruta = filedialog.asksaveasfilename(title="Guardar copia protegida", defaultextension=".pdf",
                                            initialfile=f"{base}_protegido.pdf", filetypes=[("PDF", "*.pdf")])
        if not ruta:
            return
        try:
            core.guardar_con_contrasena(self.doc, ruta, clave)
        except Exception as ex:
            messagebox.showerror(APP, f"No se pudo guardar:\n{ex}")
            return
        self.aviso(f"✓ Copia protegida guardada: {os.path.basename(ruta)}")

    def quitar_contrasena(self):
        if not self._necesita_doc():
            return
        if not self.actual.cifrado:
            messagebox.showinfo(APP, "Este PDF no tiene contraseña para abrirse.\n\n"
                                     "(Abre el PDF protegido escribiendo su contraseña y luego usa esta opción.)")
            return
        base = os.path.splitext(os.path.basename(self.ruta or "documento.pdf"))[0]
        ruta = filedialog.asksaveasfilename(title="Guardar copia sin contraseña", defaultextension=".pdf",
                                            initialfile=f"{base}_sin_contraseña.pdf", filetypes=[("PDF", "*.pdf")])
        if not ruta:
            return
        try:
            core.guardar_sin_contrasena(self.doc, ruta)
        except Exception as ex:
            messagebox.showerror(APP, f"No se pudo guardar:\n{ex}")
            return
        self.aviso(f"✓ Copia sin contraseña guardada: {os.path.basename(ruta)}")

    def convertir_a_pdf(self, rutas=None):
        VentanaConvertir(self, rutas, al_crear=self._convertido, cfg=self.cfg)

    def _convertido(self, doc, nombre, avisos):
        estadisticas.sumar(convertidos=1)
        self._cargar_doc(doc, None)
        self.actual.sugerido = nombre
        self.actual.modificado = True
        self._marcar_pestanas()
        if avisos:
            messagebox.showwarning(APP, "Algunos archivos no se pudieron convertir:\n\n" + "\n".join(avisos))
        self.aviso(f"PDF creado ({len(doc)} página(s)). Guárdalo con Ctrl+S o imprímelo.")

    def fotos_a_pdf(self, rutas=None):
        VentanaFotos(self, rutas, al_crear=self._fotos_listas)

    def credencial(self, rutas=None):
        """INE, licencia o credencial: frente y vuelta a tamaño real."""
        from credencial import VentanaCredencial
        VentanaCredencial(self, rutas)

    def fotos_documentos(self, rutas=None):
        """Fotos infantil, pasaporte o visa — de una o varias personas — listas para recortar."""
        from fotos_documentos import VentanaFotosDoc
        VentanaFotosDoc(self, rutas)

    def _fotos_listas(self, doc):
        self._cargar_doc(doc, None)
        self.actual.modificado = True
        self._marcar_pestanas()
        self.aviso(f"PDF creado con {len(doc)} foto(s). Guárdalo con Ctrl+S o imprímelo.")

    def comprimir(self):
        if not self._necesita_doc():
            return
        VentanaComprimir(self, self.doc, self.ruta, al_abrir=self.abrir)

    def configuracion(self):
        if self.vista_actual != "config":
            self._vista_antes_config = self.vista_actual
        if self.doc:
            self._cerrar_flotantes()
        self.mostrar("config")

    def cerrar_configuracion(self):
        """Tache de la pestaña Configuración: regresa a donde estabas (inicio o el documento)."""
        destino = getattr(self, "_vista_antes_config", "inicio")
        if destino == "visor" and self.doc:
            self.mostrar("visor")
        else:
            self.mostrar("inicio")

    def guardar_config(self):
        config.guardar(self.cfg)
        self._aplicar_ajustes_modulos()

    def _aplicar_ajustes_modulos(self):
        import pdf_impresion
        pdf_impresion.SOLO_BN.clear()
        pdf_impresion.SOLO_BN.update(self.cfg.get("impresoras_solo_bn", []))
        core.AJUSTES_OCR.update(dpi=int(self.cfg.get("ocr_dpi", 300)), idioma=self.cfg.get("ocr_idioma", "spa+eng"),
                                nucleos=int(self.cfg.get("ocr_nucleos", 0) or 0))
        import render_paralelo
        render_paralelo.AJUSTES.update(paralelo=bool(self.cfg.get("imprimir_paralelo", True)),
                                       justo=bool(self.cfg.get("calidad_justa", True)))

    def apariencia(self):
        VentanaTemas(self, self.cfg.get("tema", "auto"), self._cambiar_tema)

    def _cambiar_tema(self, clave):
        if clave == self.cfg.get("tema", "auto"):
            return
        self.cfg["tema"] = clave
        config.guardar(self.cfg)
        self.reiniciar()

    def reiniciar(self):
        abiertos = [d.ruta for d in self.docs if d.ruta]
        for d in list(self.docs):
            if d.modificado:
                self.activar(d)
                if not self._confirmar_cambios():
                    return
        if getattr(self, "servidor", None):
            self.servidor.cerrar()
        import subprocess
        if getattr(sys, "frozen", False):
            instalador.lanzar([sys.executable] + abiertos)
        else:
            subprocess.Popen([sys.executable, os.path.abspath(__file__)] + abiertos, close_fds=True)
        self.destroy()

    def instalar(self):
        self.config(cursor="watch")
        self.aviso("Instalando… (unos segundos)")
        self.update()
        try:
            instalador.instalar(escritorio=True)
        except Exception as ex:
            self.config(cursor="")
            messagebox.showerror(APP, f"No se pudo instalar:\n{ex}")
            return
        self.config(cursor="")
        if messagebox.askyesno(APP, f"{APP} quedó instalado:\n• Menú Inicio y escritorio\n• «Abrir con» para archivos PDF\n"
                                    "• Agregar o quitar programas\n\n¿Quieres que sea tu visor de PDF predeterminado?\n"
                                    "(Se abrirá Configuración de Windows: busca «.pdf» y elige " + APP + ")"):
            instalador.abrir_predeterminadas()
        if messagebox.askyesno(APP, "¿Abrir ahora la versión instalada?"):
            abiertos = [d.ruta for d in self.docs if d.ruta and not d.modificado]
            if getattr(self, "servidor", None):
                self.servidor.cerrar()
            instalador.lanzar_instalado(abiertos)
            self.destroy()

    def desinstalar(self):
        if not messagebox.askyesno(APP, f"¿Desinstalar {APP} de este equipo?\n\nTus PDF no se tocan. "
                                        "Tu firma guardada y tu configuración se conservan por si lo vuelves a instalar."):
            return
        for d in list(self.docs):
            if d.modificado:
                self.activar(d)
                if not self._confirmar_cambios():
                    return
        instalador.desinstalar()
        messagebox.showinfo(APP, "Listo. El programa se cerrará y se quitará de este equipo.")
        if getattr(self, "servidor", None):
            self.servidor.cerrar()
        self.destroy()

    # ================================================================ imprimir y varios
    def atajo_imprimir(self):
        """Ctrl+P: imprime el documento abierto; si no hay ninguno, pide el archivo (PDF, Word o foto)."""
        if self.doc:
            if self.vista_actual != "visor":
                self.mostrar("visor")
            self.imprimir()
            return "break"
        from asistente import EXT_TODO
        ruta = filedialog.askopenfilename(title="¿Qué quieres imprimir?", filetypes=EXT_TODO)
        if ruta:
            self.hacer_tarea("imprimir", [ruta])
        return "break"

    def imprimir(self, modo="normal", rango="todas"):
        if not self._necesita_doc():
            return
        VentanaImprimir(self, self.doc, self.pagina, os.path.basename(self.ruta) if self.ruta else
                        f"{getattr(self.actual, 'sugerido', None) or 'Sin título'}.pdf",
                        modo=modo, rango=rango)

    def _abrir_externo(self, ruta):
        try:
            if sys.platform.startswith("win"):
                os.startfile(ruta)
            elif sys.platform == "darwin":
                os.system(f'open "{ruta}"')
            else:
                os.system(f'xdg-open "{ruta}"')
        except Exception:
            pass

    def ayuda(self):
        VentanaTexto(self, "Guía rápida", AYUDA)


# ==================================================================== ventanas auxiliares
class VentanaFirma(tk.Toplevel):
    ANCHO, ALTO = 600, 230

    def __init__(self, padre, al_guardar):
        super().__init__(padre)
        self.title("Crear firma")
        self.configure(bg=C["barra"])
        self.resizable(False, False)
        self.transient(padre)
        self.al_guardar = al_guardar
        self.trazos, self.trazo = [], None
        self.color = "#2F5BD3"
        tk.Label(self, text="Dibuja tu firma", bg=C["barra"], fg=C["texto"], font=F(14, "bold"),
                 anchor="w").pack(fill="x", padx=20, pady=(18, 0))
        tk.Label(self, text="Usa el mouse, un lápiz o el panel táctil. Se guardará para usarla en cualquier PDF.",
                 bg=C["barra"], fg=C["texto2"], font=F(9), anchor="w").pack(fill="x", padx=20, pady=(2, 10))
        self.cv = tk.Canvas(self, width=self.ANCHO, height=self.ALTO, bg="#FFFFFF", highlightthickness=1,
                            highlightbackground=C["borde"], cursor="pencil")
        self.cv.pack(padx=20)
        self.cv.create_line(40, self.ALTO - 55, self.ANCHO - 40, self.ALTO - 55, fill="#C8C8C8")
        self.cv.create_text(48, self.ALTO - 70, text="✕", fill="#B0B0B0", font=F(12))
        self.cv.bind("<ButtonPress-1>", self._inicio)
        self.cv.bind("<B1-Motion>", self._mueve)
        pie = tk.Frame(self, bg=C["barra"])
        pie.pack(fill="x", padx=20, pady=14)
        tk.Label(pie, text="Color:", bg=C["barra"], fg=C["texto2"], font=F(9)).pack(side="left")
        for hexa in ("#2F5BD3", "#1E2230"):
            c = tk.Canvas(pie, width=24, height=24, bg=C["barra"], highlightthickness=0, cursor="hand2")
            c.pack(side="left", padx=2)
            c.create_oval(4, 4, 20, 20, fill=hexa, outline="")
            c.bind("<Button-1>", lambda e, h=hexa: setattr(self, "color", h))
        borrar = tk.Label(pie, text="Borrar", bg=C["barra"], fg=C["azul"], font=F(10, "bold"), cursor="hand2")
        borrar.pack(side="left", padx=16)
        borrar.bind("<Button-1>", lambda e: self._borrar())
        ui.BotonPrimario(pie, "Aplicar", self._guardar).pack(side="right")
        ui.BotonPrimario(pie, "Cancelar", self.destroy, secundario=True).pack(side="right", padx=8)
        self.grab_set()

    def _inicio(self, e):
        self.trazo = [(e.x, e.y)]
        self.trazos.append((self.color, self.trazo))

    def _mueve(self, e):
        x0, y0 = self.trazo[-1]
        self.trazo.append((e.x, e.y))
        self.cv.create_line(x0, y0, e.x, e.y, width=3, capstyle="round", smooth=True, fill=self.color, tags="t")

    def _borrar(self):
        self.trazos = []
        self.cv.delete("t")

    def _guardar(self):
        if not self.trazos:
            messagebox.showinfo(APP, "Dibuja tu firma primero.", parent=self)
            return
        from PIL import Image, ImageDraw
        esc = 3
        img = Image.new("RGBA", (self.ANCHO * esc, self.ALTO * esc), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        for hexa, t in self.trazos:
            col = tuple(int(hexa[i:i + 2], 16) for i in (1, 3, 5)) + (255,)
            pts = [(x * esc, y * esc) for x, y in t]
            if len(pts) > 1:
                d.line(pts, fill=col, width=3 * esc, joint="curve")
            for x, y in pts:
                d.ellipse((x - 1.5 * esc, y - 1.5 * esc, x + 1.5 * esc, y + 1.5 * esc), fill=col)
        caja = img.getbbox()
        if caja:
            img = img.crop((max(0, caja[0] - 10), max(0, caja[1] - 10),
                            min(img.width, caja[2] + 10), min(img.height, caja[3] + 10)))
        import io
        import seguridad
        buf = io.BytesIO()
        img.save(buf, "PNG")
        seguridad.guardar_protegido(RUTA_FIRMA, buf.getvalue())       # solo tu sesión de Windows la puede leer
        self.destroy()
        self.al_guardar(RUTA_FIRMA)


class VentanaProgreso(tk.Toplevel):
    def __init__(self, padre, titulo, total):
        super().__init__(padre)
        self.title(titulo)
        self.configure(bg=C["barra"])
        self.resizable(False, False)
        self.transient(padre)
        self.protocol("WM_DELETE_WINDOW", lambda: None)
        self.total = total
        tk.Label(self, text=titulo, bg=C["barra"], fg=C["texto"], font=F(12, "bold"), anchor="w").pack(fill="x", padx=20, pady=(18, 4))
        self.lbl = tk.Label(self, text=f"Página 0 de {total}", bg=C["barra"], fg=C["texto2"], font=F(9), anchor="w")
        self.lbl.pack(fill="x", padx=20)
        self.barra = ttk.Progressbar(self, length=360, maximum=total)
        self.barra.pack(padx=20, pady=(8, 20))
        self.grab_set()

    def avanzar(self, i):
        ui.progreso_suave(self.barra, i)
        self.lbl.config(text=f"Página {i} de {self.total} · puede tardar unos segundos por página")


class VentanaTexto(tk.Toplevel):
    def __init__(self, padre, titulo, texto):
        super().__init__(padre)
        self.title(titulo)
        self.configure(bg=C["barra"])
        ui.ventana_a_medida(self, 720, 580)
        tk.Label(self, text=titulo, bg=C["barra"], fg=C["texto"], font=F(13, "bold"), anchor="w").pack(fill="x", padx=20, pady=(16, 8))
        pie = tk.Frame(self, bg=C["barra"])
        pie.pack(side="bottom", fill="x", padx=20, pady=12)
        marco = ui.Panel(self, bg=C["campo"], radio=ui.RADIO_MED, padx=2, pady=2, sombra=True, borde=False,
                         llenar=True)
        marco.pack(fill="both", expand=True, padx=20)
        cuerpo = marco.cuerpo
        t = tk.Text(cuerpo, wrap="word", font=F(10), padx=14, pady=12, relief="flat", bg=C["campo"],
                    highlightthickness=0, bd=0,
                    fg=C["texto"], spacing1=2, spacing3=2, insertbackground=C["texto"])
        sb = ttk.Scrollbar(cuerpo, command=t.yview)
        t.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        t.pack(fill="both", expand=True)
        t.insert("1.0", texto or "(sin texto)")
        ui.BotonPrimario(pie, "Cerrar", self.destroy, secundario=True).pack(side="right")
        ui.BotonPrimario(pie, "Copiar todo", lambda: (self.clipboard_clear(),
                                                      self.clipboard_append(t.get("1.0", "end")))).pack(side="right", padx=8)


AYUDA = """BUSCADOR DE ACCIONES
• Ctrl+K (o «¿Qué quieres hacer?» arriba): escribe lo que necesitas —folleto, póster, a Word, comprimir,
  girar, contraseña o el nombre de un archivo— y Enter lo hace.

PAPELERÍA
• Word e imágenes a PDF: convierte .docx, fotos e imágenes y los une en un solo PDF.
• Fotos a PDF: recorta, endereza y limpia fotos del celular (también puedes arrastrarlas a la ventana).
• Comprimir PDF: para correo, SAT y portales con límite de tamaño.
• Configuración: pestaña con el engrane (Ctrl+,) — impresora y opciones de impresión, OCR, colores…

TECLAS RÁPIDAS (pantalla de inicio)
• Ctrl+P Imprimir (si no hay documento abierto, te pide cuál) · Ctrl+P otra vez en la ventana de imprimir = Imprimir
• F2 Convertir a PDF · F4 Imprimir varios · F5 Fotos a PDF · F6 Combinar · F7 PDF a Word
  F8 Comprimir · F9 Folleto · Ctrl+, Configuración · Ctrl+O Abrir

PESTAÑAS
• Cada PDF se abre en su pestaña. Ctrl+Tab cambia de pestaña · Ctrl+W cierra la actual.
• Página principal: Ctrl+I (o Alt+Inicio), la pestaña «Inicio» o clic en el logo. Ctrl+I otra vez regresa al PDF.
• Si das doble clic en un PDF con el programa abierto, se agrega como pestaña.

INICIO
• Arrastra un PDF a la ventana o usa «Seleccionar archivo». Tus archivos recientes aparecen en Inicio.

NAVEGAR
• Barra flotante inferior: página anterior/siguiente, zoom y ajustar al ancho. Clic en el % para elegir zoom.
• Rueda = desplazar (pasa de página al llegar al final) · Ctrl + rueda = zoom · RePág / AvPág · Inicio / Fin.
• En modo «Seleccionar», arrastra la página con el mouse para moverte.

HERRAMIENTAS RÁPIDAS (barra izquierda)
• Seleccionar · Resaltar (elige color arriba) · Subrayar · Comentario · Agregar texto · Firmar.
• Pulsa «Listo» o Esc para volver a Seleccionar.

MINIATURAS
• Clic para ir a la página. Arrastra una miniatura para reordenar. Clic derecho: rotar, mover, extraer,
  imprimir o eliminar.

TODAS LAS HERRAMIENTAS (botón de la derecha)
• Organizar páginas · Comentar · Rellenar y firmar · Exportar (Excel, texto, imagen) · OCR · Imprimir.

BUSCAR (Ctrl+F)
• Enter = siguiente · Mayús+Enter = anterior · «Resaltar todo» marca cada coincidencia con el color elegido.

IMPRIMIR (Ctrl+P)
• Vista previa, rango (ej. 4-20, 40-60), pares/impares, copias, varias páginas por hoja y FOLLETO.
• Color por rangos: ej. 1-6 a color y 7-12 en blanco y negro (o todo B/N con varios rangos).
• Dos impresoras: una para las hojas a color y otra para las de blanco y negro (por rangos o automático).
  Al terminar aparece la guía para juntarlas en orden; puedes numerar las hojas en la esquina.
• Libro (2 en 1): dos páginas seguidas por hoja, como libro abierto, con portada sola y lomo.
• Póster: amplía una página en un mosaico de 2×2 hasta 12×12 hojas (o el que quieras: 4×2, 3×5…),
  con traslape para pegar, marcas de corte y hoja guía (A1, A2, B1…).
• Folleto: doble cara por borde corto, o «Manual» si tu impresora no imprime por ambos lados.
• «Guardar como PDF…» crea el archivo ya acomodado para imprenta o papelería.

OCR
• Ya viene integrado (español e inglés); no hay que instalar nada. Solo procesa las páginas que no tienen texto.

ATAJOS
Ctrl+O abrir · Ctrl+S guardar · Ctrl+Mayús+S guardar como · Ctrl+P imprimir · Ctrl+W cerrar
Ctrl+Z deshacer · Ctrl+F buscar · Ctrl+R rotar · Alt+↑/↓ mover página · Supr eliminar página · F1 ayuda
"""


def _delegar(nombre, defecto):
    def get(self):
        return getattr(self.actual, nombre) if self.actual is not None else (
            defecto() if callable(defecto) else defecto)

    def set_(self, valor):
        if self.actual is not None:
            setattr(self.actual, nombre, valor)
    return property(get, set_)


for _n, _d in (("doc", None), ("ruta", None), ("pagina", 0), ("zoom", 1.0), ("modificado", False),
               ("deshacer", list), ("resultados", list), ("idx_resultado", -1)):
    setattr(LectorPDF, _n, _delegar(_n, _d))


def _actualizar_sin_preguntar(app, instalada):
    """El .exe nuevo reemplaza a la copia instalada (la de los accesos directos y el doble clic en PDF)."""
    app.config(cursor="watch")
    app.aviso(f"Actualizando de la versión {instalada} a la {VERSION}…", "info")
    app.update()
    try:
        instalador.instalar(escritorio=True)
    except Exception as ex:
        app.config(cursor="")
        messagebox.showerror(APP, f"No se pudo actualizar la versión instalada:\n{ex}")
        return
    app.config(cursor="")
    if not any(d.modificado for d in app.docs):
        # se sigue en la copia instalada «en carpeta»: abre más rápido y es la que usan los accesos directos
        abiertos = [d.ruta for d in app.docs if d.ruta]
        try:
            if getattr(app, "servidor", None):
                app.servidor.cerrar()
            instalador.lanzar_instalado(abiertos + (["--actualizar"] if "--actualizar" in sys.argv else []))
            app.destroy()
            return
        except Exception:
            pass
    app.aviso(f"✓ Actualizado a la versión {VERSION}. Los accesos directos ya abren la nueva.")


def _ofrecer_instalacion(app):
    """Primera vez que se abre el .exe fuera de la carpeta de programas: ofrece instalarlo."""
    if not (instalador.es_windows() and instalador.es_exe()) or instalador.corriendo_instalado():
        return
    instalada = instalador.version_instalada()
    if instalada and instalada != VERSION:
        _actualizar_sin_preguntar(app, instalada)          # versión nueva: se actualiza sola
        return
    if app.cfg.get("no_preguntar_instalar"):
        return
    v = tk.Toplevel(app)
    v.title("Instalar")
    v.configure(bg=C["barra"])
    v.resizable(False, False)
    v.transient(app)
    try:
        v._logo = ui.imagen_logo(30)
        tk.Label(v, image=v._logo, bg=C["barra"]).pack(anchor="w", padx=24, pady=(22, 0))
    except Exception:
        pass
    ya = instalador.esta_instalado()
    tk.Label(v, text="¿Actualizar la versión instalada?" if ya else f"¿Instalar {APP} en este equipo?",
             bg=C["barra"], fg=C["texto"], font=F(14, "bold"), anchor="w").pack(fill="x", padx=24, pady=(10, 4))
    tk.Label(v, text="Queda en el menú Inicio y el escritorio, aparece en «Abrir con» para los PDF\n"
                     "y se puede quitar desde Agregar o quitar programas. No pide permisos de administrador.",
             bg=C["barra"], fg=C["texto2"], font=F(10), justify="left", anchor="w").pack(fill="x", padx=24)
    var = tk.BooleanVar(value=False)
    ttk.Checkbutton(v, text="No volver a preguntar", variable=var).pack(anchor="w", padx=24, pady=(12, 0))
    pie = tk.Frame(v, bg=C["barra"])
    pie.pack(fill="x", padx=24, pady=18)

    def cerrar(instalar):
        if var.get():
            app.cfg["no_preguntar_instalar"] = True
            config.guardar(app.cfg)
        v.destroy()
        if instalar:
            app.instalar()
    ui.BotonPrimario(pie, "Actualizar" if ya else "Instalar", lambda: cerrar(True)).pack(side="right")
    ui.BotonPrimario(pie, "Usar sin instalar", lambda: cerrar(False), secundario=True).pack(side="right", padx=8)
    v.grab_set()


def main():
    if sys.platform.startswith("win"):
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("LaGoma.LectorPDF")
        except Exception:
            pass
    if "--desinstalar" in sys.argv:
        raiz = tk.Tk()
        raiz.withdraw()
        if messagebox.askyesno(APP, f"¿Desinstalar {APP} de este equipo?\n\nTus PDF no se tocan."):
            instalador.desinstalar()
            messagebox.showinfo(APP, "Listo, se desinstaló.")
        raiz.destroy()
        return
    rutas = [os.path.abspath(a) for a in sys.argv[1:] if os.path.isfile(a)]
    rutas += ["lagoma:tarea:" + a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--tarea=")]
    # instantáneo: si se pudo reservar, no hay otra ventana abierta (se intenta antes, en arranque.preparar)
    puerto = arranque.PUERTO if arranque.PREPARADO else instancia.reservar()
    abierta = None if puerto is not None else instancia.version_abierta()
    if abierta == VERSION and instancia.enviar_a_existente(rutas, VERSION):
        return                                    # ya estaba abierto: los archivos se abren allá
    if abierta is not None and abierta != VERSION and "--actualizar" in sys.argv:
        instalador.cerrar_otras_ventanas()            # actualización: la vieja ya preguntó por los cambios
    elif abierta is not None and abierta != VERSION:
        arranque.cerrar_bienvenida()
        # hay abierta OTRA versión (la vieja): si no se cierra, Windows seguiría usando esa
        raiz = tk.Tk()
        raiz.withdraw()
        cerrar = messagebox.askyesno(
            APP, f"Hay una ventana de {APP} de otra versión abierta ({abierta}).\n\n"
                 f"Para usar la versión {VERSION} hay que cerrarla.\n"
                 "¿Cerrarla ahora? (si tenía cambios sin guardar, se perderán)")
        raiz.destroy()
        if not cerrar:
            return
        instalador.cerrar_otras_ventanas()
    if (instalador.es_windows() and instalador.es_exe() and not instalador.corriendo_instalado()
            and "--portatil" not in sys.argv and instalador.version_instalada() == VERSION
            and os.path.exists(instalador.DESTINO)):
        # Se abrió el .exe de un solo archivo (Descargas, USB…) pero esta misma versión ya está instalada
        # «en carpeta», que abre en ~1 s: se le pasan los archivos y este se cierra.
        try:
            if puerto is not None:
                puerto.close()
            arranque.cerrar_bienvenida()
            instalador.lanzar_instalado([a for a in sys.argv[1:] if a != "--actualizar"])
            return
        except Exception:
            pass
    arranque.marcar("antes_de_ventana")
    import tkinter
    tkinter._default_root = None                  # la ventana principal es la «raíz», no la del logo
    global SEGUNDO_PLANO, AYUDANTE
    SEGUNDO_PLANO = "--segundo-plano" in sys.argv
    AYUDANTE = "--ayudante" in sys.argv
    app = LectorPDF()
    if AYUDANTE:
        padre = next((int(a.split("=", 1)[1]) for a in sys.argv if a.startswith("--padre=")), None)
        if padre:
            def vigilar_padre():
                if _proceso_vivo(padre):
                    app.after(4000, vigilar_padre)
                elif app.state() == "withdrawn" and not any(w.state() != "withdrawn" for w in app._sueltas()):
                    if getattr(app, "servidor", None):
                        app.servidor.cerrar()
                    app.destroy()                 # se cerró la ventana web y no hay nada abierto
                else:
                    app.after(4000, vigilar_padre)
            app.after(4000, vigilar_padre)
    if SEGUNDO_PLANO:
        app.withdraw()                            # al prender Windows: lista, pero escondida
        app._en_reposo = True
    arranque.marcar("ventana_construida")
    arranque.avanzar_bienvenida(1.0)
    app.servidor = instancia.Servidor(app.recibir_rutas, VERSION, sock=puerto)
    if rutas:
        archivos = [r for r in rutas if not r.startswith("lagoma:tarea:")]
        if archivos:
            app.after_idle(lambda: app._abrir_varios(archivos))     # en cuanto se vea la ventana
        for r in rutas:
            if r.startswith("lagoma:tarea:"):
                app.after(900, lambda c=r[13:]: app._tarea_externa(c))
    if not SEGUNDO_PLANO and "--modo-clasico" not in sys.argv:
        app.after(800, lambda: _ofrecer_instalacion(app))
    app.after_idle(lambda: app.after(0, app._ventana_lista))
    app.mainloop()


def _proceso_vivo(pid):
    if not sys.platform.startswith("win"):
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False
    import ctypes
    k = ctypes.windll.kernel32
    h = k.OpenProcess(0x00100000, False, pid)           # SYNCHRONIZE
    if not h:
        return False
    try:
        return k.WaitForSingleObject(h, 0) == 0x102       # WAIT_TIMEOUT: sigue vivo
    finally:
        k.CloseHandle(h)


def _arrancar():
    try:
        main()
    except Exception:
        arranque.cerrar_bienvenida()
        import traceback
        detalle = traceback.format_exc()
        try:
            os.makedirs(CARPETA_CONFIG, exist_ok=True)
            with open(os.path.join(CARPETA_CONFIG, "error.log"), "a", encoding="utf-8") as f:
                f.write(time.strftime("\n==== %Y-%m-%d %H:%M:%S ====\n") + detalle)
        except Exception:
            pass
        try:
            r = tk.Tk()
            r.withdraw()
            messagebox.showerror(APP, "El programa encontró un error y tuvo que cerrarse.\n\n"
                                      f"{detalle.strip().splitlines()[-1]}\n\n"
                                      f"Se guardó el detalle en:\n{os.path.join(CARPETA_CONFIG, 'error.log')}")
            r.destroy()
        except Exception:
            pass


if __name__ == "__main__":
    import multiprocessing
    multiprocessing.freeze_support()          # necesario para el OCR en varios núcleos dentro del .exe
    _arrancar()

"""
Menú «⋯» del estilo La Goma: una tarjeta de papel con esquinas redondeadas y sombra, en lugar del menú
nativo de Windows (que no se puede redondear ni cambiarle la letra). Pocas opciones, sin submenús:
todo lo demás está en el buscador de acciones (Ctrl+K).
"""
import os
import tkinter as tk

import ui_estilo as ui
from ui_estilo import C, F, icono, fuente_icono


class MenuGoma:
    ANCHO = 300

    def __init__(self, app):
        self.app = app
        self.mas_recientes = False
        self.filas = []
        ancho = round(self.ANCHO * ui.ESCALA_TEXTO)
        self.panel = ui.Panel(app, bg=C["barra"], radio=ui.RADIO_MED, padx=4, pady=4, sombra=True, borde=False)
        b = app.btn_menu
        app.update_idletasks()
        x = b.winfo_rootx() - app.winfo_rootx() + b.winfo_width()
        self._y = b.winfo_rooty() - app.winfo_rooty() + b.winfo_height() + 4
        self.panel.place(x=x, y=self._y - 8, anchor="ne", width=ancho)
        self._llenar()
        self.panel.lift()
        self._animar(0)
        # cerrar con Esc o con un clic fuera de la tarjeta (se restaura lo que hubiera antes)
        self._antes_clic = app.tk.call("bind", "all", "<ButtonPress-1>")
        self._antes_esc = app.tk.call("bind", "all", "<Key-Escape>")
        app.bind_all("<ButtonPress-1>", self._clic_fuera, add="+")
        app.bind_all("<Key-Escape>", lambda e: self.cerrar(), add="+")

    def _animar(self, paso):
        if paso > 3:
            return
        try:
            self.panel.place_configure(y=self._y - 8 + paso * 2 + (paso == 3) * 2)
        except tk.TclError:
            return
        self.panel.after(16, lambda: self._animar(paso + 1))

    # ------------------------------------------------------------------ contenido
    def _llenar(self):
        for w in self.panel.cuerpo.winfo_children():
            w.destroy()
        self.filas = []
        app, hay_doc = self.app, bool(self.app.doc)
        self._grupo("DOCUMENTO", primero=True)
        self._fila("abrir", "Abrir…", "Ctrl+O", app.abrir)
        if hay_doc:
            self._fila("guardar", "Guardar", "Ctrl+S", app.guardar)
            self._fila("guardar", "Guardar como…", "Ctrl+Mayús+S", app.guardar_como)
            self._fila("imprimir", "Imprimir…", "Ctrl+P", app.atajo_imprimir)
        self._recientes()
        self._grupo("HERRAMIENTAS")
        self._fila("herramientas", "Todas las herramientas…", "Ctrl+K", app.buscador_acciones)
        self._fila("lista", "Historial de impresiones", "Ctrl+H", app.historial)
        discreto = app.cfg.get("modo_discreto", False)
        self._fila("candado", "Modo discreto: " + ("encendido" if discreto else "apagado"), "",
                   app.alternar_discreto, nota="No guarda recientes ni nombres de archivo" if not discreto
                   else "Clic para apagarlo")
        temp = app.cfg.get("temporada", True)
        self._fila("estrella", "Decoración de temporada: " + ("encendida" if temp else "apagada"), "",
                   app.alternar_temporada, nota="Nieve, confeti, papel picado… en el Inicio" if not temp
                   else "Clic para apagarla")
        self._grupo("PROGRAMA")
        self._fila("config", "Configuración", "Ctrl+,", app.configuracion)
        self._fila("ayuda", "Guía rápida", "F1", app.ayuda)
        pend = getattr(app, "_act_pendiente", None)
        lista = app.cfg.get("actualizacion_lista")
        if pend or lista:
            v = pend[1] if pend else lista[1]
            fila = self._fila("actualizar", f"Actualizar a la versión {v}", "", app.mostrar_actualizacion,
                              nota="Publicada en internet"
                              if pend else "Ya bajada: solo falta instalarla")
            punto = tk.Canvas(fila.cuerpo, width=10, height=10, bg=C["barra"], highlightthickness=0)
            punto.create_oval(1, 1, 9, 9, fill=C["goma"], outline="")
            punto.pack(side="right", padx=(6, 2))
        else:
            self._fila("actualizar", "Buscar actualización", "", app.mostrar_actualizacion)
        try:
            import instalador
            if instalador.es_windows() and instalador.es_exe() and not instalador.corriendo_instalado():
                self._fila("abrir", "Instalar en este equipo…", "", app.instalar)
        except Exception:
            pass
        if app.cfg.get("web_usar_clasico"):          # 10.1
            self._fila("abrir", "Volver a la ventana nueva", "", app._volver_ventana_nueva,
                       nota="La de la versión 10 (se eligió abrir siempre en modo clásico)")
        nota = "Se queda listo en segundo plano" if app.cfg.get("residente", False) else ""
        self._fila("cerrar", "Salir", "", app.salir, nota=nota)

    def _grupo(self, texto, primero=False):
        tk.Label(self.panel.cuerpo, text=texto, bg=C["barra"], fg=C["texto3"], font=F(8, "bold"), anchor="w",
                 padx=12).pack(fill="x", pady=((4 if primero else 10), 2))

    def _fila(self, ico, texto, tecla, comando, nota="", apagada=False, mini=None, al_quitar=None):
        p = ui.Panel(self.panel.cuerpo, bg=C["barra"], radio=ui.RADIO_CH, padx=6, pady=1, sombra=False,
                     borde=False, cursor="" if apagada else "hand2")
        p.pack(fill="x")
        c = p.cuerpo
        if mini is not None:
            tk.Label(c, image=mini, bg=C["barra"]).pack(side="left", padx=(0, 10))
        else:
            tk.Label(c, text=icono(ico), font=fuente_icono(12), bg=C["barra"],
                     fg=C["texto3"] if apagada else C["texto2"], width=2).pack(side="left", padx=(0, 8))
        txt = tk.Frame(c, bg=C["barra"])
        txt.pack(side="left", fill="x", expand=True)
        tk.Label(txt, text=texto, bg=C["barra"], fg=C["texto3"] if apagada else C["texto"], font=F(10),
                 anchor="w").pack(fill="x")
        if nota:
            tk.Label(txt, text=nota, bg=C["barra"], fg=C["texto3"], font=F(8), anchor="w").pack(fill="x")
        if al_quitar is not None:
            q = tk.Label(c, text="Quitar", bg=C["barra"], fg=C["goma"], font=F(8, "bold"), cursor="hand2")
            q.pack(side="right")
            q.bind("<Button-1>", lambda e: (al_quitar(), "break")[1])
        elif tecla:
            tk.Label(c, text=tecla, bg=C["barra"], fg=C["texto3"], font=F(8)).pack(side="right", padx=(8, 0))
        if apagada:
            return p

        def entra(_):
            p.configure_fondo(C["goma2"])

        def sale(e):
            x, y = p.winfo_pointerxy()
            dentro = p.winfo_containing(x, y)
            if dentro is None or not str(dentro).startswith(str(p)):
                p.configure_fondo(C["barra"])

        def clic(_):
            self.cerrar()
            self.app.after(10, comando)
        for w in [p] + self._todos(p):
            if getattr(w, "cget", None) and w.winfo_class() == "Label" and w.cget("text") == "Quitar":
                continue
            w.bind("<Enter>", entra, add="+")
            w.bind("<Leave>", sale, add="+")
            w.bind("<Button-1>", clic)
        self.filas.append(p)
        return p

    @staticmethod
    def _todos(w):
        hijos = []
        for h in w.winfo_children():
            hijos.append(h)
            hijos += MenuGoma._todos(h)
        return hijos

    def _recientes(self):
        rec = self.app._recientes()
        if not rec:
            return
        self._grupo("RECIENTES")
        cuantos = 10 if self.mas_recientes else 3
        for r in rec[:cuantos]:
            ruta = r["ruta"]
            nombre = os.path.basename(ruta)
            corto = nombre if len(nombre) <= 30 else nombre[:28] + "…"
            if os.path.exists(ruta):
                self._fila("pagina", corto, "", lambda p=ruta: self.app.abrir(p),
                           nota=self.app._hace(r.get("t", 0)), mini=self.app._mini_reciente(ruta))
            else:
                self._fila("pagina", corto, "", None, nota="Ya no está aquí", apagada=True,
                           al_quitar=lambda p=ruta: self._quitar(p))
        if len(rec) > 3:
            l = tk.Label(self.panel.cuerpo, text="Ver menos" if self.mas_recientes else f"Ver más ({min(len(rec), 10) - 3})",
                         bg=C["barra"], fg=C["azul"], font=F(9, "bold"), anchor="w", padx=14, cursor="hand2")
            l.pack(fill="x", pady=(2, 0))
            l.bind("<Button-1>", lambda e: self._alternar_mas())

    def _alternar_mas(self):
        self.mas_recientes = not self.mas_recientes
        self._llenar()

    def _quitar(self, ruta):
        self.app._quitar_reciente(ruta)
        self._llenar()

    # ------------------------------------------------------------------ cerrar
    def _clic_fuera(self, e):
        try:
            if str(e.widget).startswith(str(self.panel)) or e.widget is self.app.btn_menu.panel or \
                    str(e.widget).startswith(str(self.app.btn_menu.panel)):
                return
        except (AttributeError, tk.TclError):
            pass
        self.cerrar()

    def cerrar(self):
        if getattr(self.app, "_menu_goma", None) is self:
            self.app._menu_goma = None
        try:
            self.app.tk.call("bind", "all", "<ButtonPress-1>", self._antes_clic)
            self.app.tk.call("bind", "all", "<Key-Escape>", self._antes_esc)
        except tk.TclError:
            pass
        try:
            self.panel.destroy()
        except tk.TclError:
            pass

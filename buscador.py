"""
Buscador de acciones (Ctrl+K) del estilo La Goma: escribes lo que necesitas — «folleto», «póster»,
«a word», «comprimir», el nombre de un archivo — y Enter lo hace. Reemplaza muchos botones.
"""
import os
import time
import tkinter as tk
import unicodedata

import ui_estilo as ui
from ui_estilo import C, F, icono, fuente_icono

MAX_FILAS = 8


def normalizar(t):
    t = unicodedata.normalize("NFD", (t or "").lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


class Accion:
    def __init__(self, titulo, desc, comando, palabras="", tecla="", ico="check", archivo=False):
        self.titulo, self.desc, self.comando, self.tecla, self.ico = titulo, desc, comando, tecla, ico
        self.archivo = archivo
        self._t = normalizar(titulo)
        self._p = normalizar(palabras)
        self._d = normalizar(desc)
        self._palabras_t = self._t.replace("/", " ").split()
        self._todas = (self._t + " " + self._p + " " + self._d).replace("/", " ").split()

    def puntaje(self, consulta):
        """0 = no coincide. Más alto = mejor (título que empieza igual > palabra del título > clave > texto)."""
        if not consulta:
            return 1
        partes = consulta.split()
        total = 0
        for q in partes:
            if any(w.startswith(q) for w in self._palabras_t):
                total += 50
            elif q in self._t:
                total += 30
            elif any(w.startswith(q) for w in self._todas):
                total += 20
            elif len(q) >= 4 and (q in self._p or q in self._d):
                total += 8
            else:
                return 0
        if self._t.startswith(consulta):
            total += 100
        if self.archivo:
            total -= 5                                # a igualdad, primero las acciones
        return total


class BuscadorAcciones:
    """Tarjeta flotante sobre la ventana principal (no es otra ventana: el foco nunca se pierde)."""

    def __init__(self, app, acciones, sugeridas):
        self.app, self.acciones, self.sugeridas = app, acciones, sugeridas
        self.sel, self.vistas = 0, []
        ancho = round(640 * ui.ESCALA_TEXTO)
        self.panel = ui.Panel(app, bg=C["barra"], radio=ui.RADIO_GR, padx=0, pady=0, sombra=True, borde=True)
        self.panel.place(relx=0.5, y=round(74 * ui.ESCALA_TEXTO), anchor="n", width=ancho)
        c = self.panel.cuerpo
        cab = tk.Frame(c, bg=C["barra"], padx=18, pady=12)
        cab.pack(fill="x")
        tk.Label(cab, text=icono("buscar"), font=fuente_icono(15), bg=C["barra"], fg=C["goma"]).pack(side="left")
        self.var = tk.StringVar()
        self.ent = tk.Entry(cab, textvariable=self.var, relief="flat", bd=0, bg=C["barra"], fg=C["texto"],
                            insertbackground=C["goma"], font=ui.FT(17) if ui.GOMA else F(15),
                            highlightthickness=0)
        self.ent.pack(side="left", fill="x", expand=True, padx=(12, 8), ipady=4)
        ui.Pildora(cab, "Esc", tam=8, cursor="hand2", comando=self.cerrar).pack(side="right")
        tk.Frame(c, bg=C["borde"], height=1).pack(fill="x")
        self.lbl_grupo = tk.Label(c, text="", bg=C["barra"], fg=C["texto3"], font=F(8, "bold"), anchor="w",
                                  padx=22)
        self.lbl_grupo.pack(fill="x", pady=(10, 2))
        self.lista = tk.Frame(c, bg=C["barra"], padx=10)
        self.lista.pack(fill="x")
        self.filas = [self._fila(i) for i in range(MAX_FILAS)]
        self.vacio = tk.Label(c, text="", bg=C["barra"], fg=C["texto2"], font=F(10), anchor="w", padx=22,
                              justify="left")
        tk.Frame(c, bg=C["borde"], height=1).pack(fill="x", pady=(8, 0))
        tk.Label(c, text="↑ ↓ moverte    Enter hacerlo    Escribe: «póster», «a Word», «comprimir», un archivo…",
                 bg=C["barra"], fg=C["texto3"], font=F(8), anchor="w", padx=22, pady=9).pack(fill="x")

        self.var.trace_add("write", lambda *a: self.filtrar())
        self.ent.bind("<Down>", lambda e: self.mover(1))
        self.ent.bind("<Up>", lambda e: self.mover(-1))
        self.ent.bind("<Return>", lambda e: self.ejecutar())
        self.ent.bind("<KP_Enter>", lambda e: self.ejecutar())
        self.ent.bind("<Escape>", lambda e: self.cerrar())
        self.ent.bind("<FocusOut>", lambda e: self.panel.after(120, self._quizas_cerrar))
        self.filtrar()
        self.panel.lift()
        self.ent.focus_force()

    # ------------------------------------------------------------------ filas
    def _fila(self, i):
        f = tk.Frame(self.lista, bg=C["barra"], padx=10, pady=7, cursor="hand2")
        ic = tk.Label(f, text="", font=fuente_icono(13), bg=C["suave"], fg=C["texto2"], width=3, pady=4)
        ic.pack(side="left")
        txt = tk.Frame(f, bg=C["barra"])
        txt.pack(side="left", fill="x", expand=True, padx=(12, 0))
        t = tk.Label(txt, text="", font=F(11, "bold"), bg=C["barra"], fg=C["texto"], anchor="w")
        t.pack(fill="x")
        d = tk.Label(txt, text="", font=F(9), bg=C["barra"], fg=C["texto2"], anchor="w")
        d.pack(fill="x")
        k = tk.Label(f, text="", font=F(8, "bold"), bg=C["barra"], fg=C["texto3"])
        k.pack(side="right")
        partes = (f, ic, txt, t, d, k)
        for w in partes:
            w.bind("<Button-1>", lambda e, n=i: self.ejecutar(n))
            w.bind("<Enter>", lambda e, n=i: self._marcar(n))
        f.partes = partes
        return f

    def _pintar_fila(self, i, activa):
        f = self.filas[i]
        fondo = C["goma2"] if activa else C["barra"]
        for w in (f, f.partes[2], f.partes[3], f.partes[4], f.partes[5]):
            w.configure(bg=fondo)
        f.partes[1].configure(bg=C["barra"] if activa else C["suave"], fg=C["goma"] if activa else C["texto2"])
        f.partes[3].configure(fg=C["goma"] if activa and ui.MODO_OSCURO else C["texto"])

    def _marcar(self, n):
        if n < len(self.vistas):
            self.sel = n
            for i in range(len(self.vistas)):
                self._pintar_fila(i, i == n)

    # ------------------------------------------------------------------ búsqueda
    def filtrar(self):
        q = normalizar(self.var.get()).strip()
        if not q:
            self.vistas = self.sugeridas[:MAX_FILAS]
            self.lbl_grupo.configure(text="SUGERENCIAS")
        else:
            con = [(a.puntaje(q), k, a) for k, a in enumerate(self.acciones)]
            con = [x for x in con if x[0] > 0]
            con.sort(key=lambda x: (-x[0], x[1]))
            self.vistas = [a for _, _, a in con[:MAX_FILAS]]
            self.lbl_grupo.configure(text="RESULTADOS" if self.vistas else "")
        for i, f in enumerate(self.filas):
            if i < len(self.vistas):
                a = self.vistas[i]
                f.partes[1].configure(text=icono(a.ico))
                f.partes[3].configure(text=a.titulo)
                f.partes[4].configure(text=a.desc)
                f.partes[5].configure(text=a.tecla)
                if not f.winfo_manager():
                    f.pack(fill="x", pady=1)
            else:
                f.pack_forget()
        if self.vistas:
            self.vacio.pack_forget()
        else:
            self.vacio.configure(text=f"No encontré «{self.var.get().strip()}».\n"
                                      "Prueba con otra palabra: imprimir, folleto, Word, fotos, juntar, girar…")
            self.vacio.pack(fill="x", pady=(10, 4), after=self.lista)
        self.sel = 0
        self._marcar(0)

    def mover(self, paso):
        if self.vistas:
            self._marcar((self.sel + paso) % len(self.vistas))
        return "break"

    def ejecutar(self, n=None):
        n = self.sel if n is None else n
        if n >= len(self.vistas):
            return "break"
        accion = self.vistas[n]
        self.cerrar()
        self.app.after(10, accion.comando)
        return "break"

    # ------------------------------------------------------------------ cerrar
    def _quizas_cerrar(self):
        try:
            foco = self.app.focus_get()
        except (KeyError, tk.TclError):
            foco = None
        if foco is None or not str(foco).startswith(str(self.panel)):
            self.cerrar()

    def cerrar(self):
        if getattr(self.app, "_buscador", None) is self:
            self.app._buscador = None
        try:
            self.panel.destroy()
        except tk.TclError:
            pass
        return "break"


def acciones_de(app):
    """Todo lo que se puede hacer desde el buscador: las tareas del catálogo, lo del menú y los recientes."""
    import tareas
    lista = []
    teclas = {c: tareas.TECLAS[i] for i, c in enumerate(tareas.acciones_rapidas(app.cfg))}
    extra = {   # palabras con que la gente lo busca
        "imprimir": "impresora mandar", "varios": "muchos archivos lote", "folleto": "librito revista doblar grapar",
        "poster": "poster cartel grande mosaico lona", "convertir": "docx word imagen foto jpg png crear pdf",
        "fotos": "celular telefono escanear camara",
        "fotosdoc": "infantil pasaporte visa foto fotografia tamano infantil ninos escuela",
        "credencial": "ine credencial licencia identificacion ife dos lados frente vuelta reverso", "aword": "a word editar docx convertir",
        "juntar": "unir combinar pegar", "separar": "dividir extraer sacar", "tamano": "carta oficio a4 hoja",
        "ligero": "comprimir reducir pesado correo sat", "firmar": "firma sello",
        "proteger": "contrasena password clave", "quitar": "contrasena desbloquear",
    }
    for t in tareas.TAREAS:
        lista.append(Accion(t.nombre, t.desc, lambda c=t.clave: app.ejecutar_tarea(c), extra.get(t.clave, ""),
                            teclas.get(t.clave, ""), t.icono))

    def con_doc(f):
        return lambda: app._con_doc(f) if not app.doc else f()
    mas = [
        ("Abrir archivo", "Buscar un PDF, Word o foto en tu equipo", app.abrir, "abrir buscar", "Ctrl+O", "abrir"),
        ("Página principal", "Volver al inicio", app.ir_inicio, "inicio home", "Ctrl+I", "inicio"),
        ("Guardar", "Guardar los cambios del documento", app.guardar, "salvar", "Ctrl+S", "guardar"),
        ("Guardar como…", "Guardar una copia con otro nombre", app.guardar_como, "copia salvar", "", "guardar"),
        ("Deshacer", "Quitar el último cambio", app.deshacer_accion, "regresar", "Ctrl+Z", "deshacer"),
        ("Buscar en el documento", "Encontrar una palabra en el PDF abierto", app.abrir_busqueda,
         "texto palabra encontrar", "Ctrl+F", "buscar"),
        ("Recortar a lo útil", "Dejar solo el recuadro con la información (constancias, comprobantes)",
         con_doc(app.recortar_util), "recortar cortar margen blanco util constancia comprobante", "", "ajustar"),
        ("Quitar hojas en blanco", "Buscar y quitar las páginas vacías del PDF", con_doc(app.buscar_blancas),
         "blanco vacia vacias quitar hojas paginas eliminar", "", "pagina"),
        ("Buscar actualización", "Ver si hay una versión nueva del programa publicada en internet",
         lambda: app._buscar_actualizacion(avisar_si_no=True), "actualizar version nueva update", "", "config"),
        ("Llenar formulario", "Escribir en los campos del PDF (SAT, IMSS, escuelas, solicitudes…)",
         app.llenar_formulario, "formulario campos llenar rellenar solicitud", "", "texto"),
        ("Borrar lo escrito en el formulario", "Dejar los campos en blanco", app.borrar_formulario,
         "formulario limpiar vaciar campos", "", "borrador"),
        ("Fijar formulario", "Lo escrito queda fijo en la hoja (ya no editable)", app.aplanar_formulario,
         "formulario aplanar fijar bloquear", "", "candado"),
        ("Girar página", "Rotar a la derecha", lambda: app.rotar(90), "rotar voltear", "Ctrl+R", "rotar"),
        ("Girar todas las páginas", "Rotar el documento completo", app.rotar_todas, "rotar todo", "", "rotar"),
        ("Eliminar página", "Quitar la página actual", app.eliminar, "borrar quitar", "Supr", "eliminar"),
        ("Mover página a…", "Cambiar el orden de las páginas", app.mover_a, "orden reordenar", "", "mover"),
        ("Agregar PDF al final", "Juntar otro PDF a este documento", app.unir, "unir combinar", "", "unir"),
        ("Separar en una página por archivo", "Cada página como PDF aparte", app.dividir_todo,
         "dividir partir", "", "dividir"),
        ("Copiar texto de la página", "Al portapapeles", app.copiar_texto, "copiar", "", "copiar"),
        ("Texto a archivo .txt", "Sacar todo el texto del PDF", app.extraer_texto, "exportar txt", "", "texto_ext"),
        ("Tablas a Excel", "Pasar las tablas del PDF a una hoja de cálculo", app.extraer_tablas,
         "xlsx exportar tabla", "", "tabla"),
        ("Página como imagen PNG", "Guardar la página actual como imagen", app.pagina_png, "foto jpg exportar",
         "", "imagen"),
        ("Reconocer texto (OCR)", "Hacer buscable un PDF escaneado", app.ocr_documento, "escaneado ocr leer",
         "", "ocr"),
        ("Dibujar mi firma", "Crear una firma para poner en documentos", app.dibujar_firma, "firma", "", "firma"),
        ("Quitar comentarios de esta página", "Borra resaltados, notas y firmas", app.quitar_anotaciones,
         "anotaciones limpiar", "", "borrador"),
        ("Historial de impresiones", "Qué se imprimió, cuándo y cuántas hojas", app.historial,
         "hojas impresas ticket cuentas", "Ctrl+H", "lista"),
        ("¿Qué quieres hacer? (asistente)", "Te guía paso a paso", app.asistente, "ayuda guia asistente", "",
         "ayuda"),
        ("Configuración", "Impresoras, apariencia, rendimiento…", app.configuracion,
         "ajustes opciones preferencias impresora", "Ctrl+,", "config"),
        ("Apariencia y colores", "Tema claro u oscuro, color principal", app.apariencia,
         "tema oscuro claro color estilo", "", "config"),
        ("Guía rápida", "Atajos y cómo se usa", app.ayuda, "ayuda atajos teclas", "F1", "ayuda"),
        ("Decoración de temporada (encender/apagar)", "Nieve, confeti, papel picado… en el Inicio según el mes",
         app.alternar_temporada, "decoracion temporada navidad nieve fiestas adornos animacion", "", "estrella"),
        ("Modo discreto (encender/apagar)", "No guardar recientes ni nombres de archivo de clientes",
         app.alternar_discreto, "privado privacidad incognito rastros discreto", "", "candado"),
        ("Borrar rastros de clientes", "Miniaturas, recientes y nombres del historial", app.borrar_rastros_ya,
         "privacidad limpiar borrar rastros historial", "", "eliminar"),
        ("Cerrar documento", "Cerrar la pestaña actual", app.cerrar_documento, "cerrar pestana", "Ctrl+W",
         "cerrar"),
    ]
    for titulo, desc, cmd, pal, tecla, ico in mas:
        lista.append(Accion(titulo, desc, cmd, pal, tecla, ico))
    for r in app._recientes()[:30]:
        ruta = r["ruta"]
        if os.path.exists(ruta):
            lista.append(Accion(os.path.basename(ruta), "Abrir · " + app._hace(r.get("t", time.time())).lower(),
                                lambda p=ruta: app.abrir(p), "archivo reciente", "", "pagina", archivo=True))
    return lista


def sugeridas_de(app, acciones):
    """Sin escribir nada: tus tareas más usadas y los últimos archivos."""
    import tareas
    por_titulo = {a.titulo: a for a in acciones}
    sug = [por_titulo[tareas.POR_CLAVE[c].nombre] for c in tareas.mas_usadas(app.cfg, 4)
           if tareas.POR_CLAVE[c].nombre in por_titulo]
    sug += [a for a in acciones if a.archivo][:3]
    if app.doc:
        sug.insert(0, por_titulo["Buscar en el documento"])
    return sug[:MAX_FILAS]

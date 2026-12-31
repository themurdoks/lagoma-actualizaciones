"""
Lector PDF La Goma 11 — la ventana del programa (pywebview + Edge WebView2).

Desde la 11.0 es el único modo: el modo clásico (ventanas Tk de la 9.x) se quitó. Todo el motor (PyMuPDF,
impresión, conversiones, fotos, credencial, OCR…) se usa desde aquí.
"""
import base64
import json
import os
import shutil
import subprocess
import sys
import threading
import time

T0 = time.time()
FASES = {}            # 10.7.1: momentos del arranque (diagnóstico, Ctrl+Mayús+D)


def _hilo_bajo():
    """Baja la prioridad del hilo actual (tareas de fondo: que no le quiten procesador a la ventana)."""
    if sys.platform.startswith("win"):
        try:
            import ctypes
            ctypes.windll.kernel32.SetThreadPriority(ctypes.windll.kernel32.GetCurrentThread(), -2)
        except Exception:
            pass
BASE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
PERFIL = os.path.join(os.path.expanduser("~"), ".lector_pdf_plus")
PERFIL_9 = os.path.join(os.path.expanduser("~"), ".lector_pdf_plus")


def _migrar_perfil():
    """La primera vez: copia tus ajustes de la 9.x (sin tocarlos)."""
    if os.path.isdir(PERFIL) or not os.path.isdir(PERFIL_9):
        os.makedirs(PERFIL, exist_ok=True)
        return
    try:
        shutil.copytree(PERFIL_9, PERFIL, ignore=shutil.ignore_patterns("cache", "*.log", "arranque*"))
    except Exception:
        os.makedirs(PERFIL, exist_ok=True)


# ====================================================================== páginas por HTTP (beta 9)
class ServidorPaginas:
    """Entrega las páginas como imágenes JPEG normales desde 127.0.0.1 (no como texto base64 por el puente):
    pesan un tercio menos, el navegador las guarda en su caché y varias se piden a la vez.
    Ruta: /<clave>/p/<doc>/<pagina>/<ancho>/<version>.jpg  — la clave secreta evita que otra página web las lea."""

    def __init__(self, api):
        import secrets
        self.api = api
        self.clave = secrets.token_hex(12)
        self.cache = {}                 # (doc, version, n, ancho) -> bytes   (LRU sencillo, hasta ~160 MB)
        self.orden = []
        self.bytes = 0
        self.tiempos = []               # últimos tiempos de dibujo (ms) para el panel de medición
        self.base = None

    def iniciar(self):
        import http.server
        srv = self

        class Manejador(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):
                pass

            def do_GET(self):
                partes = self.path.split("?")[0].strip("/").split("/")
                if len(partes) < 2 or partes[0] != srv.clave:
                    self.send_error(404)
                    return
                try:
                    if partes[1] == "p" and len(partes) == 6:
                        datos = srv.pagina(int(partes[2]), int(partes[3]), int(partes[4]),
                                           int(partes[5].split(".")[0]))
                    else:
                        datos = None
                except Exception:
                    datos = None
                if datos is None:
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Content-Length", str(len(datos)))
                self.send_header("Cache-Control", "private, max-age=86400, immutable")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Timing-Allow-Origin", "*")
                self.end_headers()
                try:
                    self.wfile.write(datos)
                except (BrokenPipeError, ConnectionResetError):
                    pass

        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Manejador)
        self.httpd.daemon_threads = True
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.httpd.server_address[1]}/{self.clave}"
        return self.base

    def pagina(self, i, n, ancho, version):
        import pymupdf
        clave = (i, version, n, ancho)
        if clave in self.cache:
            self.orden.remove(clave)
            self.orden.append(clave)
            return self.cache[clave]
        api = self.api
        t0 = time.perf_counter()
        with api._lock:
            d = api._docs.get(i)
            if d is None or d.version != version or not (0 <= n < len(d.doc)):
                return None
            p = d.doc[n]
            z = max(0.05, min(6.0, ancho / max(1, p.rect.width)))
            pix = p.get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False)
        datos = pix.tobytes("jpeg", jpg_quality=86 if ancho > 400 else 72)
        ms = (time.perf_counter() - t0) * 1000
        self.tiempos.append((n, ancho, round(ms, 1)))
        del self.tiempos[:-40]
        self.cache[clave] = datos
        self.orden.append(clave)
        self.bytes += len(datos)
        while self.bytes > 160_000_000 and self.orden:
            viejo = self.orden.pop(0)
            self.bytes -= len(self.cache.pop(viejo, b""))
        return datos

    def olvidar_todo(self):
        self.cache.clear()
        self.bytes = 0

    def olvidar(self, i):
        for k in [k for k in self.cache if k[0] == i]:
            self.orden.remove(k)
            self.bytes -= len(self.cache.pop(k))


# 11.0: lo que antes abría el modo clásico; PyMuPDF los abre igual que un PDF
OTROS_FORMATOS = (".xps", ".oxps", ".epub", ".cbz", ".fb2", ".mobi", ".svg", ".gif", ".jxr", ".pnm")


# ====================================================================== documentos abiertos
class FaltaClave(Exception):
    pass


class Documento:
    def __init__(self, ruta, clave=None, doc=None, nombre=None):
        import pymupdf
        self.ruta = ruta
        self.nombre = nombre or os.path.basename(ruta)
        self.modificado = False
        self.version = 0
        self.historial = []          # copias anteriores (para Ctrl+Z)
        self.cifrado, self.clave = False, None
        self.imagen = False
        if doc is not None:
            self.doc = doc
            return
        ext = os.path.splitext(ruta)[1].lower()
        if ext == ".pdf":
            self.doc = pymupdf.open(ruta)
        elif ext in (".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff", ".heic", ".heif"):
            from papeleria import abrir_imagen
            import io
            im = abrir_imagen(ruta)
            buf = io.BytesIO()
            im.save(buf, "PNG")
            img = pymupdf.open("png", buf.getvalue())
            self.doc = pymupdf.open("pdf", img.convert_to_pdf())
            self.imagen = True
        elif ext in OTROS_FORMATOS:                       # 11.0: XPS, EPUB, SVG, GIF… se pasan a PDF al abrir
            src = pymupdf.open(ruta)
            try:
                self.doc = pymupdf.open("pdf", src.convert_to_pdf())
            finally:
                src.close()
            self.imagen = True                           # como las fotos: al guardar se pide un PDF nuevo
        else:
            raise ValueError("Este tipo de archivo no se puede abrir.")
        if self.doc.needs_pass:
            if not clave:
                raise FaltaClave()
            if not self.doc.authenticate(clave):
                raise FaltaClave("mal")
            self.cifrado, self.clave = True, clave

    TOPE_HISTORIAL = 160 * 1024 * 1024        # b11.2: lo que pueden ocupar las copias para deshacer

    def guardar_estado(self):
        """Antes de cada cambio: una copia para poder deshacer. Hasta 20 pasos, pero sin pasar de ~160 MB
        en total (con un escaneado grande quedan menos pasos, siempre al menos 2)."""
        self.historial.append(self.doc.tobytes())
        del self.historial[:-20]
        total = sum(len(h) for h in self.historial)
        while len(self.historial) > 2 and total > self.TOPE_HISTORIAL:
            total -= len(self.historial.pop(0))
        self.ultimo_campo = None
        self.modificado = True
        self.version += 1
        self._trabajo = None
        self._bn_auto = None


def _pl(n, uno):
    return f"{n} {uno}" + ("" if n == 1 else "s")


def _jpeg(pix, calidad=82):
    try:
        datos = pix.tobytes("jpeg", jpg_quality=calidad)
        return "data:image/jpeg;base64," + base64.b64encode(datos).decode()
    except Exception:
        return "data:image/png;base64," + base64.b64encode(pix.tobytes("png")).decode()


# ====================================================================== lo que la página puede pedir
class Api:
    def __init__(self):
        self._docs = {}
        self._vent_imp = None
        self._devmodes = {}           # 10.6: lo elegido en «Propiedades de la impresora», por impresora
        self._sig = 1
        self._lock = threading.Lock()
        self._mini = {}
        self._ventana = None

    # ---------------- inicio
    def datos_inicio(self):
        import config
        import estadisticas
        import instalador
        import tareas
        import temporada
        cfg = config.cargar()
        h = time.localtime()
        saludo = ("Buenas noches" if h.tm_hour < 5 or h.tm_hour >= 19 else
                  "Buenos días" if h.tm_hour < 12 else "Buenas tardes")
        dias = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
        meses = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
                 "octubre", "noviembre", "diciembre"]
        clave = temporada.tema_de() if cfg.get("temporada", True) and not cfg.get("modo_discreto") else None
        tema = temporada.TEMAS.get(clave) if clave else None
        hoy = estadisticas.leer()
        semana, ayer = self._semana_impresa()
        acciones = []
        _claves = tareas.acciones_rapidas(cfg)
        _teclas = tareas.teclas_de(cfg, _claves)
        for c in _claves:
            t = tareas.POR_CLAVE.get(c)
            if t:
                acciones.append({"clave": c, "nombre": t.nombre, "desc": t.desc, "icono": t.icono,
                                 "color": t.color, "tecla": _teclas.get(c, "")})
        todas = [{"clave": t.clave, "nombre": t.nombre, "desc": t.desc, "icono": t.icono, "color": t.color,
                  "grupo": t.grupo} for t in tareas.TAREAS]
        tono = None
        if cfg.get("mica", True):
            try:
                import windows11
                tono = windows11.tono_de_fondo()
            except Exception:
                tono = None
        return {
            "saludo": saludo, "fecha": f"{dias[h.tm_wday].capitalize()} {h.tm_mday} de {meses[h.tm_mon - 1]}",
            "version": instalador.VERSION, "discreto": bool(cfg.get("modo_discreto")),
            "actualizado": bool(getattr(self, "_actualizado", False)),
            "rendimiento": cfg.get("web_rendimiento", "auto"), "aviso_lento": cfg.get("web_aviso_lento", True),
            "aviso_gpu": cfg.get("web_aviso_gpu", True),
            "residente": bool(cfg.get("web_residente", cfg.get("residente", False))),
            "temporada": ({"clave": clave, "saludo": tema["saludo"], "linea": tema["linea"],
                           "lluvia": tema["lluvia"], "colores": tema["colores"], "guirnalda": tema.get("guirnalda"),
                           "picado": tema.get("picado"), "acumula": bool(tema.get("acumula")),
                           "viento": bool(tema.get("viento"))} if tema else None),
            "semana": semana, "ayer": ayer,
            "hoy": {"color": int(hoy.get("hojas_color", 0)), "bn": int(hoy.get("hojas_bn", 0)),
                    "trabajos": int(hoy.get("trabajos", 0)), "convertidos": int(hoy.get("convertidos", 0))},
            "acciones": acciones, "tareas": todas, "recientes": [] if cfg.get("modo_discreto") else self._recientes(), "tono": tono,
            "tema": cfg.get("web_tema", "auto"), "animaciones": cfg.get("web_animaciones", True),
            "acento": cfg.get("web_acento", "morado"), "fondo_visor": cfg.get("web_fondo_visor", "crema"),
            "gpu_forzada": cfg.get("web_forzar_gpu", False),
            "zoom_inicial": cfg.get("zoom_inicial") if cfg.get("zoom_inicial") in ("ancho", "pagina") else "ancho",
            "miniaturas": cfg.get("mostrar_miniaturas", True) is not False,
            "hora_dia": int(cfg.get("tema_hora_dia", 7)) % 24, "hora_noche": int(cfg.get("tema_hora_noche", 19)) % 24,
            "cristal": cfg.get("web_cristal", True),
            # beta 11: accesibilidad y vista
            "letra": cfg.get("web_letra", "normal"), "contraste": bool(cfg.get("web_contraste")),
            "compacto": bool(cfg.get("web_compacto")), "novedades_visto": cfg.get("web_novedades", ""),
            "no_buscar_blancas": bool(cfg.get("no_buscar_blancas")), "buscar_act": cfg.get("web_buscar_actualizaciones", True),
        }

    def _recientes(self):
        try:
            with open(os.path.join(PERFIL, "recientes.json"), encoding="utf-8") as f:
                rec = json.load(f)
        except Exception:
            return []
        res = []
        for r in rec[:8]:
            ruta = r.get("ruta", "")
            res.append({"ruta": ruta, "nombre": os.path.basename(ruta), "existe": os.path.exists(ruta),
                        "t": r.get("t", 0)})
        return res

    def _anotar_reciente(self, ruta):
        import config
        if config.cargar().get("modo_discreto"):
            return
        archivo = os.path.join(PERFIL, "recientes.json")
        try:
            with open(archivo, encoding="utf-8") as f:
                rec = json.load(f)
        except Exception:
            rec = []
        rec = [r for r in rec if os.path.normcase(r.get("ruta", "")) != os.path.normcase(ruta)]
        rec.insert(0, {"ruta": ruta, "t": time.time()})
        try:
            with open(archivo, "w", encoding="utf-8") as f:
                json.dump(rec[:20], f, ensure_ascii=False, indent=1)
        except OSError:
            pass

    @staticmethod
    def _semana_impresa():
        """11.4: hojas de los últimos 7 días (para las barritas de «Hoy») y el total de ayer."""
        import datetime
        import estadisticas
        try:
            hoy = datetime.date.today()
            dias = [hoy - datetime.timedelta(days=k) for k in range(6, -1, -1)]
            filas = estadisticas.leer_historial(dias[0].isoformat(), None)
            tot = {}
            for f in filas:
                tot[f["fecha"]] = tot.get(f["fecha"], 0) + f["hojas_color"] + f["hojas_bn"]
            nombres = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]
            semana = [["hoy" if d == hoy else nombres[d.weekday()], tot.get(d.isoformat(), 0)] for d in dias]
            return semana, tot.get(dias[-2].isoformat(), 0)
        except Exception:
            return [], 0

    def hoja_impresion_grande(self, i, k, ancho=640):
        """11.4: una hoja del trabajo ya armado («así va a salir»), grande para la vista previa."""
        import pymupdf
        import pdf_impresion as imp
        with self._lock:
            d = self._docs.get(int(i))
            t = getattr(d, "_trabajo", None) if d is not None else None
            if not t:
                return None
            op, trabajo = t
            k = int(k)
            if not 0 <= k < len(trabajo):
                return None
            try:
                pg = trabajo[k]
                z = max(200, min(1200, int(ancho))) / max(1, pg.rect.width)
                gris = imp.hoja_gris(op, k) or imp.solo_bn(op.impresora or "")
                pix = pg.get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False,
                                    colorspace=pymupdf.csGRAY if gris else pymupdf.csRGB)
                return _jpeg(pix, 82)
            except Exception:
                return None

    def miniatura_archivo(self, ruta):
        """Primera hoja de un reciente, chiquita (para la tarjeta). 10.1: se guarda en disco (la misma carpeta
        «miniaturas» que borra «Borrar rastros»), así al abrir otra vez no se vuelven a dibujar los PDF."""
        if ruta in self._mini:
            return self._mini[ruta]
        import hashlib
        try:
            import config
            if config.cargar().get("modo_discreto"):
                return self._miniatura_dibujar(ruta)
            st = os.stat(ruta)
            clave = hashlib.sha1(f"{ruta}|{st.st_mtime_ns}|{st.st_size}".encode("utf-8")).hexdigest()[:20]
            disco = os.path.join(PERFIL, "miniaturas", f"w{clave}.jpg")
            if os.path.exists(disco):
                with open(disco, "rb") as f:
                    url = "data:image/jpeg;base64," + base64.b64encode(f.read()).decode()
                self._mini[ruta] = url
                return url
        except OSError:
            return None
        url = self._miniatura_dibujar(ruta)
        if url:
            try:
                os.makedirs(os.path.dirname(disco), exist_ok=True)
                with open(disco, "wb") as f:
                    f.write(base64.b64decode(url.split(",", 1)[1]))
            except Exception:
                pass
        return url

    def _miniatura_dibujar(self, ruta):
        try:
            import pymupdf
            if not os.path.exists(ruta):
                return None
            if ruta.lower().endswith((".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff", ".gif", ".heic", ".heif")):
                from PIL import Image, ImageOps
                import io
                try:
                    import pillow_heif
                    pillow_heif.register_heif_opener()
                except Exception:
                    pass
                with Image.open(ruta) as im:
                    im = ImageOps.exif_transpose(im).convert("RGB")
                    im.thumbnail((360, 360))
                    b = io.BytesIO()
                    im.save(b, "JPEG", quality=72)
                url = "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()
                self._mini[ruta] = url
                return url
            if not ruta.lower().endswith(".pdf"):
                return None
            with pymupdf.open(ruta) as d:
                if d.needs_pass:
                    return None
                p = d[0]
                z = 180 / max(1, p.rect.width)
                url = _jpeg(p.get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False), 70)
            self._mini[ruta] = url
            return url
        except Exception:
            return None

    # ---------------- documentos
    def abrir_dialogo(self):
        import webview
        tipos = ("PDF Word y fotos (*.pdf;*.docx;*.doc;*.rtf;*.odt;*.txt;*.jpg;*.jpeg;*.png;*.heic;*.webp;*.bmp)", "Todos (*.*)")
        res = self._ventana.create_file_dialog(getattr(getattr(webview, "FileDialog", None), "OPEN", None) or webview.OPEN_DIALOG, allow_multiple=True, file_types=tipos)
        if not res:
            return []
        return [self.abrir(r) for r in res]

    def abrir(self, ruta, clave=None):
        ruta = os.path.abspath(ruta)
        ext = os.path.splitext(ruta)[1].lower()
        if ext in (".docx", ".doc", ".rtf", ".odt", ".docm", ".dotx", ".txt"):
            return self._abrir_word(ruta)                # b12: el Word se convierte y se abre directo
        if ext not in (".pdf", ".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff", ".heic", ".heif") + OTROS_FORMATOS:
            return {"error": "Este tipo de archivo no se puede abrir (PDF, Word, fotos, XPS, EPUB…)",
                    "nombre": os.path.basename(ruta)}
        with self._lock:
            for i, d in self._docs.items():
                if d.ruta and os.path.normcase(d.ruta) == os.path.normcase(ruta):
                    return self._info(i)
            try:
                d = Documento(ruta, clave)
            except FaltaClave as ex:
                return {"clave": True, "mal": str(ex) == "mal", "ruta": ruta, "nombre": os.path.basename(ruta)}
            except Exception as ex:
                msg = str(ex)
                if not os.path.exists(ruta):
                    msg = "Ya no está en esa carpeta (lo movieron o lo borraron)."
                elif os.path.getsize(ruta) == 0:
                    msg = "El archivo está vacío (0 bytes): seguramente no se terminó de descargar."
                elif "open file" in msg or "format" in msg.lower() or "broken" in msg.lower() or "syntax" in msg.lower():
                    msg = "Está dañado o no es un PDF de verdad."
                return {"error": msg, "nombre": os.path.basename(ruta)}
            i = self._sig
            self._sig += 1
            self._docs[i] = d
        self._anotar_reciente(ruta)
        try:
            import estadisticas
            impresos = estadisticas.impresos_hoy()
        except Exception:
            impresos = {}
        info = self._info(i)
        info["impreso"] = impresos.get(d.nombre)
        return info

    def _abrir_word(self, ruta):
        """Convierte el Word (o .txt) a PDF en memoria y lo abre en el visor como «nombre.pdf», sin guardar:
        Ctrl+S pregunta dónde dejar el PDF."""
        import convertir as CV
        nombre = os.path.basename(ruta)
        with self._lock:
            for i, d in self._docs.items():
                if getattr(d, "origen", None) and os.path.normcase(d.origen) == os.path.normcase(ruta):
                    return self._info(i)
        try:
            doc, avisos = CV.convertir_lista([ruta])
            if not len(doc):
                raise RuntimeError(avisos[0] if avisos else "no se pudo convertir")
        except Exception as ex:
            return {"error": f"No se pudo convertir a PDF: {ex}", "nombre": nombre}
        d = Documento(None, doc=doc, nombre=os.path.splitext(nombre)[0] + ".pdf")
        d.origen = ruta
        d.modificado = True
        with self._lock:
            i = self._sig
            self._sig += 1
            self._docs[i] = d
        self._anotar_reciente(ruta)
        info = self._info(i)
        info["de_word"] = nombre
        return info

    def _info(self, i):
        d = self._docs[i]
        return {"id": i, "nombre": d.nombre, "ruta": d.ruta, "paginas": len(d.doc),
                "tamanos": [[p.rect.width, p.rect.height] for p in d.doc], "modificado": d.modificado,
                "version": d.version, "cifrado": d.cifrado, "deshacer": len(d.historial),
                "formulario": self._hay_formulario(d)}

    @staticmethod
    def _hay_formulario(d):
        try:
            return bool(d.doc.is_form_pdf)
        except Exception:
            return False

    # ---------------- editar en el visor (beta 3)
    def _editar(self, i, accion):
        with self._lock:
            d = self._docs.get(int(i))
            if d is None:
                return {"error": "El documento ya se cerró."}
            antes = (d.modificado, getattr(d, "_trabajo", None), getattr(d, "_bn_auto", None))
            d.guardar_estado()
            try:
                accion(d)
            except Exception as ex:
                roto = d.doc
                d.doc = self._de_bytes(d.historial.pop())
                if d.clave and d.doc.needs_pass:
                    d.doc.authenticate(d.clave)
                try:
                    roto.close()
                except Exception:
                    pass
                d.version += 1
                d.modificado, d._trabajo, d._bn_auto = antes     # no cambió nada: no pide guardar
                return {"error": str(ex)}
            return self._info(int(i))

    @staticmethod
    def _de_bytes(datos):
        import pymupdf
        return pymupdf.open("pdf", datos)

    def girar(self, i, n, grados=90):
        import pdf_core as core
        return self._editar(i, lambda d: core.rotar(d.doc, int(n), int(grados)))

    def borrar(self, i, n):
        import pdf_core as core
        return self._editar(i, lambda d: core.eliminar(d.doc, int(n)))

    def mover(self, i, origen, destino):
        import pdf_core as core
        return self._editar(i, lambda d: core.mover(d.doc, int(origen), int(destino)))

    def deshacer(self, i):
        with self._lock:
            d = self._docs.get(int(i))
            if d is None or not d.historial:
                return {"error": "No hay nada que deshacer."}
            viejo = d.doc
            d.doc = self._de_bytes(d.historial.pop())
            if d.clave and d.doc.needs_pass:
                d.doc.authenticate(d.clave)
            viejo.close()
            d.version += 1
            d.modificado = bool(d.historial) or d.ruta is None
            d._trabajo = None
            return self._info(int(i))

    def _dialogo_guardar(self, nombre, carpeta=None, tipo="PDF (*.pdf)"):
        import webview
        clase = getattr(getattr(webview, "FileDialog", None), "SAVE", None) or webview.SAVE_DIALOG
        res = self._ventana.create_file_dialog(clase, directory=carpeta or "", save_filename=nombre,
                                               file_types=(tipo,))
        if not res:
            return None
        ruta = res if isinstance(res, str) else res[0]
        ext = "." + tipo.split("*.")[-1].rstrip(")")
        if not ruta.lower().endswith(ext):
            ruta += ext
        return ruta

    def _carpeta_de(self, d):
        return os.path.dirname(d.ruta) if d.ruta else os.path.join(os.path.expanduser("~"), "Documents")

    def guardar(self, i, como=False):
        import pymupdf
        d = self._docs.get(int(i))
        if d is None:
            return {"error": "El documento ya se cerró."}
        ruta = d.ruta
        if como or not ruta or d.imagen:
            base = os.path.splitext(d.nombre)[0] + ".pdf"
            ruta = self._dialogo_guardar(base, self._carpeta_de(d))
            if not ruta:
                return {"cancelado": True}
        with self._lock:
            extra = {}
            if d.cifrado and d.clave:
                extra = dict(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw=d.clave, owner_pw=d.clave)
            tmp = ruta + ".guardando"
            try:
                d.doc.save(tmp, garbage=3, deflate=True, **extra)
                os.replace(tmp, ruta)          # el original se cambia de golpe: si algo falla, no se pierde
            except Exception as ex:
                try:
                    os.remove(tmp)
                except OSError:
                    pass
                return {"error": f"No se pudo guardar: {ex}"}
            d.ruta, d.nombre, d.imagen, d.modificado = ruta, os.path.basename(ruta), False, False
            d.historial.clear()
        self._anotar_reciente(ruta)
        return self._info(int(i))

    def hay_cambios(self):
        return [d.nombre for d in self._docs.values() if d.modificado]

    # ---------------- herramientas (beta 3)
    def separar(self, i, paginas, cada=False):
        import pdf_core as core
        d = self._docs.get(int(i))
        if d is None:
            return {"error": "El documento ya se cerró."}
        paginas = [int(p) for p in paginas if 0 <= int(p) < len(d.doc)]
        if not paginas:
            return {"error": "Elige al menos una página."}
        base = os.path.splitext(d.nombre)[0]
        if cada:
            import webview
            clase = getattr(getattr(webview, "FileDialog", None), "FOLDER", None) or webview.FOLDER_DIALOG
            res = self._ventana.create_file_dialog(clase, directory=self._carpeta_de(d))
            if not res:
                return {"cancelado": True}
            carpeta = res if isinstance(res, str) else res[0]
            with self._lock:
                for p in paginas:
                    core.extraer_paginas(d.doc, [p], os.path.join(carpeta, f"{base}_pag{p + 1}.pdf"))
            return {"ok": True, "texto": _pl(len(paginas), "archivo") + f" en {os.path.basename(carpeta)}",
                    "carpeta": carpeta}
        ruta = self._dialogo_guardar(f"{base}_extracto.pdf", self._carpeta_de(d))
        if not ruta:
            return {"cancelado": True}
        with self._lock:
            core.extraer_paginas(d.doc, paginas, ruta)
        return {"ok": True, "ruta": ruta, "texto": _pl(len(paginas), "página") + f" en {os.path.basename(ruta)}"}

    def rangos(self, texto, total):
        import pdf_core as core
        try:
            return {"paginas": core.parsear_rangos(texto, int(total))}
        except ValueError as ex:
            return {"error": str(ex)}

    def tamano_actual(self, i):
        import pdf_core as core
        import pdf_impresion as imp
        d = self._docs.get(int(i))
        if d is None:
            return {"error": "El documento ya se cerró."}
        with self._lock:
            texto = core.resumen_tamanos(d.doc)
        return {"texto": texto, "papeles": [p for p in imp.PAPELES if imp.PAPELES[p][0]]}

    def aplicar_tamano(self, i, papel, margen=0, cuales="todas", rango=""):
        import pdf_core as core
        import pdf_impresion as imp
        if papel not in imp.PAPELES or not imp.PAPELES[papel][0]:
            return {"error": "Elige un tamaño."}
        (w, h), _ = imp.PAPELES[papel]
        d = self._docs.get(int(i))
        if d is None:
            return {"error": "El documento ya se cerró."}
        paginas = None
        if cuales == "rango":
            try:
                paginas = core.parsear_rangos(rango, len(d.doc))
            except ValueError as ex:
                return {"error": str(ex)}
        elif cuales == "distintas":
            paginas = [p.number for p in d.doc if not (abs(min(p.rect.width, p.rect.height) - w) < 3
                                                        and abs(max(p.rect.width, p.rect.height) - h) < 3)]
            if not paginas:
                return {"error": "Todas las páginas ya tienen ese tamaño."}
        n = len(paginas) if paginas is not None else len(d.doc)

        def hacer(doc):
            nuevo = core.cambiar_tamano(doc.doc, w, h, max(0, int(margen or 0)), paginas)
            doc.doc.close()
            doc.doc = nuevo
        info = self._editar(i, hacer)
        info["texto"] = _pl(n, "página") + f" ahora en {papel.split(' (')[0]}"
        return info

    def peso(self, i):
        import papeleria as P
        d = self._docs.get(int(i))
        if d is None:
            return {"error": "El documento ya se cerró."}
        tam = os.path.getsize(d.ruta) if d.ruta and not d.modificado and os.path.exists(d.ruta) else len(d.doc.tobytes())
        return {"bytes": tam, "texto": P.tam_legible(tam),
                "niveles": {k: v["desc"] for k, v in P.NIVELES.items()}}

    def comprimir(self, i, nivel="recomendada", gris=False):
        import pymupdf
        import papeleria as P
        d = self._docs.get(int(i))
        if d is None:
            return {"error": "El documento ya se cerró."}
        base = os.path.splitext(d.nombre)[0]
        ruta = self._dialogo_guardar(f"{base}_ligero.pdf", self._carpeta_de(d))
        if not ruta:
            return {"cancelado": True}
        if d.ruta and os.path.normcase(os.path.abspath(ruta)) == os.path.normcase(os.path.abspath(d.ruta)):
            return {"error": "Guárdalo con otro nombre para conservar el original."}
        antes = self.peso(i)["bytes"]
        with self._lock:
            datos = d.doc.tobytes()
        try:
            with pymupdf.open("pdf", datos) as c:
                nuevo = P.comprimir(c, ruta, nivel if nivel in P.NIVELES else "recomendada", bool(gris))
        except Exception as ex:
            return {"error": f"No se pudo: {ex}"}
        return {"ok": True, "ruta": ruta, "nombre": os.path.basename(ruta), "antes": antes, "despues": nuevo,
                "antes_txt": P.tam_legible(antes), "despues_txt": P.tam_legible(nuevo)}

    def proteger(self, i, clave):
        import pdf_core as core
        d = self._docs.get(int(i))
        if d is None:
            return {"error": "El documento ya se cerró."}
        if len(clave or "") < 4:
            return {"error": "Usa una contraseña de al menos 4 caracteres."}
        base = os.path.splitext(d.nombre)[0]
        ruta = self._dialogo_guardar(f"{base}_protegido.pdf", self._carpeta_de(d))
        if not ruta:
            return {"cancelado": True}
        with self._lock:
            core.guardar_con_contrasena(d.doc, ruta, clave)
        return {"ok": True, "ruta": ruta, "texto": f"Copia protegida: {os.path.basename(ruta)}"}

    def quitar_clave(self, i):
        import pdf_core as core
        d = self._docs.get(int(i))
        if d is None:
            return {"error": "El documento ya se cerró."}
        if not d.cifrado:
            return {"error": "Este PDF no pide contraseña para abrirse."}
        base = os.path.splitext(d.nombre)[0]
        ruta = self._dialogo_guardar(f"{base}_sin_contraseña.pdf", self._carpeta_de(d))
        if not ruta:
            return {"cancelado": True}
        with self._lock:
            core.guardar_sin_contrasena(d.doc, ruta)
        return {"ok": True, "ruta": ruta, "texto": f"Copia sin contraseña: {os.path.basename(ruta)}"}

    def motor_word(self):
        try:
            import pdf_a_word as PW
            m = PW.motor()
            return {"word": m[0] == "word", "texto": m[1]}
        except Exception as ex:
            return {"word": False, "texto": f"conversión propia ({ex})"}

    def a_word(self, i, ocr=True, basico=False):
        import pymupdf
        import pdf_a_word as PW
        d = self._docs.get(int(i))
        if d is None:
            return {"error": "El documento ya se cerró."}
        base = os.path.splitext(d.nombre)[0]
        ruta = self._dialogo_guardar(base + ".docx", self._carpeta_de(d), "Word (*.docx)")
        if not ruta:
            return {"cancelado": True}
        with self._lock:
            datos = d.doc.tobytes()
        ruta_pdf = d.ruta if (d.ruta and not d.modificado and not d.cifrado and not d.imagen) else None

        def avance(k, t):
            self._js(f"Herr.progreso({k + 1},{t})")
        try:
            with pymupdf.open("pdf", datos) as c:
                PW.pdf_a_docx(c, ruta, ruta_pdf=ruta_pdf, usar_ocr=bool(ocr), progreso=avance,
                              forzar_basico=bool(basico))
        except Exception as ex:
            return {"error": f"No se pudo crear el Word: {ex}"}
        try:
            import estadisticas
            estadisticas.sumar(convertidos=1)
        except Exception:
            pass
        return {"ok": True, "ruta": ruta, "nombre": os.path.basename(ruta)}

    def elegir_pdfs(self):
        import webview
        clase = getattr(getattr(webview, "FileDialog", None), "OPEN", None) or webview.OPEN_DIALOG
        res = self._ventana.create_file_dialog(clase, allow_multiple=True, file_types=("PDF (*.pdf)",))
        return [self.info_archivo(r) for r in (res or [])]

    def info_archivo(self, ruta):
        import pymupdf
        try:
            with pymupdf.open(ruta) as d:
                if d.needs_pass:
                    return {"ruta": ruta, "nombre": os.path.basename(ruta), "error": "tiene contraseña"}
                n = len(d)
        except Exception as ex:
            return {"ruta": ruta, "nombre": os.path.basename(ruta), "error": str(ex)}
        return {"ruta": ruta, "nombre": os.path.basename(ruta), "paginas": n, "mini": self.miniatura_archivo(ruta)}

    def juntar(self, rutas):
        import pymupdf
        import pdf_core as core
        rutas = [r for r in rutas if os.path.isfile(r)]
        if len(rutas) < 2:
            return {"error": "Elige al menos dos PDF."}
        nuevo = pymupdf.open()
        try:
            core.unir(nuevo, rutas)
        except Exception as ex:
            return {"error": f"No se pudo juntar: {ex}"}
        with self._lock:
            d = Documento(None, doc=nuevo, nombre="Combinado.pdf")
            d.modificado = True
            i = self._sig
            self._sig += 1
            self._docs[i] = d
        return self._info(i)

    def abrir_archivo(self, ruta):
        try:
            os.startfile(ruta)                       # noqa (solo Windows)
            return True
        except Exception:
            return False

    def mostrar_en_carpeta(self, ruta):
        try:
            subprocess.Popen(["explorer", "/select,", os.path.normpath(ruta)])
            return True
        except Exception:
            return False

    def pagina(self, i, n, ancho):
        """La hoja n del documento i a «ancho» píxeles (JPEG en base64)."""
        import pymupdf
        with self._lock:
            d = self._docs.get(int(i))
            if d is None or not (0 <= int(n) < len(d.doc)):
                return None
            p = d.doc[int(n)]
            z = max(0.1, min(6.0, float(ancho) / max(1, p.rect.width)))
            pix = p.get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False)
        return _jpeg(pix, 85 if ancho > 400 else 70)

    def url_paginas(self):
        return self._paginas.base if getattr(self, "_paginas", None) else None

    def medicion(self):
        """Para el panel Ctrl+Mayús+D."""
        srv = getattr(self, "_paginas", None)
        m = memoria_mb()
        return {"memoria": m, "tiempos": list(srv.tiempos) if srv else [],
                "cache_mb": round(srv.bytes / 1e6, 1) if srv else 0, "cache_n": len(srv.cache) if srv else 0,
                "docs": len(self._docs), "abrir": round(getattr(self, "_t_abrir", 0) or 0, 2),
                "anterior": velocidad_9x()}

    def energia(self):
        """¿Con batería?, ¿ahorro de energía? y ¿Windows con «efectos de transparencia» apagados?"""
        res = {"bateria": False, "ahorro": False, "sin_transparencia": False}
        if not sys.platform.startswith("win"):
            return res
        try:
            import ctypes

            class SPS(ctypes.Structure):
                _fields_ = [("ACLineStatus", ctypes.c_ubyte), ("BatteryFlag", ctypes.c_ubyte),
                            ("BatteryLifePercent", ctypes.c_ubyte), ("SystemStatusFlag", ctypes.c_ubyte),
                            ("BatteryLifeTime", ctypes.c_ulong), ("BatteryFullLifeTime", ctypes.c_ulong)]
            st = SPS()
            if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(st)):
                res["bateria"] = st.ACLineStatus == 0 and st.BatteryFlag != 128
                res["ahorro"] = st.SystemStatusFlag == 1
        except Exception:
            pass
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
                res["sin_transparencia"] = winreg.QueryValueEx(k, "EnableTransparency")[0] == 0
        except Exception:
            pass
        return res

    # ---------------- anotar (beta 10)
    @staticmethod
    def _rect_pdf(pg, rect):
        """[x0,y0,x1,y1] en proporción de la página como se ve → rectángulo en coordenadas del PDF."""
        import pymupdf
        w, h = pg.rect.width, pg.rect.height
        r = pymupdf.Rect(rect[0] * w, rect[1] * h, rect[2] * w, rect[3] * h) * pg.derotation_matrix
        r.normalize()
        return r

    def anotar(self, i, n, tipo, rect, texto="", color="amarillo", tam=12):
        import pdf_core as core
        colores = {"amarillo": (1, .92, .23), "verde": (.55, .93, .45), "rosa": (1, .6, .78), "azul": (.55, .8, 1)}

        def hacer(d):
            pg = d.doc[int(n)]
            r = self._rect_pdf(pg, rect)
            if tipo == "resaltar":
                core.anotar_resaltado(d.doc, int(n), r, colores.get(color, colores["amarillo"]))
            elif tipo == "subrayar":
                core.anotar_subrayado(d.doc, int(n), r)
            elif tipo == "nota":
                if not str(texto).strip():
                    raise ValueError("Escribe la nota.")
                core.anotar_nota(d.doc, int(n), r.tl, str(texto))
            elif tipo == "texto":
                if not str(texto).strip():
                    raise ValueError("Escribe el texto.")
                core.anotar_texto_libre(d.doc, int(n), r, str(texto), int(tam))
            else:
                raise ValueError("?")
        return self._editar(i, hacer)

    def borrar_anotacion(self, i, n, x, y):
        """Quita la anotación (resaltado, nota, texto…) que está en ese punto de la hoja."""
        import pymupdf

        def hacer(d):
            pg = d.doc[int(n)]
            p = pymupdf.Point(x * pg.rect.width, y * pg.rect.height) * pg.derotation_matrix
            for a in list(pg.annots() or []):
                if a.rect + (-4, -4, 4, 4) and (a.rect + (-4, -4, 4, 4)).contains(p):
                    pg.delete_annot(a)
                    return
            raise ValueError("Ahí no hay nada que borrar.")
        return self._editar(i, hacer)

    def notas(self, i):
        """Las notas de todo el documento (para verlas como globito al pasar el mouse)."""
        res = []
        with self._lock:
            d = self._docs.get(int(i))
            if d is None:
                return res
            for pg in d.doc:
                w, h, m = pg.rect.width, pg.rect.height, pg.rotation_matrix
                for a in pg.annots() or []:
                    if a.type[0] == 0:          # nota (Text)
                        r = a.rect * m
                        r.normalize()
                        res.append({"n": pg.number, "x": r.x0 / w, "y": r.y0 / h, "texto": a.info.get("content", "")})
        return res

    # ---------------- OCR (beta 10)
    def ocr_estado(self, i):
        import pdf_core as core
        with self._lock:
            d = self._docs.get(int(i))
            if d is None:
                return {"error": "El documento ya se cerró."}
            sin = [pg.number for pg in d.doc if not core.pagina_tiene_texto(pg)]
            total = len(d.doc)
        return {"sin_texto": len(sin), "total": total, "listo": bool(core.carpeta_tessdata())}

    def ocr(self, i, todas=False):
        """Le agrega a las páginas escaneadas el texto reconocido como capa invisible (se puede buscar,
        seleccionar y copiar). Se aplica al documento abierto (Ctrl+Z lo quita) y se guarda con Ctrl+S."""
        self._ajustes_modulos()
        import pymupdf
        import pdf_core as core
        try:
            td, lang = core._exigir()
        except Exception as ex:
            return {"error": str(ex)}
        with self._lock:
            d = self._docs.get(int(i))
            if d is None:
                return {"error": "El documento ya se cerró."}
            datos = d.doc.tobytes()
            version = d.version
            paginas = [pg.number for pg in d.doc if todas or not core.pagina_tiene_texto(pg)]
            total = len(d.doc)
        if not paginas:
            return {"error": "Todas las páginas ya tienen texto: ya se puede buscar y copiar."}
        dpi = int(core.AJUSTES_OCR.get("dpi", 300))
        try:
            rec = core._reconocer(datos, paginas, td, lang, dpi, lambda k, t: self._js(f"Herr.progreso({k},{t})"), total)
        except Exception as ex:
            return {"error": f"No se pudo leer: {ex}"}
        nuevo = pymupdf.open("pdf", datos)
        for num in paginas:
            core._capa_invisible(nuevo[num], rec.get(num, []))
        with self._lock:
            if d.version != version:
                nuevo.close()
                return {"error": "El documento cambió mientras se leía; vuelve a intentarlo."}
            d.guardar_estado()
            viejo, d.doc = d.doc, nuevo
            viejo.close()
            info = self._info(int(i))
        info["leidas"] = len(paginas)
        return info

    def texto_pagina(self, i, n):
        """El texto de una página (si es escaneada, la lee con OCR en ese momento)."""
        self._ajustes_modulos()
        import pdf_core as core
        with self._lock:
            d = self._docs.get(int(i))
            if d is None:
                return {"error": "El documento ya se cerró."}
            pg = d.doc[int(n)]
            if core.pagina_tiene_texto(pg):
                return {"texto": pg.get_text("text").strip(), "ocr": False}
            datos = d.doc.tobytes()
        try:
            import pymupdf
            with pymupdf.open("pdf", datos) as c:
                return {"texto": core.ocr_texto_pagina(c, int(n)).strip(), "ocr": True}
        except Exception as ex:
            return {"error": f"No se pudo leer la página: {ex}"}

    def copiar(self, texto):
        """Al portapapeles de Windows (por si el de la página no está permitido)."""
        try:
            import win32clipboard
            win32clipboard.OpenClipboard()
            try:
                win32clipboard.EmptyClipboard()
                win32clipboard.SetClipboardText(str(texto), win32clipboard.CF_UNICODETEXT)
            finally:
                win32clipboard.CloseClipboard()
            return True
        except Exception:
            return False

    # ---------------- formularios (beta 10)
    def campos(self, i):
        import formularios as FO
        res = []
        with self._lock:
            d = self._docs.get(int(i))
            if d is None or not FO.contar(d.doc):
                return res
            for pg in d.doc:
                w, h, m = pg.rect.width, pg.rect.height, pg.rotation_matrix
                for c in FO.campos_de_pagina(d.doc, pg.number):
                    r = c.rect * m
                    r.normalize()
                    tipo = {FO.TEXTO: "texto", FO.CASILLA: "casilla", FO.OPCION: "opcion"}.get(c.tipo, "lista")
                    valor = c.valor
                    if tipo in ("casilla", "opcion"):
                        valor = c.lleno()
                    res.append({"n": pg.number, "xref": c.xref, "tipo": tipo, "nombre": c.nombre,
                                "valor": "" if valor is None else valor, "opciones": c.opciones,
                                "multi": c.multilinea, "tope": c.tope,
                                "r": [r.x0 / w, r.y0 / h, r.x1 / w, r.y1 / h]})
        return res

    def poner_campo(self, i, n, xref, valor):
        import formularios as FO
        with self._lock:                      # b11.2: el mismo campo otra vez → sin otra copia completa del PDF
            d = self._docs.get(int(i))
            if d is not None and getattr(d, "ultimo_campo", None) == (int(n), int(xref)) and d.historial:
                for w in d.doc[int(n)].widgets():
                    if w.xref == int(xref):
                        v = valor
                        if w.field_type in (FO.CASILLA, FO.OPCION):
                            v = (w.on_state() or True) if valor else "Off"
                        try:
                            self._valor_campo(d.doc, w, v)
                        except Exception as ex:
                            return {"error": str(ex)}
                        d.version += 1
                        d.modificado = True
                        d._trabajo = None
                        return self._info(int(i))

        def hacer(d):
            pg = d.doc[int(n)]
            for w in pg.widgets():
                if w.xref == int(xref):
                    v = valor
                    if w.field_type in (FO.CASILLA, FO.OPCION):
                        v = (w.on_state() or True) if valor else "Off"
                    self._valor_campo(d.doc, w, v)
                    d.ultimo_campo = (int(n), int(xref))
                    return
            raise ValueError("No encontré ese campo.")
        return self._editar(i, hacer)

    def formulario(self, i, accion):
        import formularios as FO

        def hacer(d):
            if accion == "aplanar":
                d.doc.bake(annots=False, widgets=True)
                return
            for pg in d.doc:
                for w in pg.widgets():
                    if w.field_type in FO.EDITABLES and not ((w.field_flags or 0) & FO.SOLO_LECTURA):
                        self._valor_campo(d.doc, w, "Off" if w.field_type in (FO.CASILLA, FO.OPCION) else "")
        return self._editar(i, hacer)

    @staticmethod
    def _valor_campo(doc, w, v):
        """PyMuPDF no acepta un texto vacío (lo ignora): se pone un espacio para redibujar y luego se vacía el valor."""
        if v == "" or v is None:
            w.field_value = " "
            w.update()
            doc.xref_set_key(w.xref, "V", "()")
        else:
            w.field_value = v
            w.update()

    # ---------------- cuadrícula de páginas (beta 10)
    def reordenar(self, i, orden):
        def hacer(d):
            orden_ = [int(k) for k in orden]
            if sorted(orden_) != list(range(len(d.doc))):
                raise ValueError("Orden no válido.")
            d.doc.select(orden_)
        return self._editar(i, hacer)

    def paginas_accion(self, i, accion, paginas, grados=90):
        def hacer(d):
            ps = sorted({int(k) for k in paginas if 0 <= int(k) < len(d.doc)})
            if not ps:
                raise ValueError("Elige páginas.")
            if accion == "girar":
                for k in ps:
                    d.doc[k].set_rotation((d.doc[k].rotation + int(grados)) % 360)
            elif accion == "borrar":
                if len(ps) >= len(d.doc):
                    raise ValueError("El PDF debe conservar al menos una página.")
                d.doc.delete_pages(ps)
            elif accion == "duplicar":
                for k in reversed(ps):
                    d.doc.fullcopy_page(k, k + 1)
            else:
                raise ValueError("?")
        return self._editar(i, hacer)

    # ---------------- beta 12: lo que tenía la 9.x y faltaba
    def blancas(self, i):
        """Hojas en blanco (en una copia, sin detener lo demás)."""
        import pymupdf
        import limpieza
        with self._lock:
            d = self._docs.get(int(i))
            if d is None or len(d.doc) > 400:
                return []
            datos, version = d.doc.tobytes(), d.version
        try:
            with pymupdf.open("pdf", datos) as c:
                vacias = limpieza.hojas_en_blanco(c)
        except Exception:
            return []
        with self._lock:
            if d.version != version:
                return []
        return list(vacias)

    def caja_util(self, i, n):
        """Lo útil de la página (sin margen blanco), en proporción de la página como se ve."""
        import limpieza
        with self._lock:
            d = self._docs.get(int(i))
            if d is None:
                return None
            pg = d.doc[int(n)]
            caja = limpieza.caja_util(pg)
            r = pg.rect
            if caja.width > r.width * .96 and caja.height > r.height * .96:
                caja = r + (r.width * .04, r.height * .04, -r.width * .04, -r.height * .04)
            v = caja * pg.rotation_matrix
            v.normalize()
            w, h = r.width, r.height
            if pg.rotation % 180:
                w, h = h, w
            return [v.x0 / w, v.y0 / h, v.x1 / w, v.y1 / h]

    def recortar(self, i, n, rect, todas=False):
        import limpieza

        def hacer(d):
            cuantas = 0
            for k in (range(len(d.doc)) if todas else [int(n)]):
                pg = d.doc[k]
                if k == int(n) and rect:
                    caja = self._rect_pdf(pg, rect)
                else:
                    caja = limpieza.caja_util(pg)
                    if caja.width >= pg.rect.width * .97 and caja.height >= pg.rect.height * .97:
                        continue
                limpieza.recortar(pg, caja)
                cuantas += 1
            if not cuantas:
                raise ValueError("No había margen blanco que quitar.")
            d.recortadas = cuantas
        r = self._editar(i, hacer)
        if not r.get("error"):
            r["recortadas"] = getattr(self._docs[int(i)], "recortadas", 1)
        return r

    def exportar(self, i, tipo, n=0):
        """Tablas a Excel, todo el texto a .txt o la página como imagen PNG."""
        import webview
        import pdf_core as core
        with self._lock:
            d = self._docs.get(int(i))
            if d is None:
                return {"error": "El documento ya se cerró."}
            base = os.path.splitext(d.nombre)[0]
        ext, filtro, nombre = {"excel": (".xlsx", "Excel (*.xlsx)", f"{base}_tablas.xlsx"),
                               "texto": (".txt", "Texto (*.txt)", f"{base}.txt"),
                               "png": (".png", "Imagen PNG (*.png)", f"{base}_pag{int(n) + 1}.png")}[tipo]
        tipo_d = getattr(getattr(webview, "FileDialog", None), "SAVE", None) or webview.SAVE_DIALOG
        res = self._ventana.create_file_dialog(tipo_d, save_filename=nombre, file_types=(filtro,))
        if not res:
            return {"cancelado": True}
        ruta = res if isinstance(res, str) else res[0]
        if not ruta.lower().endswith(ext):
            ruta += ext
        try:
            with self._lock:
                if tipo == "excel":
                    cuantas = core.extraer_tablas(d.doc, ruta)
                    if not cuantas:
                        return {"error": "No encontré tablas en este PDF (si es escaneado, primero usa «Leer texto»)."}
                    texto = _pl(cuantas, "tabla") + " a Excel"
                elif tipo == "texto":
                    core.extraer_texto(d.doc, ruta)
                    texto = "Texto guardado"
                else:
                    d.doc[int(n)].get_pixmap(dpi=200, alpha=False).save(ruta)
                    texto = f"Página {int(n) + 1} como imagen"
        except Exception as ex:
            return {"error": f"No se pudo guardar: {ex}"}
        return {"ok": True, "ruta": ruta, "carpeta": os.path.dirname(ruta), "texto": texto}

    def resaltar_busqueda(self, i, texto, color="amarillo"):
        """«Resaltar todo»: lo que encontró Ctrl+F queda resaltado dentro del PDF."""
        import pdf_core as core
        colores = {"amarillo": (1, .92, .23), "verde": (.55, .93, .45), "rosa": (1, .6, .78), "azul": (.55, .8, 1)}
        texto = str(texto or "").strip()
        if not texto:
            return {"error": "Escribe qué buscar."}

        def hacer(d):
            total = 0
            for pg in d.doc:
                for q in pg.search_for(texto, quads=False):
                    core.anotar_resaltado(d.doc, pg.number, q, colores.get(color, colores["amarillo"]))
                    total += 1
            if not total:
                raise ValueError("No hay nada que resaltar.")
            d.resaltados = total
        r = self._editar(i, hacer)
        if not r.get("error"):
            r["resaltados"] = getattr(self._docs[int(i)], "resaltados", 0)
        return r

    def quitar_comentarios(self, i, n=None):
        import pdf_core as core

        def hacer(d):
            total = 0
            for k in (range(len(d.doc)) if n is None else [int(n)]):
                total += len(list(d.doc[k].annots() or []))
                core.quitar_anotaciones(d.doc, k)
            if not total:
                raise ValueError("No hay comentarios que quitar" + (" en esta página." if n is not None else "."))
        return self._editar(i, hacer)

    # ---------------- Windows: visor predeterminado, desinstalar, quedarse lista, actualizaciones
    def visor_predeterminado(self):
        import instalador
        instalador.abrir_predeterminadas()
        return {"ok": True}

    def desinstalar(self):
        """10.6: sin la ventana del modo clásico: quita accesos, registro y la carpeta, y cierra."""
        import instalador
        if not (instalador.es_windows() and instalador.es_exe() and instalador.corriendo_instalado()):
            return {"error": "Este programa no está instalado en este equipo (se abrió desde el .exe)."}
        try:
            instalador.inicio_con_windows(False)
        except Exception:
            pass
        try:
            instalador.desinstalar()
        except Exception as ex:
            return {"error": f"No se pudo desinstalar: {ex}"}
        self._salir_todo = True
        threading.Timer(2.5, lambda: self._ventana.destroy()).start()
        return {"ok": True}

    def propiedades_impresora(self, impresora):
        """Abre la ventana de propiedades del controlador (bandeja, tipo de papel, calidad de la impresora…).
        Lo que se elija ahí se usa en las siguientes impresiones a esa impresora mientras el programa siga abierto."""
        import ventana_impresora
        if not impresora:
            return {"error": "Elige una impresora."}
        # 11.6: en un proceso aparte: dentro del programa, el controlador lo dejaba en «No responde»
        if self._vent_imp is None:
            self._vent_imp = ventana_impresora.Ventana()
        try:
            estado, dm = self._vent_imp.abrir(impresora, self._devmodes.get(impresora))
        except Exception as ex:
            return {"error": f"No se pudieron abrir las propiedades: {ex}"}
        if estado == "ok":
            self._devmodes[impresora] = dm
            return {"ok": True, "ajustada": True}
        return {estado: True, "ajustada": impresora in self._devmodes}

    def cerrar_propiedades(self):
        return self._vent_imp.cerrar() if self._vent_imp is not None else True

    def olvidar_propiedades(self, impresora):
        self._devmodes.pop(impresora, None)
        return True

    def _a_reposo(self):
        with self._lock:
            for d in self._docs.values():
                try:
                    d.doc.close()
                except Exception:
                    pass
            self._docs.clear()
        self._en_reposo = True
        try:
            self._paginas.olvidar_todo()
        except Exception:
            pass
        try:
            import pymupdf
            import gc
            pymupdf.TOOLS.store_shrink(100)
            gc.collect()
        except Exception:
            pass

    def salir_del_todo(self):
        self._salir_todo = True
        try:
            self._ventana.destroy()
        except Exception:
            pass
        return True

    @staticmethod
    def _version_para_comparar(v):
        """«10.0-b12» cuenta como antes de «10.0» (que no se brinque la estable cuando salga)."""
        import re
        if "-b" not in v:
            return v
        base = [int(x) for x in re.findall(r"\d+", v.split("-")[0])]
        if base and base[-1] > 0:
            base[-1] -= 1
            return ".".join(map(str, base)) + ".999"
        return f"{max(0, base[0] - 1)}.999" if base else "0"

    def buscar_actualizacion(self):
        import actualizar
        import instalador
        try:
            info = actualizar.buscar_github(self._version_para_comparar(instalador.VERSION), avisar_fallo=True)
        except Exception:
            return {"fallo": True}
        if not info:
            return None
        self._act_info = info
        try:
            puntos, _ = actualizar.novedades_de_texto(info.get("notas", ""), instalador.VERSION)
        except Exception:
            puntos = []
        return {"version": info["version"], "mb": round(info.get("bytes", 0) / 1e6), "novedades": list(puntos)[:5]}

    def bajar_actualizacion(self):
        import actualizar
        info = getattr(self, "_act_info", None)
        if not info:
            return {"error": "Primero busca la actualización."}
        dsc = getattr(self, "_descarga", None)
        if dsc and dsc.estado == "bajando":           # «Reintentar» mientras sigue bajando: no empieza otra
            return {"ok": True}
        self._descarga = actualizar.Descarga(info)
        return {"ok": True}

    def pagina_actualizacion(self):
        """Abre en el navegador la página de la versión nueva (para bajar el .exe a mano)."""
        import webbrowser
        import actualizar
        info = getattr(self, "_act_info", None) or {}
        webbrowser.open(f"https://github.com/{actualizar.REPO}/releases/tag/v{info['version']}" if info.get("version")
                        else actualizar.PAGINA)
        return True

    def estado_actualizacion(self):
        dsc = getattr(self, "_descarga", None)
        if not dsc:
            return {"estado": "nada"}
        return {"estado": dsc.estado, "texto": dsc.texto, "avance": dsc.avance, "error": dsc.error}

    def instalar_actualizacion(self):
        import actualizar
        dsc = getattr(self, "_descarga", None)
        if not dsc or dsc.estado != "listo":
            return {"error": "La descarga no ha terminado."}
        if self.hay_cambios():
            return {"error": "Guarda o cierra los documentos con cambios antes de actualizar."}
        actualizar.abrir_nueva(dsc.exe)
        self._salir_todo = True
        threading.Timer(1.0, lambda: self._ventana.destroy()).start()
        return {"ok": True}

    # ---------------- buscar (beta 9)
    def buscar(self, i, texto):
        """Todas las apariciones de «texto»; los rectángulos van en proporción de la página tal como se ve."""
        texto = (texto or "").strip()
        if len(texto) < 1:
            return {"hits": []}
        res, total = [], 0
        with self._lock:
            d = self._docs.get(int(i))
            if d is None:
                return {"hits": []}
            for pg in d.doc:
                try:
                    rects = pg.search_for(texto, quads=False)
                except Exception:
                    rects = []
                if not rects:
                    continue
                w, h, m = pg.rect.width, pg.rect.height, pg.rotation_matrix
                for r in rects:
                    r = r * m
                    r.normalize()
                    res.append([pg.number, r.x0 / w, r.y0 / h, r.x1 / w, r.y1 / h])
                    total += 1
                    if total >= 3000:
                        break
                if total >= 3000:
                    break
        return {"hits": res, "sin_texto": not res and not self._tiene_texto(int(i))}

    def _tiene_texto(self, i):
        with self._lock:
            d = self._docs.get(i)
            if d is None:
                return True
            return any(pg.get_text("text").strip() for pg in list(d.doc)[:5])

    def cerrar(self, i):
        if getattr(self, "_paginas", None):
            self._paginas.olvidar(int(i))
        with self._lock:
            d = self._docs.pop(int(i), None)
        if d is not None:
            try:
                d.doc.close()
            except Exception:
                pass
        return True

    # ---------------- imprimir (panel que se desliza, beta 2)
    @staticmethod
    def _ajustes_modulos(cfg=None):
        """Lo que la 9.x aplicaba al abrir y la ventana nueva no: impresoras «solo blanco y negro»,
        OCR y dibujo en paralelo (10.3)."""
        import config
        import pdf_impresion as imp
        cfg = cfg or config.cargar()
        imp.SOLO_BN.clear()
        imp.SOLO_BN.update(cfg.get("impresoras_solo_bn", []) or [])
        try:
            import pdf_core as core
            core.AJUSTES_OCR.update(dpi=int(cfg.get("ocr_dpi", 300)), idioma=cfg.get("ocr_idioma", "spa+eng"),
                                    nucleos=int(cfg.get("ocr_nucleos", 0) or 0))
            import render_paralelo
            render_paralelo.AJUSTES.update(paralelo=bool(cfg.get("imprimir_paralelo", True)),
                                           justo=bool(cfg.get("calidad_justa", True)))
        except Exception:
            pass

    def opciones_impresion(self):
        import config
        import pdf_impresion as imp
        cfg = config.cargar()
        self._ajustes_modulos(cfg)
        directa = imp.hay_impresion_directa()
        nombres, pred = [], None
        if directa:
            try:
                nombres, pred = imp.listar_impresoras()
            except Exception:
                nombres, pred = [], None
        guardado = cfg.get("web_imprimir", {}) or {}
        # 10.3: manda «Impresora de siempre» (Configuración › Impresión); si no hay, la última usada para
        # documentos; y nunca abre sola en una de etiquetas si hay otra
        normales = [n for n in nombres if not imp.es_etiquetas(n)]
        if cfg.get("impresora_pred") in nombres:
            pred = cfg["impresora_pred"]
        elif guardado.get("impresora") in normales:
            pred = guardado["impresora"]
        elif pred in nombres and imp.es_etiquetas(pred) and normales:
            pred = normales[0]
        color = guardado.get("color") or {"Todo en blanco y negro": "bn",
                                          "Automático (detectar páginas a color)": "auto"}.get(cfg.get("color_pred"), "color")
        # 11.6: siempre abre en el papel predeterminado (antes se quedaba el último usado, p. ej. oficio)
        papel = cfg.get("papel_pred") if cfg.get("papel_pred") in imp.PAPELES else "Carta (21.6 × 27.9 cm)"
        return {"directa": directa, "impresoras": nombres, "pred": pred,
                "solo_bn": [n for n in nombres if imp.solo_bn(n)],
                "etiquetas": [n for n in nombres if imp.es_etiquetas(n)],
                "error": "" if nombres else (imp.ERROR_IMPRESORAS or imp.ERROR_DIRECTA or "No se encontraron impresoras."),
                "papeles": list(imp.PAPELES), "papel": papel, "color": color,
                "lados": guardado.get("lados", "no"),
                "bn_pred": cfg.get("impresora_bn_pred") if cfg.get("impresora_bn_pred") in nombres else "",
                "reparto_color": [str(x) for x in cfg.get("reparto_color") or [] if str(x).split("|")[0] in ("color", "bn", "auto")],
                "reparto": [n for n in cfg.get("impresoras_reparto") or [] if n in nombres][:4],
                "cerrar": cfg.get("cerrar_al_imprimir", True) is not False, "sonido": bool(cfg.get("sonido_imprimir"))}

    def _opciones(self, d, o):
        import config
        import pdf_impresion as imp
        cfg = config.cargar()
        self._ajustes_modulos(cfg)
        op = imp.Opciones()
        op.impresora = o.get("impresora") or None
        op.copias = max(1, min(999, int(o.get("copias") or 1)))
        op.rango = {"todas": "todas", "actual": "actual", "algunas": "personalizado"}.get(o.get("paginas"), "todas")
        op.rango_texto = str(o.get("rango") or "")
        op.pagina_actual = max(0, min(len(d.doc) - 1, int(o.get("actual") or 0)))
        op.modo_color = o.get("color") if o.get("color") in ("color", "bn", "auto") else "color"
        op.grises = op.modo_color == "bn"
        if op.modo_color == "auto":
            if getattr(d, "_bn_auto", None) is None:
                import papeleria
                sens = "cualquiera" if cfg.get("sensibilidad_color") == "cualquiera" else "detalles"
                d._bn_auto = {i for i, pg in enumerate(d.doc) if not papeleria.analizar_pagina(pg, sens)["color"]}
            op.auto_bn = set(d._bn_auto)
        op.version_doc = self._sello(d)            # 11.8: la copia para imprimir se reconoce por documento y edición
        op.ahorro_tinta = bool(o.get("tinta_clara"))
        try:
            op.rebaja_tinta = max(0, min(70, int(float(o.get("tinta_baja") or 0)))) / 100
        except (TypeError, ValueError):
            op.rebaja_tinta = 0.0
        op.duplex = o.get("lados") if o.get("lados") in ("no", "largo", "manual") else "no"
        # 10.6: las hojas en blanco y negro a otra impresora (como la casilla «dos impresoras» del modo clásico)
        bn2 = o.get("impresora_bn") or None
        op.impresora_bn = bn2 if (bn2 and bn2 != op.impresora and op.modo_color == "auto" and op.duplex != "manual") else None
        # forma (beta 4): normal | nup | libro | folleto | poster
        op.modo = o.get("modo") if o.get("modo") in ("normal", "nup", "libro", "folleto", "poster") else "normal"
        if op.modo in ("normal", "nup") and cfg.get("orientacion_pred") in ("vertical", "horizontal"):
            op.orientacion = cfg["orientacion_pred"]           # 11.0: hoja de siempre (Configuración › Impresión)
        if op.modo in ("libro", "folleto") and op.duplex == "largo":
            op.duplex = "corto"                     # hoja horizontal: se voltea por el borde corto
        if op.modo == "poster":
            op.duplex = "no"
        def num(clave, defecto, mini, maxi, tipo=int):
            try:
                return max(mini, min(maxi, tipo(str(o.get(clave, defecto)).replace(",", "."))))
            except (TypeError, ValueError):
                return defecto
        op.por_hoja = num("por_hoja", 2, 2, 16) if num("por_hoja", 2, 2, 16) in imp.REJILLAS else 2
        op.orden_nup = "vertical" if o.get("orden_nup") == "vertical" else "horizontal"
        op.bordes = bool(o.get("bordes"))
        op.hojas_por_cuadernillo = num("cuadernillo", 0, 0, 20)
        op.lectura_derecha = bool(o.get("lectura_derecha"))
        op.libro_portada = o.get("libro_portada", True) is not False
        op.poster_por = "medida" if o.get("poster_por") == "medida" else "hojas"
        op.poster_cols = num("poster_cols", 2, 1, imp.MAX_HOJAS_LADO)
        op.poster_filas = num("poster_filas", 2, 1, imp.MAX_HOJAS_LADO)
        op.poster_ancho_cm = num("poster_ancho", 60.0, 10.0, 500.0, float)
        op.poster_alto_cm = num("poster_alto", 90.0, 10.0, 500.0, float)
        op.traslape_mm = num("traslape", 8, 0, 30)
        op.marcas_corte = o.get("marcas", True) is not False
        op.hoja_guia = o.get("guia", True) is not False
        op.poster_recortar = o.get("recortar", True) is not False
        if o.get("escala") in ("ajustar", "real"):
            op.escala = o["escala"]                 # credencial y fotos: a tamaño real
        if o.get("papel") in imp.PAPELES:
            op.papel = o["papel"]
        try:
            op.margen_mm = int(cfg.get("margen_pred", 5))
        except (TypeError, ValueError):
            pass
        op.dpi = {"B": 150, "N": 300, "A": 600}.get(str(o.get("calidad") or cfg.get("calidad_pred", "N"))[:1], 300)
        op.intercalar = bool(cfg.get("intercalar_pred", True))
        op.numerar = bool(cfg.get("numerar_pred", False))
        return op

    _sellos = 0

    def _sello(self, d):
        """Una clave que no se repite para «este documento en esta edición»."""
        if getattr(d, "_num_sello", None) is None:
            Api._sellos += 1
            d._num_sello = Api._sellos
        return (d._num_sello, d.version)

    def tinta_impresion(self, i, o):
        """11.8: cuánta tinta gastan las hojas elegidas (las primeras 60). Se suelta el candado entre hoja y hoja."""
        import pdf_impresion as imp
        d = self._docs.get(int(i))
        if d is None:
            return None
        try:
            with self._lock:
                pags = imp.paginas_seleccionadas(d.doc, self._opciones(d, dict(o, color="color")))[:60]
                sello = self._sello(d)
                if getattr(d, "_tinta", (None,))[0] != sello:
                    d._tinta = (sello, {})
                guardado = d._tinta[1]
            for p in pags:
                if p not in guardado:
                    with self._lock:
                        if self._sello(d) != sello:
                            return None
                        guardado[p] = imp.tinta_pagina(d.doc[p])
            return imp.resumen_tinta({p: guardado[p] for p in pags})
        except Exception:
            return None

    def tinta_archivo(self, ruta, hojas=""):
        """11.8: lo mismo para un archivo de «Imprimir varios» (PDF o foto; Word se sabe hasta convertirlo)."""
        import pdf_core
        import pdf_impresion as imp
        from convertir import abrir_como_pdf, tipo_de
        try:
            if tipo_de(ruta) == "word":
                return None
            clave = (ruta, os.path.getmtime(ruta))
            memo = self.__dict__.setdefault("_tintas", {})
            guardado = memo.setdefault(clave, {})
            doc = abrir_como_pdf(ruta)
            try:
                pags = (pdf_core.parsear_rangos(str(hojas), len(doc)) if str(hojas or "").strip() else list(range(len(doc))))[:30]
                for p in pags:
                    if p not in guardado:
                        guardado[p] = imp.tinta_pagina(doc[p])
            finally:
                doc.close()
            while len(memo) > 200:
                memo.pop(next(iter(memo)))
            return imp.resumen_tinta({p: guardado[p] for p in pags})
        except Exception:
            return None

    def preparar_impresion(self, i, o):
        """Arma las hojas tal como saldrán y devuelve el resumen y unas miniaturas («así saldrán»)."""
        import pymupdf
        import pdf_impresion as imp
        with self._lock:
            d = self._docs.get(int(i))
            if d is None:
                return {"error": "El documento ya se cerró."}
            try:
                op = self._opciones(d, o)
                trabajo = imp.armar_trabajo(d.doc, op)
                texto = imp.resumen(d.doc, op)
            except ValueError as ex:
                return {"error": str(ex)}
            except Exception as ex:
                return {"error": f"No se pudo preparar: {ex}"}
            viejo = getattr(d, "_trabajo", None)
            if viejo is not None:
                try:
                    viejo[1].close()
                except Exception:
                    pass
            d._trabajo = (op, trabajo)
            n = len(trabajo)
            grises = [imp.hoja_gris(op, k) or imp.solo_bn(op.impresora or "") for k in range(n)]
            minis = []
            for k in range(min(n, 8)):
                pg = trabajo[k]
                z = 120 / max(1, pg.rect.width)
                pix = pg.get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False,
                                    colorspace=pymupdf.csGRAY if grises[k] else pymupdf.csRGB)
                minis.append(_jpeg(pix, 70))
            poster = None
            if op.modo == "poster":
                try:
                    pags = imp.paginas_seleccionadas(d.doc, op)
                    base = imp.base_poster(d.doc, pags[0], op)
                    pl = imp.plan_poster(base[0].rect, op)
                    _ppp, nivel, txt_n = imp.nitidez_poster(base[0], pl)
                    z = 720 / max(1, base[0].rect.width)          # 11.5: se ve grande en la vista previa
                    poster = {"cols": pl["cols"], "filas": pl["filas"], "ancho_cm": round(pl["ancho_cm"]),
                              "alto_cm": round(pl["alto_cm"]), "orientacion": pl["orientacion"],
                              "demasiado": pl.get("demasiado", False), "nivel": nivel, "nitidez": txt_n,
                              "proporcion": [base[0].rect.width, base[0].rect.height],
                              "mini": _jpeg(base[0].get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False), 75),
                              "paginas": len(pags)}
                    base.close()
                except Exception:
                    poster = None
        bn = sum(grises)
        if op.modo_color == "auto":
            texto += f" · {n - bn} a color, {bn} en B/N" + (" (contando cada lado)" if op.duplex != "no" else "")
        if op.copias > 1:
            texto += f" · ×{op.copias} copias"
        hojas = (-(-n // 2) if op.duplex != "no" else n) * op.copias
        return {"resumen": texto, "caras": n, "hojas": hojas, "miniaturas": minis, "mas": max(0, n - 8),
                "poster": poster, "duplex": op.duplex}

    def revisar_papel(self, o):
        """11.6: avisa antes de imprimir si a la impresora (o a la de blanco y negro) le falta el papel elegido."""
        import pdf_impresion as imp
        papel, res = o.get("papel"), []
        if papel not in imp.PAPELES:
            return res
        for n in dict.fromkeys(o.get("impresoras") or [o.get("impresora"), o.get("impresora_bn")]):
            try:
                r = imp.revisar_papel(n, papel, self._devmodes.get(n)) if n else None
            except Exception:
                r = None
            if r:
                res.append(dict(r, impresora=n))
        return res

    def imprimir(self, i, o):
        """Manda a la impresora en otro hilo; avisa a la página con Impresion.avance / .fin / .voltear."""
        import config
        d = self._docs.get(int(i))
        if d is None or getattr(d, "_trabajo", None) is None:
            return {"error": "Espera a que termine de prepararse."}
        op, trabajo = d._trabajo
        if not op.impresora:
            return {"error": "Elige una impresora (o usa «Guardar como PDF»)."}
        cfg = config.cargar()
        cfg["web_imprimir"] = {"impresora": op.impresora, "color": op.modo_color, "papel": op.papel,
                               "lados": op.duplex}
        try:
            config.guardar(cfg)
        except Exception:
            pass
        datos = trabajo.tobytes()
        n = len(trabajo)
        self._ultima = (d.nombre, op, datos, n)              # beta 11: «Reimprimir lo último»
        if op.duplex == "manual":
            frentes, reversos = list(range(0, n, 2)), list(range(1, n, 2))
            d._reversos = (op, datos, reversos)
            self._mandar(d, op, datos, frentes, "frentes", final=False)
        else:
            self._mandar(d, op, datos, list(range(n)), "", final=True)
        return {"ok": True}

    def ultima_impresion(self):
        u = getattr(self, "_ultima", None)
        if u and u[0] == "varios":
            n = len(u[1])
            return {"nombre": f"{n} archivo{'s' if n != 1 else ''} (Imprimir varios)", "hojas": None, "archivos": n,
                    "impresora": u[2].get("impresora")}
        return {"nombre": u[0], "hojas": u[3] * max(1, u[1].copias), "impresora": u[1].impresora} if u else None

    def reimprimir(self):
        """Manda otra vez lo último que se imprimió (mismas opciones), aunque el PDF ya esté cerrado."""
        u = getattr(self, "_ultima", None)
        if not u:
            return {"error": "Todavía no se ha impreso nada en esta sesión."}
        if u[0] == "varios":
            r = self.imprimir_varios(u[1], u[2], js="FilaVarios")
            if r.get("error"):
                return r
            return {"ok": True, "nombre": f"{len(u[1])} archivos (Imprimir varios)", "hojas": 0, "varios": len(u[1])}
        nombre, op, datos, n = u

        class _Doc:
            pass
        d = _Doc()
        d.nombre = nombre
        if op.duplex == "manual":
            self._reimp_reversos = (op, datos, list(range(1, n, 2)), d)
            self._mandar(d, op, datos, list(range(0, n, 2)), "frentes", final=False, js="Fila")
        else:
            self._mandar(d, op, datos, list(range(n)), "", final=True, js="Fila")
        return {"ok": True, "nombre": nombre, "hojas": n * max(1, op.copias)}

    def reimprimir_reversos(self):
        pend = getattr(self, "_reimp_reversos", None)
        if not pend:
            return {"error": "No hay reversos pendientes."}
        op, datos, reversos, d = pend
        self._reimp_reversos = None
        self._mandar(d, op, datos, reversos, "reversos", final=True, js="Fila")
        return {"ok": True}

    def imprimir_reversos(self, i):
        d = self._docs.get(int(i))
        pend = getattr(d, "_reversos", None) if d else None
        if not pend:
            return {"error": "No hay reversos pendientes."}
        op, datos, reversos = pend
        d._reversos = None
        self._mandar(d, op, datos, reversos, "reversos", final=True)
        return {"ok": True}

    def _js(self, codigo):
        try:
            self._ventana.evaluate_js(codigo)
        except Exception:
            pass

    def _mandar(self, d, op, datos, paginas, etiqueta, final, js="Impresion"):
        import pymupdf
        import pdf_impresion as imp

        def tarea():
            try:
                with pymupdf.open("pdf", datos) as t:
                    imp.imprimir_windows(t, op, titulo=f"{d.nombre} {etiqueta}".strip(), paginas=paginas,
                                         devmode_base=self._devmodes.get(op.impresora),
                                         devmode_bn=self._devmodes.get(op.impresora_bn) if op.impresora_bn else None,
                                         progreso=lambda k, tot: self._js(f"{js}.avance({k},{tot})"))
                    if final:
                        n = len(t)
                        bn = sum(1 for k in range(n) if imp.hoja_gris(op, k) or imp.solo_bn(op.impresora))
                        try:
                            import estadisticas
                            forma_de = imp.forma_de
                            estadisticas.registrar_impresion(d.nombre, op.impresora, (n - bn) * op.copias,
                                                             bn * op.copias, op.copias, forma_de(op))
                        except Exception:
                            pass
            except Exception as ex:
                self._js(f"{js}.fin(false, {json.dumps(str(ex))})")
                return
            if final:
                hora = time.strftime("%H:%M")
                self._js(f"{js}.fin(true, {json.dumps(hora)})")
            else:
                self._js(f"{js}.voltear({len(paginas)})")
        threading.Thread(target=tarea, daemon=True).start()

    # ---------------- firmar (beta 7)
    RUTA_FIRMA = os.path.join(PERFIL, "firma.goma")          # cifrada con tu cuenta de Windows (igual que la 9.x)

    def firma_estado(self):
        if not os.path.exists(self.RUTA_FIRMA):
            return {"tiene": False}
        try:
            import seguridad
            datos = seguridad.leer_protegido(self.RUTA_FIRMA)
            return {"tiene": True, "url": "data:image/png;base64," + base64.b64encode(datos).decode()}
        except Exception:
            return {"tiene": False, "error": "No se pudo leer tu firma guardada (¿otra cuenta de Windows?)."}

    @staticmethod
    def _bytes_de_url(url):
        return base64.b64decode(url.split(",", 1)[1])

    def firma_guardar(self, url):
        import seguridad
        try:
            seguridad.guardar_protegido(self.RUTA_FIRMA, self._bytes_de_url(url))
            return {"ok": True}
        except Exception as ex:
            return {"error": f"No se pudo guardar la firma: {ex}"}

    def firma_borrar(self):
        try:
            os.remove(self.RUTA_FIRMA)
        except OSError:
            pass
        return {"ok": True}

    def firma_imagen(self):
        """Una imagen de firma o sello (PNG/JPG). Se manda a la página como dataURL."""
        import io
        r = self._elegir_fotos(False)
        if not r:
            return {"cancelado": True}
        try:
            from PIL import Image
            im = Image.open(r[0])
            im.load()
            if im.mode not in ("RGBA", "LA"):
                im = im.convert("RGB")
            im.thumbnail((1600, 1600))
            buf = io.BytesIO()
            im.save(buf, "PNG")
            return {"url": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode(),
                    "nombre": os.path.basename(r[0])}
        except Exception as ex:
            return {"error": f"No se pudo abrir la imagen: {ex}"}

    def firmar(self, i, n, rect, url):
        """Pone la imagen (firma o sello) en la página n, dentro de rect = [x0, y0, x1, y1] en proporción de la
        página (0 a 1, tal como se ve)."""
        import pymupdf
        import pdf_core as core
        datos = self._bytes_de_url(url)

        def hacer(d):
            pg = d.doc[int(n)]
            w, h = pg.rect.width, pg.rect.height                # ya considera el giro
            r = pymupdf.Rect(rect[0] * w, rect[1] * h, rect[2] * w, rect[3] * h)
            r = r * pg.derotation_matrix                        # a coordenadas sin girar
            r.normalize()
            core.poner_imagen(d.doc, int(n), r, datos)
        return self._editar(i, hacer)

    # ---------------- configuración (beta 7)
    CONFIG_WEB = {
        "web_tema": ("auto", "claro", "oscuro", "hora"), "web_acento": ("morado", "azul", "verde", "naranja", "rosa"), "web_fondo_visor": ("crema", "claro", "gris", "oscuro"), "temporada": bool, "mica": bool, "web_animaciones": bool, "web_cristal": bool,
        "modo_discreto": bool, "pantalla_bienvenida": bool, "impresora_pred": str, "sensibilidad_color": ("detalles", "cualquiera"),
        "impresoras_reparto": list, "reparto_color": list, "papel_pred": str, "color_pred": ("Todo a color", "Todo en blanco y negro", "Automático (detectar páginas a color)"),
        "calidad_pred": ("Borrador (150 ppp)", "Normal (300 ppp)", "Alta (600 ppp)"), "margen_pred": int,
        "numerar_pred": bool, "conv_papel": ("Carta", "Oficio", "A4", "Tamaño de la imagen"),
        "web_letra": ("normal", "grande", "muy_grande"), "web_contraste": bool, "web_compacto": bool, "web_novedades": str,
        "web_residente": bool, "no_buscar_blancas": bool, "web_buscar_actualizaciones": bool,
        "web_forzar_gpu": (False, True, "prueba"),
        "web_rendimiento": ("auto", "ligero", "completo"), "web_aviso_lento": bool,
        "web_gpu_alta": bool, "web_aviso_gpu": bool, "impresoras_solo_bn": list,
        "intercalar_pred": bool, "imprimir_paralelo": bool, "calidad_justa": bool,
        "ocr_dpi": (200, 300, 400), "ocr_idioma": ("spa", "spa+eng", "eng"), "ocr_nucleos": int, "rastros_dias": int,
        # 11.0: lo que quedaba solo en el modo clásico
        "impresora_bn_pred": str, "orientacion_pred": ("auto", "vertical", "horizontal"), "cerrar_al_imprimir": bool,
        "sonido_imprimir": bool, "zoom_inicial": ("ancho", "pagina"), "mostrar_miniaturas": bool, "abrir_maximizado": bool,
        "tema_hora_dia": tuple(range(0, 24)), "tema_hora_noche": tuple(range(0, 24)),
    }

    def config_leer(self):
        import config
        import pdf_impresion as imp
        cfg = config.cargar()
        res = {k: cfg.get(k) for k in self.CONFIG_WEB}
        res.setdefault("web_tema", "auto")
        res.setdefault("web_acento", "morado")
        for k, v in (("impresora_bn_pred", ""), ("orientacion_pred", "auto"), ("cerrar_al_imprimir", True),
                     ("sonido_imprimir", False), ("zoom_inicial", "ancho"), ("mostrar_miniaturas", True),
                     ("abrir_maximizado", False), ("tema_hora_dia", 7), ("tema_hora_noche", 19)):
            if res.get(k) is None:
                res[k] = v
        if res.get("zoom_inicial") not in ("ancho", "pagina"):
            res["zoom_inicial"] = "ancho"
        res.setdefault("web_fondo_visor", "crema")
        res["web_tema"] = cfg.get("web_tema", "auto")
        res["web_animaciones"] = cfg.get("web_animaciones", True)
        res["web_cristal"] = cfg.get("web_cristal", True)
        res["mica"] = cfg.get("mica", True)
        res["temporada"] = cfg.get("temporada", True)
        res["web_letra"] = cfg.get("web_letra", "normal")
        res["web_buscar_actualizaciones"] = cfg.get("web_buscar_actualizaciones", True)
        res["web_residente"] = cfg.get("web_residente", cfg.get("residente", False))
        res["web_rendimiento"] = cfg.get("web_rendimiento", "auto")
        res["web_gpu_alta"] = cfg.get("web_gpu_alta", True)
        for k, v in (("intercalar_pred", True), ("imprimir_paralelo", True), ("calidad_justa", True), ("ocr_dpi", 300),
                     ("ocr_idioma", "spa+eng"), ("ocr_nucleos", 0), ("rastros_dias", 7), ("margen_pred", 5)):
            res[k] = cfg.get(k, v)
        res["nucleos_equipo"] = os.cpu_count() or 4
        nombres = []
        if imp.hay_impresion_directa():
            try:
                nombres, _ = imp.listar_impresoras()
            except Exception:
                nombres = []
        import instalador
        return {"cfg": res, "impresoras": nombres, "papeles": [p for p in imp.PAPELES if imp.PAPELES[p][0]],
                "version": instalador.VERSION, "carpeta": PERFIL,
                "instalado": bool(instalador.es_exe() and instalador.corriendo_instalado()), "windows": instalador.es_windows()}

    # ---------------------------------------------------------------- 11.3: tareas del Inicio y sus teclas
    def inicio_tareas(self):
        import config
        import tareas
        cfg = config.cargar()
        claves = tareas.acciones_rapidas(cfg)
        tk = tareas.teclas_de(cfg, claves)
        lista = [{"clave": c, "nombre": tareas.POR_CLAVE[c].nombre, "icono": tareas.POR_CLAVE[c].icono,
                  "color": tareas.POR_CLAVE[c].color, "tecla": tk.get(c, "")} for c in claves if c in tareas.POR_CLAVE]
        cat = [{"clave": t.clave, "nombre": t.nombre, "icono": t.icono, "color": t.color, "grupo": t.grupo}
               for t in tareas.TAREAS]
        return {"auto": not cfg.get("acciones_rapidas"), "personal_teclas": isinstance(cfg.get("atajos_tareas"), dict),
                "lista": lista, "catalogo": cat, "max": tareas.MAX_ELEGIDAS, "predeterminadas": tareas.TECLAS}

    def inicio_tareas_poner(self, claves, atajos):
        import config
        import tareas
        if not isinstance(claves, list) or not isinstance(atajos, dict):
            return {"error": "Datos no válidos"}
        vistas, limpias = set(), []
        for c in claves:
            if c in tareas.POR_CLAVE and c not in vistas:
                vistas.add(c); limpias.append(c)
        limpias = limpias[:tareas.MAX_ELEGIDAS]
        if not limpias:
            return {"error": "Deja al menos una tarea en el Inicio"}
        usadas, at = set(), {}
        for c in limpias:
            t = str(atajos.get(c) or "")
            if tareas.tecla_valida(t) and t not in usadas:
                usadas.add(t); at[c] = t
        cfg = config.cargar()
        cfg["acciones_rapidas"] = limpias
        cfg["atajos_tareas"] = at
        config.guardar(cfg)
        return self.inicio_tareas()

    def inicio_tareas_auto(self):
        import config
        cfg = config.cargar()
        cfg["acciones_rapidas"] = []
        cfg.pop("atajos_tareas", None)
        config.guardar(cfg)
        return self.inicio_tareas()

    def config_poner(self, clave, valor):
        import config
        tipo = self.CONFIG_WEB.get(clave)
        if tipo is None:
            return {"error": "?"}
        if isinstance(tipo, tuple):
            if isinstance(tipo[0], int) and isinstance(valor, str) and valor.isdigit():
                valor = int(valor)
            if valor not in tipo:
                return {"error": "valor no válido"}
        elif tipo is bool:
            valor = bool(valor)
        elif tipo is list:
            if not isinstance(valor, list):
                return {"error": "valor no válido"}
            valor = [str(x) for x in valor][:30]
        elif tipo is int:
            try:
                valor = max(0, min(30, int(valor)))
            except (TypeError, ValueError):
                return {"error": "número no válido"}
        else:
            valor = str(valor)[:200]
        cfg = config.cargar()
        cfg[clave] = valor
        if clave == "web_residente":             # como «residente» de la 9.x: también arranca escondida con Windows
            cfg["residente"] = valor
            try:
                import instalador
                instalador.inicio_con_windows(valor)
            except Exception:
                pass
        config.guardar(cfg)
        return {"ok": True, "valor": valor}

    def _rutas_recientes(self):
        try:
            with open(os.path.join(PERFIL, "recientes.json"), encoding="utf-8") as f:
                return [r.get("ruta", "") for r in json.load(f)]
        except Exception:
            return []

    def _borrar_miniaturas(self, rutas):
        """11.0.3: también se borran del disco las miniaturas de esos archivos (son de clientes)."""
        import hashlib
        for ruta in rutas:
            self._mini.pop(ruta, None)
            try:
                st = os.stat(ruta)
                clave = hashlib.sha1(f"{ruta}|{st.st_mtime_ns}|{st.st_size}".encode("utf-8")).hexdigest()[:20]
                os.remove(os.path.join(PERFIL, "miniaturas", f"w{clave}.jpg"))
            except OSError:
                pass

    def _borrar_recientes_ya(self, rutas):
        self._borrar_miniaturas(rutas)
        self._mini.clear()
        try:
            import windows11
            windows11.borrar_recientes_windows()
        except Exception:
            pass

    def borrar_recientes(self, deshacible=False):
        """Borra la lista de recientes. 11.0.3: desde el Inicio («Borrar lista») se puede deshacer unos segundos:
        las miniaturas y los recientes del ícono se borran cuando ya no se puede deshacer."""
        archivo = os.path.join(PERFIL, "recientes.json")
        rutas = self._rutas_recientes()
        respaldo = None
        try:
            with open(archivo, "rb") as f:
                respaldo = f.read()
            os.remove(archivo)
        except OSError:
            pass
        pendiente = getattr(self, "_rec_pendiente", None)
        if pendiente:
            pendiente["timer"].cancel()
            self._borrar_recientes_ya(pendiente["rutas"])
            self._rec_pendiente = None
        if deshacible and respaldo:
            t = threading.Timer(9.0, self._confirmar_borrado_recientes)
            self._rec_pendiente = {"respaldo": respaldo, "rutas": rutas, "timer": t}
            t.start()
        else:
            self._borrar_recientes_ya(rutas)
        return {"ok": True}

    def _confirmar_borrado_recientes(self):
        p, self._rec_pendiente = getattr(self, "_rec_pendiente", None), None
        if p:
            self._borrar_recientes_ya(p["rutas"])

    def deshacer_recientes(self):
        p, self._rec_pendiente = getattr(self, "_rec_pendiente", None), None
        if not p:
            return {"error": "Ya no se puede deshacer"}
        p["timer"].cancel()
        try:
            with open(os.path.join(PERFIL, "recientes.json"), "wb") as f:
                f.write(p["respaldo"])
        except OSError as ex:
            return {"error": str(ex)}
        return {"ok": True, "recientes": self._recientes()}

    def quitar_reciente(self, ruta):
        """11.0.3: quita un solo archivo de la lista (clic derecho › «Quitar de la lista»)."""
        archivo = os.path.join(PERFIL, "recientes.json")
        try:
            with open(archivo, encoding="utf-8") as f:
                rec = json.load(f)
            rec = [r for r in rec if os.path.normcase(r.get("ruta", "")) != os.path.normcase(ruta)]
            with open(archivo, "w", encoding="utf-8") as f:
                json.dump(rec, f, ensure_ascii=False)
        except Exception as ex:
            return {"error": str(ex)}
        self._borrar_miniaturas([ruta])
        return {"ok": True, "recientes": self._recientes()}

    # ---------------- historial de impresiones (beta 7)
    def historial(self, periodo="semana"):
        import datetime
        import estadisticas
        hoy = datetime.date.today()
        desde = {"hoy": hoy, "semana": hoy - datetime.timedelta(days=6), "mes": hoy.replace(day=1),
                 "todo": None}.get(periodo, hoy - datetime.timedelta(days=6))
        filas = estadisticas.leer_historial(desde.isoformat() if desde else None, None)
        tot = {"color": sum(f["hojas_color"] for f in filas), "bn": sum(f["hojas_bn"] for f in filas),
               "trabajos": len(filas)}
        por_dia = {}
        for f in filas:
            por_dia[f["fecha"]] = por_dia.get(f["fecha"], 0) + f["hojas_color"] + f["hojas_bn"]
        return {"filas": list(reversed(filas[-400:])), "total": tot, "por_dia": sorted(por_dia.items())[-31:],
                "mas": max(0, len(filas) - 400)}

    def historial_exportar(self, periodo="semana"):
        import datetime
        import estadisticas
        datos = self.historial(periodo)
        filas = list(reversed(datos["filas"]))
        if not filas:
            return {"error": "No hay impresiones en ese periodo."}
        ruta = self._dialogo_guardar(f"historial_impresiones_{datetime.date.today().isoformat()}.xlsx",
                                     os.path.join(os.path.expanduser("~"), "Documents"), "Excel (*.xlsx)")
        if not ruta:
            return {"cancelado": True}
        try:
            estadisticas.exportar_excel(filas, ruta)
        except Exception as ex:
            return {"error": f"No se pudo exportar: {ex}"}
        return {"ok": True, "ruta": ruta, "nombre": os.path.basename(ruta)}

    def historial_borrar(self):
        import estadisticas
        estadisticas.borrar_historial()
        return {"ok": True}

    # ---------------- estudio (beta 6): fotos para documentos y credencial
    @staticmethod
    def _jpg_pil(im, lado=None, calidad=82):
        import io
        if lado:
            im = im.copy()
            im.thumbnail((lado, lado))
        buf = io.BytesIO()
        im.convert("RGB").save(buf, "JPEG", quality=calidad)
        return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()

    def _elegir_fotos(self, varias=True):
        import webview
        clase = getattr(getattr(webview, "FileDialog", None), "OPEN", None) or webview.OPEN_DIALOG
        res = self._ventana.create_file_dialog(
            clase, allow_multiple=varias,
            file_types=("Fotos (*.jpg;*.jpeg;*.png;*.heic;*.heif;*.webp;*.bmp;*.tif;*.tiff)",))
        return list(res or [])

    # --- fotos para documentos
    def fd_iniciar(self):
        import fotos_documentos as FD
        self._fd = {"personas": [], "cache": {}}
        return {"medidas": {f: [[c, FD.nombre_medida(c, w, h) if c not in FD.OTRAS else n + "…", w, h]
                                for c, n, w, h in lista] for f, lista in FD.MEDIDAS.items()},
                "papeles": list(FD.PAPELES), "rellenos": FD.RELLENOS, "otras": sorted(FD.OTRAS)}

    def _fd_info(self, i):
        import fotos_documentos as FD
        p = self._fd["personas"][i]
        return {"i": i, "nombre": p.nombre, "cantidad": p.cantidad, "tamano": p.tamano, "forma": p.forma,
                "cara": list(p.cara_mm), "ancho": p.ancho_mm, "alto": p.alto_mm, "doblez": p.doblez,
                "luz": p.luz, "fondo": p.fondo, "bn": p.bn, "relleno": p.relleno, "cx": p.cx, "cy": p.cy, "k": p.k,
                "ang": p.ang, "w": p.img.width, "h": p.img.height, "hueco": p.hueco(),
                "pared": "#%02x%02x%02x" % p.color_pared(),
                "medida": FD.nombre_medida(p.tamano, *p.cara_mm)}

    def fd_agregar(self, rutas=None):
        import fotos_documentos as FD
        from papeleria import abrir_imagen
        rutas = rutas or self._elegir_fotos(True)
        personas, errores = self._fd["personas"], []
        for r in rutas:
            try:
                img = abrir_imagen(r)
            except Exception as ex:
                errores.append(f"{os.path.basename(r)}: {ex}")
                continue
            base = personas[-1] if personas else None
            p = FD.Persona(r, img, f"Persona {len(personas) + 1}", base.tamano if base else "infantil",
                           base.cantidad if base else 6)
            if base:
                p.relleno = base.relleno
                p.poner_tamano(base.tamano, base.cara_mm[0], base.cara_mm[1], base.doblez)
            personas.append(p)
        return {"personas": [self._fd_info(k) for k in range(len(personas))], "errores": errores}

    def fd_foto(self, i):
        """La vista reducida de la persona (ya con más luz, fondo aclarado o B/N si se pidió)."""
        import fotos_documentos as FD
        p = self._fd["personas"][int(i)]
        return {"url": self._jpg_pil(FD.ajustar(p.prev, p), calidad=86), "f": p.f_prev}

    def fd_cambiar(self, i, c):
        import fotos_documentos as FD
        p = self._fd["personas"][int(i)]
        if "tamano" in c or "doblez" in c or "otra" in c:
            clave = c.get("tamano", p.tamano)
            otra = c.get("otra") or [p.cara_mm[0], p.cara_mm[1]]
            if clave in FD.OTRAS and FD.FORMA_DE.get(clave) != p.forma:
                otra = FD.POR_CLAVE[clave][1:]
            p.poner_tamano(clave, max(8.0, min(180.0, float(otra[0]))), max(8.0, min(180.0, float(otra[1]))),
                           c.get("doblez", p.doblez))
            if p.hueco() and p.forma != "rect":
                p.llenar_marco()
        for k in ("cx", "cy", "k", "ang"):
            if k in c:
                setattr(p, k, float(c[k]))
        for k in ("luz", "fondo", "bn"):
            if k in c:
                setattr(p, k, bool(c[k]))
        if c.get("relleno") in dict(FD.RELLENOS):
            p.relleno = c["relleno"]
        if "cantidad" in c:
            p.cantidad = max(0, min(99, int(c["cantidad"] or 0)))
        if "nombre" in c:
            p.nombre = str(c["nombre"])[:40] or p.nombre
        return self._fd_info(int(i))

    def fd_llenar(self, i):
        self._fd["personas"][int(i)].llenar_marco()
        return self._fd_info(int(i))

    def fd_reencuadrar(self, i):
        self._fd["personas"][int(i)].encuadrar_inicial()
        return self._fd_info(int(i))

    def fd_a_todas(self, i):
        personas = self._fd["personas"]
        p = personas[int(i)]
        for q in personas:
            if q is not p:
                q.poner_tamano(p.tamano, p.cara_mm[0], p.cara_mm[1], p.doblez)
        return [self._fd_info(k) for k in range(len(personas))]

    def fd_quitar(self, i):
        personas = self._fd["personas"]
        personas.pop(int(i))
        return [self._fd_info(k) for k in range(len(personas))]

    def _fd_op(self, o):
        import fotos_documentos as FD
        op = FD.Opciones()
        op.papel = o.get("papel") if o.get("papel") in FD.PAPELES else "Carta"
        def num(k, d, a, b):
            try:
                return max(a, min(b, float(o.get(k, d))))
            except (TypeError, ValueError):
                return d
        op.margen, op.sep = num("margen", 5.0, 0, 30), num("sep", 2.0, 0, 20)
        op.por_fila, op.empezar_fila = int(num("por_fila", 0, 0, 20)), int(num("empezar_fila", 1, 1, 30))
        op.por_persona, op.nombres, op.guias = (o.get(k, True) is not False for k in ("por_persona", "nombres", "guias"))
        return op

    def fd_hoja(self, o, pagina=0):
        import pymupdf
        import fotos_documentos as FD
        personas = self._fd["personas"]
        if not personas:
            return {"vacio": True}
        op = self._fd_op(o)
        doc, _ruta, avisos = FD.crear_pdf(personas, op, dpi=150, cache=self._fd["cache"])
        if len(self._fd["cache"]) > 40:
            self._fd["cache"].clear()
        n = len(doc)
        pg = doc[max(0, min(n - 1, int(pagina)))]
        z = 760 / max(1, pg.rect.height)
        url = _jpeg(pg.get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False), 84)
        doc.close()
        total = sum(p.cantidad for p in personas)
        caben = [FD.caben_por_hoja(p, op) for p in personas]
        return {"url": url, "paginas": n, "avisos": avisos, "total": total, "caben": caben}

    def fd_crear(self, o):
        import fotos_documentos as FD
        personas = self._fd["personas"]
        if not personas or not sum(p.cantidad for p in personas):
            return {"error": "Agrega al menos una persona con fotos."}
        op = self._fd_op(o)
        doc, _ruta, avisos = FD.crear_pdf(personas, op, dpi=600)
        info = self._nuevo_doc(self._de_bytes(doc.tobytes(garbage=3, deflate=True)), "Fotos para documentos.pdf")
        doc.close()
        info["papel"] = FD.PAPELES[op.papel][2]
        info["avisos"] = avisos
        return info

    # --- credencial
    def cred_iniciar(self):
        import credencial as CR
        import config
        todo = config.cargar()
        cfg = (todo.get("credencial") or {})
        self._cred = {"frente": None, "vuelta": None}
        self._cred_lista = []                              # 11.1: documentos ya agregados a la hoja
        return {"papeles": list(CR.PAPELES), "papel": cfg.get("papel", "Carta") if cfg.get("papel") in CR.PAPELES else "Carta",
                "duplex": bool(cfg.get("duplex")), "guias": cfg.get("guias", True) is not False,
                "contraste": bool(cfg.get("contraste")), "tipo": "ine",          # cada vez empieza en INE (lo más común)
                "medidas": self._cred_medidas(todo)}

    # 11.1: medidas guardadas («Mis medidas»)
    @staticmethod
    def _cred_medidas(cfg):
        res = []
        for m in (cfg.get("cred_medidas") or [])[:8]:
            try:
                res.append({"nombre": str(m["nombre"])[:40], "ancho": float(m["ancho"]), "alto": float(m["alto"])})
            except (KeyError, TypeError, ValueError):
                pass
        return res

    def cred_guardar_medida(self, nombre, ancho, alto):
        import config
        nombre = str(nombre or "").strip()[:40]
        if not nombre:
            return {"error": "Escribe un nombre para la medida."}
        try:
            ancho, alto = max(20.0, min(200.0, float(ancho))), max(20.0, min(200.0, float(alto)))
        except (TypeError, ValueError):
            return {"error": "Revisa la medida."}
        cfg = config.cargar()
        lista = [m for m in self._cred_medidas(cfg) if m["nombre"].lower() != nombre.lower()]
        lista.insert(0, {"nombre": nombre, "ancho": ancho, "alto": alto})
        cfg["cred_medidas"] = lista[:8]
        config.guardar(cfg)
        return {"medidas": cfg["cred_medidas"]}

    def cred_borrar_medida(self, nombre):
        import config
        cfg = config.cargar()
        cfg["cred_medidas"] = [m for m in self._cred_medidas(cfg) if m["nombre"] != nombre]
        config.guardar(cfg)
        return {"medidas": cfg["cred_medidas"]}

    # 11.1: varios documentos en una hoja
    def _cred_actual(self, o):
        import credencial as CR
        op, _ = self._cred_op(dict(o, copias=1))
        tipo = o.get("tipo") if o.get("tipo") in CR.TIPOS else "otra"
        return {"tipo": tipo, "frente": self._cred.get("frente"), "vuelta": self._cred.get("vuelta"),
                "ancho": op.ancho, "alto": op.alto}

    def _cred_docs(self, o):
        docs = list(getattr(self, "_cred_lista", []))
        act = self._cred_actual(o)
        if act["frente"] is not None or act["vuelta"] is not None or not docs:
            docs.append(act)
        for d in docs:
            for cara in ("frente", "vuelta"):
                if d.get(cara) is not None:
                    d[cara].poner_aspecto(d["ancho"] / d["alto"])
        return docs

    def _cred_lista_info(self):
        import credencial as CR
        return [{"nombre": CR.TIPOS.get(d["tipo"], "Credencial"), "medida": f"{d['ancho'] / 10:g} × {d['alto'] / 10:g} cm",
                 "caras": "frente y vuelta" if d.get("vuelta") is not None else "solo frente",
                 "url": self._jpg_pil(d["frente"].imagen(), 160, 80) if d.get("frente") is not None else ""}
                for d in getattr(self, "_cred_lista", [])]

    def cred_agregar(self, o):
        """Pasa el documento que se está armando a la lista de la hoja y deja libre para el siguiente."""
        act = self._cred_actual(o)
        if act["frente"] is None and act["vuelta"] is None:
            return {"error": "Primero elige la foto del frente."}
        self._cred_lista.append(act)
        self._cred = {"frente": None, "vuelta": None}
        return {"lista": self._cred_lista_info()}

    def cred_quitar_doc(self, i):
        try:
            del self._cred_lista[int(i)]
        except (IndexError, ValueError, TypeError):
            pass
        return {"lista": self._cred_lista_info()}

    def _cred_usar_varios(self, o):
        return len(getattr(self, "_cred_lista", [])) > 0 or o.get("tam") == "pasaporte" or \
            (self._cred.get("vuelta") is None and o.get("tipo") == "pasaporte")

    def _cred_nombre(self, o):
        import credencial as CR
        if getattr(self, "_cred_lista", []):
            return "credenciales.pdf"
        return {"ine": "ine.pdf", "licencia": "licencia.pdf", "escolar": "credencial escolar.pdf",
                "pasaporte": "pasaporte.pdf"}.get(o.get("tipo"), "credencial.pdf") if o.get("tipo") in CR.TIPOS else "credencial.pdf"

    def _cred_lado(self, clave):
        lado = self._cred.get(clave)
        if lado is None:
            return {"clave": clave, "vacio": True}
        return {"clave": clave, "url": self._jpg_pil(lado.imagen(), 640, 84), "auto": lado.auto,
                "detectada": lado.detectada(), "nombre": os.path.basename(lado.ruta)}

    def cred_cargar(self, clave, ruta=None):
        import credencial as CR
        from papeleria import abrir_imagen
        if clave not in ("frente", "vuelta"):
            return {"error": "?"}
        if not ruta:
            r = self._elegir_fotos(False)
            if not r:
                return {"cancelado": True}
            ruta = r[0]
        try:
            img = abrir_imagen(ruta)
        except Exception as ex:
            return {"error": f"No se pudo abrir {os.path.basename(ruta)}: {ex}"}
        img.thumbnail((3000, 3000))
        lado = CR.Lado(ruta, img)
        lado.detectada()
        self._cred[clave] = lado
        return self._cred_lado(clave)

    def cred_girar(self, clave):
        lado = self._cred.get(clave)
        if lado:
            lado.giro = (lado.giro + 1) % 4
        return self._cred_lado(clave)

    def cred_auto(self, clave):
        lado = self._cred.get(clave)
        if lado:
            lado.auto = not lado.auto
        return self._cred_lado(clave)

    def cred_quitar(self, clave):
        self._cred[clave] = None
        return self._cred_lado(clave)

    def _cred_op(self, o):
        import credencial as CR
        op = CR.Opciones()
        op.papel = o.get("papel") if o.get("papel") in CR.PAPELES else "Carta"
        if o.get("tam") == "pasaporte":                  # 11.1
            op.ancho, op.alto = CR.MEDIDAS["pasaporte"]
        elif o.get("otra"):
            try:
                op.ancho = max(20.0, min(200.0, float(o.get("ancho", 85.6))))
                op.alto = max(20.0, min(200.0, float(o.get("alto", 54.0))))
            except (TypeError, ValueError):
                pass
        op.duplex, op.guias = bool(o.get("duplex")), o.get("guias", True) is not False
        op.contraste, op.bn = bool(o.get("contraste")), bool(o.get("bn"))
        cap = CR.capacidad(op)[0]
        try:
            op.copias = max(1, min(int(o.get("copias", 1)), max(1, cap)))
        except (TypeError, ValueError):
            op.copias = 1
        return op, cap

    def cred_hoja(self, o, pagina=0):
        import pymupdf
        import credencial as CR
        op, cap = self._cred_op(o)
        varios = self._cred_usar_varios(o)
        if varios:
            docs = self._cred_docs(o)
            cap = CR.capacidad_varios(docs, op)
            try:
                op.copias = max(1, min(int(o.get("copias", 1)), 40))
            except (TypeError, ValueError):
                op.copias = 1
            doc = CR.crear_pdf_varios(docs, op, dpi=150)
        else:
            for k in ("frente", "vuelta"):
                if self._cred.get(k) is not None:
                    self._cred[k].poner_aspecto(op.ancho / op.alto)
            doc = CR.crear_pdf(self._cred.get("frente"), self._cred.get("vuelta"), op, dpi=150)
        n = len(doc)
        pg = doc[max(0, min(n - 1, int(pagina)))]
        z = 760 / max(1, pg.rect.height)
        url = _jpeg(pg.get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False), 84)
        doc.close()
        return {"url": url, "paginas": n, "caben": cap, "copias": op.copias, "varios": varios,
                "documentos": len(self._cred_docs(o)) if varios else 1, "nombre": self._cred_nombre(o)}

    def cred_crear(self, o):
        import credencial as CR
        import config
        if not self._cred.get("frente") and not self._cred.get("vuelta") and not getattr(self, "_cred_lista", []):
            return {"error": "Primero elige la foto del frente."}
        op, _cap = self._cred_op(o)
        cfg = config.cargar()
        cfg["credencial"] = {"papel": op.papel, "duplex": op.duplex, "guias": op.guias, "contraste": op.contraste,
                             "tipo": o.get("tipo") if o.get("tipo") in CR.TIPOS else "ine"}
        try:
            config.guardar(cfg)
        except Exception:
            pass
        if self._cred_usar_varios(o):
            try:
                op.copias = max(1, min(int(o.get("copias", 1)), 40))
            except (TypeError, ValueError):
                op.copias = 1
            doc = CR.crear_pdf_varios(self._cred_docs(o), op, dpi=600)
        else:
            doc = CR.crear_pdf(self._cred.get("frente"), self._cred.get("vuelta"), op, dpi=600)
        info = self._nuevo_doc(self._de_bytes(doc.tobytes(garbage=3, deflate=True)), self._cred_nombre(o))
        info["sugerido"] = self._cred_nombre(o)
        doc.close()
        info["papel"] = CR.PAPELES[op.papel][2]
        info["duplex"] = op.duplex
        return info

    def guardar_doc_como(self, i, nombre):
        """Para el estudio: guarda el documento recién creado con un nombre sugerido."""
        d = self._docs.get(int(i))
        if d is None:
            return {"error": "El documento ya se cerró."}
        ruta = self._dialogo_guardar(nombre, os.path.join(os.path.expanduser("~"), "Documents"))
        if not ruta:
            return {"cancelado": True}
        with self._lock:
            d.doc.save(ruta, garbage=3, deflate=True)
            d.ruta, d.nombre, d.modificado = ruta, os.path.basename(ruta), False
        return self._info(int(i))

    # ---------------- convertir y fotos del celular (beta 5)
    def _nuevo_doc(self, doc, nombre):
        with self._lock:
            d = Documento(None, doc=doc, nombre=nombre)
            d.modificado = True
            i = self._sig
            self._sig += 1
            self._docs[i] = d
        return self._info(i)

    def miniatura_imagen(self, ruta, lado=160):
        import io
        try:
            from papeleria import abrir_imagen
            im = abrir_imagen(ruta)
            im.thumbnail((lado, lado))
            buf = io.BytesIO()
            im.convert("RGB").save(buf, "JPEG", quality=72)
            return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
        except Exception:
            return None

    def info_para_convertir(self, ruta):
        import convertir as CV
        tipo = CV.tipo_de(ruta)
        info = {"ruta": ruta, "nombre": os.path.basename(ruta), "tipo": {"imagen": "foto"}.get(tipo, tipo or "?")}
        if tipo == "pdf":
            info.update({k: v for k, v in self.info_archivo(ruta).items() if k in ("paginas", "mini", "error")})
        elif tipo == "imagen":
            info["mini"] = self.miniatura_imagen(ruta, 90)
        elif tipo is None:
            info["error"] = "ese tipo de archivo no se puede convertir"
        return info

    def elegir_para_convertir(self, solo_fotos=False):
        import webview
        clase = getattr(getattr(webview, "FileDialog", None), "OPEN", None) or webview.OPEN_DIALOG
        fotos = "*.jpg;*.jpeg;*.png;*.heic;*.heif;*.webp;*.bmp;*.tif;*.tiff;*.gif"
        tipos = (f"Fotos ({fotos})",) if solo_fotos else (
            f"Word fotos y PDF (*.docx;*.doc;*.rtf;*.odt;*.txt;*.pdf;{fotos})", "Todos (*.*)")
        res = self._ventana.create_file_dialog(clase, allow_multiple=True, file_types=tipos)
        return [self.info_para_convertir(r) for r in (res or [])]

    def motor_convertir(self):
        import convertir as CV
        try:
            m = CV.motor_word()
            return {"motor": m[0], "texto": m[1]}
        except Exception as ex:
            return {"motor": "basico", "texto": str(ex)}

    def convertir(self, rutas, papel="Carta", margen=5):
        import convertir as CV
        import config
        rutas = [r for r in rutas if os.path.isfile(r)]
        if not rutas:
            return {"error": "Agrega al menos un archivo."}
        papel = papel if papel in CV.PAPELES else "real"
        cfg = config.cargar()
        cfg["conv_papel"], cfg["conv_margen"] = papel if papel != "real" else "Tamaño de la imagen", int(margen or 0)
        try:
            config.guardar(cfg)
        except Exception:
            pass

        def avance(k, total, nombre):
            self._js(f"Convertir.avance({k},{total},{json.dumps(nombre or '')})")
        try:
            doc, avisos = CV.convertir_lista(rutas, papel, int(margen or 0), avance)
        except Exception as ex:
            return {"error": f"No se pudo convertir: {ex}"}
        if not len(doc):
            return {"error": "No se pudo convertir ningún archivo.", "avisos": avisos}
        try:
            import estadisticas
            estadisticas.sumar(convertidos=1)
        except Exception:
            pass
        nombre = (os.path.splitext(os.path.basename(rutas[0]))[0] if len(rutas) == 1 else "Convertido") + ".pdf"
        info = self._nuevo_doc(self._de_bytes(doc.tobytes(garbage=3, deflate=True)), nombre)
        doc.close()
        info["avisos"] = avisos
        return info

    def foto_vista(self, ruta, recortar=True, filtro="Mejorado", giro=0):
        """La foto ya recortada, enderezada y con filtro (chica, para la tarjeta)."""
        import io
        import papeleria as P
        try:
            im = P.procesar_foto(ruta, bool(recortar), filtro if filtro in P.FILTROS else "Mejorado", int(giro) % 360,
                                 max_lado=900)
            im.thumbnail((420, 520))
            buf = io.BytesIO()
            im.convert("RGB").save(buf, "JPEG", quality=78)
            return {"url": "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode(),
                    "w": im.width, "h": im.height}
        except Exception as ex:
            return {"error": str(ex)}

    def fotos_crear(self, elementos, papel="Carta"):
        import papeleria as P
        if not elementos:
            return {"error": "Agrega al menos una foto."}
        els = [{"ruta": e["ruta"], "giro": int(e.get("giro", 0)) % 360,
                "filtro": e.get("filtro") if e.get("filtro") in P.FILTROS else "Mejorado",
                "recortar": bool(e.get("recortar", True))} for e in elementos]
        papel = papel if papel in P.PAPEL_FOTOS else "Carta"
        try:
            doc = P.fotos_a_pdf(els, papel=papel, progreso=lambda k, t: self._js(f"Herr.progreso({k},{t})"))
        except Exception as ex:
            return {"error": f"No se pudo crear el PDF: {ex}"}
        try:
            import estadisticas
            estadisticas.sumar(convertidos=1)
        except Exception:
            pass
        info = self._nuevo_doc(self._de_bytes(doc.tobytes(garbage=3, deflate=True)), "Fotos.pdf")
        doc.close()
        return info

    # ---------------- imprimir varios (beta 4)
    def elegir_para_imprimir(self):
        import webview
        clase = getattr(getattr(webview, "FileDialog", None), "OPEN", None) or webview.OPEN_DIALOG
        res = self._ventana.create_file_dialog(
            clase, allow_multiple=True,
            file_types=("PDF Word y fotos (*.pdf;*.docx;*.doc;*.rtf;*.odt;*.txt;*.jpg;*.jpeg;*.png;*.heic;*.webp;*.bmp)",
                        "Todos (*.*)"))
        return [self.info_para_imprimir(r) for r in (res or [])]

    def info_para_imprimir(self, ruta):
        ext = os.path.splitext(ruta)[1].lower()
        tipo = "pdf" if ext == ".pdf" else ("foto" if ext in (".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp", ".bmp",
                                                             ".tif", ".tiff", ".gif") else "word")
        info = {"ruta": ruta, "nombre": os.path.basename(ruta), "tipo": tipo, "carpeta": os.path.dirname(ruta)}
        if tipo == "foto":
            info["paginas"] = 1
        if tipo == "pdf":
            info.update({k: v for k, v in self.info_archivo(ruta).items() if k in ("paginas", "mini", "error")})
        return info

    def imprimir_varios(self, rutas, o, js="Varios"):
        import copy
        import pymupdf
        import config
        import pdf_impresion as imp
        if not o.get("impresora"):
            return {"error": "Elige una impresora."}
        if not rutas:
            return {"error": "Agrega archivos."}
        cfg = config.cargar()
        self._ajustes_modulos(cfg)
        sens = "cualquiera" if cfg.get("sensibilidad_color") == "cualquiera" else "detalles"
        falso = Documento(None, doc=pymupdf.open(), nombre="varios")
        falso.doc.new_page()
        base = self._opciones(falso, dict(o, paginas="todas", color="color" if o.get("color") == "auto" else o.get("color")))
        auto = o.get("color") == "auto"
        if base.duplex == "manual":
            base.duplex = "no"
        base.version_doc = None                            # 11.8: aquí no se guarda copia (cada archivo es otro)
        sin_rebaja = set(o.get("sin_rebaja") or [])        # archivos que se dejan con toda su tinta

        # b11.3: «destinos» = impresora de cada archivo (repartir); cada impresora trabaja en su propio hilo
        destinos = o.get("destinos") or []
        colores = o.get("colores") or {}
        hojas = o.get("hojas") or []                       # 11.0.6: qué hojas de cada archivo («» = todas)
        grupos = {}
        for k in range(len(rutas)):
            nombre = destinos[k] if k < len(destinos) and destinos[k] else base.impresora
            grupos.setdefault(nombre, []).append(k)
        cuenta = {"hechos": 0, "errores": [], "faltan": len(grupos)}
        candado = threading.Lock()

        def tarea(impresora, indices):
            from convertir import abrir_como_pdf as _abrir_como_pdf
            forma_de = imp.forma_de
            import estadisticas
            import papeleria
            for k in indices:
                ruta = rutas[k]
                self._js(f"{js}.estado({k}, 'mandando')")
                try:
                    doc = _abrir_como_pdf(ruta)
                    op = copy.copy(base)
                    op.impresora = impresora
                    op.pagina_actual = 0
                    if k in sin_rebaja:
                        op.ahorro_tinta, op.rebaja_tinta = False, 0.0
                    txt = str(hojas[k] if k < len(hojas) and hojas[k] else "").strip()
                    if txt:
                        import pdf_core
                        pdf_core.parsear_rangos(txt, len(doc))       # avisa si no cuadra con este archivo
                        op.rango, op.rango_texto = "personalizado", txt
                    modo = colores.get(impresora)          # 11.7: cada impresora del reparto con su color
                    if modo in ("color", "bn"):
                        op.modo_color, op.grises = modo, modo == "bn"
                    if modo == "auto" or (auto and modo not in ("color", "bn")):
                        op.modo_color, op.grises = "auto", False
                        op.auto_bn = {i for i, pg in enumerate(doc) if not papeleria.analizar_pagina(pg, sens)["color"]}
                    trabajo = imp.armar_trabajo(doc, op)
                    imp.imprimir_windows(trabajo, op, titulo=os.path.basename(ruta), devmode_base=self._devmodes.get(impresora),
                                         progreso=lambda i, t, k=k: self._js(f"{js}.avance({k},{i},{t})"))
                    n = len(trabajo)
                    bn = sum(1 for i in range(n) if imp.hoja_gris(op, i) or imp.solo_bn(op.impresora))
                    estadisticas.registrar_impresion(os.path.basename(ruta), op.impresora, (n - bn) * op.copias,
                                                     bn * op.copias, op.copias, "Varios · " + forma_de(op))
                    trabajo.close()
                    doc.close()
                    with candado:
                        cuenta["hechos"] += 1
                    self._js(f"{js}.estado({k}, 'ok', {json.dumps(_pl(n, 'hoja'))})")
                except Exception as ex:
                    with candado:
                        cuenta["errores"].append(os.path.basename(ruta))
                    self._js(f"{js}.estado({k}, 'error', {json.dumps(str(ex))})")
            with candado:
                cuenta["faltan"] -= 1
                ultimo = cuenta["faltan"] == 0
            if ultimo:
                self._js(f"{js}.fin({cuenta['hechos']}, {len(cuenta['errores'])})")
        for impresora, indices in grupos.items():
            threading.Thread(target=tarea, args=(impresora, indices), daemon=True).start()
        self._ultima = ("varios", list(rutas), dict(o))
        return {"ok": True}

    def guardar_impresion_pdf(self, i):
        import webview
        import pdf_impresion as imp
        d = self._docs.get(int(i))
        if d is None or getattr(d, "_trabajo", None) is None:
            return {"error": "Espera a que termine de prepararse."}
        op, trabajo = d._trabajo
        base = os.path.splitext(d.nombre)[0] + "_imprimir.pdf"
        tipo = getattr(getattr(webview, "FileDialog", None), "SAVE", None) or webview.SAVE_DIALOG
        res = self._ventana.create_file_dialog(tipo, save_filename=base, file_types=("PDF (*.pdf)",))
        if not res:
            return {"cancelado": True}
        ruta = res if isinstance(res, str) else res[0]
        if not ruta.lower().endswith(".pdf"):
            ruta += ".pdf"
        with self._lock:
            imp.guardar_trabajo(imp.version_para_guardar(trabajo, op), ruta)
        return {"ok": True, "ruta": ruta, "nombre": os.path.basename(ruta)}

    # ---------------- 11.0: tarea pedida desde el clic derecho del ícono (lista de saltos de Windows)
    def tarea_inicial(self):
        t, self._tarea_inicial = getattr(self, "_tarea_inicial", None), None
        return t

    # ---------------- la beta
    def listo(self):
        """La página ya se ve: se anota cuánto tardó en abrir (para comparar con la 9.x)."""
        try:
            import arranque
            inicio = arranque._creacion_proceso() or T0
            total = time.time() - inicio
            import instalador
            arranque.guardar(instalador.VERSION, total, "web")
            self._t_abrir = total
        except Exception:
            self._t_abrir = time.time() - T0
        def saltos():                      # 11.0: el clic derecho del ícono abre los paneles de esta ventana
            _hilo_bajo()
            try:
                import config
                import instalador
                import windows11
                if instalador.es_windows() and instalador.corriendo_instalado():
                    windows11.lista_saltos(instalador.DESTINO, con_recientes=not config.cargar().get("modo_discreto"))
            except Exception:
                pass
        threading.Timer(60.0, saltos).start()
        def rastros():                     # como la 9.x: borra lo viejo de los clientes (miniaturas, recientes…)
            _hilo_bajo()
            try:
                import config
                import seguridad
                dias = int(config.cargar().get("rastros_dias", 7) or 0)
                if dias:
                    seguridad.limpiar_rastros(dias)
            except Exception:
                pass
        threading.Timer(45.0, rastros).start()             # 10.7.1: más tarde y con prioridad baja
        threading.Timer(90.0, limpiar_actualizaciones).start()
        return round(self._t_abrir, 2)

    # ---------------- 11.0.8: forzar la tarjeta de video (experimental)
    def gpu_probar(self):
        """Se abre otra vez con la tarjeta forzada, a prueba: si no se confirma en 20 s, se quita sola."""
        import config
        cfg = config.cargar()
        cfg["web_forzar_gpu"] = "prueba"
        cfg.pop("_gpu_prueba_iniciada", None)
        config.guardar(cfg)
        return self.reabrir()

    def gpu_confirmar(self):
        """La prueba salió bien: se queda forzada."""
        import config
        cfg = config.cargar()
        cfg["web_forzar_gpu"] = True
        cfg.pop("_gpu_prueba_iniciada", None)
        config.guardar(cfg)
        return True

    def gpu_revertir(self, reabrir=True):
        """Se ve mal (o no contestaron a tiempo): se quita y se vuelve a abrir como antes."""
        import config
        cfg = config.cargar()
        cfg["web_forzar_gpu"] = False
        cfg.pop("_gpu_prueba_iniciada", None)
        config.guardar(cfg)
        if reabrir:
            self.reabrir()
        return True

    def pantalla_completa(self):
        """11.0.9: F11 entra y sale de pantalla completa (tapa también la barra de tareas)."""
        try:
            self._ventana.toggle_fullscreen()
        except Exception as ex:
            return {"error": str(ex)}
        self._completa = not getattr(self, "_completa", False)
        return {"completa": self._completa}

    def reabrir(self):
        """Cierra esta ventana y abre otra (para que Edge tome las opciones nuevas)."""
        import instalador

        def fin():
            time.sleep(0.4)
            try:
                if getattr(self, "_servidor", None):
                    self._servidor.cerrar()
            except Exception:
                pass
            args = ["--esperar-puerto"]
            if instalador.es_exe():
                instalador.lanzar([sys.executable] + args)
            else:
                instalador.lanzar([sys.executable, os.path.abspath(__file__)] + args)
            self._salir_todo = True                  # que «quedarse lista» no la esconda
            try:
                self._ventana.destroy()
            except Exception:
                pass
            time.sleep(1.0)
            os._exit(0)
        if self.hay_cambios():
            return {"error": "Guarda o cierra los documentos con cambios antes de volver a abrir."}
        threading.Thread(target=fin, daemon=True).start()
        return {"ok": True}

    def arranque_detalle(self):
        """10.7.1: los momentos del arranque en segundos de época (el navegador pone los suyos)."""
        try:
            import arranque
            proceso = arranque._creacion_proceso() or T0
        except Exception:
            proceso = T0
        return {"proceso": proceso, "python": T0, "ventana": FASES.get("ventana"), "cargada": FASES.get("cargada")}

    def guardar_diagnostico(self, js):
        """10.7.1: guarda el diagnóstico de los últimos 5 arranques en el perfil."""
        try:
            ruta = os.path.join(PERFIL, "diagnostico_arranque.json")
            lista = []
            if os.path.exists(ruta):
                with open(ruta, encoding="utf-8") as f:
                    lista = json.load(f)
            import instalador
            lista = (lista + [{"version": instalador.VERSION, "fecha": time.strftime("%Y-%m-%d %H:%M"),
                               "python": self.arranque_detalle(), "navegador": js}])[-5:]
            with open(ruta, "w", encoding="utf-8") as f:
                json.dump(lista, f, ensure_ascii=False, indent=1)
        except Exception:
            pass
        return True

    def video(self):
        t = tarjetas_video()
        return {"tarjetas": t, "dedicada": tarjeta_dedicada(t)}

    def memoria(self):
        """MB usados: este programa y los procesos de Edge (WebView2) que dibujan la ventana."""
        return memoria_mb()

    def instalar(self):
        import instalador
        try:
            instalador.instalar(escritorio=True)
            return {"ok": True}
        except Exception as ex:
            return {"ok": False, "error": str(ex)}

    def estado_instalacion(self):
        import instalador
        return {"exe": instalador.es_exe(), "instalada": instalador.corriendo_instalado(),
                "windows": instalador.es_windows()}


# ====================================================================== memoria (Windows)
def velocidad_9x():
    """El promedio de arranque de la 9.x en esta computadora (de su registro), para comparar."""
    try:
        import re
        import arranque
        ruta = os.path.join(PERFIL_9, "arranque.log")
        if not os.path.exists(ruta):
            return None
        tiempos = []
        with open(ruta, encoding="utf-8", errors="ignore") as f:
            for linea in f.readlines()[-80:]:
                m = re.search(r"total ([\d.]+) s", linea)
                if m and arranque._fue_normal(linea):
                    tiempos.append(float(m.group(1)))
        t = tiempos[-20:]
        return round(sum(t) / len(t), 2) if t else None
    except Exception:
        return None


def memoria_mb():
    if not sys.platform.startswith("win"):
        try:
            import resource
            return {"programa": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024), "edge": 0}
        except Exception:
            return {"programa": 0, "edge": 0}
    import ctypes
    from ctypes import wintypes
    k32, psapi = ctypes.windll.kernel32, ctypes.windll.psapi

    class PROCESSENTRY32(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                    ("th32DefaultHeapID", ctypes.c_void_p), ("th32ModuleID", wintypes.DWORD),
                    ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
                    ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD),
                    ("szExeFile", ctypes.c_char * 260)]

    class PMC(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                    ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t),
                    ("PrivateUsage", ctypes.c_size_t)]

    def privada(pid):
        h = k32.OpenProcess(0x1000 | 0x0010, False, pid)        # QUERY_LIMITED_INFORMATION | VM_READ
        if not h:
            return 0
        try:
            m = PMC()
            m.cb = ctypes.sizeof(m)
            if psapi.GetProcessMemoryInfo(h, ctypes.byref(m), m.cb):
                return m.PrivateUsage
            return 0
        finally:
            k32.CloseHandle(h)
    try:
        snap = k32.CreateToolhelp32Snapshot(0x2, 0)
        hijos, e = {}, PROCESSENTRY32()
        e.dwSize = ctypes.sizeof(e)
        ok = k32.Process32First(snap, ctypes.byref(e))
        while ok:
            hijos.setdefault(e.th32ParentProcessID, []).append(e.th32ProcessID)
            ok = k32.Process32Next(snap, ctypes.byref(e))
        k32.CloseHandle(snap)
        yo = os.getpid()
        pend, vistos = list(hijos.get(yo, [])), set()
        while pend:
            p = pend.pop()
            if p in vistos:
                continue
            vistos.add(p)
            pend += hijos.get(p, [])
        edge = sum(privada(p) for p in vistos)
        return {"programa": round(privada(yo) / 1e6), "edge": round(edge / 1e6)}
    except Exception:
        return {"programa": round(privada(os.getpid()) / 1e6), "edge": 0}


# ====================================================================== tarjeta de video (10.2)
_CLASE_VIDEO = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
_MARCAS_DEDICADAS = ("nvidia", "geforce", "quadro", "radeon", "amd", "ati ", "firepro", "intel(r) arc", "intel arc")


def _maximizada():
    """11.0: «Abrir la ventana maximizada» (Configuración › Vista y accesibilidad)."""
    try:
        import config
        return bool(config.cargar().get("abrir_maximizado"))
    except Exception:
        return False


def limpiar_actualizaciones():
    """10.6.2: borra lo que dejaron las actualizaciones (antes solo lo ofrecía el modo clásico): los .exe
    bajados, las carpetas de versiones anteriores y los restos de una instalación a medias. Solo corre
    desde la copia instalada, y nunca toca la versión en uso."""
    _hilo_bajo()
    try:
        import re
        import shutil
        import actualizar
        import config
        import instalador
        if not (instalador.es_windows() and instalador.corriendo_instalado()):
            return
        base = os.path.dirname(actualizar.carpeta_trabajo("0"))
        if os.path.isdir(base):
            for n in os.listdir(base):
                ruta = os.path.join(base, n)
                m = re.match(r"v(\d+(?:\.\d+)*)$", n)
                if m and actualizar._num(m.group(1)) <= actualizar._num(instalador.VERSION):
                    shutil.rmtree(ruta, ignore_errors=True)     # la del .exe ya instalado tampoco se necesita
        interna = os.path.join(instalador.CARPETA, "_internal")
        for resto in (interna + ".vieja", interna + ".nueva"):
            shutil.rmtree(resto, ignore_errors=True)
        cfg = config.cargar()
        info = cfg.pop("limpiar_tras_actualizar", None)          # aviso pendiente del modo clásico
        if info is not None:
            zip_ = info.get("zip") if isinstance(info, dict) else ""
            if zip_ and os.path.isfile(zip_):
                try:
                    os.remove(zip_)
                except OSError:
                    pass
            config.guardar(cfg)
    except Exception:
        pass


def tarjetas_video():
    """Las tarjetas de video que Windows tiene instaladas (del registro: no tarda nada)."""
    if not sys.platform.startswith("win"):
        return []
    import winreg
    res = []
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, _CLASE_VIDEO) as k:
            i = 0
            while True:
                try:
                    sub = winreg.EnumKey(k, i)
                except OSError:
                    break
                i += 1
                try:
                    with winreg.OpenKey(k, sub) as s:
                        nombre = str(winreg.QueryValueEx(s, "DriverDesc")[0])
                except OSError:
                    continue
                n = nombre.lower()
                if any(x in n for x in ("basic", "remote", "virtual", "indirect", "parsec", "citrix", "vmware")):
                    continue
                if nombre not in res:
                    res.append(nombre)
    except OSError:
        pass
    return res


def tarjeta_dedicada(tarjetas=None):
    for t in tarjetas if tarjetas is not None else tarjetas_video():
        if any(m in t.lower() for m in _MARCAS_DEDICADAS):
            return t
    return None


def preferir_tarjeta_dedicada():
    """Pide a Windows y a Edge (WebView2) que dibujen con la tarjeta de video «de alto rendimiento».
    · Edge: la opción --force_high_performance_gpu.
    · Windows: Configuración › Pantalla › Gráficos guarda «Alto rendimiento» por programa; se pone para este
      .exe y para msedgewebview2.exe (que es quien dibuja la ventana).
    Solo cambia algo en equipos con dos tarjetas; si el monitor está conectado a la salida de la placa
    (video Intel), Windows sigue dibujando con esa: hay que conectar el cable a la tarjeta dedicada."""
    import glob
    args = os.environ.get("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS", "")
    if "force_high_performance_gpu" not in args:
        os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = (args + " --force_high_performance_gpu").strip()
    if not sys.platform.startswith("win"):
        return
    try:
        import winreg
        exes = [sys.executable]
        for base in (os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), os.environ.get("ProgramFiles", r"C:\Program Files"),
                     os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft")):
            exes += glob.glob(os.path.join(base, "Microsoft", "EdgeWebView", "Application", "*", "msedgewebview2.exe"))
            exes += glob.glob(os.path.join(base, "EdgeWebView", "Application", "*", "msedgewebview2.exe"))
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\DirectX\UserGpuPreferences") as k:
            for exe in exes:
                try:
                    actual = winreg.QueryValueEx(k, exe)[0]
                except OSError:
                    actual = ""
                if "GpuPreference=2" not in str(actual):
                    winreg.SetValueEx(k, exe, 0, winreg.REG_SZ, "GpuPreference=2;")
    except Exception:
        pass


def edge_ligero():
    """11.0.2: Edge (WebView2) sin los servicios de fondo que trae para el navegador y que aquí no sirven
    (traducir, sincronizar, buscar actualizaciones de componentes, reportes, SmartScreen de páginas…).
    La ventana solo abre archivos locales: menos procesos y trabajo al arrancar, y menos memoria."""
    extra = ["--disable-background-networking", "--disable-component-update", "--disable-sync",
             "--disable-domain-reliability", "--disable-client-side-phishing-detection", "--disable-breakpad",
             "--no-first-run", "--disable-default-apps",
             "--disable-features=Translate,msEdgeTranslate,OptimizationHints,MediaRouter,AutofillServerCommunication,"
             "msSmartScreenProtection,msEdgeShoppingAssistant,SpareRendererForSitePerProcess"]
    args = os.environ.get("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS", "")
    if "--disable-features" in args:                        # solo puede haber uno: no se toca si ya hay
        extra = [e for e in extra if not e.startswith("--disable-features")]
    os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = " ".join([args] + [e for e in extra if e not in args]).strip()


def pagina_sin_cache():
    """11.0.4: la ventana se sirve siempre en la misma dirección (127.0.0.1:42001) con un perfil de Edge que se
    guarda entre usos; Edge se quedaba con la página de una versión anterior en su caché y, tras actualizar,
    se veía la ventana vieja (por ejemplo «Abrir el modo clásico» en la 11). Ahora: 1) cada archivo de la
    página se manda con «Cache-Control: no-cache» (Edge pregunta si cambió; si no, usa su copia: es igual de
    rápido); 2) al cambiar de versión se borra la caché de Edge una vez."""
    try:
        import webview.http as wh
        bottle = wh.bottle
        original = bottle.static_file
        if not getattr(original, "_lagoma", False):
            def static_file(*a, **k):
                r = original(*a, **k)
                try:
                    r.set_header("Cache-Control", "no-cache")
                except Exception:
                    pass
                return r
            static_file._lagoma = True
            bottle.static_file = static_file
    except Exception:
        pass
    try:
        import shutil
        import config
        import instalador
        cfg = config.cargar()
        if cfg.get("web_cache_version") != instalador.VERSION:
            base = os.path.join(PERFIL, "webview", "EBWebView", "Default")
            for n in ("Cache", "Code Cache", os.path.join("Service Worker", "CacheStorage")):
                shutil.rmtree(os.path.join(base, n), ignore_errors=True)
            shutil.rmtree(os.path.join(PERFIL, "webview", "EBWebView", "GrShaderCache"), ignore_errors=True)
            cfg["web_cache_version"] = instalador.VERSION
            config.guardar(cfg)
    except Exception:
        pass


def _prioridad_arranque():
    """11.0.2: los primeros segundos el programa va con prioridad «superior a la normal» para abrir antes
    aunque Windows o el antivirus estén ocupados; después vuelve a la normal."""
    if not sys.platform.startswith("win"):
        return
    try:
        import ctypes
        k32 = ctypes.windll.kernel32
        yo = k32.GetCurrentProcess()
        k32.SetPriorityClass(yo, 0x8000)                    # ABOVE_NORMAL_PRIORITY_CLASS
        threading.Timer(20.0, lambda: k32.SetPriorityClass(k32.GetCurrentProcess(), 0x20)).start()   # NORMAL
    except Exception:
        pass


# ====================================================================== arranque
def _webview2_instalado():
    if not sys.platform.startswith("win"):
        return True
    try:
        import winreg
        for raiz, ruta in ((winreg.HKEY_LOCAL_MACHINE,
                            r"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"),
                           (winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}")):
            try:
                with winreg.OpenKey(raiz, ruta) as k:
                    v = winreg.QueryValueEx(k, "pv")[0]
                    if v and v != "0.0.0.0":
                        return True
            except OSError:
                continue
    except Exception:
        return True
    return False


def _desinstalar_desde_windows():
    """11.0: «Desinstalar» desde Configuración de Windows › Aplicaciones (antes usaba la ventana clásica)."""
    import ctypes
    import instalador
    titulo = "Lector PDF La Goma"
    r = ctypes.windll.user32.MessageBoxW(None, "¿Quitar Lector PDF La Goma de esta computadora?\n\n"
                                         "Se borran el programa, sus accesos directos y su registro. "
                                         "Tus PDF y documentos no se tocan.", titulo, 0x24)
    if r != 6:
        return
    try:
        instalador.cerrar_otras_ventanas()
    except Exception:
        pass
    try:
        instalador.inicio_con_windows(False)
    except Exception:
        pass
    try:
        instalador.desinstalar()
        ctypes.windll.user32.MessageBoxW(None, "Listo: Lector PDF La Goma se quitó de esta computadora.", titulo, 0x40)
    except Exception as ex:
        ctypes.windll.user32.MessageBoxW(None, f"No se pudo desinstalar:\n{ex}", titulo, 0x10)


def main():
    if "--ventana-impresora" in sys.argv:                 # 11.6: solo la ventana del controlador de la impresora
        import ventana_impresora
        ventana_impresora.proceso(sys.argv[sys.argv.index("--ventana-impresora") + 1])
        return
    _migrar_perfil()
    if "--desinstalar" in sys.argv:
        if sys.platform.startswith("win"):
            _desinstalar_desde_windows()
        return
    if sys.platform.startswith("win"):
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("LaGoma.LectorPDF")
        except Exception:
            pass
    import instancia
    import instalador
    rutas = [os.path.abspath(a) for a in sys.argv[1:] if os.path.isfile(a)]
    # 11.0: desde el clic derecho del ícono («Imprimir un archivo…», «Juntar PDF»…): se abre su panel
    tareas_pedidas = [a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--tarea=")][:1]
    segundo_plano = "--segundo-plano" in sys.argv          # al prender Windows («quedarse lista»)
    actualizando = "--actualizar" in sys.argv
    puerto = instancia.reservar()
    if puerto is None and "--esperar-puerto" in sys.argv:     # 11.0.8: «volver a abrir»: la anterior se está cerrando
        for _ in range(30):
            time.sleep(0.25)
            puerto = instancia.reservar()
            if puerto is not None:
                break
        time.sleep(1.5)            # que terminen de cerrarse los procesos de Edge de la anterior (comparten perfil)
    if puerto is None:
        abierta = instancia.version_abierta()
        if abierta == instalador.VERSION and instancia.enviar_a_existente(
                rutas + ["lagoma:tarea:" + t for t in tareas_pedidas], instalador.VERSION):
            return                                          # ya estaba abierta: los archivos se abren allá
        if abierta is not None and abierta != instalador.VERSION:
            # hay abierta otra versión (la 9.x vieja, quizá escondida en segundo plano): hay que cerrarla
            if not (actualizando or segundo_plano):
                import ctypes
                r = ctypes.windll.user32.MessageBoxW(
                    None, f"Hay una ventana de Lector PDF La Goma de otra versión abierta ({abierta}).\n\n"
                          f"Para usar la versión {instalador.VERSION} hay que cerrarla.\n"
                          "¿Cerrarla ahora? (si tenía cambios sin guardar, se perderán)",
                    "Lector PDF La Goma", 0x24)
                if r != 6:
                    return
            instalador.cerrar_otras_ventanas()
            time.sleep(0.8)
            puerto = instancia.reservar()
    if instalador.es_windows() and instalador.es_exe() and not instalador.corriendo_instalado():
        instalada = instalador.version_instalada()
        if instalada and instalada != instalador.VERSION:
            # el .exe nuevo (bajado por la actualización o a mano) reemplaza a la copia instalada
            try:
                instalador.instalar(escritorio=True)
                if puerto is not None:
                    puerto.close()
                instalador.lanzar_instalado([a for a in sys.argv[1:] if a != "--actualizar"] + ["--actualizado"])
                return
            except Exception as ex:
                import ctypes
                ctypes.windll.user32.MessageBoxW(None, f"No se pudo actualizar la versión instalada:\n{ex}",
                                                 "Lector PDF La Goma", 0x10)
        elif instalada == instalador.VERSION and os.path.exists(instalador.DESTINO):
            # la copia de un solo archivo pasa a la instalada «en carpeta» (abre más rápido)
            if puerto is not None:
                puerto.close()
            instalador.lanzar_instalado([a for a in sys.argv[1:] if a != "--actualizar"])
            return
    if not _webview2_instalado():
        import ctypes
        if puerto is not None:
            puerto.close()
        if not segundo_plano:                    # 11.0: ya no hay modo clásico de respaldo
            r = ctypes.windll.user32.MessageBoxW(
                None, "Lector PDF La Goma necesita el componente gratuito «Microsoft Edge WebView2 Runtime», "
                      "que normalmente ya viene en Windows 10 y 11.\n\n¿Abrir la página de Microsoft para bajarlo? "
                      "Después de instalarlo, vuelve a abrir el programa.", "Lector PDF La Goma", 0x44)
            if r == 6:
                import webbrowser
                webbrowser.open("https://developer.microsoft.com/microsoft-edge/webview2/")
        return
    if not segundo_plano:
        _prioridad_arranque()
    try:
        import config
        if config.cargar().get("web_gpu_alta", True):
            preferir_tarjeta_dedicada()
    except Exception:
        pass
    edge_ligero()
    try:                                                   # 11.0.8: forzar la tarjeta de video (experimental)
        import config
        cfg_g = config.cargar()
        if cfg_g.get("web_forzar_gpu") == "prueba" and cfg_g.get("_gpu_prueba_iniciada"):
            # la prueba anterior no llegó a confirmarse (se trabó o se cerró): se quita sola
            cfg_g["web_forzar_gpu"] = False
            cfg_g.pop("_gpu_prueba_iniciada", None)
            config.guardar(cfg_g)
        elif cfg_g.get("web_forzar_gpu") in (True, "prueba"):
            if cfg_g.get("web_forzar_gpu") == "prueba":
                cfg_g["_gpu_prueba_iniciada"] = True
                config.guardar(cfg_g)
            a = os.environ.get("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS", "")
            if "--ignore-gpu-blocklist" not in a:
                os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = (a + " --ignore-gpu-blocklist").strip()
    except Exception:
        pass
    import webview
    pagina_sin_cache()
    api = Api()
    api._paginas = ServidorPaginas(api)
    api._paginas.iniciar()
    ventana = webview.create_window(
        "Lector PDF La Goma", url=os.path.join(BASE, "web", "index.html"), js_api=api,
        width=1360, height=860, min_size=(980, 640), background_color="#FBF4EA", text_select=False,
        hidden=segundo_plano, maximized=_maximizada())
    api._ventana = ventana
    api._tarea_inicial = tareas_pedidas[0] if tareas_pedidas else None
    api._en_reposo = segundo_plano
    api._actualizado = "--actualizado" in sys.argv

    def recibir(rs):
        if getattr(api, "_en_reposo", False):            # b12: estaba lista en segundo plano → aparece al instante
            api._en_reposo = False
            try:
                ventana.show()
                if _maximizada():                       # 11.0.9: «restore» le quitaba lo maximizado
                    ventana.maximize()
                else:
                    ventana.restore()
            except Exception:
                pass
            try:
                ventana.evaluate_js("window.despertar && window.despertar()")
            except Exception:
                pass
        tareas = [r[len("lagoma:tarea:"):] for r in rs if r.startswith("lagoma:tarea:")]
        rs = [r for r in rs if not r.startswith("lagoma:")]
        if rs:
            ventana.evaluate_js(f"window.abrirRutas && window.abrirRutas({json.dumps(rs)})")
        for t in tareas[:1]:                             # 11.0: clic derecho del ícono con la ventana ya abierta
            ventana.evaluate_js(f"window.hacerTarea && window.hacerTarea({json.dumps(t)})")
    if puerto is not None:
        def salir_para_actualizar():                       # 10.7.2: la versión nueva pide cerrar esta
            def fin():
                api._salir_todo = True                   # 11.0.8: que «quedarse lista» no la esconda
                try:
                    servidor.cerrar()
                except Exception:
                    pass
                try:
                    ventana.destroy()
                except Exception:
                    pass
                time.sleep(1.5)
                os._exit(0)
            threading.Thread(target=fin, daemon=True).start()
        servidor = instancia.Servidor(recibir, instalador.VERSION, sock=puerto, al_salir=salir_para_actualizar)
        api._servidor = servidor

    def al_cargar():
        FASES["cargada"] = time.time()
        if not segundo_plano and _maximizada():           # 11.0.9: por si Windows no la abrió maximizada
            try:
                ventana.maximize()
            except Exception:
                pass
        try:
            ventana.dom  # noqa: B018  (inicializa)
            from webview.dom import DOMEventHandler

            def soltar(e):
                archivos = [f.get("pywebviewFullPath") for f in e.get("dataTransfer", {}).get("files", [])]
                archivos = [a for a in archivos if a]
                if archivos:
                    recibir(archivos)
            ventana.dom.document.events.drop += DOMEventHandler(soltar, True, True)
        except Exception:
            pass
        if rutas:
            recibir(rutas)
    ventana.events.loaded += al_cargar

    def al_cerrar():
        pend = [] if getattr(api, "_salir_todo", False) else api.hay_cambios()
        if pend:
            lista = "\n".join("• " + n for n in pend[:8])
            if not ventana.create_confirmation_dialog(
                    "Hay cambios sin guardar", f"Estos documentos tienen cambios sin guardar:\n{lista}\n\n"
                                                "¿Cerrar de todos modos? (Se perderán los cambios.)"):
                return False
        # b12: «quedarse lista en segundo plano»: se esconde y suelta los documentos en lugar de cerrarse
        try:
            import config
            c = config.cargar()
            residente = bool(c.get("web_residente", c.get("residente", False))) and puerto is not None
        except Exception:
            residente = False
        if residente and not getattr(api, "_salir_todo", False):
            # 11.0.7: este aviso de «cerrando» corre en el hilo de la ventana. Antes aquí se llamaba a evaluate_js,
            # que espera una respuesta que ese mismo hilo tiene que entregar: la ventana se quedaba congelada
            # (escondida) y al abrir el programa otra vez aparecía trabada. Ahora solo se esconde aquí; lo demás
            # se hace en otro hilo, cuando la ventana ya quedó libre.
            try:
                ventana.hide()
            except Exception:
                return True

            def dormir():
                time.sleep(0.3)
                api._a_reposo()
                try:
                    ventana.evaluate_js("window.aReposo && window.aReposo()")
                except Exception:
                    pass
            threading.Thread(target=dormir, daemon=True).start()
            return False
        return True
    try:
        ventana.events.closing += al_cerrar
    except Exception:
        pass
    FASES["ventana"] = time.time()
    webview.start(gui="edgechromium" if sys.platform.startswith("win") else None, private_mode=False,
                  storage_path=os.path.join(PERFIL, "webview"))


if __name__ == "__main__":
    import multiprocessing
    multiprocessing.freeze_support()
    main()

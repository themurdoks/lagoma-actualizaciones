"""
Preparar hojas para imprimir usando varios núcleos del procesador.

Antes cada hoja se convertía en imagen y se mandaba a la impresora, una por una: mientras se
convertía no se mandaba nada, y mientras se mandaba no se convertía nada. Ahora:
  · Unos procesos de ayuda (uno por núcleo, dejando uno libre) van convirtiendo las hojas
    siguientes mientras la anterior se manda a la impresora.
  · «Calidad justa»: una hoja escaneada a 200 ppp no gana nada convirtiéndola a 300; se convierte
    a la resolución que de verdad tiene (menos datos que mandar = la impresora empieza antes).
Si los procesos de ayuda no pueden arrancar, todo se hace como antes, en un solo núcleo.
"""
import os
import sys

import pymupdf

# Medido en la i5-3570 de la papelería: preparar una hoja tarda <0.1 s y arrancar los procesos de
# ayuda casi lo mismo que preparar 24 hojas. Solo conviene en trabajos grandes.
MIN_HOJAS_PARALELO = 30          # con menos hojas no vale la pena arrancar procesos de ayuda
ESPERA_PRIMERA = 20              # segundos máximos para que los procesos de ayuda entreguen la 1.ª hoja
ESPERA_HOJA = 120                # … y cada una de las siguientes
_DOC = None                      # el PDF abierto dentro de cada proceso de ayuda
_FALLO = False                   # si una vez no funcionaron, el resto de la sesión se usa un solo núcleo
AJUSTES = {"paralelo": True, "justo": True}    # Configuración › Rendimiento


def nucleos():
    """Procesos de ayuda: la mitad de los núcleos (máx. 3). Cada uno ocupa memoria, y en la papelería
    suele haber poca libre (Chrome y otros programas abiertos)."""
    n = os.cpu_count() or 2
    return max(1, min(n // 2, 3))


# ---------------------------------------------------------------- calidad justa
def dpi_justo(page, dpi, minimo=150):
    """Resolución a la que conviene convertir la hoja. Si es una hoja escaneada (una imagen que la
    cubre casi toda y sin texto), no tiene caso pasar de la resolución que trae la imagen."""
    try:
        if page.get_text("words"):
            return dpi
        area = abs(page.rect)
        if not area:
            return dpi
        mejor, cubierto = 0, 0.0
        for info in page.get_image_info():
            caja = pymupdf.Rect(info["bbox"]) & page.rect
            if caja.is_empty or caja.width < 1:
                continue
            cubierto += abs(caja)
            nativo = info.get("width", 0) / (caja.width / 72.0)
            mejor = max(mejor, nativo)
        if mejor and cubierto >= area * 0.8:
            return int(max(minimo, min(dpi, round(mejor))))
    except Exception:
        pass
    return dpi


def convertir_hoja(page, dpi, gris, girar, justo=True):
    """Devuelve (ancho, alto, modo, bytes) de la hoja lista para mandar (gris = 1 byte por punto)."""
    if justo:
        dpi = dpi_justo(page, dpi)
    m = pymupdf.Matrix(dpi / 72.0, dpi / 72.0)
    if girar:
        m = m.prerotate(-90)       # igual que girar la imagen 90° a la izquierda
    pix = page.get_pixmap(matrix=m, colorspace=pymupdf.csGRAY if gris else pymupdf.csRGB, alpha=False)
    return pix.width, pix.height, "L" if gris else "RGB", pix.samples


# ---------------------------------------------------------------- dentro de cada proceso de ayuda
def _iniciar(ruta):
    global _DOC
    _DOC = pymupdf.open(ruta)


def _tarea(p, dpi, gris, girar, justo):
    return (p,) + convertir_hoja(_DOC[p], dpi, gris, girar, justo)


# ---------------------------------------------------------------- en el programa
def _limpiar_viejos():
    """Borra archivos temporales de impresiones anteriores que hayan quedado (más de 1 hora)."""
    import glob
    import tempfile
    import time
    for r in glob.glob(os.path.join(tempfile.gettempdir(), "lagoma_imp_*.pdf")):
        try:
            if time.time() - os.path.getmtime(r) > 3600:
                os.remove(r)
        except OSError:
            pass


class Preparador:
    """Entrega las hojas convertidas EN ORDEN, con unas cuantas preparadas por adelantado.
    Uso:  with Preparador(trabajo, total_hojas) as prep:
              for p, ancho, alto, modo, datos in prep.hojas([(p, dpi, gris, girar), ...]): ..."""

    def __init__(self, trabajo, total_hojas, trabajadores=None, justo=None, forzar=None):
        self.trabajo = trabajo
        self.justo = AJUSTES.get("justo", True) if justo is None else justo
        self.pool = None
        self.paralelo = False
        n = trabajadores or nucleos()
        usar = forzar if forzar is not None else (n > 1 and total_hojas >= MIN_HOJAS_PARALELO and not _FALLO
                                                  and AJUSTES.get("paralelo", True))
        if usar:
            _limpiar_viejos()
            try:
                import multiprocessing as mp
                from concurrent.futures import ProcessPoolExecutor
                # el trabajo se pasa como archivo temporal (no por la «tubería» entre procesos: con un
                # PDF grande eso podía quedarse esperando si un proceso de ayuda no arrancaba)
                import tempfile
                fd, self._tmp = tempfile.mkstemp(prefix="lagoma_imp_", suffix=".pdf")
                with os.fdopen(fd, "wb") as f:
                    f.write(trabajo.tobytes())
                self.pool = ProcessPoolExecutor(max(1, min(n, total_hojas)), mp_context=mp.get_context("spawn"),
                                                initializer=_iniciar, initargs=(self._tmp,))
                self.paralelo = True
                self.trabajadores = max(1, min(n, total_hojas))
            except Exception:
                self.pool, self.paralelo = None, False

    def hojas(self, tareas):
        tareas = list(tareas)
        if self.paralelo:
            try:
                yield from self._en_paralelo(tareas)
                return
            except GeneratorExit:
                raise
            except Exception:
                global _FALLO
                _FALLO = True                        # algo falló con los procesos: se sigue en un núcleo
                self.cerrar(forzado=True)
                hechas = getattr(self, "_hechas", 0)
                tareas = tareas[hechas:]
        for p, dpi, gris, girar in tareas:
            yield (p,) + convertir_hoja(self.trabajo[p], dpi, gris, girar, self.justo)

    def _en_paralelo(self, tareas):
        from collections import deque
        ventana = self.trabajadores * 2              # hojas preparadas por adelantado (cuida la memoria)
        pendientes = deque()
        i = 0
        self._hechas = 0
        while i < len(tareas) or pendientes:
            while i < len(tareas) and len(pendientes) < ventana:
                p, dpi, gris, girar = tareas[i]
                pendientes.append(self.pool.submit(_tarea, p, dpi, gris, girar, self.justo))
                i += 1
            res = pendientes.popleft().result(timeout=ESPERA_PRIMERA if self._hechas == 0 else ESPERA_HOJA)
            self._hechas += 1
            yield res

    def cerrar(self, forzado=False):
        if self.pool is not None:
            procesos = list(getattr(self.pool, "_processes", {}).values()) if forzado else []
            try:
                self.pool.shutdown(wait=False, cancel_futures=True)
            except Exception:
                pass
            for pr in procesos:                      # procesos atorados: se cierran a la fuerza
                try:
                    pr.terminate()
                except Exception:
                    pass
            self.pool = None
        self.paralelo = False
        tmp, self._tmp = getattr(self, "_tmp", None), None
        if tmp:
            for _ in range(20):                      # Windows no deja borrar mientras un proceso lo tiene abierto
                try:
                    os.remove(tmp)
                    break
                except FileNotFoundError:
                    break
                except OSError:
                    if forzado:
                        break
                    import time
                    time.sleep(0.1)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.cerrar()

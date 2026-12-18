"""
Decoración de temporada del Inicio (estilo La Goma): cada mes su tema.

  • Una «lluvia» de unos segundos al abrir o al volver al Inicio (nieve, confeti, corazones…). Cae solo
    sobre el papel del fondo, nunca encima de botones ni textos, y luego se queda tranquilo.
  • Adornos fijos: guirnalda arriba del saludo, un detalle en el logo y, en diciembre, nieve acumulada
    en la orilla de las tarjetas y gorritos en sus iconos.
  • Bajo la fecha, un recordatorio de la temporada de venta (solo lo ve quien atiende).

Se apaga en Configuración → Apariencia, en el menú ⋯ o con Ctrl+K («decoración»). En modo discreto
no se muestra. Para probar otro mes: variable de entorno LECTOR_TEMPORADA=muertos (o navidad, amor…).
"""
import math
import os
import random
import time
import tkinter as tk

import ui_estilo as ui
from ui_estilo import C

TEMAS = {
    "reyes": dict(nombre="Día de Reyes", saludo="Feliz Día de Reyes",
                  linea="Temporada de Reyes: envolturas, moños y tarjetas",
                  lluvia=[("estrella", .55), ("confeti", .45)],
                  colores=["#E8B730", "#F2D06B", "#C99A1E", "#FFF4C2"], guirnalda=None, logo="corona"),
    "amor": dict(nombre="Amor y amistad", saludo="Feliz día del amor y la amistad",
                 linea="Temporada de tarjetas, cartas y regalos",
                 lluvia=[("corazon", 1)], colores=["#E8505B", "#F47FA0", "#D63A6A", "#FFB3C7"],
                 guirnalda="corazones", logo="corazon"),
    "primavera": dict(nombre="Primavera", saludo="¡Llegó la primavera!",
                      linea="Temporada de festivales de primavera: disfraces, papel crepé y foamy",
                      lluvia=[("petalo", 1)], colores=["#F7B6C8", "#FFFFFF", "#F48FB1", "#FCE4EC"], viento=True,
                      guirnalda="flores", logo="flor"),
    "nino": dict(nombre="Día del Niño", saludo="¡Feliz Día del Niño!",
                 linea="Temporada de Día del Niño: dulceros, globos y regalitos",
                 lluvia=[("globo", .45), ("confeti", .55)],
                 colores=["#E8505B", "#3B82D6", "#F2C230", "#2FA86B", "#9B5DE5"], guirnalda="banderines",
                 logo="globo"),
    "mamas": dict(nombre="Mamás y maestros", saludo="Felicidades, mamás y maestros",
                  linea="Temporada de tarjetas para mamá y para el maestro (10 y 15 de mayo)",
                  lluvia=[("petalo", .6), ("corazon", .4)], colores=["#F48FB1", "#E8505B", "#FFFFFF", "#F7B6C8"],
                  guirnalda=None, logo="clavel"),
    "papa": dict(nombre="Día del Padre", saludo="Feliz Día del Padre",
                 linea="Temporada de Día del Padre: tarjetas y regalos",
                 lluvia=[("corbata", .5), ("estrella", .5)], colores=["#3B82D6", "#1E2A4A", "#E8B730", "#6C8EBF"],
                 guirnalda=None, logo="corbata"),
    "vacaciones": dict(nombre="Vacaciones", saludo="¡Felices vacaciones!",
                       linea="Temporada de cursos de verano y manualidades",
                       lluvia=[("burbuja", .7), ("sol", .3)], colores=["#7CC6F2", "#F2C230", "#FFFFFF"],
                       guirnalda=None, logo="lentes"),
    "clases": dict(nombre="Regreso a clases", saludo="¡Regreso a clases!",
                   linea="Temporada de listas de útiles, forros y etiquetas",
                   lluvia=[("lapiz", .4), ("crayola", .4), ("clip", .2)],
                   colores=["#F2C230", "#E8505B", "#3B82D6", "#2FA86B", "#9B5DE5"], guirnalda=None, logo="birrete"),
    "patrias": dict(nombre="Fiestas patrias", saludo="¡Viva México!",
                    linea="Temporada patria: banderitas, papel picado y monografías",
                    lluvia=[("confeti", 1)], colores=["#1F8A4C", "#FFFFFF", "#D8303C"], guirnalda="picado",
                    picado=["#1F8A4C", "#FFFFFF", "#D8303C"], logo="tricolor"),
    "otono": dict(nombre="Otoño", saludo="Feliz otoño",
                  linea="Temporada de otoño: hojas de colores y manualidades",
                  lluvia=[("hoja", 1)], colores=["#D9822B", "#B5541C", "#E8B730", "#8C5A2B"], viento=True,
                  guirnalda=None, logo="calabaza"),
    "muertos": dict(nombre="Día de Muertos", saludo="Temporada de ofrendas",
                    linea="Temporada de calaveritas literarias y papel picado",
                    lluvia=[("petalo", 1)], colores=["#F39A1E", "#F5B82E", "#E8851A"], guirnalda="picado",
                    picado=["#E83E8C", "#F28C28", "#7B3FA0", "#F2C230", "#1FA7A0"], logo="calaverita"),
    "navidad": dict(nombre="Navidad", saludo="Felices fiestas",
                    linea="Temporada de posadas: papel de regalo, moños y tarjetas",
                    lluvia=[("nieve", 1)], colores=["#FFFFFF"], guirnalda="foquitos", logo="gorro", acumula=True),
}
POR_MES = {1: "reyes", 2: "amor", 3: "primavera", 4: "nino", 5: "mamas", 6: "papa", 7: "vacaciones",
           8: "clases", 9: "patrias", 10: "otono", 11: "muertos", 12: "navidad"}
DURA = 5.0               # segundos en que van saliendo cosas (luego cada una termina de caer y se acaba)
CUANTOS = 46
DESCANSO = 120           # si vuelves al Inicio antes de 2 min no vuelve a llover


def tema_de(fecha=None):
    forzado = os.environ.get("LECTOR_TEMPORADA", "").strip().lower()
    if forzado in TEMAS:
        return forzado
    if forzado in ("no", "ninguno", "0"):
        return None
    h = fecha or time.localtime()
    if h.tm_mon == 10 and h.tm_mday >= 25:              # los altares se ponen desde finales de octubre
        return "muertos"
    return POR_MES.get(h.tm_mon)


# ====================================================================== logo con su adorno
def logo_decorado(clave, alto=22):
    """PhotoImage del logo (goma) con el adorno del mes dibujado encima (a 4× y luego reducido)."""
    from PIL import Image, ImageDraw
    k = 4
    base = Image.open(ui.ruta_marca("goma.png")).convert("RGBA")
    h = round(alto * 1.25) * k
    base = base.resize((round(base.width * h / base.height), h), Image.LANCZOS)
    pad_t, pad_r = int(h * .6), int(h * .45)
    im = Image.new("RGBA", (base.width + pad_r, base.height + pad_t), (0, 0, 0, 0))
    im.paste(base, (0, pad_t), base)
    d = ImageDraw.Draw(im)
    W, H = im.size
    bx, by, bw, bh = 0, pad_t, base.width, base.height        # caja de la goma
    u = bh / 10

    def poli(pts, fill, outline=None, width=1):
        d.polygon([(int(x), int(y)) for x, y in pts], fill=fill, outline=outline, width=width)

    def circ(x, y, r, fill, outline=None, width=1):
        d.ellipse((x - r, y - r, x + r, y + r), fill=fill, outline=outline, width=width)

    def corazon(cx, cy, s, fill):
        circ(cx - s * .5, cy - s * .2, s * .55, fill)
        circ(cx + s * .5, cy - s * .2, s * .55, fill)
        poli([(cx - s * 1.02, cy), (cx + s * 1.02, cy), (cx, cy + s * 1.1)], fill)

    if clave == "gorro":
        x, y = bx + bw * .26, by + u * 1.6
        poli([(x - u * 3.6, y), (x + u * 3.6, y), (x + u * 3.2, y - u * 2.6), (x + u * 5.4, y - u * 4.6),
              (x + u * 1.2, y - u * 5.2), (x - u * 2.4, y - u * 3.4)], "#D8303C", "#A8232D", int(u * .3))
        d.rounded_rectangle((x - u * 4.2, y - u * 1.3, x + u * 4.2, y + u * 1.1), radius=int(u * 1.2), fill="#FFFFFF",
                            outline="#C9C9D2", width=int(u * .3))
        circ(x + u * 5.6, y - u * 4.7, u * 1.3, "#FFFFFF", "#C9C9D2", int(u * .3))
    elif clave == "corona":
        x, y = bx + bw * .3, by + u * .6
        poli([(x - u * 4, y), (x + u * 4, y), (x + u * 4.6, y - u * 5), (x + u * 2, y - u * 2.6), (x, y - u * 6),
              (x - u * 2, y - u * 2.6), (x - u * 4.6, y - u * 5)], "#E8B730", "#B8860B", int(u * .4))
        for cx in (x - u * 2.2, x, x + u * 2.2):
            circ(cx, y - u * 1.2, u * .7, "#D8303C")
    elif clave == "corazon":
        corazon(bx + bw + pad_r * .35, by - u * .4, u * 2.6, "#E8505B")
    elif clave == "flor":
        cx, cy = bx + bw + pad_r * .3, by - u * .5
        for a in range(5):
            circ(cx + math.cos(a * 1.257) * u * 1.8, cy + math.sin(a * 1.257) * u * 1.8, u * 1.5, "#F48FB1")
        circ(cx, cy, u * 1.2, "#F2C230")
    elif clave == "globo":
        cx, cy = bx + bw + pad_r * .45, by - u * 2.5
        d.line((cx, cy + u * 2.6, cx - u * 1.2, by + u * 4), fill="#5A5670", width=int(u * .35))
        d.ellipse((cx - u * 2, cy - u * 2.6, cx + u * 2, cy + u * 2.6), fill="#3B82D6")
        circ(cx - u * .7, cy - u * 1.1, u * .5, "#A9CCF5")
    elif clave == "clavel":
        cx, cy = bx + bw + pad_r * .3, by - u * .3
        d.line((cx, cy, cx - u * 1.5, by + u * 4), fill="#2FA86B", width=int(u * .6))
        for a in range(8):
            circ(cx + math.cos(a * .785) * u * 1.4, cy - u * .6 + math.sin(a * .785) * u * 1.1, u * 1.2, "#E8505B")
        circ(cx, cy - u * .6, u * 1, "#F47FA0")
    elif clave == "corbata":
        cx, cy = bx + bw + pad_r * .3, by + u * 1.2
        poli([(cx, cy), (cx - u * 3, cy - u * 2), (cx - u * 3, cy + u * 2)], "#1E2A4A")
        poli([(cx, cy), (cx + u * 3, cy - u * 2), (cx + u * 3, cy + u * 2)], "#1E2A4A")
        circ(cx, cy, u * .9, "#3B82D6")
    elif clave == "lentes":
        y = by + u * 3.2
        for cx in (bx + bw * .38, bx + bw * .64):
            d.rounded_rectangle((cx - u * 2.2, y - u * 1.5, cx + u * 2.2, y + u * 1.7), radius=int(u),
                                fill="#1E2340", outline="#111", width=int(u * .3))
        d.line((bx + bw * .38 + u * 2.2, y - u * .6, bx + bw * .64 - u * 2.2, y - u * .6), fill="#111",
               width=int(u * .5))
    elif clave == "birrete":
        x, y = bx + bw * .3, by + u * .4
        d.rectangle((x - u * 2.4, y - u * 2.2, x + u * 2.4, y + u * .4), fill="#1E2340")
        poli([(x - u * 5.2, y - u * 2.6), (x, y - u * 4.6), (x + u * 5.2, y - u * 2.6), (x, y - u * .8)], "#2B3157")
        d.line((x + u * .2, y - u * 2.6, x + u * 4.6, y - u * 1.2, x + u * 4.6, y + u * 1.6), fill="#F2C230",
               width=int(u * .45))
        circ(x + u * 4.6, y + u * 1.8, u * .6, "#F2C230")
    elif clave == "tricolor":
        cx, cy = bx + bw + pad_r * .3, by + bh * .75
        poli([(cx, cy), (cx - u * 2.6, cy - u * 1.6), (cx - u * 2.6, cy + u * 1.6)], "#1F8A4C")
        poli([(cx, cy), (cx + u * 2.6, cy - u * 1.6), (cx + u * 2.6, cy + u * 1.6)], "#D8303C")
        circ(cx, cy, u * .9, "#FFFFFF", "#BBBBBB")
    elif clave == "calabaza":
        cx, cy = bx + bw + pad_r * .35, by - u * .2
        for dx in (-1.2, 0, 1.2):
            d.ellipse((cx + dx * u - u * 1.6, cy - u * 1.8, cx + dx * u + u * 1.6, cy + u * 1.8), fill="#E8851A",
                      outline="#B5541C", width=int(u * .25))
        d.rectangle((cx - u * .3, cy - u * 2.8, cx + u * .3, cy - u * 1.6), fill="#2FA86B")
    elif clave == "calaverita":
        cx, cy = bx + bw + pad_r * .35, by - u * .6
        circ(cx, cy, u * 2.4, "#FFFFFF", "#CCCCCC")
        d.rounded_rectangle((cx - u * 1.4, cy + u * 1, cx + u * 1.4, cy + u * 3), radius=int(u * .6), fill="#FFFFFF")
        circ(cx - u * .9, cy - u * .1, u * .75, "#E83E8C")
        circ(cx + u * .9, cy - u * .1, u * .75, "#1FA7A0")
        poli([(cx, cy + u * .6), (cx - u * .35, cy + u * 1.2), (cx + u * .35, cy + u * 1.2)], "#7B3FA0")
        for i in range(4):
            circ(cx - u * 1.2 + i * u * .8, cy - u * 2.1, u * .45, "#F28C28")
    im = im.resize((max(1, W // k), max(1, H // k)), Image.LANCZOS)
    return ui.foto_de_pil(im)


# ====================================================================== formas de lo que cae
def _rot(pts, ang, x, y, sy=1.0):
    c, s = math.cos(ang), math.sin(ang)
    out = []
    for px, py in pts:
        py *= sy
        out += [x + px * c - py * s, y + px * s + py * c]
    return out


_CORAZON = [(0, 6), (-6, 0), (-7, -4), (-5, -7), (-2, -7), (0, -4), (2, -7), (5, -7), (7, -4), (6, 0)]
_ESTRELLA = [((1 if i % 2 == 0 else .45) * math.cos(-math.pi / 2 + i * math.pi / 5),
              (1 if i % 2 == 0 else .45) * math.sin(-math.pi / 2 + i * math.pi / 5)) for i in range(10)]
_HOJA = [(0, -9), (4, -5), (6, 0), (4, 5), (0, 9), (-4, 5), (-6, 0), (-4, -5)]
_CORBATA = [(-2, -9), (2, -9), (3, -6), (1.5, -5), (4, 7), (0, 10), (-4, 7), (-1.5, -5), (-3, -6)]
_LAPIZ = [(-12, -2.5), (8, -2.5), (13, 0), (8, 2.5), (-12, 2.5)]


class _Cosa:
    __slots__ = ("tipo", "x", "v", "tam", "fase", "amp", "inicio", "giro", "color", "items", "sube")


class Decoracion:
    def __init__(self, app):
        self.app = app
        self.cv = app.cv_inicio
        self.clave = None
        self.tema = None
        self.cosas = []
        self.t0 = 0.0
        self.ultima_lluvia = 0.0
        self.alto_nieve = 0.0
        self._id = None
        self._id_luces = None
        self._luz = 0
        self._img_logo = None
        self.refrescar()
        app.after(1400, self.al_mostrar_inicio)

    # ------------------------------------------------------------------ estado
    def activa(self):
        return (self.app.cfg.get("temporada", True) and not self.app.cfg.get("modo_discreto", False)
                and ui.GOMA)

    def refrescar(self):
        """Aplica (o quita) el tema del mes: logo, guirnalda, recordatorio y saludo."""
        self.parar()
        clave = tema_de() if self.activa() else None
        self.clave, self.tema = clave, TEMAS.get(clave)
        app = self.app
        # logo
        lbl = getattr(app, "lbl_logo", None)
        if lbl is not None:
            try:
                if self.tema:
                    self._img_logo = logo_decorado(self.tema["logo"])
                    lbl.configure(image=self._img_logo)
                else:
                    lbl.configure(image=app._img_logo)
            except Exception:
                pass
        # recordatorio bajo la fecha
        cv = self.cv
        if self.tema:
            app.lbl_temporada.configure(text="✦  " + self.tema["linea"])
            if app._item_temporada is None:
                app._item_temporada = cv.create_window(0, 0, window=app.lbl_temporada, anchor="nw")
        elif app._item_temporada is not None:
            cv.delete(app._item_temporada)
            app._item_temporada = None
        app._margen_arriba = ui.E(30) if self.tema and self.tema.get("guirnalda") else 0
        try:
            app._saludar()
        except Exception:
            pass
        self.cv.delete("temporada")
        self._gorritos(False)
        app._pedir_acomodo()

    def saludo(self):
        return self.tema["saludo"] if self.tema else None

    # ------------------------------------------------------------------ acomodo (fijo)
    def al_acomodar(self):
        cv = self.cv
        cv.delete("adorno")
        if not self.tema:
            return
        self._guirnalda()
        if self.tema.get("acumula"):
            self._nieve_acumulada()
        self._gorritos(self.clave == "navidad")
        cv.tag_raise("particula")

    def _geo(self):
        return getattr(self.app, "_geo_inicio", (0, self.cv.winfo_width(), self.cv.winfo_width()))

    def _guirnalda(self):
        tipo = self.tema.get("guirnalda")
        if not tipo:
            return
        cv = self.cv
        x0, ancho, _col = self._geo()
        x1 = x0 + ancho
        y0 = ui.E(8)
        if tipo in ("foquitos", "corazones", "flores", "banderines"):
            tramo = 150
            puntos = []
            x = x0
            while x < x1:
                for k in range(11):
                    f = k / 10
                    puntos += [x + tramo * f, y0 + 18 * 4 * f * (1 - f)]
                x += tramo
            cv.create_line(*puntos, fill="#4A5048" if tipo == "foquitos" else ui.mezcla(C["texto2"], C["app"], .4),
                           width=1.5, smooth=True, tags=("temporada", "adorno"))
            i = 0
            colores = {"foquitos": ["#E8505B", "#F2C230", "#2FA86B", "#3B82D6"],
                       "corazones": ["#E8505B", "#F47FA0", "#D63A6A"],
                       "flores": ["#F48FB1", "#FFFFFF", "#F7B6C8", "#F2C230"],
                       "banderines": ["#E8505B", "#3B82D6", "#F2C230", "#2FA86B", "#9B5DE5"]}[tipo]
            paso = {"foquitos": 30, "corazones": 38, "flores": 40, "banderines": 30}[tipo]
            x = x0 + 12
            while x < x1 - 6:
                f = ((x - x0) % tramo) / tramo
                y = y0 + 18 * 4 * f * (1 - f)
                col = colores[i % len(colores)]
                tags = ("temporada", "adorno", f"foco{i % 3}") if tipo == "foquitos" else ("temporada", "adorno")
                if tipo == "foquitos":
                    cv.create_rectangle(x - 2.5, y, x + 2.5, y + 4, fill="#4A4A4A", outline="", tags=tags[:2])
                    cv.create_oval(x - 4.5, y + 3, x + 4.5, y + 16, fill=col, outline="", tags=tags)
                elif tipo == "corazones":
                    cv.create_polygon(*_rot(_CORAZON, 0, x, y + 8, 1), fill=col, outline="", smooth=True, tags=tags)
                elif tipo == "flores":
                    for a in range(5):
                        cv.create_oval(x + math.cos(a * 1.257) * 5 - 4, y + 8 + math.sin(a * 1.257) * 5 - 4,
                                       x + math.cos(a * 1.257) * 5 + 4, y + 8 + math.sin(a * 1.257) * 5 + 4,
                                       fill=col, outline=ui.mezcla(col, "#000000", .15), tags=tags)
                    cv.create_oval(x - 3, y + 5, x + 3, y + 11, fill="#F2C230", outline="", tags=tags)
                else:
                    cv.create_polygon(x - 10, y, x + 10, y, x, y + 20, fill=col, outline="", tags=tags)
                x += paso
                i += 1
            if tipo == "foquitos":
                self._encender_luces()
        elif tipo == "picado":
            colores = self.tema["picado"]
            cv.create_line(x0, y0, x1, y0, fill=ui.mezcla(C["texto2"], C["app"], .4), width=1.5,
                           tags=("temporada", "adorno"))
            i, x = 0, x0 + 6
            while x + 34 < x1:
                col = colores[i % len(colores)]
                pts = [x, y0, x + 34, y0, x + 34, y0 + 30]
                for k in range(1, 9):
                    pts += [x + 34 - k * 34 / 8, y0 + (34 if k % 2 else 30)]
                cv.create_polygon(*pts, fill=col, outline=ui.mezcla(col, "#000000", .18),
                                  tags=("temporada", "adorno"))
                for cx, cy, r in ((17, 15, 5), (7, 8, 2.5), (27, 8, 2.5), (7, 23, 2.5), (27, 23, 2.5)):
                    cv.create_polygon(x + cx, y0 + cy - r, x + cx + r, y0 + cy, x + cx, y0 + cy + r, x + cx - r,
                                      y0 + cy, fill=C["app"], outline="", tags=("temporada", "adorno"))
                x += 40
                i += 1

    def _encender_luces(self):
        if self._id_luces is not None:
            return

        def ciclo():
            self._id_luces = None
            if not self.tema or self.app.vista_actual != "inicio":
                return
            self._luz = (self._luz + 1) % 3
            colores = ["#E8505B", "#F2C230", "#2FA86B", "#3B82D6"]
            for g in range(3):
                apagado = g == self._luz
                for n, it in enumerate(self.cv.find_withtag(f"foco{g}")):
                    self.cv.itemconfigure(it, fill="#B9B6C4" if apagado else colores[(n * 3 + g) % 4])
            self._id_luces = self.app.after(550, ciclo)
        self._id_luces = self.app.after(550, ciclo)

    def _superficies(self):
        """Orillas de arriba (en coordenadas del lienzo) donde se posa la nieve: zona, tarjetas del primer
        renglón, ticket y hojas de recientes del primer renglón."""
        cv, app = self.cv, self.app
        res = []

        def de_item(widget):
            for w, item, _a in app._pila:
                if w is widget:
                    return cv.coords(item)
            return None
        z = de_item(app.zona)
        if z:
            res.append((z[0] + 6, z[1] + 4, app.zona.winfo_width() - 12))
        for cont in (app.rejilla_acc, app.lista_rec):
            if cont is None:
                continue
            base = de_item(cont)
            if not base:
                continue
            hijos = [h for h in cont.winfo_children() if h.winfo_ismapped()]
            if not hijos:
                continue
            ymin = min(h.winfo_y() for h in hijos)
            for h in hijos:
                if h.winfo_y() <= ymin + 2 and h.winfo_width() > 40:
                    res.append((base[0] + h.winfo_x() + 4, base[1] + h.winfo_y() + 3, h.winfo_width() - 8))
        if app._con_ticket:
            c = cv.coords(app._item_der)
            if c:
                res.append((c[0] + 4, c[1] + 2, app.caja_ticket.winfo_width() - 8))
        return res

    def _nieve_acumulada(self):
        h = self.alto_nieve
        if h < 1:
            return
        cv = self.cv
        for n, (x, y, w) in enumerate(self._superficies()):
            if w < 30:
                continue
            r = random.Random(n * 7 + 3)
            f1, f2 = r.uniform(0, 6), r.uniform(0, 6)
            alto = h * (.8 if w < 230 else 1)
            pts = [x, y + 1]
            px = 0
            while px <= w:
                b = .62 + .22 * math.sin(px * .045 + f1) + .16 * math.sin(px * .13 + f2)
                borde = min(1, px / 18, (w - px) / 18)
                pts += [x + px, y - alto * b * (.35 + .65 * borde)]
                px += 8
            pts += [x + w, y + 1]
            cv.create_polygon(*pts, fill="#FFFFFF", outline="#C9D0EA", smooth=True,
                              tags=("temporada", "adorno"))

    def _gorritos(self, poner):
        rej = getattr(self.app, "rejilla_acc", None)
        if rej is None:
            return
        for h in rej.winfo_children():
            c = getattr(h, "icono_cv", None)
            if c is None:
                continue
            c.delete("gorrito")
            if poner:
                c.create_polygon(5, 14, 29, 14, 36, 3, 13, 1, fill="#D8303C", outline="", smooth=True,
                                 tags="gorrito")
                c.create_oval(3, 11, 31, 18, fill="#FFFFFF", outline="#E2E2E2", tags="gorrito")
                c.create_oval(33, 0, 41, 8, fill="#FFFFFF", outline="#E2E2E2", tags="gorrito")

    # ------------------------------------------------------------------ lluvia
    def al_mostrar_inicio(self):
        if not self.tema or self.app.vista_actual != "inicio":
            return
        if self.tema.get("guirnalda") == "foquitos":
            self._encender_luces()
        if time.time() - self.ultima_lluvia < DESCANSO:
            return
        if self.tema.get("acumula"):
            self.alto_nieve *= .4                         # se derritió un poco mientras no estabas
            self.al_acomodar()
        self.empezar()

    def al_salir_inicio(self):
        self.parar()

    def empezar(self):
        self.parar()
        cv = self.cv
        W = max(200, cv.winfo_width())
        rnd = random.Random()
        tipos = self.tema["lluvia"]
        self.cosas = []
        for _ in range(CUANTOS):
            r, acum = rnd.random(), 0
            tipo = tipos[-1][0]
            for t, p in tipos:
                acum += p
                if r <= acum:
                    tipo = t
                    break
            c = _Cosa()
            c.tipo, c.x, c.tam, c.fase = tipo, rnd.uniform(0, W), rnd.random(), rnd.uniform(0, 6.28)
            c.sube = tipo in ("globo", "burbuja")
            lento = tipo in ("nieve", "burbuja", "globo")
            c.v = rnd.uniform(90, 160) if lento else rnd.uniform(140, 240)
            c.amp, c.inicio, c.giro = rnd.uniform(10, 34), rnd.uniform(0, DURA), rnd.uniform(-4, 4)
            c.color = rnd.choice(self.tema["colores"])
            c.items = self._crear(c)
            self.cosas.append(c)
        self.t0 = time.time()
        self.ultima_lluvia = self.t0
        self._cuadro()

    def _crear(self, c):
        cv, tags = self.cv, ("temporada", "particula")
        ocultar = dict(state="hidden", tags=tags)
        if c.tipo in ("nieve", "sol"):
            borde = "#A9B2D6" if c.tipo == "nieve" else "#E39A1E"
            return [cv.create_oval(0, 0, 1, 1, fill=c.color if c.tipo == "nieve" else "#F2C230", outline=borde,
                                   **ocultar)]
        if c.tipo == "burbuja":
            return [cv.create_oval(0, 0, 1, 1, fill="", outline="#7CC6F2", width=1.5, **ocultar),
                    cv.create_oval(0, 0, 1, 1, fill="#FFFFFF", outline="", **ocultar)]
        if c.tipo == "globo":
            return [cv.create_line(0, 0, 1, 1, fill="#8A86A0", **ocultar),
                    cv.create_oval(0, 0, 1, 1, fill=c.color, outline=ui.mezcla(c.color, "#000000", .15), **ocultar)]
        if c.tipo == "clip":
            return [cv.create_line(0, 0, 1, 1, 2, 2, fill="#8A90A0", width=2, **ocultar)]
        suave = c.tipo in ("corazon", "petalo", "hoja")
        return [cv.create_polygon(0, 0, 1, 1, 2, 2, fill=c.color, smooth=suave,
                                  outline=ui.mezcla(c.color, "#000000", .14), **ocultar)]

    def parar(self):
        if self._id is not None:
            self.app.after_cancel(self._id)
            self._id = None
        self.cv.delete("particula")
        self.cosas = []

    def _cuadro(self):
        self._id = None
        app = self.app
        if not self.tema or app.vista_actual != "inicio":
            self.parar()
            return
        try:
            if app.state() == "iconic":
                self.parar()
                return
        except tk.TclError:
            return
        cv = self.cv
        dt = time.time() - self.t0
        H = cv.winfo_height()
        arriba = cv.canvasy(0)
        vivas = 0
        for c in self.cosas:
            t = dt - c.inicio
            if t < 0:
                vivas += 1
                continue
            recorrido = t * c.v
            if recorrido > H + 80:
                for it in c.items:
                    cv.itemconfigure(it, state="hidden")
                continue
            vivas += 1
            y = arriba + (H + 40 - recorrido if c.sube else recorrido - 40)
            x = c.x + math.sin(t * 1.3 + c.fase) * c.amp + (t * 45 if self.tema.get("viento") else 0)
            ang = t * c.giro + c.fase
            s = 1 + c.tam
            self._mover(c, x, y, s, ang)
        if self.tema.get("acumula"):
            nuevo = min(15.0, self.alto_nieve + 0.09)
            if int(nuevo) != int(self.alto_nieve):
                self.alto_nieve = nuevo
                self.cv.delete("adorno")
                self._guirnalda()
                self._nieve_acumulada()
                cv.tag_raise("particula")
            else:
                self.alto_nieve = nuevo
        if vivas:
            self._id = app.after(33, self._cuadro)
        else:
            self.parar()

    def _mover(self, c, x, y, s, ang):
        cv, it = self.cv, c.items
        tipo = c.tipo
        if tipo == "nieve":
            r = 3 + c.tam * 4.5
            cv.coords(it[0], x - r, y - r, x + r, y + r)
        elif tipo == "sol":
            r = 6 + c.tam * 4
            cv.coords(it[0], x - r, y - r, x + r, y + r)
        elif tipo == "burbuja":
            r = 6 + c.tam * 8
            cv.coords(it[0], x - r, y - r, x + r, y + r)
            cv.coords(it[1], x - r * .5, y - r * .6, x - r * .15, y - r * .25)
        elif tipo == "globo":
            r = 10 + c.tam * 5
            cv.coords(it[1], x - r, y - r * 1.25, x + r, y + r * 1.25)
            cv.coords(it[0], x, y + r * 1.25, x + math.sin(ang) * 6, y + r * 1.25 + 22)
        elif tipo == "clip":
            cv.coords(it[0], *_rot([(-5, 6), (-5, -6), (4, -6), (4, 8), (-2, 8), (-2, -3)], ang, x, y, 1))
        else:
            forma, esc, sy = {
                "confeti": ([(-6, -3.5), (6, -3.5), (6, 3.5), (-6, 3.5)], 1, math.cos(ang * 1.7)),
                "estrella": (_ESTRELLA, 6 + c.tam * 4, 1),
                "corazon": (_CORAZON, .9 + c.tam * .8, 1),
                "petalo": ([(math.cos(a) * 7, math.sin(a) * 4) for a in (0, .8, 1.6, 2.4, 3.14, 3.9, 4.7, 5.5)],
                           .8 + c.tam * .6, .55 + .45 * abs(math.cos(ang))),
                "hoja": (_HOJA, .9 + c.tam * .6, .6 + .4 * abs(math.cos(ang))),
                "corbata": (_CORBATA, 1 + c.tam * .5, 1),
                "lapiz": (_LAPIZ, 1 + c.tam * .3, 1),
                "crayola": ([(-8, -3), (6, -3), (9, 0), (6, 3), (-8, 3)], 1 + c.tam * .3, 1),
            }[tipo]
            if tipo == "corazon":
                ang = math.sin(ang) * .4
            pts = [(px * esc, py * esc) for px, py in forma]
            cv.coords(it[0], *_rot(pts, ang, x, y, sy if sy else .05))
        for i in it:
            cv.itemconfigure(i, state="normal")

"""
Credencial por los dos lados: INE, licencia, credencial de la escuela… Foto del frente y de la vuelta
(tomadas con el celular sobre una mesa) → se enderezan y recortan solas → hoja con frente y vuelta a
tamaño real, una o varias copias, con guías de corte. También «por los dos lados de la hoja» (dúplex).

Parte 1 (sin ventanas): detectar_tarjeta(), Lado, acomodar(), crear_pdf().
Parte 2: VentanaCredencial.
"""
import io
import math
import os
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from collections import Counter

from PIL import Image, ImageChops, ImageFilter, ImageOps

import pymupdf

MM = 72 / 25.4
TAMANOS = [("credencial", "Credencial / INE / licencia · 8.6 × 5.4 cm", 85.6, 54.0),
           ("otra", "Otra medida…", 85.6, 54.0)]
PAPELES = {"Carta": (215.9, 279.4, "Carta (21.6 × 27.9 cm)"),
           "Oficio": (215.9, 340.0, "Oficio México (21.6 × 34 cm)"),
           "A4": (210.0, 297.0, "A4 (21 × 29.7 cm)")}
MARGEN = 8.0          # mm
SEP = 5.0             # mm entre credenciales
SEP_PAR = 3.0         # mm entre frente y vuelta (lado a lado)


# ====================================================================== detección
def _color_fondo(im):
    w, h = im.size
    mx, my = max(1, w // 50), max(1, h // 50)
    pts = [im.getpixel((x, y)) for x in range(mx, w - mx, max(1, w // 60)) for y in (my, h - 1 - my)] + \
          [im.getpixel((x, y)) for y in range(my, h - my, max(1, h // 60)) for x in (mx, w - 1 - mx)]
    return Counter((r // 12 * 12 + 6, g // 12 * 12 + 6, b // 12 * 12 + 6) for r, g, b in pts).most_common(1)[0][0]


def _mascara(im, fondo, umbral=40):
    r, g, b = ImageChops.difference(im, Image.new("RGB", im.size, fondo)).split()
    dif = ImageChops.lighter(ImageChops.lighter(r, g), b)
    m = dif.point(lambda v: 255 if v > umbral else 0)
    # cerrar huecos (letras, foto de la credencial) y quitar motas sueltas
    m = m.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(5))
    m = m.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
    return m


def detectar_tarjeta(img, aspecto=85.6 / 54):
    """Devuelve (recorte_derecho, ok). ok=False si no se encontró con confianza la orilla de la tarjeta
    (entonces se usa la foto completa)."""
    try:
        chica = img.copy()
        chica.thumbnail((420, 420))
        fondo = _color_fondo(chica)
        m = _mascara(chica, fondo)
        w, h = m.size
        n = sx = sy = sxx = syy = sxy = 0
        datos = m.getdata()
        for i, v in enumerate(datos):
            if v:
                x, y = i % w, i // w
                n += 1
                sx += x
                sy += y
                sxx += x * x
                syy += y * y
                sxy += x * y
        if n < w * h * 0.08 or n > w * h * 0.97:
            return img, False
        mx, my = sx / n, sy / n
        cxx, cyy, cxy = sxx / n - mx * mx, syy / n - my * my, sxy / n - mx * my
        ang = 0.5 * math.degrees(math.atan2(2 * cxy, cxx - cyy))      # eje largo (y hacia abajo)
        if abs(ang) > 45:                                               # tarjeta parada: se acuesta
            ang -= 90 * (1 if ang > 0 else -1)
        # girar la máscara y la foto lo mismo (PIL gira contra el reloj; con y hacia abajo es al revés)
        mg = m.rotate(ang, resample=Image.NEAREST, expand=True, fillcolor=0)
        caja = mg.getbbox()
        if not caja:
            return img, False
        x0, y0, x1, y1 = caja
        bw, bh = x1 - x0, y1 - y0
        relleno = sum(1 for v in mg.crop(caja).getdata() if v) / max(1, bw * bh)
        asp = bw / max(1, bh)
        if asp < 1:
            asp = 1 / asp
        if relleno < 0.82 or not (aspecto * 0.8 < asp < aspecto * 1.25):
            return img, False
        esc = img.width / chica.width
        grande = img.rotate(ang, resample=Image.BICUBIC, expand=True, fillcolor=fondo)
        # la máscara girada y la foto girada tienen el mismo centro: se escala la caja
        cxm, cym = mg.width / 2, mg.height / 2
        cxg, cyg = grande.width / 2, grande.height / 2
        pad = 0.6
        caja_g = (cxg + (x0 - cxm + pad) * esc, cyg + (y0 - cym + pad) * esc,
                  cxg + (x1 - cxm - pad) * esc, cyg + (y1 - cym - pad) * esc)
        rec = grande.crop(tuple(int(round(v)) for v in caja_g))
        if rec.height > rec.width:
            rec = rec.rotate(90, expand=True)
        return rec, True
    except Exception:
        return img, False


# ====================================================================== modelo
class Lado:
    def __init__(self, ruta, img):
        self.ruta, self.original = ruta, img
        self.auto = True
        self.giro = 0                       # múltiplos de 90°
        self._det = None

    def imagen(self):
        if self.auto:
            if self._det is None:
                self._det = detectar_tarjeta(self.original)
            im, ok = self._det
            if not ok:
                im = self.original
        else:
            im = self.original
        if self.giro:
            im = im.rotate(-90 * self.giro, expand=True)
        return im

    def detectada(self):
        if self._det is None:
            self._det = detectar_tarjeta(self.original)
        return self._det[1]


class Opciones:
    def __init__(self):
        self.ancho, self.alto = 85.6, 54.0
        self.papel = "Carta"
        self.copias = 1
        self.duplex = False
        self.guias = True
        self.contraste = False
        self.bn = False


def capacidad(op):
    pw, ph, _ = PAPELES[op.papel]
    if op.duplex:
        cols = int((pw - 2 * MARGEN + SEP) // (op.ancho + SEP))
    else:
        cols = int((pw - 2 * MARGEN + SEP) // (2 * op.ancho + SEP_PAR + SEP))
    filas = int((ph - 2 * MARGEN + SEP) // (op.alto + SEP))
    return max(0, cols) * max(0, filas), max(0, cols), max(0, filas)


def acomodar(op):
    """Lista de páginas; cada una es una lista de («frente»|«vuelta», x, y) en mm."""
    pw, ph, _ = PAPELES[op.papel]
    cap, cols, filas = capacidad(op)
    n = max(1, min(op.copias, cap or 1))
    W, H = op.ancho, op.alto
    if op.duplex:
        ancho_total = cols * W + (cols - 1) * SEP if n >= cols else n * W + (n - 1) * SEP
        x0 = (pw - ancho_total) / 2
        frentes, vueltas = [], []
        for i in range(n):
            c, r = i % cols, i // cols
            x, y = x0 + c * (W + SEP), MARGEN + r * (H + SEP)
            frentes.append(("frente", x, y))
            vueltas.append(("vuelta", pw - x - W, y))          # al voltear por el lado largo cae atrás
        return [frentes, vueltas]
    ancho_par = 2 * W + SEP_PAR
    usados = min(cols, n)
    x0 = (pw - (usados * ancho_par + (usados - 1) * SEP)) / 2
    hoja = []
    for i in range(n):
        c, r = i % cols, i // cols
        x, y = x0 + c * (ancho_par + SEP), MARGEN + r * (H + SEP)
        hoja += [("frente", x, y), ("vuelta", x + W + SEP_PAR, y)]
    return [hoja]


def _preparar(im, op, ancho_px, alto_px):
    im = im.convert("RGB")
    if abs(im.width / im.height - ancho_px / alto_px) < 0.06:
        im = im.resize((ancho_px, alto_px), Image.LANCZOS)
    else:
        im = ImageOps.pad(im, (ancho_px, alto_px), method=Image.LANCZOS, color=(255, 255, 255))
    if op.contraste:
        im = ImageOps.autocontrast(im, cutoff=1).filter(ImageFilter.UnsharpMask(2, 80, 2))
    if op.bn:
        im = im.convert("L").convert("RGB")
    return im


def crear_pdf(frente, vuelta, op, dpi=600):
    """frente/vuelta: Lado o None. Devuelve un documento PyMuPDF."""
    pw, ph, _ = PAPELES[op.papel]
    ancho_px = round(op.ancho / 25.4 * dpi)
    alto_px = round(op.alto / 25.4 * dpi)
    datos = {}
    for clave, lado in (("frente", frente), ("vuelta", vuelta)):
        if lado is None:
            continue
        buf = io.BytesIO()
        _preparar(lado.imagen(), op, ancho_px, alto_px).save(buf, "JPEG", quality=92 if dpi > 200 else 80,
                                                              dpi=(dpi, dpi))
        datos[clave] = buf.getvalue()
    doc = pymupdf.open()
    for elementos in acomodar(op):
        page = doc.new_page(width=pw * MM, height=ph * MM)
        xref = {}
        for clave, x, y in elementos:
            r = pymupdf.Rect(x * MM, y * MM, (x + op.ancho) * MM, (y + op.alto) * MM)
            if clave in datos:
                if clave in xref:
                    page.insert_image(r, xref=xref[clave])
                else:
                    xref[clave] = page.insert_image(r, stream=datos[clave])
            else:
                page.draw_rect(r, color=(0.8, 0.78, 0.74), width=0.5, dashes="[3 3] 0")
                page.insert_text((r.x0 + 8, r.y0 + 16), "falta la " + clave, fontsize=7, color=(0.6, 0.6, 0.6))
            if op.guias:
                page.draw_rect(r + (-1, -1, 1, 1), color=(0.62, 0.6, 0.56), width=0.35, dashes="[2 2] 0")
    return doc


# ====================================================================== ventana
import ui_estilo as ui                      # noqa: E402
from ui_estilo import C, F                  # noqa: E402


class VentanaCredencial(tk.Toplevel):
    def __init__(self, app, rutas=None):
        super().__init__(app)
        self.app = app
        self.title("Credencial por los dos lados")
        self.configure(bg=C["app"])
        ui.ventana_a_medida(self, 1240, 780)
        self.minsize(1040, 660)
        self.transient(app)
        self.op = Opciones()
        cfg = app.cfg.get("credencial", {}) if isinstance(app.cfg.get("credencial"), dict) else {}
        for k in ("papel", "duplex", "guias", "contraste"):
            if k in cfg:
                setattr(self.op, k, cfg[k])
        self.lados = {"frente": None, "vuelta": None}
        self._pagina = 0
        self._imgs = {}
        self._pend = None
        self._construir()
        self.bind("<Escape>", lambda e: self.destroy())
        rutas = list(rutas or [])
        self._pendiente_vuelta = len(rutas) > 1
        if rutas:
            self.after(60, lambda: self._cargar("frente", rutas[0]))
        if len(rutas) > 1:
            self.after(90, lambda: (self._cargar("vuelta", rutas[1]), setattr(self, "_pendiente_vuelta", False)))
        if not rutas:
            self.after(200, lambda: self._elegir("frente"))
        self.after(150, self._pedir_vista)

    # ------------------------------------------------------------------ interfaz
    def _construir(self):
        cab = tk.Frame(self, bg=C["app"])
        cab.pack(fill="x", padx=22, pady=(14, 8))
        tk.Label(cab, text="Credencial por los dos lados", bg=C["app"], fg=C["texto"], font=ui.FT(18)).pack(
            side="left")
        tk.Label(cab, text="   INE, licencia, credencial de la escuela… a tamaño real", bg=C["app"],
                 fg=C["texto2"], font=F(10)).pack(side="left", pady=(6, 0))
        cuerpo = tk.Frame(self, bg=C["app"])
        cuerpo.pack(fill="both", expand=True, padx=16, pady=(0, 14))
        izq_p = ui.Panel(cuerpo, bg=C["barra"], radio=ui.RADIO_GR, padx=18, pady=14, sombra=True, borde=False,
                         llenar=True)
        izq_p.pack(side="left", fill="y")
        izq = izq_p.cuerpo
        fila = tk.Frame(izq, bg=C["barra"])
        fila.pack(fill="x")
        self.cv_lado = {}
        self.lbl_estado = {}
        self.btn_auto = {}
        for col, (clave, txt) in enumerate((("frente", "FRENTE"), ("vuelta", "VUELTA"))):
            f = tk.Frame(fila, bg=C["barra"])
            f.pack(side="left", padx=(0, 14) if col == 0 else 0)
            tk.Label(f, text=txt, bg=C["barra"], fg=C["texto3"], font=F(8, "bold"), anchor="w").pack(fill="x")
            cv = tk.Canvas(f, width=250, height=158, bg=C["barra"], highlightthickness=0, cursor="hand2")
            cv.pack(pady=(4, 4))
            cv.bind("<Button-1>", lambda e, c=clave: self._elegir(c))
            self.cv_lado[clave] = cv
            self.lbl_estado[clave] = tk.Label(f, text="", bg=C["barra"], fg=C["ok"], font=F(8, "bold"), anchor="w",
                                              wraplength=250, justify="left")
            self.lbl_estado[clave].pack(fill="x")
            acc = tk.Frame(f, bg=C["barra"])
            acc.pack(fill="x", pady=(2, 0))
            for t, cmd in (("Cambiar foto", lambda c=clave: self._elegir(c)), ("↻ Girar", lambda c=clave: self._girar(c))):
                l = tk.Label(acc, text=t, bg=C["barra"], fg=C["azul"], font=F(9, "bold"), cursor="hand2")
                l.pack(side="left", padx=(0, 12))
                l.bind("<Button-1>", lambda e, c=cmd: c())
            b = tk.Label(acc, text="", bg=C["barra"], fg=C["azul"], font=F(9, "bold"), cursor="hand2")
            b.pack(side="left")
            b.bind("<Button-1>", lambda e, c=clave: self._alternar_auto(c))
            self.btn_auto[clave] = b

        def titulo(t):
            tk.Label(izq, text=t, bg=C["barra"], fg=C["texto3"], font=F(8, "bold"), anchor="w").pack(
                fill="x", pady=(18, 6))
        titulo("MEDIDA Y PAPEL")
        g = tk.Frame(izq, bg=C["barra"])
        g.pack(fill="x")
        self.v_tam = tk.StringVar(value=TAMANOS[0][1])
        cb = ttk.Combobox(g, textvariable=self.v_tam, values=[n for _c, n, _w, _h in TAMANOS], state="readonly",
                          width=36)
        cb.grid(row=0, column=0, columnspan=4, sticky="w")
        cb.bind("<<ComboboxSelected>>", lambda e: self._cambiar_tam())
        self.f_otra = tk.Frame(izq, bg=C["barra"])
        self.v_w, self.v_h = tk.DoubleVar(value=85.6), tk.DoubleVar(value=54.0)
        tk.Label(self.f_otra, text="Ancho × alto (mm):", bg=C["barra"], fg=C["texto2"], font=F(10)).pack(side="left")
        for var in (self.v_w, self.v_h):
            sp = ttk.Spinbox(self.f_otra, from_=20, to=200, increment=0.5, textvariable=var, width=6,
                             command=self._cambiar_tam)
            sp.pack(side="left", padx=3)
            sp.bind("<Return>", lambda e: self._cambiar_tam())
            sp.bind("<FocusOut>", lambda e: self._cambiar_tam())
        self._ancla_papel = tk.Frame(izq, bg=C["barra"])
        self._ancla_papel.pack(fill="x", pady=(8, 0))
        tk.Label(self._ancla_papel, text="Papel:", bg=C["barra"], fg=C["texto2"], font=F(10)).pack(side="left")
        self.v_papel = tk.StringVar(value=self.op.papel)
        cbp = ttk.Combobox(self._ancla_papel, textvariable=self.v_papel, values=list(PAPELES), state="readonly",
                           width=10)
        cbp.pack(side="left", padx=6)
        cbp.bind("<<ComboboxSelected>>", lambda e: self._cambio())

        titulo("¿CUÁNTAS?")
        f = tk.Frame(izq, bg=C["barra"])
        f.pack(fill="x")
        self.v_copias = tk.IntVar(value=1)
        sp = ttk.Spinbox(f, from_=1, to=40, textvariable=self.v_copias, width=5, command=self._cambio)
        sp.pack(side="left")
        sp.bind("<Return>", lambda e: self._cambio())
        sp.bind("<FocusOut>", lambda e: self._cambio())
        self.lbl_cap = tk.Label(f, text="", bg=C["barra"], fg=C["texto2"], font=F(10))
        self.lbl_cap.pack(side="left", padx=10)
        l = tk.Label(f, text="Llenar la hoja", bg=C["barra"], fg=C["azul"], font=F(9, "bold"), cursor="hand2")
        l.pack(side="left")
        l.bind("<Button-1>", lambda e: (self.v_copias.set(capacidad(self.op)[0]), self._cambio()))

        titulo("ACOMODO")
        self.v_duplex = tk.BooleanVar(value=self.op.duplex)
        for val, txt in ((False, "Frente y vuelta lado a lado (para doblar o pegar)"),
                         (True, "Por los dos lados de la hoja (frente atrás de vuelta)")):
            ttk.Radiobutton(izq, text=txt, value=val, variable=self.v_duplex, command=self._cambio).pack(
                anchor="w", pady=1)
        self.v_guias = tk.BooleanVar(value=self.op.guias)
        self.v_contraste = tk.BooleanVar(value=self.op.contraste)
        self.v_bn = tk.BooleanVar(value=False)
        tk.Frame(izq, bg=C["barra"], height=8).pack()
        for txt, var in (("Guías de corte", self.v_guias), ("Más contraste (copias de copias, fotos oscuras)",
                                                            self.v_contraste), ("Blanco y negro", self.v_bn)):
            ttk.Checkbutton(izq, text=txt, variable=var, command=self._cambio).pack(anchor="w", pady=1)

        der = tk.Frame(cuerpo, bg=C["app"])
        der.pack(side="left", fill="both", expand=True, padx=(14, 0))
        top = tk.Frame(der, bg=C["app"])
        top.pack(fill="x")
        tk.Label(top, text="Vista previa", bg=C["app"], fg=C["texto"], font=ui.FT(13)).pack(side="left")
        self.lbl_pag = tk.Label(top, text="", bg=C["app"], fg=C["texto2"], font=F(10))
        self.lbl_pag.pack(side="left", padx=12)
        self.f_nav = tk.Frame(top, bg=C["app"])
        for txt, paso in (("◀", -1), ("▶", 1)):
            b = tk.Label(self.f_nav, text=txt, bg=C["app"], fg=C["texto2"], font=F(12), cursor="hand2", padx=6)
            b.pack(side="left")
            b.bind("<Button-1>", lambda e, p=paso: self._mover(p))
        self.cv = tk.Canvas(der, bg=C["lienzo"], highlightthickness=0)
        self.cv.pack(fill="both", expand=True, pady=(8, 0))
        self.cv.bind("<Configure>", lambda e: self._pedir_vista())
        pie = tk.Frame(der, bg=C["app"])
        pie.pack(fill="x", pady=(10, 0))
        self.lbl_res = tk.Label(pie, text="", bg=C["app"], fg=C["texto"], font=F(11, "bold"))
        self.lbl_res.pack(side="left")
        ui.BotonPrimario(pie, "Imprimir", self.imprimir, tam=12, padx=28, pady=9).pack(side="right")
        ui.BotonPrimario(pie, "Guardar como PDF", self.guardar_pdf, secundario=True, tam=11, padx=18,
                         pady=9).pack(side="right", padx=10)
        for c in ("frente", "vuelta"):
            self._pintar_lado(c)

    # ------------------------------------------------------------------ lados
    def _elegir(self, clave):
        import tareas
        r = filedialog.askopenfilename(parent=self, title=f"Foto del {clave} de la credencial",
                                       filetypes=tareas.T_FOTOS)
        if r:
            self._cargar(clave, r)

    def _cargar(self, clave, ruta):
        from papeleria import abrir_imagen
        try:
            img = abrir_imagen(ruta)
        except Exception as ex:
            messagebox.showerror("Credencial", f"No se pudo abrir {os.path.basename(ruta)}:\n{ex}", parent=self)
            return
        img.thumbnail((3000, 3000))                       # de sobra para 8.6 cm a 600 ppp
        self.config(cursor="watch")
        self.update_idletasks()
        lado = Lado(ruta, img)
        lado.detectada()
        self.config(cursor="")
        self.lados[clave] = lado
        self._pintar_lado(clave)
        if clave == "frente" and self.lados["vuelta"] is None and not self._pendiente_vuelta:
            self.after(300, lambda: self._elegir("vuelta") if self.lados["vuelta"] is None else None)
        self._cambio()

    def _girar(self, clave):
        lado = self.lados[clave]
        if lado:
            lado.giro = (lado.giro + 1) % 4
            self._pintar_lado(clave)
            self._cambio()

    def _alternar_auto(self, clave):
        lado = self.lados[clave]
        if lado:
            lado.auto = not lado.auto
            self._pintar_lado(clave)
            self._cambio()

    def _pintar_lado(self, clave):
        cv, lado = self.cv_lado[clave], self.lados[clave]
        cv.delete("all")
        W, H = int(cv["width"]), int(cv["height"])
        if lado is None:
            ui.rect_redondeado(cv, 2, 2, W - 2, H - 2, 14, fill=ui.mezcla(C["goma2"], C["barra"], 0.4),
                               outline=C["goma"], dash=(6, 4), width=2)
            cv.create_text(W / 2, H / 2 - 10, text="Elegir la foto", fill=C["goma"], font=F(11, "bold"))
            cv.create_text(W / 2, H / 2 + 14, text=f"del {clave}", fill=C["texto2"], font=F(9))
            self.lbl_estado[clave].configure(text="")
            self.btn_auto[clave].configure(text="")
            return
        im = lado.imagen().copy()
        im.thumbnail((W, H))
        foto = ui.foto_de_pil(im, self)
        self._imgs[clave] = foto
        cv.create_image(W / 2, H / 2, image=foto)
        if lado.auto and lado.detectada():
            self.lbl_estado[clave].configure(text="✓ Enderezada y recortada sola", fg=C["ok"])
            self.btn_auto[clave].configure(text="Foto completa")
        elif lado.auto:
            self.lbl_estado[clave].configure(
                text="No encontré bien la orilla: se usa la foto completa. Tómala sobre una mesa de otro color.",
                fg=C["bad"])
            self.btn_auto[clave].configure(text="")
        else:
            self.lbl_estado[clave].configure(text="Foto completa (ya venía recortada)", fg=C["texto2"])
            self.btn_auto[clave].configure(text="Recortar sola")

    # ------------------------------------------------------------------ hoja
    def _cambiar_tam(self):
        otra = self.v_tam.get() == TAMANOS[1][1]
        if otra and not self.f_otra.winfo_manager():
            self.f_otra.pack(fill="x", pady=(6, 0), before=self._ancla_papel)
        elif not otra:
            self.f_otra.pack_forget()
        self._cambio()

    def _leer(self):
        op = self.op
        op.papel = self.v_papel.get() if self.v_papel.get() in PAPELES else "Carta"
        if self.v_tam.get() == TAMANOS[1][1]:
            try:
                op.ancho = max(20.0, min(200.0, float(self.v_w.get())))
                op.alto = max(20.0, min(200.0, float(self.v_h.get())))
            except (tk.TclError, ValueError):
                pass
        else:
            op.ancho, op.alto = 85.6, 54.0
        op.duplex, op.guias = self.v_duplex.get(), self.v_guias.get()
        op.contraste, op.bn = self.v_contraste.get(), self.v_bn.get()
        cap = capacidad(op)[0]
        try:
            n = int(self.v_copias.get())
        except (tk.TclError, ValueError):
            n = 1
        n = max(1, min(n, max(1, cap)))
        if n != self.v_copias.get():
            self.v_copias.set(n)
        op.copias = n
        return op

    def _cambio(self):
        op = self._leer()
        cap = capacidad(op)[0]
        self.lbl_cap.configure(text=f"caben {cap} en una hoja")
        hojas = 2 if op.duplex else 1
        self.lbl_res.configure(text=f"{op.copias} credencial(es) · {hojas} cara(s) de hoja "
                                    f"{op.papel.lower()}" + (" · imprimir por los dos lados" if op.duplex else ""))
        if op.duplex:
            self.f_nav.pack(side="right")
        else:
            self.f_nav.pack_forget()
            self._pagina = 0
        self._pedir_vista()

    def _mover(self, paso):
        self._pagina = max(0, min(1, self._pagina + paso))
        self._pedir_vista()

    def _pedir_vista(self):
        if self._pend:
            self.after_cancel(self._pend)
        self._pend = self.after(160, self._vista)

    def _vista(self):
        self._pend = None
        op = self._leer()
        doc = crear_pdf(self.lados["frente"], self.lados["vuelta"], op, dpi=110)
        self._pagina = min(self._pagina, len(doc) - 1)
        W, H = max(100, self.cv.winfo_width()), max(100, self.cv.winfo_height())
        page = doc[self._pagina]
        z = min((W - 40) / page.rect.width, (H - 40) / page.rect.height)
        pix = page.get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False)
        self._img_vista = ui.foto_de_pix(pix, self)
        self.cv.delete("all")
        x, y = (W - pix.width) / 2, (H - pix.height) / 2
        self.cv.create_rectangle(x + 3, y + 5, x + pix.width + 3, y + pix.height + 5,
                                 fill=ui.mezcla(C["lienzo"], "#000000", 0.08), outline="")
        self.cv.create_image(x, y, image=self._img_vista, anchor="nw")
        if op.duplex:
            self.lbl_pag.configure(text=("Cara 1: frentes" if self._pagina == 0 else
                                         "Cara 2: vueltas (al voltear la hoja caen atrás de su frente)"))
        else:
            self.lbl_pag.configure(text="tamaño real al imprimir")
        doc.close()

    # ------------------------------------------------------------------ salida
    def _final(self):
        if not self.lados["frente"] and not self.lados["vuelta"]:
            messagebox.showinfo("Credencial", "Primero elige la foto del frente.", parent=self)
            return None
        op = self._leer()
        self.app.cfg["credencial"] = {"papel": op.papel, "duplex": op.duplex, "guias": op.guias,
                                      "contraste": op.contraste}
        try:
            self.app.guardar_config()
        except Exception:
            pass
        self.config(cursor="watch")
        self.update_idletasks()
        try:
            return crear_pdf(self.lados["frente"], self.lados["vuelta"], op, dpi=600)
        finally:
            self.config(cursor="")

    def guardar_pdf(self):
        doc = self._final()
        if doc is None:
            return
        ruta = filedialog.asksaveasfilename(parent=self, title="Guardar credencial como PDF", defaultextension=".pdf",
                                            initialfile="credencial.pdf", filetypes=[("PDF", "*.pdf")])
        if ruta:
            doc.save(ruta, garbage=3, deflate=True)
            self.app.aviso(f"Guardado: {os.path.basename(ruta)}")
        doc.close()

    def imprimir(self):
        doc = self._final()
        if doc is None:
            return
        app, op = self.app, self.op
        app._cargar_doc(doc, None)
        app.actual.sugerido = "credencial"
        app.actual.modificado = True
        app._marcar_pestanas()
        self.destroy()
        from ventana_imprimir import VentanaImprimir
        w = VentanaImprimir(app, app.doc, 0, "credencial.pdf")
        try:
            w.v["escala"].set("real")
            w.v["papel"].set(PAPELES[op.papel][2])
            w.v["calidad"].set("Alta (600 ppp)")
            w.v["orientacion"].set("vertical")
            if op.duplex:
                w.v["duplex"].set("largo")
        except Exception:
            pass

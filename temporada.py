"""
Temas de temporada (solo datos): cada mes su saludo, su recordatorio de venta y sus adornos fijos para el
Inicio de la ventana. Los dibuja web/app.js (Temporada). Se apaga en Configuración › Apariencia; en modo
discreto no se muestra. Para probar otro mes: variable de entorno LECTOR_TEMPORADA=muertos (o navidad, amor…).
"""
import os
import time

TEMAS = {
    "reyes": dict(nombre="Día de Reyes", saludo="Feliz Día de Reyes",
                  linea="Temporada de Reyes: envolturas, moños y tarjetas",
                  lluvia=[("estrella", .55), ("confeti", .45)],
                  colores=["#E8B730", "#F2D06B", "#C99A1E", "#FFF4C2"], guirnalda="estrellas", logo="corona"),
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
                  guirnalda="flores", logo="clavel"),
    "papa": dict(nombre="Día del Padre", saludo="Feliz Día del Padre",
                 linea="Temporada de Día del Padre: tarjetas y regalos",
                 lluvia=[("corbata", .5), ("estrella", .5)], colores=["#3B82D6", "#1E2A4A", "#E8B730", "#6C8EBF"],
                 guirnalda="banderines", logo="corbata"),
    "vacaciones": dict(nombre="Vacaciones", saludo="¡Felices vacaciones!",
                       linea="Temporada de cursos de verano y manualidades",
                       lluvia=[("burbuja", .7), ("sol", .3)], colores=["#7CC6F2", "#F2C230", "#FFFFFF"],
                       guirnalda="banderines", logo="lentes"),
    "clases": dict(nombre="Regreso a clases", saludo="¡Regreso a clases!",
                   linea="Temporada de listas de útiles, forros y etiquetas",
                   lluvia=[("lapiz", .4), ("crayola", .4), ("clip", .2)],
                   colores=["#F2C230", "#E8505B", "#3B82D6", "#2FA86B", "#9B5DE5"], guirnalda="banderines", logo="birrete"),
    "patrias": dict(nombre="Fiestas patrias", saludo="¡Viva México!",
                    linea="Temporada patria: banderitas, papel picado y monografías",
                    lluvia=[("confeti", 1)], colores=["#1F8A4C", "#FFFFFF", "#D8303C"], guirnalda="picado",
                    picado=["#1F8A4C", "#FFFFFF", "#D8303C"], logo="tricolor"),
    "otono": dict(nombre="Otoño", saludo="Feliz otoño",
                  linea="Temporada de otoño: hojas de colores y manualidades",
                  lluvia=[("hoja", 1)], colores=["#D9822B", "#B5541C", "#E8B730", "#8C5A2B"], viento=True,
                  guirnalda="hojas", logo="calabaza"),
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

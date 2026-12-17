"""Saca del LEEME.txt la sección «NOVEDADES <versión>» para el texto de la versión publicada en GitHub.
El programa instalado lee ese texto para mostrar «Qué trae» antes de actualizar."""
import re
import sys

version = sys.argv[1] if len(sys.argv) > 1 else ""
texto = open("LEEME.txt", encoding="utf-8").read().splitlines()
fuera, dentro = [], False
for linea in texto:
    m = re.match(r"\s*NOVEDADES\s+(\d+(?:\.\d+)*)", linea)
    if m:
        dentro = m.group(1) == version
        if dentro:
            fuera.append(linea.strip())
        continue
    if dentro:
        if linea.startswith("LECTOR PDF") or (linea.strip() and not linea.startswith(" ")):
            break
        fuera.append(linea.rstrip())
print("\n".join(fuera).strip() or f"NOVEDADES {version}")
print()
print("Para instalar: baja «Lector-PDF-La-Goma.exe» y ábrelo con doble clic.")
print("Si ya tienes el programa (9.0 o más nuevo), se actualiza solo.")

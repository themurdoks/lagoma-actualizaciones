# Lector PDF La Goma

Programa de escritorio para Windows hecho para el mostrador de **Papelería La Goma** (Iztapalapa, CDMX):
abrir, imprimir y arreglar los archivos que traen los clientes, rápido y sin complicaciones.

**[⬇ Bajar la versión más nueva](https://github.com/themurdoks/lagoma-actualizaciones/releases/latest)**
(`Lector-PDF-La-Goma.exe`: ábrelo con doble clic y se instala; no necesita Python).

## Qué hace

- **Imprimir** PDF, Word y fotos, con vista previa, varias páginas por hoja, folleto, póster, dúplex
  y cuenta de hojas a color / blanco y negro del día.
- **Aviso de tinta**: avisa cuando una hoja gasta mucha tinta y la puede imprimir con fondo claro.
- **Fotos para documentos**: infantil, pasaporte, visa u otra medida, de varias personas en la misma hoja.
- **Credencial por los dos lados**: INE, licencia o credencial a tamaño real; se endereza y recorta sola.
- **Hojas en blanco y recortar a lo útil**: quita páginas vacías y deja solo el recuadro con la información.
- Llenar **formularios** PDF, firmar, juntar, separar, convertir PDF ↔ Word, hacer más ligero, contraseñas,
  buscar texto (con OCR en escaneos) y más (Ctrl+K muestra todo).
- **Privacidad**: modo discreto, borrado automático de rastros y la firma guardada cifrada.

## Actualizaciones

Desde la versión 9.0 el programa revisa este repositorio al abrir. Cuando hay una versión publicada más
nueva muestra **«Qué trae»** y la instala con un clic (la configuración y las impresoras no se tocan).

Cada versión se compila sola en GitHub: cuando llega a `main` un cambio de versión (`VERSION` en
`instalador.py`), el flujo [`compilar.yml`](.github/workflows/compilar.yml) arma el `.exe` en Windows y lo
publica (etiqueta `vX.Y`) en
[Releases](https://github.com/themurdoks/lagoma-actualizaciones/releases) con las novedades del
[`LEEME.txt`](LEEME.txt).

## Compilar a mano (opcional)

En Windows con Python 3.12: doble clic en `1_CREAR_EXE.bat` (o `3_COMPILAR_CON_REGISTRO.bat` para guardar
un registro). Para probar sin compilar: `2_PROBAR_sin_exe.bat`.

## Hecho con

Python · tkinter · [PyMuPDF](https://pymupdf.readthedocs.io/) · Pillow · PyInstaller ·
tipografía [Bricolage Grotesque](https://github.com/ateliertriay/bricolage) (OFL).

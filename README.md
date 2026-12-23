# Lector PDF La Goma

Programa de escritorio para Windows hecho para el mostrador de **Papelería La Goma** (Iztapalapa, CDMX):
abrir, imprimir y arreglar los archivos que traen los clientes, rápido y sin complicaciones.

**[⬇ Versiones publicadas](https://github.com/themurdoks/lagoma-actualizaciones/releases)**: busca la más
nueva que se llame «Lector PDF La Goma» y baja `Lector-PDF-La-Goma.exe` (ábrelo con doble clic y se
instala; no necesita Python).

> En este repositorio también se publican el **punto de venta** y la **app del celular** de La Goma.
> El Lector PDF solo busca sus propias versiones (etiquetas `vX.Y` con `Lector-PDF-La-Goma.exe`) y se
> publica sin marcarse como «la más reciente», para no interferir con las actualizaciones de esos programas.

## Punto de venta y app del celular

Las versiones del **punto de venta** (Windows) y de la **app del celular/tablet** (Android) se publican aquí
con etiquetas `vX.Y.Z-celA.B.C` (por ejemplo `v3.17.0-cel1.4.0`). Cada una trae tres archivos:
`Instalar_PuntoDeVenta_LaGoma_X.exe`, `LaGoma_Celular_Y.apk` y `actualizacion.json` (firmado por la papelería).
El punto de venta y la app buscan siempre **la más reciente** del repositorio, así que esas versiones
se publican marcadas como «Latest» y las del Lector PDF no. Solo se instala lo que trae la firma correcta.

## Qué hace

Desde la **10.0** la ventana principal es nueva (pywebview + Edge WebView2): paneles que se deslizan, tema
oscuro, letra grande y alto contraste, Ctrl+K para cualquier función y F1 para la guía rápida. La ventana
de la 9.x sigue incluida como **modo clásico** (y se abre sola si el equipo no tiene WebView2).

- **Imprimir** PDF, Word y fotos, con vista previa, varias páginas por hoja, folleto, póster, dúplex
  y cuenta de hojas a color / blanco y negro del día.
- **Aviso de tinta**: avisa cuando una hoja gasta mucha tinta y la puede imprimir con fondo claro.
- **Fotos para documentos**: infantil, pasaporte, visa u otra medida, de varias personas en la misma hoja.
- **Credencial por los dos lados**: INE, licencia o credencial a tamaño real; se endereza y recorta sola.
- **Hojas en blanco y recortar a lo útil**: quita páginas vacías y deja solo el recuadro con la información.
- **Marcar y llenar**: resaltar, subrayar, notas y texto; formularios PDF escribiendo sobre la hoja; firma.
- **Leer texto (OCR)**: vuelve buscable un escaneado y copia su texto. **Exportar** tablas a Excel, texto o imagen.
- **Ordenar páginas** en cuadrícula, **imprimir varios** (repartiendo entre dos impresoras), fila de
  impresión con «Reimprimir lo último», juntar, separar, convertir PDF ↔ Word, hacer más ligero,
  contraseñas y más (Ctrl+K muestra todo).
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

Python · [pywebview](https://pywebview.flowrl.com/) · tkinter · [PyMuPDF](https://pymupdf.readthedocs.io/) · Pillow · PyInstaller ·
tipografía [Bricolage Grotesque](https://github.com/ateliertriay/bricolage) (OFL).

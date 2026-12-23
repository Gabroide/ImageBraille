# ImaBraille

Convierte las líneas de una imagen en puntos braille (gráfico táctil) y los imprime en una Index Everest-D V5.

## Requisitos
Windows y Python 3.12 (64 bits).

## Instalación (PowerShell, en la carpeta del proyecto)
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
python -m herramientas.traducciones compilar   # sin esto, todo sale en castellano
```
Si PowerShell no deja activar el entorno: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

## Ejecutar
```powershell
python -m imabraille            # abre la interfaz gráfica
python -m imabraille --version
```

El uso del programa está en `MANUAL.md`.

## Traducciones
Las cadenas están en `locale/<idioma>/LC_MESSAGES/imabraille.po`. Tras cambiar textos en el código o en un `.po`:
```powershell
python -m herramientas.traducciones extraer
python -m herramientas.traducciones actualizar
python -m herramientas.traducciones comprobar
python -m herramientas.traducciones compilar
```

## Manual en PDF
Cada `MANUAL*.md` lleva 8 capturas (`manual/capturas/<idioma>/`) con su texto alternativo. Para rehacerlas, cree antes el ejecutable; después genere los PDF accesibles (etiquetados, con marcadores, idioma y texto alternativo), que necesitan Microsoft Word:
```powershell
python -m herramientas.capturas_manual
```
```powershell
python -m herramientas.manual_pdf
```
Las capturas se toman con un `APPDATA` temporal, tema claro y envío a archivo, y la lista de impresoras se sustituye por una de ejemplo: no muestran nada del equipo. Quedan en `manual/MANUAL.<idioma>.pdf`; el ejecutable los incluye junto a los `.md`.

## Crear el ejecutable
Antes, compile los catálogos (`compilar`): sin los `.mo` el `.spec` se detiene. Para que el ejecutable ofrezca Tesseract, instale antes el extra `ocr` (`pip install -e ".[ocr]"`).
```powershell
python -m PyInstaller --noconfirm imabraille.spec
```
Queda en `dist\ImaBraille`: `ImaBraille.exe` (ventana) e `imabraille-consola.exe` (órdenes). Se distribuye la carpeta entera, que incluye liblouis, el SDK del Dot Pad y MathCAT (en `_internal\vendor`), los catálogos de idiomas (en `_internal\locale`), los cuatro manuales en Markdown y en PDF y las licencias de liblouis, el SDK del Dot Pad, MathCAT, latex2mathml, sounddevice, PortAudio, pywinrt, reportlab, openpyxl, et_xmlfile y svgelements (en `licencias`).

## Tests
```powershell
python -m pytest
```

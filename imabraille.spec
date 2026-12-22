# Ejecutable en modo carpeta: python -m PyInstaller --noconfirm imabraille.spec
# Salida en dist/ImaBraille: ImaBraille.exe (ventana) e imabraille-consola.exe (órdenes).
import shutil
from importlib.metadata import files
from pathlib import Path

# Catálogos compilados de la interfaz, en la misma ruta relativa: i18n.py los busca ahí.
catalogos = sorted(Path(SPECPATH).glob("locale/*/LC_MESSAGES/imabraille.mo"))
if len(catalogos) < 3:
    raise SystemExit("Faltan los .mo: python -m herramientas.traducciones compilar")
analisis = Analysis(
    ["imabraille/__main__.py"],
    pathex=["."],
    # En la misma ruta relativa que en el repositorio: traductor.py la busca ahí.
    datas=[
        ("vendor/liblouis", "vendor/liblouis"),
        ("imabraille/impresion/modelos.json", "imabraille/impresion"),
        ("imabraille/nucleo/legibilidad/perfiles.json", "imabraille/nucleo/legibilidad"),
        *((str(mo), str(mo.parent.relative_to(SPECPATH))) for mo in catalogos),
    ],
    # PortAudio, reportlab, openpyxl y pywinrt los añaden PyInstaller y sus hooks.
    excludes=["pytest", "tkinter"],
)
codigo = PYZ(analisis.pure)
ventana = EXE(
    codigo, analisis.scripts, exclude_binaries=True, name="ImaBraille", console=False, upx=False
)
consola = EXE(
    codigo, analisis.scripts, exclude_binaries=True, name="imabraille-consola", console=True, upx=False
)
COLLECT(ventana, consola, analisis.binaries, analisis.datas, upx=False, name="ImaBraille")
destino = Path(DISTPATH) / "ImaBraille"
# Manuales junto al ejecutable: Ayuda → Manual abre el del idioma de la interfaz.
for manual in ("MANUAL.md", "MANUAL.ca.md", "MANUAL.eu.md", "MANUAL.gl.md"):
    shutil.copy(Path(SPECPATH) / manual, destino)
# Manuales en PDF accesible, con capturas: python -m herramientas.manual_pdf
pdfs = sorted(Path(SPECPATH).glob("manual/MANUAL.*.pdf"))
if len(pdfs) < 4:
    raise SystemExit("Faltan los PDF del manual: python -m herramientas.manual_pdf")
for pdf in pdfs:
    shutil.copy(pdf, destino)
# Avisos y licencias, a la vista del usuario.
licencias = destino / "licencias" / "liblouis"
licencias.mkdir(parents=True, exist_ok=True)
for nombre in ("LEEME.md", "COPYING.LGPL-2.1.txt"):
    shutil.copy(Path(SPECPATH) / "vendor" / "liblouis" / nombre, licencias)
portaudio = destino / "licencias" / "portaudio"
portaudio.mkdir(parents=True, exist_ok=True)
shutil.copy(Path(SPECPATH) / "vendor" / "portaudio" / "LICENSE.txt", portaudio)
for paquete in ("sounddevice", "winrt-runtime", "reportlab", "openpyxl", "et_xmlfile", "svgelements"):
    textos = [f for f in files(paquete) if f.name.upper().startswith(("LICENSE", "LICENCE"))]
    if not textos:
        raise SystemExit(f"Falta la licencia de {paquete}.")
    carpeta = destino / "licencias" / paquete
    carpeta.mkdir(parents=True, exist_ok=True)
    for texto in textos:
        shutil.copy(texto.locate(), carpeta)

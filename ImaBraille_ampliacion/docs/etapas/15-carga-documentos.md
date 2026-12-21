# Etapa 15: carga de documentos

Lee: `docs/ESPECIFICACION_2.md` (Cargar documento).

Dependencias nuevas, que debes anotar en `CLAUDE.md`: `python-docx`, `odfpy` y `pypdfium2` (licencias permisivas; no uses PyMuPDF por su licencia AGPL). Para HTML usa `html.parser` de la biblioteca estándar.

Crea `nucleo/documentos/`:
- `modelo.py`: `Documento` con título y lista de bloques: `Titulo(nivel, texto)`, `Parrafo(texto)`, `Elemento_lista(nivel, texto)`, `Imagen(datos, texto_alternativo, incluida)`.
- Un lector por formato (`docx.py`, `odt.py`, `pdf.py`, `txt.py`, `html.py`) con la misma firma `leer(ruta) -> Documento`.
  - DOCX y ODT: respeta el orden real de párrafos e imágenes, los estilos de título y el texto alternativo.
  - PDF: texto por página, uniendo las líneas de un mismo párrafo y quitando guiones de fin de línea; imágenes con un tamaño mínimo de 100 × 100 px. Si una página no tiene texto, avisa de que puede estar escaneada.
  - TXT: detecta UTF-8 o cp1252; párrafos separados por línea en blanco.
- `cargar(ruta)` elige el lector por extensión y da errores comprensibles.

Tests: genera los documentos de prueba desde el propio test (con `python-docx`, `odfpy` y un PDF mínimo escrito a mano o con `pypdfium2`). No uses archivos externos. Un documento con título, dos párrafos, una lista y una imagen debe dar los bloques en orden en cada formato.

Terminada cuando: los tests pasan.

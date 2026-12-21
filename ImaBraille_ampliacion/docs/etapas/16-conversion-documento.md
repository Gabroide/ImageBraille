# Etapa 16: conversión íntegra de documentos

Conviene usar el modelo más capaz.

Lee: `docs/ESPECIFICACION_2.md` (Cargar documento), `docs/ESTADO.md` (resultado de la prueba mixta), firmas de `nucleo/documentos/`, `nucleo/documento_braille.py`, `nucleo/braille/maquetacion.py`, `nucleo/proceso.py`, `nucleo/proyecto.py`, `gui/ventana.py`.

Crea:
- `nucleo/conversion_documento.py`: `Documento` + opciones (tabla, página, distancia gráfica, preajuste por defecto) → lista de `PaginaBraille`. Las imágenes incluidas usan el flujo de imagen existente con su propia configuración y edición. Antes de cada imagen, en el texto, «Figura n» y su texto alternativo. Imágenes sin texto alternativo: avisa.
- Envío: si la prueba mixta fue bien, un solo trabajo. Si no, tramos consecutivos de texto y de gráfico como trabajos separados, en orden, con un resumen previo de cuántos trabajos son.
- `gui/panel_documento.py`: menú Archivo → Cargar documento (Ctrl+Mayús+O). Lista de bloques legible («Imagen 3, incluida, preajuste Diagrama, 1240 puntos»). Para cada imagen: incluir u omitir, abrir en el editor de imagen y volver al documento (Escape). Resumen: páginas de texto, páginas gráficas, imágenes omitidas y avisos.
- Convertir (F5), Exportar (`.ibe`, `.brf`, `.bra`) e Imprimir con el diálogo existente.
- `nucleo/proyecto.py`: versión 2 del formato, que guarda el documento original, las opciones y la edición de cada imagen. Los proyectos de versión 1 se siguen abriendo.

Tests: documento sintético con dos imágenes, una omitida → número correcto de páginas y orden; avisos; ida y vuelta del proyecto v2; abrir un proyecto v1.

Terminada cuando: se puede cargar un DOCX con imágenes, revisar una, convertir y exportar a `.ibe` sin ratón. Da al usuario un comando de prueba en papel.

# Especificación, segunda parte

Amplía `docs/ESPECIFICACION.md`. Donde se contradigan, manda este documento. Deja de estar fuera de alcance: texto braille, documentos de varias páginas y exportación a formatos braille.

## Menú Accesibilidad
Un diálogo «Apariencia» con vista previa en vivo. Aceptar guarda; Cancelar deshace; «Restablecer» vuelve a los valores por defecto.

| Ajuste | Valores |
|---|---|
| Tema | sistema, claro, oscuro, alto contraste (negro y amarillo), alto contraste (blanco y negro) |
| Tamaño de letra | 100 % a 300 %, en pasos de 25 |
| Tipo de letra | la del sistema o una lista corta de legibles (Atkinson Hyperlegible si está instalada, Verdana, Tahoma) |
| Indicador de foco | grosor 2 a 8 px, color, estilo (continuo o discontinuo) |
| Vista de puntos | tamaño del punto, color de puntos, de la imagen de fondo, del cursor y de la selección |
| Opacidad de la imagen de fondo | 0 a 100 % |
| Anuncios del editor | breves o detallados |

Atajos: Ctrl+más y Ctrl+menos cambian el tamaño de letra; Ctrl+0 lo restablece. Si Windows tiene activado el contraste alto, se respeta y se avisa de que el tema propio queda desactivado.

## Exportar
- Imagen: `.ibe` (trabajo para la impresora Index), `.brf` y `.bra` (la imagen dibujada con caracteres braille de 6 puntos).
- Texto y documento: `.ibe`, `.brf`, `.bra` y `.txt` con braille Unicode.

## Menú Texto
Ventana de tratamiento de textos con dos áreas: texto en tinta y braille.
- Convertir texto a braille y braille a texto.
- Tabla: español (grado 1), español contraído (estenografía, `es-g2`) y catalán.
- Mostrar el braille como Unicode (⠁⠃⠉) o como ASCII del formato elegido.
- Abrir `.txt`, `.brf` y `.bra`; guardar y exportar; imprimir.
- Formato de página: el de la página actual (caracteres por línea y líneas por página).

## Cargar documento
- Formatos: `.docx`, `.odt`, `.pdf` con texto (no escaneado), `.txt`, `.html`.
- Se extraen en orden los títulos, párrafos, listas e imágenes, con su texto alternativo.
- Panel de documento: lista de bloques; las imágenes se pueden incluir u omitir, y cada una se abre en el editor de imagen ya existente con su preajuste, filtros y borrado de puntos.
- Conversión íntegra: el texto pasa a braille con la tabla elegida y cada imagen incluida pasa a una página de gráfico, precedida en la página de texto por «Figura n» y su texto alternativo.
- El resultado se exporta (`.ibe`, `.brf`, `.bra`) o se imprime directamente.
- Se guarda como proyecto (`.imabraille` versión 2), conservando la edición de cada imagen.

## Limitaciones aceptadas
- Texto e imagen no comparten página: cada gráfico ocupa su propia página. Mezclarlos requiere el modo «floating dot», sin documentación.
- En `.brf` y `.bra` las imágenes pierden resolución, porque los puntos quedan en las posiciones fijas de las celdas de texto.
- Sin doble cara ni PDF escaneado (OCR).

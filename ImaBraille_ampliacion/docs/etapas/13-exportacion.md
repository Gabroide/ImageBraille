# Etapa 13: maquetación y exportación

Conviene usar el modelo más capaz.

Lee: `docs/FORMATOS_BRAILLE.md`, `docs/PROTOCOLO_INDEX.md` (estructura y ESC D), firmas de `nucleo/braille/`, `nucleo/pagina.py`, `nucleo/malla.py`, `impresion/index_v5.py`.

Crea:
- `nucleo/braille/maquetacion.py`: parte una lista de máscaras en páginas de CH × LP. Corta por palabras; una palabra más larga que la línea se parte con el guion braille de la tabla. Títulos: línea en blanco antes y después. Párrafos: sangría de 2 celdas. Listas: guion y sangría.
- `nucleo/braille/imagen_texto.py`: convierte una malla gráfica a celdas de texto como explica el documento (apartado «Imagen en BRF y BRA»).
- `nucleo/documento_braille.py`: modelo común `PaginaBraille` = página de texto (lista de líneas de máscaras) o página gráfica (malla). Todos los formatos se escriben a partir de una lista de páginas.
- `impresion/exportadores.py`: `.ibe` (texto en modo transparente, gráficos como ya se hacía), `.brf`, `.bra`, `.txt` Unicode. Y lectores de `.brf` y `.bra` que devuelven páginas de texto.
- `impresion/index_v5.py`: añade el modo transparente para páginas de texto. Amplía el decodificador para que lo entienda.
- Página de prueba física `prueba_texto_mixto`: una página de texto (abecedario y «Prueba de texto»), una gráfica (marco y F) y otra de texto. CLI: `prueba-mixta --salida salida/mixta.ibe`.
- Exportar imagen desde el menú Archivo, con los tres formatos.

Tests: maquetación (corte de palabras, palabra larga, títulos), vectores del modo transparente, línea de más de 127 celdas rechazada, ida y vuelta BRF y BRA, imagen a texto (una línea horizontal sigue siendo continua), decodificador del trabajo mixto.

Terminada cuando: los tests pasan. Termina pidiendo al usuario que imprima `mixta.ibe` y responda:
1. ¿Se leen bien las dos páginas de texto?
2. ¿Sale la página gráfica completa y en su propia hoja?
3. ¿Hay hojas en blanco de más o algo cortado?

Anota la respuesta en `docs/ESTADO.md`. Si falla la mezcla, la etapa 16 enviará cada tramo como un trabajo aparte.

# Etapa 14: menú Texto

Lee: `docs/ESPECIFICACION_2.md` (Menú Texto), firmas de `nucleo/braille/`, `impresion/exportadores.py`, `gui/ventana.py`, `gui/dialogo_imprimir.py`.

Crea:
- `gui/ventana_texto.py`: ventana propia (menú Texto → Tratamiento de textos, Ctrl+T) con dos áreas `TextCtrl` multilínea etiquetadas: «Texto en tinta» y «Braille». Barra con: tabla, sentido (a braille / a texto), representación del braille (Unicode, BRF o BRA) y botón Convertir (F5).
- Cada área anuncia líneas y caracteres en la barra de estado. Ir a la página n del braille (Ctrl+G).
- Abrir (`.txt`, `.brf`, `.bra`), guardar texto, exportar braille y imprimir con el diálogo existente, que debe aceptar páginas de texto.
- Avisar si la retrotraducción ha dejado signos sin traducir, indicando la línea.
- La apariencia de la etapa 11 se aplica también aquí.

Tests: la lógica sin ventana (conversión de la representación elegida a máscaras, mensaje de avisos).

Terminada cuando: se puede escribir un texto, convertirlo, revisarlo línea a línea con NVDA y exportarlo sin ratón.

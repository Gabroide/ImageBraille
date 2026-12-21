# Etapa 12: motor braille de texto

Conviene usar el modelo más capaz.

Lee: `docs/FORMATOS_BRAILLE.md` completo.

Instalación:
- Pide permiso para descargar la última versión de liblouis para Windows de 64 bits y colócala en `vendor/liblouis/` como indica el documento. Añade `vendor/liblouis/tables/` a `deny` de lectura en `.claude/settings.json` (son cientos de archivos). Solo lee las tablas si un test falla por ellas, y con `grep`.
- Anota en `CLAUDE.md`, en el stack: liblouis (DLL en `vendor/`).

Crea en `nucleo/braille/`:
- `celdas.py`: conversión entre máscara, Unicode, BRF, BRA (las dos variantes) y byte transparente de Index. Funciones puras, sin liblouis.
- `traductor.py`: `Traductor` que carga la DLL una sola vez. `a_braille(texto, tabla) -> list[int]` y `a_texto(mascaras, tabla) -> str`. Respeta los saltos de línea. Si la DLL falta, lanza un error con la solución para el usuario.
- `tablas.py`: las tres opciones con nombre visible y archivo.
- Verificación del formato BRA: si hay un `.bra` en `documentos/`, escribe un script en `herramientas/analizar_bra.py` que cuente caracteres y pruebe las dos variantes y las dos páginas de códigos, y muestre solo un resumen de 15 líneas. Decide con eso, anótalo en `docs/ESTADO.md` y ajusta el valor por defecto. Si no hay archivo, pídelo al usuario y continúa con ES_ANTIGUA.

Tests (marca con `skipif` los que necesitan la DLL):
- `celdas`: ida y vuelta de las 64 máscaras en todos los formatos y los vectores del documento.
- Español: «hola» y «Hola» (con signo de mayúscula), números, «ñ», «á», «ü».
- Catalán: «ç», «l·l», «à».
- Retrotraducción: ida y vuelta de 5 frases por tabla. Si alguna no vuelve igual por una limitación conocida de la tabla, el test lo documenta en lugar de ocultarlo.

Terminada cuando: los tests pasan con la DLL instalada.

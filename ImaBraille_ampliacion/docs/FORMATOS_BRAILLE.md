# Formatos braille y tablas

Referencia para las etapas 12 y 13. No busques otra información en la web salvo lo marcado «por verificar».

## Celdas
Máscara de 6 bits: punto 1 = bit 0, punto 2 = bit 1, punto 3 = bit 2, punto 4 = bit 3, punto 5 = bit 4, punto 6 = bit 5.
Unicode braille: `chr(0x2800 + máscara)`. La representación interna del programa es siempre esta máscara.

## BRF (North American Braille ASCII)
Carácter = `NABA[máscara]`, con
```python
NABA = ' A1B\'K2L@CIF/MSP"E3H9O6R^DJG>NTQ,*5<-U8V.%[$+X!&;:4\\0Z7(_?W]#Y)='
```
Al leer, acepta también minúsculas (`a`–`z`, `` ` ``, `{`, `|`, `}`, `~` equivalen a sus mayúsculas). Codificación ASCII. Líneas terminadas en CR LF, máximo CH caracteres, máximo LP líneas por página, salto de página con FF (0x0C).

## BRA (formato habitual de la ONCE) — por verificar
liblouis incluye dos tablas de visualización españolas, procedentes de odt2braille. Su correspondencia para 6 puntos es:
```python
ES_NUEVA = ' a,b.k;l\'cifímsp@e:h}o+r^djgÌntq_1?2-u<v{396óxé&"5*8>z=á%4w7#yú\\'   # tables/es-new.dis
ES_ANTIGUA = ' a,b.k;l\'cif/msp@e:h}o+r^djg|ntq_1?2-u<v{3960x$&"5*8>z=(%4w7#y)\\'  # tables/es-old.dis, solo ASCII
```
No se sabe cuál usan los `.bra` de la ONCE ni con qué página de códigos (cp1252 o cp850). La etapa 12 lo decide comparando con un `.bra` real: la ONCE publica sus documentos técnicos en ese formato (por ejemplo, el «Documento técnico B 1» en once.es). El usuario lo deja en `documentos/` y la etapa lo analiza con un script sin volcar el archivo entero al chat.
Mientras no se verifique, la tabla por defecto es ES_ANTIGUA y la elección es configurable.

## Tablas de traducción (liblouis)
| Opción | Tabla |
|---|---|
| Español | `es-g1.ctb` |
| Español contraído | `es-g2.ctb` |
| Catalán | `ca-g1.ctb` |

Para obtener puntos y no caracteres de una tabla de visualización, traduce con `mode=louis.dotsIO | louis.ucBrl` (salida en braille Unicode). La retrotraducción usa `louis.backTranslateString` con la misma tabla y el mismo modo.

Instalación en Windows: no hay rueda en PyPI (el paquete `louis` de PyPI es antiguo y no sirve). Usa la versión oficial para Windows de 64 bits de github.com/liblouis/liblouis/releases: copia `liblouis.dll`, la carpeta `tables` y el paquete `python/louis` en `vendor/liblouis/`, y carga la DLL desde ahí (`os.add_dll_directory`). Licencia LGPL 2.1: se distribuye la DLL sin modificar y se incluye el aviso de licencia.

## Impresión de texto en la Index (modo transparente)
Origen: filtro `textbrftoindexv3` de OpenPrinting, que se usa también para la V4. Por verificar en la V5 con la página de prueba de la etapa 13.
1. Mismo ESC D que en `PROTOCOLO_INDEX.md` (TD0, LS50, CH, LP).
2. Por cada línea no vacía: `1B 5C` (ESC \), un byte con la longitud (1 a 127), `00`, y la línea codificada byte a byte con `(m & 7) | ((m >> 3) & 7) << 4`, donde m es la máscara.
3. Cada línea termina en `0D 0A`. Las líneas vacías son solo `0D 0A`.
4. Salto de página: `0C`.
5. Fin de documento: `1A`.

Vectores (máscara → byte transparente): a 1 → `01`, l 7 → `07`, espacio 0 → `00`, dots 123456 63 → `77`.
Ejemplo: la línea «⠁⠇» es `1B 5C 02 00 01 07 0D 0A`.

## Página mixta en un solo trabajo — por verificar
No sabemos si la impresora acepta, en un mismo trabajo, páginas de texto en modo transparente y páginas gráficas (`1B 07` … `1B 06`) separadas por `0C`. La etapa 13 genera una prueba física con texto, gráfico y texto. Si falla, cada tramo se envía como trabajo independiente.

## Imagen en BRF y BRA
Las posiciones físicas de los puntos de texto (TD0, LS50) son: en una celda, columnas a 0 y 2,5 mm, filas a 0, 2,5 y 5 mm; celdas cada 6 mm en horizontal y cada 10 mm en vertical. Se convierte la malla gráfica (o las líneas ya filtradas) muestreando esas posiciones: un punto de texto se activa si hay un punto gráfico a menos de la mitad de la distancia gráfica. Después se aplica el mismo cierre de huecos que en la etapa 06 para que las líneas sigan siendo continuas dentro de lo posible.

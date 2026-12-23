# Manual de ImaBraille

ImaBraille convierte las líneas de una imagen en puntos braille y los imprime en una Index Everest-D V5 (y, de forma experimental, en otros modelos Index V5). También pasa textos y documentos completos a braille, estudia funciones matemáticas y dibuja gráficas, figuras geométricas y gráficos estadísticos táctiles. Todo se puede hacer con el teclado. La interfaz está en castellano, catalán, euskera y gallego; F1 abre este manual en el idioma de la interfaz.

## Abrir el programa
Abra `ImaBraille.exe`. Debe estar en su carpeta, junto a `_internal`: no mueva el archivo suelto.

Con una imagen, la ventana tiene seis paneles: opciones, líneas, rótulos, regiones, vista y revisión de legibilidad. Pase de uno a otro con F6 y Mayús+F6. La barra de estado muestra cada aviso.

![Ventana principal con una imagen abierta. A la izquierda, el panel de opciones: papel A4 vertical, margen de 10 mm, distancia de 2 mm, preajuste Dibujo de líneas y opciones de detección. En el centro, el panel de líneas con 4 líneas activadas y, debajo, el de rótulos con el rótulo a: CASA. A la derecha, el panel de regiones con 3 regiones y la vista de puntos con el dibujo de una casa; debajo de la vista, el panel de revisión dice: Legibilidad 70, 2 errores. La barra de estado dice: Detección terminada.](manual/capturas/es/principal.png)

## Uso paso a paso
1. **Abra una imagen** con Ctrl+O (PNG, JPG, BMP, TIFF o WebP). También abre dibujos `.svg` y archivos `.ggb` de GeoGebra: vea sus secciones. Funcionan mejor los dibujos de líneas oscuras sobre fondo claro.
2. **Elija el papel** en el panel de opciones: tamaño, orientación, margen y distancia entre puntos. Hágalo antes de editar: cambiarlo después borra los puntos editados a mano, y el programa pide confirmación.
3. **Elija un preajuste**. El cálculo empieza solo tras cada cambio. La barra de estado avisa al terminar.
4. **Revise las líneas** en el panel de líneas. Cada fila dice número, orientación, longitud, color y si está activada; si no lo está, dice por qué. Con Espacio activa o desactiva la línea elegida. Lo que decida a mano manda sobre los filtros; «Quitar ajustes manuales» lo anula.
5. **Revise los rótulos y las regiones**, si los hay: vea las dos secciones siguientes.
6. **Edite los puntos** en la vista: mueva el cursor con las flechas y ponga o quite puntos con Espacio. Con F2 se recorre lo que puede leerse mal: vea «Revisar la legibilidad».
7. **Guarde el proyecto** con Ctrl+S. Conserva la imagen, las opciones, los rótulos, las tramas y la edición, pero no el historial de deshacer.
8. **Imprima** con Ctrl+P. Lea el resumen, elija por dónde enviar, las copias y los impactos, y pulse Enviar. Con Ctrl+Mayús+X se exporta sin imprimir: vea «Formatos de exportación».

## Rótulos de la imagen
Al abrir una imagen, el programa busca el texto que contiene con el reconocimiento de texto (OCR) de Windows. Cada rótulo encontrado se quita del dibujo, para que sus letras no salgan como puntos, y recibe una clave: a, b, c… Al imprimir o exportar sale antes una página de texto con la leyenda, por ejemplo «a: Río Ebro».

El reconocimiento se equivoca: **revise siempre la lista** del panel de rótulos. Cada fila dice la clave, el texto, dónde está, la confianza y si se omite del dibujo. La confianza es una estimación del programa.

- **Corregir el texto**: Entrar.
- **Borrar un rótulo**: Supr. Lo que haya en su zona vuelve a detectarse como líneas. Sirve para quitar los falsos.
- **Añadir uno que falta**: en la vista, lleve el cursor a su sitio o seleccione la zona con Mayús y las flechas. Después pulse «Añadir en la posición marcada».
- **Dibujar como líneas**: el rótulo se dibuja con puntos, sin clave ni leyenda.
- **Buscar ahora** (Alt+H): repite la búsqueda, por ejemplo con otro idioma. Conserva los rótulos corregidos o escritos a mano.

Para que no busque nada, desmarque «Buscar rótulos al abrir una imagen» (Alt+B). La elección y el idioma se recuerdan.

### Instalar el idioma del reconocimiento
Si el idioma no está en Windows, la lista lo dice y el panel explica qué hacer. Hay dos formas:
- En Windows: Configuración, Hora e idioma, Idioma y región. Añada el idioma con su reconocimiento de texto.
- En PowerShell abierto como administrador:

```powershell
Add-WindowsCapability -Online -Name "Language.OCR~~~es-ES~0.0.1.0"
```
Para el catalán, el euskera o el gallego, cambie `es-ES` por `ca-ES`, `eu-ES` o `gl-ES`, si Windows lo ofrece. Después reinicie el programa. Si Windows no tiene el idioma de los contenidos, el programa usa el castellano y lo avisa. Tesseract, que es opcional, sí tiene los cuatro idiomas (ver «Instalar Tesseract»).

### Claves braille en el dibujo
- **A 2,5 mm**, la clave se escribe con letras braille. Tras la z siguen aa, ab… Es la distancia recomendada si hay rótulos.
- **A 2,0 y 1,6 mm** no caben letras: en cada sitio hay un rombo, y la leyenda sigue el orden de lectura, de arriba abajo y de izquierda a derecha.

Si la clave no cabe en el sitio del rótulo, se pone en el hueco libre más cercano, unida con una línea guía de puntos. Si tampoco cabe, el programa avisa y la clave solo sale en la leyenda. Para hacer sitio, use 2,5 mm con papel A3 o quite líneas.

## Regiones y tramas
Una región es una zona encerrada por las líneas del dibujo, como un país en un mapa. El panel de regiones las numera en orden de lectura y dice su nombre, su trama, su superficie y sus vecinas.

1. Elija una región en la lista: la vista la resalta.
2. Elija su trama. Supr la quita.
3. Cambie el nombre con Entrar. Si hay un rótulo dentro, la región ya lleva su texto; con el nombre vacío se vuelve a él.

«Asignar tramas automáticamente» da una trama a las regiones que no la tienen, distinta de la de sus vecinas, y deja sin ella las pequeñas.

| Trama | Cómo se nota |
|---|---|
| Punteado disperso | Puntos sueltos, separados |
| Punteado denso | Puntos sueltos, más juntos |
| Rayado horizontal, vertical o diagonal | Líneas en esa dirección |
| Cuadrícula | Líneas horizontales y verticales cruzadas |

La trama deja un margen vacío junto a las líneas y las claves, para que se sigan notando. La leyenda dice qué región lleva cada una, por ejemplo «Rayado horizontal: Francia».

El programa avisa si dos regiones vecinas llevan la misma trama, si hay más de 5 distintas o si una región es demasiado pequeña. Si una zona no aparece en la lista, su contorno está abierto: actívelo en el panel de líneas o pruebe otro preajuste.

Los rótulos y las tramas solo funcionan con imágenes sueltas, no con las de un documento ni con la orden `convertir`.

## Abrir dibujos SVG
Un SVG guarda líneas, no píxeles. El programa usa las del archivo, sin detectarlas. Se abre con Ctrl+O, como una imagen: sus textos pasan a ser rótulos.

Aparece un panel más, el de elementos importados, con los avisos, las capas y las líneas de cada una:
- **Ocultar o mostrar** una capa o una línea: Espacio. Ocultar una capa no quita sus textos: bórrelos en el panel de rótulos.
- **«Poner las tramas de los rellenos»** da una trama a cada color de relleno; el blanco queda sin trama. Sustituye los nombres y las tramas que ya tengan las regiones, y el programa pide confirmación.
- **«Tamaño real»** dibuja el SVG con sus medidas. Solo sirve si el archivo las da en milímetros, centímetros, pulgadas o puntos y si cabe en el papel. Cambiarlo borra los puntos editados a mano.

Los avisos dicen lo que cambia. Las líneas discontinuas se dibujan continuas. Los recortes, máscaras, filtros y puntas de flecha se ignoran, y también lo que queda fuera de la hoja. En las imágenes incluidas dentro del archivo se detectan las líneas como en cualquier otra; las enlazadas no se cargan.

## Cargar un documento
Sirven `.docx`, `.odt`, `.pdf` (también escaneados), `.txt` y `.html`. Los `.doc` y `.rtf` se guardan antes como `.docx`.

1. **Cargue el documento** con Ctrl+Mayús+O. Aparece la lista de bloques: títulos, párrafos, listas e imágenes, en orden.
2. **Elija la tabla braille, el preajuste de las imágenes y el papel**. Cambiar el papel borra los puntos editados a mano en las imágenes, y el programa pide confirmación.
3. **Revise las imágenes**. En la lista, Espacio incluye u omite la imagen elegida y Entrar la abre en el editor, con sus propias opciones y puntos. Escape vuelve al documento.
4. **Convierta** con F5. El resumen dice cuántas páginas salen y los avisos.
5. **Imprima** con Ctrl+P, **exporte** con Ctrl+Mayús+X o **guarde el proyecto** con Ctrl+S. El proyecto conserva el documento y la edición de cada imagen.

### Texto e imágenes no comparten página
Cada imagen ocupa una página entera. La página de texto anterior termina con «Figura 1» y su texto alternativo, y el texto sigue en una página nueva. La impresora no tiene documentado cómo mezclar los dos modos en una hoja.

Al imprimir, también a doble cara, cada tramo de texto o de gráficos se envía como un trabajo aparte, en orden. Si se guarda en archivo, salen `nombre-1.prn`, `nombre-2.prn` y siguientes.

### Qué no se carga
- Las notas al pie y las imágenes EMF, WMF, SVG o dañadas: el programa avisa.
- El número de las listas numeradas de DOCX, ODT y HTML. En TXT y PDF se conserva.
- En HTML, las imágenes de Internet.
- En PDF los títulos y párrafos se deducen de la letra y la posición: revise el orden. Los encabezados y números de página salen como texto.

### PDF escaneados
Si alguna página del PDF es una imagen, sin texto, el programa ofrece reconocerla. Solo desde la ventana principal: el lote y la orden `convertir` cargan el PDF sin reconocer.

1. **Elija las páginas y el motor**. La lista trae marcadas todas las escaneadas. El motor es el OCR de Windows o Tesseract, si está instalado. El idioma es el de los textos (menú Accesibilidad, Idioma). Pulse «Reconocer» o, para cargar el PDF sin ellas, «No reconocer».
2. **Espere**. El progreso dice qué página se reconoce; Cancelar detiene el trabajo.
3. **Revise el texto de cada página**. Es un texto editable: un párrafo por línea, «# » delante de un título (una almohadilla por nivel), «- » delante de un elemento de lista y «[Imagen 1]» donde va una figura; si borra esa línea, la figura no se incluye. F7 lleva a la siguiente palabra dudosa y Mayús+F7 a la anterior; la lista «Palabras dudosas» también las muestra. «Aceptar página» pasa a la siguiente. Cancelar, tras confirmarlo, carga el PDF sin el texto reconocido.

El programa reconstruye párrafos, títulos, listas, dos columnas y figuras, y une las palabras partidas con guion al final de la línea. Es una estimación: revise siempre el resultado. Las palabras dudosas son una ayuda, no una garantía: también puede haber errores sin marcar. El texto revisado se guarda en el proyecto.

![Diálogo Reconocer páginas escaneadas. Dice que estas páginas no tienen texto y pide marcar las que se quieren reconocer; la Página 1 está marcada. En Motor de reconocimiento está elegido OCR de Windows y Tesseract está desactivado, con la nota de que no está instalado. Botones Reconocer y No reconocer.](manual/capturas/es/escaneado.png)

### Instalar Tesseract (opcional)
Tesseract es otro motor de reconocimiento, libre. Suele reconocer mejor que el de Windows, da una confianza real de cada palabra y tiene catalán, euskera y gallego.

1. Descargue el instalador de Windows desde la página del proyecto Tesseract (enlace «Tesseract at UB Mannheim» de su documentación) e instálelo.
2. En el instalador, en «Additional language data», marque «Spanish», «Catalan», «Basque» y «Galician». Sus códigos son `spa`, `cat`, `eus` y `glg`. Si ya lo tiene instalado, copie los archivos `.traineddata` que falten en la carpeta `tessdata` de Tesseract.
3. Añada la carpeta de Tesseract (normalmente `C:\Program Files\Tesseract-OCR`) a la variable `Path` de Windows y reinicie el programa.

Si se usa el código fuente, instale además el paquete con `pip install -e ".[ocr]"`. El ejecutable lo incluye solo si se creó con ese paquete instalado. Sin Tesseract, la opción aparece desactivada y lo explica.

## Convertir varios archivos a la vez
«Convertir por lotes» (Ctrl+B, en el menú Archivo) convierte todas las imágenes y los documentos de una carpeta con las mismas opciones.

1. Pulse «Elegir carpeta» o «Elegir archivos». «Incluir subcarpetas» busca también dentro de ellas. La lista muestra lo que se convertirá.
2. Compruebe la carpeta de salida. Se propone `braille`, dentro de la carpeta elegida.
3. Elija el papel, el preajuste, la tabla braille de los documentos y el formato: `.ibe`, `.brf`, `.bra` o uno de los dos `.pdf`: la copia en tinta o el PDF para papel microcapsulado, que usa las últimas opciones de su diálogo.
4. Pulse Empezar. El programa dice cada archivo que termina. Cancelar o Escape paran el lote y conservan lo ya convertido.
5. Al terminar, lea el resultado. Desde ahí se abre la carpeta de salida, se ve el informe y se imprime todo.

- **Si un archivo falla**, el lote sigue con el siguiente. El informe, `informe_lote.txt`, dice la causa y los avisos de cada uno.
- **Nunca se sustituye un archivo**: si el nombre ya existe, el nuevo lleva un número.
- **Todo se guarda en una sola carpeta**, también lo que estaba en subcarpetas.
- **No se buscan rótulos ni se ponen tramas.** Para eso, abra la imagen suelta. Los textos de un SVG sí llevan clave y leyenda.
- **Para tener el braille y la copia en tinta**, haga dos lotes: uno en `.ibe` y otro en `.pdf`.

![Diálogo Convertir por lotes. A la izquierda, los botones Elegir carpeta y Elegir archivos, la casilla Incluir subcarpetas, la lista de archivos que se convertirán, todavía vacía, y la carpeta de salida. A la derecha, papel, orientación, margen, distancia, preajuste, tabla braille de los documentos, formato de salida (.ibe), progreso y resultado. Abajo, Empezar y Cancelar.](manual/capturas/es/lotes.png)

## Menú Texto: tratamiento de textos
Se abre con Ctrl+T, en otra ventana con dos áreas: texto en tinta y braille. Usa el papel elegido en la ventana principal.

1. Escriba el texto o ábralo con Ctrl+O (`.txt`, `.brf` o `.bra`).
2. Elija la tabla, el sentido (texto a braille o braille a texto) y la representación del braille.
3. Pulse F5. El foco pasa al resultado, que ya está repartido en líneas y páginas.
4. Guarde el texto en tinta con Ctrl+S, exporte el braille con Ctrl+Mayús+X o imprímalo con Ctrl+P.

Si la conversión sustituye algo escrito a mano, el programa pide confirmación. De braille a texto, lo que no se puede traducir aparece como `\456/` (los puntos del signo) y el programa dice en qué línea está.

![Ventana Tratamiento de textos. Arriba, las listas Tabla (Español), Sentido (Texto a braille) y Representación del braille (Unicode) y el botón Convertir. Debajo, dos áreas: a la izquierda, el texto en tinta «ImaBraille. Braille 2026.»; a la derecha, el mismo texto en braille Unicode. La barra de estado da las líneas y los caracteres de cada área.](manual/capturas/es/textos.png)

### Fórmulas en código matemático
Las fórmulas salen en código matemático braille (CMU) con todas las tablas. Si falta la biblioteca que las convierte, las gráficas, las figuras y los gráficos estadísticos las escriben con palabras.

- **En un texto o en una ficha** (enunciado y solución), escriba la fórmula en LaTeX entre dos signos `$`: `El área es $\pi r^2$`. Para escribir un dólar, ponga `\$`.
- **En un documento HTML**, las fórmulas MathML (`<math>`) se convierten solas. En los demás documentos, el signo `$` es un dólar.
- **Modo matemático** (Ctrl+Mayús+M, en el tratamiento de textos): convierte la línea en la que está el cursor y muestra su braille, sin cambiar el texto. Si la línea no lleva `$`, toda ella es una fórmula. Escape cierra.

Una fórmula no se parte si cabe en una línea. Si no cabe, se corta después de un operador. Una fórmula mal escrita da un error que dice cuál es. La orden `prueba-cmu` hace una prueba con 20 fórmulas para revisarlas en papel.

El modo matemático sirve para comprobar una fórmula antes de convertir todo el texto. Por ejemplo, con el cursor en una línea que diga `\frac{x+1}{2}`, muestra su braille; al cerrar, el cursor sigue en la misma línea.

Algunos ejemplos de LaTeX:

| Se escribe | Es |
|---|---|
| `$\frac{a}{b}$` | Fracción de a entre b |
| `$x^{2}$`, `$x_{1}$` | Potencia y subíndice |
| `$\sqrt{x}$`, `$\sqrt[3]{x}$` | Raíz cuadrada y cúbica |
| `$\operatorname{sen} x$` | Seno, escrito «sen» |

La conversión la hace la biblioteca MathCAT, que ya viene con el programa. Para sustituirla por una versión nueva hay que recompilarla con Rust; los pasos están en `licencias\mathcat\LEEME.md`, dentro de la carpeta del programa, y se hacen en el código fuente de ImaBraille, no en el programa instalado.

## Menú Matemáticas: gráficas de funciones
«Nueva gráfica» (Ctrl+M) abre un asistente para dibujar hasta 3 funciones. El título dice el paso en que está. Alt+S pasa al siguiente y Alt+A vuelve al anterior. La gráfica usa el papel elegido en la ventana principal: elíjalo antes.

1. **Tipo de función**: elija una función o una función a trozos, y su tipo.
2. **Parámetros**: escriba los valores. El cuadro «Fórmula resultante» dice cómo queda. Si un valor no es válido, el error se lee al salir del campo.
3. **Tramos**: solo en las funciones a trozos.
4. **Funciones**: la lista de las que lleva la gráfica, 3 como máximo. «Añadir» y «Editar» abren los pasos anteriores. «Cambiar estilo» elige la línea: continua, discontinua o punteada; si otra función ya la lleva, se intercambian.
5. **Estudio**: se calcula solo; puede tardar unos 15 segundos por función. Con varias, hay un nodo para cada una y otro con los puntos de corte. Se recorre con las flechas. Ctrl+C copia un apartado y Ctrl+Mayús+C, todo.
6. **Regiones**: opcional; Alt+S lo salta. Una región puede estar bajo una curva, entre dos funciones o ser la solución de una inecuación, y se rellena con una trama. Entre dos funciones se proponen como límites sus dos primeros cortes. Si al terminar se avisa de que es demasiado pequeña para la trama, use un rango menor de x y de y.
7. **Ventana y opciones**: la parte del plano que se dibuja, el paso de las marcas, los puntos notables, la cuadrícula, las asíntotas y la tabla braille, que también decide el idioma del texto.

«Ver fórmulas» elige si las fórmulas se leen en pantalla con palabras («x al cuadrado», «x menor que 10») o con signos («x²», «x < 10»). Con signos, `x ∈ ℝ` significa todos los números reales, y `f(x) → 2`, que la función tiende a 2. Esto no cambia el braille: vea «Fórmulas en código matemático».

Al terminar, la gráfica se abre en su propia ventana, con el mismo editor de puntos que las imágenes. Desde ahí se puede:
- **Guardar el proyecto** con Ctrl+S. Conserva las funciones, las regiones, la ventana, las opciones y los puntos editados. Se abre con Ctrl+Mayús+P desde la ventana principal; el estudio se vuelve a calcular.
- **Imprimir** con Ctrl+P o **exportar** con Ctrl+Mayús+X: salen las páginas con el estudio, la escala y la leyenda, y después la gráfica.
- **Exportar en tinta** una imagen PNG para quien ve. No lleva los puntos editados a mano.

![Primer paso del asistente Nueva gráfica: «Paso 1 de 6. Tipo de función». Tiene las listas Definición (una función), Tipo de función (Lineal) y Ver fórmulas (con palabras), y los botones Anterior, Siguiente y Cancelar.](manual/capturas/es/grafica.png)

### Varias funciones
Se llaman a, b y c. Cada una lleva su clave junto a la curva y un estilo de línea distinto: continua, discontinua o punteada. Las claves son letras solo a 2,5 mm; con otra distancia son rombos iguales, y la leyenda da su orden de arriba abajo. Cada corte entre dos curvas lleva un aspa, y la página de texto da sus coordenadas.

Ejemplo, x² y x + 2 con la zona que encierran:
1. Elija una función cuadrática con a = 1, b = 0 y c = 0.
2. En el paso Funciones pulse Añadir y elija una lineal con m = 1 y n = 2.
3. En el estudio, el nodo de los puntos de corte dice (−1, 1) y (2, 4).
4. En Regiones pulse Añadir, elija entre dos funciones y una trama. Los límites propuestos ya son −1 y 2.
5. En el último paso, reduzca el rango: x de −3 a 3 e y de −1 a 6. Con el rango automático la zona puede quedar pequeña para la trama.

### Recorrer la gráfica con el teclado
En la ventana de la gráfica, F8 entra en el modo exploración. Las flechas izquierda y derecha siguen la curva y el programa dice x, y y si crece o decrece. Avisa de los puntos notables, las uniones de tramos, las discontinuidades y las zonas fuera del dominio o de la ventana.

- **Ctrl+Izquierda y Ctrl+Derecha** saltan de un punto notable a otro.
- **Arriba y Abajo** cambian de función sin cambiar x.
- **Ctrl+I** repite el anuncio y **Ctrl+R** lee el resumen del estudio.
- **El paso** se elige en el menú Explorar: una décima de marca, una marca entera u otro valor.

Los anuncios van en el idioma de la tabla braille elegida. F8 o Escape vuelven a la edición de puntos. Espacio y Supr cambian puntos también durante la exploración.

### Oír la gráfica
F9 reproduce un barrido de izquierda a derecha de la función activa, la de la exploración. Mayús+F9 reproduce todas a la vez, cada una con su timbre. Escape lo corta. El tono es más agudo cuanto mayor es y, y el sonido pasa del oído izquierdo al derecho: se aprecia mejor con auriculares.

| Se oye | Significa |
|---|---|
| Un clic | La curva cruza el eje x |
| Una campana | Máximo o mínimo |
| Dos clics seguidos | Discontinuidad |
| Silencio | Fuera del dominio |
| Tono que tiembla | La curva sale de la ventana por arriba o por abajo |

En la exploración, cada paso suena con un tono corto. En el menú Sonido se exporta el barrido a un archivo WAV y se abren las opciones: duración, frecuencias, volumen, señales y tono de cada paso. Valen para todas las gráficas y se recuerdan.

Si no hay ningún dispositivo de audio, el programa avisa; la exportación a WAV sigue funcionando. Si conecta uno con el programa abierto, reinícielo.

### Tipos de función
| Tipo | Forma | Condiciones |
|---|---|---|
| Lineal | m·x + n | |
| Cuadrática | a·x² + b·x + c | a distinto de 0 |
| Polinómica | coeficientes desde el término independiente, separados por `;` | grado de 1 a 6 |
| Racional | un polinomio partido por otro | grado 4 como máximo |
| Exponencial | a·b^(c·x + d) + k | b positiva y distinta de 1 |
| Logarítmica | a·log_b(c·x + d) + k | b positiva y distinta de 1 |
| Trigonométrica | A·f(B·x + C) + D | f es seno, coseno o tangente; B distinto de 0 |
| Valor absoluto | a·\|x − h\| + k | |
| Raíz | a·ⁿ√(x − h) + k | n entero, 2 o más |
| Expresión libre | la que escriba | vea la tabla siguiente |

Ejemplo de polinómica: `-4; 0; 1` es x² − 4. Los valores admiten coma decimal, fracciones (`3/4`), `pi` y `e`.

### Qué se puede escribir en una expresión
| Se escribe | Significa |
|---|---|
| `+` `-` `*` `/` `^` y paréntesis | Operaciones; `x^2` es x al cuadrado |
| `2x`, `3(x+1)` | La multiplicación se puede omitir. `1/2x` es un medio por x |
| `sen(x)` o `sin(x)`, `cos(x)`, `tan(x)` | Trigonométricas, en radianes |
| `ln(x)`, `log(x; 10)` | Logaritmo neperiano y logaritmo con su base, que es obligatoria |
| `raiz(x)`, `raiz(x; 3)` | Raíz cuadrada y raíz de otro índice |
| `abs(x)`, `exp(x)` | Valor absoluto y e elevado a x |

Las funciones llevan siempre paréntesis y la variable es `x`. Para la raíz cúbica de números negativos use `raiz(x; 3)`: `x^(1/3)` solo vale desde 0.

### Funciones a trozos
Cada tramo tiene su función, un límite inferior y otro superior. Un límite puede ser un número, incluido o excluido, o infinito.

Por ejemplo, x² si x es menor que 0, y x + 1 si es mayor o igual que 0:
1. Elija «función a trozos», tipo cuadrática, y siga. Desmarque «El límite superior es más infinito», escriba 0 y déjelo excluido.
2. En la lista de tramos pulse Añadir. Elija lineal; el límite inferior ya es 0, incluido. Escriba 1 en la ordenada en el origen.
3. En la lista puede editar, subir, bajar o eliminar tramos. Pulse Siguiente para ver el estudio.

Dos tramos no se pueden solapar ni incluir el mismo punto. Puede haber huecos: quedan fuera del dominio. Un tramo no puede ser un solo punto.

### Símbolos táctiles
Cada X es un punto en relieve.

| Símbolo | Forma | Significado |
|---|---|---|
| Cuadrado relleno | 3 por 3 puntos | Extremo de tramo o de dominio incluido |
| Cuadrado hueco | 5 por 5 puntos, vacío por dentro | Punto excluido: la curva llega, pero ese punto no es de la función |
| Aspa | 3 por 3 puntos, en forma de X | Punto notable: raíz, máximo, mínimo o inflexión |
| Línea continua | | La curva y los ejes |
| Línea de puntos muy espaciados | Un punto y tres huecos | Asíntota |
| Marca corta en un eje | Un punto a cada lado | Un paso de la escala |
| Marca larga en un eje | Dos puntos a cada lado | Cinco pasos |
| Punta de flecha | | Sentido positivo del eje |
| Puntos sueltos | | Cuadrícula, en los cruces de las marcas largas |

```
Incluido   Excluido   Notable
XXX        XXXXX      X.X
XXX        X...X      .X.
XXX        X...X      X.X
           X...X
           XXXXX
```

La página de texto lleva la escala, la leyenda y los puntos de izquierda a derecha con sus coordenadas, porque los rótulos no caben en la gráfica.

### Limitaciones
- **Resultados aproximados**: si un cálculo exacto tarda más de 3 segundos, se hace con números. El estudio dice qué apartados son aproximados; en ellos podría faltar algo.
- **Infinitos puntos**: de una función periódica se detalla un periodo. Si no es periódica, como `x*sen(x)`, se estudian unos 100 puntos.
- **Detalles aplastados**: si la función crece mucho, la propuesta automática deja pequeña la parte central. Reduzca el rango en el último paso.
- **Símbolos muy juntos**: si dos no caben, se dibuja el más importante. El otro sigue en la lista de puntos, y el programa avisa.
- **Ventana**: se rechaza si las marcas quedan demasiado juntas o un periodo ocupa menos de 8 puntos.
- **Enteros con palabras en braille**: en las páginas de texto solo van en código matemático las fórmulas, las fracciones, las raíces, las potencias y π. «Menos 2» sigue con palabras.
- **Símbolos sin comprobar en papel**: revise una prueba impresa antes de usarlos en clase.

## Figuras geométricas
«Nueva figura» (Ctrl+Mayús+M, en el menú Matemáticas) abre un asistente de tres pasos. Usa el papel elegido en la ventana principal.

1. **Plano**: si se dibujan los ejes, la escala y la tabla braille, que decide también el idioma del texto. La escala puede ajustarse a la página o ser real, para medir con regla: entonces se escribe cuántos milímetros mide 1 unidad.
2. **Elementos**: la lista de la figura. «Añadir» abre un diálogo donde se elige el elemento, cómo se define y sus datos. También se puede editar, eliminar, subir y bajar.
3. **Propiedades**: las medidas de la figura y los avisos, en un árbol. Ctrl+C copia un apartado y Ctrl+Mayús+C, todo.

### Elementos
| Elemento | Cómo se define |
|---|---|
| Punto | Sus coordenadas |
| Segmento | Dos puntos; un punto, dirección y longitud; o la altura desde un punto a una base |
| Recta y semirrecta | Dos puntos, o un punto y una dirección |
| Triángulo | Tres lados; dos lados y el ángulo que forman; un lado y sus dos ángulos; dos lados y el ángulo opuesto al primero; o tres vértices |
| Rectángulo, cuadrado, rombo, paralelogramo y trapecio | Sus lados, ángulos, altura o diagonales |
| Polígono | Sus vértices en orden |
| Polígono regular | Número de lados, de 3 a 30, y lado o radio |
| Circunferencia y círculo | Centro y radio, o tres puntos |
| Arco y sector | Centro, radio y ángulos |
| Elipse | Centro, semiejes y giro |
| Ángulo marcado | El vértice y un punto de cada lado |

El círculo y el sector se pueden rellenar; la circunferencia y el arco son solo la línea. Los ángulos van en grados.

### Escribir puntos y marcas
Un punto se escribe de tres formas:
- **El nombre** de uno ya definido: `A`. Solo valen los de elementos anteriores de la lista.
- **Sus coordenadas**, separadas por punto y coma: `2; 3`.
- **Nombre y coordenadas**, para poder usarlo después: `A = 2; 3`.

Los lados y los vértices que llevan marca se escriben separados por comas, `AB, CD`, o con la palabra `todos`.

| Marca | Cómo se nota |
|---|---|
| Ángulo recto | Un cuadrado en el vértice |
| Lados iguales | Uno, dos o tres trazos cortos que cruzan el lado |
| Lados paralelos | Una flecha en el lado |
| Relleno | Una trama, como en las regiones de una imagen |

Los puntos con nombre llevan claves braille: letras a 2,5 mm y rombos a 2,0 y 1,6 mm. La página de texto dice a qué corresponde cada una.

Si otro elemento usa los puntos del que quiere eliminar o mover, el programa no lo permite y dice por qué. Si hay dos triángulos con las medidas dadas, pregunta cuál.

### Ejemplo: triángulo rectángulo con su altura
1. En Elementos pulse Añadir y elija triángulo, «dos lados y el ángulo que forman». Escriba b = 4, A = 90 y c = 4. Los vértices se llaman A, B y C.
2. En «Vértices con marca de ángulo recto» escriba `A`. En «Lados iguales, con 1 trazo» escriba `AB, CA`. Acepte.
3. Añada un segmento definido por «altura, perpendicular desde un punto»: desde `A`, con la base de `B` a `C`.
4. Pulse Siguiente, revise las propiedades y pulse Terminar.

La figura se abre en su propia ventana, con el editor de puntos. Se guarda, se exporta y se imprime como una gráfica. De una figura guardada se pueden cambiar los puntos, pero no los elementos.

## Gráficos estadísticos
«Nuevo gráfico estadístico» (Ctrl+Alt+M, en el menú Matemáticas) abre un asistente de tres pasos.

1. **Datos**: escríbalos o péguelos, uno por línea, o pulse «Importar CSV o XLSX». El programa dice cuántos datos y series ha leído. Si hay un error, dice su línea y su columna.
2. **Gráfico**: el tipo, sus opciones, si la página de texto lleva la tabla de datos y la tabla braille.
3. **Resumen**: las medidas y los avisos, en un árbol que se puede copiar. Si el gráfico no se puede dibujar, dice por qué y no deja terminar.

### Cómo se escriben los datos
Cada línea es una categoría y de uno a tres valores, separados por punto y coma o tabulador:
```
Curso;Chicos;Chicas
Primero;12;14
Segundo;10,5;9
Tercero;8;13
```
- Vale también una lista de números, para un histograma, o una lista de palabras, que se cuentan.
- Los decimales llevan coma. Un número como `1.234` es dudoso: el programa pide escribirlo de otra forma.
- «Primera línea» dice si es de títulos o un dato. Normalmente se decide sola; en una lista de palabras con título, elija «es de títulos».
- De un libro de Excel se elige la hoja. Los `.xls` antiguos se guardan antes como `.xlsx`.

### Tipos de gráfico
| Tipo | Para qué sirve | Límites |
|---|---|---|
| Barras verticales u horizontales | Comparar categorías, con hasta 3 series | En A4 vertical a 2,5 mm caben 12 verticales o 19 horizontales |
| Histograma | Repartir números en intervalos | Solo la primera serie |
| Sectores | Partes de un total | Hasta 6 sectores, sin negativos; solo la primera serie |
| Líneas | Evolución | El eje vertical puede no empezar en 0 |
| Dispersión | Relación entre dos variables; la primera columna es x | Solo la primera serie |

- **Sectores pequeños**: «Reunir los sectores pequeños en Otros» junta los menores del 5 % y los que pasan de 6.
- **Varias series de barras**: cada una lleva su trama, pero en las barras estrechas no cabe. Entonces se reconoce por su lugar en el grupo, y el programa avisa.
- **Claves**: cada categoría lleva la suya y la página de texto dice cuál es. El histograma no lleva claves: el texto numera los intervalos.

El gráfico se abre en su propia ventana, con el editor de puntos. De uno guardado se pueden cambiar los puntos, pero no los datos.

## Abrir archivos de GeoGebra
Los archivos `.ggb` se abren también con Ctrl+O. Primero un cuadro dice qué no se ha podido importar, si hay algo. Después se abre un asistente con lo demás:
- **Sin funciones**, el de figuras. Los elementos se pueden editar.
- **Con funciones**, el de gráficas, con 3 funciones como máximo. Los puntos, las rectas y las figuras van en los mismos ejes. En el paso Geometría se pueden eliminar, pero no cambiar.

La escala propuesta es «la ventana de GeoGebra», la parte del plano que se veía al guardar; se puede cambiar. De un deslizador se usa su valor actual.

Solo se importa lo visible de una vista gráfica, la que tiene más objetos. No se importan los objetos 3D, los lugares geométricos, los botones, las casillas ni los ángulos de más de 180 grados. Tampoco las funciones que son el resultado de un comando, las trigonométricas inversas ni `log(x)` sin base: escriba `ln(x)` o `log(10, x)` en GeoGebra. Compare siempre el resultado con el original.

## Revisar la legibilidad
El panel «Revisión de legibilidad», debajo de la vista, busca lo que puede confundirse al tacto. Se calcula de nuevo tras cada cambio. Da una puntuación de 0 a 100 y una lista de hallazgos: errores, avisos y sugerencias, con su sitio y una propuesta.

1. **Recorra los hallazgos** con F2 y Mayús+F2. La vista señala cada uno.
2. **Aplique la propuesta** con Entrar o con «Aplicar la propuesta». Según el caso, borra algo, amplía, simplifica, cambia las tramas o abre el panel o el diálogo donde se resuelve.
3. **Deshágala** con Ctrl+Z si no le convence.

Al imprimir y al exportar se lee la puntuación. «Revisar la legibilidad» cierra el diálogo sin imprimir ni exportar y vuelve a los hallazgos.

En las ventanas de gráficas, figuras y gráficos estadísticos solo se aplican los borrados y el reparto en varias hojas. Lo demás se decide en su asistente, al crear el dibujo.

### Perfil de lector
El perfil dice cuánto se exige. Es el mismo en todas las ventanas y se recuerda.

| Qué se mira | Principiante | Intermedio | Experto |
|---|---|---|---|
| Puntos vacíos entre dos líneas, como mínimo | 3 | 2 | 2 |
| Ángulo entre dos líneas, como mínimo | 30 grados | 20 grados | 15 grados |
| Tamaño de un elemento, como mínimo | 8 mm | 6 mm | 5 mm |
| Tramas distintas, como máximo | 3 | 4 | 5 |
| Claves, como máximo | 8 | 15 | 26 |
| Elementos, como máximo | 15 | 30 | 50 |

También se señalan los fragmentos de 1 o 2 puntos, las zonas saturadas de puntos y los puntos en el borde de la página. Los valores todavía no se han ajustado con lectores: una puntuación alta no sustituye la prueba al tacto.

## Repartir un dibujo en varias hojas
Si un dibujo tiene demasiado detalle para una hoja, Ctrl+H (en el menú Ver) lo amplía y lo reparte en varias. Sirve con imágenes sueltas, SVG, gráficas, figuras y gráficos estadísticos, pero no con las imágenes de un documento ni en los lotes.

1. **Elija cómo repartir**: por número de hojas, hasta 3 filas y 3 columnas, o por escala, del 100 al 300 % del tamaño en una hoja.
2. **Elija el solapamiento**, de 0 a 15 mm: la franja que se repite en dos hojas vecinas para pegarlas.
3. **Elija los añadidos**: las marcas de unión, el número de cada hoja y la hoja guía, que lleva el dibujo completo reducido.
4. **Lea el resumen y acepte.** Repartir borra los puntos editados a mano, y el programa pide confirmación: hágalo antes de editar.

En la vista, Ctrl+AvPág y Ctrl+RePág pasan de una hoja a otra. Los cortes esquivan las claves, los símbolos y los rótulos; si no es posible, el programa avisa. Para volver a una sola hoja, elija 1 fila y 1 columna.

Al imprimir o exportar salen, en este orden, la leyenda o el texto, las instrucciones de montaje, la guía y las hojas, de izquierda a derecha y de arriba abajo.

![Diálogo Repartir en varias hojas. La lista Repartir según (el número de hojas), los campos Filas de hojas (2), Columnas de hojas (2), Escala, desactivado, y Solapamiento para pegar (10 mm), y las casillas Marcas de unión, Número en cada hoja y Hoja guía con el dibujo completo, las tres marcadas. Debajo, el resumen: 4 hojas en 2 filas y 2 columnas, más guía e instrucciones, y el tamaño que puede tener el dibujo. Abajo, Aceptar y Cancelar.](manual/capturas/es/hojas.png)

### Montar las hojas
1. Ordénelas. La esquina en forma de L marca la parte superior izquierda de cada hoja y lleva dentro su número.
2. Recorte el margen izquierdo de las hojas que tienen otra a su izquierda, y el superior de las que tienen otra arriba.
3. Pegue cada borde recortado encima de la hoja vecina, de modo que coincidan las marcas de unión: trazos cortos, perpendiculares al borde que comparten.

El montaje todavía no se ha comprobado en papel: pruebe antes con 2 hojas.

## Ver el dibujo en una línea braille
Ctrl+L abre una ventana con el dibujo en braille de 8 puntos, para leerlo en la línea braille sin imprimir. Funciona con imágenes, gráficas y la imagen de un documento abierta en el editor. Cada celda muestra 2 columnas y 4 filas de puntos.

1. Escriba en «Celdas de la línea braille» (Alt+C) cuántas tiene la suya, de 8 a 100. Se recuerda.
2. Recorra el dibujo de arriba abajo con las flechas o con las teclas de la línea braille.
3. Si el dibujo es más ancho que la línea, se reparte en bloques: Ctrl+Derecha y Ctrl+Izquierda pasan de uno a otro. Ctrl+Arriba y Ctrl+Abajo avanzan 10 líneas de una vez.

El cursor es el mismo que el de la vista: si lo mueve en una ventana, se mueve en la otra. La barra de estado dice su fila y su columna. En esta ventana no se cambian los puntos.

Si la línea no muestra los puntos, elija en NVDA una tabla de salida que admita los patrones braille Unicode.

## Pantallas táctiles
Ctrl+Mayús+T (menú Ver, «Pantalla táctil») abre una ventana con el dibujo a la resolución de una pantalla táctil de varias líneas. Funciona con imágenes, gráficas, figuras y gráficos estadísticos. En «Modelo» se elige el aparato.

### Qué se puede hacer con cada aparato
| | Dot Pad 320 | Monarch |
|---|---|---|
| Pines | 60 columnas por 40 filas | 96 columnas por 40 filas |
| Enviar el dibujo directamente | Sí, por USB o Bluetooth | No |
| Exportar una imagen PNG | Sí, para abrirla con Dot Canvas Web | Sí |
| Exportar un libro eBraille, con los textos | No | Sí |

Ninguno de los dos se ha probado todavía con ImaBraille, y los fabricantes no han confirmado la distancia entre pines ni cómo muestran los archivos. El cuadro «Avisos» lo recuerda: compruebe el resultado al tacto.

### Conectar un Dot Pad
1. Encienda el aparato. Conecte el cable al USB-C izquierdo o active el Bluetooth del ordenador.
2. Si lo está usando NVDA u otro programa, desconéctelo allí: solo puede usarlo un programa a la vez.
3. Pulse «Buscar aparatos» y espere unos 9 segundos.
4. Elija el suyo en «Aparatos encontrados» y pulse «Conectar».

Desde ese momento, el aparato muestra lo mismo que la ventana y se actualiza con cada cambio. Sus teclas de avance mueven la vista a izquierda y derecha; F1 la sube, F2 la baja, F3 aleja y F4 acerca. Las 20 celdas de texto no se usan.

### Ampliar y recorrer
Ctrl+Más y Ctrl+Menos acercan y alejan, hasta 16 veces. Alt+flechas mueven la vista. Cada cambio dice qué parte se ve. Al ampliar, una gráfica de funciones se calcula de nuevo, con más detalle y con otras marcas en los ejes; no lleva los puntos editados a mano.

En el modo exploración de una gráfica (F8), una marca de 2 por 2 pines señala el punto actual y la vista la sigue.

### Exportar
Ctrl+Mayús+X guarda la parte que se ve:
- **Imagen PNG**: un píxel por pin o 10 píxeles por pin. Si el aparato cambia el tamaño de la primera, pruebe con la segunda.
- **Libro eBraille** (`.ebrl`, solo Monarch): lleva también los textos en braille. Pide título, autor y productor de la edición.

## Tablas braille
| Tabla | Para qué sirve |
|---|---|
| Español | Grado 1, letra a letra. Es la predeterminada y la más fiable en los dos sentidos |
| Español contraído | Estenografía. De braille a texto es poco fiable: revise el resultado, sobre todo los números |
| Catalán | Textos en catalán. Algunos signos que no son catalanes, como «á», «ñ», «º» o «#», salen como códigos: escriba «3r» y no «3.º». De braille a texto, revise el punto, la interrogación final y la «l·l» |
| Euskera | Textos en euskera. Hoy usa el mismo braille que el español de grado 1 |
| Gallego | Textos en gallego. Hoy usa el mismo braille que el español de grado 1 |

Las traducciones las hace liblouis. Revise siempre un texto antes de entregarlo.

**Nota sobre el euskera y el gallego**: liblouis no tiene todavía una tabla propia de estos idiomas; las suyas remiten a la española de grado 1. Si un transcriptor encuentra un signo distinto, se puede crear una tabla propia sin cambiar el programa: un archivo `imabraille-eu.ctb` o `imabraille-gl.ctb` en `vendor\liblouis\tables` (en el ejecutable, `_internal\vendor\liblouis\tables`). Debe empezar con `include es-g1.ctb` y añadir solo los signos verificados. El programa la usa en cuanto existe, sin reiniciar.

## Formatos de exportación
| Formato | Para qué sirve |
|---|---|
| `.ibe` | Trabajo para la impresora Index, con las imágenes en todo su detalle |
| `.brf` | Braille ASCII, para otros programas, líneas braille e impresoras |
| `.bra` | Braille español. La codificación no se ha comprobado con un archivo real: pruébelo antes de usarlo |
| `.txt` | Braille Unicode (⠁⠃⠉). Solo en el tratamiento de textos |
| `.pdf` | Copia en tinta, para quien ve. Se hace con Ctrl+Mayús+E o en un lote |
| `.pdf` para papel microcapsulado | Dibujo en líneas negras para el papel que se hincha con calor: vea «Papel microcapsulado» |

En `.brf` y `.bra` las imágenes se dibujan con celdas de texto y pierden detalle. Para imprimir una imagen en la Index, use `.ibe` o Ctrl+P. Un `.txt` en braille Unicode no se puede volver a abrir como braille.

## Copia en tinta
Ctrl+Mayús+E guarda un PDF con los mismos puntos que el braille y, debajo de cada línea, su texto. Sirve para que una persona que ve siga o revise la hoja. Funciona con imágenes, documentos, textos, gráficas, figuras y gráficos estadísticos.

| Opción | Qué hace |
|---|---|
| Ajustado a A4 | Reduce la hoja si no cabe en A4. Es la opción inicial |
| Tamaño real | La copia mide lo mismo que la hoja braille, para superponerlas |
| Imagen original atenuada | Pone la imagen de partida, en claro, debajo de los puntos |
| Espejo | Refleja los puntos, para revisar la hoja por el reverso. Los textos se siguen leyendo |

Las líneas de braille cambiadas a mano y los archivos `.brf` o `.bra` sin pasar a texto salen sin su texto en tinta, y el programa avisa.

### Superponer la copia y la hoja braille
1. Imprima la página de calibración: vea «Calibración».
2. Mida en ella la distancia del borde izquierdo y del borde superior al primer punto, y escríbalas en el diálogo. Se recuerdan.
3. Elija «Tamaño real» e imprima el PDF al 100 %, sin ajustar a la página.

Sin esas medidas la copia puede quedar desplazada. La superposición todavía no se ha comprobado en papel.

## Papel microcapsulado
El papel microcapsulado se hincha con el calor donde hay tinta negra. «Exportar para papel microcapsulado», en el menú Archivo, guarda un PDF con el dibujo en líneas negras continuas, no en puntos, y los textos en braille. Sirve con imágenes, documentos, gráficas, figuras, gráficos estadísticos y dibujos en varias hojas. También es un formato de los lotes.

| Opción | Qué hace |
|---|---|
| Papel del PDF | A4 o A3. El dibujo va a tamaño real: si no cabe, el programa pide un papel mayor |
| Grosor de las líneas | De 0,5 a 2 mm. Se propone 1 mm |
| Texto de los rótulos de la imagen | En braille dentro del gráfico, o en una leyenda aparte con claves. El rótulo que no cabe dentro lleva su clave y va en la leyenda |
| Texto en tinta en gris muy claro | Añade los textos para quien ve. Pueden hincharse algo |

![Diálogo Exportar para papel microcapsulado. La lista Papel del PDF (A4), el campo Grosor de las líneas (1), la lista Texto de los rótulos de la imagen (En braille, dentro del gráfico) y la casilla Texto en tinta en gris muy claro, sin marcar. Debajo, el recordatorio de imprimir al 100 % con tóner o tinta con carbono. Abajo, Aceptar y Cancelar.](manual/capturas/es/microcapsulado.png)

1. Imprima el PDF al 100 %, sin ajustarlo a la página.
2. Use tóner o tinta con carbono: las impresoras láser suelen servir y muchas de inyección, no.
3. Pase la hoja por el horno, según las instrucciones de su fabricante.

Los grosores y las tramas todavía no se han comprobado en papel. La orden `prueba-microcapsulado` crea una hoja para compararlos.

## Doble cara y numeración de páginas
Las dos casillas están en el diálogo de imprimir, y también al exportar un `.ibe` que tenga texto. El resumen dice cuántas hojas saldrán.

- **Doble cara (solo texto)**: las gráficas e imágenes van siempre en el anverso de una hoja, con el reverso en blanco.
- **Numerar páginas**: el número va en la primera línea de cada página de texto. Las gráficas cuentan, pero no llevan número.

La elección se recuerda. Los formatos `.brf` y `.bra`, la copia en tinta y la línea de órdenes no llevan ni doble cara ni números. Al imprimir un lote, cada archivo empieza en una hoja nueva y en la página 1.

Antes de usar la doble cara en un trabajo largo, pruebe con pocas páginas: todavía no se ha comprobado en papel.

## Menú Aula: alumnado y grupos
«Alumnado» (Ctrl+Alt+A) guarda los grupos y sus alumnos en este equipo, para preparar el material de cada uno sin elegir cada vez su tabla braille. Es opcional: sin alumnado, el resto del programa funciona igual.

1. Pulse «Añadir grupo» y escriba su nombre y, si quiere, el curso y la asignatura.
2. Pulse «Añadir alumno» y escriba su nombre o un alias. Elija su grupo, su tabla braille y su perfil de lector: vea «Perfil de lector».
3. Las notas son opcionales y breves. No escriba en ellas datos de salud ni de contacto.

Los grupos no se borran: «Archivar grupo» los quita de las listas y «Recuperar grupo» los devuelve. En un mismo grupo no puede haber dos nombres iguales: añada una inicial o use un alias.

Cuando hay alumnado, los diálogos de imprimir y de exportar tienen la lista «Para:».
- **Un alumno**: el texto se traduce con su tabla y la legibilidad se mide con su perfil. Si cambia el número de páginas, el programa lo dice. El braille abierto de un archivo o cambiado a mano no se toca.
- **Un grupo**: no cambia nada en las páginas; solo queda anotado en el registro.

![Diálogo Alumnado. El árbol de grupos y alumnos tiene el grupo 3.º B, 3.º ESO, Matemáticas, con Alias 1, Alias 2 y Alias 3, cada uno con su braille y su perfil. Debajo, los botones Añadir grupo, Añadir alumno, Editar, Archivar grupo, Borrar alumno y Exportar sus datos y Cerrar.](manual/capturas/es/alumnado.png)

### Datos del alumnado: qué se guarda, dónde y cómo se borra
Esta sección describe lo que hace el programa, para que el centro lo tenga en cuenta en su registro de actividades de tratamiento. No es un consejo legal: consulte a quien lleve la protección de datos en su centro.

| Qué se guarda | Dónde |
|---|---|
| Nombre o alias, grupo, tabla braille, perfil de lector y notas de cada alumno | `aula.sqlite`, en `%APPDATA%\ImaBraille` |
| Registro de impresiones: fecha, usuario de Windows, destinatario, título y ruta del trabajo, impresora, hojas, copias, puntos y legibilidad | El mismo `aula.sqlite` |
| Copia exacta de lo impreso, que en una ficha lleva el nombre del alumno | Carpeta `registro`, en `%APPDATA%\ImaBraille` |

- **Todo queda en este equipo**, en la cuenta de Windows de quien lo usa. El programa no lo envía a ningún sitio ni lo pone en la biblioteca compartida. Los archivos no van cifrados: los protegen la contraseña y los permisos de Windows.
- **Puede usar alias** en lugar de nombres. Es lo más prudente si otras personas usan la misma cuenta.
- **Ver los datos de un alumno**: «Exportar sus datos» los guarda en un archivo `.json`, que se lee con el Bloc de notas.
- **Borrar a un alumno**: «Borrar alumno» quita sus datos, sus anotaciones del registro y sus copias exactas. Antes dice cuántas son. No se puede deshacer.
- **Borrar lo antiguo**: el registro se vacía solo al empezar cada curso: vea «Registro de impresiones».

El programa no puede borrar lo que usted haya guardado fuera de esa carpeta: las fichas exportadas, que llevan el nombre en el archivo, los datos exportados, las listas del registro con nombres, las copias de seguridad y las hojas impresas. `registro.txt`, el archivo de errores, puede contener nombres de archivos: también se puede borrar.

## Fichas de ejercicios
«Nueva ficha» (Ctrl+Alt+F, en el menú Aula) abre un editor para hacer una hoja de ejercicios, imprimirla para un alumno o un grupo y sacar su solucionario. «Abrir ficha» abre una guardada.

1. **Escriba la cabecera**: título, asignatura, curso y fecha. Elija el papel y la tabla braille que se usará si la ficha no es para un alumno.
2. **Añada ejercicios** con «Añadir». Cada uno tiene su enunciado y, si quiere, un material o una pauta, líneas en blanco para la respuesta y una solución escrita, que solo sale en el solucionario.
3. **Ordénelos** con Alt+flecha arriba y Alt+flecha abajo. Entrar edita el ejercicio elegido y Supr lo elimina.
4. **Revise la ficha** con F5: la vista previa muestra las páginas de cada versión. Ctrl+AvPág y Ctrl+RePág pasan de una a otra.
5. **Guárdela** con Ctrl+S, en un archivo `.imaficha`. Lleva dentro una copia de los proyectos que usa y nunca el nombre de un alumno.
6. **Genere las copias** con Ctrl+P: vea «Generar las fichas de un grupo».

El material puede ser un proyecto guardado, uno de la biblioteca, o una gráfica, una figura o un gráfico estadístico que se crea en ese momento. Cada gráfico va en su página, después de su enunciado, con el número del ejercicio en una esquina. En papel microcapsulado, el enunciado y el gráfico comparten página si caben.

La página del enunciado dice solo lo necesario para leer el dibujo: la escala, las líneas y las claves. El estudio de una función y las medidas de una figura van en el solucionario, para no dar la respuesta.

![Editor de fichas. Arriba, la cabecera: título Funciones cuadráticas, asignatura Matemáticas, curso 3.º ESO, fecha, tabla braille y papel. Debajo, la lista con dos ejercicios: el primero, con ejes vacíos y 2 líneas de respuesta; el segundo, con 3 líneas de respuesta. Debajo, los botones Añadir, Editar, Eliminar, Subir, Bajar, Vista previa y Generar.](manual/capturas/es/ficha.png)

### Pautas y partes ocultas
En «Se trabaja con» se elige una pauta en blanco en lugar de un material:

| Pauta | Qué lleva |
|---|---|
| Ejes vacíos | Los ejes con sus marcas, con el rango que se escriba, para dibujar encima |
| Cuadrícula de puntos | Un punto cada 4 puntos de la malla (8 mm a 2,0 mm), con ejes o sin ellos |
| Puntos para unir | Los puntos que se escriban, uno por línea (`2; 3`). A 2,5 mm llevan su número al lado; a otras distancias, el enunciado da la lista en orden. Las líneas que los unen solo salen en el solucionario |

Para dar un dibujo incompleto, oculte una parte al alumno. En una gráfica, en el paso «Funciones», use «Ocultar o mostrar al alumno». En una figura, marque «Oculto en la versión del alumno de las fichas» al añadir o editar el elemento. Lo oculto no se dibuja en la ficha del alumno y sí en el solucionario, con otro estilo de línea si queda alguno libre. Fuera de las fichas se dibuja como todo lo demás.

### Variantes: datos distintos para cada alumno
Los ejercicios con una gráfica o una figura pueden llevar datos que cambian de un alumno a otro.

1. Con el material ya elegido, pulse «Variantes».
2. Añada un dato: su nombre, por ejemplo `a`, y desde qué valor, hasta cuál y con qué paso; o una lista de valores separados por punto y coma. Marque «Que no pueda ser 0» si hace falta.
3. Cambie los campos del proyecto donde va ese dato: escriba `{a}` en lugar del número. También puede escribir `{a}` en el enunciado y en la solución.
4. Si es una gráfica, puede pedir que el discriminante sea mayor que 0 o que las raíces sean enteras.
5. Pulse «Probar» para ver un ejemplo.

Los mismos alumnos reciben siempre los mismos datos de la misma ficha, así que puede volver a imprimirla. Si cambia el orden de los ejercicios, cambian los datos. Dos alumnos pueden coincidir por azar. Cada solucionario lleva los datos de su alumno y el estudio o las medidas ya calculados. No se pueden usar variantes si el proyecto tiene puntos editados a mano.

### Generar las fichas de un grupo
1. En el editor, pulse Ctrl+P y elija en «Para:» un alumno, un grupo o ninguno.
2. Elija la versión: la del alumno, el solucionario o las dos. Con las dos salen antes todas las fichas y después todos los solucionarios.
3. Pulse «Preparar y contar las hojas». El programa hace una copia para cada alumno, con su nombre, su tabla y su perfil, y dice cuántas hojas son. Si una copia falla, lo dice y sigue con las demás.
4. Pulse «Imprimir todo», o elija formato y carpeta y pulse «Exportar a la carpeta»: se guarda un archivo por copia, con el nombre del alumno.

Para una copia en tinta, elija el formato `.pdf`. Las fichas todavía no se han comprobado en papel: imprima una antes de hacer las de todo un grupo.

## Biblioteca del centro
La biblioteca es una carpeta con trabajos que comparten varios docentes. Puede estar en este equipo o en la red del centro. No hace falta ningún servidor ni otro programa.

### Preparar la carpeta compartida
1. Pida a quien administre la red una carpeta compartida, por ejemplo `\\servidor\braille\biblioteca`. Quien vaya a guardar trabajos necesita permiso para leer, crear, cambiar y borrar; quien solo vaya a consultarlos, permiso de lectura.
2. En cada equipo, abra «Preferencias de la biblioteca», en el menú Aula. Escriba la ruta de la carpeta o elíjala con «Examinar».
3. Pulse «Probar el acceso». El programa dice si la carpeta se puede leer y escribir, y cuántas entradas tiene.
4. Escriba su nombre como quiere que lo vean los demás docentes, y acepte.

- **Use la misma carpeta en todos los equipos** y no cambie a mano lo que hay dentro.
- **Con permiso de solo lectura** se puede buscar, abrir e imprimir, pero no guardar ni borrar.
- **La ruta no puede ser muy larga**: si no cabe, el programa lo dice.
- **Haga copias de seguridad** de la carpeta, como de cualquier otra del centro.
- **Si la red se corta** con la ventana abierta, se sigue buscando en la última lista leída, pero no se pueden abrir los trabajos.

### Guardar un trabajo
Ctrl+Alt+G guarda en la biblioteca el trabajo de la ventana en la que esté: imagen, documento, gráfica, figura, gráfico estadístico o ficha. El título, la tabla y la legibilidad ya vienen puestos. Añada descripción, asignatura, curso, tema y etiquetas: sirven para encontrarlo después.

Guardar no cambia nunca lo que ya había: si el trabajo salió de la biblioteca con «Duplicar y editar», se elige entre una versión nueva y un trabajo aparte. La lista muestra solo la última versión.

De una ficha se guarda la plantilla, sin alumnos. Pero **los demás docentes leen lo que usted escriba**: no ponga nombres de alumnos en los títulos, las descripciones, las etiquetas ni los enunciados. Lo mismo vale para las imágenes y los documentos.

### Buscar y usar un trabajo
«Biblioteca» (Ctrl+Alt+B) abre la ventana de búsqueda. Escriba en «Buscar»: da igual con tildes o sin ellas y basta el principio de cada palabra. También puede filtrar por asignatura, curso, tema, etiqueta, idioma y perfil. El programa dice cuántos resultados hay.

| Orden | Qué hace |
|---|---|
| Abrir copia (Entrar) | Abre una copia. Cambiarla no cambia la biblioteca |
| Usar en ficha | Pone el trabajo como material de un ejercicio, en una ficha nueva o en una abierta |
| Imprimir | Lo imprime sin abrirlo |
| Duplicar y editar | Abre una copia que, al guardarla con Ctrl+Alt+G, puede ser la versión siguiente |
| Borrar (Supr) | Lo quita para todo el centro, tras confirmarlo. Si lo guardó otra persona, avisa |

Lo borrado pasa a la carpeta `_papelera` de la biblioteca, con sus versiones anteriores, y se elimina a los 30 días. El programa no tiene una orden para recuperarlo: avise antes a quien administre la carpeta.

La lista se pone al día cada minuto; con F5, al momento.

![Ventana Biblioteca. Arriba, el campo Buscar y las listas Asignatura, Curso, Tema, Etiqueta, Idioma, Perfil de lector y Orden. En el centro, los resultados: tres trabajos, cada uno con su título, asignatura, curso, perfil, autor y fecha. Debajo, los detalles del elegido y su miniatura. Abajo, los botones Abrir copia, Usar en ficha, Imprimir, Duplicar y editar, Borrar, Exportar paquete e Importar paquete.](manual/capturas/es/biblioteca.png)

### Compartir con otros centros
«Exportar paquete» guarda en un archivo `.imabiblio` el trabajo elegido o todos los resultados de la búsqueda. «Importar paquete» añade los de otro centro. Los que ya estaban no se cambian, y el programa dice cuáles son. El paquete lleva también el nombre de quien guardó cada trabajo.

## Registro de impresiones
«Registro de impresiones» (Ctrl+Alt+R, en el menú Aula) dice qué se ha impreso, para quién y cuántas hojas. Se anota solo cada envío a la impresora y cada archivo `.prn` o `.ibe` que se guarda, también los de los lotes, las fichas y la línea de órdenes. No se anotan las páginas de prueba ni la de calibración.

1. **Filtre** por fechas, impresora, alumno, grupo o asignatura. El programa lee cuántas anotaciones y hojas hay.
2. **Vea los totales** por mes, grupo y asignatura en la pestaña «Totales» (Ctrl+Tab). También cuentan los archivos guardados; el resumen dice cuántas de esas hojas no se imprimieron.
3. **Reimprima** con Entrar o con «Reimprimir». Sale exactamente lo mismo, aunque el proyecto haya cambiado. Antes de enviar se lee un resumen y se puede cambiar de impresora.
4. **Abra el proyecto** del que salió con «Abrir el proyecto original», si se guardó y sigue en su sitio.
5. **Exporte la lista** a Excel o a CSV. Se propone sin nombres: los alumnos y los docentes salen con un código, y se ocultan las rutas y los títulos con nombres de alumnos. Revise el archivo antes de compartirlo.

![Ventana Registro de impresiones. Arriba, los filtros Periodo, Impresora, Desde, Hasta, Alumno, Grupo y Asignatura. En la pestaña Impresiones, tres anotaciones con su fecha, hora, título, destinatario y hojas. Abajo, los botones Reimprimir, Abrir el proyecto original, Exportar la lista y Preferencias, y el resumen de hojas.](manual/capturas/es/registro.png)

### Cuánto tiempo se conserva
En «Preferencias» del registro se elige:
- **Guardar una copia exacta** de lo que se imprime. Está marcada. Sin ella no se puede reimprimir desde el registro. Quitarla no borra las copias que ya hay.
- **Borrar lo de cursos anteriores** al empezar cada curso, el 1 de septiembre. Está marcada. Si la quita, elija cuántos meses se conserva.
- **Borrar ahora lo antiguo**, sin esperar.

Lo antiguo se borra al abrir el programa, y la barra de estado lo dice.

## Menú Accesibilidad
«Apariencia» cambia cómo se ve el programa. Los cambios se ven al momento; Aceptar los guarda, Cancelar los deshace y Restablecer vuelve a los iniciales.

- **Tema**: el del sistema, claro, oscuro o dos de alto contraste.
- **Letra**: tipo y tamaño, de 100 % a 300 %.
- **Foco**: grosor, estilo y color del marco que rodea el control activo.
- **Vista de puntos**: tamaño del punto; color de los puntos, de la imagen de fondo, del cursor y de la selección; y opacidad de la imagen.
- **Anuncios del editor**: detallados o breves.

El diálogo avisa si dos colores se distinguen mal. Si Windows tiene activado el contraste alto, se usan sus colores y no los del programa. Al cambiar entre claro y oscuro, los menús y las barras de desplazamiento cambian al reiniciar el programa. El tamaño de letra de los menús lo decide Windows.

![Diálogo Apariencia. A la izquierda, las opciones: tema claro, tamaño de letra 100 %, tipo de letra del sistema, grosor del foco 3, estilo continuo; colores del foco, de los puntos, de la imagen de fondo, del cursor y de la selección; opacidad 100 y anuncios detallados. A la derecha, una vista previa con un botón con el foco, una lista y unos puntos con el cursor y la selección. Abajo, Restablecer, Aceptar y Cancelar.](manual/capturas/es/apariencia.png)

## Idiomas
En el menú Accesibilidad, «Idioma» tiene tres listas:
- **Idioma de la interfaz**: menús, diálogos y avisos. «El de Windows» sigue el idioma de Windows si es uno de los cuatro; si no, castellano. Cambia al reiniciar: el programa pregunta si reinicia ahora.
- **Idioma de los textos que se imprimen**: el estudio de una gráfica, la descripción de una figura o de un gráfico y los demás textos que acompañan a un dibujo. «El de la tabla braille» usa el idioma de la tabla elegida en cada trabajo. También es el idioma del reconocimiento de texto.
- **Tabla braille para los trabajos nuevos**: la que se propone al empezar.

Los tres se recuerdan. Las órdenes de la consola siguen en castellano y sus textos usan el idioma de `--tabla`. Algunas cosas siguen siempre en castellano: «Figura n.» de los documentos, las leyendas de los dibujos y las páginas de prueba.

Las traducciones al catalán, euskera y gallego están pendientes de revisión por hablantes nativos. Si una cadena no está traducida, sale en castellano.

![Diálogo Idioma con tres listas: Idioma de la interfaz (Castellano), Idioma de los textos que se imprimen (El de la tabla braille) y Tabla braille para los trabajos nuevos (Español), y los botones Aceptar y Cancelar.](manual/capturas/es/idioma.png)

## Atajos
### En toda la ventana
| Teclas | Acción |
|---|---|
| Ctrl+O | Abrir imagen |
| Ctrl+Mayús+O | Cargar documento |
| Ctrl+Mayús+P | Abrir proyecto |
| Ctrl+S | Guardar proyecto |
| Ctrl+Mayús+S | Guardar proyecto como |
| F5 | Convertir el documento |
| Esc | En una imagen de un documento, volver al documento |
| Ctrl+Mayús+X | Exportar la imagen o el documento (`.ibe`, `.brf` o `.bra`) |
| Ctrl+Mayús+E | Exportar la copia en tinta |
| Ctrl+B | Convertir por lotes |
| Ctrl+P | Imprimir |
| Ctrl+T | Tratamiento de textos |
| Ctrl+M | Nueva gráfica |
| Ctrl+Mayús+M | Nueva figura |
| Ctrl+Alt+M | Nuevo gráfico estadístico |
| Ctrl+Alt+A | Alumnado |
| Ctrl+Alt+F | Nueva ficha |
| Ctrl+Alt+B | Biblioteca |
| Ctrl+Alt+G | Guardar en la biblioteca |
| Ctrl+Alt+R | Registro de impresiones |
| Ctrl+L | Ver en línea braille |
| Ctrl+Mayús+T | Llevar el dibujo a la pantalla táctil |
| F2, Mayús+F2 | Hallazgo siguiente o anterior de la revisión |
| Ctrl+H | Repartir en varias hojas |
| Ctrl+AvPág, Ctrl+RePág | Hoja siguiente o anterior |
| Ctrl+Q | Salir |
| F1 | Abrir el manual |
| Ctrl+Z | Deshacer |
| Ctrl+Y | Rehacer |
| Ctrl+Supr | Borrar el trazo conectado al cursor |
| Ctrl+E | Leer el entorno de 3 por 3 puntos |
| F8 | Acercar la vista |
| F7 | Alejar la vista |
| F9 | Ajustar la vista a la ventana |
| Ctrl+Más | Letra más grande |
| Ctrl+Menos | Letra más pequeña |
| Ctrl+0 | Tamaño de letra normal |
| Ctrl+1 | Mostrar u ocultar la imagen |
| Ctrl+2 | Mostrar u ocultar los puntos |
| F6 | Panel siguiente |
| Mayús+F6 | Panel anterior |

La página de calibración y la exportación para papel microcapsulado están en el menú Archivo. Borrar puntos aislados y los modos del ratón están en el menú Edición. Los colores, la letra y el indicador de foco se cambian en Accesibilidad, Apariencia.

### En los paneles de rótulos, regiones, elementos importados y revisión
| Teclas | Acción |
|---|---|
| Entrar en la lista de rótulos | Corregir el texto |
| Supr en la lista de rótulos | Borrar el rótulo |
| Entrar en la lista de regiones | Cambiar el nombre |
| Supr en la lista de regiones | Quitar la trama |
| Espacio en la lista de elementos importados | Mostrar u ocultar |
| Entrar en la lista de hallazgos | Aplicar la propuesta |

### En la ventana de la línea braille
| Teclas | Acción |
|---|---|
| Ctrl+Derecha, Ctrl+Izquierda | Bloque siguiente o anterior |
| Ctrl+Abajo, Ctrl+Arriba | Bajar o subir 10 líneas |
| Ctrl+W | Cerrar la ventana |

### En la ventana de la pantalla táctil
| Teclas | Acción |
|---|---|
| Ctrl+Más, Ctrl+Menos | Acercar o alejar |
| Alt+flechas | Mover la vista |
| Ctrl+Mayús+C | Centrar en el cursor |
| Ctrl+I | Oír qué parte se ve |
| Ctrl+Mayús+X | Exportar |
| Ctrl+W | Cerrar la ventana |

### En el tratamiento de textos
| Teclas | Acción |
|---|---|
| Ctrl+O | Abrir un texto o braille |
| Ctrl+S | Guardar el texto en tinta |
| Ctrl+Mayús+S | Guardar el texto como |
| Ctrl+Mayús+X | Exportar el braille |
| Ctrl+Mayús+E | Exportar la copia en tinta |
| Ctrl+P | Imprimir el braille |
| F5 | Convertir |
| Ctrl+Mayús+M | Modo matemático: el braille de la línea actual |
| Ctrl+G | Ir a una página |
| F6 | Cambiar de área |
| Ctrl+W | Cerrar la ventana |

### En la ventana de una gráfica
| Teclas | Acción |
|---|---|
| Ctrl+S | Guardar proyecto |
| Ctrl+Mayús+S | Guardar proyecto como |
| Ctrl+Alt+G | Guardar en la biblioteca |
| Ctrl+Mayús+X | Exportar el estudio y la gráfica |
| Ctrl+Mayús+E | Exportar la copia en tinta |
| Ctrl+P | Imprimir el estudio y la gráfica |
| F8 | Entrar en el modo exploración o salir de él |
| Ctrl+I | Repetir el anuncio |
| Ctrl+R | Leer el resumen del estudio |
| F9 | Oír el barrido de la función activa |
| Mayús+F9 | Oír el barrido de todas las funciones |
| Esc | Parar el sonido |
| Ctrl+L | Ver en línea braille |
| Ctrl+Mayús+T | Llevar el dibujo a la pantalla táctil |
| F2, Mayús+F2 | Hallazgo siguiente o anterior de la revisión |
| Ctrl+H | Repartir en varias hojas |
| Ctrl+AvPág, Ctrl+RePág | Hoja siguiente o anterior |
| F6 | Cambiar entre el dibujo y la revisión |
| Ctrl+F8, Ctrl+F7, Ctrl+F9 | Acercar, alejar y ajustar la vista |
| Ctrl+W | Cerrar la ventana |

Sirven también los atajos de edición y letra de la ventana principal.

### En la ventana de una figura o de un gráfico estadístico
| Teclas | Acción |
|---|---|
| Ctrl+S | Guardar proyecto |
| Ctrl+Mayús+S | Guardar proyecto como |
| Ctrl+Alt+G | Guardar en la biblioteca |
| Ctrl+Mayús+X | Exportar el texto y el dibujo |
| Ctrl+Mayús+E | Exportar la copia en tinta |
| Ctrl+P | Imprimir el texto y el dibujo |
| Ctrl+L | Ver en línea braille |
| Ctrl+Mayús+T | Llevar el dibujo a la pantalla táctil |
| F2, Mayús+F2 | Hallazgo siguiente o anterior de la revisión |
| Ctrl+H | Repartir en varias hojas |
| Ctrl+AvPág, Ctrl+RePág | Hoja siguiente o anterior |
| F6 | Cambiar entre el dibujo y la revisión |
| F8, F7, F9 | Acercar, alejar y ajustar la vista |
| Ctrl+W | Cerrar la ventana |

Sirven también los atajos de edición y letra de la ventana principal.

### En la ventana de una ficha
| Teclas | Acción |
|---|---|
| Ctrl+S | Guardar la ficha |
| Ctrl+Mayús+S | Guardar la ficha como |
| Ctrl+Alt+G | Guardar en la biblioteca |
| Entrar en la lista de ejercicios | Editar el ejercicio |
| Supr en la lista de ejercicios | Eliminar el ejercicio |
| Alt+Arriba, Alt+Abajo en la lista de ejercicios | Subir o bajar el ejercicio |
| F5 | Vista previa |
| Ctrl+AvPág, Ctrl+RePág en la vista previa | Página siguiente o anterior |
| Ctrl+P | Generar, imprimir o exportar |
| Ctrl+W | Cerrar la ventana |

### En la biblioteca y en el registro de impresiones
| Teclas | Acción |
|---|---|
| Entrar en la lista | En la biblioteca, abrir una copia; en el registro, reimprimir |
| Supr en la lista de la biblioteca | Borrar el trabajo |
| Ctrl+Tab en el registro | Cambiar entre las impresiones y los totales |
| F5 | Actualizar la lista |
| Ctrl+W | Cerrar la ventana |

### En el modo exploración de una gráfica
| Teclas | Acción |
|---|---|
| Izquierda, Derecha | Mover x un paso |
| Ctrl+Izquierda, Ctrl+Derecha | Ir al punto notable anterior o siguiente |
| Arriba, Abajo | Cambiar de función |
| Inicio, Fin | Ir a los extremos de la ventana |
| Esc | Salir del modo |

### En la vista de puntos
| Teclas | Acción |
|---|---|
| Flechas | Mover el cursor un punto |
| Ctrl+flecha | Saltar al punto siguiente en esa dirección |
| Inicio, Fin | Ir al principio o al final de la fila |
| Mayús+flecha, Mayús+Inicio, Mayús+Fin | Ampliar la selección |
| Esc | Quitar la selección |
| Espacio | Poner o quitar el punto |
| Supr | Borrar la selección o, si no la hay, el punto |
| Mayús+F10 o tecla Menú | Menú contextual |

Con el ratón hay tres modos: selección, lápiz (un clic pone o quita un punto) y borrador (se arrastra).

## Qué distancia elegir
- **2,0 mm**: la opción por defecto y la mejor para empezar.
- **1,6 mm**: más detalle y líneas más continuas. Úsela en dibujos pequeños o con muchas curvas.
- **2,5 mm**: puntos más separados y menos detalle. Úsela en figuras grandes y sencillas, y cuando haya rótulos o varias funciones: es la única con claves de letras.

Si hay avisos de líneas demasiado juntas, los trazos pueden confundirse al tacto. Desactive una de las dos líneas, baje la distancia entre puntos o use A3.

## Qué filtros elegir
| Preajuste | Para qué sirve |
|---|---|
| Dibujo de líneas | Dibujos a trazo; es el predeterminado |
| Diagrama | Esquemas limpios hechos con ordenador |
| Mapa | Figuras con relleno o fondo desigual: sigue los contornos |
| Fotografía | Fotos; casi siempre hay que quitar líneas después |

Parta de un preajuste y cambie una sola cosa cada vez:
- **Salen motas o rayitas**: suba la longitud mínima o el suavizado.
- **Faltan líneas cortas**: baje la longitud mínima.
- **Faltan líneas claras**: baje el contraste mínimo o pruebe el umbral adaptativo.
- **Sale ruido del fondo**: suba el contraste mínimo.
- **Cada trazo sale doble**: use el modo «trazos», no «bordes».
- **Las figuras rellenas salen como una raya**: use el modo «bordes».
- **No sale nada o sale al revés**: cambie «Invertir colores».
- **Las curvas salen con esquinas**: baje la tolerancia de simplificación.
- **Solo interesa la silueta**: en Situación, elija solo los contornos exteriores.

## Modelos de impresora
El diálogo de imprimir tiene «Modelo de impresora». Cada cola de Windows recuerda su modelo.

| Modelo | Estado | Papel |
|---|---|---|
| Everest-D V5 | Probado | Hojas sueltas |
| Basic-D V5 | Experimental | Papel continuo |
| FanFold-D V5 | Experimental | Papel continuo |
| BrailleBox V5 | Experimental | Solo A4 horizontal |

«Experimental» quiere decir que los datos salen de la documentación de Index, pero nadie lo ha probado en papel con este programa: imprima antes la página de calibración. Al cambiar de modelo, el diálogo comprueba que el papel le sirve y lo avisa si no.

«Encuadernación del texto» elige cómo salen las páginas de texto a doble cara:
- **Hojas sueltas**: todos los modelos.
- **Plegado en Z**: Basic-D y FanFold-D.
- **Cuadernillo**: Everest-D y BrailleBox. Se supone que la impresora ordena las páginas para doblar las hojas por la mitad; cada hoja mide el ancho de la página por el doble de su largo.

Las gráficas y los dibujos van siempre en hojas sueltas. El plegado en Z y el cuadernillo no se han probado en ningún modelo. El `.ibe` exportado y la orden `imprimir` usan hojas sueltas.

![Diálogo de imprimir. Arriba, el resumen: legibilidad 70, con 2 errores, impresora Everest-D V5, papel A4 vertical y 2 páginas en 2 hojas. Debajo, el botón Revisar la legibilidad, la lista Para (ninguno), las casillas Doble cara y Numerar páginas, las listas Modelo de impresora (Everest-D V5), Encuadernación del texto (Hojas sueltas) y Enviar por (archivo .prn), los campos que no se usan, desactivados, y los botones Enviar y Cancelar.](manual/capturas/es/imprimir.png)

## Calibración
Hágala la primera vez y cada vez que cambie de papel.

1. Elija el papel y la distancia, y ponga ese mismo papel en la impresora.
2. Abra el menú Archivo, «Imprimir página de calibración», y envíela.
3. Compruebe la hoja: un marco en el borde, dos reglas con una marca cada 10 puntos y una letra F.

| Qué comprobar | Resultado correcto |
|---|---|
| Marco | Se tocan los cuatro lados completos |
| Letra F | Se lee derecha, ni girada ni en espejo |
| Entre dos marcas seguidas | 16 mm a 1,6; 20 mm a 2,0; 25 mm a 2,5 |

Mida también la distancia del borde izquierdo y del superior al primer punto: sirven para superponer la copia en tinta. Se guardan por modelo de impresora.

- **Falta un lado del marco**: compruebe el tamaño y la orientación del papel en la impresora. Si están bien, suba el margen.
- **Las medidas no coinciden**: anote la distancia elegida y lo medido. El programa no las corrige solo; hay que revisar el protocolo.
- **El dibujo está descentrado**: ajuste la posición del papel o los márgenes en la impresora.

## Problemas al imprimir
- **La impresora no aparece en la lista**: instale su controlador de Index en Windows y vuelva a abrir el diálogo.
- **Windows acepta el trabajo, pero no sale nada**: compruebe que la impresora está encendida, en línea y con papel, y que la cola no está en pausa.
- **Salen letras o símbolos en vez del dibujo**: el trabajo ha llegado a otra impresora o se ha procesado como texto. Elija la cola de la Index.
- **Por red no responde o rechaza la conexión**: compruebe la dirección y el puerto en la impresora. El programa propone el 9100.
- **El dibujo sale cortado**: el papel de la impresora no es el elegido en el programa. El programa no puede cambiarlo desde el trabajo.
- **Los puntos son débiles**: suba los impactos por punto a 2 o 3. Tarda más y puede perforar el papel fino.

## Si algo falla
El programa explica qué ha pasado y qué puede hacer. Los detalles técnicos quedan en `%APPDATA%\ImaBraille\registro.txt`; puede contener nombres de archivos y carpetas. No es el registro de impresiones. Las opciones están en `configuracion.json`, en la misma carpeta: si lo borra con el programa cerrado, vuelven las iniciales.

## Desde la línea de órdenes
En la carpeta del programa:
```powershell
.\imabraille-consola.exe convertir dibujo.png --preajuste dibujo --papel A4 --distancia 2.0 --salida dibujo.prn
.\imabraille-consola.exe convertir mapa.svg --papel A3 --distancia 2.5 --salida mapa.prn
.\imabraille-consola.exe convertir apuntes.docx --tabla espanol --papel A4 --salida apuntes.ibe
.\imabraille-consola.exe lote "C:\Apuntes" --formato ibe --salida "C:\Apuntes\braille"
.\imabraille-consola.exe lote "C:\Apuntes" --formato pdf --salida "C:\Apuntes\tinta"
.\imabraille-consola.exe lote "C:\Apuntes" --formato micro --salida "C:\Apuntes\micro"
.\imabraille-consola.exe grafica "x^3-3x" --rango -3 3 -5 5 --salida cubica.ibe --tinta cubica.png
.\imabraille-consola.exe grafica "x^2-4" --salida parabola.ibe --pantalla pines.png
.\imabraille-consola.exe grafica "x^2 si x<0" "x+1 si x>=0" --salida trozos.ibe
.\imabraille-consola.exe calibrar --papel A4 --distancia 2.0 --salida calibracion.prn
.\imabraille-consola.exe prueba-mixta --salida mixta.ibe
.\imabraille-consola.exe prueba-claves --salida claves.ibe
.\imabraille-consola.exe prueba-doble-cara --salida doble.ibe
.\imabraille-consola.exe prueba-cmu --salida cmu.ibe
.\imabraille-consola.exe prueba-hojas --salida hojas.ibe
.\imabraille-consola.exe prueba-microcapsulado --salida micro.pdf
.\imabraille-consola.exe impresoras
.\imabraille-consola.exe imprimir dibujo.prn --cola "Nombre de la impresora"
```
En `grafica`, cada tramo va entre comillas con su condición: `x<0`, `x>=2` o `0<=x<2`. Sin `--rango`, la ventana se elige sola.

En `grafica`, `--pantalla` guarda además un PNG con un píxel por pin para la pantalla táctil. `--aparato` elige el modelo: `dot_pad_320` (si no se indica) o `monarch`.

En `lote`, `--subcarpetas` incluye las subcarpetas. Los `.ggb` solo se convierten con `lote`, no con `convertir`. Ctrl+C lo cancela. El código de salida es 0 si todo fue bien, 1 si falló algún archivo y 2 si se canceló o no pudo empezar.

La extensión de `--salida` elige el formato de un documento o de una gráfica: `.ibe`, `.brf` o `.bra`. Las tablas son `espanol`, `contraido`, `catalan`, `euskera` y `gallego`. `imprimir` pide confirmación antes de enviar. La ayuda de cada orden se pide con `--help`.

## Licencias
ImaBraille traduce con liblouis 3.40.0, biblioteca libre con licencia LGPL 2.1 o posterior. El sonido usa sounddevice y PortAudio, y el reconocimiento de texto usa pywinrt, los tres con licencia MIT. Las hojas de cálculo se leen con openpyxl y los dibujos SVG, con svgelements, los dos con licencia MIT. La copia en tinta y el PDF para papel microcapsulado usan reportlab, con licencia BSD. Las fórmulas usan MathCAT y latex2mathml, los dos con licencia MIT. Los avisos y las licencias están en la carpeta `licencias`.

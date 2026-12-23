# Manual de ImaBraille

> **Tradución pendente de revisión.** Este manual é unha tradución do castelán (`MANUAL.md`) que aínda non revisou ningún falante nativo. Se algo non está claro ou non coincide co programa, manda a versión castelá. Os termos seguen o glosario do final.

ImaBraille converte as liñas dunha imaxe en puntos braille e imprímeos nunha Index Everest-D V5 (e, de forma experimental, noutros modelos Index V5). Tamén pasa textos e documentos completos a braille, estuda funcións matemáticas e debuxa gráficas, figuras xeométricas e gráficos estatísticos táctiles. Todo se pode facer co teclado. A interface está en castelán, catalán, éuscaro e galego; F1 abre este manual no idioma da interface.

## Abrir o programa
Abre `ImaBraille.exe`. Debe estar no seu cartafol, xunto a `_internal`: non movas o ficheiro solto.

Cunha imaxe, a xanela ten seis paneis: opcións, liñas, rótulos, rexións, vista e revisión de lexibilidade. Pasa dun a outro con F6 e Maiús+F6. A barra de estado mostra cada aviso.

![Xanela principal cunha imaxe aberta. Á esquerda, o panel de opcións: papel A4 vertical, marxe de 10 mm, distancia de 2 mm, preaxuste Debuxo de liñas e opcións de detección. No centro, o panel de liñas con 4 liñas activadas e, debaixo, o de rótulos co rótulo a: CASA. Á dereita, o panel de rexións con 3 rexións e a vista de puntos co debuxo dunha casa; debaixo da vista, o panel de revisión di: Lexibilidade 70, 2 erros. A barra de estado di que a detección rematou.](manual/capturas/gl/principal.png)

## Uso paso a paso
1. **Abre unha imaxe** con Ctrl+O (PNG, JPG, BMP, TIFF ou WebP). Tamén abre debuxos `.svg` e ficheiros `.ggb` de GeoGebra: mira as súas seccións. Funcionan mellor os debuxos de liñas escuras sobre fondo claro.
2. **Escolle o papel** no panel de opcións: tamaño, orientación, marxe e distancia entre puntos. Faino antes de editar: cambialo despois borra os puntos editados a man, e o programa pide confirmación.
3. **Escolle un preaxuste**. O cálculo comeza só tras cada cambio. A barra de estado avisa ao rematar.
4. **Revisa as liñas** no panel de liñas. Cada fila di número, orientación, lonxitude, cor e se está activada; se non o está, di por que. Con Espazo activas ou desactivas a liña escollida. O que decidas a man manda sobre os filtros; «Quitar axustes manuais» anúlao.
5. **Revisa os rótulos e as rexións**, se os hai: mira as dúas seccións seguintes.
6. **Edita os puntos** na vista: move o cursor coas frechas e pon ou quita puntos con Espazo. Con F2 percórrese o que se pode ler mal: mira «Revisar a lexibilidade».
7. **Garda o proxecto** con Ctrl+S. Conserva a imaxe, as opcións, os rótulos, as tramas e a edición, pero non o historial de desfacer.
8. **Imprime** con Ctrl+P. Le o resumo, escolle por onde enviar, as copias e os impactos, e preme Enviar. Con Ctrl+Maiús+X expórtase sen imprimir: mira «Formatos de exportación».

## Rótulos da imaxe
Ao abrir unha imaxe, o programa busca o texto que contén co recoñecemento de texto (OCR) de Windows. Cada rótulo atopado quítase do debuxo, para que as súas letras non saian como puntos, e recibe unha clave: a, b, c… Ao imprimir ou exportar sae antes unha páxina de texto coa lenda, por exemplo «a: Río Miño».

O recoñecemento equivócase: **revisa sempre a lista** do panel de rótulos. Cada fila di a clave, o texto, onde está, a confianza e se se omite do debuxo. A confianza é unha estimación do programa.

- **Corrixir o texto**: Intro.
- **Borrar un rótulo**: Supr. O que haxa na súa zona volve detectarse como liñas. Serve para quitar os falsos.
- **Engadir un que falta**: na vista, leva o cursor ao seu sitio ou selecciona a zona con Maiús e as frechas. Despois preme «Engadir na posición marcada».
- **Debuxar como liñas**: o rótulo debúxase con puntos, sen clave nin lenda.
- **Buscar agora** (Alt+H): repite a busca, por exemplo con outro idioma. Conserva os rótulos corrixidos ou escritos a man.

Para que non busque nada, desmarca «Buscar rótulos ao abrir unha imaxe» (Alt+B). A elección e o idioma lémbranse.

### Instalar o idioma do recoñecemento
Se o idioma non está en Windows, a lista dío e o panel explica que facer. Hai dúas formas:
- En Windows: Configuración, Hora e idioma, Idioma e rexión. Engade o idioma co seu recoñecemento de texto.
- En PowerShell aberto como administrador:

```powershell
Add-WindowsCapability -Online -Name "Language.OCR~~~es-ES~0.0.1.0"
```
Para o catalán, o éuscaro ou o galego, cambia `es-ES` por `ca-ES`, `eu-ES` ou `gl-ES`, se Windows o ofrece. Despois reinicia o programa. Se Windows non ten o idioma dos contidos, o programa usa o castelán e avísao. Tesseract, que é opcional, si ten os catro idiomas (mira «Instalar Tesseract»).

### Claves braille no debuxo
- **A 2,5 mm**, a clave escríbese con letras braille. Tras a z seguen aa, ab… É a distancia recomendada se hai rótulos.
- **A 2,0 e 1,6 mm** non caben letras: en cada sitio hai un rombo, e a lenda segue a orde de lectura, de arriba abaixo e de esquerda a dereita.

Se a clave non cabe no sitio do rótulo, ponse no oco libre máis próximo, unida cunha liña guía de puntos. Se tampouco cabe, o programa avisa e a clave só sae na lenda. Para facer sitio, usa 2,5 mm con papel A3 ou quita liñas.

## Rexións e tramas
Unha rexión é unha zona pechada polas liñas do debuxo, como un país nun mapa. O panel de rexións numéraas en orde de lectura e di o seu nome, a súa trama, a súa superficie e as súas veciñas.

1. Escolle unha rexión na lista: a vista resáltaa.
2. Escolle a súa trama. Supr quítaa.
3. Cambia o nome con Intro. Se hai un rótulo dentro, a rexión xa leva o seu texto; co nome baleiro vólvese a el.

«Asignar tramas automaticamente» dá unha trama ás rexións que non a teñen, distinta da das súas veciñas, e deixa sen ela as pequenas.

| Trama | Como se nota |
|---|---|
| Punteado disperso | Puntos soltos, separados |
| Punteado denso | Puntos soltos, máis xuntos |
| Raiado horizontal, vertical ou diagonal | Liñas nesa dirección |
| Cuadrícula | Liñas horizontais e verticais cruzadas |

A trama deixa unha marxe baleira xunto ás liñas e ás claves, para que se sigan notando. A lenda di que rexión leva cada unha, por exemplo «Raiado horizontal: Francia».

O programa avisa se dúas rexións veciñas levan a mesma trama, se hai máis de 5 distintas ou se unha rexión é demasiado pequena. Se unha zona non aparece na lista, o seu contorno está aberto: actívao no panel de liñas ou proba outro preaxuste.

Os rótulos e as tramas só funcionan con imaxes soltas, non coas dun documento nin coa orde `convertir`.

## Abrir debuxos SVG
Un SVG garda liñas, non píxeles. O programa usa as do ficheiro, sen detectalas. Ábrese con Ctrl+O, como unha imaxe: os seus textos pasan a ser rótulos.

Aparece un panel máis, o de elementos importados, cos avisos, as capas e as liñas de cada unha:
- **Agochar ou mostrar** unha capa ou unha liña: Espazo. Agochar unha capa non quita os seus textos: bórraos no panel de rótulos.
- **«Poñer as tramas dos recheos»** dá unha trama a cada cor de recheo; o branco queda sen trama. Substitúe os nomes e as tramas que xa teñan as rexións, e o programa pide confirmación.
- **«Tamaño real»** debuxa o SVG coas súas medidas. Só serve se o ficheiro as dá en milímetros, centímetros, polgadas ou puntos e se cabe no papel. Cambialo borra os puntos editados a man.

Os avisos din o que cambia. As liñas descontinuas debúxanse continuas. Os recortes, as máscaras, os filtros e as puntas de frecha ignóranse, e tamén o que queda fóra da folla. Nas imaxes incluídas dentro do ficheiro detéctanse as liñas como en calquera outra; as ligadas non se cargan.

## Cargar un documento
Serven `.docx`, `.odt`, `.pdf` (tamén escaneados), `.txt` e `.html`. Os `.doc` e `.rtf` gárdanse antes como `.docx`.

1. **Carga o documento** con Ctrl+Maiús+O. Aparece a lista de bloques: títulos, parágrafos, listas e imaxes, en orde.
2. **Escolle a táboa braille, o preaxuste das imaxes e o papel**. Cambiar o papel borra os puntos editados a man nas imaxes, e o programa pide confirmación.
3. **Revisa as imaxes**. Na lista, Espazo inclúe ou omite a imaxe escollida e Intro ábrea no editor, coas súas propias opcións e puntos. Esc volve ao documento.
4. **Converte** con F5. O resumo di cantas páxinas saen e os avisos.
5. **Imprime** con Ctrl+P, **exporta** con Ctrl+Maiús+X ou **garda o proxecto** con Ctrl+S. O proxecto conserva o documento e a edición de cada imaxe.

### Texto e imaxes non comparten páxina
Cada imaxe ocupa unha páxina enteira. A páxina de texto anterior remata con «Figura 1» e o seu texto alternativo, e o texto segue nunha páxina nova. A impresora non ten documentado como mesturar os dous modos nunha folla.

Ao imprimir, tamén a dobre cara, cada tramo de texto ou de gráficos envíase como un traballo á parte, en orde. Se se garda en ficheiro, saen `nome-1.prn`, `nome-2.prn` e seguintes.

### Que non se carga
- As notas ao pé e as imaxes EMF, WMF, SVG ou danadas: o programa avisa.
- O número das listas numeradas de DOCX, ODT e HTML. En TXT e PDF consérvase.
- En HTML, as imaxes de Internet.
- En PDF os títulos e parágrafos dedúcense da letra e da posición: revisa a orde. Os encabezamentos e números de páxina saen como texto.

### PDF escaneados
Se algunha páxina do PDF é unha imaxe, sen texto, o programa ofrece recoñecela. Só desde a xanela principal: o lote e a orde `convertir` cargan o PDF sen recoñecer.

1. **Escolle as páxinas e o motor**. A lista trae marcadas todas as escaneadas. O motor é o OCR de Windows ou Tesseract, se está instalado. O idioma é o dos textos (menú Accesibilidade, Idioma). Preme «Recoñecer» ou, para cargar o PDF sen elas, «Non recoñecer».
2. **Agarda**. O progreso di que páxina se recoñece; Cancelar detén o traballo.
3. **Revisa o texto de cada páxina**. É un texto editable: un parágrafo por liña, «# » diante dun título (unha cancela por nivel), «- » diante dun elemento de lista e «[Imaxe 1]» onde vai unha figura; se borras esa liña, a figura non se inclúe. F7 leva á seguinte palabra dubidosa e Maiús+F7 á anterior; a lista «Palabras dubidosas» tamén as mostra. «Aceptar páxina» pasa á seguinte. Cancelar, tras confirmalo, carga o PDF sen o texto recoñecido.

O programa reconstrúe parágrafos, títulos, listas, dúas columnas e figuras, e une as palabras partidas con guión ao final da liña. É unha estimación: revisa sempre o resultado. As palabras dubidosas son unha axuda, non unha garantía: tamén pode haber erros sen marcar. O texto revisado gárdase no proxecto.

![Diálogo para recoñecer páxinas escaneadas. Di que esas páxinas non teñen texto e pide marcar as que se queren recoñecer; a Páxina 1 está marcada. En Motor de recoñecemento está escollido o OCR de Windows e Tesseract está desactivado, coa nota de que non está instalado. Botóns Recoñecer e Non recoñecer.](manual/capturas/gl/escaneado.png)

### Instalar Tesseract (opcional)
Tesseract é outro motor de recoñecemento, libre. Adoita recoñecer mellor que o de Windows, dá unha confianza real de cada palabra e ten catalán, éuscaro e galego.

1. Descarga o instalador de Windows desde a páxina do proxecto Tesseract (ligazón «Tesseract at UB Mannheim» da súa documentación) e instálao.
2. No instalador, en «Additional language data», marca «Spanish», «Catalan», «Basque» e «Galician». Os seus códigos son `spa`, `cat`, `eus` e `glg`. Se xa o tes instalado, copia os ficheiros `.traineddata` que falten no cartafol `tessdata` de Tesseract.
3. Engade o cartafol de Tesseract (normalmente `C:\Program Files\Tesseract-OCR`) á variable `Path` de Windows e reinicia o programa.

Se usas o código fonte, instala ademais o paquete con `pip install -e ".[ocr]"`. O executable inclúeo só se se creou con ese paquete instalado. Sen Tesseract, a opción aparece desactivada e explícao.

## Converter varios ficheiros á vez
«Converter por lotes» (Ctrl+B, no menú Ficheiro) converte todas as imaxes e os documentos dun cartafol coas mesmas opcións.

1. Preme «Escoller cartafol» ou «Escoller ficheiros». «Incluír subcartafoles» busca tamén dentro deles. A lista mostra o que se converterá.
2. Comproba o cartafol de saída. Proponse `braille`, dentro do cartafol escollido.
3. Escolle o papel, o preaxuste, a táboa braille dos documentos e o formato: `.ibe`, `.brf`, `.bra` ou un dos dous `.pdf`: a copia en tinta ou o PDF para papel microcapsulado, que usa as últimas opcións do seu diálogo.
4. Preme Comezar. O programa di cada ficheiro que remata. Cancelar ou Esc paran o lote e conservan o xa convertido.
5. Ao rematar, le o resultado. Desde aí ábrese o cartafol de saída, vese o informe e imprímese todo.

- **Se un ficheiro falla**, o lote segue co seguinte. O informe, `informe_lote.txt`, di a causa e os avisos de cada un.
- **Nunca se substitúe un ficheiro**: se o nome xa existe, o novo leva un número.
- **Todo se garda nun só cartafol**, tamén o que estaba en subcartafoles.
- **Non se buscan rótulos nin se poñen tramas.** Para iso, abre a imaxe solta. Os textos dun SVG si levan clave e lenda.
- **Para ter o braille e a copia en tinta**, fai dous lotes: un en `.ibe` e outro en `.pdf`.

![Diálogo Converter por lotes. Á esquerda, os botóns para escoller o cartafol e os ficheiros, a caixa Incluír subcartafoles, a lista de ficheiros que se converterán, aínda baleira, e o cartafol de saída. Á dereita, papel, orientación, marxe, distancia, preaxuste, táboa braille dos documentos, formato de saída (.ibe), progreso e resultado. Abaixo, Comezar e Cancelar.](manual/capturas/gl/lotes.png)

## Menú Texto: tratamento de textos
Ábrese con Ctrl+T, noutra xanela con dúas áreas: texto en tinta e braille. Usa o papel escollido na xanela principal.

1. Escribe o texto ou ábreo con Ctrl+O (`.txt`, `.brf` ou `.bra`).
2. Escolle a táboa, o sentido (texto a braille ou braille a texto) e a representación do braille.
3. Preme F5. O foco pasa ao resultado, que xa está repartido en liñas e páxinas.
4. Garda o texto en tinta con Ctrl+S, exporta o braille con Ctrl+Maiús+X ou imprímeo con Ctrl+P.

Se a conversión substitúe algo escrito a man, o programa pide confirmación. De braille a texto, o que non se pode traducir aparece como `\456/` (os puntos do signo) e o programa di en que liña está.

![Xanela Tratamento de textos. Arriba, as listas Táboa (Español), Sentido (Texto a braille) e Representación do braille (Unicode) e o botón Converter. Debaixo, dúas áreas: á esquerda, o texto en tinta «ImaBraille. Braille 2026.»; á dereita, o mesmo texto en braille Unicode. A barra de estado dá as liñas e os caracteres de cada área.](manual/capturas/gl/textos.png)

### Fórmulas en código matemático
As fórmulas saen en código matemático braille (CMU) con todas as táboas. Se falta a biblioteca que as converte, as gráficas, as figuras e os gráficos estatísticos escríbenas con palabras.

- **Nun texto ou nunha ficha** (enunciado e solución), escribe a fórmula en LaTeX entre dous signos `$`: `A área é $\pi r^2$`. Para escribir un dólar, pon `\$`.
- **Nun documento HTML**, as fórmulas MathML (`<math>`) convértense soas. Nos demais documentos, o signo `$` é un dólar.
- **Modo matemático** (Ctrl+Maiús+M, no tratamento de textos): converte a liña na que está o cursor e mostra o seu braille, sen cambiar o texto. Se a liña non leva `$`, toda ela é unha fórmula. Esc pecha.

Unha fórmula non se parte se cabe nunha liña. Se non cabe, córtase despois dun operador. Unha fórmula mal escrita dá un erro que di cal é. A orde `prueba-cmu` fai unha proba con 20 fórmulas para revisalas en papel.

O modo matemático serve para comprobar unha fórmula antes de converter todo o texto. Por exemplo, co cursor nunha liña que diga `\frac{x+1}{2}`, mostra o seu braille; ao pechar, o cursor segue na mesma liña.

Algúns exemplos de LaTeX:

| Escríbese | É |
|---|---|
| `$\frac{a}{b}$` | Fracción de a entre b |
| `$x^{2}$`, `$x_{1}$` | Potencia e subíndice |
| `$\sqrt{x}$`, `$\sqrt[3]{x}$` | Raíz cadrada e cúbica |
| `$\operatorname{sen} x$` | Seno, escrito «sen» |

A conversión faina a biblioteca MathCAT, que xa vén co programa. Para substituíla por unha versión nova hai que recompilala con Rust; os pasos están en `licencias\mathcat\LEEME.md`, dentro do cartafol do programa (en castelán), e fanse no código fonte de ImaBraille, non no programa instalado.

## Menú Matemáticas: gráficas de funcións
«Nova gráfica» (Ctrl+M) abre un asistente para debuxar ata 3 funcións. O título di o paso no que está. Alt+S pasa ao seguinte e Alt+A volve ao anterior. A gráfica usa o papel escollido na xanela principal: escólleo antes.

1. **Tipo de función**: escolle unha función ou unha función a anacos, e o seu tipo.
2. **Parámetros**: escribe os valores. O cadro «Fórmula resultante» di como queda. Se un valor non é válido, o erro lese ao saír do campo.
3. **Tramos**: só nas funcións a anacos.
4. **Funcións**: a lista das que leva a gráfica, 3 como máximo. «Engadir» e «Editar» abren os pasos anteriores. «Cambiar estilo» escolle a liña: continua, descontinua ou punteada; se outra función xa a leva, intercámbianse.
5. **Estudo**: calcúlase só; pode tardar uns 15 segundos por función. Con varias, hai un nodo para cada unha e outro cos puntos de corte. Percórrese coas frechas. Ctrl+C copia un apartado e Ctrl+Maiús+C, todo.
6. **Rexións**: opcional; Alt+S sáltao. Unha rexión pode estar baixo unha curva, entre dúas funcións ou ser a solución dunha inecuación, e énchese cunha trama. Entre dúas funcións propóñense como límites os seus dous primeiros cortes. Se ao rematar se avisa de que é demasiado pequena para a trama, usa un rango menor de x e de y.
7. **Xanela e opcións**: a parte do plano que se debuxa, o paso das marcas, os puntos notables, a cuadrícula, as asíntotas e a táboa braille, que tamén decide o idioma do texto.

«Ver fórmulas» escolle se as fórmulas se len na pantalla con palabras («x ao cadrado», «x menor ca 10») ou con signos («x²», «x < 10»). Con signos, `x ∈ ℝ` significa todos os números reais, e `f(x) → 2`, que a función tende a 2. Isto non cambia o braille: mira «Fórmulas en código matemático».

Ao rematar, a gráfica ábrese na súa propia xanela, co mesmo editor de puntos que as imaxes. Desde aí pódese:
- **Gardar o proxecto** con Ctrl+S. Conserva as funcións, as rexións, a xanela, as opcións e os puntos editados. Ábrese con Ctrl+Maiús+P desde a xanela principal; o estudo vólvese calcular.
- **Imprimir** con Ctrl+P ou **exportar** con Ctrl+Maiús+X: saen as páxinas co estudo, a escala e a lenda, e despois a gráfica.
- **Exportar en tinta** unha imaxe PNG para quen ve. Non leva os puntos editados a man.

![Primeiro paso do asistente Nova gráfica: «Paso 1 de 6. Tipo de función». Ten as listas Definición (unha función), Tipo de función (Lineal) e Ver fórmulas (con palabras), e os botóns Anterior, Seguinte e Cancelar.](manual/capturas/gl/grafica.png)

### Varias funcións
Chámanse a, b e c. Cada unha leva a súa clave xunto á curva e un estilo de liña distinto: continua, descontinua ou punteada. As claves son letras só a 2,5 mm; con outra distancia son rombos iguais, e a lenda dá a súa orde de arriba abaixo. Cada corte entre dúas curvas leva un aspa, e a páxina de texto dá as súas coordenadas.

Exemplo, x² e x + 2 coa zona que pechan:
1. Escolle unha función cuadrática con a = 1, b = 0 e c = 0.
2. No paso Funcións preme Engadir e escolle unha lineal con m = 1 e n = 2.
3. No estudo, o nodo dos puntos de corte di (−1, 1) e (2, 4).
4. En Rexións preme Engadir, escolle entre dúas funcións e unha trama. Os límites propostos xa son −1 e 2.
5. No último paso, reduce o rango: x de −3 a 3 e y de −1 a 6. Co rango automático a zona pode quedar pequena para a trama.

### Percorrer a gráfica co teclado
Na xanela da gráfica, F8 entra no modo exploración. As frechas esquerda e dereita seguen a curva e o programa di x, y e se crece ou decrece. Avisa dos puntos notables, das unións de tramos, das descontinuidades e das zonas fóra do dominio ou da xanela.

- **Ctrl+Esquerda e Ctrl+Dereita** saltan dun punto notable a outro.
- **Arriba e Abaixo** cambian de función sen cambiar x.
- **Ctrl+I** repite o aviso e **Ctrl+R** le o resumo do estudo.
- **O paso** escóllese no menú Explorar: unha décima de marca, unha marca enteira ou outro valor.

Os avisos van no idioma da táboa braille escollida. F8 ou Esc volven á edición de puntos. Espazo e Supr cambian puntos tamén durante a exploración.

### Oír a gráfica
F9 reproduce un varrido de esquerda a dereita da función activa, a da exploración. Maiús+F9 reproduce todas á vez, cada unha co seu timbre. Esc córtao. O ton é máis agudo canto maior é y, e o son pasa do oído esquerdo ao dereito: apréciase mellor con auriculares.

| Óese | Significa |
|---|---|
| Un clic | A curva cruza o eixe x |
| Unha campá | Máximo ou mínimo |
| Dous clics seguidos | Descontinuidade |
| Silencio | Fóra do dominio |
| Ton que treme | A curva sae da xanela por arriba ou por abaixo |

Na exploración, cada paso soa cun ton curto. No menú Son expórtase o varrido a un ficheiro WAV e ábrense as opcións: duración, frecuencias, volume, sinais e ton de cada paso. Valen para todas as gráficas e lémbranse.

Se non hai ningún dispositivo de audio, o programa avisa; a exportación a WAV segue funcionando. Se conectas un co programa aberto, reinícialo.

### Tipos de función
| Tipo | Forma | Condicións |
|---|---|---|
| Lineal | m·x + n | |
| Cuadrática | a·x² + b·x + c | a distinto de 0 |
| Polinómica | coeficientes desde o termo independente, separados por `;` | grao de 1 a 6 |
| Racional | un polinomio dividido por outro | grao 4 como máximo |
| Exponencial | a·b^(c·x + d) + k | b positiva e distinta de 1 |
| Logarítmica | a·log_b(c·x + d) + k | b positiva e distinta de 1 |
| Trigonométrica | A·f(B·x + C) + D | f é seno, coseno ou tanxente; B distinto de 0 |
| Valor absoluto | a·\|x − h\| + k | |
| Raíz | a·ⁿ√(x − h) + k | n enteiro, 2 ou máis |
| Expresión libre | a que escribas | mira a táboa seguinte |

Exemplo de polinómica: `-4; 0; 1` é x² − 4. Os valores admiten coma decimal, fraccións (`3/4`), `pi` e `e`.

### Que se pode escribir nunha expresión
| Escríbese | Significa |
|---|---|
| `+` `-` `*` `/` `^` e parénteses | Operacións; `x^2` é x ao cadrado |
| `2x`, `3(x+1)` | A multiplicación pódese omitir. `1/2x` é un medio por x |
| `sen(x)` ou `sin(x)`, `cos(x)`, `tan(x)` | Trigonométricas, en radiáns |
| `ln(x)`, `log(x; 10)` | Logaritmo neperiano e logaritmo coa súa base, que é obrigatoria |
| `raiz(x)`, `raiz(x; 3)` | Raíz cadrada e raíz doutro índice |
| `abs(x)`, `exp(x)` | Valor absoluto e e elevado a x |

As funcións levan sempre parénteses e a variable é `x`. Para a raíz cúbica de números negativos usa `raiz(x; 3)`: `x^(1/3)` só vale desde 0.

### Funcións a anacos
Cada tramo ten a súa función, un límite inferior e outro superior. Un límite pode ser un número, incluído ou excluído, ou infinito.

Por exemplo, x² se x é menor ca 0, e x + 1 se é maior ou igual ca 0:
1. Escolle «función a anacos», tipo cuadrática, e segue. Desmarca «O límite superior é máis infinito», escribe 0 e déixao excluído.
2. Na lista de tramos preme Engadir. Escolle lineal; o límite inferior xa é 0, incluído. Escribe 1 na ordenada na orixe.
3. Na lista podes editar, subir, baixar ou eliminar tramos. Preme Seguinte para ver o estudo.

Dous tramos non se poden solapar nin incluír o mesmo punto. Pode haber ocos: quedan fóra do dominio. Un tramo non pode ser un só punto.

### Símbolos táctiles
Cada X é un punto en relevo.

| Símbolo | Forma | Significado |
|---|---|---|
| Cadrado recheo | 3 por 3 puntos | Extremo de tramo ou de dominio incluído |
| Cadrado oco | 5 por 5 puntos, baleiro por dentro | Punto excluído: a curva chega, pero ese punto non é da función |
| Aspa | 3 por 3 puntos, en forma de X | Punto notable: raíz, máximo, mínimo ou inflexión |
| Liña continua | | A curva e os eixes |
| Liña de puntos moi espazados | Un punto e tres ocos | Asíntota |
| Marca curta nun eixe | Un punto a cada lado | Un paso da escala |
| Marca longa nun eixe | Dous puntos a cada lado | Cinco pasos |
| Punta de frecha | | Sentido positivo do eixe |
| Puntos soltos | | Cuadrícula, nos cruzamentos das marcas longas |

```
Incluído   Excluído   Notable
XXX        XXXXX      X.X
XXX        X...X      .X.
XXX        X...X      X.X
           X...X
           XXXXX
```

A páxina de texto leva a escala, a lenda e os puntos de esquerda a dereita coas súas coordenadas, porque os rótulos non caben na gráfica.

### Limitacións
- **Resultados aproximados**: se un cálculo exacto tarda máis de 3 segundos, faise con números. O estudo di que apartados son aproximados; neles podería faltar algo.
- **Infinitos puntos**: dunha función periódica detállase un período. Se non é periódica, como `x*sen(x)`, estúdanse uns 100 puntos.
- **Detalles esmagados**: se a función crece moito, a proposta automática deixa pequena a parte central. Reduce o rango no último paso.
- **Símbolos moi xuntos**: se dous non caben, debúxase o máis importante. O outro segue na lista de puntos, e o programa avisa.
- **Xanela**: rexéitase se as marcas quedan demasiado xuntas ou un período ocupa menos de 8 puntos.
- **Enteiros con palabras en braille**: nas páxinas de texto só van en código matemático as fórmulas, as fraccións, as raíces, as potencias e π. «Menos 2» segue con palabras.
- **Símbolos sen comprobar en papel**: revisa unha proba impresa antes de usalos na aula.

## Figuras xeométricas
«Nova figura» (Ctrl+Maiús+M, no menú Matemáticas) abre un asistente de tres pasos. Usa o papel escollido na xanela principal.

1. **Plano**: se se debuxan os eixes, a escala e a táboa braille, que decide tamén o idioma do texto. A escala pode axustarse á páxina ou ser real, para medir con regra: entón escríbese cantos milímetros mide 1 unidade.
2. **Elementos**: a lista da figura. «Engadir» abre un diálogo onde se escolle o elemento, como se define e os seus datos. Tamén se pode editar, eliminar, subir e baixar.
3. **Propiedades**: as medidas da figura e os avisos, nunha árbore. Ctrl+C copia un apartado e Ctrl+Maiús+C, todo.

### Elementos
| Elemento | Como se define |
|---|---|
| Punto | As súas coordenadas |
| Segmento | Dous puntos; un punto, dirección e lonxitude; ou a altura desde un punto a unha base |
| Recta e semirrecta | Dous puntos, ou un punto e unha dirección |
| Triángulo | Tres lados; dous lados e o ángulo que forman; un lado e os seus dous ángulos; dous lados e o ángulo oposto ao primeiro; ou tres vértices |
| Rectángulo, cadrado, rombo, paralelogramo e trapecio | Os seus lados, ángulos, altura ou diagonais |
| Polígono | Os seus vértices en orde |
| Polígono regular | Número de lados, de 3 a 30, e lado ou raio |
| Circunferencia e círculo | Centro e raio, ou tres puntos |
| Arco e sector | Centro, raio e ángulos |
| Elipse | Centro, semieixes e xiro |
| Ángulo marcado | O vértice e un punto de cada lado |

O círculo e o sector pódense encher; a circunferencia e o arco son só a liña. Os ángulos van en graos.

### Escribir puntos e marcas
Un punto escríbese de tres formas:
- **O nome** dun xa definido: `A`. Só valen os de elementos anteriores da lista.
- **As súas coordenadas**, separadas por punto e coma: `2; 3`.
- **Nome e coordenadas**, para poder usalo despois: `A = 2; 3`.

Os lados e os vértices que levan marca escríbense separados por comas, `AB, CD`, ou coa palabra `todos`.

| Marca | Como se nota |
|---|---|
| Ángulo recto | Un cadrado no vértice |
| Lados iguais | Un, dous ou tres trazos curtos que cruzan o lado |
| Lados paralelos | Unha frecha no lado |
| Recheo | Unha trama, como nas rexións dunha imaxe |

Os puntos con nome levan claves braille: letras a 2,5 mm e rombos a 2,0 e 1,6 mm. A páxina de texto di a que corresponde cada unha.

Se outro elemento usa os puntos do que queres eliminar ou mover, o programa non o permite e di por que. Se hai dous triángulos coas medidas dadas, pregunta cal.

### Exemplo: triángulo rectángulo coa súa altura
1. En Elementos preme Engadir e escolle triángulo, «dous lados e o ángulo que forman». Escribe b = 4, A = 90 e c = 4. Os vértices chámanse A, B e C.
2. En «Vértices con marca de ángulo recto» escribe `A`. Na marca de lados iguais de 1 trazo escribe `AB, CA`. Acepta.
3. Engade un segmento definido por «altura, perpendicular desde un punto»: desde `A`, coa base de `B` a `C`.
4. Preme Seguinte, revisa as propiedades e preme Rematar.

A figura ábrese na súa propia xanela, co editor de puntos. Gárdase, expórtase e imprímese como unha gráfica. Dunha figura gardada pódense cambiar os puntos, pero non os elementos.

## Gráficos estatísticos
«Novo gráfico estatístico» (Ctrl+Alt+M, no menú Matemáticas) abre un asistente de tres pasos.

1. **Datos**: escríbeos ou pégaos, un por liña, ou preme «Importar CSV ou XLSX». O programa di cantos datos e series leu. Se hai un erro, di a súa liña e a súa columna.
2. **Gráfico**: o tipo, as súas opcións, se a páxina de texto leva a táboa de datos e a táboa braille.
3. **Resumo**: as medidas e os avisos, nunha árbore que se pode copiar. Se o gráfico non se pode debuxar, di por que e non deixa rematar.

### Como se escriben os datos
Cada liña é unha categoría e de un a tres valores, separados por punto e coma ou tabulador:
```
Curso;Rapaces;Rapazas
Primeiro;12;14
Segundo;10,5;9
Terceiro;8;13
```
- Vale tamén unha lista de números, para un histograma, ou unha lista de palabras, que se contan.
- Os decimais levan coma. Un número como `1.234` é dubidoso: o programa pide escribilo doutra forma.
- «Primeira liña» di se é de títulos ou un dato. Normalmente decídese soa; nunha lista de palabras con título, escolle «é de títulos».
- Dun libro de Excel escóllese a folla. Os `.xls` antigos gárdanse antes como `.xlsx`.

### Tipos de gráfico
| Tipo | Para que serve | Límites |
|---|---|---|
| Barras verticais ou horizontais | Comparar categorías, con ata 3 series | En A4 vertical a 2,5 mm caben 12 verticais ou 19 horizontais |
| Histograma | Repartir números en intervalos | Só a primeira serie |
| Sectores | Partes dun total | Ata 6 sectores, sen negativos; só a primeira serie |
| Liñas | Evolución | O eixe vertical pode non comezar en 0 |
| Dispersión | Relación entre dúas variables; a primeira columna é x | Só a primeira serie |

- **Sectores pequenos**: «Reunir os sectores pequenos en Outros» xunta os menores do 5 % e os que pasan de 6.
- **Varias series de barras**: cada unha leva a súa trama, pero nas barras estreitas non cabe. Entón recoñécese polo seu lugar no grupo, e o programa avisa.
- **Claves**: cada categoría leva a súa e a páxina de texto di cal é. O histograma non leva claves: o texto numera os intervalos.

O gráfico ábrese na súa propia xanela, co editor de puntos. Dun gardado pódense cambiar os puntos, pero non os datos.

## Abrir ficheiros de GeoGebra
Os ficheiros `.ggb` ábrense tamén con Ctrl+O. Primeiro un cadro di que non se puido importar, se hai algo. Despois ábrese un asistente co demais:
- **Sen funcións**, o de figuras. Os elementos pódense editar.
- **Con funcións**, o de gráficas, con 3 funcións como máximo. Os puntos, as rectas e as figuras van nos mesmos eixes. No paso Xeometría pódense eliminar, pero non cambiar.

A escala proposta é «a xanela de GeoGebra», a parte do plano que se vía ao gardar; pódese cambiar. Dun esvarador úsase o seu valor actual.

Só se importa o visible dunha vista gráfica, a que ten máis obxectos. Non se importan os obxectos 3D, os lugares xeométricos, os botóns, as caixas de verificación nin os ángulos de máis de 180 graos. Tampouco as funcións que son o resultado dun comando, as trigonométricas inversas nin `log(x)` sen base: escribe `ln(x)` ou `log(10, x)` en GeoGebra. Compara sempre o resultado co orixinal.

## Revisar a lexibilidade
O panel «Revisión de lexibilidade», debaixo da vista, busca o que se pode confundir ao tacto. Calcúlase de novo tras cada cambio. Dá unha puntuación de 0 a 100 e unha lista de achados: erros, avisos e suxestións, co seu sitio e unha proposta.

1. **Percorre os achados** con F2 e Maiús+F2. A vista sinala cada un.
2. **Aplica a proposta** con Intro ou con «Aplicar a proposta». Segundo o caso, borra algo, amplía, simplifica, cambia as tramas ou abre o panel ou o diálogo onde se resolve.
3. **Desfaina** con Ctrl+Z se non te convence.

Ao imprimir e ao exportar lese a puntuación. «Revisar a lexibilidade» pecha o diálogo sen imprimir nin exportar e volve aos achados.

Nas xanelas de gráficas, figuras e gráficos estatísticos só se aplican os borrados e a repartición en varias follas. O demais decídese no seu asistente, ao crear o debuxo.

### Perfil de lector
O perfil di canto se esixe. É o mesmo en todas as xanelas e lémbrase.

| Que se mira | Principiante | Intermedio | Experto |
|---|---|---|---|
| Puntos baleiros entre dúas liñas, como mínimo | 3 | 2 | 2 |
| Ángulo entre dúas liñas, como mínimo | 30 graos | 20 graos | 15 graos |
| Tamaño dun elemento, como mínimo | 8 mm | 6 mm | 5 mm |
| Tramas distintas, como máximo | 3 | 4 | 5 |
| Claves, como máximo | 8 | 15 | 26 |
| Elementos, como máximo | 15 | 30 | 50 |

Tamén se sinalan os fragmentos de 1 ou 2 puntos, as zonas saturadas de puntos e os puntos no bordo da páxina. Os valores aínda non se axustaron con lectores: unha puntuación alta non substitúe a proba ao tacto.

## Repartir un debuxo en varias follas
Se un debuxo ten demasiado detalle para unha folla, Ctrl+H (no menú Ver) amplíao e repárteo en varias. Serve con imaxes soltas, SVG, gráficas, figuras e gráficos estatísticos, pero non coas imaxes dun documento nin nos lotes.

1. **Escolle como repartir**: por número de follas, ata 3 filas e 3 columnas, ou por escala, do 100 ao 300 % do tamaño nunha folla.
2. **Escolle a superposición**, de 0 a 15 mm: a franxa que se repite en dúas follas veciñas para pegalas.
3. **Escolle os engadidos**: as marcas de unión, o número de cada folla e a folla guía, que leva o debuxo completo reducido.
4. **Le o resumo e acepta.** Repartir borra os puntos editados a man, e o programa pide confirmación: faino antes de editar.

Na vista, Ctrl+AvPáx e Ctrl+RePáx pasan dunha folla a outra. Os cortes esquivan as claves, os símbolos e os rótulos; se non é posible, o programa avisa. Para volver a unha soa folla, escolle 1 fila e 1 columna.

Ao imprimir ou exportar saen, nesta orde, a lenda ou o texto, as instrucións de montaxe, a guía e as follas, de esquerda a dereita e de arriba abaixo.

![Diálogo Repartir en varias follas. A lista Repartir segundo (o número de follas), os campos Filas de follas (2), Columnas de follas (2), Escala, desactivado, e Superposición para pegar (10 mm), e as caixas Marcas de unión, Número en cada folla e Folla guía co debuxo completo, as tres marcadas. Debaixo, o resumo: 4 follas en 2 filas e 2 columnas, máis guía e instrucións, e o tamaño que pode ter o debuxo. Abaixo, Aceptar e Cancelar.](manual/capturas/gl/hojas.png)

### Montar as follas
1. Ordénaas. A esquina en forma de L marca a parte superior esquerda de cada folla e leva dentro o seu número.
2. Recorta a marxe esquerda das follas que teñen outra á súa esquerda, e a superior das que teñen outra arriba.
3. Pega cada bordo recortado enriba da folla veciña, de xeito que coincidan as marcas de unión: trazos curtos, perpendiculares ao bordo que comparten.

A montaxe aínda non se comprobou en papel: proba antes con 2 follas.

## Ver o debuxo nunha liña braille
Ctrl+L abre unha xanela co debuxo en braille de 8 puntos, para lelo na liña braille sen imprimir. Funciona con imaxes, gráficas e a imaxe dun documento aberta no editor. Cada cela mostra 2 columnas e 4 filas de puntos.

1. Escribe en «Celas da liña braille» (Alt+C) cantas ten a túa, de 8 a 100. Lémbrase.
2. Percorre o debuxo de arriba abaixo coas frechas ou coas teclas da liña braille.
3. Se o debuxo é máis ancho que a liña, repártese en bloques: Ctrl+Dereita e Ctrl+Esquerda pasan dun a outro. Ctrl+Arriba e Ctrl+Abaixo avanzan 10 liñas dunha vez.

O cursor é o mesmo que o da vista: se o moves nunha xanela, móvese na outra. A barra de estado di a súa fila e a súa columna. Nesta xanela non se cambian os puntos.

Se a liña non mostra os puntos, escolle en NVDA unha táboa de saída que admita os patróns braille Unicode.

## Pantallas táctiles
Ctrl+Maiús+T (menú Ver, «Pantalla táctil») abre unha xanela co debuxo á resolución dunha pantalla táctil de varias liñas. Funciona con imaxes, gráficas, figuras e gráficos estatísticos. En «Modelo» escóllese o aparello.

### Que se pode facer con cada aparello
| | Dot Pad 320 | Monarch |
|---|---|---|
| Pins | 60 columnas por 40 filas | 96 columnas por 40 filas |
| Enviar o debuxo directamente | Si, por USB ou Bluetooth | Non |
| Exportar unha imaxe PNG | Si, para abrila con Dot Canvas Web | Si |
| Exportar un libro eBraille, cos textos | Non | Si |

Ningún dos dous se probou aínda con ImaBraille, e os fabricantes non confirmaron a distancia entre pins nin como mostran os ficheiros. O cadro «Avisos» lémbrao: comproba o resultado ao tacto.

### Conectar un Dot Pad
1. Acende o aparello. Conecta o cable ao USB-C esquerdo ou activa o Bluetooth do ordenador.
2. Se o está usando NVDA ou outro programa, desconéctao alí: só o pode usar un programa á vez.
3. Preme «Buscar aparellos» e espera uns 9 segundos.
4. Escolle o teu en «Aparellos encontrados» e preme «Conectar».

Desde ese momento, o aparello mostra o mesmo que a xanela e actualízase con cada cambio. As súas teclas de avance moven a vista a esquerda e dereita; F1 súbea, F2 báixaa, F3 afasta e F4 achega. As 20 celas de texto non se usan.

### Ampliar e percorrer
Ctrl+Máis e Ctrl+Menos achegan e afastan, ata 16 veces. Alt+frechas moven a vista. Cada cambio di que parte se ve. Ao ampliar, unha gráfica de funcións calcúlase de novo, con máis detalle e con outras marcas nos eixes; non leva os puntos editados a man.

No modo exploración dunha gráfica (F8), unha marca de 2 por 2 pins sinala o punto actual e a vista séguea.

### Exportar
Ctrl+Maiús+X garda a parte que se ve:
- **Imaxe PNG**: un píxel por pin ou 10 píxeles por pin. Se o aparello cambia o tamaño da primeira, proba coa segunda.
- **Libro eBraille** (`.ebrl`, só Monarch): leva tamén os textos en braille. Pide título, autor e produtor da edición.

## Táboas braille
| Táboa | Para que serve |
|---|---|
| Español | Grao 1, letra a letra. É a predeterminada e a máis fiable nos dous sentidos |
| Español contraído | Estenografía. De braille a texto é pouco fiable: revisa o resultado, sobre todo os números |
| Catalán | Textos en catalán. Algúns signos que non son cataláns, como «á», «ñ», «º» ou «#», saen como códigos: escribe «3r» e non «3.º». De braille a texto, revisa o punto, a interrogación final e a «l·l» |
| Éuscaro | Textos en éuscaro. Hoxe usa o mesmo braille que o español de grao 1 |
| Galego | Textos en galego. Hoxe usa o mesmo braille que o español de grao 1 |

As traducións faias liblouis. Revisa sempre un texto antes de entregalo.

**Nota sobre o éuscaro e o galego**: liblouis aínda non ten unha táboa propia destes idiomas; as súas remiten á española de grao 1. Se un transcritor atopa un signo distinto, pódese crear unha táboa propia sen cambiar o programa: un ficheiro `imabraille-eu.ctb` ou `imabraille-gl.ctb` en `vendor\liblouis\tables` (no executable, `_internal\vendor\liblouis\tables`). Debe comezar con `include es-g1.ctb` e engadir só os signos verificados. O programa úsaa en canto existe, sen reiniciar.

## Formatos de exportación
| Formato | Para que serve |
|---|---|
| `.ibe` | Traballo para a impresora Index, coas imaxes en todo o seu detalle |
| `.brf` | Braille ASCII, para outros programas, liñas braille e impresoras |
| `.bra` | Braille español. A codificación non se comprobou cun ficheiro real: próbao antes de usalo |
| `.txt` | Braille Unicode (⠁⠃⠉). Só no tratamento de textos |
| `.pdf` | Copia en tinta, para quen ve. Faise con Ctrl+Maiús+E ou nun lote |
| `.pdf` para papel microcapsulado | Debuxo en liñas negras para o papel que se incha coa calor: mira «Papel microcapsulado» |

En `.brf` e `.bra` as imaxes debúxanse con celas de texto e perden detalle. Para imprimir unha imaxe na Index, usa `.ibe` ou Ctrl+P. Un `.txt` en braille Unicode non se pode volver abrir como braille.

## Copia en tinta
Ctrl+Maiús+E garda un PDF cos mesmos puntos que o braille e, debaixo de cada liña, o seu texto. Serve para que unha persoa que ve siga ou revise a folla. Funciona con imaxes, documentos, textos, gráficas, figuras e gráficos estatísticos.

| Opción | Que fai |
|---|---|
| Axustado a A4 | Reduce a folla se non cabe en A4. É a opción inicial |
| Tamaño real | A copia mide o mesmo que a folla braille, para superpoñelas |
| Imaxe orixinal atenuada | Pon a imaxe de partida, en claro, debaixo dos puntos |
| Espello | Reflicte os puntos, para revisar a folla polo reverso. Os textos séguense lendo |

As liñas de braille cambiadas a man e os ficheiros `.brf` ou `.bra` sen pasar a texto saen sen o seu texto en tinta, e o programa avisa.

### Superpoñer a copia e a folla braille
1. Imprime a páxina de calibración: mira «Calibración».
2. Mide nela a distancia do bordo esquerdo e do bordo superior ao primeiro punto, e escríbeas no diálogo. Lémbranse.
3. Escolle «Tamaño real» e imprime o PDF ao 100 %, sen axustar á páxina.

Sen esas medidas a copia pode quedar desprazada. A superposición aínda non se comprobou en papel.

## Papel microcapsulado
O papel microcapsulado ínchase coa calor onde hai tinta negra. «Exportar para papel microcapsulado», no menú Ficheiro, garda un PDF co debuxo en liñas negras continuas, non en puntos, e os textos en braille. Serve con imaxes, documentos, gráficas, figuras, gráficos estatísticos e debuxos en varias follas. Tamén é un formato dos lotes.

| Opción | Que fai |
|---|---|
| Papel do PDF | A4 ou A3. O debuxo vai a tamaño real: se non cabe, o programa pide un papel maior |
| Grosor das liñas | De 0,5 a 2 mm. Proponse 1 mm |
| Texto dos rótulos da imaxe | En braille dentro do gráfico, ou nunha lenda á parte con claves. O rótulo que non cabe dentro leva a súa clave e vai na lenda |
| Texto en tinta en gris moi claro | Engade os textos para quen ve. Poden incharse algo |

![Diálogo Exportar para papel microcapsulado. A lista Papel do PDF (A4), o campo Grosor das liñas (1), a lista Texto dos rótulos da imaxe (En braille, dentro do gráfico) e a caixa Texto en tinta en gris moi claro, sen marcar. Debaixo, o recordatorio de imprimir ao 100 % con tóner ou tinta con carbono. Abaixo, Aceptar e Cancelar.](manual/capturas/gl/microcapsulado.png)

1. Imprime o PDF ao 100 %, sen axustalo á páxina.
2. Usa tóner ou tinta con carbono: as impresoras láser adoitan servir e moitas de inxección, non.
3. Pasa a folla polo forno, segundo as instrucións do seu fabricante.

Os grosores e as tramas aínda non se comprobaron en papel. A orde `prueba-microcapsulado` crea unha folla para comparalos.

## Dobre cara e numeración de páxinas
As dúas caixas están no diálogo de imprimir, e tamén ao exportar un `.ibe` que teña texto. O resumo di cantas follas sairán.

- **Dobre cara (só texto)**: as gráficas e imaxes van sempre no anverso dunha folla, co reverso en branco.
- **Numerar páxinas**: o número vai na primeira liña de cada páxina de texto. As gráficas contan, pero non levan número.

A elección lémbrase. Os formatos `.brf` e `.bra`, a copia en tinta e a liña de ordes non levan nin dobre cara nin números. Ao imprimir un lote, cada ficheiro comeza nunha folla nova e na páxina 1.

Antes de usar a dobre cara nun traballo longo, proba con poucas páxinas: aínda non se comprobou en papel.

## Menú Aula: alumnado e grupos
«Alumnado» (Ctrl+Alt+A) garda os grupos e os seus alumnos neste equipo, para preparar o material de cada un sen escoller cada vez a súa táboa braille. É opcional: sen alumnado, o resto do programa funciona igual.

1. Preme «Engadir grupo» e escribe o seu nome e, se queres, o curso e a materia.
2. Preme «Engadir alumno» e escribe o seu nome ou un alias. Escolle o seu grupo, a súa táboa braille e o seu perfil de lector: mira «Perfil de lector».
3. As notas son opcionais e breves. Non escribas nelas datos de saúde nin de contacto.

Os grupos non se borran: «Arquivar grupo» quítaos das listas e «Recuperar grupo» devólveos. Nun mesmo grupo non pode haber dous nomes iguais: engade unha inicial ou usa un alias.

Cando hai alumnado, os diálogos de imprimir e de exportar teñen a lista «Para:».
- **Un alumno**: o texto tradúcese coa súa táboa e a lexibilidade mídese co seu perfil. Se cambia o número de páxinas, o programa dio. O braille aberto dun ficheiro ou cambiado a man non se toca.
- **Un grupo**: non cambia nada nas páxinas; só queda anotado no rexistro.

![Diálogo Alumnado. A árbore de grupos e alumnos ten o grupo 3.º B, 3.º ESO, Matemáticas, con Alias 1, Alias 2 e Alias 3, cada un co seu braille e o seu perfil. Están os botóns Engadir grupo, Engadir alumno, Editar, Arquivar grupo, Borrar alumno, Exportar os seus datos e Pechar.](manual/capturas/gl/alumnado.png)

### Datos do alumnado: que se garda, onde e como se borra
Esta sección describe o que fai o programa, para que o centro o teña en conta no seu rexistro de actividades de tratamento. Non é un consello legal: consulta a quen leve a protección de datos no teu centro.

| Que se garda | Onde |
|---|---|
| Nome ou alias, grupo, táboa braille, perfil de lector e notas de cada alumno | `aula.sqlite`, en `%APPDATA%\ImaBraille` |
| Rexistro de impresións: data, usuario de Windows, destinatario, título e ruta do traballo, impresora, follas, copias, puntos e lexibilidade | O mesmo `aula.sqlite` |
| Copia exacta do impreso, que nunha ficha leva o nome do alumno | Cartafol `registro`, en `%APPDATA%\ImaBraille` |

- **Todo queda neste equipo**, na conta de Windows de quen o usa. O programa non o envía a ningún sitio nin o pon na biblioteca compartida. Os ficheiros non van cifrados: protéxenos o contrasinal e os permisos de Windows.
- **Podes usar alias** en lugar de nomes. É o máis prudente se outras persoas usan a mesma conta.
- **Ver os datos dun alumno**: «Exportar os seus datos» gárdaos nun ficheiro `.json`, que se le co Bloc de notas.
- **Borrar un alumno**: «Borrar alumno» quita os seus datos, as súas anotacións do rexistro e as súas copias exactas. Antes di cantas son. Non se pode desfacer.
- **Borrar o antigo**: o rexistro baléirase só ao comezar cada curso: mira «Rexistro de impresións».

O programa non pode borrar o que gardases fóra dese cartafol: as fichas exportadas, que levan o nome no ficheiro, os datos exportados, as listas do rexistro con nomes, as copias de seguridade e as follas impresas. `registro.txt`, o ficheiro de erros, pode conter nomes de ficheiros: tamén se pode borrar.

## Fichas de exercicios
«Nova ficha» (Ctrl+Alt+F, no menú Aula) abre un editor para facer unha folla de exercicios, imprimila para un alumno ou un grupo e sacar o seu solucionario. «Abrir ficha» abre unha gardada.

1. **Escribe a cabeceira**: título, materia, curso e data. Escolle o papel e a táboa braille que se usará se a ficha non é para un alumno.
2. **Engade exercicios** con «Engadir». Cada un ten o seu enunciado e, se queres, un material ou unha pauta, liñas en branco para a resposta e unha solución escrita, que só sae no solucionario.
3. **Ordénaos** con Alt+frecha arriba e Alt+frecha abaixo. Intro edita o exercicio escollido e Supr elimínao.
4. **Revisa a ficha** con F5: a vista previa mostra as páxinas de cada versión. Ctrl+AvPáx e Ctrl+RePáx pasan dunha a outra.
5. **Gárdaa** con Ctrl+S, nun ficheiro `.imaficha`. Leva dentro unha copia dos proxectos que usa e nunca o nome dun alumno.
6. **Xera as copias** con Ctrl+P: mira «Xerar as fichas dun grupo».

O material pode ser un proxecto gardado, un da biblioteca, ou unha gráfica, unha figura ou un gráfico estatístico que se crea nese momento. Cada gráfico vai na súa páxina, despois do seu enunciado, co número do exercicio nunha esquina. En papel microcapsulado, o enunciado e o gráfico comparten páxina se caben.

A páxina do enunciado di só o necesario para ler o debuxo: a escala, as liñas e as claves. O estudo dunha función e as medidas dunha figura van no solucionario, para non dar a resposta.

![Editor de fichas. Arriba, a cabeceira: título Funcións cuadráticas, materia Matemáticas, curso 3.º ESO, data, táboa braille e papel. Debaixo, a lista con dous exercicios: o primeiro, con eixes baleiros e 2 liñas de resposta; o segundo, con 3 liñas de resposta. Despois, os botóns Engadir, Editar, Eliminar, Subir, Baixar, Vista previa e Xerar.](manual/capturas/gl/ficha.png)

### Pautas e partes ocultas
En «Trabállase con» escóllese unha pauta en branco en lugar dun material:

| Pauta | Que leva |
|---|---|
| Eixes baleiros | Os eixes coas súas marcas, co rango que se escriba, para debuxar enriba |
| Cuadrícula de puntos | Un punto cada 4 puntos da malla (8 mm a 2,0 mm), con eixes ou sen eles |
| Puntos para unir | Os puntos que se escriban, un por liña (`2; 3`). A 2,5 mm levan o seu número ao lado; a outras distancias, o enunciado dá a lista en orde. As liñas que os unen só saen no solucionario |

Para dar un debuxo incompleto, oculta unha parte ao alumno. Nunha gráfica, no paso «Funcións», usa «Ocultar ou amosar ao alumno». Nunha figura, marca «Oculto na versión do alumno das fichas» ao engadir ou editar o elemento. O oculto non se debuxa na ficha do alumno e si no solucionario, con outro estilo de liña se queda algún libre. Fóra das fichas debúxase como todo o demais.

### Variantes: datos distintos para cada alumno
Os exercicios cunha gráfica ou unha figura poden levar datos que cambian dun alumno a outro.

1. Co material xa escollido, preme «Variantes».
2. Engade un dato: o seu nome, por exemplo `a`, e desde que valor, ata cal e con que paso; ou unha lista de valores separados por punto e coma. Marca «Que non poida ser 0» se fai falta.
3. Cambia os campos do proxecto onde vai ese dato: escribe `{a}` en lugar do número. Tamén podes escribir `{a}` no enunciado e na solución.
4. Se é unha gráfica, podes pedir que o discriminante sexa maior que 0 ou que as raíces sexan enteiras.
5. Preme «Probar» para ver un exemplo.

Os mesmos alumnos reciben sempre os mesmos datos da mesma ficha, así que podes volver imprimila. Se cambias a orde dos exercicios, cambian os datos. Dous alumnos poden coincidir por azar. Cada solucionario leva os datos do seu alumno e o estudo ou as medidas xa calculados. Non se poden usar variantes se o proxecto ten puntos editados a man.

### Xerar as fichas dun grupo
1. No editor, preme Ctrl+P e escolle en «Para:» un alumno, un grupo ou ningún.
2. Escolle a versión: a do alumno, o solucionario ou as dúas. Coas dúas saen antes todas as fichas e despois todos os solucionarios.
3. Preme «Preparar e contar as follas». O programa fai unha copia para cada alumno, co seu nome, a súa táboa e o seu perfil, e di cantas follas son. Se unha copia falla, dio e segue coas demais.
4. Preme «Imprimir todo», ou escolle formato e cartafol e preme «Exportar ao cartafol»: gárdase un ficheiro por copia, co nome do alumno.

Para unha copia en tinta, escolle o formato `.pdf`. As fichas aínda non se comprobaron en papel: imprime unha antes de facer as de todo un grupo.

## Biblioteca do centro
A biblioteca é un cartafol con traballos que comparten varios docentes. Pode estar neste equipo ou na rede do centro. Non fai falta ningún servidor nin outro programa.

### Preparar o cartafol compartido
1. Pide a quen administre a rede un cartafol compartido, por exemplo `\\servidor\braille\biblioteca`. Quen vaia gardar traballos necesita permiso para ler, crear, cambiar e borrar; quen só os vaia consultar, permiso de lectura.
2. En cada equipo, abre «Preferencias da biblioteca», no menú Aula. Escribe a ruta do cartafol ou escólleo con «Examinar».
3. Preme «Probar o acceso». O programa di se o cartafol se pode ler e escribir, e cantas entradas ten.
4. Escribe o teu nome como queres que o vexan os demais docentes, e acepta.

- **Usa o mesmo cartafol en todos os equipos** e non cambies a man o que hai dentro.
- **Con permiso de só lectura** pódese buscar, abrir e imprimir, pero non gardar nin borrar.
- **A ruta non pode ser moi longa**: se non cabe, o programa dio.
- **Fai copias de seguridade** do cartafol, como de calquera outro do centro.
- **Se a rede se corta** coa xanela aberta, séguese buscando na última lista lida, pero non se poden abrir os traballos.

### Gardar un traballo
Ctrl+Alt+G garda na biblioteca o traballo da xanela na que esteas: imaxe, documento, gráfica, figura, gráfico estatístico ou ficha. O título, a táboa e a lexibilidade xa veñen postos. Engade descrición, materia, curso, tema e etiquetas: serven para atopalo despois.

Gardar non cambia nunca o que xa había: se o traballo saíu da biblioteca con «Duplicar e editar», escóllese entre unha versión nova e un traballo á parte. A lista mostra só a última versión.

Dunha ficha gárdase o modelo, sen alumnos. Pero **os demais docentes len o que ti escribes**: non poñas nomes de alumnos nos títulos, as descricións, as etiquetas nin os enunciados. O mesmo vale para as imaxes e os documentos.

### Buscar e usar un traballo
«Biblioteca» (Ctrl+Alt+B) abre a xanela de busca. Escribe en «Buscar»: dá igual con tiles ou sen eles e abonda o principio de cada palabra. Tamén podes filtrar por materia, curso, tema, etiqueta, idioma e perfil. O programa di cantos resultados hai.

| Orde | Que fai |
|---|---|
| Abrir copia (Intro) | Abre unha copia. Cambiala non cambia a biblioteca |
| Usar nunha ficha | Pon o traballo como material dun exercicio, nunha ficha nova ou nunha aberta |
| Imprimir | Imprímeo sen abrilo |
| Duplicar e editar | Abre unha copia que, ao gardala con Ctrl+Alt+G, pode ser a versión seguinte |
| Borrar (Supr) | Quítao para todo o centro, tras confirmalo. Se o gardou outra persoa, avisa |

O borrado pasa ao cartafol `_papelera` da biblioteca, coas súas versións anteriores, e elimínase aos 30 días. O programa non ten unha orde para recuperalo: avisa antes a quen administre o cartafol.

A lista ponse ao día cada minuto; con F5, ao momento.

![Xanela Biblioteca. Arriba, o campo Buscar e as listas Materia, Curso, Tema, Etiqueta, Idioma, Perfil de lector e Orde. No centro, os resultados: tres traballos, cada un co seu título, materia, curso, perfil, autora e data. Debaixo, os detalles do escollido e a súa miniatura, e os botóns para abrir, usar, imprimir, duplicar, borrar, exportar e importar.](manual/capturas/gl/biblioteca.png)

### Compartir con outros centros
«Exportar paquete» garda nun ficheiro `.imabiblio` o traballo escollido ou todos os resultados da busca. «Importar paquete» engade os doutro centro. Os que xa estaban non se cambian, e o programa di cales son. O paquete leva tamén o nome de quen gardou cada traballo.

## Rexistro de impresións
«Rexistro de impresións» (Ctrl+Alt+R, no menú Aula) di que se imprimiu, para quen e cantas follas. Anótase só cada envío á impresora e cada ficheiro `.prn` ou `.ibe` que se garda, tamén os dos lotes, as fichas e a liña de ordes. Non se anotan as páxinas de proba nin a de calibración.

1. **Filtra** por datas, impresora, alumno, grupo ou materia. O programa le cantas anotacións e follas hai.
2. **Mira os totais** por mes, grupo e materia na lapela «Totais» (Ctrl+Tab). Tamén contan os ficheiros gardados; o resumo di cantas desas follas non se imprimiron.
3. **Reimprime** con Intro ou con «Reimprimir». Sae exactamente o mesmo, aínda que o proxecto cambiase. Antes de enviar lese un resumo e pódese cambiar de impresora.
4. **Abre o proxecto** do que saíu con «Abrir o proxecto orixinal», se se gardou e segue no seu sitio.
5. **Exporta a lista** a Excel ou a CSV. Proponse sen nomes: os alumnos e os docentes saen cun código, e ocúltanse as rutas e os títulos con nomes de alumnos. Revisa o ficheiro antes de compartilo.

![Xanela Rexistro de impresións. Arriba, os filtros Período, Impresora, Desde, Ata, Alumno, Grupo e Materia. Na lapela Impresións, tres anotacións coa súa data, hora, título, destinatario e follas. Debaixo, os botóns Reimprimir, Abrir o proxecto orixinal, Exportar a lista e Preferencias, e o resumo de follas.](manual/capturas/gl/registro.png)

### Canto tempo se conserva
En «Preferencias» do rexistro escóllese:
- **Gardar unha copia exacta** do que se imprime. Está marcada. Sen ela non se pode reimprimir desde o rexistro. Quitala non borra as copias que xa hai.
- **Borrar o de cursos anteriores** ao comezar cada curso, o 1 de setembro. Está marcada. Se a quitas, escolle cantos meses se conserva.
- **Borrar agora o antigo**, sen esperar.

O antigo bórrase ao abrir o programa, e a barra de estado dio.

## Menú Accesibilidade
«Aparencia» cambia como se ve o programa. Os cambios vense ao momento; Aceptar gárdaos, Cancelar desfaios e Restablecer volve aos iniciais.

- **Tema**: o do sistema, claro, escuro ou dous de alto contraste.
- **Letra**: tipo e tamaño, de 100 % a 300 %.
- **Foco**: grosor, estilo e cor do marco que rodea o control activo.
- **Vista de puntos**: tamaño do punto; cor dos puntos, da imaxe de fondo, do cursor e da selección; e opacidade da imaxe.
- **Avisos do editor**: detallados ou breves.

O diálogo avisa se dúas cores se distinguen mal. Se Windows ten activado o contraste alto, úsanse as súas cores e non as do programa. Ao cambiar entre claro e escuro, os menús e as barras de desprazamento cambian ao reiniciar o programa. O tamaño de letra dos menús decídeo Windows.

![Diálogo Aparencia. Á esquerda, as opcións: tema claro, tamaño de letra 100 %, tipo de letra do sistema, grosor do foco 3, estilo continuo; cores do foco, dos puntos, da imaxe de fondo, do cursor e da selección; opacidade 100 e avisos detallados. Á dereita, unha vista previa cun botón co foco, unha lista e uns puntos co cursor e a selección. Abaixo, Restablecer, Aceptar e Cancelar.](manual/capturas/gl/apariencia.png)

## Idiomas
No menú Accesibilidade, «Idioma» ten tres listas:
- **Idioma da interface**: menús, diálogos e avisos. «O de Windows» segue o idioma de Windows se é un dos catro; se non, castelán. Cambia ao reiniciar: o programa pregunta se reinicia agora.
- **Idioma dos textos que se imprimen**: o estudo dunha gráfica, a descrición dunha figura ou dun gráfico e os demais textos que acompañan un debuxo. «O da táboa braille» usa o idioma da táboa escollida en cada traballo. Tamén é o idioma do recoñecemento de texto.
- **Táboa braille para os traballos novos**: a que se propón ao comezar.

Os tres lémbranse. As ordes da consola seguen en castelán e os seus textos usan o idioma de `--tabla`. Algunhas cousas seguen sempre en castelán: «Figura n.» dos documentos, as lendas dos debuxos e as páxinas de proba.

As traducións ao catalán, éuscaro e galego están pendentes de revisión por falantes nativos. Se unha cadea non está traducida, sae en castelán.

![Diálogo Idioma con tres listas: Idioma da interface (Galego), Idioma dos textos que se imprimen (O da táboa braille) e Táboa braille para os traballos novos (Español), e os botóns Aceptar e Cancelar.](manual/capturas/gl/idioma.png)

## Atallos
### En toda a xanela
| Teclas | Acción |
|---|---|
| Ctrl+O | Abrir imaxe |
| Ctrl+Maiús+O | Cargar documento |
| Ctrl+Maiús+P | Abrir proxecto |
| Ctrl+S | Gardar proxecto |
| Ctrl+Maiús+S | Gardar proxecto como |
| F5 | Converter o documento |
| Esc | Nunha imaxe dun documento, volver ao documento |
| Ctrl+Maiús+X | Exportar a imaxe ou o documento (`.ibe`, `.brf` ou `.bra`) |
| Ctrl+Maiús+E | Exportar a copia en tinta |
| Ctrl+B | Converter por lotes |
| Ctrl+P | Imprimir |
| Ctrl+T | Tratamento de textos |
| Ctrl+M | Nova gráfica |
| Ctrl+Maiús+M | Nova figura |
| Ctrl+Alt+M | Novo gráfico estatístico |
| Ctrl+Alt+A | Alumnado |
| Ctrl+Alt+F | Nova ficha |
| Ctrl+Alt+B | Biblioteca |
| Ctrl+Alt+G | Gardar na biblioteca |
| Ctrl+Alt+R | Rexistro de impresións |
| Ctrl+L | Ver en liña braille |
| Ctrl+Maiús+T | Levar o debuxo á pantalla táctil |
| F2, Maiús+F2 | Achado seguinte ou anterior da revisión |
| Ctrl+H | Repartir en varias follas |
| Ctrl+AvPáx, Ctrl+RePáx | Folla seguinte ou anterior |
| Ctrl+Q | Saír |
| F1 | Abrir o manual |
| Ctrl+Z | Desfacer |
| Ctrl+Y | Refacer |
| Ctrl+Supr | Borrar o trazo conectado ao cursor |
| Ctrl+E | Ler o contorno de 3 por 3 puntos |
| F8 | Achegar a vista |
| F7 | Afastar a vista |
| F9 | Axustar a vista á xanela |
| Ctrl+Máis | Letra máis grande |
| Ctrl+Menos | Letra máis pequena |
| Ctrl+0 | Tamaño de letra normal |
| Ctrl+1 | Mostrar ou agochar a imaxe |
| Ctrl+2 | Mostrar ou agochar os puntos |
| F6 | Panel seguinte |
| Maiús+F6 | Panel anterior |

A páxina de calibración e a exportación para papel microcapsulado están no menú Ficheiro. Borrar puntos illados e os modos do rato están no menú Edición. As cores, a letra e o indicador de foco cámbianse en Accesibilidade, Aparencia.

### Nos paneis de rótulos, rexións, elementos importados e revisión
| Teclas | Acción |
|---|---|
| Intro na lista de rótulos | Corrixir o texto |
| Supr na lista de rótulos | Borrar o rótulo |
| Intro na lista de rexións | Cambiar o nome |
| Supr na lista de rexións | Quitar a trama |
| Espazo na lista de elementos importados | Mostrar ou agochar |
| Intro na lista de achados | Aplicar a proposta |

### Na xanela da liña braille
| Teclas | Acción |
|---|---|
| Ctrl+Dereita, Ctrl+Esquerda | Bloque seguinte ou anterior |
| Ctrl+Abaixo, Ctrl+Arriba | Baixar ou subir 10 liñas |
| Ctrl+W | Pechar a xanela |

### Na xanela da pantalla táctil
| Teclas | Acción |
|---|---|
| Ctrl+Máis, Ctrl+Menos | Achegar ou afastar |
| Alt+frechas | Mover a vista |
| Ctrl+Maiús+C | Centrar no cursor |
| Ctrl+I | Oír que parte se ve |
| Ctrl+Maiús+X | Exportar |
| Ctrl+W | Pechar a xanela |

### No tratamento de textos
| Teclas | Acción |
|---|---|
| Ctrl+O | Abrir un texto ou braille |
| Ctrl+S | Gardar o texto en tinta |
| Ctrl+Maiús+S | Gardar o texto como |
| Ctrl+Maiús+X | Exportar o braille |
| Ctrl+Maiús+E | Exportar a copia en tinta |
| Ctrl+P | Imprimir o braille |
| F5 | Converter |
| Ctrl+Maiús+M | Modo matemático: o braille da liña actual |
| Ctrl+G | Ir a unha páxina |
| F6 | Cambiar de área |
| Ctrl+W | Pechar a xanela |

### Na xanela dunha gráfica
| Teclas | Acción |
|---|---|
| Ctrl+S | Gardar proxecto |
| Ctrl+Maiús+S | Gardar proxecto como |
| Ctrl+Alt+G | Gardar na biblioteca |
| Ctrl+Maiús+X | Exportar o estudo e a gráfica |
| Ctrl+Maiús+E | Exportar a copia en tinta |
| Ctrl+P | Imprimir o estudo e a gráfica |
| F8 | Entrar no modo exploración ou saír del |
| Ctrl+I | Repetir o aviso |
| Ctrl+R | Ler o resumo do estudo |
| F9 | Oír o varrido da función activa |
| Maiús+F9 | Oír o varrido de todas as funcións |
| Esc | Parar o son |
| Ctrl+L | Ver en liña braille |
| Ctrl+Maiús+T | Levar o debuxo á pantalla táctil |
| F2, Maiús+F2 | Achado seguinte ou anterior da revisión |
| Ctrl+H | Repartir en varias follas |
| Ctrl+AvPáx, Ctrl+RePáx | Folla seguinte ou anterior |
| F6 | Cambiar entre o debuxo e a revisión |
| Ctrl+F8, Ctrl+F7, Ctrl+F9 | Achegar, afastar e axustar a vista |
| Ctrl+W | Pechar a xanela |

Serven tamén os atallos de edición e letra da xanela principal.

### Na xanela dunha figura ou dun gráfico estatístico
| Teclas | Acción |
|---|---|
| Ctrl+S | Gardar proxecto |
| Ctrl+Maiús+S | Gardar proxecto como |
| Ctrl+Alt+G | Gardar na biblioteca |
| Ctrl+Maiús+X | Exportar o texto e o debuxo |
| Ctrl+Maiús+E | Exportar a copia en tinta |
| Ctrl+P | Imprimir o texto e o debuxo |
| Ctrl+L | Ver en liña braille |
| Ctrl+Maiús+T | Levar o debuxo á pantalla táctil |
| F2, Maiús+F2 | Achado seguinte ou anterior da revisión |
| Ctrl+H | Repartir en varias follas |
| Ctrl+AvPáx, Ctrl+RePáx | Folla seguinte ou anterior |
| F6 | Cambiar entre o debuxo e a revisión |
| F8, F7, F9 | Achegar, afastar e axustar a vista |
| Ctrl+W | Pechar a xanela |

Serven tamén os atallos de edición e letra da xanela principal.

### Na xanela dunha ficha
| Teclas | Acción |
|---|---|
| Ctrl+S | Gardar a ficha |
| Ctrl+Maiús+S | Gardar a ficha como |
| Ctrl+Alt+G | Gardar na biblioteca |
| Intro na lista de exercicios | Editar o exercicio |
| Supr na lista de exercicios | Eliminar o exercicio |
| Alt+Arriba, Alt+Abaixo na lista de exercicios | Subir ou baixar o exercicio |
| F5 | Vista previa |
| Ctrl+AvPáx, Ctrl+RePáx na vista previa | Páxina seguinte ou anterior |
| Ctrl+P | Xerar, imprimir ou exportar |
| Ctrl+W | Pechar a xanela |

### Na biblioteca e no rexistro de impresións
| Teclas | Acción |
|---|---|
| Intro na lista | Na biblioteca, abrir unha copia; no rexistro, reimprimir |
| Supr na lista da biblioteca | Borrar o traballo |
| Ctrl+Tab no rexistro | Cambiar entre as impresións e os totais |
| F5 | Actualizar a lista |
| Ctrl+W | Pechar a xanela |

### No modo exploración dunha gráfica
| Teclas | Acción |
|---|---|
| Esquerda, Dereita | Mover x un paso |
| Ctrl+Esquerda, Ctrl+Dereita | Ir ao punto notable anterior ou seguinte |
| Arriba, Abaixo | Cambiar de función |
| Inicio, Fin | Ir aos extremos da xanela |
| Esc | Saír do modo |

### Na vista de puntos
| Teclas | Acción |
|---|---|
| Frechas | Mover o cursor un punto |
| Ctrl+frecha | Saltar ao punto seguinte nesa dirección |
| Inicio, Fin | Ir ao principio ou ao final da fila |
| Maiús+frecha, Maiús+Inicio, Maiús+Fin | Ampliar a selección |
| Esc | Quitar a selección |
| Espazo | Pór ou quitar o punto |
| Supr | Borrar a selección ou, se non a hai, o punto |
| Maiús+F10 ou tecla Menú | Menú contextual |

Co rato hai tres modos: selección, lapis (un clic pon ou quita un punto) e borrador (arrástrase).

## Que distancia escoller
- **2,0 mm**: a opción por defecto e a mellor para comezar.
- **1,6 mm**: máis detalle e liñas máis continuas. Úsaa en debuxos pequenos ou con moitas curvas.
- **2,5 mm**: puntos máis separados e menos detalle. Úsaa en figuras grandes e sinxelas, e cando haxa rótulos ou varias funcións: é a única con claves de letras.

Se hai avisos de liñas demasiado xuntas, os trazos poden confundirse ao tacto. Desactiva unha das dúas liñas, baixa a distancia entre puntos ou usa A3.

## Que filtros escoller
| Preaxuste | Para que serve |
|---|---|
| Debuxo de liñas | Debuxos a trazo; é o predeterminado |
| Diagrama | Esquemas limpos feitos con ordenador |
| Mapa | Figuras con recheo ou fondo desigual: segue os contornos |
| Fotografía | Fotos; case sempre hai que quitar liñas despois |

Parte dun preaxuste e cambia unha soa cousa cada vez:
- **Saen manchas ou riscos**: sobe a lonxitude mínima ou o suavizado.
- **Faltan liñas curtas**: baixa a lonxitude mínima.
- **Faltan liñas claras**: baixa o contraste mínimo ou proba o limiar adaptativo.
- **Sae ruído do fondo**: sobe o contraste mínimo.
- **Cada trazo sae dobre**: usa o modo «trazos», non «bordos».
- **As figuras recheas saen como unha raia**: usa o modo «bordos».
- **Non sae nada ou sae ao revés**: cambia «Inverter as cores».
- **As curvas saen con esquinas**: baixa a tolerancia de simplificación.
- **Só interesa a silueta**: en Situación, escolle só os contornos exteriores.

## Modelos de impresora
O diálogo de imprimir ten «Modelo de impresora». Cada cola de Windows lembra o seu modelo.

| Modelo | Estado | Papel |
|---|---|---|
| Everest-D V5 | Probado | Follas soltas |
| Basic-D V5 | Experimental | Papel continuo |
| FanFold-D V5 | Experimental | Papel continuo |
| BrailleBox V5 | Experimental | Só A4 horizontal |

«Experimental» quere dicir que os datos saen da documentación de Index, pero ninguén o probou en papel con este programa: imprime antes a páxina de calibración. Ao cambiar de modelo, o diálogo comproba que o papel lle serve e avisa se non.

«Encadernación do texto» escolle como saen as páxinas de texto a dobre cara:
- **Follas soltas**: todos os modelos.
- **Pregado en Z**: Basic-D e FanFold-D.
- **Caderno**: Everest-D e BrailleBox. Suponse que a impresora ordena as páxinas para dobrar as follas pola metade; cada folla mide o ancho da páxina polo dobre do seu longo.

As gráficas e os debuxos van sempre en follas soltas. O pregado en Z e o caderno non se probaron en ningún modelo. O `.ibe` exportado e a orde `imprimir` usan follas soltas.

![Diálogo de imprimir. Arriba, o resumo: lexibilidade 70, con 2 erros, impresora Everest-D V5, papel A4 vertical e 2 páxinas en 2 follas. Debaixo, o botón Revisar a lexibilidade, a lista Para (ningún), as caixas Dobre cara e Numerar páxinas, as listas Modelo de impresora (Everest-D V5), Encadernación do texto (Follas soltas) e Enviar por (ficheiro .prn), os campos que non se usan, desactivados, e os botóns Enviar e Cancelar.](manual/capturas/gl/imprimir.png)

## Calibración
Faina a primeira vez e cada vez que cambies de papel.

1. Escolle o papel e a distancia, e pon ese mesmo papel na impresora.
2. Abre o menú Ficheiro, «Imprimir páxina de calibración», e envíaa.
3. Comproba a folla: un marco no bordo, dúas regras cunha marca cada 10 puntos e unha letra F.

| Que comprobar | Resultado correcto |
|---|---|
| Marco | Tócanse os catro lados completos |
| Letra F | Lese dereita, nin xirada nin en espello |
| Entre dúas marcas seguidas | 16 mm a 1,6; 20 mm a 2,0; 25 mm a 2,5 |

Mide tamén a distancia do bordo esquerdo e do superior ao primeiro punto: serven para superpoñer a copia en tinta. Gárdanse por modelo de impresora.

- **Falta un lado do marco**: comproba o tamaño e a orientación do papel na impresora. Se están ben, sobe a marxe.
- **As medidas non coinciden**: anota a distancia escollida e o medido. O programa non as corrixe só; hai que revisar o protocolo.
- **O debuxo está descentrado**: axusta a posición do papel ou as marxes na impresora.

## Problemas ao imprimir
- **A impresora non aparece na lista**: instala o seu controlador de Index en Windows e volve abrir o diálogo.
- **Windows acepta o traballo, pero non sae nada**: comproba que a impresora está acesa, en liña e con papel, e que a cola non está en pausa.
- **Saen letras ou símbolos en vez do debuxo**: o traballo chegou a outra impresora ou procesouse como texto. Escolle a cola da Index.
- **Por rede non responde ou rexeita a conexión**: comproba o enderezo e o porto na impresora. O programa propón o 9100.
- **O debuxo sae cortado**: o papel da impresora non é o escollido no programa. O programa non pode cambialo desde o traballo.
- **Os puntos son febles**: sobe os impactos por punto a 2 ou 3. Tarda máis e pode perforar o papel fino.

## Se algo falla
O programa explica que pasou e que podes facer. Os detalles técnicos quedan en `%APPDATA%\ImaBraille\registro.txt`; pode conter nomes de ficheiros e cartafoles. Non é o rexistro de impresións. As opcións están en `configuracion.json`, no mesmo cartafol: se o borras co programa pechado, volven as iniciais.

## Desde a liña de ordes
No cartafol do programa (as ordes e as súas opcións están en castelán):
```powershell
.\imabraille-consola.exe convertir dibujo.png --preajuste dibujo --papel A4 --distancia 2.0 --salida debuxo.prn
.\imabraille-consola.exe convertir mapa.svg --papel A3 --distancia 2.5 --salida mapa.prn
.\imabraille-consola.exe convertir apuntamentos.docx --tabla gallego --papel A4 --salida apuntamentos.ibe
.\imabraille-consola.exe lote "C:\Apuntamentos" --formato ibe --salida "C:\Apuntamentos\braille"
.\imabraille-consola.exe lote "C:\Apuntamentos" --formato pdf --salida "C:\Apuntamentos\tinta"
.\imabraille-consola.exe lote "C:\Apuntamentos" --formato micro --salida "C:\Apuntamentos\micro"
.\imabraille-consola.exe grafica "x^3-3x" --rango -3 3 -5 5 --salida cubica.ibe --tinta cubica.png
.\imabraille-consola.exe grafica "x^2-4" --salida parabola.ibe --pantalla pines.png
.\imabraille-consola.exe grafica "x^2 si x<0" "x+1 si x>=0" --salida anacos.ibe
.\imabraille-consola.exe calibrar --papel A4 --distancia 2.0 --salida calibracion.prn
.\imabraille-consola.exe prueba-mixta --salida mixta.ibe
.\imabraille-consola.exe prueba-claves --salida claves.ibe
.\imabraille-consola.exe prueba-doble-cara --salida dobre.ibe
.\imabraille-consola.exe prueba-cmu --salida cmu.ibe
.\imabraille-consola.exe prueba-hojas --salida follas.ibe
.\imabraille-consola.exe prueba-microcapsulado --salida micro.pdf
.\imabraille-consola.exe impresoras
.\imabraille-consola.exe imprimir debuxo.prn --cola "Nome da impresora"
```
En `grafica`, cada tramo vai entre comiñas coa súa condición: `x<0`, `x>=2` ou `0<=x<2`. Sen `--rango`, a xanela escóllese soa.

En `grafica`, `--pantalla` garda ademais un PNG cun píxel por pin para a pantalla táctil. `--aparato` escolle o modelo: `dot_pad_320` (se non se indica) ou `monarch`.

En `lote`, `--subcarpetas` inclúe os subcartafoles. Os `.ggb` só se converten con `lote`, non con `convertir`. Ctrl+C cancélao. O código de saída é 0 se todo foi ben, 1 se fallou algún ficheiro e 2 se se cancelou ou non puido comezar.

A extensión de `--salida` escolle o formato dun documento ou dunha gráfica: `.ibe`, `.brf` ou `.bra`. As táboas son `espanol`, `contraido`, `catalan`, `euskera` e `gallego`. `imprimir` pide confirmación antes de enviar. A axuda de cada orde pídese con `--help`.

## Licenzas
ImaBraille traduce con liblouis 3.40.0, biblioteca libre con licenza LGPL 2.1 ou posterior. O son usa sounddevice e PortAudio, e o recoñecemento de texto usa pywinrt, os tres con licenza MIT. As follas de cálculo lense con openpyxl e os debuxos SVG, con svgelements, os dous con licenza MIT. A copia en tinta e o PDF para papel microcapsulado usan reportlab, con licenza BSD. As fórmulas usan MathCAT e latex2mathml, os dous con licenza MIT. Os avisos e as licenzas están no cartafol `licencias`.

## Glosario
Os termos que usa o programa nos catro idiomas. As columnas de éuscaro e galego son propostas pendentes de revisión.

| Castelán | Catalán | Éuscaro | Galego |
|---|---|---|---|
| punto (braille) | punt | puntu | punto |
| celda | cel·la | gelaxka | cela |
| tabla braille | taula braille | braille taula | táboa braille |
| impresora braille | impressora braille | braille inprimagailua | impresora braille |
| línea (de la imagen) | línia | lerroa | liña |
| imagen | imatge | irudia | imaxe |
| filtro | filtre | iragazkia | filtro |
| rótulo | rètol | etiketa | rótulo |
| clave | clau | gakoa | clave |
| trama | trama | testura | trama |
| región | regió | eskualdea | rexión |
| función | funció | funtzioa | función |
| tramo | tram | tartea | tramo |
| estudio | estudi | azterketa | estudo |
| dominio | domini | definizio-eremua | dominio |
| recorrido (imagen) | recorregut | irudia | percorrido |
| raíz | arrel | erroa | raíz |
| máximo / mínimo | màxim / mínim | maximoa / minimoa | máximo / mínimo |
| asíntota | asímptota | asintota | asíntota |
| discontinuidad | discontinuïtat | etenunea | descontinuidade |
| página | pàgina | orrialdea | páxina |
| doble cara | doble cara | bi aldeetan | dobre cara |
| copia en tinta | còpia en tinta | tintazko kopia | copia en tinta |
| lote | lot | sorta | lote |
| abrir / guardar | obrir / desar | ireki / gorde | abrir / gardar |
| deshacer / rehacer | desfer / refer | desegin / berregin | desfacer / refacer |
| exportar / imprimir | exportar / imprimir | esportatu / inprimatu | exportar / imprimir |
| alumno | alumne | ikaslea | alumno |
| ficha | fitxa | fitxa | ficha |
| ejercicio | exercici | ariketa | exercicio |
| solucionario | solucionari | erantzunak | solucionario |
| pauta | pauta | txantiloia | pauta |
| variante | variant | aldaera | variante |
| biblioteca | biblioteca | liburutegia | biblioteca |
| registro de impresiones | registre d'impressions | inprimaketa-erregistroa | rexistro de impresións |

# Manual d'ImaBraille

> **Traducció pendent de revisió.** Aquest manual és una traducció del castellà (`MANUAL.md`) que encara no ha revisat cap parlant nadiu. Si alguna cosa no és clara o no coincideix amb el programa, mana la versió castellana. Els termes segueixen el glossari del final.

ImaBraille converteix les línies d'una imatge en punts braille i els imprimeix en una Index Everest-D V5 (i, de manera experimental, en altres models Index V5). També passa textos i documents sencers a braille, estudia funcions matemàtiques i dibuixa gràfiques, figures geomètriques i gràfics estadístics tàctils. Tot es pot fer amb el teclat. La interfície és en castellà, català, basc i gallec; F1 obre aquest manual en l'idioma de la interfície.

## Obrir el programa
Obre `ImaBraille.exe`. Ha de ser a la seva carpeta, al costat de `_internal`: no moguis el fitxer sol.

Amb una imatge, la finestra té sis taulers: opcions, línies, rètols, regions, vista i revisió de la llegibilitat. Passa de l'un a l'altre amb F6 i Maj+F6. La barra d'estat mostra cada avís.

![Finestra principal amb una imatge oberta. A l'esquerra, el tauler d'opcions: paper A4 vertical, marge de 10 mm, distància de 2 mm, preajust Dibuix de línies i opcions de detecció. Al centre, el tauler de línies amb 4 línies activades i, a sota, el de rètols amb el rètol a: CASA. A la dreta, el tauler de regions amb 3 regions i la vista de punts amb el dibuix d'una casa; a sota de la vista, el tauler de revisió diu: Llegibilitat 70, 2 errors. La barra d'estat diu que la detecció ha acabat.](manual/capturas/ca/principal.png)

## Ús pas a pas
1. **Obre una imatge** amb Ctrl+O (PNG, JPG, BMP, TIFF o WebP). També obre dibuixos `.svg` i fitxers `.ggb` de GeoGebra: mira les seves seccions. Funcionen millor els dibuixos de línies fosques sobre fons clar.
2. **Tria el paper** al tauler d'opcions: mida, orientació, marge i distància entre punts. Fes-ho abans d'editar: canviar-lo després esborra els punts editats a mà, i el programa demana confirmació.
3. **Tria un preajust**. El càlcul comença sol després de cada canvi. La barra d'estat avisa quan acaba.
4. **Revisa les línies** al tauler de línies. Cada fila diu número, orientació, longitud, color i si està activada; si no ho està, diu per què. Amb Espai actives o desactives la línia triada. El que decideixis a mà mana sobre els filtres; «Treure els ajustos manuals» ho anul·la.
5. **Revisa els rètols i les regions**, si n'hi ha: mira les dues seccions següents.
6. **Edita els punts** a la vista: mou el cursor amb les fletxes i posa o treu punts amb Espai. Amb F2 es recorre el que es pot llegir malament: mira «Revisar la llegibilitat».
7. **Desa el projecte** amb Ctrl+S. Conserva la imatge, les opcions, els rètols, les trames i l'edició, però no l'historial de desfer.
8. **Imprimeix** amb Ctrl+P. Llegeix el resum, tria per on enviar, les còpies i els impactes, i prem Envia. Amb Ctrl+Maj+X s'exporta sense imprimir: mira «Formats d'exportació».

## Rètols de la imatge
En obrir una imatge, el programa cerca el text que conté amb el reconeixement de text (OCR) de Windows. Cada rètol trobat es treu del dibuix, perquè les seves lletres no surtin com a punts, i rep una clau: a, b, c… En imprimir o exportar surt abans una pàgina de text amb la llegenda, per exemple «a: Riu Ebre».

El reconeixement s'equivoca: **revisa sempre la llista** del tauler de rètols. Cada fila diu la clau, el text, on és, la confiança i si s'omet del dibuix. La confiança és una estimació del programa.

- **Corregir el text**: Retorn.
- **Esborrar un rètol**: Supr. El que hi hagi a la seva zona torna a detectar-se com a línies. Serveix per treure els falsos.
- **Afegir-ne un que falta**: a la vista, porta el cursor al seu lloc o selecciona la zona amb Maj i les fletxes. Després prem «Afegir a la posició marcada».
- **Dibuixar com a línies**: el rètol es dibuixa amb punts, sense clau ni llegenda.
- **Cercar ara** (Alt+H): repeteix la cerca, per exemple amb un altre idioma. Conserva els rètols corregits o escrits a mà.

Perquè no cerqui res, desmarca «Cercar rètols en obrir una imatge» (Alt+B). L'elecció i l'idioma es recorden.

### Instal·lar l'idioma del reconeixement
Si l'idioma no és al Windows, la llista ho diu i el tauler explica què cal fer. Hi ha dues maneres:
- Al Windows: Configuració, Hora i idioma, Idioma i regió. Afegeix l'idioma amb el seu reconeixement de text.
- Al PowerShell obert com a administrador:

```powershell
Add-WindowsCapability -Online -Name "Language.OCR~~~es-ES~0.0.1.0"
```
Per al català, el basc o el gallec, canvia `es-ES` per `ca-ES`, `eu-ES` o `gl-ES`, si el Windows ho ofereix. Després reinicia el programa. Si el Windows no té l'idioma dels continguts, el programa fa servir el castellà i ho avisa. Tesseract, que és opcional, sí que té els quatre idiomes (mira «Instal·lar Tesseract»).

### Claus braille al dibuix
- **A 2,5 mm**, la clau s'escriu amb lletres braille. Després de la z segueixen aa, ab… És la distància recomanada si hi ha rètols.
- **A 2,0 i 1,6 mm** no hi caben lletres: a cada lloc hi ha un rombe, i la llegenda segueix l'ordre de lectura, de dalt a baix i d'esquerra a dreta.

Si la clau no cap al lloc del rètol, es posa al buit lliure més proper, unida amb una línia guia de punts. Si tampoc no hi cap, el programa avisa i la clau només surt a la llegenda. Per fer lloc, fes servir 2,5 mm amb paper A3 o treu línies.

## Regions i trames
Una regió és una zona tancada per les línies del dibuix, com un país en un mapa. El tauler de regions les numera en ordre de lectura i diu el seu nom, la trama, la superfície i les veïnes.

1. Tria una regió a la llista: la vista la ressalta.
2. Tria la seva trama. Supr la treu.
3. Canvia el nom amb Retorn. Si hi ha un rètol a dins, la regió ja porta el seu text; amb el nom buit s'hi torna.

«Assignar trames automàticament» dona una trama a les regions que no en tenen, diferent de la de les veïnes, i en deixa sense les petites.

| Trama | Com es nota |
|---|---|
| Puntejat dispers | Punts solts, separats |
| Puntejat dens | Punts solts, més junts |
| Ratllat horitzontal, vertical o diagonal | Línies en aquesta direcció |
| Quadrícula | Línies horitzontals i verticals creuades |

La trama deixa un marge buit al costat de les línies i les claus, perquè se segueixin notant. La llegenda diu quina regió porta cadascuna, per exemple «Ratllat horitzontal: França».

El programa avisa si dues regions veïnes porten la mateixa trama, si n'hi ha més de 5 de diferents o si una regió és massa petita. Si una zona no apareix a la llista, el seu contorn és obert: activa'l al tauler de línies o prova un altre preajust.

Els rètols i les trames només funcionen amb imatges soltes, no amb les d'un document ni amb l'ordre `convertir`.

## Obrir dibuixos SVG
Un SVG desa línies, no píxels. El programa fa servir les del fitxer, sense detectar-les. S'obre amb Ctrl+O, com una imatge: els seus textos passen a ser rètols.

Apareix un tauler més, el d'elements importats, amb els avisos, les capes i les línies de cadascuna:
- **Amagar o mostrar** una capa o una línia: Espai. Amagar una capa no treu els seus textos: esborra'ls al tauler de rètols.
- **«Posa les trames dels farciments»** dona una trama a cada color de farciment; el blanc queda sense trama. Substitueix els noms i les trames que ja tinguin les regions, i el programa demana confirmació.
- **«Mida real»** dibuixa l'SVG amb les seves mesures. Només serveix si el fitxer les dona en mil·límetres, centímetres, polzades o punts i si cap al paper. Canviar-ho esborra els punts editats a mà.

Els avisos diuen el que canvia. Les línies discontínues es dibuixen contínues. Els retalls, les màscares, els filtres i les puntes de fletxa s'ignoren, i també el que queda fora del full. A les imatges incloses dins del fitxer es detecten les línies com en qualsevol altra; les enllaçades no es carreguen.

## Carregar un document
Serveixen `.docx`, `.odt`, `.pdf` (també escanejats), `.txt` i `.html`. Els `.doc` i `.rtf` s'han de desar abans com a `.docx`.

1. **Carrega el document** amb Ctrl+Maj+O. Apareix la llista de blocs: títols, paràgrafs, llistes i imatges, en ordre.
2. **Tria la taula braille, el preajust de les imatges i el paper**. Canviar el paper esborra els punts editats a mà a les imatges, i el programa demana confirmació.
3. **Revisa les imatges**. A la llista, Espai inclou o omet la imatge triada i Retorn l'obre a l'editor, amb les seves pròpies opcions i punts. Esc torna al document.
4. **Converteix** amb F5. El resum diu quantes pàgines surten i els avisos.
5. **Imprimeix** amb Ctrl+P, **exporta** amb Ctrl+Maj+X o **desa el projecte** amb Ctrl+S. El projecte conserva el document i l'edició de cada imatge.

### Text i imatges no comparteixen pàgina
Cada imatge ocupa una pàgina sencera. La pàgina de text anterior acaba amb «Figura 1» i el seu text alternatiu, i el text continua en una pàgina nova. La impressora no té documentat com barrejar els dos modes en un full.

En imprimir, també a doble cara, cada tram de text o de gràfics s'envia com un treball a part, en ordre. Si es desa en un fitxer, surten `nom-1.prn`, `nom-2.prn` i següents.

### Què no es carrega
- Les notes al peu i les imatges EMF, WMF, SVG o malmeses: el programa avisa.
- El número de les llistes numerades de DOCX, ODT i HTML. En TXT i PDF es conserva.
- En HTML, les imatges d'Internet.
- En PDF els títols i paràgrafs es dedueixen de la lletra i la posició: revisa l'ordre. Les capçaleres i els números de pàgina surten com a text.

### PDF escanejats
Si alguna pàgina del PDF és una imatge, sense text, el programa ofereix reconèixer-la. Només des de la finestra principal: el lot i l'ordre `convertir` carreguen el PDF sense reconèixer.

1. **Tria les pàgines i el motor**. La llista porta marcades totes les escanejades. El motor és l'OCR de Windows o Tesseract, si està instal·lat. L'idioma és el dels textos (menú Accessibilitat, Idioma). Prem «Reconèixer» o, per carregar el PDF sense elles, «No reconèixer».
2. **Espera**. El progrés diu quina pàgina es reconeix; Cancel·la atura la feina.
3. **Revisa el text de cada pàgina**. És un text editable: un paràgraf per línia, «# » davant d'un títol (un coixinet per nivell), «- » davant d'un element de llista i «[Imatge 1]» on va una figura; si esborres aquesta línia, la figura no s'inclou. F7 porta a la paraula dubtosa següent i Maj+F7 a l'anterior; la llista «Paraules dubtoses» també les mostra. «Acceptar pàgina» passa a la següent. Cancel·la, després de confirmar-ho, carrega el PDF sense el text reconegut.

El programa reconstrueix paràgrafs, títols, llistes, dues columnes i figures, i uneix les paraules partides amb guionet al final de la línia. És una estimació: revisa sempre el resultat. Les paraules dubtoses són una ajuda, no una garantia: també hi pot haver errors sense marcar. El text revisat es desa al projecte.

![Diàleg per reconèixer pàgines escanejades. Diu que aquestes pàgines no tenen text i demana marcar les que es volen reconèixer; la Pàgina 1 està marcada. A Motor de reconeixement hi ha triat l'OCR de Windows i Tesseract està desactivat, amb la nota que no està instal·lat. Botons Reconèixer i No reconèixer.](manual/capturas/ca/escaneado.png)

### Instal·lar Tesseract (opcional)
Tesseract és un altre motor de reconeixement, lliure. Sol reconèixer millor que el de Windows, dona una confiança real de cada paraula i té català, basc i gallec.

1. Baixa l'instal·lador de Windows des de la pàgina del projecte Tesseract (enllaç «Tesseract at UB Mannheim» de la seva documentació) i instal·la'l.
2. A l'instal·lador, a «Additional language data», marca «Spanish», «Catalan», «Basque» i «Galician». Els seus codis són `spa`, `cat`, `eus` i `glg`. Si ja el tens instal·lat, copia els fitxers `.traineddata` que faltin a la carpeta `tessdata` de Tesseract.
3. Afegeix la carpeta de Tesseract (normalment `C:\Program Files\Tesseract-OCR`) a la variable `Path` del Windows i reinicia el programa.

Si fas servir el codi font, instal·la també el paquet amb `pip install -e ".[ocr]"`. L'executable l'inclou només si es va crear amb aquest paquet instal·lat. Sense Tesseract, l'opció apareix desactivada i ho explica.

## Convertir diversos fitxers alhora
«Convertir per lots» (Ctrl+B, al menú Fitxer) converteix totes les imatges i els documents d'una carpeta amb les mateixes opcions.

1. Prem «Tria la carpeta» o «Tria els fitxers». «Inclou les subcarpetes» cerca també dins d'elles. La llista mostra el que es convertirà.
2. Comprova la carpeta de sortida. Es proposa `braille`, dins de la carpeta triada.
3. Tria el paper, el preajust, la taula braille dels documents i el format: `.ibe`, `.brf`, `.bra` o un dels dos `.pdf`: la còpia en tinta o el PDF per a paper microcapsulat, que fa servir les últimes opcions del seu diàleg.
4. Prem Comença. El programa diu cada fitxer que acaba. Cancel·la o Esc aturen el lot i conserven el que ja s'ha convertit.
5. En acabar, llegeix el resultat. Des d'allà s'obre la carpeta de sortida, es veu l'informe i s'imprimeix tot.

- **Si un fitxer falla**, el lot continua amb el següent. L'informe, `informe_lote.txt`, diu la causa i els avisos de cadascun.
- **Mai no se substitueix un fitxer**: si el nom ja existeix, el nou porta un número.
- **Tot es desa en una sola carpeta**, també el que era en subcarpetes.
- **No es cerquen rètols ni es posen trames.** Per a això, obre la imatge solta. Els textos d'un SVG sí que porten clau i llegenda.
- **Per tenir el braille i la còpia en tinta**, fes dos lots: un en `.ibe` i un altre en `.pdf`.

![Diàleg Convertir per lots. A l'esquerra, els botons per triar la carpeta i els fitxers, la casella Inclou les subcarpetes, la llista de fitxers que es convertiran, encara buida, i la carpeta de sortida. A la dreta, paper, orientació, marge, distància, preajust, taula braille dels documents, format de sortida (.ibe), progrés i resultat. A baix, Comença i Cancel·la.](manual/capturas/ca/lotes.png)

## Menú Text: tractament de textos
S'obre amb Ctrl+T, en una altra finestra amb dues àrees: text en tinta i braille. Fa servir el paper triat a la finestra principal.

1. Escriu el text o obre'l amb Ctrl+O (`.txt`, `.brf` o `.bra`).
2. Tria la taula, el sentit (text a braille o braille a text) i la representació del braille.
3. Prem F5. El focus passa al resultat, que ja està repartit en línies i pàgines.
4. Desa el text en tinta amb Ctrl+S, exporta el braille amb Ctrl+Maj+X o imprimeix-lo amb Ctrl+P.

Si la conversió substitueix alguna cosa escrita a mà, el programa demana confirmació. De braille a text, el que no es pot traduir apareix com `\456/` (els punts del signe) i el programa diu en quina línia és.

![Finestra Tractament de textos. A dalt, les llistes Taula (Espanyol), Sentit (Text a braille) i Representació del braille (Unicode) i el botó Convertir. A sota, dues àrees: a l'esquerra, el text en tinta «ImaBraille. Braille 2026.»; a la dreta, el mateix text en braille Unicode. La barra d'estat dona les línies i els caràcters de cada àrea.](manual/capturas/ca/textos.png)

### Fórmules en codi matemàtic
Les fórmules surten en codi matemàtic braille (CMU) amb totes les taules. Si falta la biblioteca que les converteix, les gràfiques, les figures i els gràfics estadístics les escriuen amb paraules.

- **En un text o en una fitxa** (enunciat i solució), escriu la fórmula en LaTeX entre dos signes `$`: `L'àrea és $\pi r^2$`. Per escriure un dòlar, posa `\$`.
- **En un document HTML**, les fórmules MathML (`<math>`) es converteixen soles. Als altres documents, el signe `$` és un dòlar.
- **Mode matemàtic** (Ctrl+Maj+M, al tractament de textos): converteix la línia on és el cursor i en mostra el braille, sense canviar el text. Si la línia no porta `$`, tota ella és una fórmula. Esc tanca.

Una fórmula no es parteix si cap en una línia. Si no hi cap, es talla després d'un operador. Una fórmula mal escrita dona un error que diu quina és. L'ordre `prueba-cmu` fa una prova amb 20 fórmules per revisar-les en paper.

El mode matemàtic serveix per comprovar una fórmula abans de convertir tot el text. Per exemple, amb el cursor en una línia que digui `\frac{x+1}{2}`, en mostra el braille; en tancar, el cursor continua a la mateixa línia.

Alguns exemples de LaTeX:

| S'escriu | És |
|---|---|
| `$\frac{a}{b}$` | Fracció de a entre b |
| `$x^{2}$`, `$x_{1}$` | Potència i subíndex |
| `$\sqrt{x}$`, `$\sqrt[3]{x}$` | Arrel quadrada i cúbica |
| `$\operatorname{sen} x$` | Sinus, escrit «sen» |

La conversió la fa la biblioteca MathCAT, que ja ve amb el programa. Per substituir-la per una versió nova cal recompilar-la amb Rust; els passos són a `licencias\mathcat\LEEME.md`, dins de la carpeta del programa (en castellà), i es fan al codi font d'ImaBraille, no al programa instal·lat.

## Menú Matemàtiques: gràfiques de funcions
«Gràfica nova» (Ctrl+M) obre un assistent per dibuixar fins a 3 funcions. El títol diu el pas en què és. Alt+S passa al següent i Alt+A torna a l'anterior. La gràfica fa servir el paper triat a la finestra principal: tria'l abans.

1. **Tipus de funció**: tria una funció o una funció a trossos, i el seu tipus.
2. **Paràmetres**: escriu els valors. El quadre «Fórmula resultant» diu com queda. Si un valor no és vàlid, l'error es llegeix en sortir del camp.
3. **Trams**: només a les funcions a trossos.
4. **Funcions**: la llista de les que porta la gràfica, 3 com a màxim. «Afegir» i «Editar» obren els passos anteriors. «Canviar l'estil» tria la línia: contínua, discontínua o puntejada; si una altra funció ja la porta, s'intercanvien.
5. **Estudi**: es calcula sol; pot trigar uns 15 segons per funció. Amb diverses, hi ha un node per a cadascuna i un altre amb els punts de tall. Es recorre amb les fletxes. Ctrl+C copia un apartat i Ctrl+Maj+C, tot.
6. **Regions**: opcional; Alt+S el salta. Una regió pot ser sota una corba, entre dues funcions o ser la solució d'una inequació, i s'omple amb una trama. Entre dues funcions es proposen com a límits els seus dos primers talls. Si en acabar s'avisa que és massa petita per a la trama, fes servir un rang menor de x i de y.
7. **Finestra i opcions**: la part del pla que es dibuixa, el pas de les marques, els punts notables, la quadrícula, les asímptotes i la taula braille, que també decideix l'idioma del text.

«Mostra les fórmules» tria si les fórmules es llegeixen a la pantalla amb paraules («x al quadrat», «x menor que 10») o amb signes («x²», «x < 10»). Amb signes, `x ∈ ℝ` vol dir tots els nombres reals, i `f(x) → 2`, que la funció tendeix a 2. Això no canvia el braille: vegeu «Fórmules en codi matemàtic».

En acabar, la gràfica s'obre a la seva pròpia finestra, amb el mateix editor de punts que les imatges. Des d'allà es pot:
- **Desar el projecte** amb Ctrl+S. Conserva les funcions, les regions, la finestra, les opcions i els punts editats. S'obre amb Ctrl+Maj+P des de la finestra principal; l'estudi es torna a calcular.
- **Imprimir** amb Ctrl+P o **exportar** amb Ctrl+Maj+X: surten les pàgines amb l'estudi, l'escala i la llegenda, i després la gràfica.
- **Exportar en tinta** una imatge PNG per a qui hi veu. No porta els punts editats a mà.

![Primer pas de l'assistent Gràfica nova: «Pas 1 de 6. Tipus de funció». Té les llistes Definició (una funció), Tipus de funció (Lineal) i Mostra les fórmules (amb paraules), i els botons Anterior, Següent i Cancel·la.](manual/capturas/ca/grafica.png)

### Diverses funcions
Es diuen a, b i c. Cadascuna porta la seva clau al costat de la corba i un estil de línia diferent: contínua, discontínua o puntejada. Les claus són lletres només a 2,5 mm; amb una altra distància són rombes iguals, i la llegenda en dona l'ordre de dalt a baix. Cada tall entre dues corbes porta una creu, i la pàgina de text en dona les coordenades.

Exemple, x² i x + 2 amb la zona que tanquen:
1. Tria una funció quadràtica amb a = 1, b = 0 i c = 0.
2. Al pas Funcions prem Afegir i tria una lineal amb m = 1 i n = 2.
3. A l'estudi, el node dels punts de tall diu (−1, 1) i (2, 4).
4. A Regions prem Afegir, tria entre dues funcions i una trama. Els límits proposats ja són −1 i 2.
5. A l'últim pas, redueix el rang: x de −3 a 3 i y de −1 a 6. Amb el rang automàtic la zona pot quedar petita per a la trama.

### Recórrer la gràfica amb el teclat
A la finestra de la gràfica, F8 entra al mode exploració. Les fletxes esquerra i dreta segueixen la corba i el programa diu x, y i si creix o decreix. Avisa dels punts notables, les unions de trams, les discontinuïtats i les zones fora del domini o de la finestra.

- **Ctrl+Esquerra i Ctrl+Dreta** salten d'un punt notable a un altre.
- **Amunt i Avall** canvien de funció sense canviar x.
- **Ctrl+I** repeteix l'avís i **Ctrl+R** llegeix el resum de l'estudi.
- **El pas** es tria al menú Explorar: una dècima de marca, una marca sencera o un altre valor.

Els avisos van en l'idioma de la taula braille triada. F8 o Esc tornen a l'edició de punts. Espai i Supr canvien punts també durant l'exploració.

### Sentir la gràfica
F9 reprodueix un escombratge d'esquerra a dreta de la funció activa, la de l'exploració. Maj+F9 les reprodueix totes alhora, cadascuna amb el seu timbre. Esc el talla. El to és més agut com més gran és y, i el so passa de l'orella esquerra a la dreta: s'aprecia millor amb auriculars.

| Se sent | Vol dir |
|---|---|
| Un clic | La corba creua l'eix x |
| Una campana | Màxim o mínim |
| Dos clics seguits | Discontinuïtat |
| Silenci | Fora del domini |
| To que tremola | La corba surt de la finestra per dalt o per baix |

A l'exploració, cada pas sona amb un to curt. Al menú So s'exporta l'escombratge a un fitxer WAV i s'obren les opcions: durada, freqüències, volum, senyals i to de cada pas. Valen per a totes les gràfiques i es recorden.

Si no hi ha cap dispositiu d'àudio, el programa avisa; l'exportació a WAV continua funcionant. Si en connectes un amb el programa obert, reinicia'l.

### Tipus de funció
| Tipus | Forma | Condicions |
|---|---|---|
| Lineal | m·x + n | |
| Quadràtica | a·x² + b·x + c | a diferent de 0 |
| Polinòmica | coeficients des del terme independent, separats per `;` | grau d'1 a 6 |
| Racional | un polinomi dividit per un altre | grau 4 com a màxim |
| Exponencial | a·b^(c·x + d) + k | b positiva i diferent d'1 |
| Logarítmica | a·log_b(c·x + d) + k | b positiva i diferent d'1 |
| Trigonomètrica | A·f(B·x + C) + D | f és sinus, cosinus o tangent; B diferent de 0 |
| Valor absolut | a·\|x − h\| + k | |
| Arrel | a·ⁿ√(x − h) + k | n enter, 2 o més |
| Expressió lliure | la que escriguis | mira la taula següent |

Exemple de polinòmica: `-4; 0; 1` és x² − 4. Els valors admeten coma decimal, fraccions (`3/4`), `pi` i `e`.

### Què es pot escriure en una expressió
| S'escriu | Vol dir |
|---|---|
| `+` `-` `*` `/` `^` i parèntesis | Operacions; `x^2` és x al quadrat |
| `2x`, `3(x+1)` | La multiplicació es pot ometre. `1/2x` és un mig per x |
| `sen(x)` o `sin(x)`, `cos(x)`, `tan(x)` | Trigonomètriques, en radiants |
| `ln(x)`, `log(x; 10)` | Logaritme neperià i logaritme amb la seva base, que és obligatòria |
| `raiz(x)`, `raiz(x; 3)` | Arrel quadrada i arrel d'un altre índex |
| `abs(x)`, `exp(x)` | Valor absolut i e elevat a x |

Les funcions porten sempre parèntesis i la variable és `x`. Per a l'arrel cúbica de nombres negatius fes servir `raiz(x; 3)`: `x^(1/3)` només val des de 0.

### Funcions a trossos
Cada tram té la seva funció, un límit inferior i un altre de superior. Un límit pot ser un nombre, inclòs o exclòs, o infinit.

Per exemple, x² si x és menor que 0, i x + 1 si és més gran o igual que 0:
1. Tria «funció a trossos», tipus quadràtica, i continua. Desmarca «El límit superior és més infinit», escriu 0 i deixa'l exclòs.
2. A la llista de trams prem Afegir. Tria lineal; el límit inferior ja és 0, inclòs. Escriu 1 a l'ordenada a l'origen.
3. A la llista pots editar, pujar, baixar o eliminar trams. Prem Següent per veure l'estudi.

Dos trams no es poden solapar ni incloure el mateix punt. Hi pot haver buits: queden fora del domini. Un tram no pot ser un sol punt.

### Símbols tàctils
Cada X és un punt en relleu.

| Símbol | Forma | Significat |
|---|---|---|
| Quadrat ple | 3 per 3 punts | Extrem de tram o de domini inclòs |
| Quadrat buit | 5 per 5 punts, buit per dins | Punt exclòs: la corba hi arriba, però aquest punt no és de la funció |
| Creu | 3 per 3 punts, en forma de X | Punt notable: arrel, màxim, mínim o inflexió |
| Línia contínua | | La corba i els eixos |
| Línia de punts molt espaiats | Un punt i tres buits | Asímptota |
| Marca curta en un eix | Un punt a cada costat | Un pas de l'escala |
| Marca llarga en un eix | Dos punts a cada costat | Cinc passos |
| Punta de fletxa | | Sentit positiu de l'eix |
| Punts solts | | Quadrícula, als encreuaments de les marques llargues |

```
Inclòs     Exclòs     Notable
XXX        XXXXX      X.X
XXX        X...X      .X.
XXX        X...X      X.X
           X...X
           XXXXX
```

La pàgina de text porta l'escala, la llegenda i els punts d'esquerra a dreta amb les seves coordenades, perquè els rètols no caben a la gràfica.

### Limitacions
- **Resultats aproximats**: si un càlcul exacte triga més de 3 segons, es fa amb nombres. L'estudi diu quins apartats són aproximats; en aquests podria faltar alguna cosa.
- **Infinits punts**: d'una funció periòdica se'n detalla un període. Si no és periòdica, com `x*sen(x)`, s'estudien uns 100 punts.
- **Detalls aixafats**: si la funció creix molt, la proposta automàtica deixa petita la part central. Redueix el rang a l'últim pas.
- **Símbols molt junts**: si dos no hi caben, es dibuixa el més important. L'altre continua a la llista de punts, i el programa avisa.
- **Finestra**: es rebutja si les marques queden massa juntes o un període ocupa menys de 8 punts.
- **Enters amb paraules en braille**: a les pàgines de text només van en codi matemàtic les fórmules, les fraccions, les arrels, les potències i π. «Menys 2» continua amb paraules.
- **Símbols sense comprovar en paper**: revisa una prova impresa abans de fer-los servir a classe.

## Figures geomètriques
«Figura nova» (Ctrl+Maj+M, al menú Matemàtiques) obre un assistent de tres passos. Fa servir el paper triat a la finestra principal.

1. **Pla**: si es dibuixen els eixos, l'escala i la taula braille, que decideix també l'idioma del text. L'escala es pot ajustar a la pàgina o ser real, per mesurar amb regle: aleshores s'escriu quants mil·límetres mesura 1 unitat.
2. **Elements**: la llista de la figura. «Afegir» obre un diàleg on es tria l'element, com es defineix i les seves dades. També es pot editar, eliminar, pujar i baixar.
3. **Propietats**: les mesures de la figura i els avisos, en un arbre. Ctrl+C copia un apartat i Ctrl+Maj+C, tot.

### Elements
| Element | Com es defineix |
|---|---|
| Punt | Les seves coordenades |
| Segment | Dos punts; un punt, direcció i longitud; o l'altura des d'un punt a una base |
| Recta i semirecta | Dos punts, o un punt i una direcció |
| Triangle | Tres costats; dos costats i l'angle que formen; un costat i els seus dos angles; dos costats i l'angle oposat al primer; o tres vèrtexs |
| Rectangle, quadrat, rombe, paral·lelogram i trapezi | Els seus costats, angles, altura o diagonals |
| Polígon | Els seus vèrtexs en ordre |
| Polígon regular | Nombre de costats, de 3 a 30, i costat o radi |
| Circumferència i cercle | Centre i radi, o tres punts |
| Arc i sector | Centre, radi i angles |
| El·lipse | Centre, semieixos i gir |
| Angle marcat | El vèrtex i un punt de cada costat |

El cercle i el sector es poden omplir; la circumferència i l'arc són només la línia. Els angles van en graus.

### Escriure punts i marques
Un punt s'escriu de tres maneres:
- **El nom** d'un de ja definit: `A`. Només valen els d'elements anteriors de la llista.
- **Les seves coordenades**, separades per punt i coma: `2; 3`.
- **Nom i coordenades**, per poder fer-lo servir després: `A = 2; 3`.

Els costats i els vèrtexs que porten marca s'escriuen separats per comes, `AB, CD`, o amb la paraula `todos` (tots).

| Marca | Com es nota |
|---|---|
| Angle recte | Un quadrat al vèrtex |
| Costats iguals | Un, dos o tres traços curts que creuen el costat |
| Costats paral·lels | Una fletxa al costat |
| Farciment | Una trama, com a les regions d'una imatge |

Els punts amb nom porten claus braille: lletres a 2,5 mm i rombes a 2,0 i 1,6 mm. La pàgina de text diu a què correspon cadascuna.

Si un altre element fa servir els punts del que vols eliminar o moure, el programa no ho permet i diu per què. Si hi ha dos triangles amb les mesures donades, pregunta quin.

### Exemple: triangle rectangle amb la seva altura
1. A Elements prem Afegir i tria triangle, «dos costats i l'angle que formen». Escriu b = 4, A = 90 i c = 4. Els vèrtexs es diuen A, B i C.
2. A «Vèrtexs amb marca d'angle recte» escriu `A`. A la marca de costats iguals d'1 traç escriu `AB, CA`. Accepta.
3. Afegeix un segment definit per «altura, perpendicular des d'un punt»: des d'`A`, amb la base de `B` a `C`.
4. Prem Següent, revisa les propietats i prem Acaba.

La figura s'obre a la seva pròpia finestra, amb l'editor de punts. Es desa, s'exporta i s'imprimeix com una gràfica. D'una figura desada se'n poden canviar els punts, però no els elements.

## Gràfics estadístics
«Gràfic estadístic nou» (Ctrl+Alt+M, al menú Matemàtiques) obre un assistent de tres passos.

1. **Dades**: escriu-les o enganxa-les, una per línia, o prem «Importar CSV o XLSX». El programa diu quantes dades i sèries ha llegit. Si hi ha un error, en diu la línia i la columna.
2. **Gràfic**: el tipus, les seves opcions, si la pàgina de text porta la taula de dades i la taula braille.
3. **Resum**: les mesures i els avisos, en un arbre que es pot copiar. Si el gràfic no es pot dibuixar, diu per què i no deixa acabar.

### Com s'escriuen les dades
Cada línia és una categoria i d'un a tres valors, separats per punt i coma o tabulador:
```
Curs;Nois;Noies
Primer;12;14
Segon;10,5;9
Tercer;8;13
```
- També val una llista de nombres, per a un histograma, o una llista de paraules, que es compten.
- Els decimals porten coma. Un nombre com `1.234` és dubtós: el programa demana escriure'l d'una altra manera.
- «Primera línia» diu si és de títols o una dada. Normalment es decideix sola; en una llista de paraules amb títol, tria «és de títols».
- D'un llibre d'Excel es tria el full. Els `.xls` antics s'han de desar abans com a `.xlsx`.

### Tipus de gràfic
| Tipus | Per a què serveix | Límits |
|---|---|---|
| Barres verticals o horitzontals | Comparar categories, amb fins a 3 sèries | En A4 vertical a 2,5 mm hi caben 12 verticals o 19 horitzontals |
| Histograma | Repartir nombres en intervals | Només la primera sèrie |
| Sectors | Parts d'un total | Fins a 6 sectors, sense negatius; només la primera sèrie |
| Línies | Evolució | L'eix vertical pot no començar a 0 |
| Dispersió | Relació entre dues variables; la primera columna és x | Només la primera sèrie |

- **Sectors petits**: «Reunir els sectors petits a Altres» ajunta els menors del 5 % i els que passen de 6.
- **Diverses sèries de barres**: cadascuna porta la seva trama, però a les barres estretes no hi cap. Aleshores es reconeix pel seu lloc al grup, i el programa avisa.
- **Claus**: cada categoria porta la seva i la pàgina de text diu quina és. L'histograma no porta claus: el text numera els intervals.

El gràfic s'obre a la seva pròpia finestra, amb l'editor de punts. D'un de desat se'n poden canviar els punts, però no les dades.

## Obrir fitxers de GeoGebra
Els fitxers `.ggb` s'obren també amb Ctrl+O. Primer un quadre diu què no s'ha pogut importar, si hi ha res. Després s'obre un assistent amb la resta:
- **Sense funcions**, el de figures. Els elements es poden editar.
- **Amb funcions**, el de gràfiques, amb 3 funcions com a màxim. Els punts, les rectes i les figures van als mateixos eixos. Al pas Geometria es poden eliminar, però no canviar.

L'escala proposada és «la finestra de GeoGebra», la part del pla que es veia en desar; es pot canviar. D'un lliscador se'n fa servir el valor actual.

Només s'importa el que és visible d'una vista gràfica, la que té més objectes. No s'importen els objectes 3D, els llocs geomètrics, els botons, les caselles ni els angles de més de 180 graus. Tampoc les funcions que són el resultat d'una ordre, les trigonomètriques inverses ni `log(x)` sense base: escriu `ln(x)` o `log(10, x)` a GeoGebra. Compara sempre el resultat amb l'original.

## Revisar la llegibilitat
El tauler «Revisió de la llegibilitat», a sota de la vista, busca el que es pot confondre al tacte. Es calcula de nou després de cada canvi. Dona una puntuació de 0 a 100 i una llista de troballes: errors, avisos i suggeriments, amb el seu lloc i una proposta.

1. **Recorre les troballes** amb F2 i Maj+F2. La vista les assenyala.
2. **Aplica la proposta** amb Retorn o amb «Aplicar la proposta». Segons el cas, esborra alguna cosa, amplia, simplifica, canvia les trames o obre el tauler o el diàleg on es resol.
3. **Desfés-la** amb Ctrl+Z si no et convenç.

En imprimir i en exportar es llegeix la puntuació. «Revisar la llegibilitat» tanca el diàleg sense imprimir ni exportar i torna a les troballes.

A les finestres de gràfiques, figures i gràfics estadístics només s'apliquen els esborraments i el repartiment en diversos fulls. La resta es decideix a l'assistent, en crear el dibuix.

### Perfil de lector
El perfil diu quant s'exigeix. És el mateix a totes les finestres i es recorda.

| Què es mira | Principiant | Intermedi | Expert |
|---|---|---|---|
| Punts buits entre dues línies, com a mínim | 3 | 2 | 2 |
| Angle entre dues línies, com a mínim | 30 graus | 20 graus | 15 graus |
| Mida d'un element, com a mínim | 8 mm | 6 mm | 5 mm |
| Trames diferents, com a màxim | 3 | 4 | 5 |
| Claus, com a màxim | 8 | 15 | 26 |
| Elements, com a màxim | 15 | 30 | 50 |

També s'assenyalen els fragments d'1 o 2 punts, les zones saturades de punts i els punts a la vora de la pàgina. Els valors encara no s'han ajustat amb lectors: una puntuació alta no substitueix la prova al tacte.

## Repartir un dibuix en diversos fulls
Si un dibuix té massa detall per a un full, Ctrl+H (al menú Visualització) l'amplia i el reparteix en diversos. Serveix amb imatges soltes, SVG, gràfiques, figures i gràfics estadístics, però no amb les imatges d'un document ni als lots.

1. **Tria com repartir**: per nombre de fulls, fins a 3 files i 3 columnes, o per escala, del 100 al 300 % de la mida en un full.
2. **Tria la superposició**, de 0 a 15 mm: la franja que es repeteix en dos fulls veïns per enganxar-los.
3. **Tria els afegits**: les marques d'unió, el número de cada full i el full guia, que porta el dibuix complet reduït.
4. **Llegeix el resum i accepta.** Repartir esborra els punts editats a mà, i el programa demana confirmació: fes-ho abans d'editar.

A la vista, Ctrl+AvPàg i Ctrl+RePàg passen d'un full a l'altre. Els talls esquiven les claus, els símbols i els rètols; si no és possible, el programa avisa. Per tornar a un sol full, tria 1 fila i 1 columna.

En imprimir o exportar surten, en aquest ordre, la llegenda o el text, les instruccions de muntatge, la guia i els fulls, d'esquerra a dreta i de dalt a baix.

![Diàleg Repartir en diversos fulls. La llista Repartir segons (el nombre de fulls), els camps Files de fulls (2), Columnes de fulls (2), Escala, desactivat, i Superposició per enganxar (10 mm), i les caselles Marques d'unió, Número a cada full i Full guia amb el dibuix complet, totes tres marcades. A sota, el resum: 4 fulls en 2 files i 2 columnes, més guia i instruccions, i la mida que pot tenir el dibuix. A baix, els botons per acceptar i cancel·lar.](manual/capturas/ca/hojas.png)

### Muntar els fulls
1. Ordena'ls. La cantonada en forma de L marca la part superior esquerra de cada full i porta a dins el seu número.
2. Retalla el marge esquerre dels fulls que en tenen un altre a l'esquerra, i el superior dels que en tenen un altre a dalt.
3. Enganxa cada vora retallada damunt del full veí, de manera que coincideixin les marques d'unió: traços curts, perpendiculars a la vora que comparteixen.

El muntatge encara no s'ha comprovat en paper: prova abans amb 2 fulls.

## Veure el dibuix en una línia braille
Ctrl+L obre una finestra amb el dibuix en braille de 8 punts, per llegir-lo a la línia braille sense imprimir. Funciona amb imatges, gràfiques i la imatge d'un document oberta a l'editor. Cada cel·la mostra 2 columnes i 4 files de punts.

1. Escriu a «Cel·les de la línia braille» (Alt+C) quantes en té la teva, de 8 a 100. Es recorda.
2. Recorre el dibuix de dalt a baix amb les fletxes o amb les tecles de la línia braille.
3. Si el dibuix és més ample que la línia, es reparteix en blocs: Ctrl+Dreta i Ctrl+Esquerra passen de l'un a l'altre. Ctrl+Amunt i Ctrl+Avall avancen 10 línies de cop.

El cursor és el mateix que el de la vista: si el mous en una finestra, es mou a l'altra. La barra d'estat en diu la fila i la columna. En aquesta finestra no es canvien els punts.

Si la línia no mostra els punts, tria a NVDA una taula de sortida que admeti els patrons braille Unicode.

## Pantalles tàctils
Ctrl+Maj+T (menú Visualització, «Pantalla tàctil») obre una finestra amb el dibuix a la resolució d'una pantalla tàctil de diverses línies. Funciona amb imatges, gràfiques, figures i gràfics estadístics. A «Model» es tria l'aparell.

### Què es pot fer amb cada aparell
| | Dot Pad 320 | Monarch |
|---|---|---|
| Pins | 60 columnes per 40 files | 96 columnes per 40 files |
| Enviar el dibuix directament | Sí, per USB o Bluetooth | No |
| Exportar una imatge PNG | Sí, per obrir-la amb Dot Canvas Web | Sí |
| Exportar un llibre eBraille, amb els textos | No | Sí |

Cap dels dos no s'ha provat encara amb ImaBraille, i els fabricants no han confirmat la distància entre pins ni com mostren els fitxers. El quadre «Avisos» ho recorda: comprova el resultat al tacte.

### Connectar un Dot Pad
1. Encén l'aparell. Connecta el cable a l'USB-C esquerre o activa el Bluetooth de l'ordinador.
2. Si l'està fent servir NVDA o un altre programa, desconnecta'l allà: només el pot fer servir un programa alhora.
3. Prem «Cerca aparells» i espera uns 9 segons.
4. Tria el teu a «Aparells trobats» i prem «Connecta».

Des d'aquell moment, l'aparell mostra el mateix que la finestra i s'actualitza amb cada canvi. Les seves tecles d'avanç mouen la vista a esquerra i dreta; F1 la puja, F2 la baixa, F3 allunya i F4 apropa. Les 20 cel·les de text no es fan servir.

### Ampliar i recórrer
Ctrl+Més i Ctrl+Menys apropen i allunyen, fins a 16 vegades. Alt+fletxes mouen la vista. Cada canvi diu quina part es veu. En ampliar, una gràfica de funcions es calcula de nou, amb més detall i amb altres marques als eixos; no porta els punts editats a mà.

En el mode d'exploració d'una gràfica (F8), una marca de 2 per 2 pins assenyala el punt actual i la vista la segueix.

### Exportar
Ctrl+Maj+X desa la part que es veu:
- **Imatge PNG**: un píxel per pin o 10 píxels per pin. Si l'aparell canvia la mida de la primera, prova la segona.
- **Llibre eBraille** (`.ebrl`, només Monarch): porta també els textos en braille. Demana títol, autor i productor de l'edició.

## Taules braille
| Taula | Per a què serveix |
|---|---|
| Espanyol | Grau 1, lletra a lletra. És la predeterminada i la més fiable en els dos sentits |
| Espanyol contret | Estenografia. De braille a text és poc fiable: revisa el resultat, sobretot els nombres |
| Català | Textos en català. Alguns signes que no són catalans, com «á», «ñ», «º» o «#», surten com a codis: escriu «3r» i no «3.º». De braille a text, revisa el punt, l'interrogant final i la «l·l» |
| Basc | Textos en basc. Avui fa servir el mateix braille que l'espanyol de grau 1 |
| Gallec | Textos en gallec. Avui fa servir el mateix braille que l'espanyol de grau 1 |

Les traduccions les fa liblouis. Revisa sempre un text abans de lliurar-lo.

**Nota sobre el basc i el gallec**: liblouis encara no té una taula pròpia d'aquests idiomes; les seves remeten a l'espanyola de grau 1. Si un transcriptor troba un signe diferent, es pot crear una taula pròpia sense canviar el programa: un fitxer `imabraille-eu.ctb` o `imabraille-gl.ctb` a `vendor\liblouis\tables` (a l'executable, `_internal\vendor\liblouis\tables`). Ha de començar amb `include es-g1.ctb` i afegir només els signes verificats. El programa la fa servir tan bon punt existeix, sense reiniciar.

## Formats d'exportació
| Format | Per a què serveix |
|---|---|
| `.ibe` | Treball per a la impressora Index, amb les imatges amb tot el detall |
| `.brf` | Braille ASCII, per a altres programes, línies braille i impressores |
| `.bra` | Braille espanyol. La codificació no s'ha comprovat amb un fitxer real: prova-ho abans de fer-lo servir |
| `.txt` | Braille Unicode (⠁⠃⠉). Només al tractament de textos |
| `.pdf` | Còpia en tinta, per a qui hi veu. Es fa amb Ctrl+Maj+E o en un lot |
| `.pdf` per a paper microcapsulat | Dibuix en línies negres per al paper que s'infla amb la calor: mira «Paper microcapsulat» |

En `.brf` i `.bra` les imatges es dibuixen amb cel·les de text i perden detall. Per imprimir una imatge a la Index, fes servir `.ibe` o Ctrl+P. Un `.txt` en braille Unicode no es pot tornar a obrir com a braille.

## Còpia en tinta
Ctrl+Maj+E desa un PDF amb els mateixos punts que el braille i, sota cada línia, el seu text. Serveix perquè una persona que hi veu segueixi o revisi el full. Funciona amb imatges, documents, textos, gràfiques, figures i gràfics estadístics.

| Opció | Què fa |
|---|---|
| Ajustat a A4 | Redueix el full si no cap en A4. És l'opció inicial |
| Mida real | La còpia mesura el mateix que el full braille, per superposar-los |
| Imatge original atenuada | Posa la imatge de partida, en clar, sota els punts |
| Mirall | Reflecteix els punts, per revisar el full pel revers. Els textos es continuen llegint |

Les línies de braille canviades a mà i els fitxers `.brf` o `.bra` sense passar a text surten sense el seu text en tinta, i el programa avisa.

### Superposar la còpia i el full braille
1. Imprimeix la pàgina de calibratge: mira «Calibratge».
2. Mesura-hi la distància de la vora esquerra i de la vora superior al primer punt, i escriu-les al diàleg. Es recorden.
3. Tria «Mida real» i imprimeix el PDF al 100 %, sense ajustar a la pàgina.

Sense aquestes mesures la còpia pot quedar desplaçada. La superposició encara no s'ha comprovat en paper.

## Paper microcapsulat
El paper microcapsulat s'infla amb la calor on hi ha tinta negra. «Exportar per a paper microcapsulat», al menú Fitxer, desa un PDF amb el dibuix en línies negres contínues, no en punts, i els textos en braille. Serveix amb imatges, documents, gràfiques, figures, gràfics estadístics i dibuixos en diversos fulls. També és un format dels lots.

| Opció | Què fa |
|---|---|
| Paper del PDF | A4 o A3. El dibuix va a mida real: si no hi cap, el programa demana un paper més gran |
| Gruix de les línies | De 0,5 a 2 mm. Es proposa 1 mm |
| Text dels rètols de la imatge | En braille dins del gràfic, o en una llegenda a part amb claus. El rètol que no cap a dins porta la seva clau i va a la llegenda |
| Text en tinta en gris molt clar | Afegeix els textos per a qui hi veu. Es poden inflar una mica |

![Diàleg Exportar per a paper microcapsulat. La llista Paper del PDF (A4), el camp Gruix de les línies (1), la llista Text dels rètols de la imatge (En braille, dins del gràfic) i la casella Text en tinta en gris molt clar, sense marcar. A sota, el recordatori d'imprimir al 100 % amb tòner o tinta amb carboni. A baix, els botons per acceptar i cancel·lar.](manual/capturas/ca/microcapsulado.png)

1. Imprimeix el PDF al 100 %, sense ajustar-lo a la pàgina.
2. Fes servir tòner o tinta amb carboni: les impressores làser solen servir i moltes d'injecció, no.
3. Passa el full pel forn, segons les instruccions del seu fabricant.

Els gruixos i les trames encara no s'han comprovat en paper. L'ordre `prueba-microcapsulado` crea un full per comparar-los.

## Doble cara i numeració de pàgines
Les dues caselles són al diàleg d'imprimir, i també en exportar un `.ibe` que tingui text. El resum diu quants fulls sortiran.

- **Doble cara (només text)**: les gràfiques i imatges van sempre a l'anvers d'un full, amb el revers en blanc.
- **Numerar pàgines**: el número va a la primera línia de cada pàgina de text. Les gràfiques compten, però no porten número.

L'elecció es recorda. Els formats `.brf` i `.bra`, la còpia en tinta i la línia d'ordres no porten ni doble cara ni números. En imprimir un lot, cada fitxer comença en un full nou i a la pàgina 1.

Abans de fer servir la doble cara en un treball llarg, prova amb poques pàgines: encara no s'ha comprovat en paper.

## Menú Aula: alumnat i grups
«Alumnat» (Ctrl+Alt+A) desa els grups i els seus alumnes en aquest ordinador, per preparar el material de cadascun sense triar cada vegada la seva taula braille. És opcional: sense alumnat, la resta del programa funciona igual.

1. Prem «Afegeix un grup» i escriu el nom i, si vols, el curs i l'assignatura.
2. Prem «Afegeix un alumne» i escriu el nom o un àlies. Tria el grup, la taula braille i el perfil de lector: vegeu «Perfil de lector».
3. Les notes són opcionals i breus. No hi escriguis dades de salut ni de contacte.

Els grups no s'esborren: «Arxiva el grup» els treu de les llistes i «Recupera el grup» els torna. En un mateix grup no hi pot haver dos noms iguals: afegeix una inicial o fes servir un àlies.

Quan hi ha alumnat, els diàlegs d'imprimir i d'exportar tenen la llista «Per a:».
- **Un alumne**: el text es tradueix amb la seva taula i la llegibilitat es mesura amb el seu perfil. Si canvia el nombre de pàgines, el programa ho diu. El braille obert d'un fitxer o canviat a mà no es toca.
- **Un grup**: no canvia res a les pàgines; només queda anotat al registre.

![Diàleg Alumnat. L'arbre de grups i alumnes té el grup 3r B, 3r ESO, Matemàtiques, amb Alias 1, Alias 2 i Alias 3, cadascun amb el seu braille i el seu perfil. Hi ha els botons Afegeix un grup, Afegeix un alumne, Edita, Arxiva el grup, Esborra l'alumne, Exporta les seves dades i Tanca.](manual/capturas/ca/alumnado.png)

### Dades de l'alumnat: què es desa, on i com s'esborra
Aquesta secció descriu el que fa el programa, perquè el centre ho tingui en compte al seu registre d'activitats de tractament. No és un consell legal: consulta qui porti la protecció de dades al teu centre.

| Què es desa | On |
|---|---|
| Nom o àlies, grup, taula braille, perfil de lector i notes de cada alumne | `aula.sqlite`, a `%APPDATA%\ImaBraille` |
| Registre d'impressions: data, usuari de Windows, destinatari, títol i camí del treball, impressora, fulls, còpies, punts i llegibilitat | El mateix `aula.sqlite` |
| Còpia exacta del que s'ha imprès, que en una fitxa porta el nom de l'alumne | Carpeta `registro`, a `%APPDATA%\ImaBraille` |

- **Tot queda en aquest ordinador**, al compte de Windows de qui el fa servir. El programa no ho envia enlloc ni ho posa a la biblioteca compartida. Els fitxers no van xifrats: els protegeixen la contrasenya i els permisos de Windows.
- **Pots fer servir àlies** en lloc de noms. És el més prudent si altres persones fan servir el mateix compte.
- **Veure les dades d'un alumne**: «Exporta les seves dades» les desa en un fitxer `.json`, que es llegeix amb el Bloc de notes.
- **Esborrar un alumne**: «Esborra l'alumne» treu les seves dades, les seves anotacions del registre i les seves còpies exactes. Abans diu quantes són. No es pot desfer.
- **Esborrar el que és antic**: el registre es buida sol en començar cada curs: vegeu «Registre d'impressions».

El programa no pot esborrar el que hagis desat fora d'aquesta carpeta: les fitxes exportades, que porten el nom al fitxer, les dades exportades, les llistes del registre amb noms, les còpies de seguretat i els fulls impresos. `registro.txt`, el fitxer d'errors, pot contenir noms de fitxers: també es pot esborrar.

## Fitxes d'exercicis
«Nova fitxa» (Ctrl+Alt+F, al menú Aula) obre un editor per fer un full d'exercicis, imprimir-lo per a un alumne o un grup i treure'n el solucionari. «Obrir fitxa» n'obre una de desada.

1. **Escriu la capçalera**: títol, assignatura, curs i data. Tria el paper i la taula braille que es farà servir si la fitxa no és per a un alumne.
2. **Afegeix exercicis** amb «Afegeix». Cadascun té el seu enunciat i, si vols, un material o una pauta, línies en blanc per a la resposta i una solució escrita, que només surt al solucionari.
3. **Ordena'ls** amb Alt+fletxa amunt i Alt+fletxa avall. Retorn edita l'exercici triat i Supr l'elimina.
4. **Revisa la fitxa** amb F5: la previsualització mostra les pàgines de cada versió. Ctrl+AvPàg i Ctrl+RePàg passen de l'una a l'altra.
5. **Desa-la** amb Ctrl+S, en un fitxer `.imaficha`. Porta a dins una còpia dels projectes que fa servir i mai el nom d'un alumne.
6. **Genera les còpies** amb Ctrl+P: vegeu «Generar les fitxes d'un grup».

El material pot ser un projecte desat, un de la biblioteca, o una gràfica, una figura o un gràfic estadístic que es crea en aquell moment. Cada gràfic va a la seva pàgina, després del seu enunciat, amb el número de l'exercici en una cantonada. En paper microcapsulat, l'enunciat i el gràfic comparteixen pàgina si hi caben.

La pàgina de l'enunciat diu només el necessari per llegir el dibuix: l'escala, les línies i les claus. L'estudi d'una funció i les mesures d'una figura van al solucionari, per no donar la resposta.

![Editor de fitxes. A dalt, la capçalera: títol Funcions quadràtiques, assignatura Matemàtiques, curs 3r ESO, data, taula braille i paper. A sota, la llista amb dos exercicis: el primer, amb eixos buits i 2 línies de resposta; el segon, amb 3 línies de resposta. Després, els botons Afegeix, Edita, Eliminar, Puja, Baixa, Previsualització i Genera.](manual/capturas/ca/ficha.png)

### Pautes i parts ocultes
A «Es treballa amb» es tria una pauta en blanc en lloc d'un material:

| Pauta | Què porta |
|---|---|
| Eixos buits | Els eixos amb les seves marques, amb l'interval que s'escrigui, per dibuixar-hi a sobre |
| Quadrícula de punts | Un punt cada 4 punts de la malla (8 mm a 2,0 mm), amb eixos o sense |
| Punts per unir | Els punts que s'escriguin, un per línia (`2; 3`). A 2,5 mm porten el número al costat; a altres distàncies, l'enunciat en dona la llista en ordre. Les línies que els uneixen només surten al solucionari |

Per donar un dibuix incomplet, oculta'n una part a l'alumne. En una gràfica, al pas «Funcions», fes servir «Oculta o mostra a l'alumne». En una figura, marca «Ocult a la versió de l'alumne de les fitxes» en afegir o editar l'element. El que és ocult no es dibuixa a la fitxa de l'alumne i sí al solucionari, amb un altre estil de línia si en queda cap de lliure. Fora de les fitxes es dibuixa com tota la resta.

### Variants: dades diferents per a cada alumne
Els exercicis amb una gràfica o una figura poden portar dades que canvien d'un alumne a un altre.

1. Amb el material ja triat, prem «Variants».
2. Afegeix una dada: el nom, per exemple `a`, i des de quin valor, fins a quin i amb quin pas; o una llista de valors separats per punt i coma. Marca «Que no pugui ser 0» si cal.
3. Canvia els camps del projecte on va aquesta dada: escriu `{a}` en lloc del nombre. També pots escriure `{a}` a l'enunciat i a la solució.
4. Si és una gràfica, pots demanar que el discriminant sigui més gran que 0 o que les arrels siguin enteres.
5. Prem «Prova» per veure'n un exemple.

Els mateixos alumnes reben sempre les mateixes dades de la mateixa fitxa, així que la pots tornar a imprimir. Si canvies l'ordre dels exercicis, canvien les dades. Dos alumnes poden coincidir per atzar. Cada solucionari porta les dades del seu alumne i l'estudi o les mesures ja calculats. No es poden fer servir variants si el projecte té punts editats a mà.

### Generar les fitxes d'un grup
1. A l'editor, prem Ctrl+P i tria a «Per a:» un alumne, un grup o cap.
2. Tria la versió: la de l'alumne, el solucionari o totes dues. Amb totes dues surten abans totes les fitxes i després tots els solucionaris.
3. Prem «Prepara i compta els fulls». El programa fa una còpia per a cada alumne, amb el seu nom, la seva taula i el seu perfil, i diu quants fulls són. Si una còpia falla, ho diu i segueix amb les altres.
4. Prem «Imprimeix-ho tot», o tria format i carpeta i prem «Exporta a la carpeta»: es desa un fitxer per còpia, amb el nom de l'alumne.

Per a una còpia en tinta, tria el format `.pdf`. Les fitxes encara no s'han comprovat en paper: imprimeix-ne una abans de fer les de tot un grup.

## Biblioteca del centre
La biblioteca és una carpeta amb treballs que comparteixen diversos docents. Pot ser en aquest ordinador o a la xarxa del centre. No cal cap servidor ni cap altre programa.

### Preparar la carpeta compartida
1. Demana a qui administri la xarxa una carpeta compartida, per exemple `\\servidor\braille\biblioteca`. Qui hagi de desar treballs necessita permís per llegir, crear, canviar i esborrar; qui només els hagi de consultar, permís de lectura.
2. A cada ordinador, obre «Preferències de la biblioteca», al menú Aula. Escriu el camí de la carpeta o tria-la amb «Examina».
3. Prem «Prova l'accés». El programa diu si la carpeta es pot llegir i escriure, i quantes entrades té.
4. Escriu el teu nom com vols que el vegin els altres docents, i accepta.

- **Fes servir la mateixa carpeta a tots els ordinadors** i no canviïs a mà el que hi ha a dins.
- **Amb permís de només lectura** es pot cercar, obrir i imprimir, però no desar ni esborrar.
- **El camí no pot ser gaire llarg**: si no hi cap, el programa ho diu.
- **Fes còpies de seguretat** de la carpeta, com de qualsevol altra del centre.
- **Si la xarxa es talla** amb la finestra oberta, se segueix cercant a l'última llista llegida, però no es poden obrir els treballs.

### Desar un treball
Ctrl+Alt+G desa a la biblioteca el treball de la finestra on siguis: imatge, document, gràfica, figura, gràfic estadístic o fitxa. El títol, la taula i la llegibilitat ja venen posats. Afegeix-hi descripció, assignatura, curs, tema i etiquetes: serveixen per trobar-lo després.

Desar no canvia mai el que ja hi havia: si el treball va sortir de la biblioteca amb «Duplica i edita», es tria entre una versió nova i un treball a part. La llista mostra només l'última versió.

D'una fitxa es desa la plantilla, sense alumnes. Però **els altres docents llegeixen el que tu escrius**: no posis noms d'alumnes als títols, les descripcions, les etiquetes ni els enunciats. El mateix val per a les imatges i els documents.

### Cercar i fer servir un treball
«Biblioteca» (Ctrl+Alt+B) obre la finestra de cerca. Escriu a «Cerca»: tant és amb accents o sense i n'hi ha prou amb el principi de cada paraula. També pots filtrar per assignatura, curs, tema, etiqueta, idioma i perfil. El programa diu quants resultats hi ha.

| Ordre | Què fa |
|---|---|
| Obre una còpia (Retorn) | Obre una còpia. Canviar-la no canvia la biblioteca |
| Usa en una fitxa | Posa el treball com a material d'un exercici, en una fitxa nova o en una d'oberta |
| Imprimeix | L'imprimeix sense obrir-lo |
| Duplica i edita | Obre una còpia que, en desar-la amb Ctrl+Alt+G, pot ser la versió següent |
| Esborra (Supr) | El treu per a tot el centre, després de confirmar-ho. Si el va desar una altra persona, avisa |

El que s'esborra passa a la carpeta `_papelera` de la biblioteca, amb les seves versions anteriors, i s'elimina al cap de 30 dies. El programa no té cap ordre per recuperar-ho: avisa abans qui administri la carpeta.

La llista es posa al dia cada minut; amb F5, a l'instant.

![Finestra Biblioteca. A dalt, el camp Cerca i les llistes Assignatura, Curs, Tema, Etiqueta, Idioma, Perfil de lector i Ordre. Al mig, els resultats: tres treballs, cadascun amb el títol, l'assignatura, el curs, el perfil, l'autora i la data. A sota, els detalls del triat i la seva miniatura, i els botons per obrir, usar, imprimir, duplicar, esborrar, exportar i importar.](manual/capturas/ca/biblioteca.png)

### Compartir amb altres centres
«Exporta un paquet» desa en un fitxer `.imabiblio` el treball triat o tots els resultats de la cerca. «Importa un paquet» afegeix els d'un altre centre. Els que ja hi eren no es canvien, i el programa diu quins són. El paquet porta també el nom de qui va desar cada treball.

## Registre d'impressions
«Registre d'impressions» (Ctrl+Alt+R, al menú Aula) diu què s'ha imprès, per a qui i quants fulls. S'anota sol cada enviament a la impressora i cada fitxer `.prn` o `.ibe` que es desa, també els dels lots, les fitxes i la línia d'ordres. No s'anoten les pàgines de prova ni la de calibratge.

1. **Filtra** per dates, impressora, alumne, grup o assignatura. El programa llegeix quantes anotacions i fulls hi ha.
2. **Mira els totals** per mes, grup i assignatura a la pestanya «Totals» (Ctrl+Tab). També compten els fitxers desats; el resum diu quants d'aquests fulls no es van imprimir.
3. **Reimprimeix** amb Retorn o amb «Reimprimeix». Surt exactament el mateix, encara que el projecte hagi canviat. Abans d'enviar es llegeix un resum i es pot canviar d'impressora.
4. **Obre el projecte** d'on va sortir amb «Obre el projecte original», si es va desar i segueix al seu lloc.
5. **Exporta la llista** a Excel o a CSV. Es proposa sense noms: els alumnes i els docents surten amb un codi, i s'oculten els camins i els títols amb noms d'alumnes. Revisa el fitxer abans de compartir-lo.

![Finestra Registre d'impressions. A dalt, els filtres Període, Impressora, Des de, Fins a, Alumne, Grup i Assignatura. A la pestanya Impressions, tres anotacions amb la data, l'hora, el títol, el destinatari i els fulls. A sota, els botons Reimprimeix, Obre el projecte original, Exporta la llista i Preferències, i el resum de fulls.](manual/capturas/ca/registro.png)

### Quant de temps es conserva
A «Preferències» del registre es tria:
- **Desar una còpia exacta** del que s'imprimeix. Està marcada. Sense ella no es pot reimprimir des del registre. Treure-la no esborra les còpies que ja hi ha.
- **Esborrar el de cursos anteriors** en començar cada curs, l'1 de setembre. Està marcada. Si la treus, tria quants mesos es conserva.
- **Esborrar ara el que és antic**, sense esperar.

El que és antic s'esborra en obrir el programa, i la barra d'estat ho diu.

## Menú Accessibilitat
«Aparença» canvia com es veu el programa. Els canvis es veuen al moment; Accepta els desa, Cancel·la els desfà i Restableix torna als inicials.

- **Tema**: el del sistema, clar, fosc o dos d'alt contrast.
- **Lletra**: tipus i mida, de 100 % a 300 %.
- **Focus**: gruix, estil i color del marc que envolta el control actiu.
- **Vista de punts**: mida del punt; color dels punts, de la imatge de fons, del cursor i de la selecció; i opacitat de la imatge.
- **Avisos de l'editor**: detallats o breus.

El diàleg avisa si dos colors es distingeixen malament. Si el Windows té activat el contrast alt, es fan servir els seus colors i no els del programa. En canviar entre clar i fosc, els menús i les barres de desplaçament canvien en reiniciar el programa. La mida de lletra dels menús la decideix el Windows.

![Diàleg Aparença. A l'esquerra, les opcions: tema clar, mida de lletra 100 %, tipus de lletra del sistema, gruix del focus 3, estil continu; colors del focus, dels punts, de la imatge de fons, del cursor i de la selecció; opacitat 100 i avisos detallats. A la dreta, una vista prèvia amb un botó amb el focus, una llista i uns punts amb el cursor i la selecció. A baix, Restableix, Accepta i Cancel·la.](manual/capturas/ca/apariencia.png)

## Idiomes
Al menú Accessibilitat, «Idioma» té tres llistes:
- **Idioma de la interfície**: menús, diàlegs i avisos. «El del Windows» segueix l'idioma del Windows si és un dels quatre; si no, castellà. Canvia en reiniciar: el programa pregunta si vols reiniciar ara.
- **Idioma dels textos que s'imprimeixen**: l'estudi d'una gràfica, la descripció d'una figura o d'un gràfic i els altres textos que acompanyen un dibuix. «El de la taula braille» fa servir l'idioma de la taula triada a cada treball. També és l'idioma del reconeixement de text.
- **Taula braille per als treballs nous**: la que es proposa en començar.

Els tres es recorden. Les ordres de la consola continuen en castellà i els seus textos fan servir l'idioma de `--tabla`. Algunes coses continuen sempre en castellà: «Figura n.» dels documents, les llegendes dels dibuixos i les pàgines de prova.

Les traduccions al català, basc i gallec estan pendents de revisió per parlants nadius. Si una cadena no està traduïda, surt en castellà.

![Diàleg Idioma amb tres llistes: Idioma de la interfície (Català), Idioma dels textos que s'imprimeixen (El de la taula braille) i Taula braille per als treballs nous (Espanyol), i els botons Accepta i Cancel·la.](manual/capturas/ca/idioma.png)

## Dreceres
### A tota la finestra
| Tecles | Acció |
|---|---|
| Ctrl+O | Obrir imatge |
| Ctrl+Maj+O | Carregar document |
| Ctrl+Maj+P | Obrir projecte |
| Ctrl+S | Desar projecte |
| Ctrl+Maj+S | Desar projecte com a |
| F5 | Convertir el document |
| Esc | En una imatge d'un document, tornar al document |
| Ctrl+Maj+X | Exportar la imatge o el document (`.ibe`, `.brf` o `.bra`) |
| Ctrl+Maj+E | Exportar la còpia en tinta |
| Ctrl+B | Convertir per lots |
| Ctrl+P | Imprimir |
| Ctrl+T | Tractament de textos |
| Ctrl+M | Gràfica nova |
| Ctrl+Maj+M | Figura nova |
| Ctrl+Alt+M | Gràfic estadístic nou |
| Ctrl+Alt+A | Alumnat |
| Ctrl+Alt+F | Nova fitxa |
| Ctrl+Alt+B | Biblioteca |
| Ctrl+Alt+G | Desar a la biblioteca |
| Ctrl+Alt+R | Registre d'impressions |
| Ctrl+L | Veure en línia braille |
| Ctrl+Maj+T | Portar el dibuix a la pantalla tàctil |
| F2, Maj+F2 | Troballa següent o anterior de la revisió |
| Ctrl+H | Repartir en diversos fulls |
| Ctrl+AvPàg, Ctrl+RePàg | Full següent o anterior |
| Ctrl+Q | Sortir |
| F1 | Obrir el manual |
| Ctrl+Z | Desfer |
| Ctrl+Y | Refer |
| Ctrl+Supr | Esborrar el traç connectat al cursor |
| Ctrl+E | Llegir l'entorn de 3 per 3 punts |
| F8 | Apropar la vista |
| F7 | Allunyar la vista |
| F9 | Ajustar la vista a la finestra |
| Ctrl+Més | Lletra més gran |
| Ctrl+Menys | Lletra més petita |
| Ctrl+0 | Mida de lletra normal |
| Ctrl+1 | Mostrar o amagar la imatge |
| Ctrl+2 | Mostrar o amagar els punts |
| F6 | Tauler següent |
| Maj+F6 | Tauler anterior |

La pàgina de calibratge i l'exportació per a paper microcapsulat són al menú Fitxer. Esborrar punts aïllats i els modes del ratolí són al menú Edició. Els colors, la lletra i l'indicador de focus es canvien a Accessibilitat, Aparença.

### Als taulers de rètols, regions, elements importats i revisió
| Tecles | Acció |
|---|---|
| Retorn a la llista de rètols | Corregir el text |
| Supr a la llista de rètols | Esborrar el rètol |
| Retorn a la llista de regions | Canviar el nom |
| Supr a la llista de regions | Treure la trama |
| Espai a la llista d'elements importats | Mostrar o amagar |
| Retorn a la llista de troballes | Aplicar la proposta |

### A la finestra de la línia braille
| Tecles | Acció |
|---|---|
| Ctrl+Dreta, Ctrl+Esquerra | Bloc següent o anterior |
| Ctrl+Avall, Ctrl+Amunt | Baixar o pujar 10 línies |
| Ctrl+W | Tancar la finestra |

### A la finestra de la pantalla tàctil
| Tecles | Acció |
|---|---|
| Ctrl+Més, Ctrl+Menys | Apropar o allunyar |
| Alt+fletxes | Moure la vista |
| Ctrl+Maj+C | Centrar en el cursor |
| Ctrl+I | Sentir quina part es veu |
| Ctrl+Maj+X | Exportar |
| Ctrl+W | Tancar la finestra |

### Al tractament de textos
| Tecles | Acció |
|---|---|
| Ctrl+O | Obrir un text o braille |
| Ctrl+S | Desar el text en tinta |
| Ctrl+Maj+S | Desar el text com a |
| Ctrl+Maj+X | Exportar el braille |
| Ctrl+Maj+E | Exportar la còpia en tinta |
| Ctrl+P | Imprimir el braille |
| F5 | Convertir |
| Ctrl+Maj+M | Mode matemàtic: el braille de la línia actual |
| Ctrl+G | Anar a una pàgina |
| F6 | Canviar d'àrea |
| Ctrl+W | Tancar la finestra |

### A la finestra d'una gràfica
| Tecles | Acció |
|---|---|
| Ctrl+S | Desar projecte |
| Ctrl+Maj+S | Desar projecte com a |
| Ctrl+Alt+G | Desar a la biblioteca |
| Ctrl+Maj+X | Exportar l'estudi i la gràfica |
| Ctrl+Maj+E | Exportar la còpia en tinta |
| Ctrl+P | Imprimir l'estudi i la gràfica |
| F8 | Entrar al mode exploració o sortir-ne |
| Ctrl+I | Repetir l'avís |
| Ctrl+R | Llegir el resum de l'estudi |
| F9 | Sentir l'escombratge de la funció activa |
| Maj+F9 | Sentir l'escombratge de totes les funcions |
| Esc | Aturar el so |
| Ctrl+L | Veure en línia braille |
| Ctrl+Maj+T | Portar el dibuix a la pantalla tàctil |
| F2, Maj+F2 | Troballa següent o anterior de la revisió |
| Ctrl+H | Repartir en diversos fulls |
| Ctrl+AvPàg, Ctrl+RePàg | Full següent o anterior |
| F6 | Canviar entre el dibuix i la revisió |
| Ctrl+F8, Ctrl+F7, Ctrl+F9 | Apropar, allunyar i ajustar la vista |
| Ctrl+W | Tancar la finestra |

També serveixen les dreceres d'edició i de lletra de la finestra principal.

### A la finestra d'una figura o d'un gràfic estadístic
| Tecles | Acció |
|---|---|
| Ctrl+S | Desar projecte |
| Ctrl+Maj+S | Desar projecte com a |
| Ctrl+Alt+G | Desar a la biblioteca |
| Ctrl+Maj+X | Exportar el text i el dibuix |
| Ctrl+Maj+E | Exportar la còpia en tinta |
| Ctrl+P | Imprimir el text i el dibuix |
| Ctrl+L | Veure en línia braille |
| Ctrl+Maj+T | Portar el dibuix a la pantalla tàctil |
| F2, Maj+F2 | Troballa següent o anterior de la revisió |
| Ctrl+H | Repartir en diversos fulls |
| Ctrl+AvPàg, Ctrl+RePàg | Full següent o anterior |
| F6 | Canviar entre el dibuix i la revisió |
| F8, F7, F9 | Apropar, allunyar i ajustar la vista |
| Ctrl+W | Tancar la finestra |

També serveixen les dreceres d'edició i de lletra de la finestra principal.

### A la finestra d'una fitxa
| Tecles | Acció |
|---|---|
| Ctrl+S | Desar la fitxa |
| Ctrl+Maj+S | Desar la fitxa com a |
| Ctrl+Alt+G | Desar a la biblioteca |
| Retorn a la llista d'exercicis | Editar l'exercici |
| Supr a la llista d'exercicis | Eliminar l'exercici |
| Alt+Amunt, Alt+Avall a la llista d'exercicis | Pujar o baixar l'exercici |
| F5 | Previsualització |
| Ctrl+AvPàg, Ctrl+RePàg a la previsualització | Pàgina següent o anterior |
| Ctrl+P | Generar, imprimir o exportar |
| Ctrl+W | Tancar la finestra |

### A la biblioteca i al registre d'impressions
| Tecles | Acció |
|---|---|
| Retorn a la llista | A la biblioteca, obrir una còpia; al registre, reimprimir |
| Supr a la llista de la biblioteca | Esborrar el treball |
| Ctrl+Tab al registre | Canviar entre les impressions i els totals |
| F5 | Actualitzar la llista |
| Ctrl+W | Tancar la finestra |

### Al mode exploració d'una gràfica
| Tecles | Acció |
|---|---|
| Esquerra, Dreta | Moure x un pas |
| Ctrl+Esquerra, Ctrl+Dreta | Anar al punt notable anterior o següent |
| Amunt, Avall | Canviar de funció |
| Inici, Fi | Anar als extrems de la finestra |
| Esc | Sortir del mode |

### A la vista de punts
| Tecles | Acció |
|---|---|
| Fletxes | Moure el cursor un punt |
| Ctrl+fletxa | Saltar al punt següent en aquesta direcció |
| Inici, Fi | Anar al principi o al final de la fila |
| Maj+fletxa, Maj+Inici, Maj+Fi | Ampliar la selecció |
| Esc | Treure la selecció |
| Espai | Posar o treure el punt |
| Supr | Esborrar la selecció o, si no n'hi ha, el punt |
| Maj+F10 o tecla Menú | Menú contextual |

Amb el ratolí hi ha tres modes: selecció, llapis (un clic posa o treu un punt) i esborrador (s'arrossega).

## Quina distància triar
- **2,0 mm**: l'opció per defecte i la millor per començar.
- **1,6 mm**: més detall i línies més contínues. Fes-la servir en dibuixos petits o amb moltes corbes.
- **2,5 mm**: punts més separats i menys detall. Fes-la servir en figures grans i senzilles, i quan hi hagi rètols o diverses funcions: és l'única amb claus de lletres.

Si hi ha avisos de línies massa juntes, els traços es poden confondre al tacte. Desactiva una de les dues línies, baixa la distància entre punts o fes servir A3.

## Quins filtres triar
| Preajust | Per a què serveix |
|---|---|
| Dibuix de línies | Dibuixos a traç; és el predeterminat |
| Diagrama | Esquemes nets fets amb ordinador |
| Mapa | Figures amb farciment o fons desigual: segueix els contorns |
| Fotografia | Fotos; gairebé sempre cal treure línies després |

Parteix d'un preajust i canvia una sola cosa cada vegada:
- **Surten taques o ratlletes**: puja la longitud mínima o el suavitzat.
- **Falten línies curtes**: baixa la longitud mínima.
- **Falten línies clares**: baixa el contrast mínim o prova el llindar adaptatiu.
- **Surt soroll del fons**: puja el contrast mínim.
- **Cada traç surt doble**: fes servir el mode «traços», no «vores».
- **Les figures plenes surten com una ratlla**: fes servir el mode «vores».
- **No surt res o surt al revés**: canvia «Invertir els colors».
- **Les corbes surten amb cantonades**: baixa la tolerància de simplificació.
- **Només interessa la silueta**: a Situació, tria només els contorns exteriors.

## Models d'impressora
El diàleg d'imprimir té «Model d'impressora». Cada cua del Windows recorda el seu model.

| Model | Estat | Paper |
|---|---|---|
| Everest-D V5 | Provat | Fulls solts |
| Basic-D V5 | Experimental | Paper continu |
| FanFold-D V5 | Experimental | Paper continu |
| BrailleBox V5 | Experimental | Només A4 horitzontal |

«Experimental» vol dir que les dades surten de la documentació d'Index, però ningú no ho ha provat en paper amb aquest programa: imprimeix abans la pàgina de calibratge. En canviar de model, el diàleg comprova que el paper li serveix i avisa si no.

«Enquadernació del text» tria com surten les pàgines de text a doble cara:
- **Fulls solts**: tots els models.
- **Plegat en Z**: Basic-D i FanFold-D.
- **Quadernet**: Everest-D i BrailleBox. Se suposa que la impressora ordena les pàgines per doblegar els fulls per la meitat; cada full mesura l'amplada de la pàgina pel doble de la seva llargada.

Les gràfiques i els dibuixos van sempre en fulls solts. El plegat en Z i el quadernet no s'han provat en cap model. El `.ibe` exportat i l'ordre `imprimir` fan servir fulls solts.

![Diàleg d'imprimir. A dalt, el resum: llegibilitat 70, amb 2 errors, impressora Everest-D V5, paper A4 vertical i 2 pàgines en 2 fulls. A sota, el botó Revisar la llegibilitat, la llista Per a (cap), les caselles Doble cara i Numerar pàgines, les llistes Model d'impressora (Everest-D V5), Enquadernació del text (Fulls solts) i Envia per (fitxer .prn), els camps que no s'usen, desactivats, i els botons per enviar i cancel·lar.](manual/capturas/ca/imprimir.png)

## Calibratge
Fes-lo la primera vegada i cada vegada que canviïs de paper.

1. Tria el paper i la distància, i posa aquest mateix paper a la impressora.
2. Obre el menú Fitxer, «Imprimir pàgina de calibratge», i envia-la.
3. Comprova el full: un marc a la vora, dos regles amb una marca cada 10 punts i una lletra F.

| Què cal comprovar | Resultat correcte |
|---|---|
| Marc | Es toquen els quatre costats sencers |
| Lletra F | Es llegeix dreta, ni girada ni en mirall |
| Entre dues marques seguides | 16 mm a 1,6; 20 mm a 2,0; 25 mm a 2,5 |

Mesura també la distància de la vora esquerra i de la superior al primer punt: serveixen per superposar la còpia en tinta. Es desen per model d'impressora.

- **Falta un costat del marc**: comprova la mida i l'orientació del paper a la impressora. Si són correctes, puja el marge.
- **Les mesures no coincideixen**: anota la distància triada i el que has mesurat. El programa no les corregeix sol; cal revisar el protocol.
- **El dibuix està descentrat**: ajusta la posició del paper o els marges a la impressora.

## Problemes en imprimir
- **La impressora no apareix a la llista**: instal·la el seu controlador d'Index al Windows i torna a obrir el diàleg.
- **El Windows accepta el treball, però no surt res**: comprova que la impressora està encesa, en línia i amb paper, i que la cua no està en pausa.
- **Surten lletres o símbols en lloc del dibuix**: el treball ha arribat a una altra impressora o s'ha processat com a text. Tria la cua de la Index.
- **Per xarxa no respon o rebutja la connexió**: comprova l'adreça i el port a la impressora. El programa proposa el 9100.
- **El dibuix surt tallat**: el paper de la impressora no és el triat al programa. El programa no el pot canviar des del treball.
- **Els punts són febles**: puja els impactes per punt a 2 o 3. Triga més i pot perforar el paper prim.

## Si alguna cosa falla
El programa explica què ha passat i què pots fer. Els detalls tècnics queden a `%APPDATA%\ImaBraille\registro.txt`; pot contenir noms de fitxers i carpetes. No és el registre d'impressions. Les opcions són a `configuracion.json`, a la mateixa carpeta: si l'esborres amb el programa tancat, tornen les inicials.

## Des de la línia d'ordres
A la carpeta del programa (les ordres i les seves opcions són en castellà):
```powershell
.\imabraille-consola.exe convertir dibujo.png --preajuste dibujo --papel A4 --distancia 2.0 --salida dibujo.prn
.\imabraille-consola.exe convertir mapa.svg --papel A3 --distancia 2.5 --salida mapa.prn
.\imabraille-consola.exe convertir apunts.docx --tabla catalan --papel A4 --salida apunts.ibe
.\imabraille-consola.exe lote "C:\Apunts" --formato ibe --salida "C:\Apunts\braille"
.\imabraille-consola.exe lote "C:\Apunts" --formato pdf --salida "C:\Apunts\tinta"
.\imabraille-consola.exe lote "C:\Apunts" --formato micro --salida "C:\Apunts\micro"
.\imabraille-consola.exe grafica "x^3-3x" --rango -3 3 -5 5 --salida cubica.ibe --tinta cubica.png
.\imabraille-consola.exe grafica "x^2-4" --salida parabola.ibe --pantalla pines.png
.\imabraille-consola.exe grafica "x^2 si x<0" "x+1 si x>=0" --salida trossos.ibe
.\imabraille-consola.exe calibrar --papel A4 --distancia 2.0 --salida calibratge.prn
.\imabraille-consola.exe prueba-mixta --salida mixta.ibe
.\imabraille-consola.exe prueba-claves --salida claus.ibe
.\imabraille-consola.exe prueba-doble-cara --salida doble.ibe
.\imabraille-consola.exe prueba-cmu --salida cmu.ibe
.\imabraille-consola.exe prueba-hojas --salida fulls.ibe
.\imabraille-consola.exe prueba-microcapsulado --salida micro.pdf
.\imabraille-consola.exe impresoras
.\imabraille-consola.exe imprimir dibujo.prn --cola "Nom de la impressora"
```
A `grafica`, cada tram va entre cometes amb la seva condició: `x<0`, `x>=2` o `0<=x<2`. Sense `--rango`, la finestra es tria sola.

A `grafica`, `--pantalla` desa a més un PNG amb un píxel per pin per a la pantalla tàctil. `--aparato` tria el model: `dot_pad_320` (si no s'indica) o `monarch`.

A `lote`, `--subcarpetas` inclou les subcarpetes. Els `.ggb` només es converteixen amb `lote`, no amb `convertir`. Ctrl+C el cancel·la. El codi de sortida és 0 si tot ha anat bé, 1 si ha fallat algun fitxer i 2 si s'ha cancel·lat o no ha pogut començar.

L'extensió de `--salida` tria el format d'un document o d'una gràfica: `.ibe`, `.brf` o `.bra`. Les taules són `espanol`, `contraido`, `catalan`, `euskera` i `gallego`. `imprimir` demana confirmació abans d'enviar. L'ajuda de cada ordre es demana amb `--help`.

## Llicències
ImaBraille tradueix amb liblouis 3.40.0, biblioteca lliure amb llicència LGPL 2.1 o posterior. El so fa servir sounddevice i PortAudio, i el reconeixement de text fa servir pywinrt, tots tres amb llicència MIT. Els fulls de càlcul es llegeixen amb openpyxl i els dibuixos SVG, amb svgelements, tots dos amb llicència MIT. La còpia en tinta i el PDF per a paper microcapsulat fan servir reportlab, amb llicència BSD. Les fórmules fan servir MathCAT i latex2mathml, tots dos amb llicència MIT. Els avisos i les llicències són a la carpeta `licencias`.

## Glossari
Els termes que fa servir el programa en els quatre idiomes. Les columnes de basc i gallec són propostes pendents de revisió.

| Castellà | Català | Basc | Gallec |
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

# ImaBraille-ren eskuliburua

> **Itzulpena berrikusteke dago.** Eskuliburu hau gaztelaniazko bertsioaren (`MANUAL.md`) itzulpena da, eta oraindik ez du jatorrizko hiztunik berrikusi. Zerbait argi ez badago edo programarekin bat ez badator, gaztelaniazko bertsioak agintzen du. Terminoak amaierako glosarioari jarraitzen diote.

ImaBraille-k irudi baten lerroak braille puntu bihurtzen ditu eta Index Everest-D V5 batean inprimatzen ditu (eta, modu esperimentalean, beste Index V5 eredu batzuetan). Testuak eta dokumentu osoak ere braillera pasatzen ditu, funtzio matematikoak aztertzen ditu eta grafiko, figura geometriko eta grafiko estatistiko ukimenezkoak marrazten ditu. Dena egin daiteke teklatuarekin. Interfazea gaztelaniaz, katalanez, euskaraz eta galizieraz dago; F1 teklak eskuliburu hau interfazearen hizkuntzan irekitzen du.

## Programa ireki
Ireki `ImaBraille.exe`. Bere karpetan egon behar du, `_internal` karpetaren ondoan: ez mugitu fitxategia bakarrik.

Irudi batekin, leihoak sei panel ditu: aukerak, lerroak, etiketak, eskualdeak, ikuspegia eta irakurgarritasunaren berrikuspena. Batetik bestera pasatzeko, F6 eta Maius+F6. Egoera-barrak ohar bakoitza erakusten du.

![Leiho nagusia irudi bat irekita duela. Ezkerrean, aukeren panela: A4 paper bertikala, 10 mm-ko marjina, 2 mm-ko distantzia, Lerro-marrazkia aurrezarpena eta detekzio-aukerak. Erdian, lerroen panela 4 lerro aktibatuta dituela eta, azpian, etiketena, a etiketarekin: CASA. Eskuinean, eskualdeen panela 3 eskualderekin eta puntuen ikuspegia etxe baten marrazkiarekin; ikuspegiaren azpian, berrikuspen-panelak dio: Irakurgarritasuna 70, 2 errore. Egoera-barrak dio: Detekzioa amaituta.](manual/capturas/eu/principal.png)

## Erabilera urratsez urrats
1. **Ireki irudi bat** Ctrl+O teklekin (PNG, JPG, BMP, TIFF edo WebP). `.svg` marrazkiak eta GeoGebraren `.ggb` fitxategiak ere irekitzen ditu: ikusi haien atalak. Hobeto dabiltza atzealde argiaren gaineko lerro ilunetako marrazkiak.
2. **Aukeratu papera** aukeren panelean: tamaina, orientazioa, marjina eta puntuen arteko distantzia. Egin editatu aurretik: gero aldatzeak eskuz editatutako puntuak ezabatzen ditu, eta programak berrespena eskatzen du.
3. **Aukeratu aurrezarpen bat**. Kalkulua bakarrik hasten da aldaketa bakoitzaren ondoren. Egoera-barrak amaitzean ohartarazten du.
4. **Berrikusi lerroak** lerroen panelean. Errenkada bakoitzak zenbakia, orientazioa, luzera, kolorea eta aktibatuta dagoen esaten du; ez badago, zergatik esaten du. Zuriunearekin aukeratutako lerroa aktibatu edo desaktibatzen da. Eskuz erabakitakoak iragazkien gainetik agintzen du; «Kendu eskuzko doikuntzak» aukerak deuseztatzen du.
5. **Berrikusi etiketak eta eskualdeak**, badaude: ikusi hurrengo bi atalak.
6. **Editatu puntuak** ikuspegian: mugitu kurtsorea geziekin eta jarri edo kendu puntuak Zuriunearekin. F2 teklak gaizki irakur daitekeena banan-banan erakusten du: ikusi «Irakurgarritasuna berrikusi».
7. **Gorde proiektua** Ctrl+S teklekin. Irudia, aukerak, etiketak, testurak eta edizioa gordetzen ditu, baina ez desegiteko historia.
8. **Inprimatu** Ctrl+P teklekin. Irakurri laburpena, aukeratu nondik bidali, kopiak eta kolpeak, eta sakatu Bidali. Ctrl+Maius+X teklekin inprimatu gabe esportatzen da: ikusi «Esportazio-formatuak».

## Irudiaren etiketak
Irudi bat irekitzean, programak bertan dagoen testua bilatzen du Windows-en testu-ezagutzarekin (OCR). Aurkitutako etiketa bakoitza marrazkitik kentzen da, haren letrak puntu gisa ager ez daitezen, eta gako bat jasotzen du: a, b, c… Inprimatzean edo esportatzean, lehenago legenda duen testu-orrialde bat ateratzen da, adibidez «a: Ebro ibaia».

Ezagutzak hutsak egiten ditu: **berrikusi beti zerrenda** etiketen panelean. Errenkada bakoitzak gakoa, testua, non dagoen, konfiantza eta marrazkitik kentzen den esaten du. Konfiantza programaren estimazio bat da.

- **Testua zuzendu**: Sartu.
- **Etiketa bat ezabatu**: Supr. Haren eremuan dagoena lerro gisa detektatzen da berriro. Faltsuak kentzeko balio du.
- **Falta den bat gehitu**: ikuspegian, eraman kurtsorea bere lekura edo hautatu eremua Maius eta geziekin. Ondoren, sakatu «Gehitu markatutako posizioan».
- **Lerro gisa marraztu**: etiketa puntuekin marrazten da, gakorik eta legendarik gabe.
- **Bilatu orain** (Alt+H): bilaketa errepikatzen du, adibidez beste hizkuntza batekin. Zuzendutako edo eskuz idatzitako etiketak gordetzen ditu.

Ezer bila ez dezan, kendu marka «Bilatu etiketak irudi bat irekitzean» aukerari (Alt+B). Aukera eta hizkuntza gogoratu egiten dira.

### Ezagutzaren hizkuntza instalatu
Hizkuntza Windows-en ez badago, zerrendak esaten du eta panelak zer egin azaltzen du. Bi modu daude:
- Windows-en: Ezarpenak, Ordua eta hizkuntza, Hizkuntza eta eskualdea. Gehitu hizkuntza bere testu-ezagutzarekin.
- Administratzaile gisa irekitako PowerShell-en:

```powershell
Add-WindowsCapability -Online -Name "Language.OCR~~~es-ES~0.0.1.0"
```
Katalanerako, euskararako edo galizierarako, aldatu `es-ES` `ca-ES`, `eu-ES` edo `gl-ES` kodearekin, Windows-ek eskaintzen badu. Ondoren, berrabiarazi programa. Windows-ek edukien hizkuntza ez badu, programak gaztelania erabiltzen du eta ohartarazi egiten du. Tesseract-ek, aukerakoa denak, lau hizkuntzak ditu (ikusi «Tesseract instalatu»).

### Braille gakoak marrazkian
- **2,5 mm-tan**, gakoa braille letrekin idazten da. z-ren ondoren aa, ab… datoz. Etiketak badaude, hori da gomendatutako distantzia.
- **2,0 eta 1,6 mm-tan** ez dira letrak sartzen: leku bakoitzean erronbo bat dago, eta legendak irakurketa-ordenari jarraitzen dio, goitik behera eta ezkerretik eskuinera.

Gakoa etiketaren lekuan sartzen ez bada, gertuen dagoen hutsune librean jartzen da, puntuzko gida-lerro batekin lotuta. Hor ere sartzen ez bada, programak ohartarazten du eta gakoa legendan bakarrik agertzen da. Lekua egiteko, erabili 2,5 mm A3 paperarekin edo kendu lerroak.

## Eskualdeak eta testurak
Eskualdea marrazkiaren lerroek ixten duten eremu bat da, mapa bateko herrialde bat bezala. Eskualdeen panelak irakurketa-ordenan zenbakitzen ditu eta haien izena, testura, azalera eta auzokideak esaten ditu.

1. Aukeratu eskualde bat zerrendan: ikuspegiak nabarmentzen du.
2. Aukeratu bere testura. Supr teklak kentzen du.
3. Aldatu izena Sartu teklarekin. Barruan etiketa bat badago, eskualdeak bere testua darama jada; izena hutsik utzita, hartara itzultzen da.

«Esleitu testurak automatikoki» aukerak testurarik ez duten eskualdeei testura bat ematen die, auzokideenaren desberdina, eta txikiak testurarik gabe uzten ditu.

| Testura | Nola nabaritzen den |
|---|---|
| Puntukatu sakabanatua | Puntu solteak, bereizita |
| Puntukatu trinkoa | Puntu solteak, elkarrengandik hurbilago |
| Marraduna horizontala, bertikala edo diagonala | Norabide horretako lerroak |
| Sareta | Lerro horizontal eta bertikal gurutzatuak |

Testurak marjina huts bat uzten du lerroen eta gakoen ondoan, nabaritzen jarrai dezaten. Legendak esaten du zein eskualdek daraman bakoitza, adibidez «Marraduna horizontala: Frantzia».

Programak ohartarazten du bi eskualde auzokidek testura bera badaramate, 5 baino gehiago desberdin badaude edo eskualde bat txikiegia bada. Eremu bat zerrendan agertzen ez bada, haren ingerada irekita dago: aktibatu lerroen panelean edo probatu beste aurrezarpen bat.

Etiketek eta testurek irudi solteekin bakarrik funtzionatzen dute, ez dokumentu batekoekin ezta `convertir` aginduarekin ere.

## SVG marrazkiak ireki
SVG batek lerroak gordetzen ditu, ez pixelak. Programak fitxategiko lerroak erabiltzen ditu, detektatu gabe. Ctrl+O teklekin irekitzen da, irudi bat bezala: bere testuak etiketa bihurtzen dira.

Panel bat gehiago agertzen da, inportatutako elementuena, oharrekin, geruzekin eta bakoitzaren lerroekin:
- **Geruza edo lerro bat ezkutatu edo erakutsi**: Zuriunea. Geruza bat ezkutatzeak ez ditu bere testuak kentzen: ezabatu etiketen panelean.
- **«Jarri betegarrien testurak»** aukerak testura bat ematen dio betegarri-kolore bakoitzari; zuria testurarik gabe geratzen da. Eskualdeek jada dituzten izenak eta testurak ordezten ditu, eta programak berrespena eskatzen du.
- **«Benetako tamaina»** aukerak SVGa bere neurriekin marrazten du. Fitxategiak neurriak milimetrotan, zentimetrotan, hazbetetan edo puntutan ematen baditu eta paperean sartzen bada bakarrik balio du. Aldatzeak eskuz editatutako puntuak ezabatzen ditu.

Oharrek zer aldatzen den esaten dute. Lerro etenak jarraitu gisa marrazten dira. Ebaketak, maskarak, iragazkiak eta gezi-puntak baztertzen dira, baita orritik kanpo geratzen dena ere. Fitxategiaren barruko irudietan lerroak beste edozein iruditan bezala detektatzen dira; estekatutakoak ez dira kargatzen.

## Dokumentu bat kargatu
Balio dute `.docx`, `.odt`, `.pdf` (eskaneatuak ere), `.txt` eta `.html` fitxategiek. `.doc` eta `.rtf` fitxategiak lehenago `.docx` gisa gorde behar dira.

1. **Kargatu dokumentua** Ctrl+Maius+O teklekin. Blokeen zerrenda agertzen da: izenburuak, paragrafoak, zerrendak eta irudiak, ordenan.
2. **Aukeratu braille taula, irudien aurrezarpena eta papera**. Papera aldatzeak irudietan eskuz editatutako puntuak ezabatzen ditu, eta programak berrespena eskatzen du.
3. **Berrikusi irudiak**. Zerrendan, Zuriuneak aukeratutako irudia sartzen edo kentzen du eta Sartu teklak editorean irekitzen du, bere aukera eta puntuekin. Esc teklak dokumentura itzultzen du.
4. **Bihurtu** F5 teklarekin. Laburpenak zenbat orrialde ateratzen diren eta oharrak esaten ditu.
5. **Inprimatu** Ctrl+P teklekin, **esportatu** Ctrl+Maius+X teklekin edo **gorde proiektua** Ctrl+S teklekin. Proiektuak dokumentua eta irudi bakoitzaren edizioa gordetzen ditu.

### Testuak eta irudiek ez dute orrialdea partekatzen
Irudi bakoitzak orrialde oso bat hartzen du. Aurreko testu-orrialdea «Figura 1» eta haren ordezko testuarekin amaitzen da, eta testuak orrialde berri batean jarraitzen du. Inprimagailuak ez du dokumentatuta bi moduak orri batean nola nahastu.

Inprimatzean, bi aldeetan ere bai, testuko edo grafikoko tarte bakoitza lan bereizi gisa bidaltzen da, ordenan. Fitxategi batean gordetzen bada, `izena-1.prn`, `izena-2.prn` eta hurrengoak ateratzen dira.

### Zer ez den kargatzen
- Oin-oharrak eta EMF, WMF, SVG edo hondatutako irudiak: programak ohartarazten du.
- DOCX, ODT eta HTML fitxategietako zerrenda zenbakituen zenbakia. TXT eta PDF fitxategietan gordetzen da.
- HTML-n, Interneteko irudiak.
- PDF-n, izenburuak eta paragrafoak letratik eta posiziotik ondorioztatzen dira: berrikusi ordena. Goiburuak eta orrialde-zenbakiak testu gisa ateratzen dira.

### PDF eskaneatuak
PDF-ko orrialderen bat irudia bada, testurik gabe, programak hura ezagutzea eskaintzen du. Leiho nagusitik bakarrik: sortak eta `convertir` aginduak PDF-a ezagutu gabe kargatzen dute.

1. **Aukeratu orrialdeak eta motorra**. Zerrendak eskaneatutako guztiak markatuta dakartza. Motorra Windows-en OCR-a edo Tesseract da, instalatuta badago. Hizkuntza testuena da (Irisgarritasuna menua, Hizkuntza). Sakatu «Ezagutu» edo, PDF-a horiek gabe kargatzeko, «Ez ezagutu».
2. **Itxaron**. Aurrerapenak zein orrialde ezagutzen ari den esaten du; Utzi botoiak lana gelditzen du.
3. **Berrikusi orrialde bakoitzaren testua**. Testu editagarria da: paragrafo bat lerro bakoitzeko, «# » izenburu baten aurrean (traola bat maila bakoitzeko), «- » zerrenda-elementu baten aurrean eta «[Irudia 1]» figura bat doan lekuan; lerro hori ezabatzen bada, figura ez da sartzen. F7 teklak hurrengo hitz zalantzazkora eramaten du eta Maius+F7 teklek aurrekora; «Hitz zalantzazkoak» zerrendak ere erakusten ditu. «Onartu orrialdea» botoiak hurrengora pasatzen du. Utzi botoiak, berretsi ondoren, PDF-a ezagututako testurik gabe kargatzen du.

Programak paragrafoak, izenburuak, zerrendak, bi zutabe eta figurak berreraikitzen ditu, eta lerro-amaieran marratxoz zatitutako hitzak elkartzen ditu. Estimazio bat da: berrikusi beti emaitza. Hitz zalantzazkoak laguntza bat dira, ez berme bat: markatu gabeko akatsak ere egon daitezke. Berrikusitako testua proiektuan gordetzen da.

![Orrialde eskaneatuak ezagutzeko elkarrizketa-koadroa. Orrialde horiek testurik ez dutela dio eta ezagutu nahi direnak markatzeko eskatzen du; 1. orrialdea markatuta dago. Ezagutze-motorra atalean Windows-en OCR-a aukeratuta dago eta Tesseract desaktibatuta, instalatuta ez dagoelako oharrarekin. Ezagutu eta Ez ezagutu botoiak.](manual/capturas/eu/escaneado.png)

### Tesseract instalatu (aukerakoa)
Tesseract beste ezagutze-motor bat da, librea. Windows-ena baino hobeto ezagutzen du normalean, hitz bakoitzaren benetako konfiantza ematen du eta katalana, euskara eta galiziera ditu.

1. Deskargatu Windows-erako instalatzailea Tesseract proiektuaren orritik (haren dokumentazioko «Tesseract at UB Mannheim» esteka) eta instalatu.
2. Instalatzailean, «Additional language data» atalean, markatu «Spanish», «Catalan», «Basque» eta «Galician». Haien kodeak `spa`, `cat`, `eus` eta `glg` dira. Instalatuta baduzu jada, kopiatu falta diren `.traineddata` fitxategiak Tesseract-en `tessdata` karpetara.
3. Gehitu Tesseract-en karpeta (normalean `C:\Program Files\Tesseract-OCR`) Windows-en `Path` aldagaira eta berrabiarazi programa.

Iturburu-kodea erabiltzen bada, instalatu paketea ere `pip install -e ".[ocr]"` aginduarekin. Exekutagarriak pakete hori instalatuta sortu bazen bakarrik dakar. Tesseract gabe, aukera desaktibatuta agertzen da eta hala azaltzen du.

## Hainbat fitxategi aldi berean bihurtu
«Bihurtu sortaka» aukerak (Ctrl+B, Fitxategia menuan) karpeta bateko irudi eta dokumentu guztiak aukera berberekin bihurtzen ditu.

1. Sakatu «Aukeratu karpeta» edo «Aukeratu fitxategiak». «Sartu azpikarpetak» aukerak horien barruan ere bilatzen du. Zerrendak bihurtuko dena erakusten du.
2. Egiaztatu irteerako karpeta. `braille` proposatzen da, aukeratutako karpetaren barruan.
3. Aukeratu papera, aurrezarpena, dokumentuen braille taula eta formatua: `.ibe`, `.brf`, `.bra` edo bi `.pdf` formatuetako bat: tintazko kopia edo paper mikrokapsulaturako PDFa, bere elkarrizketa-koadroko azken aukerak erabiltzen dituena.
4. Sakatu Hasi. Programak amaitzen den fitxategi bakoitza esaten du. Utzi botoiak edo Esc teklak sorta gelditzen dute eta jada bihurtutakoa gordetzen dute.
5. Amaitzean, irakurri emaitza. Hortik irteerako karpeta irekitzen da, txostena ikusten da eta dena inprimatzen da.

- **Fitxategi batek huts egiten badu**, sortak hurrengoarekin jarraitzen du. Txostenak, `informe_lote.txt`, bakoitzaren arrazoia eta oharrak esaten ditu.
- **Ez da inoiz fitxategirik ordezten**: izena badago jada, berriak zenbaki bat darama.
- **Dena karpeta bakar batean gordetzen da**, baita azpikarpetetan zegoena ere.
- **Ez da etiketarik bilatzen ezta testurarik jartzen ere.** Horretarako, ireki irudia bakarrik. SVG bateko testuek bai, gakoa eta legenda daramate.
- **Braillea eta tintazko kopia izateko**, egin bi sorta: bat `.ibe` formatuan eta bestea `.pdf` formatuan.

![Bihurtu sortaka elkarrizketa-koadroa. Ezkerrean, karpeta eta fitxategiak aukeratzeko botoiak, Sartu azpikarpetak kontrol-laukia, bihurtuko diren fitxategien zerrenda, oraindik hutsik, eta irteerako karpeta. Eskuinean, papera, orientazioa, marjina, distantzia, aurrezarpena, dokumentuen braille taula, irteera-formatua (.ibe), aurrerapena eta emaitza. Behean, Hasi eta Utzi.](manual/capturas/eu/lotes.png)

## Testua menua: testu-tratamendua
Ctrl+T teklekin irekitzen da, beste leiho batean, bi eremurekin: tintazko testua eta braillea. Leiho nagusian aukeratutako papera erabiltzen du.

1. Idatzi testua edo ireki Ctrl+O teklekin (`.txt`, `.brf` edo `.bra`).
2. Aukeratu taula, norabidea (testutik braillera edo brailletik testura) eta braillearen irudikapena.
3. Sakatu F5. Fokua emaitzara pasatzen da, lerrotan eta orrialdetan banatuta dagoeneko.
4. Gorde tintazko testua Ctrl+S teklekin, esportatu braillea Ctrl+Maius+X teklekin edo inprimatu Ctrl+P teklekin.

Bihurketak eskuz idatzitako zerbait ordezten badu, programak berrespena eskatzen du. Brailletik testura, itzuli ezin dena `\456/` gisa agertzen da (zeinuaren puntuak) eta programak zein lerrotan dagoen esaten du.

![Testu-tratamenduaren leihoa. Goian, Taula (Gaztelania), Norabidea (Testutik braillera) eta Braillearen irudikapena (Unicode) zerrendak eta Bihurtu botoia. Azpian, bi eremu: ezkerrean, tintazko testua «ImaBraille. Braille 2026.»; eskuinean, testu bera Unicode braillez. Egoera-barrak eremu bakoitzeko lerroak eta karaktereak ematen ditu.](manual/capturas/eu/textos.png)

### Formulak kode matematikoan
Formulak braille kode matematikoan (CMU) ateratzen dira taula guztiekin. Bihurtzen dituen liburutegia falta bada, funtzioen grafikoek, figurek eta grafiko estatistikoek hitzekin idazten dituzte.

- **Testu edo fitxa batean** (enuntziatua eta soluzioa), idatzi formula LaTeX erabiliz bi `$` zeinuren artean: `Azalera $\pi r^2$ da`. Dolar bat idazteko, jarri `\$`.
- **HTML dokumentu batean**, MathML formulak (`<math>`) bere kabuz bihurtzen dira. Gainerako dokumentuetan, `$` zeinua dolar bat da.
- **Modu matematikoa** (Ctrl+Maius+M, testu-tratamenduan): kurtsorea dagoen lerroa bihurtzen du eta haren braillea erakusten du, testua aldatu gabe. Lerroak `$` zeinurik ez badu, lerro osoa formula bat da. Esc teklak ixten du.

Formula bat ez da zatitzen lerro batean kabitzen bada. Kabitzen ez bada, eragile baten ondoren mozten da. Gaizki idatzitako formula batek errore bat ematen du, zein den esanez. `prueba-cmu` aginduak 20 formulako proba bat egiten du paperean berrikusteko.

Modu matematikoak formula bat egiaztatzeko balio du, testu osoa bihurtu aurretik. Adibidez, kurtsorea `\frac{x+1}{2}` dioen lerro batean badago, haren braillea erakusten du; ixtean, kurtsoreak lerro berean jarraitzen du.

LaTeX adibide batzuk:

| Idazten da | Da |
|---|---|
| `$\frac{a}{b}$` | a zati b zatikia |
| `$x^{2}$`, `$x_{1}$` | Berreketa eta azpiindizea |
| `$\sqrt{x}$`, `$\sqrt[3]{x}$` | Erro karratua eta kubikoa |
| `$\operatorname{sen} x$` | Sinua, «sen» idatzita |

Bihurketa MathCAT liburutegiak egiten du, eta programarekin dator. Bertsio berri batekin ordezkatzeko, Rust-ekin birkonpilatu behar da; urratsak programaren karpetako `licencias\mathcat\LEEME.md` fitxategian daude (gaztelaniaz), eta ImaBraille-ren iturburu-kodean egiten dira, ez instalatutako programan.

## Matematika menua: funtzioen grafikoak
«Grafiko berria» aukerak (Ctrl+M) 3 funtzio arte marrazteko laguntzaile bat irekitzen du. Izenburuak zein urratsetan dagoen esaten du. Alt+S teklek hurrengora pasatzen dute eta Alt+A teklek aurrekora itzultzen dute. Grafikoak leiho nagusian aukeratutako papera erabiltzen du: aukeratu lehenago.

1. **Funtzio mota**: aukeratu funtzio bat edo zatikako funtzio bat, eta haren mota.
2. **Parametroak**: idatzi balioak. «Ondoriozko formula» koadroak nola geratzen den esaten du. Balio bat baliozkoa ez bada, errorea eremutik irtetean irakurtzen da.
3. **Tarteak**: zatikako funtzioetan bakarrik.
4. **Funtzioak**: grafikoak daramatzanen zerrenda, gehienez 3. «Gehitu» eta «Editatu» botoiek aurreko urratsak irekitzen dituzte. «Aldatu estiloa» botoiak lerroa aukeratzen du: jarraitua, etena edo puntukatua; beste funtzio batek badarama jada, trukatu egiten dira.
5. **Azterketa**: bakarrik kalkulatzen da; 15 segundo inguru behar ditzake funtzio bakoitzeko. Hainbatekin, nodo bat dago bakoitzarentzat eta beste bat ebaketa-puntuekin. Geziekin korritzen da. Ctrl+C teklek atal bat kopiatzen dute eta Ctrl+Maius+C teklek, dena.
6. **Eskualdeak**: aukerakoa; Alt+S teklek saltatzen dute. Eskualde bat kurba baten azpian, bi funtzioren artean edo inekuazio baten soluzioa izan daiteke, eta testura batekin betetzen da. Bi funtzioren artean, haien lehen bi ebaketak proposatzen dira muga gisa. Amaitzean testurarako txikiegia dela ohartarazten bada, erabili x eta y heina txikiagoa.
7. **Leihoa eta aukerak**: planoaren zein zati marrazten den, marken urratsa, puntu nabarmenak, sareta, asintotak eta braille taula, testuaren hizkuntza ere erabakitzen duena.

«Ikusi formulak» aukerak erabakitzen du formulak pantailan hitzekin («x ber bi», «x 10 baino txikiagoa») edo zeinuekin («x²», «x < 10») irakurtzen diren. Zeinuekin, `x ∈ ℝ` zenbaki erreal guztiak esan nahi du, eta `f(x) → 2`, funtzioa 2rantz doala. Honek ez du braillea aldatzen: ikusi «Formulak kode matematikoan».

Amaitzean, grafikoa bere leihoan irekitzen da, irudien puntu-editore berarekin. Hortik hau egin daiteke:
- **Gorde proiektua** Ctrl+S teklekin. Funtzioak, eskualdeak, leihoa, aukerak eta editatutako puntuak gordetzen ditu. Leiho nagusitik Ctrl+Maius+P teklekin irekitzen da; azterketa berriro kalkulatzen da.
- **Inprimatu** Ctrl+P teklekin edo **esportatu** Ctrl+Maius+X teklekin: azterketa, eskala eta legenda dituzten orrialdeak ateratzen dira, eta ondoren grafikoa.
- **Esportatu tintaz** PNG irudi bat ikusten duenarentzat. Ez ditu eskuz editatutako puntuak.

![Grafiko berria laguntzailearen lehen urratsa: funtzio mota aukeratzea, 6 urratsetatik lehena. Definizioa (funtzio bat), Funtzio mota (Lineala) eta Ikusi formulak (hitzekin) zerrendak ditu, eta Aurrekoa, Hurrengoa eta Utzi botoiak.](manual/capturas/eu/grafica.png)

### Hainbat funtzio
a, b eta c deitzen dira. Bakoitzak bere gakoa darama kurbaren ondoan eta lerro-estilo desberdina: jarraitua, etena edo puntukatua. Gakoak letrak dira 2,5 mm-tan bakarrik; beste distantzia batekin erronbo berdinak dira, eta legendak haien ordena ematen du goitik behera. Bi kurbaren arteko ebaketa bakoitzak X bat darama, eta testu-orrialdeak haren koordenatuak ematen ditu.

Adibidea, x² eta x + 2 ixten duten eremuarekin:
1. Aukeratu funtzio koadratiko bat a = 1, b = 0 eta c = 0 balioekin.
2. Funtzioak urratsean, sakatu Gehitu eta aukeratu lineal bat m = 1 eta n = 2 balioekin.
3. Azterketan, ebaketa-puntuen nodoak (−1, 1) eta (2, 4) esaten ditu.
4. Eskualdeak urratsean, sakatu Gehitu, aukeratu bi funtzioren artean eta testura bat. Proposatutako mugak −1 eta 2 dira jada.
5. Azken urratsean, murriztu heina: x −3tik 3ra eta y −1etik 6ra. Heina automatikoarekin eremua txikiegia gera daiteke testurarako.

### Grafikoa teklatuarekin korritu
Grafikoaren leihoan, F8 teklak arakatze moduan sartzen du. Ezkerreko eta eskuineko geziek kurbari jarraitzen diote eta programak x, y eta gorakorra edo beherakorra den esaten du. Puntu nabarmenak, tarteen loturak, etenuneak eta definizio-eremutik edo leihotik kanpoko eremuak ohartarazten ditu.

- **Ctrl+Ezkerra eta Ctrl+Eskuina** teklek puntu nabarmen batetik bestera jauzi egiten dute.
- **Gora eta Behera** teklek funtzioz aldatzen dute x aldatu gabe.
- **Ctrl+I** teklek iragarpena errepikatzen dute eta **Ctrl+R** teklek azterketaren laburpena irakurtzen dute.
- **Urratsa** Arakatu menuan aukeratzen da: marka baten hamarrena, marka oso bat edo beste balio bat.

Iragarpenak aukeratutako braille taularen hizkuntzan doaz. F8 edo Esc teklek puntuen ediziora itzultzen dute. Zuriuneak eta Supr teklak puntuak aldatzen dituzte arakatzean ere.

### Grafikoa entzun
F9 teklak funtzio aktiboaren (arakatzekoaren) ezkerretik eskuinerako ekorketa erreproduzitzen du. Maius+F9 teklek guztiak aldi berean erreproduzitzen dituzte, bakoitza bere tinbrearekin. Esc teklak mozten du. Tonua zorrotzagoa da y handiagoa den heinean, eta soinua ezkerreko belarritik eskuinekora pasatzen da: entzungailuekin hobeto antzematen da.

| Entzuten dena | Esanahia |
|---|---|
| Klik bat | Kurbak x ardatza gurutzatzen du |
| Kanpai bat | Maximoa edo minimoa |
| Bi klik jarraian | Etenunea |
| Isiltasuna | Definizio-eremutik kanpo |
| Dardara duen tonua | Kurba leihotik ateratzen da goitik edo behetik |

Arakatzean, urrats bakoitzak tonu labur batekin jotzen du. Soinua menuan, ekorketa WAV fitxategi batera esportatzen da eta aukerak irekitzen dira: iraupena, maiztasunak, bolumena, seinaleak eta urrats bakoitzaren tonua. Grafiko guztietarako balio dute eta gogoratu egiten dira.

Audio-gailurik ez badago, programak ohartarazten du; WAV-erako esportazioak funtzionatzen jarraitzen du. Programa irekita dagoela gailu bat konektatzen bada, berrabiarazi.

### Funtzio motak
| Mota | Forma | Baldintzak |
|---|---|---|
| Lineala | m·x + n | |
| Koadratikoa | a·x² + b·x + c | a 0 ez bada |
| Polinomikoa | koefizienteak gai askearen hasita, `;` bidez bereizita | 1etik 6rako maila |
| Arrazionala | polinomio bat beste batez zatituta | gehienez 4. maila |
| Esponentziala | a·b^(c·x + d) + k | b positiboa eta 1 ez dena |
| Logaritmikoa | a·log_b(c·x + d) + k | b positiboa eta 1 ez dena |
| Trigonometrikoa | A·f(B·x + C) + D | f sinua, kosinua edo tangentea da; B 0 ez bada |
| Balio absolutua | a·\|x − h\| + k | |
| Erroa | a·ⁿ√(x − h) + k | n osoa, 2 edo gehiago |
| Adierazpen librea | idazten dena | ikusi hurrengo taula |

Polinomiko baten adibidea: `-4; 0; 1` x² − 4 da. Balioek koma hamartarra, zatikiak (`3/4`), `pi` eta `e` onartzen dituzte.

### Adierazpen batean zer idatz daitekeen
| Idazten dena | Esanahia |
|---|---|
| `+` `-` `*` `/` `^` eta parentesiak | Eragiketak; `x^2` x ber bi da |
| `2x`, `3(x+1)` | Biderketa ken daiteke. `1/2x` erdi bider x da |
| `sen(x)` edo `sin(x)`, `cos(x)`, `tan(x)` | Trigonometrikoak, radianetan |
| `ln(x)`, `log(x; 10)` | Logaritmo nepertarra eta oinarria duen logaritmoa; oinarria nahitaezkoa da |
| `raiz(x)`, `raiz(x; 3)` | Erro karratua eta beste indize bateko erroa |
| `abs(x)`, `exp(x)` | Balio absolutua eta e ber x |

Funtzioek beti daramatzate parentesiak eta aldagaia `x` da. Zenbaki negatiboen erro kubikorako, erabili `raiz(x; 3)`: `x^(1/3)` 0tik aurrera bakarrik balio du.

### Zatikako funtzioak
Tarte bakoitzak bere funtzioa, beheko muga bat eta goiko beste bat ditu. Muga bat zenbaki bat izan daiteke, barne edo kanpo, edo infinitua.

Adibidez, x² x 0 baino txikiagoa bada, eta x + 1 0 edo handiagoa bada:
1. Aukeratu «zatikako funtzioa», mota koadratikoa, eta jarraitu. Kendu marka «Goiko muga plus infinitua da» aukerari, idatzi 0 eta utzi kanpo.
2. Tarteen zerrendan, sakatu Gehitu. Aukeratu lineala; beheko muga 0 da jada, barne. Idatzi 1 jatorriko ordenatuan.
3. Zerrendan tarteak editatu, igo, jaitsi edo ezabatu daitezke. Sakatu Hurrengoa azterketa ikusteko.

Bi tarte ezin dira gainjarri ezta puntu bera barne hartu ere. Hutsuneak egon daitezke: definizio-eremutik kanpo geratzen dira. Tarte bat ezin da puntu bakar bat izan.

### Ukimenezko ikurrak
X bakoitza erliebeko puntu bat da.

| Ikurra | Forma | Esanahia |
|---|---|---|
| Karratu betea | 3 bider 3 puntu | Tartearen edo definizio-eremuaren mutur barnekoa |
| Karratu hutsa | 5 bider 5 puntu, barrutik hutsik | Kanpoko puntua: kurba iristen da, baina puntu hori ez da funtzioarena |
| X | 3 bider 3 puntu, X itxuran | Puntu nabarmena: erroa, maximoa, minimoa edo inflexioa |
| Lerro jarraitua | | Kurba eta ardatzak |
| Puntu oso bananduen lerroa | Puntu bat eta hiru hutsune | Asintota |
| Marka laburra ardatz batean | Puntu bat alde bakoitzean | Eskalaren urrats bat |
| Marka luzea ardatz batean | Bi puntu alde bakoitzean | Bost urrats |
| Gezi-punta | | Ardatzaren noranzko positiboa |
| Puntu solteak | | Sareta, marka luzeen gurutzaguneetan |

```
Barnekoa   Kanpokoa   Nabarmena
XXX        XXXXX      X.X
XXX        X...X      .X.
XXX        X...X      X.X
           X...X
           XXXXX
```

Testu-orrialdeak eskala, legenda eta puntuak ezkerretik eskuinera daramatza, haien koordenatuekin, etiketak ez baitira grafikoan sartzen.

### Mugak
- **Emaitza hurbilduak**: kalkulu zehatz batek 3 segundo baino gehiago behar baditu, zenbakiekin egiten da. Azterketak esaten du zein atal diren hurbilduak; horietan zerbait falta liteke.
- **Puntu infinituak**: funtzio periodiko batetik periodo bat zehazten da. Periodikoa ez bada, `x*sen(x)` bezala, 100 puntu inguru aztertzen dira.
- **Xehetasun zanpatuak**: funtzioa asko hazten bada, proposamen automatikoak erdiko zatia txiki uzten du. Murriztu heina azken urratsean.
- **Ikur oso hurbilak**: bi sartzen ez badira, garrantzitsuena marrazten da. Besteak puntuen zerrendan jarraitzen du, eta programak ohartarazten du.
- **Leihoa**: baztertu egiten da markak elkarrengandik hurbilegi geratzen badira edo periodo batek 8 puntu baino gutxiago hartzen baditu.
- **Zenbaki osoak hitzekin braillez**: testu-orrialdeetan formulak, zatikiak, erroak, berreturak eta π bakarrik doaz kode matematikoan. «Minus 2» hitzekin doa oraindik.
- **Paperean egiaztatu gabeko ikurrak**: berrikusi inprimatutako proba bat ikasgelan erabili aurretik.

## Figura geometrikoak
«Figura berria» aukerak (Ctrl+Maius+M, Matematika menuan) hiru urratseko laguntzaile bat irekitzen du. Leiho nagusian aukeratutako papera erabiltzen du.

1. **Planoa**: ardatzak marrazten diren, eskala eta braille taula, testuaren hizkuntza ere erabakitzen duena. Eskala orrialdera doitu daiteke edo benetakoa izan, erregelarekin neurtzeko: orduan 1 unitateak zenbat milimetro neurtzen dituen idazten da.
2. **Elementuak**: figuraren zerrenda. «Gehitu» botoiak elkarrizketa-koadro bat irekitzen du, non elementua, nola definitzen den eta haren datuak aukeratzen diren. Editatu, ezabatu, igo eta jaitsi ere egin daiteke.
3. **Propietateak**: figuraren neurriak eta oharrak, zuhaitz batean. Ctrl+C teklek atal bat kopiatzen dute eta Ctrl+Maius+C teklek, dena.

### Elementuak
| Elementua | Nola definitzen den |
|---|---|
| Puntua | Bere koordenatuak |
| Zuzenkia | Bi puntu; puntu bat, norabidea eta luzera; edo puntu batetik oinarri baterako altuera |
| Zuzena eta zuzenerdia | Bi puntu, edo puntu bat eta norabide bat |
| Triangelua | Hiru alde; bi alde eta haiek osatzen duten angelua; alde bat eta haren bi angeluak; bi alde eta lehenaren aurkako angelua; edo hiru erpin |
| Laukizuzena, karratua, erronboa, paralelogramoa eta trapezioa | Haien aldeak, angeluak, altuera edo diagonalak |
| Poligonoa | Haren erpinak ordenan |
| Poligono erregularra | Alde kopurua, 3tik 30era, eta aldea edo erradioa |
| Zirkunferentzia eta zirkulua | Zentroa eta erradioa, edo hiru puntu |
| Arkua eta sektorea | Zentroa, erradioa eta angeluak |
| Elipsea | Zentroa, ardazerdiak eta biraketa |
| Markatutako angelua | Erpina eta alde bakoitzeko puntu bat |

Zirkulua eta sektorea bete daitezke; zirkunferentzia eta arkua lerroa baino ez dira. Angeluak gradutan doaz.

### Puntuak eta markak idatzi
Puntu bat hiru modutan idazten da:
- Lehendik definitutako baten **izena**: `A`. Zerrendako aurreko elementuetakoak bakarrik balio dute.
- **Haren koordenatuak**, puntu eta komaz bereizita: `2; 3`.
- **Izena eta koordenatuak**, gero erabili ahal izateko: `A = 2; 3`.

Marka daramaten aldeak eta erpinak komaz bereizita idazten dira, `AB, CD`, edo `todos` (guztiak) hitzarekin.

| Marka | Nola nabaritzen den |
|---|---|
| Angelu zuzena | Karratu bat erpinean |
| Alde berdinak | Aldea gurutzatzen duten trazu labur bat, bi edo hiru |
| Alde paraleloak | Gezi bat aldean |
| Betegarria | Testura bat, irudi baten eskualdeetan bezala |

Izena duten puntuek braille gakoak daramatzate: letrak 2,5 mm-tan eta erronboak 2,0 eta 1,6 mm-tan. Testu-orrialdeak esaten du bakoitza zeri dagokion.

Beste elementu batek ezabatu edo mugitu nahi denaren puntuak erabiltzen baditu, programak ez du uzten eta zergatik esaten du. Emandako neurriekin bi triangelu badaude, zein galdetzen du.

### Adibidea: triangelu angeluzuzena bere altuerarekin
1. Elementuak urratsean, sakatu Gehitu eta aukeratu triangelua, «bi alde eta haiek osatzen duten angelua». Idatzi b = 4, A = 90 eta c = 4. Erpinek A, B eta C dute izena.
2. «Angelu zuzenaren marka duten erpinak» eremuan, idatzi `A`. Trazu bateko alde berdinen markan, idatzi `AB, CA`. Onartu.
3. Gehitu «altuera, puntu batetik perpendikularra» bidez definitutako zuzenki bat: `A` puntutik, `B`tik `C`rako oinarriarekin.
4. Sakatu Hurrengoa, berrikusi propietateak eta sakatu Amaitu.

Figura bere leihoan irekitzen da, puntu-editorearekin. Grafiko bat bezala gordetzen, esportatzen eta inprimatzen da. Gordetako figura batean puntuak alda daitezke, baina ez elementuak.

## Grafiko estatistikoak
«Grafiko estatistiko berria» aukerak (Ctrl+Alt+M, Matematika menuan) hiru urratseko laguntzaile bat irekitzen du.

1. **Datuak**: idatzi edo itsatsi, bat lerro bakoitzeko, edo sakatu «Inportatu CSV edo XLSX». Programak zenbat datu eta serie irakurri dituen esaten du. Errore bat badago, haren lerroa eta zutabea esaten ditu.
2. **Grafikoa**: mota, haren aukerak, testu-orrialdeak datu-taula daraman eta braille taula.
3. **Laburpena**: neurriak eta oharrak, kopia daitekeen zuhaitz batean. Grafikoa ezin bada marraztu, zergatik esaten du eta ez du amaitzen uzten.

### Datuak nola idazten diren
Lerro bakoitza kategoria bat eta balio bat, bi edo hiru dira, puntu eta komaz edo tabulazioz bereizita:
```
Ikasturtea;Mutilak;Neskak
Lehena;12;14
Bigarrena;10,5;9
Hirugarrena;8;13
```
- Zenbaki-zerrenda batek ere balio du, histograma baterako, edo hitz-zerrenda batek, zenbatu egiten direnak.
- Hamartarrek koma daramate. `1.234` bezalako zenbaki bat zalantzazkoa da: programak beste modu batera idazteko eskatzen du.
- «Lehen lerroa» aukerak izenburuena edo datu bat den esaten du. Normalean bakarrik erabakitzen da; izenburua duen hitz-zerrenda batean, aukeratu «izenburuena da».
- Excel liburu batetik orria aukeratzen da. `.xls` zaharrak lehenago `.xlsx` gisa gorde behar dira.

### Grafiko motak
| Mota | Zertarako den | Mugak |
|---|---|---|
| Barra bertikalak edo horizontalak | Kategoriak alderatu, 3 serie arte | A4 bertikalean 2,5 mm-tan 12 bertikal edo 19 horizontal sartzen dira |
| Histograma | Zenbakiak tartetan banatu | Lehen seriea bakarrik |
| Sektoreak | Osotasun baten zatiak | 6 sektore arte, negatiborik gabe; lehen seriea bakarrik |
| Lerroak | Bilakaera | Ardatz bertikala agian ez da 0tik hasten |
| Sakabanatzea | Bi aldagairen arteko erlazioa; lehen zutabea x da | Lehen seriea bakarrik |

- **Sektore txikiak**: «Bildu sektore txikiak Beste batzuk atalean» aukerak %5 baino txikiagoak eta 6tik gorakoak elkartzen ditu.
- **Barren hainbat serie**: bakoitzak bere testura darama, baina barra estuetan ez da sartzen. Orduan taldeko bere lekuagatik ezagutzen da, eta programak ohartarazten du.
- **Gakoak**: kategoria bakoitzak berea darama eta testu-orrialdeak zein den esaten du. Histogramak ez du gakorik: testuak tarteak zenbakitzen ditu.

Grafikoa bere leihoan irekitzen da, puntu-editorearekin. Gordetako batean puntuak alda daitezke, baina ez datuak.

## GeoGebraren fitxategiak ireki
`.ggb` fitxategiak ere Ctrl+O teklekin irekitzen dira. Lehenik koadro batek zer ezin izan den inportatu esaten du, ezer badago. Gero laguntzaile bat irekitzen da gainerakoarekin:
- **Funtziorik gabe**, figurena. Elementuak edita daitezke.
- **Funtzioekin**, grafikoena, gehienez 3 funtziorekin. Puntuak, zuzenak eta figurak ardatz berberetan doaz. Geometria urratsean ezaba daitezke, baina ez aldatu.

Proposatutako eskala «GeoGebraren leihoa» da, gordetzean ikusten zen planoaren zatia; alda daiteke. Graduatzaile baten uneko balioa erabiltzen da.

Ikuspegi grafiko bakar batean ikusgai dagoena baino ez da inportatzen: objektu gehien dituena. Ez dira inportatzen 3D objektuak, leku geometrikoak, botoiak, kontrol-laukiak eta 180 gradutik gorako angeluak. Ezta komando baten emaitza diren funtzioak, alderantzizko trigonometrikoak eta oinarririk gabeko `log(x)` ere: idatzi `ln(x)` edo `log(10, x)` GeoGebran. Alderatu beti emaitza jatorrizkoarekin.

## Irakurgarritasuna berrikusi
«Irakurgarritasunaren berrikuspena» panelak, ikuspegiaren azpian, ukimenez nahas daitekeena bilatzen du. Aldaketa bakoitzaren ondoren berriro kalkulatzen da. 0tik 100era bitarteko puntuazioa eta aurkikuntzen zerrenda ematen ditu: erroreak, abisuak eta iradokizunak, bere lekuarekin eta proposamen batekin.

1. **Ibili aurkikuntzetan** F2 eta Maius+F2 teklekin. Ikuspegiak bakoitza seinalatzen du.
2. **Aplikatu proposamena** Sartu teklarekin edo «Aplikatu proposamena» botoiarekin. Kasuaren arabera, zerbait ezabatzen du, handitzen du, sinplifikatzen du, testurak aldatzen ditu edo konpontzeko panela edo elkarrizketa-koadroa irekitzen du.
3. **Desegin** Ctrl+Z teklekin, konbentzitzen ez bazaitu.

Inprimatzean eta esportatzean puntuazioa irakurtzen da. «Berrikusi irakurgarritasuna» botoiak elkarrizketa-koadroa ixten du inprimatu eta esportatu gabe, eta aurkikuntzetara itzultzen da.

Grafikoen, figuren eta grafiko estatistikoen leihoetan ezabatzeak eta hainbat orritan banatzea baino ez dira aplikatzen. Gainerakoa laguntzailean erabakitzen da, marrazkia sortzean.

### Irakurlearen profila
Profilak zenbat eskatzen den esaten du. Berbera da leiho guztietan eta gogoratzen da.

| Zer begiratzen den | Hasiberria | Tartekoa | Aditua |
|---|---|---|---|
| Bi lerroren arteko puntu hutsak, gutxienez | 3 | 2 | 2 |
| Bi lerroren arteko angelua, gutxienez | 30 gradu | 20 gradu | 15 gradu |
| Elementu baten tamaina, gutxienez | 8 mm | 6 mm | 5 mm |
| Testura desberdinak, gehienez | 3 | 4 | 5 |
| Gakoak, gehienez | 8 | 15 | 26 |
| Elementuak, gehienez | 15 | 30 | 50 |

1 edo 2 puntuko zatiak, puntuz betetako eremuak eta orrialdearen ertzeko puntuak ere seinalatzen dira. Balioak oraindik ez dira irakurleekin doitu: puntuazio altu batek ez du ukimen-proba ordezten.

## Marrazki bat hainbat orritan banatu
Marrazki batek orri baterako xehetasun gehiegi badu, Ctrl+H teklek (Ikusi menuan) handitu eta hainbat orritan banatzen dute. Irudi solteekin, SVGekin, grafikoekin, figurekin eta grafiko estatistikoekin balio du, baina ez dokumentu bateko irudiekin, ezta sortetan ere.

1. **Aukeratu nola banatu**: orri kopuruaren arabera, gehienez 3 errenkada eta 3 zutabe, edo eskalaren arabera, orri bakarreko tamainaren % 100etik % 300era.
2. **Aukeratu gainjartzea**, 0 eta 15 mm artean: ondoko bi orritan errepikatzen den zerrenda, itsasteko.
3. **Aukeratu gehigarriak**: lotura-markak, orri bakoitzaren zenbakia eta gida-orria, marrazki osoa txikituta daramana.
4. **Irakurri laburpena eta onartu.** Banatzeak eskuz editatutako puntuak ezabatzen ditu, eta programak berrespena eskatzen du: egin editatu aurretik.

Ikuspegian, Ctrl+OrriBehera eta Ctrl+OrriGora teklekin orri batetik bestera pasatzen da. Ebakiek gakoak, ikurrak eta etiketak saihesten dituzte; ezinezkoa bada, programak ohartarazten du. Orri bakarrera itzultzeko, aukeratu errenkada 1 eta zutabe 1.

Inprimatzean edo esportatzean, ordena honetan ateratzen dira: legenda edo testua, muntatzeko argibideak, gida eta orriak, ezkerretik eskuinera eta goitik behera.

![Banatu hainbat orritan elkarrizketa-koadroa. Banatzeko irizpidea zerrenda (orri kopurua), Orrien errenkadak (2), Orrien zutabeak (2), Eskala, desaktibatuta, eta Gainjartzea itsasteko (10 mm) eremuak, eta Lotura-markak, Zenbakia orri bakoitzean eta Gida-orria marrazki osoarekin kontrol-laukiak, hirurak markatuta. Azpian, laburpena: 4 orri, 2 errenkada eta 2 zutabe, gehi gida eta jarraibideak, eta marrazkiak izan dezakeen tamaina. Behean, Ados eta Utzi.](manual/capturas/eu/hojas.png)

### Orriak muntatu
1. Ordenatu orriak. L formako izkinak orri bakoitzaren goiko ezkerreko aldea adierazten du, eta barruan bere zenbakia darama.
2. Moztu ezkerreko marjina ezkerrean beste orri bat duten orriei, eta goikoa goian beste bat dutenei.
3. Itsatsi moztutako ertz bakoitza ondoko orriaren gainean, lotura-markak bat etor daitezen: marra laburrak dira, partekatzen duten ertzarekiko perpendikularrak.

Muntaketa oraindik ez da paperean egiaztatu: probatu lehenago 2 orrirekin.

## Marrazkia braille lerro batean ikusi
Ctrl+L teklek 8 puntuko braillezko marrazkia duen leiho bat irekitzen dute, braille lerroan inprimatu gabe irakurtzeko. Irudiekin, grafikoekin eta editorean irekitako dokumentu baten irudiarekin funtzionatzen du. Gelaxka bakoitzak 2 zutabe eta 4 errenkada puntu erakusten ditu.

1. Idatzi «Braille lerroaren gelaxkak» eremuan (Alt+C) zure lerroak zenbat dituen, 8tik 100era. Gogoratu egiten da.
2. Korritu marrazkia goitik behera geziekin edo braille lerroaren teklekin.
3. Marrazkia lerroa baino zabalagoa bada, blokeetan banatzen da: Ctrl+Eskuina eta Ctrl+Ezkerra teklek batetik bestera pasatzen dute. Ctrl+Gora eta Ctrl+Behera teklek 10 lerro aurreratzen dituzte aldi berean.

Kurtsorea ikuspegikoa bera da: leiho batean mugitzen bada, bestean mugitzen da. Egoera-barrak haren errenkada eta zutabea esaten ditu. Leiho honetan ez dira puntuak aldatzen.

Lerroak puntuak erakusten ez baditu, aukeratu NVDAn Unicode braille ereduak onartzen dituen irteera-taula bat.

## Ukimen-pantailak
Ctrl+Maius+T teklek (Ikusi menua, «Ukimen-pantaila») leiho bat irekitzen dute, marrazkia hainbat lerroko ukimen-pantaila baten bereizmenean duena. Irudiekin, grafikoekin, figurekin eta grafiko estatistikoekin funtzionatzen du. «Modeloa» zerrendan gailua hautatzen da.

### Zer egin daitekeen gailu bakoitzarekin
| | Dot Pad 320 | Monarch |
|---|---|---|
| Pinak | 60 zutabe eta 40 errenkada | 96 zutabe eta 40 errenkada |
| Marrazkia zuzenean bidali | Bai, USB edo Bluetooth bidez | Ez |
| PNG irudi bat esportatu | Bai, Dot Canvas Web-ekin irekitzeko | Bai |
| eBraille liburu bat esportatu, testuekin | Ez | Bai |

Bietako bat ere ez da oraindik ImaBraille-rekin probatu, eta fabrikatzaileek ez dute baieztatu pinen arteko distantzia, ezta fitxategiak nola erakusten dituzten ere. «Abisuak» koadroak gogorarazten du: egiaztatu emaitza ukimenez.

### Dot Pad bat konektatu
1. Piztu gailua. Konektatu kablea ezkerreko USB-C atakan edo aktibatu ordenagailuaren Bluetootha.
2. NVDAk edo beste programa batek erabiltzen badu, deskonektatu han: programa bakar batek erabil dezake aldi berean.
3. Sakatu «Bilatu gailuak» eta itxaron 9 segundo inguru.
4. Hautatu zurea «Aurkitutako gailuak» zerrendan eta sakatu «Konektatu».

Une horretatik aurrera, gailuak leihoaren gauza bera erakusten du, eta aldaketa bakoitzarekin eguneratzen da. Aurreratzeko teklek ezkerrera eta eskuinera mugitzen dute ikuspegia; F1ek igo, F2k jaitsi, F3k urrundu eta F4k hurbildu egiten du. Testuko 20 gelaxkak ez dira erabiltzen.

### Handitu eta korritu
Ctrl+Plus eta Ctrl+Minus teklek hurbildu eta urrundu egiten dute, 16 aldiz gehienez. Alt+geziek ikuspegia mugitzen dute. Aldaketa bakoitzak zein zati ikusten den esaten du. Handitzean, funtzioen grafiko bat berriro kalkulatzen da, xehetasun gehiagorekin eta ardatzetan beste marka batzuekin; ez ditu eskuz editatutako puntuak eramaten.

Grafiko baten esplorazio moduan (F8), 2 bider 2 pineko marka batek uneko puntua adierazten du, eta ikuspegiak jarraitu egiten dio.

### Esportatu
Ctrl+Maius+X teklek ikusten den zatia gordetzen dute:
- **PNG irudia**: pixel bat edo 10 pixel pin bakoitzeko. Gailuak lehenengoaren tamaina aldatzen badu, probatu bigarrena.
- **eBraille liburua** (`.ebrl`, Monarch bakarrik): testuak ere braillez eramaten ditu. Izenburua, egilea eta edizioaren ekoizlea eskatzen ditu.

## Braille taulak
| Taula | Zertarako den |
|---|---|
| Gaztelania | 1. maila, letraz letra. Lehenetsia da eta bi norabideetan fidagarriena |
| Gaztelania laburtua | Estenografia. Brailletik testura ez da oso fidagarria: berrikusi emaitza, batez ere zenbakiak |
| Katalana | Katalanezko testuak. Katalanak ez diren zeinu batzuk, «á», «ñ», «º» edo «#» bezalakoak, kode gisa ateratzen dira: idatzi «3r», eta ez «3.º». Brailletik testura, berrikusi puntua, amaierako galdera-ikurra eta «l·l» |
| Euskara | Euskarazko testuak. Gaur egun gaztelaniaren 1. mailako braille bera erabiltzen du |
| Galiziera | Galizierazko testuak. Gaur egun gaztelaniaren 1. mailako braille bera erabiltzen du |

Itzulpenak liblouis-ek egiten ditu. Berrikusi beti testu bat entregatu aurretik.

**Euskarari eta galizierari buruzko oharra**: liblouis-ek ez du oraindik hizkuntza hauen taula propiorik; haienak gaztelaniaren 1. mailakora bideratzen dira. Transkribatzaile batek zeinu desberdin bat aurkitzen badu, taula propio bat sor daiteke programa aldatu gabe: `imabraille-eu.ctb` edo `imabraille-gl.ctb` fitxategi bat `vendor\liblouis\tables` karpetan (exekutagarrian, `_internal\vendor\liblouis\tables`). `include es-g1.ctb` lerroarekin hasi behar du eta egiaztatutako zeinuak bakarrik gehitu. Programak existitu bezain laster erabiltzen du, berrabiarazi gabe.

## Esportazio-formatuak
| Formatua | Zertarako den |
|---|---|
| `.ibe` | Index inprimagailurako lana, irudiak xehetasun osoz |
| `.brf` | ASCII braillea, beste programa, braille lerro eta inprimagailuetarako |
| `.bra` | Espainiako braillea. Kodeketa ez da benetako fitxategi batekin egiaztatu: probatu erabili aurretik |
| `.txt` | Unicode braillea (⠁⠃⠉). Testu-tratamenduan bakarrik |
| `.pdf` | Tintazko kopia, ikusten duenarentzat. Ctrl+Maius+E teklekin edo sorta batean egiten da |
| `.pdf` paper mikrokapsulaturako | Marrazkia lerro beltzetan, beroarekin puzten den paperarentzat: ikusi «Paper mikrokapsulatua» |

`.brf` eta `.bra` formatuetan irudiak testu-gelaxkekin marrazten dira eta xehetasuna galtzen dute. Irudi bat Index-ean inprimatzeko, erabili `.ibe` edo Ctrl+P. Unicode braillezko `.txt` bat ezin da berriro braille gisa ireki.

## Tintazko kopia
Ctrl+Maius+E teklek braillearen puntu berberak dituen PDF bat gordetzen dute eta, lerro bakoitzaren azpian, haren testua. Ikusten duen pertsona batek orriari jarraitu edo berrikusteko balio du. Irudiekin, dokumentuekin, testuekin, grafikoekin, figurekin eta grafiko estatistikoekin funtzionatzen du.

| Aukera | Zer egiten duen |
|---|---|
| A4ra doituta | Orria txikitzen du A4an sartzen ez bada. Hasierako aukera da |
| Benetako tamaina | Kopiak braille orriak beste neurtzen du, gainjartzeko |
| Jatorrizko irudia, ahulduta | Abiapuntuko irudia jartzen du, argiz, puntuen azpian |
| Ispilua | Puntuak islatzen ditu, orria atzealdetik berrikusteko. Testuak irakurtzen jarraitzen dira |

Eskuz aldatutako braille lerroak eta testura pasatu gabeko `.brf` edo `.bra` fitxategiak tintazko testurik gabe ateratzen dira, eta programak ohartarazten du.

### Kopia eta braille orria gainjarri
1. Inprimatu kalibrazio-orrialdea: ikusi «Kalibrazioa».
2. Neurtu bertan ezkerreko ertzetik eta goiko ertzetik lehen puntura dagoen distantzia, eta idatzi elkarrizketa-koadroan. Gogoratu egiten dira.
3. Aukeratu «Benetako tamaina» eta inprimatu PDF-a %100ean, orrialdera doitu gabe.

Neurri horiek gabe kopia lekuz aldatuta gera daiteke. Gainjartzea oraindik ez da paperean egiaztatu.

## Paper mikrokapsulatua
Paper mikrokapsulatua beroarekin puzten da tinta beltza dagoen lekuan. «Esportatu paper mikrokapsulaturako» aukerak, Fitxategia menuan, PDF bat gordetzen du: marrazkia lerro beltz jarraituetan, ez puntutan, eta testuak braillez. Irudiekin, dokumentuekin, grafikoekin, figurekin, grafiko estatistikoekin eta hainbat orritako marrazkiekin balio du. Sorten formatu bat ere bada.

| Aukera | Zer egiten duen |
|---|---|
| PDFaren papera | A4 edo A3. Marrazkia benetako tamainan doa: ez bada sartzen, programak paper handiagoa eskatzen du |
| Lerroen lodiera | 0,5 eta 2 mm artean. 1 mm proposatzen da |
| Irudiko etiketen testua | Braillez grafikoaren barruan, edo aparteko legenda batean, gakoekin. Barruan sartzen ez den etiketak bere gakoa darama eta legendan doa |
| Tintazko testua gris oso argian | Testuak gehitzen ditu ikusten duenarentzat. Apur bat puztu daitezke |

![Esportatu paper mikrokapsulaturako elkarrizketa-koadroa. PDFaren papera zerrenda (A4), Lerroen lodiera eremua (1), Irudiko etiketen testua zerrenda (Braillez, grafikoaren barruan) eta Tintazko testua gris oso argian kontrol-laukia, markatu gabe. Azpian, % 100ean eta tonerrarekin edo karbonodun tintarekin inprimatzeko oharra. Behean, Ados eta Utzi.](manual/capturas/eu/microcapsulado.png)

1. Inprimatu PDFa % 100ean, orrira doitu gabe.
2. Erabili tonerra edo karbonodun tinta: laser inprimagailuek balio izan ohi dute, eta tinta-zorrotadako askok, ez.
3. Pasatu orria labetik, fabrikatzailearen argibideen arabera.

Lodierak eta testurak oraindik ez dira paperean egiaztatu. `prueba-microcapsulado` aginduak orri bat sortzen du horiek alderatzeko.

## Bi aldeetan eta orrialdeen zenbakitzea
Bi kontrol-laukiak inprimatzeko elkarrizketa-koadroan daude, eta testua duen `.ibe` bat esportatzean ere bai. Laburpenak zenbat orri aterako diren esaten du.

- **Bi aldeetan (testua soilik)**: grafikoak eta irudiak beti orri baten aurrealdean doaz, atzealdea zuri.
- **Orrialdeak zenbakitu**: zenbakia testu-orrialde bakoitzaren lehen lerroan doa. Grafikoek zenbatzen dute, baina ez daramate zenbakirik.

Aukera gogoratu egiten da. `.brf` eta `.bra` formatuek, tintazko kopiak eta agindu-lerroak ez daramate ez bi aldeetakorik ez zenbakirik. Sorta bat inprimatzean, fitxategi bakoitza orri berri batean eta 1. orrialdean hasten da.

Lan luze batean bi aldeetan erabili aurretik, probatu orrialde gutxirekin: oraindik ez da paperean egiaztatu.

## Ikasgela menua: ikasleak eta taldeak
«Ikasleak» aukerak (Ctrl+Alt+A) taldeak eta haien ikasleak ordenagailu honetan gordetzen ditu, bakoitzaren materiala prestatzeko haren braille taula aldi bakoitzean aukeratu gabe. Aukerakoa da: ikaslerik gabe, programaren gainerakoak berdin funtzionatzen du.

1. Sakatu «Gehitu taldea» eta idatzi izena eta, nahi izanez gero, maila eta irakasgaia.
2. Sakatu «Gehitu ikaslea» eta idatzi izena edo ezizen bat. Aukeratu taldea, braille taula eta irakurlearen profila: ikusi «Irakurlearen profila».
3. Oharrak aukerakoak eta laburrak dira. Ez idatzi haietan osasun- edo harreman-daturik.

Taldeak ez dira ezabatzen: «Artxibatu taldea» aukerak zerrendetatik kentzen ditu eta «Berreskuratu taldea» aukerak itzultzen ditu. Talde berean ezin dira bi izen berdin egon: gehitu inizial bat edo erabili ezizen bat.

Ikasleak daudenean, inprimatzeko eta esportatzeko elkarrizketa-koadroek «Norentzat:» zerrenda dute.
- **Ikasle bat**: testua haren taularekin itzultzen da eta irakurgarritasuna haren profilarekin neurtzen da. Orrialde kopurua aldatzen bada, programak esaten du. Fitxategi batetik irekitako edo eskuz aldatutako braillea ez da ukitzen.
- **Talde bat**: orrialdeetan ez da ezer aldatzen; erregistroan bakarrik geratzen da idatzita.

![Ikasleak elkarrizketa-koadroa. Taldeen eta ikasleen zuhaitzak 3. B taldea du, DBH 3, Matematika, eta barruan Alias 1, Alias 2 eta Alias 3, bakoitza bere braillearekin eta bere profilarekin. Botoi hauek daude: Gehitu taldea, Gehitu ikaslea, Editatu, Artxibatu taldea, Ezabatu ikaslea, Esportatu datuak eta Itxi.](manual/capturas/eu/alumnado.png)

### Ikasleen datuak: zer gordetzen den, non eta nola ezabatzen den
Atal honek programak egiten duena deskribatzen du, ikastetxeak bere tratamendu-jardueren erregistroan kontuan har dezan. Ez da lege-aholkua: galdetu zure ikastetxean datuen babesaz arduratzen denari.

| Zer gordetzen den | Non |
|---|---|
| Ikasle bakoitzaren izena edo ezizena, taldea, braille taula, irakurlearen profila eta oharrak | `aula.sqlite`, `%APPDATA%\ImaBraille` karpetan |
| Inprimaketa-erregistroa: data, Windowseko erabiltzailea, hartzailea, lanaren izenburua eta bide-izena, inprimagailua, orriak, kopiak, puntuak eta irakurgarritasuna | `aula.sqlite` bera |
| Inprimatutakoaren kopia zehatza; fitxa batean, ikaslearen izena darama | `registro` karpeta, `%APPDATA%\ImaBraille` barruan |

- **Dena ordenagailu honetan geratzen da**, erabiltzen duenaren Windowseko kontuan. Programak ez du inora bidaltzen, ezta liburutegi partekatuan jartzen ere. Fitxategiak ez daude zifratuta: Windowsen pasahitzak eta baimenek babesten dituzte.
- **Ezizenak erabil daitezke** izenen ordez. Zuhurrena da beste pertsona batzuek kontu bera erabiltzen badute.
- **Ikasle baten datuak ikusi**: «Esportatu datuak» aukerak `.json` fitxategi batean gordetzen ditu, eta Ohar-blokarekin irakurtzen da.
- **Ikasle bat ezabatu**: «Ezabatu ikaslea» aukerak haren datuak, erregistroko oharrak eta kopia zehatzak kentzen ditu. Aurretik zenbat diren esaten du. Ezin da desegin.
- **Zaharra ezabatu**: erregistroa bakarrik husten da ikasturte bakoitza hastean: ikusi «Inprimaketa-erregistroa».

Programak ezin du ezabatu karpeta horretatik kanpo gordetakoa: esportatutako fitxak, fitxategian izena daramatenak, esportatutako datuak, izenak dituzten erregistroko zerrendak, segurtasun-kopiak eta inprimatutako orriak. `registro.txt` erroreen fitxategiak fitxategi-izenak izan ditzake: hura ere ezaba daiteke.

## Ariketa-fitxak
«Fitxa berria» aukerak (Ctrl+Alt+F, Ikasgela menuan) editore bat irekitzen du ariketa-orri bat egiteko, ikasle edo talde batentzat inprimatzeko eta erantzunak ateratzeko. «Ireki fitxa» aukerak gordetako bat irekitzen du.

1. **Idatzi goiburua**: izenburua, irakasgaia, maila eta data. Aukeratu papera eta fitxa ikasle batentzat ez denean erabiliko den braille taula.
2. **Gehitu ariketak** «Gehitu» botoiarekin. Bakoitzak bere enuntziatua du eta, nahi izanez gero, material bat edo txantiloi bat, erantzuteko lerro hutsak eta idatzizko soluzio bat, erantzunen bertsioan bakarrik agertzen dena.
3. **Ordenatu** Alt+gora gezia eta Alt+behera gezia teklekin. Sartu teklak aukeratutako ariketa editatzen du eta Supr teklak ezabatzen du.
4. **Berrikusi fitxa** F5 teklarekin: aurrebistak bertsio bakoitzaren orrialdeak erakusten ditu. Ctrl+OrriBehera eta Ctrl+OrriGora teklek batetik bestera pasatzen dute.
5. **Gorde** Ctrl+S teklekin, `.imaficha` fitxategi batean. Erabiltzen dituen proiektuen kopia bat darama barruan, eta inoiz ez ikasle baten izena.
6. **Sortu kopiak** Ctrl+P teklekin: ikusi «Talde baten fitxak sortu».

Materiala gordetako proiektu bat izan daiteke, liburutegiko bat, edo une horretan sortzen den grafiko bat, figura bat edo grafiko estatistiko bat. Grafiko bakoitza bere orrialdean doa, bere enuntziatuaren ondoren, ariketaren zenbakia izkina batean duela. Paper mikrokapsulatuan, enuntziatuak eta grafikoak orrialdea partekatzen dute, kabitzen badira.

Enuntziatuaren orrialdeak marrazkia irakurtzeko behar dena bakarrik esaten du: eskala, lerroak eta gakoak. Funtzio baten azterketa eta figura baten neurriak erantzunen bertsioan doaz, erantzuna ez emateko.

![Fitxen editorea. Goian, goiburua: Funtzio koadratikoak izenburua, Matematika irakasgaia, DBH 3 maila, data, braille taula eta papera. Azpian, bi ariketako zerrenda: lehena, ardatz hutsekin eta erantzuteko 2 lerrorekin; bigarrena, erantzuteko 3 lerrorekin. Gero, Gehitu, Editatu, Ezabatu, Igo, Jaitsi, Aurrebista eta Sortu botoiak.](manual/capturas/eu/ficha.png)

### Txantiloiak eta ezkutuko zatiak
«Zerekin lan egiten den» zerrendan, material baten ordez txantiloi huts bat aukera daiteke:

| Txantiloia | Zer darama |
|---|---|
| Ardatz hutsak | Ardatzak beren markekin, idazten den tartearekin, gainean marrazteko |
| Puntu-sareta | Puntu bat sareko 4 puntuan behin (8 mm 2,0 mm-ra), ardatzekin edo gabe |
| Lotzeko puntuak | Idazten diren puntuak, lerroko bat (`2; 3`). 2,5 mm-ra zenbakia ondoan daramate; beste distantzietan, enuntziatuak zerrenda ordenan ematen du. Lotzen dituzten lerroak erantzunen bertsioan bakarrik agertzen dira |

Osatu gabeko marrazki bat emateko, ezkutatu zati bat ikasleari. Grafiko batean, «Funtzioak» urratsean, erabili «Ezkutatu edo erakutsi ikasleari». Figura batean, markatu «Ezkutuan fitxen ikaslearen bertsioan» elementua gehitzean edo editatzean. Ezkutukoa ez da ikaslearen fitxan marrazten, baina bai erantzunen bertsioan, beste lerro-estilo batekin, libre geratzen bada. Fitxetatik kanpo gainerako guztia bezala marrazten da.

### Aldaerak: datu desberdinak ikasle bakoitzarentzat
Grafiko edo figura bat duten ariketek ikasle batetik bestera aldatzen diren datuak eraman ditzakete.

1. Materiala aukeratuta dagoela, sakatu «Aldaerak».
2. Gehitu datu bat: izena, adibidez `a`, eta zein baliotatik, zeinetara eta zer urratsekin; edo puntu eta komaz bereizitako balioen zerrenda bat. Markatu «Ezin izan dadila 0 izan», behar bada.
3. Aldatu datu hori doan proiektuaren eremuak: idatzi `{a}` zenbakiaren ordez. `{a}` enuntziatuan eta soluzioan ere idatz daiteke.
4. Grafiko bat bada, diskriminatzailea 0 baino handiagoa izatea edo erroak osoak izatea eska daiteke.
5. Sakatu «Probatu» adibide bat ikusteko.

Ikasle berek beti datu berak jasotzen dituzte fitxa beretik; beraz, berriro inprima daiteke. Ariketen ordena aldatuz gero, datuak aldatzen dira. Bi ikasle kasualitatez bat etor daitezke. Erantzunen bertsio bakoitzak bere ikaslearen datuak eta azterketa edo neurriak kalkulatuta daramatza. Ezin dira aldaerak erabili proiektuak eskuz editatutako puntuak baditu.

### Talde baten fitxak sortu
1. Editorean, sakatu Ctrl+P eta aukeratu «Norentzat:» zerrendan ikasle bat, talde bat edo bat ere ez.
2. Aukeratu bertsioa: ikaslearena, erantzunena edo biak. Biekin, lehenengo fitxa guztiak ateratzen dira eta gero erantzun guztiak.
3. Sakatu «Prestatu eta zenbatu orriak». Programak kopia bat egiten du ikasle bakoitzarentzat, haren izenarekin, taularekin eta profilarekin, eta zenbat orri diren esaten du. Kopia batek huts egiten badu, esaten du eta gainerakoekin jarraitzen du.
4. Sakatu «Inprimatu dena», edo aukeratu formatua eta karpeta eta sakatu «Esportatu karpetara»: kopia bakoitzeko fitxategi bat gordetzen da, ikaslearen izenarekin.

Tintazko kopia baterako, aukeratu `.pdf` formatua. Fitxak oraindik ez dira paperean egiaztatu: inprimatu bat talde oso batenak egin aurretik.

## Ikastetxeko liburutegia
Liburutegia hainbat irakaslek partekatzen dituzten lanen karpeta bat da. Ordenagailu honetan edo ikastetxeko sarean egon daiteke. Ez da zerbitzaririk ez beste programarik behar.

### Karpeta partekatua prestatu
1. Eskatu sarea administratzen duenari karpeta partekatu bat, adibidez `\\servidor\braille\biblioteca`. Lanak gorde behar dituenak irakurtzeko, sortzeko, aldatzeko eta ezabatzeko baimena behar du; kontsultatu bakarrik egingo dituenak, irakurtzeko baimena.
2. Ordenagailu bakoitzean, ireki «Liburutegiaren hobespenak», Ikasgela menuan. Idatzi karpetaren bide-izena edo aukeratu «Arakatu» botoiarekin.
3. Sakatu «Probatu sarbidea». Programak esaten du karpeta irakur eta idatz daitekeen, eta zenbat sarrera dituen.
4. Idatzi zure izena gainerako irakasleek ikustea nahi duzun bezala, eta onartu.

- **Erabili karpeta bera ordenagailu guztietan** eta ez aldatu eskuz barruan dagoena.
- **Irakurtzeko baimen hutsarekin** bilatu, ireki eta inprima daiteke, baina ez gorde ezta ezabatu ere.
- **Bide-izena ezin da oso luzea izan**: kabitzen ez bada, programak esaten du.
- **Egin karpetaren segurtasun-kopiak**, ikastetxeko beste edozeinenak bezala.
- **Sarea eteten bada** leihoa irekita dagoela, irakurritako azken zerrendan bilatzen jarrai daiteke, baina ezin dira lanak ireki.

### Lan bat gorde
Ctrl+Alt+G teklek zauden leihoko lana liburutegian gordetzen dute: irudia, dokumentua, grafikoa, figura, grafiko estatistikoa edo fitxa. Izenburua, taula eta irakurgarritasuna jarrita datoz. Gehitu deskribapena, irakasgaia, maila, gaia eta etiketak: gero aurkitzeko balio dute.

Gordetzeak ez du inoiz lehendik zegoena aldatzen: lana liburutegitik «Bikoiztu eta editatu» aukerarekin atera bazen, bertsio berri baten eta aparteko lan baten artean aukeratzen da. Zerrendak azken bertsioa bakarrik erakusten du.

Fitxa batetik eredua gordetzen da, ikaslerik gabe. Baina **gainerako irakasleek zuk idatzitakoa irakurtzen dute**: ez jarri ikasleen izenik izenburuetan, deskribapenetan, etiketetan ezta enuntziatuetan ere. Gauza bera irudietarako eta dokumentuetarako.

### Lan bat bilatu eta erabili
«Liburutegia» aukerak (Ctrl+Alt+B) bilaketa-leihoa irekitzen du. Idatzi «Bilatu» eremuan: berdin dio azentu-markekin edo gabe, eta hitz bakoitzaren hasiera nahikoa da. Irakasgaiaren, mailaren, gaiaren, etiketaren, hizkuntzaren eta profilaren arabera ere iragaz daiteke. Programak zenbat emaitza dauden esaten du.

| Agindua | Zer egiten duen |
|---|---|
| Ireki kopia (Sartu) | Kopia bat irekitzen du. Hura aldatzeak ez du liburutegia aldatzen |
| Erabili fitxan | Lana ariketa baten material gisa jartzen du, fitxa berri batean edo irekita dagoen batean |
| Inprimatu | Ireki gabe inprimatzen du |
| Bikoiztu eta editatu | Kopia bat irekitzen du; Ctrl+Alt+G teklekin gordetzean, hurrengo bertsioa izan daiteke |
| Ezabatu (Supr) | Ikastetxe osoarentzat kentzen du, berretsi ondoren. Beste pertsona batek gorde bazuen, ohartarazten du |

Ezabatutakoa liburutegiaren `_papelera` karpetara pasatzen da, aurreko bertsioekin, eta 30 egunera desagertzen da. Programak ez du berreskuratzeko agindurik: abisatu lehenago karpeta administratzen duenari.

Zerrenda minuturo eguneratzen da; F5 teklarekin, unean bertan.

![Liburutegia leihoa. Goian, Bilatu eremua eta Irakasgaia, Maila, Gaia, Etiketa, Hizkuntza, Irakurlearen profila eta Ordena zerrendak. Erdian, emaitzak: hiru lan, bakoitza bere izenburuarekin, irakasgaiarekin, mailarekin, profilarekin, egilearekin eta datarekin. Azpian, aukeratutakoaren xehetasunak eta miniatura, eta irekitzeko, erabiltzeko, inprimatzeko, bikoizteko, ezabatzeko, esportatzeko eta inportatzeko botoiak.](manual/capturas/eu/biblioteca.png)

### Beste ikastetxe batzuekin partekatu
«Esportatu paketea» aukerak aukeratutako lana edo bilaketaren emaitza guztiak `.imabiblio` fitxategi batean gordetzen ditu. «Inportatu paketea» aukerak beste ikastetxe batekoak gehitzen ditu. Lehendik zeudenak ez dira aldatzen, eta programak zein diren esaten du. Paketeak lan bakoitza gorde zuenaren izena ere badarama.

## Inprimaketa-erregistroa
«Inprimaketa-erregistroa» aukerak (Ctrl+Alt+R, Ikasgela menuan) esaten du zer inprimatu den, norentzat eta zenbat orri. Inprimagailura egindako bidalketa bakoitza eta gordetzen den `.prn` edo `.ibe` fitxategi bakoitza bakarrik idazten da, baita sortenak, fitxenak eta agindu-lerrokoak ere. Ez dira idazten proba-orrialdeak, ezta kalibraziokoa ere.

1. **Iragazi** daten, inprimagailuaren, ikaslearen, taldearen edo irakasgaiaren arabera. Programak irakurtzen du zenbat ohar eta orri dauden.
2. **Ikusi guztizkoak** hilabeteka, taldeka eta irakasgaika «Guztizkoak» fitxan (Ctrl+Tab). Gordetako fitxategiek ere zenbatzen dute; laburpenak esaten du orri horietatik zenbat ez ziren inprimatu.
3. **Berrinprimatu** Sartu teklarekin edo «Berrinprimatu» botoiarekin. Gauza bera ateratzen da zehazki, proiektua aldatu bada ere. Bidali aurretik laburpen bat irakurtzen da eta inprimagailua alda daiteke.
4. **Ireki proiektua**, lana atera zen hura, «Ireki jatorrizko proiektua» botoiarekin, gorde bazen eta bere lekuan jarraitzen badu.
5. **Esportatu zerrenda** Excelera edo CSVra. Izenik gabe proposatzen da: ikasleak eta irakasleak kode batekin ateratzen dira, eta bide-izenak eta ikasleen izenak dituzten izenburuak ezkutatzen dira. Berrikusi fitxategia partekatu aurretik.

![Inprimaketa-erregistroa leihoa. Goian, iragazkiak: Aldia, Inprimagailua, Noiztik, Noiz arte, Ikaslea, Taldea eta Irakasgaia. Inprimaketak fitxan, hiru ohar beren datarekin, orduarekin, izenburuarekin, hartzailearekin eta orriekin. Azpian, Berrinprimatu, Ireki jatorrizko proiektua, Esportatu zerrenda eta Hobespenak botoiak, eta orrien laburpena.](manual/capturas/eu/registro.png)

### Zenbat denbora gordetzen den
Erregistroaren «Hobespenak» atalean aukeratzen da:
- **Kopia zehatza gordetzea** inprimatzen denarena. Markatuta dago. Hori gabe ezin da erregistrotik berrinprimatu. Kentzeak ez ditu lehendik dauden kopiak ezabatzen.
- **Aurreko ikasturteetakoa ezabatzea** ikasturte bakoitza hastean, irailaren 1ean. Markatuta dago. Kenduz gero, aukeratu zenbat hilabete gordetzen den.
- **Zaharra orain ezabatzea**, itxaron gabe.

Zaharra programa irekitzean ezabatzen da, eta egoera-barrak esaten du.

## Irisgarritasuna menua
«Itxura» aukerak programaren itxura aldatzen du. Aldaketak berehala ikusten dira; Onartu botoiak gordetzen ditu, Utzi botoiak desegiten ditu eta Leheneratu botoiak hasierakoetara itzultzen du.

- **Gaia**: sistemarena, argia, iluna edo kontraste handiko bi.
- **Letra**: mota eta tamaina, %100etik %300era.
- **Fokua**: kontrol aktiboa inguratzen duen markoaren lodiera, estiloa eta kolorea.
- **Puntuen ikuspegia**: puntuaren tamaina; puntuen, atzealdeko irudiaren, kurtsorearen eta hautapenaren kolorea; eta irudiaren opakotasuna.
- **Editorearen iragarpenak**: zehatzak edo laburrak.

Elkarrizketa-koadroak ohartarazten du bi kolore gaizki bereizten badira. Windows-ek kontraste handia aktibatuta badu, haren koloreak erabiltzen dira eta ez programarenak. Argitik ilunera aldatzean, menuak eta korritze-barrak programa berrabiaraztean aldatzen dira. Menuen letra-tamaina Windows-ek erabakitzen du.

![Itxura elkarrizketa-koadroa. Ezkerrean, aukerak: gai argia, %100eko letra-tamaina, sistemaren letra mota, fokuaren lodiera 3, estilo jarraitua; fokuaren, puntuen, atzealdeko irudiaren, kurtsorearen eta hautapenaren koloreak; opakotasuna 100 eta iragarpen zehatzak. Eskuinean, aurrebista bat: fokua duen botoi bat, zerrenda bat eta puntu batzuk kurtsorearekin eta hautapenarekin. Behean, Leheneratu, Onartu eta Utzi.](manual/capturas/eu/apariencia.png)

## Hizkuntzak
Irisgarritasuna menuan, «Hizkuntza» aukerak hiru zerrenda ditu:
- **Interfazearen hizkuntza**: menuak, elkarrizketa-koadroak eta oharrak. «Windows-ena» aukerak Windows-en hizkuntzari jarraitzen dio lauetako bat bada; bestela, gaztelania. Berrabiaraztean aldatzen da: programak orain berrabiarazi nahi den galdetzen du.
- **Inprimatzen diren testuen hizkuntza**: grafiko baten azterketa, figura edo grafiko baten deskribapena eta marrazki bati laguntzen dioten gainerako testuak. «Braille taularena» aukerak lan bakoitzean aukeratutako taularen hizkuntza erabiltzen du. Testu-ezagutzaren hizkuntza ere bada.
- **Lan berrietarako braille taula**: hastean proposatzen dena.

Hirurak gogoratu egiten dira. Kontsolako aginduak gaztelaniaz jarraitzen dute eta haien testuek `--tabla` aukeraren hizkuntza erabiltzen dute. Gauza batzuk beti gaztelaniaz daude: dokumentuetako «Figura n.», marrazkien legendak eta proba-orrialdeak.

Katalanerako, euskararako eta galizierarako itzulpenak jatorrizko hiztunek berrikusteke daude. Kate bat itzulita ez badago, gaztelaniaz ateratzen da.

![Hizkuntza elkarrizketa-koadroa hiru zerrendarekin: Interfazearen hizkuntza (Euskara), Inprimatzen diren testuen hizkuntza (Braille taularena) eta Lan berrietarako braille taula (Gaztelania), eta Onartu eta Utzi botoiak.](manual/capturas/eu/idioma.png)

## Lasterbideak
### Leiho osoan
| Teklak | Ekintza |
|---|---|
| Ctrl+O | Ireki irudia |
| Ctrl+Maius+O | Kargatu dokumentua |
| Ctrl+Maius+P | Ireki proiektua |
| Ctrl+S | Gorde proiektua |
| Ctrl+Maius+S | Gorde proiektua honela |
| F5 | Bihurtu dokumentua |
| Esc | Dokumentu bateko irudi batean, itzuli dokumentura |
| Ctrl+Maius+X | Esportatu irudia edo dokumentua (`.ibe`, `.brf` edo `.bra`) |
| Ctrl+Maius+E | Esportatu tintazko kopia |
| Ctrl+B | Bihurtu sortaka |
| Ctrl+P | Inprimatu |
| Ctrl+T | Testu-tratamendua |
| Ctrl+M | Grafiko berria |
| Ctrl+Maius+M | Figura berria |
| Ctrl+Alt+M | Grafiko estatistiko berria |
| Ctrl+Alt+A | Ikasleak |
| Ctrl+Alt+F | Fitxa berria |
| Ctrl+Alt+B | Liburutegia |
| Ctrl+Alt+G | Gorde liburutegian |
| Ctrl+Alt+R | Inprimaketa-erregistroa |
| Ctrl+L | Ikusi braille lerroan |
| Ctrl+Maius+T | Eraman marrazkia ukimen-pantailara |
| F2, Maius+F2 | Berrikuspenaren hurrengo edo aurreko aurkikuntza |
| Ctrl+H | Banatu hainbat orritan |
| Ctrl+OrriBehera, Ctrl+OrriGora | Hurrengo edo aurreko orria |
| Ctrl+Q | Irten |
| F1 | Ireki eskuliburua |
| Ctrl+Z | Desegin |
| Ctrl+Y | Berregin |
| Ctrl+Supr | Ezabatu kurtsoreari lotutako trazua |
| Ctrl+E | Irakurri 3 bider 3 puntuko ingurunea |
| F8 | Hurbildu ikuspegia |
| F7 | Urrundu ikuspegia |
| F9 | Doitu ikuspegia leihora |
| Ctrl+Plus | Letra handiagoa |
| Ctrl+Minus | Letra txikiagoa |
| Ctrl+0 | Letra-tamaina normala |
| Ctrl+1 | Erakutsi edo ezkutatu irudia |
| Ctrl+2 | Erakutsi edo ezkutatu puntuak |
| F6 | Hurrengo panela |
| Maius+F6 | Aurreko panela |

Kalibrazio-orrialdea eta paper mikrokapsulaturako esportazioa Fitxategia menuan daude. Puntu isolatuak ezabatzea eta saguaren moduak Edizioa menuan daude. Koloreak, letra eta fokuaren adierazlea Irisgarritasuna, Itxura atalean aldatzen dira.

### Etiketen, eskualdeen, inportatutako elementuen eta berrikuspenaren paneletan
| Teklak | Ekintza |
|---|---|
| Sartu etiketen zerrendan | Zuzendu testua |
| Supr etiketen zerrendan | Ezabatu etiketa |
| Sartu eskualdeen zerrendan | Aldatu izena |
| Supr eskualdeen zerrendan | Kendu testura |
| Zuriunea inportatutako elementuen zerrendan | Erakutsi edo ezkutatu |
| Sartu aurkikuntzen zerrendan | Aplikatu proposamena |

### Braille lerroaren leihoan
| Teklak | Ekintza |
|---|---|
| Ctrl+Eskuina, Ctrl+Ezkerra | Hurrengo edo aurreko blokea |
| Ctrl+Behera, Ctrl+Gora | Jaitsi edo igo 10 lerro |
| Ctrl+W | Itxi leihoa |

### Ukimen-pantailaren leihoan
| Teklak | Ekintza |
|---|---|
| Ctrl+Plus, Ctrl+Minus | Hurbildu edo urrundu |
| Alt+geziak | Mugitu ikuspegia |
| Ctrl+Maius+C | Erdiratu kurtsorean |
| Ctrl+I | Entzun zein zati ikusten den |
| Ctrl+Maius+X | Esportatu |
| Ctrl+W | Itxi leihoa |

### Testu-tratamenduan
| Teklak | Ekintza |
|---|---|
| Ctrl+O | Ireki testu bat edo braillea |
| Ctrl+S | Gorde tintazko testua |
| Ctrl+Maius+S | Gorde testua honela |
| Ctrl+Maius+X | Esportatu braillea |
| Ctrl+Maius+E | Esportatu tintazko kopia |
| Ctrl+P | Inprimatu braillea |
| F5 | Bihurtu |
| Ctrl+Maius+M | Modu matematikoa: uneko lerroaren braillea |
| Ctrl+G | Joan orrialde batera |
| F6 | Aldatu eremuz |
| Ctrl+W | Itxi leihoa |

### Grafiko baten leihoan
| Teklak | Ekintza |
|---|---|
| Ctrl+S | Gorde proiektua |
| Ctrl+Maius+S | Gorde proiektua honela |
| Ctrl+Alt+G | Gorde liburutegian |
| Ctrl+Maius+X | Esportatu azterketa eta grafikoa |
| Ctrl+Maius+E | Esportatu tintazko kopia |
| Ctrl+P | Inprimatu azterketa eta grafikoa |
| F8 | Sartu arakatze moduan edo irten hartatik |
| Ctrl+I | Errepikatu iragarpena |
| Ctrl+R | Irakurri azterketaren laburpena |
| F9 | Entzun funtzio aktiboaren ekorketa |
| Maius+F9 | Entzun funtzio guztien ekorketa |
| Esc | Gelditu soinua |
| Ctrl+L | Ikusi braille lerroan |
| Ctrl+Maius+T | Eraman marrazkia ukimen-pantailara |
| F2, Maius+F2 | Berrikuspenaren hurrengo edo aurreko aurkikuntza |
| Ctrl+H | Banatu hainbat orritan |
| Ctrl+OrriBehera, Ctrl+OrriGora | Hurrengo edo aurreko orria |
| F6 | Aldatu marrazkiaren eta berrikuspenaren artean |
| Ctrl+F8, Ctrl+F7, Ctrl+F9 | Hurbildu, urrundu eta doitu ikuspegia |
| Ctrl+W | Itxi leihoa |

Leiho nagusiko edizio- eta letra-lasterbideek ere balio dute.

### Figura baten edo grafiko estatistiko baten leihoan
| Teklak | Ekintza |
|---|---|
| Ctrl+S | Gorde proiektua |
| Ctrl+Maius+S | Gorde proiektua honela |
| Ctrl+Alt+G | Gorde liburutegian |
| Ctrl+Maius+X | Esportatu testua eta marrazkia |
| Ctrl+Maius+E | Esportatu tintazko kopia |
| Ctrl+P | Inprimatu testua eta marrazkia |
| Ctrl+L | Ikusi braille lerroan |
| Ctrl+Maius+T | Eraman marrazkia ukimen-pantailara |
| F2, Maius+F2 | Berrikuspenaren hurrengo edo aurreko aurkikuntza |
| Ctrl+H | Banatu hainbat orritan |
| Ctrl+OrriBehera, Ctrl+OrriGora | Hurrengo edo aurreko orria |
| F6 | Aldatu marrazkiaren eta berrikuspenaren artean |
| F8, F7, F9 | Hurbildu, urrundu eta doitu ikuspegia |
| Ctrl+W | Itxi leihoa |

Leiho nagusiko edizio- eta letra-lasterbideek ere balio dute.

### Fitxa baten leihoan
| Teklak | Ekintza |
|---|---|
| Ctrl+S | Gorde fitxa |
| Ctrl+Maius+S | Gorde fitxa honela |
| Ctrl+Alt+G | Gorde liburutegian |
| Sartu ariketen zerrendan | Editatu ariketa |
| Supr ariketen zerrendan | Ezabatu ariketa |
| Alt+Gora, Alt+Behera ariketen zerrendan | Igo edo jaitsi ariketa |
| F5 | Aurrebista |
| Ctrl+OrriBehera, Ctrl+OrriGora aurrebistan | Hurrengo edo aurreko orrialdea |
| Ctrl+P | Sortu, inprimatu edo esportatu |
| Ctrl+W | Itxi leihoa |

### Liburutegian eta inprimaketa-erregistroan
| Teklak | Ekintza |
|---|---|
| Sartu zerrendan | Liburutegian, ireki kopia bat; erregistroan, berrinprimatu |
| Supr liburutegiaren zerrendan | Ezabatu lana |
| Ctrl+Tab erregistroan | Aldatu inprimaketen eta guztizkoen artean |
| F5 | Eguneratu zerrenda |
| Ctrl+W | Itxi leihoa |

### Grafiko baten arakatze moduan
| Teklak | Ekintza |
|---|---|
| Ezkerra, Eskuina | Mugitu x urrats bat |
| Ctrl+Ezkerra, Ctrl+Eskuina | Joan aurreko edo hurrengo puntu nabarmenera |
| Gora, Behera | Aldatu funtzioz |
| Hasiera, Amaiera | Joan leihoaren muturretara |
| Esc | Irten modutik |

### Puntuen ikuspegian
| Teklak | Ekintza |
|---|---|
| Geziak | Mugitu kurtsorea puntu bat |
| Ctrl+gezia | Jauzi norabide horretako hurrengo puntura |
| Hasiera, Amaiera | Joan errenkadaren hasierara edo amaierara |
| Maius+gezia, Maius+Hasiera, Maius+Amaiera | Zabaldu hautapena |
| Esc | Kendu hautapena |
| Zuriunea | Jarri edo kendu puntua |
| Supr | Ezabatu hautapena edo, ez badago, puntua |
| Maius+F10 edo Menu tekla | Testuinguru-menua |

Saguarekin hiru modu daude: hautapena, arkatza (klik batek puntu bat jartzen edo kentzen du) eta borragoma (arrastatu egiten da).

## Zein distantzia aukeratu
- **2,0 mm**: aukera lehenetsia eta hasteko onena.
- **1,6 mm**: xehetasun gehiago eta lerro jarraituagoak. Erabili marrazki txikietan edo kurba askorekin.
- **2,5 mm**: puntu bananduagoak eta xehetasun gutxiago. Erabili figura handi eta sinpleetan, eta etiketak edo hainbat funtzio daudenean: letra-gakoak dituen bakarra da.

Hurbilegi dauden lerroen oharrak badaude, trazuak nahas daitezke ukimenean. Desaktibatu bi lerroetako bat, jaitsi puntuen arteko distantzia edo erabili A3.

## Zein iragazki aukeratu
| Aurrezarpena | Zertarako den |
|---|---|
| Lerro-marrazkia | Trazuzko marrazkiak; lehenetsia da |
| Diagrama | Ordenagailuz egindako eskema garbiak |
| Mapa | Betegarria edo atzealde irregularra duten figurak: ingeradei jarraitzen die |
| Argazkia | Argazkiak; ia beti lerroak kendu behar dira gero |

Abiatu aurrezarpen batetik eta aldatu gauza bakar bat aldi bakoitzean:
- **Orbanak edo marratxoak ateratzen dira**: igo gutxieneko luzera edo leuntzea.
- **Lerro laburrak falta dira**: jaitsi gutxieneko luzera.
- **Lerro argiak falta dira**: jaitsi gutxieneko kontrastea edo probatu atalase moldagarria.
- **Atzealdeko zarata ateratzen da**: igo gutxieneko kontrastea.
- **Trazu bakoitza bikoitza ateratzen da**: erabili «trazuak» modua, ez «ertzak».
- **Figura beteak marra gisa ateratzen dira**: erabili «ertzak» modua.
- **Ez da ezer ateratzen edo alderantziz ateratzen da**: aldatu «Alderantzikatu koloreak».
- **Kurbak izkinekin ateratzen dira**: jaitsi sinplifikazioaren tolerantzia.
- **Silueta bakarrik interesatzen da**: Egoera atalean, aukeratu kanpoko ingeradak bakarrik.

## Inprimagailu-ereduak
Inprimatzeko elkarrizketa-koadroak «Inprimagailuaren eredua» du. Windows-eko ilara bakoitzak bere eredua gogoratzen du.

| Eredua | Egoera | Papera |
|---|---|---|
| Everest-D V5 | Probatua | Orri solteak |
| Basic-D V5 | Esperimentala | Paper jarraitua |
| FanFold-D V5 | Esperimentala | Paper jarraitua |
| BrailleBox V5 | Esperimentala | A4 horizontala bakarrik |

«Esperimentala» esan nahi du datuak Index-en dokumentaziotik datozela, baina inork ez duela paperean probatu programa honekin: inprimatu lehenago kalibrazio-orrialdea. Eredua aldatzean, elkarrizketa-koadroak egiaztatzen du papera balio zaion eta ohartarazten du ez bada.

«Testuaren koadernaketa» aukerak testu-orrialdeak bi aldeetan nola ateratzen diren aukeratzen du:
- **Orri solteak**: eredu guztiak.
- **Z tolestura**: Basic-D eta FanFold-D.
- **Koadernoa**: Everest-D eta BrailleBox. Inprimagailuak orrialdeak ordenatzen dituela suposatzen da, orriak erditik tolesteko; orri bakoitzak orrialdearen zabalera bider haren luzeraren bikoitza neurtzen du.

Grafikoak eta marrazkiak beti orri solteetan doaz. Z tolestura eta koadernoa ez dira inongo eredutan probatu. Esportatutako `.ibe` fitxategiak eta `imprimir` aginduak orri solteak erabiltzen dituzte.

![Inprimatzeko elkarrizketa-koadroa. Goian, laburpena: irakurgarritasuna 70, 2 errorerekin, Everest-D V5 inprimagailua, A4 paper bertikala eta 2 orrialde 2 orritan. Azpian, Berrikusi irakurgarritasuna botoia, Norentzat zerrenda (bat ere ez), Bi aldeetan eta Orrialdeak zenbakitu kontrol-laukiak, Inprimagailuaren eredua (Everest-D V5), Testuaren koadernaketa (Orri solteak) eta Bidaltzeko bidea (.prn fitxategia) zerrendak, erabiltzen ez diren eremuak desaktibatuta, eta Bidali eta Utzi botoiak.](manual/capturas/eu/imprimir.png)

## Kalibrazioa
Egin lehen aldian eta papera aldatzen den bakoitzean.

1. Aukeratu papera eta distantzia, eta jarri paper hori bera inprimagailuan.
2. Ireki Fitxategia menua, «Inprimatu kalibrazio-orrialdea», eta bidali.
3. Egiaztatu orria: marko bat ertzean, bi erregela 10 puntuz behin marka batekin eta F letra bat.

| Zer egiaztatu | Emaitza zuzena |
|---|---|
| Markoa | Lau aldeak osorik ukitzen dira |
| F letra | Zuzen irakurtzen da, ez biratuta ez ispiluan |
| Bi marka jarraituren artean | 16 mm 1,6-n; 20 mm 2,0-n; 25 mm 2,5-n |

Neurtu ere ezkerreko ertzetik eta goikotik lehen puntura dagoen distantzia: tintazko kopia gainjartzeko balio dute. Inprimagailu-ereduaren arabera gordetzen dira.

- **Markoaren alde bat falta da**: egiaztatu paperaren tamaina eta orientazioa inprimagailuan. Ondo badaude, igo marjina.
- **Neurriak ez datoz bat**: idatzi aukeratutako distantzia eta neurtutakoa. Programak ez ditu bakarrik zuzentzen; protokoloa berrikusi behar da.
- **Marrazkia deszentratuta dago**: doitu paperaren posizioa edo marjinak inprimagailuan.

## Inprimatzeko arazoak
- **Inprimagailua ez da zerrendan agertzen**: instalatu haren Index kontrolatzailea Windows-en eta ireki berriro elkarrizketa-koadroa.
- **Windows-ek lana onartzen du, baina ez da ezer ateratzen**: egiaztatu inprimagailua piztuta, linean eta paperarekin dagoela, eta ilara ez dagoela pausatuta.
- **Letrak edo ikurrak ateratzen dira marrazkiaren ordez**: lana beste inprimagailu batera iritsi da edo testu gisa prozesatu da. Aukeratu Index-en ilara.
- **Sarean ez du erantzuten edo konexioa baztertzen du**: egiaztatu helbidea eta ataka inprimagailuan. Programak 9100 proposatzen du.
- **Marrazkia moztuta ateratzen da**: inprimagailuaren papera ez da programan aukeratutakoa. Programak ezin du lanetik aldatu.
- **Puntuak ahulak dira**: igo puntu bakoitzeko kolpeak 2ra edo 3ra. Denbora gehiago behar du eta paper mehea zula dezake.

## Zerbaitek huts egiten badu
Programak azaltzen du zer gertatu den eta zer egin daitekeen. Xehetasun teknikoak `%APPDATA%\ImaBraille\registro.txt` fitxategian geratzen dira; fitxategi- eta karpeta-izenak izan ditzake. Ez da inprimaketa-erregistroa. Aukerak `configuracion.json` fitxategian daude, karpeta berean: programa itxita dagoela ezabatzen bada, hasierakoak itzultzen dira.

## Agindu-lerrotik
Programaren karpetan (aginduak eta haien aukerak gaztelaniaz daude):
```powershell
.\imabraille-consola.exe convertir dibujo.png --preajuste dibujo --papel A4 --distancia 2.0 --salida marrazkia.prn
.\imabraille-consola.exe convertir mapa.svg --papel A3 --distancia 2.5 --salida mapa.prn
.\imabraille-consola.exe convertir apunteak.docx --tabla euskera --papel A4 --salida apunteak.ibe
.\imabraille-consola.exe lote "C:\Apunteak" --formato ibe --salida "C:\Apunteak\braille"
.\imabraille-consola.exe lote "C:\Apunteak" --formato pdf --salida "C:\Apunteak\tinta"
.\imabraille-consola.exe lote "C:\Apunteak" --formato micro --salida "C:\Apunteak\micro"
.\imabraille-consola.exe grafica "x^3-3x" --rango -3 3 -5 5 --salida kubikoa.ibe --tinta kubikoa.png
.\imabraille-consola.exe grafica "x^2-4" --salida parabola.ibe --pantalla pines.png
.\imabraille-consola.exe grafica "x^2 si x<0" "x+1 si x>=0" --salida zatika.ibe
.\imabraille-consola.exe calibrar --papel A4 --distancia 2.0 --salida kalibrazioa.prn
.\imabraille-consola.exe prueba-mixta --salida mixta.ibe
.\imabraille-consola.exe prueba-claves --salida gakoak.ibe
.\imabraille-consola.exe prueba-doble-cara --salida bikoitza.ibe
.\imabraille-consola.exe prueba-cmu --salida cmu.ibe
.\imabraille-consola.exe prueba-hojas --salida orriak.ibe
.\imabraille-consola.exe prueba-microcapsulado --salida micro.pdf
.\imabraille-consola.exe impresoras
.\imabraille-consola.exe imprimir marrazkia.prn --cola "Inprimagailuaren izena"
```
`grafica` aginduan, tarte bakoitza komatxo artean doa bere baldintzarekin: `x<0`, `x>=2` edo `0<=x<2`. `--rango` gabe, leihoa bakarrik aukeratzen da.

`grafica` aginduan, `--pantalla` aukerak, gainera, pin bakoitzeko pixel bateko PNG bat gordetzen du ukimen-pantailarako. `--aparato` aukerak modeloa hautatzen du: `dot_pad_320` (adierazten ez bada) edo `monarch`.

`lote` aginduan, `--subcarpetas` aukerak azpikarpetak sartzen ditu. `.ggb` fitxategiak `lote` aginduarekin bakarrik bihurtzen dira, ez `convertir` aginduarekin. Ctrl+C teklek bertan behera uzten dute. Irteera-kodea 0 da dena ondo joan bada, 1 fitxategiren batek huts egin badu eta 2 bertan behera utzi bada edo ezin izan bada hasi.

`--salida` aukeraren luzapenak dokumentu edo grafiko baten formatua aukeratzen du: `.ibe`, `.brf` edo `.bra`. Taulak `espanol`, `contraido`, `catalan`, `euskera` eta `gallego` dira. `imprimir` aginduak berrespena eskatzen du bidali aurretik. Agindu bakoitzaren laguntza `--help` aukerarekin eskatzen da.

## Lizentziak
ImaBraille-k liblouis 3.40.0 erabiltzen du itzultzeko, LGPL 2.1 edo ondorengo lizentzia duen liburutegi librea. Soinuak sounddevice eta PortAudio erabiltzen ditu, eta testu-ezagutzak pywinrt, hirurak MIT lizentziarekin. Kalkulu-orriak openpyxl-ekin irakurtzen dira eta SVG marrazkiak svgelements-ekin, biak MIT lizentziarekin. Tintazko kopiak eta paper mikrokapsulaturako PDFak reportlab erabiltzen dute, BSD lizentziarekin. Formulek MathCAT eta latex2mathml erabiltzen dituzte, biak MIT lizentziarekin. Oharrak eta lizentziak `licencias` karpetan daude.

## Glosarioa
Programak lau hizkuntzetan erabiltzen dituen terminoak. Euskarazko eta galizierazko zutabeak berrikusteke dauden proposamenak dira.

| Gaztelania | Katalana | Euskara | Galiziera |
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

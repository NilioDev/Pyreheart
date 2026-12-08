<!-- Copy of the design document (the source of truth lives in the Claude Doc). Snapshot: 2026-12-08, revision 47. The document is written in Dutch because that is the working language between Nilio and Claude. -->

# Pyreheart — Ontwerpdocument

2026-12-08 · Niels

## Start hier

Dit document is de bron van waarheid voor Pyreheart. Een nieuwe sessie begint met deze stappen, in deze volgorde.

1. **Lees dit hele document** voordat je iets bouwt.
2. **Controleer of tcod te installeren is** (`pip install tcod`). Lukt dat niet, meld het direct aan Nilio: zonder tcod kunnen we niet testen en geen screenshots maken.
3. **Zet het project op:** de repo (NilioDev/Pyreheart, nadat de oude repo hernoemd is), dit document als `DESIGN.md`, een korte README (zie hieronder), en het font PxPlus IBM CGA. Nilio levert het fontbestand aan; vraag het opnieuw als het ontbreekt.
4. **Begin aan de eerste taak van mijlpaal 1:** de projectbasis.

**Wat altijd geldt**

- Elk effect en elke kleur wordt getoetst aan de ASCII-regel.
- Er is één actieve mijlpaal; nieuwe ideeën gaan naar de parkeerplaats.
- Nilio kan niet programmeren: leg elke stap uit voor een beginner, in het Nederlands.
- Taalregel: Nilio en Claude praten Nederlands, omdat dat voor Nilio makkelijker communiceert. Alles wat de wereld ziet is Engels: de game zelf, de code, het commentaar in de code, bestandsnamen, commit-berichten, de README en de builds. Als Nilio af en toe Engels schrijft, is dat geen probleem; het product blijft altijd Engels.
- Screenshots bij elke visuele stap, zodat Nilio ook vanaf zijn werk kan meekijken.
- Kleine stappen; pas verder als het vorige getest en goedgekeurd is.
- **Sparren:** vraag actief om sparmomenten met Nilio (zie Werkwijze). Liever een keer te vaak afstemmen dan uit elkaar groeien.
- **Git:** nooit force-pushen en nooit geschiedenis herschrijven. De tak `main` is op GitHub beschermd tegen force-pushes en verwijderen.
- **De repo is openbaar:** er komen geen wachtwoorden, sleutels of andere geheimen in.
- **README (de hoofdpagina op GitHub):** kort, in eenvoudig Engels en niet technisch. Voorlopig alleen de naam, een paar zinnen over het spel, de status en de vermelding van het font (CC BY-SA 4.0, VileR). Pas later uitbreiden.

## Visie en pijlers

Pyreheart is een turn-based ASCII-roguelike met de gameplay van Diablo 2 en Grim Dawn, in een willekeurig gegenereerde, dodelijke wereld die eruitziet als Dwarf Fortress en leeft door licht, weer en effecten. Het is een nieuw project: alleen de naam Pyreheart blijft, de oude lore niet. Lore uit Avarenthia of het oude Pyreheart kan later misschien terugkomen.

**Inspiratie**

Deze games bepalen het gevoel van Pyreheart. Het zijn richtingwijzers, geen lijst met features om over te nemen.

- **Diablo 2 en Grim Dawn:** het hart van de gameplay. Builds, buit, groepen monsters, sub-bazen en bazen.
- **Path of Exile:** diepgang in builds en items, en veel verschillende manieren om een personage te bouwen.
- **Dark Souls en Elden Ring (een vleugje):** gevechten die straffen maar eerlijk zijn, patronen die je leert, en bazen die je onderweg in de open wereld tegenkomt.
- **Skyrim en Morrowind (voor de wereld):** vrij gaan waar je wilt, plekken ontdekken die het waard zijn, dorpen en steden met eigen karakter, facties, en een wereld die je niet aan het handje meeneemt.

**Vaste kernbeslissingen**

- **Echt ASCII.** Dit is het uitgangspunt waar alles aan getoetst wordt (zie de ASCII-regel).
- **Turn-based**, niet real-time.
- **Gameplay zoals Diablo 2 en Grim Dawn:** klassen, buit, groepen monsters.
- **Tactische bazengevechten** met fases en mechanieken.
- **Een dodelijke wereld** die eerlijk blijft: gevaar is altijd te lezen.
- **Willekeurig gegenereerde wereld** met een overwereld in de stijl van Dwarf Fortress, niet die van ADOM. Harde eis: een dichte wereld vol inhoud, nooit een enorme lege wereld.
- **Permadeath is een keuze** die de speler maakt bij het begin van een nieuw spel.
- **Alles in het Engels:** de game zelf, de code en het commentaar in de code.
- **Python en tcod**, zoveel mogelijk in Python.
- **Vaste 16:9-verhouding**, in een venster en op volledig scherm.

## De ASCII-regel

Pyreheart moet echt als ASCII voelen. Elk effect, elke kleur en elke nieuwe grafische feature wordt aan deze vijf regels getoetst voordat het in de game komt.

1. **Alles is een glyph uit het font.** Geen sprites, geen afbeeldingen, geen vormen die geen teken zijn.
2. **Glyphs worden nooit geschaald, gedraaid of vervormd.** Een teken is altijd precies zo groot als een cel. Dus ook geen groeiende of vervagende schadegetallen.
3. **De wereld leeft op het grid.** Speler, monsters, items en terrein staan altijd precies in een cel.
4. **Kleur en licht zijn vrij.** Belichting, kleurverloop, flitsen, dag en nacht en seizoenen: hier zit de grafische meerwaarde.
5. **Particles zijn een uitzondering met grenzen.** Ze zijn zelf glyphs (`·`  `'`  `*`  `,`), leven kort en zijn sfeer, geen gameplay-informatie. Elk particle-effect wordt apart beoordeeld: voelt het nog ASCII?

**Bij twijfel:** eerst een screenshot maken, naast de regels leggen, en pas dan beslissen. Wat niet past, gaat niet in de game.

## Werkwijze

Nilio regisseert en ontwerpt, Claude programmeert. Nilio kan niet programmeren, dus elke stap wordt in begrijpelijke taal uitgelegd.

**Rollen**

- **Nilio:** visie, ontwerpkeuzes, spelen en testen, feedback geven. Beslist over alles wat de speler ziet en voelt.
- **Claude:** code, architectuur, tests, en technische keuzes uitleggen zodat Nilio kan beslissen.

**Afspraken over elke stap**

- Claude legt na elke stap uit **wat** er gemaakt is, **waarom** zo, en **hoe** Nilio het kan testen. Geschreven voor een beginner, zonder onnodig vakjargon.
- **Screenshots bij elke visuele stap**, zodat Nilio ook vanaf het werk kan meekijken en antwoorden zonder de game te draaien.
- **Testen gebeurt deels automatisch:** een bot of script speelt een paar beurten en maakt screenshots, en tests controleren bijvoorbeeld dat dezelfde seed altijd dezelfde wereld geeft.
- **Nilio speelt elke mijlpaal zelf** voordat we verder gaan.
- **Kleine stappen.** Niets nieuws zolang het vorige niet getest en goed bevonden is.

**Code**

- Code en commentaar in helder Engels, met korte uitleg per bestand en per functie wat het doet.
- Een README en een architectuuroverzicht in de repo, zodat elke nieuwe sessie weet hoe alles in elkaar zit.
- Dit ontwerpdocument gaat ook mee de repo in als bron van waarheid.

**Modelkeuze**

- **Opus is het standaardmodel** voor het dagelijkse bouwen: kleine stappen, aanpassingen na feedback, uitleg.
- **Fable voor de zware denkmomenten:** de architectuur aan het begin, het ontwerp van de wereldgenerator, het energiesysteem voor gevechten, de bazengenerator, en elk probleem waar we op vastlopen.
- **Claude meldt een Fable-moment** voordat zo'n taak begint, met één zin waarom. Nilio wisselt dan zelf van model in de chat en na afloop weer terug naar Opus.
- **Bij twijfel Opus**, om het gebruikstegoed te sparen.

**Sparmomenten**

Nilio wil genoeg momenten om samen af te stemmen, zodat we op één lijn blijven. Claude vraagt daar actief om en mag het ook eisen.

- **Aan het begin van elke mijlpaal:** wat gaan we precies bouwen, en wanneer is het af?
- **Aan het eind van elke mijlpaal:** spelen, terugkijken, en de parkeerplaats bespreken.
- **Voor elke keuze die de speler ziet of voelt:** Claude legt de opties voor en kiest niet zelf.
- **Als iets onduidelijk is of tegenstrijdig lijkt:** eerst vragen, dan bouwen.
- **Als Claude merkt dat een verzoek afwijkt van dit document:** benoemen en samen beslissen of het document moet veranderen.

**GitHub en builds, voor een niet-technische regisseur**

- **Claude werkt per stap op een aparte tak** en opent een pull request: een voorstel om de wijzigingen in `main` op te nemen. Claude legt in de chat in het Nederlands uit wat erin zit; de tekst op GitHub is Engels.
- **Nilio keurt goed met één klik op Merge** nadat hij het getest of de screenshots gezien heeft. Zo blijft Nilio de regie houden over wat in de game komt.
- **Builds:** bij elke stap die Nilio moet spelen, levert Claude een AppImage, in de chat en bij elke afgeronde mijlpaal ook als download onder Releases op GitHub.
- **Claude legt bij de eerste keer stap voor stap uit** hoe Nilio een AppImage start op CachyOS.

**Samen leren**

Nilio wil van dit project leren, ook van de technische kant, en later een Python-cursus volgen. Het project is daarom ook lesmateriaal.

- **Bij elke stap een kort "wat je hiervan kunt leren":** het technische idee erachter, in begrijpelijk Nederlands, met een klein stukje van de echte code als voorbeeld.
- **Nieuwe begrippen worden uitgelegd** zodra ze voor het eerst opduiken (bijvoorbeeld een functie, een class, een numpy-array, een seed).
- **De code is geschreven om gelezen te worden:** duidelijke namen, korte functies, en Engels commentaar dat uitlegt *waarom*, niet alleen *wat*.
- **Een leerboek in het Nederlands (later, als Nilio dat wil):** de uitleg uit de chats verzameld in een apart document buiten de repo, als naslag naast een Python-cursus.

## Feature creep bewaken

Nieuwe ideeën zijn welkom, maar ze gaan eerst naar de parkeerplaats, niet direct de game in. Nilio weet dat feature creep een valkuil voor hem is, en Claude mag en moet hem daarop aanspreken.

**Spelregels**

- **Er is altijd één actieve mijlpaal.** Alleen wat in die mijlpaal staat, wordt gebouwd.
- **Een nieuw idee gaat naar de parkeerplaats** (een lijst onderaan dit document of in de repo), met één zin uitleg.
- **De parkeerplaats wordt pas bekeken als een mijlpaal af is.** Dan kiezen we bewust wat in de volgende mijlpaal komt.
- **Claude zegt het hardop** als een verzoek buiten de huidige mijlpaal valt, en stelt voor het te parkeren.
- **Een mijlpaal is pas af** als alles werkt, getest is en Nilio het gespeeld en goedgekeurd heeft.
- **Liever kleiner en af dan groot en half.**

**Parkeerplaats**

- Lore uit Avarenthia of het oude Pyreheart hergebruiken.

- Controllerondersteuning.
- Een dreiging die groeit met de tijd, zodat wachten de wereld somberder maakt.

- Muziek en geluidseffecten: muziek die meebeweegt met bioom, dag en nacht, weer en gevecht, en eigen muziek per fase van een hoofdbaas. Mogelijk met materiaal uit het oude Pyreheart en Nilio's project Klankwerk.

## Technische basis

Pyreheart wordt gebouwd in Python met tcod en numpy, met de spellogica strikt gescheiden van de weergave. Zo kunnen we later zwaardere grafische lagen toevoegen zonder de game opnieuw te schrijven.

**Taal en bibliotheken**

- **Python 3** met **tcod** (console, FOV, pathfinding) en **numpy** (wereldgeneratie, licht en kleur voor het hele scherm tegelijk).
- Grafisch groeipad: eerst puur tcod met consoles en numpy. Daarna eventueel tcods SDL-renderer voor particles. Shaders (moderngl) alleen als het echt nodig is, en altijd binnen de ASCII-regel.

**Font**

- **PxPlus IBM CGA** (8×8, 781 tekens), aangeleverd door Nilio. Vierkante cellen, niet uitgerekt. De Unicode-diagonalen ╱ ╲ ontbreken; daarvoor gebruiken we de gewone / en \\ .

**Schermformaat**

- **Vaste 16:9-verhouding**, in een venster en op volledig scherm.
- **Besloten: een grid van 80 × 45 cellen** (640 × 360 pixels bij 8×8), naar de klassieke 80 kolommen van DOS. Dit schaalt altijd met een hele factor (2× op 720p, 3× op 1080p, 4× op 1440p, 6× op 4K), dus het font blijft overal scherp. Een deel van het grid is de interface.
- Op een breder scherm (zoals een 32:9-monitor) komen er op volledig scherm zwarte balken aan de zijkanten. Het beeld wordt nooit uitgerekt.

**Besturing**

- Spelen met het toetsenbord.
- Menu's ook met de muis.
- Controllerondersteuning later (parkeerplaats).

**Platforms en builds**

- **Doel: Windows, macOS en Linux.** Python en tcod werken op alle drie, dus de code blijft platformonafhankelijk.
- **Nu alleen Linux:** Nilio test op Linux (CachyOS). Windows en macOS komen later.
- **Linux-builds zijn altijd AppImages**, zodat Nilio de game kan starten zonder iets te installeren.

**Architectuur in grote lijnen**

- `worldgen`: maakt de wereld uit een seed. Geen weergave.
- `game`: de spelregels, beurten, entiteiten, weer en tijd. Geen weergave.
- `render`: tekent de toestand van de game in lagen: terrein, licht, weer, effecten, interface.
- `ui`: menu's, panelen, invoer.
- **Headless-modus:** de game kan draaien zonder venster, voor tests en bots, en kan dan screenshots opslaan als PNG.

**Voorbereid op geluid:** de game meldt belangrijke gebeurtenissen (ander bioom, nacht valt, onweer, gevecht begint, faseovergang van een baas) via één centraal systeem. Muziek en geluid kunnen daar later op aansluiten zonder de spellogica te veranderen.

**Testen**

- Automatische tests (pytest), bijvoorbeeld: dezelfde seed geeft altijd dezelfde wereld, rivieren stromen altijd bergafwaarts.
- Een testbot die een aantal beurten speelt en screenshots maakt bij elke visuele stap.
- Git en GitHub vanaf de eerste dag, met kleine, goed omschreven commits.

## Wereldgeneratie

De wereld wordt uit een seed opgebouwd in lagen die op elkaar voortbouwen, zoals in Dwarf Fortress. Daardoor voelt hij logisch en "echt" in plaats van willekeurig.

**Harde eis: een dichte wereld, geen enorme lege wereld.** De grootte van de wereld wordt afgestemd op de hoeveelheid inhoud, niet andersom. Elke regio moet vol zitten met dorpen, gevaar, dungeons en dingen om te ontdekken. Een paar regio's vol leven zijn altijd beter dan veel regio's waar weinig gebeurt. Elke uitbreiding van de wereld wordt hieraan getoetst.

**De lagen, in volgorde**

1. **Hoogte:** bergketens, heuvels, vlaktes en kusten.
2. **Klimaat:** temperatuur uit breedtegraad en hoogte; regenval uit wind en bergen (achter een gebergte kan een woestijn liggen).
3. **Water:** rivieren die bergafwaarts stromen naar meren en zee.
4. **Biomen:** bos, steppe, moeras, toendra, woestijn en meer, afgeleid uit hoogte, temperatuur en regen.
5. **Nederzettingen en wegen:** dorpen en steden op logische plekken (bij rivieren, kusten, grondstoffen), verbonden door wegen.
6. **Geschiedenis (later):** beschavingen die opkomen en ten onder gaan en ruïnes, kerkers en bazenholen achterlaten. Zo heeft elke dungeon een reden om te bestaan. Dit is sfeer en achtergrond; het hoofdverhaal staat vast (zie Spelverloop).

**Twee schaalniveaus**

- **Wereldkaart:** één cel is een regio. Startgrootte 64 × 64 regio's: ongeveer één scherm breed en anderhalf scherm hoog. Instelbaar in de code en bij te stellen na het testen. Voor het langgerekte continent kan een langwerpige kaart beter passen, bijvoorbeeld 48 × 96 regio's (ongeveer even groot); dat beslissen we bij de eerste wereldgeneratie aan de hand van screenshots.
- **Lokale kaart:** 128 × 128 cellen per regio (instelbaar), op volledig detail gegenereerd uit de gegevens van de wereldkaart zodra je in de buurt komt. De lokale kaarten sluiten naadloos op elkaar aan: de camera schuift mee en buurkaarten worden op de achtergrond geladen, zodat je nooit een grens ziet. Monsters, licht, zicht en weer werken over de grenzen heen. Dezelfde seed geeft altijd dezelfde lokale kaart, en een rivier op de wereldkaart loopt ook echt door de lokale kaart.

**Grote locaties over meerdere regio's:** een grote stad of een enorme ruïne mag meerdere regio's beslaan, bijvoorbeeld 2 × 2 regio's (256 × 256 cellen). De wereldgenerator plant zo'n locatie in z'n geheel en reserveert de regio's; elke lokale kaart bouwt daarna zijn eigen stuk uit hetzelfde plan, zodat het naadloos één geheel vormt. Ondergrondse verdiepingen van dungeons zijn aparte lagen en zitten niet vast aan de grootte van een regio.

**Vorm van de wereld (besloten):** één langgerekt continent zoals Westeros, met eilanden langs de kust. Het continent loopt van een warme kant naar een arctisch poolgebied (noord of zuid, willekeurig), waar de laatste act speelt. De biomen volgen de breedtegraad zoals in de echte wereld: hoe dichter bij de pool, hoe kouder, met hoogte en regenval als extra invloed. De generator garandeert dat het poolgebied groot genoeg is voor een hele act.

**Wat de wereldkaart toevoegt (richting)**

- **Oriëntatie:** zonder questmarkers is de kaart hoe je de weg vindt. Je ziet alleen wat je verkend hebt of waar je van gehoord hebt; geruchten zetten plekken op de kaart.
- **Reizen met gevolgen:** één stap is één regio en kost uren. Onderweg kun je overvallen worden, en weer en nacht tellen mee.
- **Een levende wereld op afstand:** wat ver weg is, wordt grof gesimuleerd op wereldkaartniveau. Rondzwervende gevaarlijke monsters, karavanen en weerfronten zie je bewegen.
- **Grenzen en gebieden:** later de regio's van de acts en de gebieden van facties.
- **Het visitekaartje:** hier komt de grafische stijl in de geest van Dwarf Fortress het meest tot zijn recht.

**Regio's voor de acts (later):** de generator verdeelt de wereld in grote regio's, één per act, en garandeert dat het bioom dat elke act nodig heeft voorkomt. Tussen regio's liggen natuurlijke grenzen zoals bergpassen, rivieren en moerassen. De generator wordt vanaf het begin zo gebouwd dat dit later toegevoegd kan worden.

Mijlpaal 1 bouwt alleen lagen 1 tot en met 4 en de wereldkaart. Nederzettingen, lokale kaarten en geschiedenis komen later.

## Overwereld en effecten

De overwereld is het startpunt van het project. Hij moet rijk ogen zoals Dwarf Fortress, en tot leven komen door licht, weer en tijd, binnen de ASCII-regel.

**Weergave van de wereldkaart**

- **Hoogteschaduw in kleur:** hellingen worden lichter of donkerder, zodat bergen en dalen reliëf krijgen.
- **Herkenbare terreinglyphs:** bergen `▲` met sneeuwtoppen, bossen in afwisselende tekens (`♣ ♠ ↑ τ`), golvend water `≈`, wegen en rivieren als doorlopende lijnen.
- **Kleurvariatie per cel:** geen vlakke kleuren maar kleine verschillen, zodat een bos of grasvlakte niet als een egaal blok oogt.

**Les uit de eerste ruwe proef:** losse ruis zonder klimaat en rivieren oogt rommelig. De wereldkaart heeft rust nodig: grote samenhangende gebieden, een beperkt palet per bioom, niet in elke cel een ander teken, en kleur die het meeste werk doet. Referentiebeelden van werelden die Nilio mooi vindt, helpen de richting te bepalen.

**Tijd**

- **Dag en nacht:** het palet verschuift naar warm bij zonsondergang en naar donkerblauw 's nachts. Later lichten steden op in het donker.
- **Seizoenen:** groen, herfstkleuren, sneeuw; rivieren kunnen bevriezen.

**Weer**

- **Regen:** schuine `'` en `|` die met de wind meebewegen.
- **Sneeuw:** dwarrelende `*` en `·`.
- **Mist:** minder contrast en kleur.
- **Onweer:** korte flits over het hele scherm.
- **Wolkenschaduwen** die langzaam over het land drijven, en later weerfronten die zichtbaar over de kaart trekken.

**Animatie in een turn-based game**

- De wereld wacht op de speler, maar het scherm blijft leven: water glinstert, regen valt, wolken drijven. Dit draait op een vaste framerate terwijl de game op invoer wacht.

**Toetsing:** elk effect krijgt een screenshot en wordt naast de ASCII-regel gelegd voordat het blijft.

## Gameplay

De gameplay volgt Diablo 2 en Grim Dawn, vertaald naar beurten. Dit is de richting; de details worden pas uitgewerkt in latere mijlpalen.

**Turn-based met tempo**

- Een **energiesysteem**: snelle acties kosten minder tijd dan zware. Aanvalssnelheid wordt zo een echte stat op items.
- Effecten spelen af tussen de beurten door, zodat gevechten levendig blijven.
- Grote groepen monsters, met AoE-vaardigheden om ze aan te pakken. Positie is belangrijk.

**Klassen en buit**

- **Twee masteries combineren**, zoals in Grim Dawn: de combinatie bepaalt je build.
- **Buit naar rariteit in kleur:** normaal, magisch, zeldzaam, set, uniek. Met affixes zoals in Diablo.
- **Champions en monsters met affixes**, herkenbaar aan kleur of een gloed rond de glyph.

**Een dodelijke, eerlijke wereld**

- **Geen strikte level-scaling:** naast een veilig gebied kan een heel gevaarlijk gebied liggen.
- **Gevaar is altijd te lezen:** waarschuwingen in de wereld (botten, verlaten kampen, NPC's die waarschuwen).
- **Rondzwervende gevaarlijke monsters** op de overwereld, die je ziet aankomen.
- **De nacht is gevaarlijker** en het weer kan zelf een gevaar zijn.

**Permadeath**

- De speler kiest bij het begin van een nieuw spel: **permadeath** (dood is dood) of **doorspelen** na de dood. Wat dat precies kost (een corpse run, verlies van buit of goud) beslissen we later.

**Einde en moeilijkheidsgraden**

- Het spel eindigt als de eindbaas verslagen is, zoals in Diablo.
- Daarna neem je je personage mee naar de **volgende moeilijkheidsgraad**, in een **nieuw gegenereerde wereld**.
- Met permadeath geldt dit alleen voor een personage dat het einde levend haalt.

## Spelverloop (richting, nog niet definitief)

Pyreheart volgt de opbouw van Diablo met acts, maar in een open wereld, zoals Diablo 4 dat doet. Het verhaal staat vast; de wereld en de invulling zijn willekeurig.

**Vast en willekeurig**

- **Vast, door ons geschreven:** het overkoepelende verhaal en de dreiging, een vast aantal acts (bijvoorbeeld 4) met elk een eigen thema en bioom, de hoofdbazen van de acts, en de belangrijkste momenten en personages.
- **Willekeurig, door de engine:** het landschap, waar de actgebieden, dorpen, steden en dungeons liggen, sub-bazen, champions, wereldbazen, geruchten en buit.

**Opbouw van een run**

1. **Begin:** seed kiezen, permadeath of doorspelen kiezen, een personage met een achtergrond maken. De eerste mastery volgt na een paar levels.
2. **Act 1 (vast):** hier leer je het spel, ontmoet je de dreiging en versla je de eerste hoofdbaas.
3. **Middelste acts (vrije volgorde):** na act 1 gaan meerdere wegen open. Elke act heeft een eigen, vaste moeilijkheid die de wereld laat zien met waarschuwingen. Het verhaal van deze acts hangt niet van elkaar af.
4. **Laatste act (vast):** gaat pas open als alle middelste acts af zijn. Hier komen de verhaallijnen samen en wacht de eindbaas. De laatste act speelt altijd in een arctisch gebied bij een van de polen; de generator kiest willekeurig of dat de noord- of de zuidpool is.
5. **Daarna:** het personage gaat mee naar de volgende moeilijkheidsgraad, met hetzelfde verhaal in een nieuw gegenereerde wereld.

**De wereld en de acts**

- **Acts zijn regio's op de wereldkaart**, met natuurlijke grenzen die het verhaal opent: een dichtgesneeuwde pas, een bewaakte brug, een moeras waar je een gids nodig hebt.
- **Binnen een act ben je vrij** om te verkennen in je eigen tempo.
- **Zijgebieden, dungeons en wereldbazen** blijven altijd vrij toegankelijk.
- **Geen questmarkers:** geruchten in herbergen en tekenen in de wereld wijzen de weg, zoals in Morrowind.

## Dungeons (richting)

De wereld bevat dungeons in allerlei soorten. Een eenvoudige versie komt in mijlpaal 4; de rijke versie met geschiedenis en veel variatie volgt later.

- **Soorten:** grotten, crypten, ruïnes, mijnen, torens, sektetempels. Elk met een eigen sfeer, eigen monsters en een eigen kleurpalet.
- **Meerdere verdiepingen:** hoe dieper, hoe gevaarlijker, met een sub-baas of baas onderin.
- **Gegenereerd uit bouwstenen,** net als de bazen. De dungeons van de hoofdbazen van de acts zijn deels met de hand gemaakt, zodat die gevechten goed uitgedacht kunnen worden.
- **Licht is hier het belangrijkst:** donkere gangen, flakkerend vuur, de gloed van spreuken. Dit is waar de grafische effecten het sterkst uitkomen, altijd binnen de ASCII-regel.
- **Een plek in de wereld:** later volgen dungeons uit de wereldgeschiedenis, zodat elke dungeon een reden heeft om te bestaan.

## Bazen

Bazengevechten zijn tactische gevechten: elke baas is een puzzel met fases en mechanieken die je ziet aankomen. MMO's zijn een inspiratie, maar geen strikt voorbeeld; de bazen volgen het tactische ontwerp dat ook moderne games buiten MMO's gebruiken. Turn-based maakt dit juist sterk, omdat de speler tijd heeft om te reageren.

- **Telegraphs:** de cellen die een aanval gaat raken kleuren op, met een aftelling in beurten.
- **Castbalk in beurten:** een grote spreuk duurt een paar beurten en kan onderbroken worden met een stun of silence.
- **Fases bij HP-drempels:** bijvoorbeeld adds bij 70%, de arena verandert bij 40%, enrage bij 15%.
- **Arenamechanieken:** dekking achter pilaren, gevaarlijk terrein dat zich uitbreidt, totems die je eerst moet vernietigen.
- **Enrage-timer in beurten**, zodat eindeloos ontwijken niet werkt.
- **Bazen hebben een plek in de wereld:** de holen van sub-bazen en wereldbazen volgen later uit de wereldgeschiedenis.

**Sub-bazen en lagen van vijanden**

Naast de grote bazen zijn er sub-bazen, zoals de unieke monsters in Diablo 2 en Grim Dawn. Zo zit er tussen een gewoon gevecht en een baas een hele ladder.

1. **Gewone monsters** in groepen.
2. **Champions:** sterkere monsters met affixen, herkenbaar aan kleur of gloed.
3. **Sub-bazen:** unieke monsters met een naam, een eigen gevolg en een of twee mechanieken. Te vinden in dungeons, kampen en op de overwereld.
4. **Wereldbazen:** grote bazen die je in de open wereld tegenkomt, zoals in Elden Ring.
5. **Hoofdbazen:** de grote tactische gevechten met fases, aan het eind van een act. Vast en met de hand ontworpen.

Sub-bazen en wereldbazen worden willekeurig samengesteld, zoals hieronder beschreven.

**Willekeurige bazen**

De hoofdbazen van de acts zijn vast en met de hand ontworpen, zodat het grote gevechten met een uitgedacht verloop worden. Sub-bazen en wereldbazen worden door de engine willekeurig samengesteld uit bouwstenen, zodat er een grote variatie is en gevechten niet gaan vervelen.

- **Basis:** het type wezen (bijvoorbeeld draak, lich, krijgsheer), met eigen glyph, kleur en sterke en zwakke punten.
- **Mechanieken:** een set vaardigheden en telegraphs, gekozen uit een grote pool.
- **Fasesjablonen:** hoe de baas verandert bij HP-drempels.
- **Arena:** het terrein en de arenamechanieken, passend bij het bioom.
- **Affixen en naam:** extra eigenschappen en een gegenereerde naam met titel.
- **Samenhang met de wereld:** de bouwstenen passen bij het bioom, en later bij de wereldgeschiedenis.
- **Altijd eerlijk:** elke combinatie moet leesbaar en te verslaan zijn. Een testbot vecht tegen veel gegenereerde bazen om onmogelijke combinaties op te sporen.

Bazen komen pas na het basisgevecht, in een latere mijlpaal.

## Roadmap

We beginnen met de overwereld en de effecten daar. Mijlpaal 1 is af als Nilio over een gegenereerde wereld kan lopen terwijl dag, nacht, seizoenen en weer zichtbaar veranderen, en alles getest en goedgekeurd is.

**Mijlpaal 1: de overwereld** (actief)

- [ ] **Projectbasis:** repo, venster in 16:9 (venster en volledig scherm), het font, headless-modus met screenshots, eerste tests.
- [ ] **Wereldgeneratie lagen 1 tot en met 4:** hoogte, klimaat, rivieren, biomen, uit een seed.
- [ ] **Weergave van de wereldkaart:** hoogteschaduw, terreinglyphs, kleurvariatie, scrollen over de kaart, een infopaneel voor de cel onder de cursor.
- [ ] **De speler als** **`@`** **op de wereldkaart:** één stap is één beurt, en de tijd loopt mee.
- [ ] **Dag en nacht, en seizoenen.**
- [ ] **Weer:** regen, sneeuw, mist, onweer, wolkenschaduwen.
- [ ] **Toetsing en speelronde door Nilio.**

**Daarna, als voorstel** (volgorde wordt na elke mijlpaal opnieuw bekeken)

2. **Gevechtsproef:** één lokale kaart (bijvoorbeeld een stuk bos), de `@`, een paar soorten monsters, het energiesysteem, gewone aanvallen en een of twee vaardigheden, met licht en effecten. Geen klassen, buit of dorpen. Doel: beantwoorden of het gevecht goed voelt, voordat er veel op gebouwd wordt.
3. Lokale kaarten en nederzettingen: dorpen, steden, wegen.
4. Eenvoudige dungeons, champions en sub-bazen.
5. Personage, klassen en buit.
6. Hoofdbazen met fases.
7. Geschiedenis-simulatie, ruïnes en rijkere dungeons.

## Open vragen

- Vóór de start: Nilio hernoemt de oude Pyreheart-repo, zodat de naam NilioDev/Pyreheart vrij is voor dit project.
- Wat kost doodgaan zonder permadeath precies?
- Definitieve opzet van het spelverloop: te beslissen vóór mijlpaal 2.
- Het verhaal zelf: wat is de dreiging, en wie zijn de hoofdbazen van de acts?
- Hoeveel acts, en hoeveel daarvan in vrije volgorde?

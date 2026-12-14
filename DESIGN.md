<!-- Copy of the design document (the source of truth lives in the Claude Doc). Snapshot: 2026-12-14, revision 221. The document is written in Dutch because that is the working language between Nilio and Claude. -->

# Pyreheart — Ontwerpdocument

Dec 8, 2026 · @Niels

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
5. **Particles zijn een uitzondering met grenzen.** Ze zijn zelf glyphs (`·` `'` `*` `,`), leven kort en zijn sfeer, geen gameplay-informatie. Elk particle-effect wordt apart beoordeeld: voelt het nog ASCII?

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
- **Aan het eind van elke mijlpaal:** spelen, terugkijken, en de parkeerplaats bespreken. Nilio beoordeelt dan ook opnieuw wat er al staat: het tempo van de tijd, de weerseffecten en de wereld. Dingen veranderen, dus wat eerder goed voelde wordt bij elke mijlpaal opnieuw getoetst.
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

* Controllerondersteuning.
* Een dreiging die groeit met de tijd, zodat wachten de wereld somberder maakt.
* Klassen met een eigen invulling van het idee uit Grim Dawn: elk personage begint als een gewoon persoon en groeit door keuzes ergens naartoe (Nilio, 14 december 2026). De druïde is er zeker een van: gedaantes waarin je letter verandert maar wit blijft, natuurmagie die tegel na tegel groeit, en spreuken die putten uit het seizoen en het weer van de wereld. Ook vechten op afstand met boog en werpwapens. Uitgewerkt in films en tekst in het voorstel voor spreuk- en gevechtseffecten (ronde 4); nog niets beslist.
* Stille effecten (ronde 3 van het voorstel spreuk- en gevechtseffecten): buffs, debuffs en geestbeheersing met een klein teken in plaats van een groot effect. Een buff laat de grond onder het figuur ademen, een debuff maakt het teken dof, een geesteffect zet een teken boven het hoofd. Of het te stil of te luid is, beoordelen we verder als alles in het spel zit.
* Onzichtbare effecten en reagerende elementen (ronde 2 van het voorstel spreuk- en gevechtseffecten): hoofdregel "onzichtbaar mag, oneerlijk niet", elk verborgen effect laat een spoor achter; elementen volgen de regels van de wereld (water geleidt, gas brandt, ijs breekt); magie die afhangt van het weer blijft een idee; magie die afhangt van het uur en het seizoen vindt Nilio moeilijk en is twijfelachtig. Nog niets beslist.
* **Spreuk- en gevechtseffecten:** er ligt een [voorstel met films](https://claude.ai/artifact/AXeyxp9e4V4utzJKjDwv9f) (een effectvocabulaire in drie stijlen, tien scholen van magie, telegraphs met aftelling, een castklok, treffers, statuseffecten en dood). Stijl C is gekozen en in mijlpaal 2 gebouwd. De rest van het voorstel (tien scholen van magie, meer statuseffecten) blijft invoer voor later.
* **Weer en seizoenen, voor later:** een tropische storm, hittewaas en nachtvorst, wolken om bergtoppen, een pas die dichtsneeuwt, reistijd in sneeuw, en weer als gevaar dat je ziet aankomen.
* **De delta van de grote junglerivier op de lokale kaart.** Elke wereld heeft één grote rivier die door de jungle naar zee loopt en daar een delta vormt (bedoeld voor de lore). Op de wereldkaart is de delta gewoon het vak waar die rivier de zee bereikt, zonder extra land; de wereld onthoudt waar de delta ligt. De armen, geulen, modderbanken en eilandjes van de delta horen op de lokale kaart, waar daar ruimte voor is.
* **Riviermondingen op de lokale kaart.** Uitzoeken hoe rivieren op een natuurlijke manier de zee in lopen, afhankelijk van het biome, het kusttype en het landschap (bijvoorbeeld een delta in de jungle, een brede monding in vlak land, een kloof of waterval bij een klif, een bevroren monding in het noorden). Dit is werk voor de lokale kaarten; de wereldkaart laat alleen zien waar de rivier de zee bereikt.
* **Grote stad bij de delta van de junglerivier (lore, vroeg idee).** Bij de delta van de grote junglerivier komt een grote stad, waar de speler uiteindelijk begint. Daarom heeft elke wereld altijd die rivier met een monding in het zuiden. Nog niet uitgewerkt en niet voor nu.
* **Bergpassen op een lokale kaart:** bergen zijn op de wereldkaart een muur; alleen een bergpas leidt erdoorheen. Een pas steek je later over door hem op zijn eigen lokale kaart te spelen, niet door er op de wereldkaart overheen te lopen. Tot de lokale kaarten er zijn kan dat laatste nog wel. Ketens die het hele continent afsluiten, met een pas als verplichte poort naar de volgende akte, horen bij het ontwerp van de aktegebieden.
* Kustgebieden: elk kustgebied krijgt een kusttype (strand, klif, delta bij een riviermonding, ijskust). Op de lokale kaarten wordt dat uitgewerkt met duinen, rotsen, havens en vissersdorpen. Op de wereldkaart krijgt de kust geen eigen rand: dat maakt de kaart alleen onduidelijker. De strook ondiep water laat de kustlijn zien.
* Kleine stroompjes, beekjes en meertjes op de lokale kaarten: de wereldkaart toont alleen de echte rivieren, maar bewaart per regio hoeveel water er stroomt, zodat een lokale kaart er later beekjes en meertjes van kan maken.

- **Hoofdmenu en instellingen:** een hoofdmenu bij het starten van het spel, met een scherm voor instellingen. Daar horen de schakelaars thuis die nu een eigen toets hebben, zoals kleuren in de berichten, getallen bij een klap en de rode gloed. Idee van Nilio op 11 december 2026.

* Muziek en geluidseffecten: muziek die meebeweegt met bioom, dag en nacht, weer en gevecht, en eigen muziek per fase van een hoofdbaas. Mogelijk met materiaal uit het oude Pyreheart en Nilio's project Klankwerk.
* Pyres: vuurplaatsen die je aansteekt, in dorpen en in de wildernis, in de geest van de kampvuren in de Souls-games. Mogelijk om te rusten (genezen en wachten, waarna de monsters in de buurt terugkomen), als veilige plek met licht in het donker, als plek waar je wakker wordt na je dood, en misschien om tussen te reizen (dat botst met reizen met gevolgen). Voorwaarde van Nilio: een pyre moet ook iets toevoegen voor permadeath-spelers. Opnieuw bekijken als dorpen en rusten gebouwd worden; tot die tijd ga je na je dood terug naar het laatste dorp.
* Bomen op de lokale kaarten (richting besloten door Nilio op 10 december 2026, verfijnen tijdens het spelen): een boom is een stam met een kruin eromheen, in stijl C, met blokjes en halve blokjes uit het font, een lichte kant en een schaduw. Alleen de stam houdt je tegen, onder de kruin loop je door. Elke soort heeft een eigen vorm, kleur, tekens in de kruin en grootte, en het seizoen kleurt de bladeren of maakt de boom kaal. Het bos van de gevechtsproef heeft eik, oude eik, beuk, berk, den en twee soorten spar. Voor jungle, taiga, savanne en moeras liggen er ontwerpen klaar (palm, woudreus, bloeiende boom, bananenplant, bamboe, acacia, moerascipres, wilg, lariks, dode boom), die komen als die landschappen een eigen lokale kaart krijgen. Zie het soortenblad local-tree-species.png en de landschappen local-tree-landscapes.png in de projectbestanden.
* Rondtrekkende mensen: reizigers, karavanen en andere groepen die van regio naar regio trekken en die je onderweg tegenkomt. Hoort bij de mijlpaal met nederzettingen. Idee van Nilio op 12 december 2026.
* Een eigen, duister bestiarium: de toon van de wereld is die van The Witcher, Diablo, Grim Dawn en Path of Exile, geen standaard fantasywereld in de stijl van Tolkien. De monsters van de gevechtsproef (wolf, boogschutter, trol, sjamaan) zijn plaatshouders en maken later plaats voor eigen wezens die bij die toon passen. Richting van Nilio op 12 december 2026.
* Ruïnes van een uitgestorven volk: mogelijk elfen, die in het spel zelf niet meer voorkomen. De lore is nog niet uitgewerkt. Ruïnes op de lokale kaarten onthouden daarom wie ze gebouwd heeft, zodat zo'n volk later een eigen bouwstijl kan krijgen. Idee van Nilio op 12 december 2026, voor een latere mijlpaal.
* Drankjes en de rest van de gevechtsproef verder uitwerken: de drankjes werken, maar Nilio wil kijken hoe ze beter kunnen, met Path of Exile als inspiratie. Idee van Nilio op 14 december 2026.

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
- **Richting voor de interface (nog niet definitief):** één balk onderaan, met de kaart over de volle breedte daarboven.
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

- **Wereldkaart:** één cel is een regio. Besloten: 80 × 110 regio's (eerst 64 × 88, op 14 december 2026 vergroot), gekozen aan de hand van plaatjes. Instelbaar in de code en bij te stellen na het testen. We kijken opnieuw naar de grootte zodra er dorpen en steden zijn, want de wereld moet dicht blijven. Buiten de rand van de wereld ligt open zee, zodat de kaart het scherm altijd vult.
- **Lokale kaart:** 128 × 128 cellen per regio (instelbaar), op volledig detail gegenereerd uit de gegevens van de wereldkaart zodra je in de buurt komt. De lokale kaarten sluiten naadloos op elkaar aan: de camera schuift mee en buurkaarten worden op de achtergrond geladen, zodat je nooit een grens ziet. Monsters, licht, zicht en weer werken over de grenzen heen. Dezelfde seed geeft altijd dezelfde lokale kaart, en een rivier op de wereldkaart loopt ook echt door de lokale kaart.

**Grote locaties over meerdere regio's:** een grote stad of een enorme ruïne mag meerdere regio's beslaan, bijvoorbeeld 2 × 2 regio's (256 × 256 cellen). De wereldgenerator plant zo'n locatie in z'n geheel en reserveert de regio's; elke lokale kaart bouwt daarna zijn eigen stuk uit hetzelfde plan, zodat het naadloos één geheel vormt. Ondergrondse verdiepingen van dungeons zijn aparte lagen en zitten niet vast aan de grootte van een regio.

**Vorm van de wereld (besloten):** één langgerekt continent zoals Westeros, met eilanden langs de kust. Het continent loopt van een warme kant naar een arctisch poolgebied (altijd in het noorden, bovenaan de kaart), waar de laatste act speelt. De biomen volgen de breedtegraad zoals in de echte wereld: hoe dichter bij de pool, hoe kouder, met hoogte en regenval als extra invloed. De generator garandeert dat het poolgebied groot genoeg is voor een hele act.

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

- **Kalender:** een jaar heeft vier seizoenen van 30 dagen, samen 120 dagen, zodat het seizoen subtiel verschuift. Een nieuw spel begint op dag 1 van de lente om 08:00. Het paneel toont seizoen, dag en uur.
- **Dag en nacht:** elk vak krijgt zijn eigen licht uit het uur, het seizoen en de plek op de kaart. Bij zonsopgang en zonsondergang schuift het palet naar warm oranje, in de nacht naar een heldere maannacht in blauw met minder kleur. De zon komt in het oosten een uur eerder op dan in het westen. De speler en de balk onderin blijven altijd helder. Later lichten steden op in het donker.
- **Daglengte:** in het zuiden duurt de dag het hele jaar ongeveer 12 uur. Bij de pool duurt de dag in de zomer 20 uur en in de winter 4 uur. De laatste act krijgt zo een lange poolnacht in de winter.
- **Seizoenen:** het biome van een vak verandert nooit, alleen de temperatuur van het moment en daarmee het uiterlijk. Waar het vriest ligt sneeuw: in de zomer op ongeveer 5% van het land, in lente en herfst op 25% en midden in de winter op 50%. Loofbos kleurt in de herfst oranje, rood en goud en staat in de winter kaal; grasland vergeelt; taiga blijft groen. Het warme zuiden heeft een natte en een droge tijd in plaats van een winter. Rivieren bevriezen per vak en een rivier op het landijs is een ijsstroom. Een meer vriest als geheel dicht of gaat als geheel open, en is dan wel of niet over te steken. Het pakijs op zee groeit in de winter en krimpt in de zomer.

**Weer**

- **Weer met een reden:** het weer volgt een eenvoudige versie van hoe echt weer werkt. Lagedrukgebieden trekken van west naar oost over het midden van de kaart, elk met een rafelige regenband en wind die eromheen draait. Boven de woestijn en de pool ligt hoge druk en blijft het meestal helder. Boven warm nat land ontstaan middagbuien met onweer. Waar de wind tegen bergen op moet, valt meer regen. Zo krijgt elk landschap zijn eigen weer.
- **Ander weer bij elk nieuw spel:** de wereld komt uit de seed, maar het weer krijgt bij elk nieuw spel een eigen willekeurig nummer, dat in het opgeslagen spel staat. Dezelfde seed opnieuw starten geeft dezelfde wereld met ander weer. Opnieuw laden verandert het weer niet. Het klimaat hoort bij de wereld: de woestijn blijft droog, alleen het moment van de zandstorm verschilt.
- **Regen:** een blauwgrijs waas onder de bui met dunne schuine strepen `/` die allemaal dezelfde kant op vallen. De regen valt door terwijl het spel wacht. Zachte regen druppelt met rechte strepen |; hevige regen valt met de schuine / en heeft meer strepen en een donkerder waas.
- **Sneeuw:** het land wordt grijzer onder de wolk en er dwarrelen vlokken `*` en `·`. Bij harde wind wordt het een sneeuwstorm die in vlagen komt: in een vlaag verdwijnt het land in het wit, daartussen zie je het even terug, en de vlokken jagen schuin voorbij.
- **Mist:** minder contrast en kleur. Mist ontstaat na een rustige, heldere nacht boven nat land en lost voor de middag op; een koude zee krijgt mistbanken. Voor de sfeer komt mist ook op andere plekken voor waar het past, ook als het daar niet aan deze regel voldoet.
- **Onweer:** de bui licht op en er slaat een bliksemschicht in. Op de wereldkaart licht alleen de bui op, zodat je ziet waar het onweer hangt.
- **Wolkenschaduwen** die over het land drijven en onderweg van vorm veranderen. Weerfronten trekken zichtbaar over de kaart.
- **Hagel:** witte korrels die recht en snel vallen in een koel regenfront.
- **Harde wind** laat zien waar hij waait: een zandstorm in de woestijn (een oranjebruine wand van stof), een sneeuwstorm op bevroren land en schuimkoppen op zee.
- **Noorderlicht:** kalme groene en paarse gordijnen die rustig bewegen boven de poolnacht. Zulke sfeer maakt het spel modern.

**Animatie in een turn-based game**

- De wereld wacht op de speler, maar het scherm blijft leven: water glinstert, regen valt, wolken drijven. Dit draait op een vaste framerate terwijl de game op invoer wacht.
- **Speltijd en echte tijd:** waar het regent, hoe donker het is en welk seizoen het is, verandert alleen als de speler iets doet. Vallende regen, een bliksemflits en het noorderlicht bewegen door terwijl het spel wacht. Zo blijft het spel eerlijk en het scherm levend. Dit geldt voor het hele spel, ook later: een turn-based spel is saai om naar te kijken als er niets gebeurt, dus het scherm blijft leven terwijl het spel op de speler wacht.
- **Eerst zichtbaar, gevolgen later:** mijlpaal 1 laat tijd en weer zien en meldt ze. Gevaar in de nacht en gevaarlijk weer komen pas als er monsters en reisregels zijn. Er komt geen overlevingsmeter: tijd dient sfeer en het ritme van gevaar.
- **Leesbaar gaat voor mooi:** rivieren, bergen, passen en de speler blijven altijd herkenbaar, ook in de nacht en in een bui.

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

- De speler kiest bij het begin van een nieuw spel: **permadeath** (dood is dood) of **doorspelen** na de dood. Besloten: wat doodgaan kost is zelf een keuze bij het begin van een nieuw spel, als extra moeilijkheidsgraad. Van zwaar naar licht: permadeath; corpse run zoals in Diablo 2 (al je uitrusting blijft bij je lijk); graf (je houdt je uitrusting, maar je goud en de ervaring sinds je laatste level blijven in een graf achter en zijn weg als je eerder opnieuw sterft); licht (je verliest een beetje ervaring en goud, zonder graf). Zonder permadeath ga je na je dood altijd terug naar het laatste dorp. Los daarvan komen er moeilijkheidsgraden zoals in Diablo 2 en Grim Dawn, omdat die voor meer gameplay zorgen. Hoe die precies werken is nog niet uitgewerkt.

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
4. **Laatste act (vast):** gaat pas open als alle middelste acts af zijn. Hier komen de verhaallijnen samen en wacht de eindbaas. De laatste act speelt altijd in een arctisch gebied bij de noordpool, bovenaan de kaart.
5. **Daarna:** het personage gaat mee naar de volgende moeilijkheidsgraad, met hetzelfde verhaal in een nieuw gegenereerde wereld.

**De wereld en de acts**

- **Acts zijn regio's op de wereldkaart**, met natuurlijke grenzen die het verhaal opent: een dichtgesneeuwde pas, een bewaakte brug, een moeras waar je een gids nodig hebt.
- **Binnen een act ben je vrij** om te verkennen in je eigen tempo.
- **Zijgebieden, dungeons en wereldbazen** blijven altijd vrij toegankelijk.
- **Geen questmarkers:** geruchten in herbergen en tekenen in de wereld wijzen de weg, zoals in Morrowind.

### Het verhaal (verloop besloten, invulling volgt)

Besloten door Nilio op 10 december 2026. Dit is het verloop van het verhaal; de invulling (namen, lore, wie de hoofdbazen zijn) komt later.

**De voorgeschiedenis**

- Lang geleden kwam er vanuit de pool een winter die niet meer ophield.
- Iemand heeft zichzelf geofferd om die winter te stoppen. Diens hart brandt sindsdien op een brandstapel in het ijs: een *pyre*, dus letterlijk het Pyreheart.
- Zolang het brandt, blijft de winter bij de pool. Het Pyreheart verwarmt de wereld niet; het houdt iets tegen. Het klimaat komt van de zon, dus woestijn en jungle bestaan gewoon.

**Nu**

- Eeuwen later dooft het vuur. Niemand weet meer wie daar brandt.
- De winter kruipt weer het land in, het eerst bij de pool. De warme kant van het continent merkt het als laatste.

**Het einde, in de laatste act bij de pool**

- De speler bereikt het Pyreheart en heeft geen keuze: degene die daar brandt, moet gedood worden. Het Pyreheart is tragisch, geen gewone schurk.
- Zodra hij dood is, dooft het vuur en komt het grote kwaad vrij dat hij al die tijd tegenhield. Dat is de eindbaas.

**Nog open (ideeën, niet besloten)**

- Wat het grote kwaad precies is: een wezen in het ijs, de winter zelf met een gezicht, of iets anders.
- Waarom de speler hem moet doden. Idee: hij houdt het na eeuwen niet meer vol, de winter gebruikt hem al, en hij smeekt er misschien zelf om.
- Wat de speler onderweg denkt te doen. Idee: sintels van het vuur verzamelen bij de hoofdbazen van de acts, om het hart weer op te stoken; bij de pool blijkt het te laat.
- Hoe het afloopt. Idee: het kwaad is niet te doden, alleen terug te dringen, en er moet opnieuw iemand branden. Dat zou verklaren waarom het verhaal op de volgende moeilijkheidsgraad opnieuw begint.
- Het thema en de hoofdbaas van elke act.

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

**Mijlpaal 1: de overwereld** (afgerond op 10 december 2026: gespeeld en goedgekeurd door Nilio)

- [x] **Projectbasis:** repo, venster in 16:9 (venster en volledig scherm), het font, headless-modus met screenshots, eerste tests.
- [x] **Wereldgeneratie lagen 1 tot en met 4:** hoogte, klimaat, rivieren, biomen, uit een seed.
- [x] **Weergave van de wereldkaart:** hoogteschaduw, terreinglyphs, kleurvariatie, scrollen over de kaart, een infopaneel voor de cel onder de cursor.
- [x] **De speler als `@` op de wereldkaart:** één stap is één beurt, en de tijd loopt mee.
- [x] **Dag en nacht, en seizoenen.**
- [x] **Weer:** wolkenschaduwen, regen, sneeuw, mist, onweer, hagel, zandstorm, sneeuwstorm en noorderlicht.
- [x] **Toetsing en speelronde door Nilio.**

**Mijlpaal 2: de gevechtsproef** (afgerond op 12 december 2026: alle elf stappen gebouwd, gespeeld en beoordeeld door Nilio)

Doel: beantwoorden of vechten goed voelt, voordat er veel op gebouwd wordt. De uitwerking staat in het [voorstel voor de gevechtsproef](https://claude.ai/artifact/85FcqFdAXpmfiZeY38hz3g).

- De plek: één bosregio uit de eigen wereld als eerste lokale kaart, binnen te gaan vanaf de wereldkaart, met het licht van de echte klok, het seizoen en het weer.
- De @ met een zwaard en een kruisboog (oneindige munitie), en twee vaardigheden: een vuurbal en een zwaai. Drie genezende drankjes per poging.
- Het energiesysteem: elke actie kost tijd (een Fable-moment).
- Vier soorten monsters in drie groepen: wolf, boogschutter, trol (met een telegraph) en sjamaan (met een castklok en stille effecten).
- Effecten in stijl C uit het effectenvoorstel; geen getallen bij treffers (wel als instelling), de rode gloed langs de rand met een schakelaar.
- Doodgaan: opnieuw beginnen. Weer en tijd zijn alleen zichtbaar, nog geen spelregel.
- Niet in deze mijlpaal: klassen, buit, dorpen, doodsmodi, andere landschappen, bazen, opslaan en nieuwe muziek.
- Af als Nilio na het spelen zegt dat vechten goed voelt of wat er anders moet, en hij opnieuw naar tijd, weer en wereld heeft gekeken.

**Mijlpaal 3: lokale kaarten in detail** (actief, besloten door Nilio op 12 december 2026)

Doel: laten zien hoe een lokale kaart eruitziet en speelt als hij vol detail zit. Het bos zet de lat, de jungle bewijst dat hetzelfde recept in een ander landschap werkt. De uitwerking staat in het [voorstel voor mijlpaal 3](https://claude.ai/artifact/N6XwZ2TwD87EHk79gGRsqC).

- Een recept in negen lagen dat elk landschap krijgt: hoogte, water, begroeiing, bomen, paden en plekken met een verhaal, klein leven, sporen, licht, en regio's die op elkaar aansluiten.
- Het bos als eerste landschap, met rotsen en wanden, een beek of rivier uit het water van de wereld, begroeiing per seizoen en kale bomen in de winter.
- Wat het detail doet in het spel: ondiep water en dicht struikgewas kosten extra tijd, diep water en rotsen houden tegen, paden lopen sneller, vogels waarschuwen voor monsters en monsters laten sporen achter.
- De fakkel als voorwerp in je hand en een kleine cirkel van eigen zicht (een Fable-moment).
- De jungle als tweede landschap: eigen bomen, een dicht bladerdak met schemer eronder, modder en een brede rivier. De vier bestaande monsters krijgen daar een ander uiterlijk.
- Tegen eentonigheid: elke regio krijgt een eigen karakter uit de gegevens van de wereld, wild leven is een systeem met kuddes en roofdieren, en de wereld krijgt een handvol zeldzame bijzondere plekken. De toon is duister. Voorbereid op later: de wereld bepaalt wat er in een regio ligt, en het recept heeft al een lege laag voor bebouwing.
- Niet in deze mijlpaal: dorpen, wegen en bewoners, buit, klassen, dungeons, andere landschappen, de delta, nieuw monstergedrag, het hoofdmenu, opslaan, nieuwe muziek en balans.
- Af als Nilio in bos en jungle heeft gespeeld, alle testlijsten gedaan zijn, en hij opnieuw naar tijd, weer en wereld heeft gekeken.

**Daarna, als voorstel** (volgorde wordt na elke mijlpaal opnieuw bekeken)

2. Nederzettingen: dorpen, steden en wegen, en later rondtrekkende mensen. De andere landschappen krijgen een lokale kaart met het recept uit mijlpaal 3.
3. Eenvoudige dungeons, champions en sub-bazen.
4. Personage, klassen en buit.
5. Hoofdbazen met fases.
6. Geschiedenis-simulatie, ruïnes en rijkere dungeons.

## Open vragen

- Vóór de start: Nilio hernoemt de oude Pyreheart-repo, zodat de naam NilioDev/Pyreheart vrij is voor dit project.
- Wat kost doodgaan zonder permadeath precies?
- Definitieve opzet van het spelverloop: te beslissen vóór mijlpaal 2.
- Het verhaal zelf: wat is de dreiging, en wie zijn de hoofdbazen van de acts?
- Hoeveel acts, en hoeveel daarvan in vrije volgorde?

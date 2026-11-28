# EverHollow

Platform-puzzle hra v Pythonu a Pygame. Hraje se za svrzeneho archandela,
ktery si stavi cestu zpatky do nebe. Mechaniky inspirovane Raymanem
(skok s doskokem, vznaseni), pixel art ve vlastni barevne palete.

## Spusteni

```bash
python main.py
```

Pokud Python nema Pygame nebo PyAV, hra je pri prvnim spusteni stahne
do lokalniho prostredi `.venv` vedle `main.py`. Stazeni vyzaduje internet.

Rychla kontrola, ze vsechny levely jsou v poradku (bez okna) - vcetne toho,
jestli se kazdy da dohrat:

```bash
python tools/smoke_test.py
```

Samotna kontrola dohratelnosti, s vypisem mapy a dosahu:

```bash
python tools/reachability.py       # vsechny levely
python tools/reachability.py 3     # mapa levelu 3, `o` = kam hrac dosahne
python tools/boss_sim.py           # jdou bossfighty uhrat?
```

Prestavba map z generatoru:

```bash
python tools/build_levels.py
```

Kontrola, jestli jdou liany chytit i rukama:

```bash
python tools/playtest.py
```

## Ovladani

Ovladani je **cele ve hre**: hlavni menu -> *Ovladani*, nebo klavesa `O` v
pauze. Kazda akce ma hlavni a zalozni klavesu a obe se daji prebindovat
(sipky vyberou radek a slot, ENTER ceka na novou klavesu, DELETE ji smaze).
Nastaveni se uklada do `keybinds.json` vedle `main.py`.

Vychozi klavesy (`src/keybinds.py`):

| Akce | Hlavni | Zalozni |
| --- | --- | --- |
| Doleva / doprava | sipky | A, D |
| Nahoru / dolu (menu, duse v souboji) | sipky | W, S |
| Skok (drzet = plachteni) | mezernik | sipka nahoru |
| Utok - truhly, prasklé zdi a klece | X | J |
| Dash (5 s mezi výpady po skončení pohybu) | C | LEVY SHIFT |
| Mluvit, paka, portal, cteni desek | E | F |
| Batoh (predmety a staty) | Q | - |
| Denik (prectene desky) | TAB | R |
| Potvrdit | ENTER | Z |
| Zpet / pauza | ESC | BACKSPACE |

Hra se **nikde nepta na konkretni klavesu**, vzdy jen na akci
(`keybinds.matches(event.key, "jump")`, `keybinds.axis(keys, "left", "right")`).
Diky tomu prebindovani plati i v menu, v obchode a v souboji, a napovedy ve
hre vypisuji prave nastavene klavesy, ne ty puvodni.

**Pauza je zaroven napoveda**: vypise cely seznam akci i s klavesami. Proto
postavy v levelech o ovladani ani o mechanikach nemluvi - jen o svem pribehu.
V pauze klávesa `F5` vrátí postavu na poslední aktivovanou hvězdu nebo na
začátek úrovně. Předměty, zdraví a stav úrovně zůstanou zachované.
Dash se odemkne po bossovi prvního aktu.

V boji (Undertale styl) plati stejne akce: sipky vybiraji tlacitko, potvrdit
potvrdi, zpet se vraci. Pri utoku se potvrdi ve chvili, kdy je kurzor v
zelenem stredu pruhu; pri utoku bosse se sipkami uhyba srdickem v ramecku.

## Herni smycka

- Hra ma **21 levelu ve trech aktech**. Kazdy akt = 5 beznych levelu,
  6. je **trh** a 7. **boss** (`src/settings.py`: `act_of`, `is_market_level`,
  `is_boss_level`).
- V kazdem beznem levelu je **klic**. Bez nej se dvere neotevrou. Na trhu jsou
  dvere otevrene rovnou, u bosse se otevrou po boji.
- **Truhly** (`T`, zlata `Z`) se oteviraji utokem a daji coiny **a predmet**
  (`src/stats.py`: `CHEST_LOOT`, `GOLDEN_LOOT`) - lecive veci, nebo zbran
  a zbroj, ktere se rovnou nasadi, kdyz jsou lepsi.
- **Tvorecci v klecích** (`t`, `src/rescue.py`): v kazdem beznem levelu je
  3-10 malych tvorecku zavrenych v klecích. Klec se otevre utokem (i pogem
  shora) a tvorecek rekne v bublinè jedinou vetu a odleti. Klece **nestoji na
  trase** - patri do zazdenych komor, na rimsy za plachteni, za mrize, na
  ostruvky nad cestou a za dvere. Kdo uz je venku, se pamatuje v
  `Inventory.rescued` (jmena, ne jen pocet), takze se do klecí nevraci.
  Odmeny: od 10 / 25 / 40 zachranenych obchodnik slevi 10 / 20 / 30 % a
  vytahne zbozi, ktere by v tom aktu nemel; na trhu postupne stoji
  zachraneni tvorecci jako postavy, se kterymi se da mluvit; a kdo nikoho
  nezabil a pustil aspon 80 % z nich, ma na konci vlastni radek. Pri genocide
  (nikdo neusetren) tvorecci nepřijdou vubec.
- **Lore tabulky** (`d`, texty v `src/lore.py`): kamenne desky u cesty, ktere
  jdou precist akci Prohlednout. Je jich 27, jedna nebo dve v kazdem beznem
  levelu, a po aktech skladaji pribeh sveta: kdo EverHollow postavil, proc
  jsou tvorecci v klecích a co Nebe u brany opravdu vazi. Klic textu je
  `L<level>-<poradi zleva>`, takze **presun desky v mape znamena jiny text**.
  Kam deska smi, hlida `tools/build_levels.py` (`Map.tablet_problems`): na
  pevne zemi u cesty, ne zazdena, ne v draze bedny a s volnem kolem sebe -
  ne natesno u truhly, lucerny nebo dveri a ne u NPC ci paky, kde by se E
  pralo o to, jestli se mluvi, nebo cte. Prectene desky se ukladaji (`Inventory.lore`) a daji se znovu precist v
  **Deniku** (akce Denik, `src/journal.py`), serazene po aktech. HUD o
  neprectenych deskach mlci - hrac je ma najit sam.
- **Staty jako v Undertale** (`src/stats.py`): LV, HP, ATK, DEF, EXP. Kazdy
  level LV prida 4 HP a 1 ATK. Batoh ma 8 mist. Bodce uberou 4 HP.
- **NPC** (`N` v mape, `src/npc.py`): kazda postava ve hre je jina
  **persona** - vlastni sprite, jmeno a repliky. Zadne dve persony nesdileji
  sprite (driv mluvil tentyz sedlak jako Prevoznik i Mnich a portret v okne
  nesedel k tomu, co rikal). Persony jsou rozdane po levelech napevno
  (`PLACEMENTS`). **O ovladani ani o mechanikach nemluvi** - od toho je
  obrazovka Ovladani a pauza. Postavy misto toho ziji svuj pribeh: kdo jsou,
  co tu delaji a co videly. Pri kazde dalsi navsteve rikaji neco jineho.
  Obchodnik (`M`) po rozhovoru otevre obchod; kazdy akt ma sveho.
- **Kreslene postavy** maji vlastni slozku `assets/npc/<jmeno>/` a v ni vzdy
  petici: `sprite.png` (jak stoji v levelu), `head_big.png` (portret) a ctyri
  vyrazy `expr_tl/tr/bl/br` (klid, usmev, rec, leknuti). Jsou to **Blythe**
  (archandelka, co spadla driv), **Hollis** (sedlak), **Nerissa** (zralocice)
  a tri obchodnici - **Barnaby** (pes), **Marlow** (delfin) a **Orin**
  (zelva). Ze stejne davky jsou i tri protivnici nahodnych setkani, ti ale
  nikde nestoji (viz `src/encounters.py`). Ostatni persony jsou porad sady
  `male_char` / `female_char`, sheety a jednotlive obrazky.
- **Dialog** (`src/dialogue.py`) zalamuje text podle skutecne sirky pisma a
  dlouhou repliku sam rozdeli na vic stran - nic nepreteka z ramu. Okno je
  dodany textbox (`assets/textbox_styles`) natazeny 9-slice; jmenovka ma
  vlastni ramecek nad oknem, aby ji nepodtrhavala horni hrana.

  Kreslene postavy maji portret **nad oknem**, ne v nem (`head_above`) - tak
  jsou nakreslene, viz `assets/npc/dialogue_examples/`. Velka hlava stoji na
  hornim ramu a kousek do nej zapada, text bezi pod ni pres celou sirku a
  jmenovka se odsune vedle hlavy. V souboji se to nepouziva: tam nad oknem
  stoji cely protivnik a hlava by mu lezla do obrazku.
- **Batoh ve stylu Undertale** (`src/backpack.py`, otevira ho klavesa pro
  akci `item`). Neni to obrazovka, ale okno pres hru. Vlevo seznam veci,
  vpravo staty (LV, HP, UTOK, OBRANA, EXP, coiny a nasazena zbran i zbroj -
  to, co ma Undertale na strance STAT). U vybrane veci se vybira, co s ni:
  **POUZIT / INFO / ZAHODIT**. Pouziti leciveho predmetu ho vypije, u zbrane
  a zbroje ji nasadi; INFO ukaze, co si o ni hra mysli, a ZAHODIT udela
  misto v batohu (ma 8 slotu).

  Seznam drzi **jen jmena**. Kdyz u nich stal jeste ucinek ("+15 HP"), dlouhy
  nazev pres nej pretekal - ucinek se proto pise dolu k vybrane veci.
  Driv klavesa `item` rovnou vypila prvni lektvar, ktery nasla; ted otevre
  batoh, takze jde pouzit i to ostatni a je videt, co vlastne hrac nese.
- **Trh je normalni level** s obchodnikem a par postavami, ne obrazovka.
  Sortiment podle aktu (`SHOP_STOCK`).
- **Boss** (`B`) stoji v arene. Kdyz k nemu hrac dojde, spusti se **tahovy
  boj v Undertale stylu** (`src/battle.py`): BOJ (casovaci pruh), AKCE
  (prohlednuti + akce, ktere bosse presvedci), PREDMET, MILOST. Boss utoci
  strelami, kterym se uhyba srdickem. Bosse jde porazit nebo po dost akcich
  usetrit - oboji otevre dvere, usetreni da mene EXP.
- **Nahodne setkani** (`src/encounters.py`) je druha cesta do souboje - jako
  v Undertale na hrace nekdo vyskoci cestou levelem. Jsou tri: **Mirren**
  (prokleta kocka, akt 1-2), **Grimsby** (zralok v plasti, akt 2-3) a
  **Umbriel** (neco, co se diva, akt 3). Kazdy ma vlastni vzor strel, vlastni
  akce a da se pred nim **utect** - na rozdil od bosse nic nehlida.
  Po souboji hrac pokracuje presne tam, kde stal; dvere to neotevira.

  Hazi se podle **ujite vzdalenosti po zemi**, ne podle casu - kdo stoji,
  toho nikdo neprepadne.

  **Setkani nejsou jiste - lokace muze byt cela klidna.** Pri vstupu do
  levelu se vylosuje, kolik jich bude: zadne (`QUIET_CHANCE`, 40 %),
  nejcasteji jedno, zridka dve (`SECOND_CHANCE`). K tomu se vylosuje, po
  kolika pixelech chuze prvni vyskoci (`FIRST_MIN` az `FIRST_MAX`, tedy
  900-2200 px) a po souboji znovu pro ten dalsi (`NEXT_MIN` az `NEXT_MAX`).
  Rozestupy jsou schvalne delsi, nez byva level siroky, takze nekdy
  nevyskoci nikdo, i kdyz byl naplanovany. Driv mel kazdy level setkani
  jiste, jenze v aktu 1 je v losovani sam Mirren a potkat ho porad dokola
  nikoho nebavi.

  Bez setkani zustavaji **trh** (tam se nakupuje) a **arena** (tam uz jeden
  souboj stoji). Nikdo taky nevyskoci ve vzduchu - kdo je nad propasti, ten
  by se po souboji vratil do padu. Zivoty se nehlidaji: kdo je na pokraji
  smrti, setkani stejne potka - prave proto maji lektvary a ukladaci hvezdy
  smysl.
- **Souboj se nesklada sam**: `battle.boss_battle(akt, inventar)` a
  `battle.encounter_battle(klic, inventar)` mu podaji hotovy slovnik
  protivnika (zivoty, utok, repliky, akce, vzor strel). Diky tomu jedou boss
  i nahodne setkani stejnym kodem a novy protivnik je jen dalsi zaznam.
- **Obtiznost souboje** je nastavena tak, aby boj sel vyhrat i bez nauceni
  vzoru: duse je rychlejsi nez strely (`SOUL_SPEED`), po zasahu ma sekundu
  nezranitelnosti (`SOUL_HURT_FRAMES`), ukazatel utoku je pomalejsi a zeleny
  stred sirsi (`BAR_SPEED`, `HIT_ZONE`) a uhybaci faze je kratsi. Bossove
  maji mene zivotu i utoku a na milost staci 2-3 akce. Vsechno jsou pojmenovane
  konstanty v `src/battle.py`, takze se to da doladit na jednom miste.
- **Prasklé zdi** (`X`) se daji rozbit utokem. Za nimi je zazdena komora
  se zlatou truhlou.
- **Spinace a mechanismy** se paruji pres skupinu (`src/puzzle.py`):
  tlacitko `b` nebo paka `l` (E) sepne mrize `g`, vytahy `e` a mosty `-`;
  `c`/`k` sepnou `h`, `f` a `~`. Level tak muze mit dve nezavisle hadanky
  (napr. tlacitko otevre mriz, za ni paka rozjede vytah).
- **Mriz** (`g`) je porticullis: vysune se **o celou svou vysku** a zajede do
  stropu. Dlazdice jedne mrize sdileji "sachtu" (`slot`) a kresleni je na ni
  orezane, takze pruty opravdu mizi za stropem. Driv se mriz posunula jen o
  jednu dlazdici a pak se prestala kreslit, takze uprostred cesty zustala
  viset pulka a pak lupla pryc.
- **Tlacitka k mrizim jsou schovana** - vetsinou zazdena v komurce za
  prasklou zdi (`Map.pocket(content="b")`). Hrac dojde k mrizi, zjisti, ze
  neprojde, a musi si vsimnout prasklne zdi. Tlacitka, na ktera se dava
  bedna, zustavaji videt - jinak by hadanka nedavala smysl.
- **Pridrzovaci tlacitko** (`m`/`n`, modre) drzi svou skupinu (2/3: mrize
  `i`/`j`, vytahy `x`/`y`, mosty `+`/`*`) jen dokud na nem neco lezi. Kdyz
  z nej hrac sleze, mriz sjede zpatky (ne na hrace - pocka, az odejde).
- **Bedna** (`q`) se tlaci pred sebou (hrac se u toho zpomali), pada, drzi
  tlacitka a da se na ni vylezt - o dlazdici vys, nez kam hrac vyskoci sam.
  Klasika: dotlacit bednu na modre tlacitko, aby mriz zustala otevrena, nebo
  pod vysokou skalu jako schod. Bedna na bodcich se rozbije a vrati na start.
- **Vzdusny proud** (`w`, gejzir dole) zvedne hrace nahoru; s roztazenymi
  kridly (drzet skok) az na vrchol sloupce. Sloupec urcuje sloupec znaku `w`.
- **Portal** (`@`, druhy par `&`): dve brany stejneho znaku jsou propojene.
  Hrac vejde do jedne a stoji v druhe; dokud z ni neodejde, zadna ho nebere.
  Brana je kamenny oblouk vyssi nez hrac s rozsirenym pruchodem (tentyz
  oblouk stoji v ruinach jako kulisa, takze se od nej musi lisit). V pruchodu
  se toci vir v barve paru - `@` modra, `&` ruzova - a od prahu stoupaji
  jiskry. Kdyz k ni hrac dojde, brana se probudi: runy na sloupech se
  rozsviti odspodu nahoru a vir zrychli. Pri pruchodu vstupni brana nasaje
  jiskry dovnitr a vystupni hrace vyhodi s prstencem jisker. Vir se
  predpocita pri nacteni levelu (`src/puzzle.py`, `PORTAL_*`).
- **Vytah** (`e`) je plosina na retezech; po sepnuti jezdi mezi domovskou
  polohou a radkem se znackou `E` porad dokola (kdo ho zmeska, pocka na dalsi
  jizdu). Nese hrace, kolize jen shora.
- **Most** (`-`) se po sepnuti vysune prkno po prknu pres propast.
- **Drolici se dlazdice** (`o`) se chvili po slapnuti utrhne a spadne; po
  par sekundach se vrati, aby se level nezasekl.
- **Pruchozi plosina** (`_`) drzi jen shora - da se na ni vyskocit zespodu.
- **Odrazovy mustek** (`s`) vystreli hrace asi 9 dlazdic vysoko - skokem
  se daji jen 3.
- **Plachteni** ma vlastni kreslenou animaci (`assets/characters/glide`):
  rozevreni kridel, plachteni dokola, slozeni kridel ve vzduchu a dosednuti
  na zem. Skladani resi `Player._glide_frame`, nacitani `art.glide_frames`.
- **Liana** (`v`) je kyvadlo. Perioda zavisi na delce jako doopravdy
  (`SwingVine.step_swing`): ctyrdlazdicova liana ma asi 1 s, takze kmit
  jde nacasovat okem a nikdo na ni nevisi vecnost. Liany jsou **4 dlazdice**
  (driv 6): kotva 4 radky nad rimsou, konec v urovni rimsy, skok z hrany ji
  protne uprostred. Visi ze skalniho jazyka od stropu (`Map.gorge`), ne z
  niceho. Chytit se da **kdekoliv po delce**, ne jen za konec; po chyceni
  po ni hrac sjede az dolu. Sipka prida svih ve smeru pohybu, skok pusti a
  hrac si odnese rychlost kolem 13 px/snimek (chuze je 4,5). Strop rychlosti
  se zadava jako rychlost **konce liany** (`SWING_MAX_TIP`), ne uhlova -
  kratka liana tak hazi stejne daleko jako dlouha, jen se toci rychleji.
  Rozlet se ve vzduchu ztraci jen pomalu (`AIR_DRAG`) - bez toho by chodecke
  ovladani srazilo rychlost zpatky na 4,5 uz v prvnim snimku a hrac by se po
  pusteni liany zastavil jako o zed.

  Delku liany urcuje sloupec znaku `v` v mape. Rokle s lianou je 12 dlazdic
  siroka (s vznasenim se preleti 10), liana 5 dlazdic od hrany odrazu.

  Vypocet kmitu je **jedina funkce** `SwingVine.step_swing`, kterou pouziva
  hra i kontrola dohratelnosti. Drive byly vzorce opsane na dvou mistech,
  rozesly se a ve hre chybel clen `-sin(uhel)`: liana pak nekmitala, ale
  tocila se dokola jako vrtule - a protoze test pocital spravne kyvadlo,
  nikdo si toho nevsiml.

- **Kazdy level vypada jinak** (`src/art.py`: `THEMES`): jina sada a barva
  skaly, jiny nadech travy a kulisy, jina tma a barva paprsku, jine kulisy
  (mraky / vodopady / hvezdy) a jine dekorace pro `U` (ruiny, sudy a cedule,
  stromy, krystaly). K tomu **zvirena** (`src/critters.py`): netopyri v
  prvnim aktu, svetlusky u vody, duchove v hloubce, na rimsach slimaci a
  hlemyzdi. Nic z toho neublizi - podle konceptu nejsou bezni nepratele.

Postup se automaticky uklada do `savegame.json`, ovladani do `keybinds.json`.

## Struktura

```
EverHollow/
├── main.py            # herni smycka a stavy (menu, hra, market, pauza)
├── assets/
│   ├── textures/      # PNG textury (volitelne - bez nich se kresli placeholdery)
│   └── sounds/        # WAV/OGG zvuky (volitelne)
├── src/
│   ├── settings.py    # konstanty a barevna paleta
│   ├── assets.py      # nacitani textur a zvuku s fallbackem
│   ├── player.py      # pohyb, kolize, zivoty, utok
│   ├── level.py       # tilemapa, sberatelne veci, rozbitne zdi, truhly, kamera
│   ├── menu.py        # hlavni menu (modra jeskyne podle predlohy)
│   ├── view.py        # velikost pohledu podle pomeru stran okna
│   ├── options.py     # nastaveni - obraz, zvuk, odkaz na ovladani
│   ├── keybinds.py    # akce a jejich klavesy, ukladani do keybinds.json
│   ├── controls.py    # obrazovka ovladani (prebindovani klaves)
│   ├── art.py         # dodane sprity a jejich vyrezy
│   ├── terrain.py     # vypeceni terenu levelu do jedne vrstvy
│   ├── lighting.py    # tma, svetla, paprsky
│   ├── puzzle.py      # tlacitko, mriz, mustek, liana, bedna, proud, portal
│   ├── critters.py    # netopyri, svetlusky, duchove, slimaci - jen do pozadi
│   ├── fonts.py       # pixelovy text
│   ├── config.py      # ulozene nastaveni (settings.json)
│   ├── stats.py       # staty, predmety, inventar (Undertale styl)
│   ├── dialogue.py    # textove okno s psacim strojem
│   ├── npc.py         # postavicky, se kterymi se da mluvit
│   ├── battle.py      # tahovy souboj (boj / akce / predmet / milost)
│   ├── encounters.py  # nepratele, kteri vyskoci cestou levelem
│   ├── market.py      # obchod (otevira ho obchodnik na trhu)
│   ├── backpack.py    # batoh ve stylu Undertale (pouzit / info / zahodit)
│   └── save.py        # ulozeni postupu
├── levels/            # textove mapy levelu
└── tools/
    ├── smoke_test.py    # nacte levely, odsimuluje hru, overi dohratelnost
    ├── reachability.py  # kontrola dohratelnosti skutecnou fyzikou hry
    ├── playtest.py      # jak casto jde liana chytit a preletet
    ├── boss_sim.py      # jdou bossfighty uhrat a co stoji zivotu
    └── build_levels.py  # generator map s kontrolou dosahu
```

## Levely

21 levelu ve trech aktech, kazdy jiny tvar a jina hlavni mechanika
(`tools/build_levels.py`):

| # | nazev | mechaniky (v poradi, jak na sebe navazuji) |
| --- | --- | --- |
| 1 | Jarní les | Nízké břehy potoka, odbočka do korun a dutý kořen. |
| 2 | Březový háj | Dolní pěšina k páce, vysouvací most a výskok na břeh s klíčem. |
| 3 | Kamenná jeskyně | Sestup k liáně nad zlomem a proražení zkratky za klíčem. |
| 4 | Mlžná studna | Dva výstupy proudem vzduchu, poklad ve výklenku pod terasou. |
| 5 | Jantarový lom | Volitelná římsa pro plachtění, bedna na tlakovou desku před mříží. |
| 6 | Trh pod starým dubem | Schody na náves k Barnabymu, vyhlídka s truhlou. |
| 7 | Nádvoří Strážce | Sestup kolem pamětní desky a poslední hvězdy do arény Hollow Wardena. |
| 8 | Řetězová šachta | tlacitko -> vytah, paka -> most, drolici se cesta |
| 9 | Drolící se cesta | droleni nad bodci, brana na vez s klicem, skala za plachteni, mustek |
| 10 | Dva spínače | zazdene tlacitko -> mriz, paka -> vytah, bedna na modre tlacitko -> mriz |
| 11 | Věž | gejzir, prkna, mustek, liana z vrcholu sloupu k dverim |
| 12 | Most přes propast | paka -> most, liana, brana ke klici, zazdene tlacitko -> mriz |
| 15 | Dvojitý výtah | tlacitko -> vytah, paka -> vytah, bedna -> mriz |
| 16 | Bodcová alej | droleni, modra brana na vez, skala za plachteni, ruzova brana dal, mustek |
| 17 | Závěsné mosty III | tri liany, gejzir mezi nimi, zazdene tlacitko -> mriz |
| 18 | Hluboká šachta | plachteni do jeskyne, bedna -> mriz -> klic, vytah zpet |
| 19 | Poslední dech před trhem | mriz, most, mustek, liana, gejzir, brana, droleni, bedna |

6., 13. a 20. je trh, 7., 14. a 21. boss.

## Tvorba levelu

Level je textovy soubor `levels/level_XX.txt`, kde `XX` je poradi levelu.
Prvni radek muze byt nazev levelu za strednikem. Legenda:

| Znak | Vyznam |
| --- | --- |
| `#` | pevny blok |
| `.` | prazdno |
| `P` | spawn hrace |
| `K` | klic |
| `D` | dvere do dalsiho levelu |
| `^` | bodce |
| `X` | rozbitna zed (dve rany) |
| `T` | truhla (6 coinu) |
| `t` | klec s tvoreckem - utok ji rozsekne (`src/rescue.py`) |
| `d` | kamenna deska s lore textem, cte se akci Prohlednout (`src/lore.py`) |
| `Z` | zlata truhla (15 coinu), obvykle za zdi |
| `b` `c` | tlacitko v zemi (skupina 0 / 1) - zustane sepnute, byva zazdene |
| `l` `k` | paka (E), skupina 0 / 1 |
| `m` `n` | pridrzovaci tlacitko (skupina 2 / 3) - drzi jen dokud na nem neco lezi |
| `g` `h` `i` `j` | mriz skupiny 0-3, po sepnuti vyjede nahoru |
| `e` `f` `x` `y` | vytah skupiny 0-3; `E` ve stejnem sloupci = kam dojede |
| `-` `~` `+` `*` | most skupiny 0-3, vysune se prkno po prknu |
| `q` | bedna - tlaci se, drzi tlacitka, da se na ni vylezt |
| `w` | vzdusny proud (sloupec znaku `w`, gejzir dole) |
| `@` `&` | portal - dva stejne znaky v levelu jsou propojene |
| `s` | odrazovy mustek (vystreli ~8 dlazdic) |
| `v` | houpaci liana (sloupec znaku `v` = delka, nad ni musi byt skala) |
| `o` | drolici se dlazdice |
| `_` | pruchozi plosina (da se na ni vyskocit zespodu) |
| `N` `M` | NPC / obchodnik |
| `L` | lucerna (sviti) |
| `U` | dekorace do pozadi (podle tematu levelu) |
| `=` | pohybliva plosina |
| `B` | spawn bosse (jen boss levely) |

Trh (kazdy 6.) je bezny level s obchodnikem `M`, bez klice. Novy level
staci pojmenovat dalsim cislem, hra ho najde sama; jeho tema (barvy, kulisy,
zvirena) se pridava do `THEMES` v `src/art.py`.

### Co postava umi

Mapy musi sedet na dosah postavy (24x48 px na dlazdicich 32 px). Cisla nejsou
odhadnuta, ale zmerena simulaci skutecne fyziky hry:

| nahoru | nejsirsi mezera, kterou jeste preskoci |
| --- | --- |
| +0 | 8 dlazdic |
| +1 | 7 dlazdic |
| +2 | 5 dlazdic |
| +3 | 3 dlazdice |
| +4 | nedoskoci vubec |

Smerem **dolu** ma archandel jeste kridla: kdyz pri padu drzi skok, plachti
a doletí zhruba dvakrat dal. Zmereno stejnou simulaci:

| o kolik niz | doskoci | doplachti |
| --- | --- | --- |
| 0 | 5 dlazdic | 10 dlazdic |
| 1 | 5 | 12 |
| 2 | 5 | 14 |
| 3 | 5 | 16 |
| 4 | 6 | 18 |
| 5 | 6 | 20 |
| 6 | 6 | 21 |

Mezi obema sloupci je siroky pas, ve kterem se **bez kridel nedoskoci a s
nimi pohodlne doletí** - z toho se da postavit odmena jen pro plachteni
(`Map.glide_perch`, viz nize). Obe tabulky jsou v `tools/build_levels.py`
jako `ENVELOPE`, `GLIDE_REACH` a `PLAIN_REACH`.

Dalsi dve pravidla, na kterych se stare mapy lamaly:

- **Chodba musi byt nejmene 2 dlazdice vysoka.** Postava je 48 px, jednou
  dlazdici (32 px) se neprotahne.
- **Rimsa nesmi viset primo nad mistem odrazu.** Postava se do ni prastí
  hlavou a skok nedoletí, i kdyz je jinak v dosahu.

`tools/build_levels.py` si tyhle podminky hlida pri skladani mapy,
`tools/reachability.py` je pak overi prochazenim celeho levelu.

### Zasady tvaru

Levely jsou postavene z teras, ne z plosin visicich v prazdnu:

- **Pod hlavni trasou je vzdy hmota.** Terasy jdou od sveho povrchu az na dno
  mapy. Dve terasy se nesmi prekryvat ve sloupcich - kdyz se prekryly, horni
  zasypala chodbu pod sebou.
- **Propast ma dno s bodci**, ne nekonecnou diru.
- **Volne visici rimsa nad chodbou nefunguje.** Rimsa je 3 dlazdice tlusta,
  takze rimsa 3 nad zemi nema pod sebou zadny prostor. Bud patri do hmoty,
  nebo musi byt vys a dat se dosahnout odjinud.
- **Stojici prvky se usazuji az po terenu.** Spawn, dvere, truhly i dekorace
  se zadavaji jen sloupcem a generator si najde povrch sam; drive je dalsi
  terasa prepisovala.

Jedinou vyjimkou je **skala za plachteni** (`Map.glide_perch`) - ta ve
vzduchu visi schvalne. Lezi stranou od hlavni trasy, o kus niz a dal, nez kam
hrac dohodi skokem, takze se na ni da jen doplachtit z hrany nad ni. Sloup
pod ni by pointu zabil (dalo by se na ni vylezt zespoda), proto zadny nema a
je tenci nez terasa, aby byla poznat uz na pohled. Generator si hlida, ze
mezera lezi v pasu mezi `PLAIN_REACH` a `GLIDE_REACH` - tedy ze kridla jsou
opravdu potreba a zaroven to neni skok na pixel. Jsou tri, jedna za akt:
level 5, 9 a 16, na kazde zlata truhla.

### Da se to i zahrat?

`tools/reachability.py` dokazuje, ze cesta **existuje** - hrace si ale na
lianu postavi. `tools/playtest.py` proti tomu hraje jako clovek: rozbehne se
po rimse, skoci v ruznych chvilich, zkusi se chytit, chvili se houpe a pusti
se. Vypise, v kolika procentech pokusu to vyslo:

```
  level  3  liana z rimsy c11r14:  chyceni 73 %   okno na pusteni 15 snimku (0.25 s)   (delka 4 dlazdic)
  level 12  liana z rimsy c39r18:  chyceni 69 %   okno na pusteni 15 snimku (0.25 s)   (delka 4 dlazdic)
```

Hranice je 60 % chyceni a okno aspon 12 snimku v rade, kdy pusteni doleti
na druhou stranu.

Bez toho prochazela liana, kterou se podarilo chytit jen v 16 % skoku, i kdyz
kontrola dohratelnosti level povazovala za v poradku.

### Da se ten boss vubec porazit?

`tools/boss_sim.py` odehraje cely souboj proti kazdemu bossovi **i proti
kazdemu nahodnemu setkani**. Hrac utoci s 75% presnosti a v uhybaci fazi
utika od nejblizsi strely - ale nereaguje kazdy snimek, jen jednou za deset,
aby to bylo blizsi cloveku nez robotovi.

```
  akt 1, LV1, bez zbrane         vyhra 8/8   kol 6.2   stalo 2.5 z 20 HP (12%)
  akt 2, LV3 + rezavy hreb       vyhra 8/8   kol 5.0   stalo 7.5 z 28 HP (27%)
  akt 3, LV5 + cepel             vyhra 8/8   kol 4.0   stalo 6.1 z 36 HP (17%)
  Mirren, LV1 bez zbrane         vyhra 8/8   kol 4.0   stalo 1.1 z 20 HP (6%)
  Grimsby, LV3 + rezavy hreb     vyhra 8/8   kol 3.0   stalo 1.9 z 28 HP (7%)
  Umbriel, LV5 + cepel           vyhra 8/8   kol 3.0   stalo 12.2 z 36 HP (34%)
```

Nahodne setkani musi byt vyrazne levnejsi nez boss - na bosse se hrac
pripravi, sem ho nekdo hodi uprostred levelu. Simulace na tom chytla dve
veci: Grimsbyho rada zubu mela jedinou mezeru a brala 45 % zivota (ted jsou
mezery dve vedle sebe), a Umbrielovy navadene oci byly tak pomale, ze se jim
dalo ujizdet dokola za 0 % - proto k nim pribyl stahujici se prstenec.

Puvodni cisla byla o dost horsi - Korenar (90 HP, utok 8, uhybaci faze az
9 sekund) sel uhrat jen ve **ctyrech pripadech z osmi** a stal 79 % zivota:

```
  akt 2, LV3 + rezavy hreb       vyhra 4/8   kol 5.1   stalo 22.0 z 28 HP (79%)
  akt 3, LV5 + cepel             vyhra 7/8   kol 4.9   stalo 23.2 z 36 HP (65%)
```

Souboje jsou proto zlehcene: bossove maji mene zivotu i utoku, duse je
rychlejsi nez strely, po zasahu ma sekundu nezranitelnosti, zeleny stred
ukazatele utoku je sirsi a uhybaci faze kratsi. Porad se v nich da umrit,
uz to ale neni o nauceni vzoru nazpamet.

### Jsou ty mechaniky k necemu?

`tools/reachability.py` u kazdeho levelu zkusi, jestli se da dohrat **bez**
mustku, **bez** lian, **bez** beden, proudu a portalu a se **zavrenymi**
mrizemi. Kdyz to jde, prvek je jen na ozdobu a nastroj to nahlasi (mustky a
prkna smeji vest jen k truhle - to je odbocka, ne chyba):

```
OK  level  5  'Jantarový lom'  dohratelny
     bedny (1): nutne
```

Bedny se kontroluji pres vsechny polohy, do kterych je hrac dokaze dotlacit
(`explore_crates`): bedna se strka po dlazdicich az k tlacitku, ke zdi, nebo
k hrane, ze ktere spadne, a v kazde takove poloze se level projde znovu.

Diky tomu se chytlo, ze mriz vysoka dve dlazdice se da proste preskocit a ze
se masiv da obejit vrchem. Mriz proto patri do tunelu se stropem a masiv jde
od stropu az na dno.

### Kde vzit kotvu pro plachteni

Dodana animace plachteni je 17 samostatnych PNG ve ctyrech slozkach
(`start`, `flap_up`, `flap_down`, `glide`) a kazdy snimek ma jinak velke
platno - kridla se rozevirají do stran a platno roste s nimi. Kdyby se snimky
zarovnaly podle platna nebo podle obrysu, postava by behem jednoho kmitu
kridel ujela pres pul metru do strany.

`art.boot_anchor()` proto v kazdem snimku najde **boty** - jedinou vyrazne
cervenou vec na postave - a snimek se pak kresli tak, aby boty sedely na
nohou hrace. Hleda se maskou pres barvu (`pygame.mask.from_threshold`), takze
to bezi v C, ne po pixelech v Pythonu; z masky se berou jen kusy u spodni
hrany, protoze do cervena jdou i spicky rohu. Vysledek se kesuje, takze cela
sada je hotova za par milisekund.

Meritko se neodhaduje: snimek se slozenymi kridly (`start_01.png`) se zmensi
tak, aby byl **58 px vysoky** - presne jako snimek chuze. Vsechny ostatni
snimky dostanou stejne meritko, takze plachtici archandel je stejne velky
jako ten chodici.

### Proc se sprity orezavaji

Skoro kazda dodana kresba ma kolem sebe par pruhlednych radku. Kdyz se
takovy obrazek postavi spodni hranou na zem **a jeste se zvetsi**, zvetsi se
s nim i pruhledny okraj - a vec pak visi kousek nad zemi. Takhle levitovaly
lucerny, dvere, paky i truhly. Proto se vsechno kresli az z `art.trimmed()`,
coz je obrazek orezany na viditelne pixely.

Visici plosina (vytah) ma navic nahore lano a teprve pod nim prkno. Hrac
stoji na hornim okraji kolizniho obdelniku, takze kdyby se sprite kreslil od
sveho horniho okraje, jel by asi pul dlazdice nad viditelnym prknem.
`art.deck_top()` najde prvni radek obrazku, ktery je aspon ze 60 % plny - to
je prkno - a vytah se kresli tak, aby tenhle radek sedel presne na kolizni
hrane.

## Textury

Textury jsou volitelne. Kdyz soubor chybi, vykresli se placeholder z palety,
takze hra bezi i bez artu. Ocekavane nazvy v `assets/textures/`:

`player.png`, `tile.png`, `key.png`, `door_open.png`,
`door_locked.png`, `spike.png`, `wall_cracked.png`, `chest.png`, `chest_open.png`,

`boss.png`, `platform.png`

Zvuky v `assets/sounds/` (`.wav` nebo `.ogg`): `jump`, `coin`, `key`, `attack`,
`hurt`, `wall_hit`, `wall_break`, `chest`, `buy`, `boss_shoot`, `boss_hurt`,
`boss_charge`.

## Font

Font se bere z `assets/fonts/` (ted `PixelOperator8.ttf`). Je kresleny na 8 px,
proto se vzdy vykresli v teto velikosti a zvetsi celociselne - jinak by tahy
vysly nestejne siroke. Obrys a stin se pridavaji az po zvetseni.

Stejny font pouziva cela hra vcetne HUD, marketu a bossbaru.

## Sprity

| Soubor | Mrizka | Pouziti |
| --- | --- | --- |
| `characters/idle/idle.png` | 10x1 (46x55) | postava v klidu |
| `characters/walk/walk.png` | 4x6 (45x58) | chuze + snimek pro vzduch |
| `items/coin.png` | 12x1 (16x16) | coiny v menu i vysyp z truhly |
| `background_parallax/` | - | pozadi vsech obrazovek |
| `platform_tiles/`, `cliffs_walls/` | - | zdroj dlazdic terenu |
| `decorations_props/`, `vines/` | - | trsy travy a visici liany |
| `clouds_sky/`, `lanterns_lights/` | - | vyzdoba menu |
| `ruins_structures/`, `nature_environment/` | - | kusy do pozadi levelu |
| `tiles_environment/` 01-28 | - | **zeme**: skalni razitka a travnate okraje terenu |
| `tiles_environment/` 05,08,22,28,42,54,56 | - | koreny visici pod stropy |
| `tiles_environment/` 11-12, 33-45, `decor_extra/` | - | kvetiny na hranach |
| `tiles_environment/` 46-50, 52-53, 58-59, 67 | - | sloupy, oblouky, rozcestniky (`R`) |
| `tiles_environment_57` | - | lampa (`L`) |
| `tiles_environment_71` | - | bodce |
| `tiles_environment/` 61-66 | - | vodopady a gejziry v pozadi 2. aktu |
| `tiles_environment/` 63-73 mraky | - | mraky v pozadi 1. aktu |
| `interactables/` | - | truhla, dvere, mustek, tlacitko, praskla zed |
| `npc/male_char*`, `female_char*` | 3 snimky x 4 smery | postavicky (persony) |
| `npc/Knight-Idle`, `enemies/Orc-Idle` | sheet 7x44 px | animovane persony |
| `npc/npc_friendly_0X`, `npc/girl1_idle` | - | puvodni postavicky |
| `npc/<jmeno>/sprite`, `head_big`, `expr_*` | - | kreslene postavy i s portretem a vyrazy |
| `characters/glide/start`, `flap_up`, `flap_down`, `glide` | 17 PNG | plachteni |
| `interactables_10` | - | prkna mostu a pruchozich plosin |
| `interactables_11` | - | paka |
| `platform_tiles/platform_variants_02` | - | vytah na retezech |
| `platform_tiles_15` | - | drolici se dlazdice |
| `enemies_rock_golem/`, `enemies_plant/`, `enemies_ghost/` | - | bossove 1.-3. aktu |
| `collectibles_items/` | - | ikony predmetu v obchode a batohu |
| `ui_hud/`, `dialogue_box/`, `textbox_styles/` | - | srdicko, coin, klic, ramecky |
| `background_elements/` 03, 04 | - | pozadi 2. a 3. aktu |

Zdrojove sprity postavy koukaji **doleva**, takze se prevraci pri pohledu
doprava - ne naopak.

Kolizni obdelnik hrace je 24x48 - uzsi nez sprite, aby mec a plast trcely ven
a nezasekavaly se o zdi.

Chybi sprity pro **utok, skok a pad**. Dokud nebudou, pouziva se ve vzduchu
jeden snimek z chuze a utok nema vlastni animaci. Nepouzity je zatim jeste
`characters/walk/from idle.png` (prechod z klidu do chuze).

## Vizual

Kamera je **priblizena** (`src/view.py`: `ZOOM = 1.55`): svet se kresli do
mensiho platna a to se zvetsi na canvas. Postava je tak na obrazovce vetsi
a level pusobi blizeji, jako v Undertale nebo Hollow Knightu.

Hra jede na dodanych spritech v `assets/`. Predloha je `assets/menu/` - modra
jeskyne s prosvetlenou sachtou shora, mechovymi plosinami, lianami a lucernami.
Stejne pozadi (`background_parallax_01.png`) pouziva menu, nastaveni, market
i levely.

### Pozadi

Kulisa se **nikdy neroztahuje na vysku levelu**. Maly obrazek natazeny skoro
petkrat byl jen rozmazana kase. Misto toho se pozadi sklada po vrstvach
(`Level._paint_depth`):

1. svisly prechod od stropu jeskyne do hloubky, tonovany podle aktu
2. siroka kulisa **1:1** - pixel pozadi je stejne velky jako pixel terenu
3. pod ni se dal opakuje uz jen spodni pas obrazku (mraky a skalni jehly,
   na kterych neni poznat, kde je nahoru); kazdy druhy pas je prevraceny,
   takze na sebe okraje presne navazuji a nikde neni sev
4. mlha, ktera smerem dolu vse polyka - hloubka je tmava
5. ruiny a stromy do dalky, v 1. aktu mraky, ve 2. vodopady

Obrazek ma kolem sebe tmavy ramecek; pri zrcadleni by z nej byla tenka cara
pres celou obrazovku, takze `PARALLAX_CROP` rezie o pixel tesneji.

Akty se lisi barevnym nadechem (`art.ACT_TINT`) - druhy je zelenkavy,
treti studene fialovy.

### Teren

Teren se **nekresli po dlazdicich**. Kdyby se kazdy blok stampoval zvlast, byla
by v zemi videt mrizka 32x32 - kazdy blok by mel vlastni okraj i vlastni vyrez
textury. `src/terrain.py` proto slozi cely level najednou do jedne vrstvy:

1. z mapy vznikne maska pevnych dlazdic
2. maska se vyplni velkoplosnou skalni texturou (128 px, ne 32)
3. po odkrytych hornich hranach se potahne **souvisly** travnaty pruh
4. silueta dostane tmavy lem, vnitrek se ztmavi smerem do hloubky
5. na hrany se rozsazi trsy a pod previsy visici liany

Hotova vrstva se za behu uz jen posouva, takze to nic nestoji.

### Osvetleni

`src/lighting.py` funguje jako v Hollow Knightu: scena se ztmavi jednou vrstvou
a svetla se z ni **vykousnou**, pak se pridava teply zavoj. Sviti lucerny
(s plapolanim), klic, otevrene truhly, konce lian, boss i sam hrac.

Dve veci, ktere se pri tom daji snadno zkazit:

- Pri `BLEND_RGB_ADD` se **alfa ignoruje** - sila zare musi byt zapocitana uz
  v RGB, jinak kazde svetlo vysviti obraz do bila.
- Kotouc, ktery se odecita od tmy, musi mit RGB **predvynasobene alfou**.
  `BLEND_RGBA_SUB` odecita i barevne kanaly, takze bily kotouc nechaval kolem
  kazdeho svetla ostry kruh.

Vrstvy tmy i zare se drzi mezi snimky - jejich alokace stala vic nez samotne
kresleni svetel (97 -> 165 FPS).

## Nastaveni

V menu pod **Nastaveni**: rezim okna (okno / fullscreen), velikost okna,
vsync a hlasitosti. Uklada se do `settings.json`.

Vyska pohledu je vzdy 640 px, takze postava ma na kazdem rozliseni stejnou
velikost. Sirka se dopocita z pomeru stran okna (`src/view.py`), diky cemu
fullscreen vyplni celou obrazovku bez cernych pruhu - na sirokem monitoru je
proste videt kousek sveta navic. Vse se kresli do canvasu teto velikosti
a ten se az nakonec natahne na okno.

Zamerne se nepouziva `pygame.SCALED`: pri prepinani rezimu za behu pada na
`failed to create renderer`.

## Tym

- Stepan - lead programmer
- [jmeno] - textury a art

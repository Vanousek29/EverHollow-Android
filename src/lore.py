"""Texty lore tabulek - kamennych desek, ktere jdou ve hre prohlednout (E).

Tohle je jediny soubor, kde se texty meni. Kod je nikde jinde nema.

Klic tabulky je "L<cislo levelu>-<poradi v levelu zleva>", takze "L3-1" je
druha deska v tretim levelu. Akt se z cisla levelu dopocita sam (sedm levelu
na akt), podle neho se radi i Denik v pauze.

Pribeh se sklada postupne a nic nerika naplno:
    akt 1   kam Rose spadla, ze se tu pocita a ze se neco zavira do klecí
    akt 2   kdo EverHollow postavil a proc, co drzi koreny a kdo jsou strazci
    akt 3   co je Brana nahoru, co Nebe opravdu vazi a ze uz to tu bylo

Pridat desku: napsat sem dalsi `_tablet(...)` se spravnym klicem a dat 'd'
do mapy v tools/build_levels.py. Deska bez textu se ve hre neukaze.
"""

from dataclasses import dataclass

LEVELS_PER_ACT = 7


@dataclass(frozen=True)
class Tablet:
    key: str
    title: str          # nadpis do Deniku
    lines: list[str]    # strany textu, jak se ctou za sebou

    @property
    def level(self) -> int:
        return int(self.key[1:].split("-")[0])

    @property
    def act(self) -> int:
        # The four Magical Forest chapters are the continuation of act 3,
        # not a new "act 15" just because their IDs start at 102.
        return 3 if self.level >= 102 else (self.level - 1) // LEVELS_PER_ACT + 1


TABLETS: dict[str, Tablet] = {}


def _tablet(key: str, title: str, *lines: str) -> None:
    TABLETS[key] = Tablet(key, title, list(lines))


# =========================================================== akt 1
# Kam to Rose spadla, ze se tu pocita a ze tu neco visi v klecích.

_tablet("L1-0", "Než půjdeš dál",
        "Tohle není jáma. Jáma nemá schody.",
        "Někdo ty schody vytesal. Někdo chtěl, abys šel nahoru.")

_tablet("L1-1", "O padání",
        "Padat umí každý. Je to jediná věc, kterou nás nahoře učili.",
        "Zpátky se neučí nic. To si prý máme vymyslet sami.")

_tablet("L2-0", "Mech",
        "Mech roste tam, kde někdo dlouho stál.",
        "Projdi se tudy a podívej se, kde ho je nejvíc.",
        "Všichni se zastavili na stejném místě. Nikdo tam nestojí dodnes.")

_tablet("L3-0", "Lány provazů",
        "Liány vázali ti, co šli nahoru. Krátké, aby se nehoupaly.",
        "Dlouhé jsou tu taky. Ty vázal někdo, kdo už nahoru nechtěl.")

_tablet("L3-1", "Počet",
        "U dveří stojí počtář. Počítá, kolik nás tam vešlo.",
        "Neptej se ho, kolik nás vyšlo. Není to jeho práce.",
        "Je to práce brány. Brána mlčí.")

_tablet("L4-0", "Studna",
        "Shora sem padaly mince a přání. Mince někdo posbíral.",
        "Přání leží dole a nikomu se nesplnila.",
        "Tvoje přání leží tam s nimi. Jdi okolo.")

_tablet("L5-0", "Klece",
        "Klece jsou zvenku zamčené. To znamená, že si někdo někoho nechal.",
        "Co je uvnitř, nám neublížilo. Nikomu nikdy neublížilo.")

_tablet("L5-1", "Zásada první",
        "Nerozbíjej, co drží. Rozbíjej, co zadržuje.",
        "Mříž zadržuje. Mříž rozbij.")

_tablet("L7-0", "Před arénou",
        "Strážce za těmito dveřmi býval jeden z nás.",
        "Dostal klíč a s ním práci. Práce z něj zbyla.",
        "Jmenoval se jinak. Jméno odevzdal spolu s cestou nahoru.")

# =========================================================== akt 2
# Kdo EverHollow postavil, co drzi koreny a proc jsou tvorecci v klecích.

_tablet("L8-0", "Kdo to tu postavil",
        "Nestavěli jsme to pro vás.",
        "Stavěli jsme to pro ty, co spadnou po vás. A ti pro ty další.",
        "EverHollow roste zdola. Každý přidá jeden schod a zůstane pod ním.")

_tablet("L8-1", "Řetězy",
        "Výtahy tu nejsou proto, aby ti pomohly.",
        "Jsou tu proto, aby bylo vidět, že se stoupat dá.",
        "Rozdíl je menší, než se zdá. Ale je.")

_tablet("L9-0", "Síto",
        "Nebe nás nevyhodilo. Nebe nás přesypalo.",
        "Tohle není vězení, tohle je síto. Síto nesoudí. Síto jen třídí.",
        "Soudí se až nahoře, a soudí se podle toho, co jsi dělal tady.")

_tablet("L10-0", "Dva spínače",
        "Nic tady nejde otevřít jednou rukou. To je úmysl.",
        "Kdo spadl sám, má se naučit, že sám to nestačí.")

_tablet("L10-1", "Kořeny",
        "Pod námi jsou kořeny a drží celý Hollow.",
        "Krmí se tím, kdo se zastaví a zůstane.",
        "Proto je tu tak pohodlné přestat. Nemysli si, že je to tvoje lenost.")

_tablet("L11-0", "Věž",
        "Tuhle věž postavil jeden člověk. Sám, zdola, jeden schod denně.",
        "Nahoru nedošel. Došli jsme po ní my.",
        "Tak to tu funguje. Dokončuje se po někom.")

_tablet("L12-0", "Kořenář",
        "Druhý strážce nechodí za nikým. Jen zalévá.",
        "Nenávidět ho je zbytečné. Kořeny by rostly i bez něj.",
        "Ušetřit ho je taky zbytečné. Ale to se počítá.")

_tablet("L12-1", "Zásada druhá",
        "Kdo projde kolem klece a nezastaví se, projde i kolem brány.",
        "Brána si toho všimne. Brána si všímá jen tohohle.")

_tablet("L14-0", "Před druhou arénou",
        "Strážci nejsou tři. Strážci je jedna práce, kterou někdo dělá.",
        "Až ji dodělá, hledá se další. Hledá se mezi těmi, co došli až sem.")

# =========================================================== akt 3
# Co je Brana nahoru, co Nebe opravdu vazi a ze uz to tu bylo.

_tablet("L15-0", "Hloubka",
        "Třetí akt není nejhlubší místo Hollow. Je nejvyšší.",
        "Že to tak nevypadá, je tím, že nahoru se tu chodí tmou.")

_tablet("L15-1", "Co Nebe váží",
        "Nebe neváží, kolik jsi ušel. To ví i bez tebe.",
        "Váží, kolik jsi za sebou nechal zavřeného.")

_tablet("L16-0", "Bodce",
        "Bodce tu nejsou od strážců. Ty tu byly dřív.",
        "Hollow si je udělal sám, jako se kůže udělá tvrdá tam, kde dřela.")

_tablet("L17-0", "Tři rokle",
        "Tři rokle, tři liány, tři strážci, tři akty.",
        "Trojka tu není kouzlo. Trojka je tolik, kolik vydrží jeden člověk.")

_tablet("L17-1", "Brána nahoru",
        "Brána není zamčená. Nikdy nebyla.",
        "Jen se před ní stojí a čeká, až někdo řekne, že můžeš.",
        "Nikdo tam není. Ta samota je ta zkouška.")

_tablet("L18-0", "Šachta",
        "Odsud už nikdo nepadá. Tady už se jen čeká.",
        "Čeká se na někoho, kdo půjde dál a nepřestane.",
        "Zkoušelo se to mockrát. Proto to ticho.")

_tablet("L19-0", "Škleb",
        "Poslední strážce se usmívá. Má k tomu důvod a nepoví ti ho.",
        "Nedívej se mu na zuby. Dívej se mu do očí.",
        "V očích má to, co uvidíš, až se otočíš od brány dolů.")

_tablet("L19-1", "Zásada třetí",
        "Nahoru se dojde vždycky. Otázka je, s kým.",
        "Kdo přijde sám, toho se Nebe zeptá, kdo to přichází.",
        "Kdo přijde s někým, tomu odpoví ti, co jdou s ním.")

_tablet("L21-0", "Poslední deska",
        "Tahle deska je nejnovější. Tesal ji ten, kdo tu byl před tebou.",
        "Došel až sem. Pak dostal klíč a práci.",
        "Až dojdeš k bráně, nedívej se na klíč. Dívej se, kdo stojí za tebou.")


# --- co z toho potrebuje zbytek hry ---------------------------------------
def key_for(level_index: int, order: int) -> str:
    """Klic desky podle levelu a poradi zleva."""
    return f"L{level_index}-{order}"


def get(key: str) -> Tablet | None:
    return TABLETS.get(key)


def act_of(key: str) -> int:
    tablet = TABLETS.get(key)
    return tablet.act if tablet is not None else 0


def by_act(keys) -> list[tuple[int, list[Tablet]]]:
    """Desky rozdelene po aktech, serazene - pro Denik.

    `keys` jsou klice, ktere uz hrac precetl; co neni v TABLETS, se
    preskakuje (treba stary sav s klicem, ktery uz v textech neni).
    """
    found: dict[int, list[Tablet]] = {}
    for key in keys:
        tablet = TABLETS.get(key)
        if tablet is None:
            continue
        found.setdefault(tablet.act, []).append(tablet)
    for tablets in found.values():
        tablets.sort(key=lambda item: (item.level, item.key))
    return sorted(found.items())


def total() -> int:
    return len(TABLETS)

# Průsmyk: fragmenty, nikoli vysvětlení. Odpovědi patří do hradu.
_tablet("L105-0", "O třech zvonech",
        "Na cestu do Černotrnu stačí tři zvony. Čtvrtý nikdo neodlil.",
        "Jenže někdy za nocí přesto zní.")

_tablet("L105-1", "Na rubu brány",
        "Kdo tady zavíral mříže, držel klíč z druhé strany.",
        "Do kamene je vyryto jediné slovo: POČKEJ.")

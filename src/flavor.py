"""Co rekne hra, kdyz si hrac neco prohledne (akce `interact` u veci).

Jako v Undertale: lucerna, sloup nebo sud maji svou vetu. Nejsou to navody -
o ovladani a mechanikach se nemluvi (to patri do obrazovky Ovladani a pauzy).
Veci jen dokresluji svet: jeskyni pod nebem, kam spadl archandel, a stopy
vseho, co tu bylo pred nim.

Kazda vec ma par vet a pri dalsim prohlednuti rekne dalsi; ktera je prvni,
zalezi na tom, kde vec stoji, aby dve lucerny vedle sebe nemluvily stejne.
"""

from src import art

LANTERN = [
    "* Lucerna. Někdo ji tu zapálil a odešel dřív, než dohořela.",
    "* Plamen se ani nehne. Vítr sem dolů nechodí.",
    "* Na sloupku je vyrytý malý anděl. Má zlomené křídlo.",
    "* Sklo je teplé. Jediná teplá věc široko daleko.",
]
COLUMN = [
    "* Sloup ze staré brány. Kdysi stál mnohem výš.",
    "* Kámen je hladký, jako by po něm dlouho stékalo světlo.",
    "* Někdo do sloupu vyškrábal čárky. Počítal dny. Pak přestal.",
]
ARCH = [
    "* Oblouk bez zdi. Vede odnikud nikam.",
    "* Pod obloukem je chladněji. Možná tudy kdysi foukalo z nebe.",
]
SMALL_RUIN = [
    "* Zbytek něčeho, co tu stálo dřív než jeskyně.",
    "* Mech to pomalu bere zpátky.",
]
BARREL = [
    "* Sud. Voní po jablkách, která už dávno nejsou.",
    "* Na dně něco šplouchá. Radši to nech být.",
]
SIGNPOST = [
    "* Cedule. Písmo je smyté, zbyla jen šipka nahoru.",
    "* Na rubu cedule je vyrytý cizí podpis. Taky šel nahoru.",
]
CRYSTAL = [
    "* Krystal. Uvnitř se pomalu otáčí kousek nebe.",
    "* Když se na krystal díváš dlouho, díváš se vlastně nahoru.",
]
TREE = [
    "* Strom roste z kamene. Tvrdohlavě.",
    "* V kůře je zaseknuté bílé pírko. Není tvoje. Nebo je?",
]
BENCH = [
    "* Kamenná lavička. Někdo ji sem dotáhl, aby se tu dalo chvíli sedět.",
    "* Břečťan už si ji vzal zpátky. Sedět se na ní pořád dá.",
    "* V opěradle je prohlubeň po zádech. Po hodně zádech.",
    "* Pod lavičkou leží pírko. Staré, šedé, cizí.",
]
DOOR_LOCKED = [
    "* Dveře nepovolí. Ve dřevě je vypálený obrys klíče.",
    "* Za dveřmi je slyšet vítr. Vítr odněkud shora.",
]
CHEST_EMPTY = [
    "* Prázdná truhla. Zbylo jen dno a vůně cedru.",
]

# soubor dekorace -> repliky
BY_SOURCE = {art.LAMP_POST: LANTERN, art.BARREL: BARREL, art.SIGNPOST: SIGNPOST}
for _path in art.RUIN_COLUMNS:
    BY_SOURCE[_path] = COLUMN
for _path in art.RUIN_ARCHES:
    BY_SOURCE[_path] = ARCH
for _path in art.RUIN_SMALL:
    BY_SOURCE[_path] = SMALL_RUIN
BY_SOURCE["tiles_environment/tiles_environment_29.png"] = CRYSTAL
BY_SOURCE["decorations_props/decorations_props_02.png"] = TREE
BY_SOURCE["decor_extra/decor_extra_05.png"] = TREE
BY_SOURCE[art.CRYSTAL_TUFT] = CRYSTAL
for _path in art.BENCHES:
    BY_SOURCE[_path] = BENCH


def line_for(lines: list[str], seed: int, visits: int) -> str:
    return lines[(seed + visits) % len(lines)]


def for_prop(source: str) -> list[str]:
    return BY_SOURCE.get(source, SMALL_RUIN)

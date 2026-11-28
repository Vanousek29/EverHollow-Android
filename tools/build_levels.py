"""Vygeneruje textove mapy levelu do levels/.

Mapy jdou upravovat i rucne - tenhle skript je jen pohodlnejsi zpusob, jak je
poskladat, a hlavne si hlida, ze na sebe rimsy dosahnou.

Dosah postavy (24x48 px na dlazdicich 32 px) je zmereny, ne odhadnuty - viz
tools/reachability.py. Kolik dlazdic mezery jeste preskoci podle toho, o kolik
zaroven stoupa:

    +0 nahoru -> mezera az 8        +2 nahoru -> mezera az 5
    +1 nahoru -> mezera az 7        +3 nahoru -> mezera az 3
    +4 nahoru uz nedoskoci vubec

Smerem **dolu** ma archandel jeste kridla: kdyz pri padu drzi skok,
plachti a doletí zhruba dvakrat dal. Zmereno stejnou fyzikou:

    o kolik niz    doskoci      doplachti
        0             5            10
        1             5            12
        2             5            14
        3             5            16
        4             6            18
        5             6            20
        6             6            21

Z toho se da postavit odmena, kterou bez kridel nejde sebrat - viz
`Map.glide_perch`. Mezera mezi obema sloupci je siroka, takze takova rimsa
neni o presnost na pixel.

Chodba musi byt nejmene 2 dlazdice vysoka, jinak se postava neprotahne.

Klece s tvorecky ('t', viz src/rescue.py) patri tam, kam se musi zajit
naschval: do zazdenych komor, na rimsy za plachteni, za mrize, na ostruvky
nad hlavni trasou a za dvere. Kazdy bezny level jich ma 2-6 a `issues()`
to hlida; ze se na kazdou da doseknout, overi tools/reachability.py.

Lore tabulky ('d') naopak stoji u cesty - maji se precist, ne hledat. Kazdy
bezny level ma jednu nebo dve. Jejich texty jsou v src/lore.py pod klicem
"L<level>-<poradi zleva>", takze **na poradi sloupcu zalezi**: kdyz se
tabulka presune, presune se jí i text. `Map.tablet_problems` hlida, aby
deska stala na pevne zemi, nebyla zazdena, nestala v draze bedny a mela
kolem sebe volno: dlazdici od cehokoli a dve od NPC, paky, hvezdy, dveri,
brany a velkych kulis (jinak se E pere o to, co se ma stat).

Zasady tvaru, aby level nevypadal jako prkna visici v prazdnu:
  * pod hlavni trasou je porad hmota - terasy, ne samostatne plosiny
  * rimsa vyrusta ze steny nebo ma pod sebou sloup
  * propast ma dno s bodci, ne nekonecnou diru
  * mriz patri do tunelu se stropem, jinak se proste preskoci
  * mustek ma smysl jen tam, kde je vystup vyssi nez 3 dlazdice
  * liana jen tam, kde se propast neda preskocit ani obejit

Spusteni:  python tools/build_levels.py
"""

import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEVEL_DIR = os.path.join(ROOT, "levels")

# o kolik dlazdic nahoru -> jak sirokou mezeru to jeste prekona
ENVELOPE = {0: 8, 1: 7, 2: 5, 3: 3}
MAX_CLIMB = max(ENVELOPE)
LEDGE_DEPTH = 3      # rimsy jsou tluste, aby pusobily jako kus skaly

# Plachteni dolu: o kolik dlazdic niz -> jak daleko to hrac jeste dotahne.
# Mereno stejnou fyzikou jako ENVELOPE (viz tabulka v hlavicce souboru).
GLIDE_REACH = {0: 10, 1: 12, 2: 14, 3: 16, 4: 18, 5: 20, 6: 21}
# A jak daleko dohodi bez kridel, kdyz pada - pod tim by rimsa nebyla odmena
# za plachteni, ale obycejny skok.
PLAIN_REACH = {0: 5, 1: 5, 2: 5, 3: 5, 4: 6, 5: 6, 6: 6}
GLIDE_MARGIN = 2     # jak daleko za bezny doskok zacina rimsa za odmenu


def step_ok(climb: int, gap: int) -> bool:
    """Da se z jedne rimsy doskocit na druhou? `climb` kladne = nahoru.

    Vyska se resi driv nez mezera: i kdyz se rimsy prekryvaji, ctyri dlazdice
    nahoru uz postava nevyskoci.
    """
    if climb > MAX_CLIMB:
        return False
    if gap < 0:
        return True                      # rimsy se prekryvaji
    if climb <= 0:
        return gap <= ENVELOPE[0]        # dolu je to vzdy snazsi
    return gap <= ENVELOPE[climb]


class Ledge:
    """Plosina, na ktere postava stoji. `row` je radek jejiho povrchu."""

    def __init__(self, row: int, col: int, width: int):
        self.row = row
        self.col = col
        self.width = width

    @property
    def right(self) -> int:
        return self.col + self.width - 1

    def __repr__(self) -> str:
        return f"rimsa r{self.row} c{self.col}-{self.right}"


class Map:
    APPROACH = 4     # dlazdic podlahy pred vchodem do komory

    def __init__(self, width: int, height: int, name: str):
        self.width = width
        self.height = height
        self.name = name
        self.grid = [["."] * width for _ in range(height)]
        self.problems: list[str] = []
        # Stojici prvky se neusazuji hned, ale az po celem terenu. Kdyz se
        # kladly prubezne, dalsi terasa je prepsala a level pak nemel spawn.
        self.pending: list[tuple[int, str]] = []
        self.pending_coins: list[tuple[int, int]] = []

    # --- zaklad ---
    def put(self, col: int, row: int, char: str) -> None:
        if 0 <= col < self.width and 0 <= row < self.height:
            self.grid[row][col] = char

    def at(self, col: int, row: int) -> str:
        if 0 <= col < self.width and 0 <= row < self.height:
            return self.grid[row][col]
        return "#"

    def solid(self, col: int, row: int) -> bool:
        # 'o' je drolici se dlazdice - pevna, dokud na ni nekdo nestoupne;
        # 'q' je bedna - pevna, dokud ji nekdo neodtlaci
        return self.at(col, row) in "#Xghijoq"

    def supported(self, col: int, row: int) -> bool:
        """Ma prvek na (col,row) pod sebou neco, na cem muze stat?"""
        return self.solid(col, row + 1) or self.at(col, row + 1) in "_-~+*efxy"

    def carve(self, row: int, col: int, width: int, height: int = 1) -> None:
        for r in range(row, row + height):
            for c in range(col, col + width):
                self.put(c, r, ".")

    # --- hmota ---
    def slab(self, row: int, col: int, width: int, depth: int = LEDGE_DEPTH) -> Ledge:
        """Rimsa. Ve vychozim stavu tlusta, aby vypadala jako kus skaly."""
        for d in range(depth):
            for c in range(col, col + width):
                self.put(c, row + d, "#")
        return Ledge(row, col, width)

    def ground(self, row: int, col: int, width: int) -> Ledge:
        """Terasa - hmota od daneho radku az na dno mapy."""
        return self.slab(row, col, width, depth=self.height - row)

    def wall(self, col: int, top: int, width: int = 2) -> None:
        """Stena od daneho radku dolu na dno. Deli level na casti."""
        for c in range(col, col + width):
            for r in range(top, self.height):
                self.put(c, r, "#")

    def pillar(self, ledge: Ledge, col: int, width: int = 2) -> None:
        """Sloup pod rimsou az na dno - aby rimsa nevisela v prazdnu."""
        for c in range(col, col + width):
            for r in range(ledge.row + LEDGE_DEPTH, self.height):
                if self.at(c, r) == ".":
                    self.put(c, r, "#")

    def shelf(self, row: int, col: int, width: int, support: int) -> Ledge:
        """Rimsa se sloupem pod sebou."""
        ledge = self.slab(row, col, width)
        self.pillar(ledge, support)
        return ledge

    def glide_perch(self, launch: Ledge, gap: int, drop: int, width: int = 4,
                    depth: int = 2, content: str = "Z") -> Ledge:
        """Rimsa za odmenu, na kterou se da jen doplachtit.

        Zavesi se napravo od `launch`, o `drop` dlazdic niz a `gap` dlazdic
        daleko. Mezera je zamerne sirsi, nez kam hrac dohodi obycejnym
        skokem, ale pohodlne v dosahu plachteni - kdo na hrane podrzi skok,
        doletí; kdo ne, spadne dolu a zkusi to znova.

        Neni na hlavni trase, takze se `connect` nepouziva - nedosazitelnost
        obycejnym skokem je tady pointa, ne chyba.

        Jako jediny prvek v souboru **visi ve vzduchu** a nema pod sebou
        sloup. Je to zamerne: se sloupem by se na ni dalo vylezt zespoda a
        kridla by nebyla k nicemu. Proto je taky tenka - aby byla poznat od
        obycejne terasy uz na pohled.
        """
        plain = PLAIN_REACH.get(drop, PLAIN_REACH[max(PLAIN_REACH)])
        reach = GLIDE_REACH.get(drop, GLIDE_REACH[max(GLIDE_REACH)])
        where = f"({launch.right + 1 + gap},{launch.row + drop})"
        if gap <= plain + GLIDE_MARGIN:
            self.problems.append(
                f"rimsa za plachteni na {where}: mezera {gap} je v dosahu "
                f"skoku ({plain}) - kridla tam nejsou potreba"
            )
        if gap > reach - GLIDE_MARGIN:
            self.problems.append(
                f"rimsa za plachteni na {where}: mezera {gap} je za hranou "
                f"plachteni ({reach}) - nedoletí se tam"
            )

        col = launch.right + 1 + gap
        row = launch.row + drop
        ledge = self.slab(row, col, width, depth=depth)
        self.stand(col + width // 2, content)
        return ledge

    def pit(self, row: int, col: int, width: int, depth: int = 4) -> None:
        """Propast s bodci na dne - ma dno, neni to nekonecna dira."""
        self.carve(row, col, width, height=depth)
        for c in range(col, col + width):
            self.put(c, row + depth - 1, "^")
        # pod bodci je skala az na dno mapy, at nevisi v prazdnu
        if row + depth < self.height:
            self.slab(row + depth, col, width, depth=self.height - row - depth)

    def spikes(self, row: int, col: int, width: int) -> None:
        for c in range(col, col + width):
            self.put(c, row, "^")

    def tunnel(self, row: int, col: int, width: int, height: int = 2) -> None:
        """Vodorovna chodba skrz hmotu. Nad ni zustava strop."""
        self.carve(row, col, width, height=height)

    # --- navaznost ---
    def chain(self, ledges: list[tuple[int, int, int]]) -> list[Ledge]:
        built = [self.slab(row, col, width) for row, col, width in ledges]
        for before, after in zip(built, built[1:]):
            self.connect(before, after)
        return built

    def connect(self, before: Ledge, after: Ledge) -> None:
        if after.col >= before.col:
            gap = after.col - before.right - 1
        else:
            gap = before.col - after.right - 1
        climb = before.row - after.row
        if not step_ok(climb, gap):
            self.problems.append(
                f"z {before} na {after} se nedoskoci (nahoru {climb}, mezera {gap})"
            )

    # --- puzzle prvky ---
    def terraces(self, col: int, floor: int, sections: list[tuple[int, int]]) -> None:
        """Cut or raise consecutive landings relative to an existing solid floor."""
        for width, drop in sections:
            if drop > 0:
                self.carve(floor, col, width, height=drop)
            elif drop < 0:
                self.slab(floor + drop, col, width, depth=-drop)
            col += width

    def pocket(self, row: int, col: int, inner: int = 5, side: int = 1,
               content: str = "Z") -> Ledge:
        """Zazdena komora. Vraci rimsu, ze ktere se do ni jde.

        `content` je to, co v komore lezi - ve vychozim stavu zlata truhla,
        ale stejne tak to muze byt tlacitko. Zazdene tlacitko je totiz jediny
        zpusob, jak schovat spinac tak, aby ho hrac musel opravdu hledat:
        prasklou zed je videt, ale co je za ni, uz ne.
        """
        total = inner + 2
        floor_row = row + 2
        floor_left = col if side > 0 else col - self.APPROACH

        self.slab(floor_row, floor_left, total + self.APPROACH)
        self.slab(row - 1, col, total, depth=2)
        self.carve(row, col + 1, inner, height=2)

        approach_col = col + total if side > 0 else col - self.APPROACH
        self.carve(row, approach_col, self.APPROACH, height=2)

        back = col if side > 0 else col + total - 1
        entrance = col + total - 1 if side > 0 else col
        for r in (row, row + 1):
            self.put(back, r, "#")
            self.put(entrance, r, "X")

        self.put(back + side, row + 1, content)
        return Ledge(floor_row, approach_col, self.APPROACH)

    # Skupiny spinacu (viz src/puzzle.py): 0 = b/l, 1 = c/k jsou bezna
    # tlacitka a paky; 2 = m, 3 = n jsou pridrzovaci tlacitka. Mriz, vytah a
    # most maji pro kazdou skupinu vlastni znak.
    GROUP_CHARS = {
        "plate": "bc", "hold": "??mn", "lever": "lk",
        "gate": "ghij", "lift": "efxy", "bridge": "-~+*",
    }

    def plate(self, col: int, row: int, group: int = 0) -> None:
        self.put(col, row, self.GROUP_CHARS["plate"][group])

    def hold_plate(self, col: int, row: int, group: int = 2) -> None:
        """Pridrzovaci tlacitko - drzi skupinu jen dokud na nem neco lezi."""
        self.put(col, row, self.GROUP_CHARS["hold"][group])

    def crate(self, col: int, row: int) -> None:
        """Bedna na tlaceni. Musi stat na zemi."""
        self.put(col, row, "q")

    def updraft(self, col: int, row: int, height: int) -> None:
        """Vzdusny proud: sloupec od `row` dolu, gejzir sedi na zemi pod nim."""
        for r in range(row, row + height):
            if self.at(col, r) != ".":
                self.problems.append(f"proud na ({col},{r}) ma v ceste '{self.at(col, r)}'")
            self.put(col, r, "w")
        if not self.solid(col, row + height):
            self.problems.append(f"gejzir na ({col},{row + height - 1}) nema pod sebou zem")

    def portal(self, col: int, pair: int = 0) -> None:
        """Brana; dve brany stejneho paru jsou propojene. Stoji na zemi."""
        self.stand(col, "@&"[pair])

    def stalactite(self, col: int, bottom: int, width: int = 3) -> None:
        """Skalni jazyk od stropu mapy az po `bottom` - liana ma z ceho viset."""
        for c in range(col - width // 2, col - width // 2 + width):
            for r in range(0, bottom + 1):
                self.put(c, r, "#")

    def lever(self, col: int, group: int = 0) -> None:
        self.stand(col, self.GROUP_CHARS["lever"][group])

    def gate(self, col: int, row: int, height: int = 2, group: int = 0) -> None:
        """Mriz pres chodbu. Musi byt v tunelu, jinak ji hrac preskoci."""
        for r in range(row, row + height):
            self.put(col, r, self.GROUP_CHARS["gate"][group])
        if not self.solid(col, row - 1):
            self.problems.append(
                f"mriz na ({col},{row}) nema nad sebou strop - da se preskocit"
            )

    def lift(self, col: int, row: int, width: int, rise: int, group: int = 0) -> None:
        """Vytah: plosina na `row`, po sepnuti dojede o `rise` radku nahoru
        (zaporne = dolu). Cely sloupec mezi tim musi byt volny."""
        char = self.GROUP_CHARS["lift"][group]
        for c in range(col, col + width):
            self.put(c, row, char)
        target = row - rise
        self.put(col, target, "E")
        low, high = sorted((row, target))
        for c in range(col, col + width):
            for r in range(low, high + 1):
                if self.at(c, r) not in ".E" + char:
                    self.problems.append(f"vytah na ({col},{row}) ma v ceste '{self.at(c, r)}' na ({c},{r})")

    def bridge(self, row: int, col: int, width: int, group: int = 0) -> None:
        """Most pres propast - prkna se vysunou po sepnuti. Na obou koncich
        musi byt zem ve stejnem radku."""
        char = self.GROUP_CHARS["bridge"][group]
        for c in range(col, col + width):
            self.put(c, row, char)
        if not (self.solid(col - 1, row) and self.solid(col + width, row)):
            self.problems.append(f"most na ({col},{row}) nema na obou koncich zem")

    def crumble(self, row: int, col: int, width: int) -> None:
        for c in range(col, col + width):
            self.put(c, row, "o")

    def oneway(self, row: int, col: int, width: int) -> None:
        """Pruchozi plosina - da se na ni vyskocit zespodu."""
        for c in range(col, col + width):
            self.put(c, row, "_")

    def spring(self, col: int, row: int) -> None:
        self.put(col, row, "s")

    def vine(self, col: int, row: int, length: int = 4) -> None:
        """Liana visici z daneho radku. Delku urcuje sloupec znaku 'v'.

        Kratka (3-4 dlazdice): kmit trva sekundu a hrac po ni nesjizdi pul
        obrazovky. Nad kotvou musi byt skala - jinak visi z niceho."""
        for r in range(row, row + length):
            self.put(col, r, "v")
        if not self.solid(col, row - 1):
            self.problems.append(f"liana na ({col},{row}) nema nad sebou skalu")

    def gorge(self, row: int, col: int, width: int, vine_col: int, depth: int = 5,
              length: int = 4) -> None:
        """Rokle s bodci na dne, pres kterou vede jen liana: propast od
        radku `row` (povrch rims po stranach), liana ukotvena 4 radky nad
        povrchem a skalni jazyk od stropu, ze ktereho visi."""
        self.pit(row + 1, col, width, depth=depth)
        anchor = row - length
        self.stalactite(vine_col, anchor - 1, width=3)
        self.vine(vine_col, anchor, length)

    def surface_row(self, col: int) -> int | None:
        """Radek povrchu v danem sloupci - prvni hmota shora."""
        for row in range(self.height):
            if self.solid(col, row):
                return row
        return None

    def stand(self, col: int, char: str) -> None:
        """Zaradi znak k usazeni na povrch v danem sloupci.

        Rucne zadavany radek se po kazde uprave terenu rozesel a prvky pak
        bud visely ve vzduchu, nebo prepsaly spawn ci bosse.
        """
        self.pending.append((col, char))

    def _settle(self) -> None:
        """Usadi vsechny cekajici prvky na hotovy teren, pak mince do volna."""
        for col, char in self.pending:
            self._settle_one(col, char)
        self.pending.clear()
        for col, row in self.pending_coins:
            if self.at(col, row) == ".":
                self.put(col, row, "C")
        self.pending_coins.clear()

    def _settle_one(self, col: int, char: str) -> None:
        row = self.surface_row(col)
        if row is None or row == 0:
            self.problems.append(f"{char}: sloupec {col} nema povrch")
            return
        if self.at(col, row - 1) != ".":
            self.problems.append(
                f"{char}: na ({col},{row - 1}) uz je '{self.at(col, row - 1)}'"
            )
            return
        self.put(col, row - 1, char)

    # --- stopy minci (Rayman) a ukladaci hvezdy (Undertale) ---
    #
    # Mince nelezi nahodne. Jako Tingy v Raymanovi kresli cestu: oblouk nad
    # propasti ukazuje, kam a jak vysoko skocit, sloupec nad mustkem nebo
    # gejzirem, ze to vynese nahoru, kyvadlo kolem liany, kudy se zhoupnout,
    # a cara k prasklne zdi, ze za ni neco je. Kladou se az po usazeni
    # vseho ostatniho a jen do prazdnych bunek - nic neprepisou.
    # tools/reachability.py pak overi, ze se da sebrat kazda.

    def coin(self, col: int, row: int) -> None:
        self.pending_coins.append((col, row))

    def coin_line(self, row: int, col0: int, col1: int, step: int = 1) -> None:
        """Rada minci v jednom radku (vcetne obou koncu)."""
        for col in range(min(col0, col1), max(col0, col1) + 1, step):
            self.coin(col, row)

    def coin_column(self, col: int, top: int, bottom: int) -> None:
        """Sloupec minci - nad mustkem nebo gejzirem ukazuje cestu nahoru."""
        for row in range(top, bottom + 1):
            self.coin(col, row)

    def coin_arc(self, col0: int, col1: int, ground0: int, ground1: int,
                 peak: float = 2.0) -> None:
        """Oblouk minci nad skokem z rimsy na rimsu.

        `ground0`/`ground1` jsou povrchy rims (prvni pevny radek). Mince jdou
        radek nad povrchem - kudy jde hrudnik postavy - a uprostred se
        zvednou o `peak` dlazdic, presne jako let skoku."""
        span = abs(col1 - col0) or 1
        step = 1 if col1 >= col0 else -1
        for i in range(span + 1):
            t = i / span
            row = (ground0 - 1) + (ground1 - ground0) * t - peak * 4 * t * (1 - t)
            self.coin(col0 + i * step, round(row))

    def coin_swing(self, vine_col: int, top_row: int, length: int = 4,
                   angles: tuple = (-0.85, -0.45, 0.0, 0.45, 0.85)) -> None:
        """Mince po draze houpani na liane. `top_row` je prvni radek liany."""
        import math
        anchor_x = vine_col * 32 + 16
        anchor_y = (top_row + 1) * 32
        radius = length * 32 + 24          # stred postavy visi pod uchopem
        for angle in angles:
            x = anchor_x + math.sin(angle) * radius
            y = anchor_y + math.cos(angle) * radius
            self.coin(int(x // 32), int(y // 32))

    def save_star(self, col: int) -> None:
        """Ukladaci hvezda: kontrolni bod pri dotyku, ulozeni akci `interact`."""
        self.stand(col, "S")

    def cage(self, col: int, row: int) -> None:
        """Klec s tvoreckem na danou dlazdici (src/rescue.py).

        Radek se zadava rucne, ne pres `stand` - klece patri na rimsy a do
        komor uprostred mapy, kde povrch sloupce vede jinam.
        """
        self.put(col, row, "t")

    def cages(self, spots: list[tuple[int, int]]) -> None:
        for col, row in spots:
            self.cage(col, row)

    def tablet(self, col: int, row: int) -> None:
        """Kamenna deska s lore textem (src/lore.py).

        Poradi zleva doprava urcuje klic textu, takze presun tabulky jinam
        znamena i jiny text - radeji se pridava na konec levelu. Kam deska
        smi a kam ne, hlida `tablet_problems`.
        """
        self.put(col, row, "d")

    # Deska se cte zblizka a ma byt videt, takze potrebuje kolem sebe volno.
    # Driv stala natesno u truhel, NPC, lucern a dveri: splyvala s nimi a u
    # NPC se E pralo o to, jestli se mluvi, nebo cte (mluveni ma prednost,
    # takze desku nebylo jak precist). V levelu 1 dokonce skoncila uvnitr
    # zazdene komory s tlacitkem, v levelech 10 a 15 v draze bedny k
    # modremu tlacitku.
    TABLET_GAP = 1           # o tolik dlazdic od jakekoli veci na zemi
    TABLET_WIDE_GAP = 2      # a o tolik od veci s vlastnim E, dveri a velkych kulis
    TABLET_WIDE = "NMlkSDU@&<>123"

    def open_cells(self) -> set[tuple[int, int]]:
        """Bunky, kam se da dojit od spawnu bez rozbijeni zdi.

        Hruby flood fill pres vsechno krome skaly a prasklych zdi - nejde o
        fyziku skoku (tu overuje tools/reachability.py), jen o to, jestli
        neco neni zazdene. Mrize, mosty a bedny se berou jako pruchozi,
        protoze se behem hry otevrou nebo odsunou, a brany (portaly) vedou
        ke sve dvojici.
        """
        start = None
        portals: dict[str, list[tuple[int, int]]] = {}
        for row in range(self.height):
            for col in range(self.width):
                char = self.grid[row][col]
                if char == "P":
                    start = (col, row)
                elif char in "@&":
                    portals.setdefault(char, []).append((col, row))
        if start is None:
            return set()
        seen = {start}
        todo = [start]
        while todo:
            col, row = todo.pop()
            jumps = portals.get(self.grid[row][col], []) if self.at(col, row) in "@&" else []
            for nxt in ((col + 1, row), (col - 1, row), (col, row + 1), (col, row - 1), *jumps):
                if nxt in seen or self.at(*nxt) in "#X":
                    continue
                seen.add(nxt)
                todo.append(nxt)
        return seen

    def tablet_problems(self, col: int, row: int, reachable: set | None = None) -> list[str]:
        """Proc deska na (col,row) stoji spatne - prazdny seznam, kdyz dobre."""
        where = f"deska na ({col},{row})"
        problems = []
        if self.at(col, row + 1) != "#":
            # na prknech, mostu ani vytahu ne - ty jsou mimo hlavni cestu
            # nebo se hybou
            problems.append(f"{where} nestoji na pevne zemi")
        if reachable is not None and (col, row) not in reachable:
            problems.append(f"{where} je zazdena - deska ma byt u cesty, ne schovana")
        for dc in range(-self.TABLET_WIDE_GAP, self.TABLET_WIDE_GAP + 1):
            if dc == 0:
                continue
            for dr in (-1, 0):
                char = self.at(col + dc, row + dr)
                if char in ".C#":
                    continue
                if abs(dc) <= self.TABLET_GAP or char in self.TABLET_WIDE:
                    problems.append(f"{where} je natesno u '{char}' ({col + dc},{row + dr})")
        # Bedna jede k pridrzovacimu tlacitku po zemi - deska mezi nimi by
        # byla pod ni. Skala mezi bednou a tlacitkem znamena, ze tahle bedna
        # k nemu nejede (treba bedna jako schod na rimsu).
        line = self.grid[row]
        for crate in (c for c, char in enumerate(line) if char == "q"):
            for plate in (c for c, char in enumerate(line) if char in "mn"):
                left, right = min(crate, plate), max(crate, plate)
                if not left < col < right:
                    continue
                if any(self.solid(c, row) for c in range(left + 1, right) if c != crate):
                    continue
                problems.append(f"{where} je v draze bedny k tlacitku ({crate}->{plate})")
        return problems

    def lantern(self, col: int) -> None:
        self.stand(col, "L")

    def npc(self, col: int) -> None:
        """Postavicka, se kterou se da mluvit. Druh se stridá podle poradi."""
        self.stand(col, "N")

    def merchant(self, col: int) -> None:
        self.stand(col, "M")

    def ruin(self, col: int) -> None:
        self.stand(col, "U")

    # --- kontrola ---
    def thin_gaps(self) -> list[str]:
        """Najde mezery nizsi nez dve dlazdice.

        Postava je 48 px vysoka, takze jednou dlazdici (32 px) neprojde -
        takova mezera je mrtvy prostor a obvykle znamena, ze rimsa visi
        moc nizko nad cestou pod sebou.
        """
        found = []
        for col in range(self.width):
            run = 0
            for row in range(self.height):
                if self.solid(col, row):
                    if 0 < run < 2:
                        found.append((col, row - run, run))
                    run = 0
                else:
                    run += 1
        # hlasi se jen zacatky souvislych useku, at vypis neni na kilometr
        reported = []
        seen_cols = set()
        for col, row, run in found:
            if (col - 1, row) in seen_cols:
                seen_cols.add((col, row))
                continue
            seen_cols.add((col, row))
            reported.append(f"mezera vysoka {run} dlazdici u ({col},{row}) - neprojde se")
        return reported

    def issues(self) -> list[str]:
        self._settle()
        problems = list(self.problems)
        problems.extend(self.thin_gaps())

        for row in range(self.height):
            for col in range(self.width):
                char = self.grid[row][col]
                if char in "PTZLUlkNMq@&Std":
                    if not self.supported(col, row):
                        problems.append(f"{char} na ({col},{row}) nema pod sebou zem")
                if char in "PLUlkNM@&Std" and self.solid(col, row - 1):
                    problems.append(f"{char} na ({col},{row}) nema nad sebou misto")
                if char in "@&" and self.solid(col, row - 2):
                    problems.append(f"brana na ({col},{row}) je nizka - potrebuje 2 volne radky")
                if char in "bcmn" and not self.solid(col, row + 1):
                    problems.append(f"tlacitko na ({col},{row}) nema pod sebou zem")
                if char in "o_" and self.solid(col, row - 1):
                    problems.append(f"plosina '{char}' na ({col},{row}) je zarostla shora")
                if char == "D":
                    if not self.solid(col, row + 1):
                        problems.append(f"D na ({col},{row}) nema pod sebou zem")
                    if self.solid(col, row - 1):
                        problems.append(f"D na ({col},{row}) je zarostle shora")

        for pair in "@&":
            count = sum(line.count(pair) for line in self.grid)
            if count not in (0, 2):
                problems.append(f"brany '{pair}' musi byt presne dve (je jich {count})")

        # Mechanismus bez spinace znamena zaseknuty level - mriz pred dvermi,
        # ktera uz nejde zvednout. Stacilo k tomu jedno `put` navic: v levelu
        # 1 prepsala tlacitko klec, nic si toho nevsimlo a level se nedal
        # dohrat. Proto se tu kazda pouzita skupina overuje proti spinacum.
        present = {char for line in self.grid for char in line}
        labels = {"gate": "mriz", "lift": "vytah", "bridge": "most"}
        for group in range(4):
            blocked = [
                f"{labels[kind]} '{self.GROUP_CHARS[kind][group]}'"
                for kind in ("gate", "lift", "bridge")
                if self.GROUP_CHARS[kind][group] in present
            ]
            if not blocked:
                continue
            switches = [
                self.GROUP_CHARS[kind][group]
                for kind in ("plate", "hold", "lever")
                if group < len(self.GROUP_CHARS[kind])
                and self.GROUP_CHARS[kind][group] != "?"
            ]
            if not any(char in present for char in switches):
                problems.append(
                    f"skupina {group}: {', '.join(blocked)} nema spinac "
                    f"({'/'.join(switches)})"
                )

        boss_level = any("B" in line for line in self.grid)
        market = any("M" in line for line in self.grid)
        # Klece patri do kazdeho beznbeho levelu. Na trhu ne - tam tvorecci
        # stoji volne (src/level.Level.apply_rescued).
        caged = sum(line.count("t") for line in self.grid)
        if market:
            if caged:
                problems.append("trh nema mit klece s tvorecky (t)")
        elif not 2 <= caged <= 6:
            problems.append(f"bezny level ma mit 2-6 klecí (je jich {caged})")
        # Lore tabulky: jedna nebo dve na bezny level, na trhu zadna.
        slabs = sum(line.count("d") for line in self.grid)
        if market:
            if slabs:
                problems.append("trh nema mit lore tabulky (d)")
        elif not 1 <= slabs <= 2:
            problems.append(f"bezny level ma mit 1-2 lore tabulky (je jich {slabs})")
        if slabs:
            reachable = self.open_cells()
            for row in range(self.height):
                for col in range(self.width):
                    if self.grid[row][col] == "d":
                        problems.extend(self.tablet_problems(col, row, reachable))
        for char, label in (("P", "spawn"), ("D", "dvere"), ("K", "klic")):
            count = sum(line.count(char) for line in self.grid)
            if char == "K" and (boss_level or market):
                # boss level otevre dvere az porazeny boss, trh je ma otevrene rovnou
                if count:
                    problems.append("boss level ani trh nema mit klic (K)")
                continue
            if count != 1:
                problems.append(f"level musi mit presne jeden {label} ({char})")
        return problems

    def render(self) -> str:
        self._settle()
        return f";{self.name}\n" + "\n".join("".join(line) for line in self.grid) + "\n"

    def save(self, index: int) -> None:
        path = os.path.join(LEVEL_DIR, f"level_{index:02d}.txt")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(self.render())


# ---------------------------------------------------------------- levely
#
# Kazdy level ma jiny tvar a jinou kombinaci mechanik, ktere na sebe
# navazuji (tlacitko -> mriz -> paka -> most ...). Ze zaroven neni zadna jen
# na ozdobu, hlida tools/reachability.py (mechanic_report).
#
# Prehled:
#   akt 1   1 brody a koruny stromu, 2 paka/most a mustek, 3 sestup s lianou
#           4 dva vzdusne proudy, 5 bedna a mriz
#   akt 2   8 tlacitko/vytah + paka/most + droleni  9 droleni + brana + mustek
#          10 tlacitko/mriz + paka/vytah + bedna   11 vez: proudy, prkna, mustek, liana
#          12 paka/most + liana + brana + tlacitko/mriz
#   akt 3  15 dva vytahy + bedna/mriz              16 droleni + dve brany + mustek
#          17 tri liany + proud + tlacitko/mriz    18 sachta, bedna/mriz, vytah zpet
#          19 uplne vsechno


# ---------------------------------------------------------------- akt 1


def level_01() -> Map:
    """Jarní les. Mělké břehy učí skok po jednom, klíč leží na hlavní cestě."""
    m = Map(84, 23, "Jarní les")
    banks = [m.ground(16, 0, 23), m.ground(18, 26, 14),
             m.ground(16, 42, 15), m.ground(14, 59, 12), m.ground(15, 71, 13)]
    for left, right in zip(banks, banks[1:]):
        m.connect(left, right)
    for col, width in ((23, 3), (40, 2), (57, 2)):
        m.pit(19, col, width, depth=4)

    m.stand(9, "P")
    m.stand(3, "<")                  # zpáteční oblouk na cvičiště
    m.npc(14)
    m.tablet(19, 15)
    m.lantern(30)
    m.save_star(45)
    m.ruin(6)
    m.stand(66, "K")
    m.tablet(74, 14)
    m.lantern(78)
    m.stand(81, "D")
    m.coin_arc(22, 26, 16, 18)
    m.coin_arc(39, 42, 18, 16, peak=1)
    m.coin_arc(56, 59, 16, 14, peak=1)
    m.coin_line(13, 61, 64, step=2)

    # Od břehu se dá vyskočit do koruny a seskočit zpátky za potok.
    m.oneway(15, 28, 5)
    m.oneway(12, 34, 6)
    m.put(37, 11, "T")
    # Dutý kořen nad druhým břehem má prasklý bok na straně příchozího.
    m.terraces(48, 16, [(2, 1), (2, 2), (3, 3), (1, 2), (1, 1)])
    m.put(53, 18, "Z")
    m.coin(50, 16)
    for col in (4, 34, 62, 70):
        m.stand(col, "T")
    m.coin_line(14, 11, 18, step=2)
    m.coin_line(16, 30, 36, step=2)
    m.cages([(29, 14), (54, 18), (69, 13)])
    return m


def level_02() -> Map:
    """Březový háj. Pěšina vede k páce a mostu, jedna větev se vrací na pěšinu."""
    m = Map(88, 24, "Březový háj")
    m.ground(17, 0, 18)
    m.ground(19, 18, 18)
    m.pit(20, 36, 13, depth=4)
    m.ground(19, 49, 17)
    m.bridge(19, 36, 13)
    m.ground(13, 66, 10)
    m.ground(15, 76, 12)

    m.stand(3, "P")
    m.npc(8)
    m.tablet(14, 16)
    m.ruin(20)
    m.lever(32)
    m.lantern(34)
    m.coin_line(18, 37, 47, step=2)
    m.save_star(52)
    m.stand(55, "T")
    m.spring(64, 18)
    m.coin_column(64, 12, 16)
    m.stand(70, "K")
    m.lantern(74)
    m.ruin(79)
    m.stand(85, "D")

    # Nad dolní pěšinou se koruny větví a zase končí před mostem.
    m.oneway(15, 18, 5)
    m.oneway(12, 24, 7)
    m.put(28, 11, "Z")
    m.terraces(56, 19, [(2, 1), (3, 3), (2, 2), (1, 1)])
    m.oneway(19, 58, 3)
    m.put(59, 21, "T")
    for col in (11, 23, 81):
        m.stand(col, "T")
    m.coin_arc(17, 22, 17, 19, peak=1)
    m.coin_arc(22, 25, 15, 12, peak=1)
    m.coin_line(17, 26, 31)
    m.coin_line(12, 67, 69)
    m.coin_line(14, 79, 84)
    m.cages([(25, 11), (63, 19), (77, 14)])
    return m


def level_03() -> Map:
    """Sestup pod kámen. Liána vede přes zlom, za klíčem lze prorazit zkratku."""
    m = Map(85, 27, "Kamenná jeskyně")
    m.ground(12, 0, 15)
    m.ground(14, 15, 11)
    m.ground(16, 26, 9)
    m.gorge(16, 35, 10, vine_col=37, depth=7, length=5)
    m.ground(16, 45, 14)
    m.ground(18, 59, 10)
    m.ground(20, 69, 16)
    # Nízké, nepravidelné stropní police provázejí sestup; zůstává prostor na skok.
    for col, width, depth in ((0, 15, 3), (15, 13, 4), (22, 7, 6),
                              (47, 12, 5), (59, 16, 7), (75, 10, 6)):
        m.slab(0, col, width, depth=depth)

    m.put(3, 11, "P")
    m.put(7, 11, "N")
    m.tablet(12, 11)
    m.put(23, 13, "L")
    m.put(31, 15, "S")
    m.coin_swing(37, 11, length=5)
    m.put(50, 15, "L")
    m.put(55, 15, "K")
    m.tablet(61, 17)

    # Rozbitím nízké přepážky se jde přímo. Schody přes její vršek se
    # připojí hned za ní; obě možnosti jsou vidět ze stejného místa.
    m.slab(17, 70, 6, depth=3)
    m.carve(18, 70, 6, height=2)
    m.put(70, 18, "X")
    m.put(70, 19, "X")
    m.coin_line(19, 72, 75, step=2)
    m.put(79, 19, "L")
    m.put(82, 19, "D")
    m.terraces(16, 14, [(2, -1), (3, -2), (2, 0)])
    m.oneway(10, 21, 3)
    m.put(22, 9, "Z")
    m.oneway(13, 48, 5)
    m.put(51, 12, "T")
    m.put(27, 15, "T")
    m.put(66, 17, "T")
    m.coin_arc(14, 17, 12, 14, peak=1)
    m.coin_arc(25, 28, 14, 16, peak=1)
    m.coin_line(14, 29, 30)
    m.cages([(19, 11), (48, 12), (74, 16)])
    return m


def level_04() -> Map:
    """Mlžná studna. Dvě vzduchové šachty za sebou vedou k ústí vodopádu."""
    m = Map(72, 31, "Mlžná studna")
    m.ground(26, 0, 23)
    m.ground(20, 23, 21)
    m.ground(13, 44, 12)
    m.ground(15, 56, 7)
    m.ground(17, 63, 9)
    m.stand(3, "P")
    m.npc(7)
    m.tablet(12, 25)
    m.ruin(15)
    for col in (20, 21):
        m.updraft(col, 18, 8)
    m.coin_column(22, 19, 23)
    m.save_star(27)
    m.lantern(32)
    for col in (41, 42):
        m.updraft(col, 11, 9)
    m.coin_column(43, 12, 17)
    m.stand(50, "K")
    m.lantern(47)
    m.ruin(60)
    m.stand(69, "D")

    # Dvě krátké odbočky: výklenek ve zdi pod terasou a ostrůvek nad pramenem.
    m.carve(23, 23, 8, height=3)
    m.put(29, 25, "Z")
    m.oneway(10, 51, 5)
    m.put(53, 9, "T")
    m.stand(5, "T")
    m.stand(66, "T")
    m.coin_line(24, 15, 19)
    m.coin_line(19, 34, 38)
    m.coin_line(12, 45, 49)
    m.cages([(25, 25), (55, 9), (64, 16)])
    return m


def level_05() -> Map:
    """Jantarový lom. Po ochozu sestoupíš na kolej s bednou a viditelnou mříží."""
    m = Map(83, 24, "Jantarový lom")
    m.ground(18, 0, 15)
    m.ground(16, 15, 12)
    launch = m.ground(14, 27, 11)
    m.ground(19, 38, 45)
    m.stand(3, "P")
    m.npc(7)
    m.npc(52)  # Girl, moved away from the crowded first market.
    m.tablet(12, 17)
    m.lantern(18)
    m.stand(23, "T")
    m.stand(33, "K")
    m.coin_arc(14, 17, 18, 16, peak=1)
    m.coin_arc(26, 29, 16, 14, peak=1)
    m.save_star(40)
    m.crate(47, 18)
    m.hold_plate(55, 18)
    m.wall(60, 0, width=5)
    m.tunnel(16, 60, 5, height=3)
    m.gate(62, 16, height=3, group=2)
    m.put(58, 18, "L")
    m.tablet(67, 18)
    m.ruin(71)
    m.stand(80, "D")
    m.coin_line(18, 63, 66)

    # Kdo nahoře podrží křídla, doletí nad koleje. Pod římsou projede bedna.
    m.glide_perch(launch, gap=8, drop=0, width=6)
    m.coin_arc(37, 46, 14, 14, peak=2)
    m.terraces(72, 19, [(2, -1), (2, -2)])
    m.oneway(15, 76, 3)
    m.put(77, 14, "Z")
    for col in (5, 42, 78):
        m.stand(col, "T")
    m.cages([(46, 13), (74, 16), (8, 17)])
    return m


# ---------------------------------------------------------------- akt 2


def level_08() -> Map:
    """Retezova sachta: tlacitko rozjede vytah o sedm radku nahoru. Nahore
    paka vysune most pres propast a za nim se cesta droli."""
    m = Map(86, 26, "Řetězová šachta")

    m.ground(20, 0, 18)
    m.stand(3, "P")
    m.stand(7, "T")
    m.npc(11)
    m.plate(15, 19)

    m.lift(18, 19, 2, rise=7)
    m.spikes(25, 18, 3)

    m.ground(13, 21, 12)
    m.stand(25, "T")
    m.lever(30, group=1)

    m.pit(14, 33, 12, depth=4)
    m.ground(13, 45, 8)
    m.bridge(13, 33, 12, group=1)
    m.put(48, 12, "K")

    m.pit(14, 53, 12, depth=5)
    for col in (54, 57, 60, 63):
        m.crumble(13, col, 2)
    m.ground(13, 65, 21)
    m.stand(68, "T")
    m.terraces(70, 13, [(2, 1), (2, 2), (3, 4), (2, 2), (2, 1)])
    m.oneway(13, 73, 3)
    m.put(75, 16, "Z")
    m.stand(84, "D")

    m.lantern(9)
    m.lantern(27)
    m.lantern(66)
    m.lantern(83)
    m.ruin(47)

    m.coin_column(19, 14, 17)          # sachta vytahu
    m.coin_line(12, 34, 43)            # po moste
    m.coin_line(12, 54, 64)            # pres drolici se cestu
    m.coin_line(12, 78, 80)            # ke komore
    m.save_star(22)

    # klece: dve v komore, jedna na rimse za vytahem, jedna za mostem a
    # jedna na okraji rimsy pred drolici se cestou
    # lore: kdo Hollow postavil (dole u startu) a o retezech na rimse za
    # mostem - nahore u vytahu je natesno hvezda, klec a truhla
    m.tablet(5, 19)
    m.tablet(50, 12)
    m.cages([(21, 12), (52, 12), (72, 14)])
    return m


def level_09() -> Map:
    """Drolici se cesta pres bodcovou propast. Za ni brana, ktera hrace
    hodi na vez s klicem; z veze dolu a mustkem na vysokou rimsu s dvermi."""
    m = Map(90, 26, "Drolící se cesta")

    m.ground(19, 0, 14)
    m.stand(3, "P")
    m.stand(7, "T")
    m.npc(10)

    m.pit(20, 14, 14, depth=4)
    for col in (15, 18, 21, 24):
        m.crumble(19, col, 2)
    m.ground(19, 28, 14)
    m.terraces(30, 19, [(2, 1), (4, 3), (2, 1)])
    m.crumble(19, 33, 2)
    m.put(34, 21, "Z")
    m.portal(40, 0)

    tower = m.ground(9, 42, 10)
    m.stand(45, "@")
    m.put(49, 8, "K")

    m.ground(19, 52, 12)
    m.stand(55, "T")
    # z veze s klicem se da misto sestupu doplachtit na skalu nad propasti
    m.glide_perch(tower, gap=8, drop=1)
    m.ground(14, 64, 16)
    # Hrac, ktery mine skalu za plachteni, vyskace z prohlubne doprava.
    m.oneway(17, 56, 4)
    m.oneway(14, 60, 4)
    m.stand(68, "T")
    m.spring(79, 13)
    m.pit(15, 80, 1, depth=8)
    m.ground(8, 81, 9)
    m.stand(84, "T")
    m.stand(87, "D")

    m.lantern(5)
    m.lantern(53)
    m.lantern(66)
    m.lantern(88)
    m.ruin(58)
    m.ruin(74)

    m.coin_line(18, 15, 25)            # pres drolici se cestu
    m.coin_line(18, 36, 38)            # ke komore
    m.coin_arc(51, 60, 9, 10, peak=1.5)  # z veze doplachtit na skalu
    m.coin_column(79, 7, 11)           # mustek nahoru ke dverim
    m.save_star(28)

    # klece: dve v komore, dve na skale za plachteni a jedna na vezi,
    # kam se da jen branou
    # lore: o site na kraji pred drolici se cestou
    m.tablet(13, 18)
    m.cages([(32, 21), (61, 9), (42, 8)])
    return m


def level_10() -> Map:
    """Dva spinace a bedna: tlacitko otevre mriz, za ni paka rozjede vytah
    na horni rimsu, a tam bedna na pridrzovacim tlacitku drzi druhou mriz."""
    m = Map(92, 26, "Dva spínače")

    m.ground(20, 0, 16)
    # tlacitko k prvni mrizi je zazdene za startem
    m.pocket(row=18, col=0, inner=3, side=1, content="b")
    m.stand(6, "P")
    m.stand(10, "T")

    m.wall(16, 0, width=10)
    m.tunnel(18, 16, 10, height=2)
    m.gate(21, 18, height=2, group=0)

    m.ground(20, 26, 16)
    m.npc(29)
    m.npc(79)  # Key collector from the second market.
    m.lever(34, group=1)
    m.stand(38, "T")

    m.lift(42, 19, 2, rise=8, group=1)
    m.spikes(25, 42, 3)

    m.ground(12, 45, 16)
    m.put(48, 11, "K")
    m.crate(52, 11)
    m.hold_plate(58, 11)

    m.wall(61, 0, width=6)
    m.tunnel(10, 61, 6, height=2)
    m.gate(63, 10, height=2, group=2)
    m.ground(12, 67, 25)
    m.stand(71, "T")
    m.terraces(75, 12, [(2, -1), (2, -2)])
    m.oneway(8, 80, 4)
    m.put(82, 7, "Z")
    m.stand(89, "D")

    m.lantern(9)
    m.lantern(46)
    m.lantern(87)
    m.ruin(30)
    m.ruin(70)

    m.coin_line(19, 22, 25)            # za prvni mrizi
    m.coin_column(43, 13, 17)          # sachta vytahu
    m.coin_line(11, 64, 66)            # za druhou mrizi
    m.coin_line(11, 81, 83)            # ke komore
    m.save_star(27)

    # klece: dve v komore za startem, dve v komore pred dvermi a dve v
    # tunelech za obema mrizemi
    # lore: o dvou spinacích dole, o korenech nahore u klice (ne mezi
    # bednou a modrym tlacitkem - tam by po desce jezdila bedna)
    m.tablet(13, 19)
    m.tablet(50, 11)
    m.cages([(3, 19), (24, 19), (65, 11), (80, 7)])
    return m


def level_11() -> Map:
    """Vez: uzka a vysoka. Gejzir dole vynese hrace na prvni rimsu, dal po
    prknech, mustkem na vrchol a lianou pres propast k dverim."""
    m = Map(48, 37, "Věž")

    m.ground(33, 0, 48)
    m.terraces(0, 33, [(3, 2), (3, 1)])
    m.put(1, 34, "Z")
    m.oneway(32, 0, 3)
    # podlaha lezi pod rimsami, takze se tu nic neusazuje shora - klade se rucne
    m.put(16, 32, "P")
    m.put(18, 32, "N")
    m.put(20, 32, "T")

    # stredni sloup, o ktery se opiraji rimsy vpravo
    m.wall(22, 5, width=4)

    # gejzir a rimsy u leve steny
    m.updraft(12, 21, 12)
    m.updraft(13, 21, 12)
    m.slab(22, 0, 10)
    m.oneway(20, 11, 3)
    m.oneway(18, 15, 3)
    m.slab(16, 18, 4)
    m.put(19, 15, "T")
    m.oneway(14, 14, 3)
    m.oneway(12, 10, 3)
    m.slab(10, 0, 8)
    m.spring(6, 9)
    m.slab(4, 10, 12)
    m.put(15, 3, "K")
    m.put(19, 3, "T")

    # z vrcholu sloupu lianou pres propast na vez s dvermi
    m.gorge(5, 26, 12, vine_col=30, depth=27)
    m.ground(5, 38, 10)
    m.stand(41, "T")
    m.stand(44, "D")

    m.put(10, 32, "L")
    m.stand(3, "L")
    m.lantern(40)
    m.put(14, 32, "U")
    m.ruin(46)

    # po ostruvcich nahoru, mustek a kyvadlo k dverim
    m.coin(12, 19)
    m.coin(16, 17)
    m.coin(15, 13)
    m.coin(11, 11)
    m.coin_column(6, 2, 7)
    m.coin_swing(30, 1)
    # kontrolni bod pred lianou - kdo spadne do bodcu, nemusi lezt cely vez
    m.save_star(23)

    # klece: dve v komore u zeme a pak po jedne v levem rohu kazde rimsy
    # veze - kdo leze jen nahoru, mine je vsechny. Posledni az za dvermi.
    # lore: o vezi dole u jeji paty, mezi zazdenou komorou a lucernou
    m.tablet(8, 32)
    m.cages([(5, 33), (1, 21), (1, 9), (21, 3), (47, 4)])
    return m


def level_12() -> Map:
    """Most pres propast: paka vysune most, pak liana pres rokli, brana
    hodi hrace na rimsu s klicem a tlacitko otevre mriz pred dvermi."""
    m = Map(92, 26, "Most přes propast")

    m.ground(18, 0, 16)
    m.stand(3, "P")
    m.stand(7, "T")
    m.lever(13, group=0)

    m.pit(19, 16, 12, depth=4)
    m.ground(18, 28, 12)
    m.bridge(18, 16, 12, group=0)
    m.npc(31)
    m.stand(35, "T")

    m.gorge(18, 40, 12, vine_col=44)
    m.ground(18, 52, 10)
    m.portal(54, 0)

    m.wall(62, 0, width=8)
    # Tlacitko k mrizi neni u mrize, ale nahore na rimse, kam se hrac dostane
    # jen branou - a jeste na jejim druhem konci, nez kde lezi klic.
    m.slab(8, 56, 6)
    m.stand(58, "@")
    m.put(56, 7, "c")
    m.put(60, 7, "K")
    m.tunnel(16, 62, 8, height=2)
    m.gate(65, 16, height=2, group=1)
    m.ground(18, 70, 22)
    m.stand(73, "T")
    m.npc(82)
    m.oneway(16, 78, 3)
    m.oneway(14, 83, 4)
    m.put(85, 13, "Z")
    m.stand(89, "D")

    m.lantern(9)
    m.lantern(33)
    m.lantern(70)
    m.lantern(88)
    m.ruin(29)
    m.ruin(72)

    m.coin_line(17, 17, 26)            # po moste
    m.coin_swing(44, 14)
    m.coin(57, 7)
    m.coin(59, 7)
    m.coin_line(17, 66, 69)            # za mrizi
    m.coin_line(17, 84, 86)            # ke komore
    m.save_star(38)

    # klece: dve v komore, jedna v tunelu za mrizi, jedna nahore u klice
    # (jen branou) a jedna na okraji rimsy za rokli
    # lore: o Korenari u startu, zasada druha pred komorou s klecemi
    m.tablet(5, 17)
    m.tablet(75, 17)
    m.cages([(67, 17), (61, 7), (52, 17)])
    return m


# ---------------------------------------------------------------- akt 3


def level_15() -> Map:
    """Dvojity vytah: tlacitko posle prvni vytah na rimsu s pakou, paka
    posle druhy vytah na vrchol. Tam bedna na pridrzovacim tlacitku drzi
    mriz pred sestupem ke dverim."""
    m = Map(92, 28, "Dvojitý výtah")

    m.ground(22, 0, 14)
    m.stand(3, "P")
    m.stand(6, "T")
    m.npc(9)
    m.npc(79)  # Bird from the third market, on a distant ledge.
    m.plate(11, 21, group=0)

    m.lift(14, 21, 2, rise=7, group=0)
    m.spikes(27, 14, 3)
    m.ground(15, 17, 11)
    m.stand(19, "T")
    m.lever(23, group=1)

    m.lift(28, 14, 2, rise=7, group=1)
    m.spikes(27, 28, 3)
    m.ground(8, 31, 16)
    m.put(35, 7, "K")
    m.crate(39, 7)
    m.hold_plate(44, 7)

    m.wall(47, 0, width=6)
    m.tunnel(6, 47, 6, height=2)
    m.gate(49, 6, height=2, group=2)
    top = m.ground(8, 53, 10)
    m.stand(57, "T")

    down = [m.ground(11, 65, 9), m.ground(14, 76, 16)]
    m.connect(top, down[0])
    m.connect(down[0], down[1])
    m.pit(8, 63, 2, depth=6)
    m.pit(11, 74, 2, depth=5)
    m.pocket(row=12, col=78, inner=5, side=1)
    m.stand(89, "D")

    m.lantern(8)
    m.lantern(33)
    m.lantern(87)
    m.ruin(55)
    m.ruin(68)

    m.coin_column(15, 16, 19)          # prvni sachta
    m.coin_column(29, 9, 12)           # druha sachta
    m.coin_line(7, 50, 52)             # za mrizi
    m.coin_arc(62, 65, 8, 11, peak=1)
    m.coin_arc(73, 76, 11, 14, peak=1)
    m.coin_line(13, 85, 86)            # ke komore
    m.save_star(26)

    # klece: dve v komore, jedna za mrizi a po jedne na okraji rimsy u
    # obou vytahu
    # lore: o hloubce za startem (napravo je natesno truhla a NPC), o tom
    # co Nebe vazi nahore hned za mrizi s klecí
    m.tablet(1, 21)
    m.tablet(60, 7)
    m.cages([(81, 13), (51, 7), (17, 14), (31, 7)])
    return m


def level_16() -> Map:
    """Bodcova alej: drolici se ostruvky nad bodci, pak modra brana na vez s
    klicem, ruzova brana z veze na vzdalenou rimsu a mustek k dverim."""
    m = Map(92, 24, "Bodcová alej")

    m.ground(19, 0, 12)
    m.stand(3, "P")
    m.stand(7, "T")
    m.npc(9)

    m.pit(20, 12, 20, depth=4)
    for col in (14, 18, 22, 26):
        m.crumble(19, col, 2)
    m.ground(19, 32, 10)
    m.stand(35, "T")
    m.portal(39, 0)

    tower = m.ground(9, 42, 8)
    m.stand(44, "@")
    m.put(47, 8, "K")
    m.stand(48, "&")
    m.pit(10, 50, 12, depth=14)
    # Kdo vezme ruzovou branu, minul zlatou truhlu nad propasti. Doletí se
    # na ni jen z veze a jen s kridly; zpatky se z ni skoci doprava.
    m.glide_perch(tower, gap=8, drop=1, width=3)

    m.ground(14, 62, 18)
    m.stand(65, "&")
    m.terraces(68, 14, [(2, 2), (1, 0), (4, 3), (2, 1)])
    m.oneway(12, 71, 2)
    m.put(72, 11, "Z")
    m.spring(79, 13)
    m.pit(15, 80, 1, depth=8)
    m.ground(8, 81, 11)
    m.stand(84, "T")
    m.stand(89, "D")

    m.lantern(5)
    m.lantern(63)
    m.lantern(88)
    m.ruin(34)
    m.ruin(83)

    m.coin_line(18, 14, 28, step=2)    # pres drolici se ostruvky
    m.coin_arc(49, 58, 9, 10, peak=1.5)  # z veze doplachtit na skalu
    m.coin_line(13, 75, 77)            # ke komore
    m.coin_column(79, 6, 11)           # mustek nahoru ke dverim
    m.save_star(33)

    # klece: dve v komore, dve na skale za plachteni, jedna na vezi s
    # klicem a jedna az za dvermi
    # lore: za startem - kraj pred alejí uz patri NPC
    m.tablet(1, 18)
    m.cages([(71, 16), (58, 9), (42, 8), (91, 7)])
    return m


def level_17() -> Map:
    """Tri rokle s lianami. Mezi druhou a treti gejzir na vysokou rimsu s
    klicem; tlacitko na prvni rimse otevira mriz pred dvermi."""
    m = Map(96, 26, "Závěsné mosty III")

    m.ground(14, 0, 16)
    # tlacitko je zazdene u startu spolu se zlatou truhlou
    m.terraces(0, 14, [(4, 2), (3, 1)])
    m.put(1, 15, "Z")
    m.put(5, 14, "b")
    m.stand(12, "P")
    m.npc(14)

    m.gorge(14, 16, 12, vine_col=20)
    m.ground(14, 28, 8)
    m.stand(34, "T")

    m.gorge(14, 36, 12, vine_col=40)
    m.ground(14, 48, 8)
    m.stand(50, "T")
    m.updraft(54, 6, 8)
    m.updraft(55, 6, 8)

    m.ground(6, 56, 8)
    m.put(59, 5, "K")
    m.gorge(6, 64, 12, vine_col=68)
    m.ground(6, 76, 6)
    m.wall(82, 0, width=6)
    m.tunnel(4, 82, 6, height=2)
    m.gate(84, 4, height=2)
    m.ground(6, 88, 8)
    m.stand(90, "T")
    m.stand(93, "D")

    m.lantern(13)
    m.lantern(33)
    m.lantern(49)
    m.lantern(92)
    m.ruin(58)
    m.ruin(78)

    m.coin_line(13, 8, 10)             # zpatky ke komore za startem
    m.coin_swing(20, 10)
    m.coin_swing(40, 10)
    m.coin_column(55, 3, 5)            # nad gejzirem
    m.coin_swing(68, 2)
    m.coin_line(5, 85, 87)             # za mrizi
    # dlouhy level se tremi roklemi - dva kontrolni body
    m.save_star(31)
    m.save_star(62)

    # klece: dve v zazdene komore u startu, jedna v tunelu za mrizi a dve
    # na okrajich rims, kam hrac dopadne z lian
    # lore: o trech roklich hned za prvni z nich, o brane nahoru pred dvermi
    m.tablet(28, 13)
    m.tablet(88, 5)
    m.cages([(3, 15), (86, 5), (48, 13)])
    return m


def level_18() -> Map:
    """Sachta dolu: z horni rimsy se pada (nebo plachti) do jeskyne. Dole
    bedna na pridrzovacim tlacitku otevre mriz ke klici. Zpatky nahoru k
    dverim jezdi vytah, ktery spusti tlacitko na dne sachty."""
    m = Map(60, 30, "Hluboká šachta")

    # horni rimsa je strop jeskyne pod ni
    m.slab(8, 0, 16, depth=6)
    m.stand(3, "P")
    m.stand(7, "T")
    m.npc(10)
    m.lantern(13)

    # jeskyne pod ni a sachta (sloupce 16-21)
    m.ground(22, 0, 22)
    m.crate(5, 21)
    m.hold_plate(10, 21)
    m.put(14, 21, "N")
    m.put(2, 21, "U")
    m.put(17, 21, "L")
    m.lift(18, 21, 2, rise=17)
    m.plate(21, 21)

    # prava rimsa s dvermi - dosazitelna jen vytahem. Sahá az k pravemu
    # okraji, aby byla komora s klicem pod ni uzavrena shora.
    m.ground(5, 22, 38)
    m.stand(26, "T")
    m.ruin(29)
    m.lantern(31)
    m.stand(33, "D")
    m.ruin(50)

    # tunel s mrizi do uzavrene komory s klicem
    m.tunnel(20, 22, 14, height=2)
    m.gate(25, 20, height=2, group=2)
    m.carve(16, 36, 24, height=6)
    m.put(38, 21, "K")
    m.put(41, 21, "L")
    m.terraces(44, 22, [(3, 1), (3, 2), (2, 1)])
    m.put(48, 23, "Z")
    m.put(57, 21, "U")

    m.coin_column(20, 10, 18)          # pad sachtou
    m.coin_line(21, 27, 34)            # tunel za mrizi
    m.coin_line(21, 51, 53)            # ke komore
    m.coin_line(4, 23, 25)             # nahore u vytahu
    m.put(12, 21, "S")

    # klece: dve v zazdene komore, jedna v tunelu za mrizi, dve v uzavrene
    # komnate u klice a jedna na hrane horni rimsy nad sachtou
    m.tablet(5, 7)
    m.cages([(47, 23), (33, 21), (56, 21), (15, 7)])
    return m


def level_19() -> Map:
    """Vsechno dohromady: mriz, most, mustek, liana, gejzir, brana, drolici
    se dlazdice i bedna na pridrzovacim tlacitku."""
    m = Map(138, 26, "Poslední dech před trhem")

    m.ground(20, 0, 14)
    # tlacitko k prvni mrizi je zazdene za startem
    m.pocket(row=18, col=0, inner=3, side=1, content="b")
    m.stand(6, "P")
    m.stand(10, "T")

    m.wall(14, 0, width=8)
    m.tunnel(18, 14, 8, height=2)
    m.gate(17, 18, height=2, group=0)

    m.ground(20, 22, 12)
    m.oneway(18, 24, 2)
    m.oneway(16, 27, 3)
    m.put(28, 15, "Z")
    m.npc(31)
    m.lever(33, group=1)
    m.pit(21, 34, 12, depth=4)
    m.ground(20, 46, 10)
    m.bridge(20, 34, 12, group=1)
    m.stand(49, "T")
    m.spring(55, 19)

    m.pit(16, 56, 1, depth=8)
    m.ground(15, 57, 10)
    m.put(61, 14, "K")
    m.gorge(15, 67, 12, vine_col=71)
    m.ground(15, 79, 8)
    m.stand(81, "T")
    m.updraft(85, 7, 8)
    m.updraft(86, 7, 8)

    m.ground(7, 87, 8)
    m.portal(90, 0)
    m.wall(95, 0, width=3)
    m.ground(7, 98, 8)
    m.portal(100, 0)
    m.pit(8, 106, 12, depth=4)
    for col in (107, 110, 113, 116):
        m.crumble(7, col, 2)
    m.ground(7, 118, 8)
    m.crate(120, 6)
    m.hold_plate(124, 6)
    m.wall(126, 0, width=4)
    m.tunnel(5, 126, 4, height=2)
    m.gate(127, 5, height=2, group=2)
    m.ground(7, 130, 8)
    m.npc(131)
    m.stand(134, "T")
    m.stand(136, "D")

    # nejdelsi level ve hre - bez lucerny se v nem po ceste ztrati prehled
    m.lantern(5)
    m.lantern(28)
    m.lantern(48)
    m.lantern(80)
    m.lantern(119)
    m.ruin(47)
    m.ruin(103)

    m.coin_line(19, 18, 21)            # za prvni mrizi
    m.coin_line(19, 30, 32)            # ke komore
    m.coin_line(19, 35, 44)            # po moste
    m.coin_column(55, 13, 17)          # mustek
    m.coin_swing(71, 11)
    m.coin_column(85, 4, 6)            # nad gejzirem
    m.coin_line(6, 107, 117, step=2)   # pres drolici se cestu
    m.coin_line(6, 128, 129)           # za posledni mrizi
    m.save_star(52)
    m.save_star(83)

    # Nejdelsi level ve hre ma klecí nejvic: dve v kazde ze dvou komor,
    # dve za mrizemi, jedna na rimse za branou a jedna az za dvermi.
    # lore: o Sklebovi na zacatku, zasada treti nahore nad gejzirem pred
    # branou - konec cesty je plny (bedna, mriz, NPC, truhla, dvere)
    m.tablet(12, 19)
    m.tablet(87, 6)
    m.cages([(3, 19), (20, 19), (128, 6), (105, 6), (137, 6)])
    return m


# ---------------------------------------------------------------- trh a boss


def market_level(act: int) -> Map:
    """Trh: klidne misto s obchodnikem a par postavami. Bez klice, dvere jsou
    otevrene rovnou. Kazdy akt ma jiny tvar: rovina se schodem, terasa u
    vodopadu s prkny, a schodiste ze tri stupnu."""
    names = {2: "Trh u vodopádu", 3: "Poslední trh"}
    if act == 1:
        m = Map(63, 22, "Trh pod starým dubem")
        # Široké schody směřují dolů na prostranství s obchodníkem.
        m.ground(13, 0, 10)
        m.ground(15, 10, 9)
        m.ground(17, 19, 23)
        m.ground(15, 42, 9)
        m.ground(13, 51, 12)
        m.stand(4, "P")
        m.lantern(8)
        m.npc(14)
        m.ruin(19)
        m.save_star(23)
        m.merchant(31)
        m.lantern(36)
        # Only one visitor and the merchant in the market.
        m.ruin(50)
        m.lantern(55)
        m.stand(60, "D")
        # Vedle hostince je malá vyhlídka s odměnou.
        m.oneway(12, 42, 5)
        m.put(44, 11, "T")
        return m
    if act == 2:
        m = Map(56, 20, names[2])
        floor = m.ground(15, 0, 36)
        terrace = m.ground(12, 36, 20)
        m.connect(floor, terrace)
        m.oneway(12, 6, 3)
        m.put(7, 11, "T")
        m.stand(4, "P")
        m.npc(12)
        m.stand(20, "T")
        # Key collector now appears earlier in the caves.
        m.merchant(42)
        m.stand(52, "D")
        m.lantern(9)
        m.lantern(48)
        m.ruin(16)
        m.ruin(38)
        m.save_star(33)
        return m
    m = Map(56, 22, names[3])
    tiers = [m.ground(17, 0, 20), m.ground(14, 20, 18), m.ground(11, 38, 18)]
    for before, after in zip(tiers, tiers[1:]):
        m.connect(before, after)
    m.stand(4, "P")
    # The bird has moved to a quieter ruin level.
    m.stand(14, "T")
    m.merchant(28)
    m.stand(34, "T")
    m.npc(43)
    m.stand(52, "D")
    m.lantern(6)
    m.lantern(24)
    m.lantern(49)
    m.ruin(17)
    m.ruin(40)
    m.save_star(46)
    return m


def boss_level(act: int) -> Map:
    """Arena: uzavrena rokle, boss stoji uprostred, dvere za nim."""
    if act == 1:
        m = Map(73, 24, "Nádvoří Strážce")
        m.ground(12, 0, 12)
        m.ground(14, 12, 9)
        m.ground(16, 21, 9)
        m.ground(18, 30, 26)
        m.ground(16, 56, 8)
        m.ground(14, 64, 9)
        m.stand(3, "P")
        m.npc(8)
        m.tablet(15, 13)
        m.ruin(19)
        m.save_star(24)
        m.lantern(28)
        m.ruin(34)
        m.stand(44, "B")
        m.ruin(52)
        m.lantern(58)
        m.stand(70, "D")
        m.oneway(9, 6, 5)
        m.put(8, 8, "T")
        m.oneway(11, 65, 4)
        m.cages([(6, 8), (67, 10)])
        m.put(65, 10, "T")
        return m
    names = {2: "Kořenář", 3: "Škleb"}
    m = Map(64, 22, names.get(act, "Boss"))

    arena = m.ground(17, 0, 64)
    m.wall(0, 6, width=2)
    m.wall(62, 6, width=2)

    left = m.ground(14, 2, 8)
    right = m.ground(14, 54, 8)
    m.connect(arena, left)
    m.connect(arena, right)

    m.stand(5, "P")
    m.stand(32, "B")
    m.stand(57, "D")
    m.stand(8, "T")
    m.stand(58, "T")

    m.lantern(14)
    m.lantern(48)
    m.ruin(24)
    m.ruin(40)
    # V arene stoji vzdy nekdo, kdo bosse zna - posledni slovo pred soubojem.
    m.npc(11)
    # a hvezda u vchodu, jako pred kazdym bossem v Undertale
    m.save_star(3)
    # V arene neni kde se schovat, takze klece stoji na rimsach po
    # stranach - hrac k nim musi odbocit misto toho, aby sel na bosse.
    # Na pruchozi plosiny uprostred nepatri: visi ctyri dlazdice nad
    # podlahou, takze se na ne nedoskoci (tools/reachability.py to najde).
    m.cages([(6, 13), (60, 13)])
    # v arene je vzdycky jedna deska - posledni slovo pred soubojem
    m.tablet(17, 16)
    if act >= 2:
        m.oneway(13, 26, 4)
        m.oneway(13, 34, 4)
        m.cage(21, 16)
    if act >= 3:
        m.lantern(22)
        m.lantern(42)
        m.oneway(10, 30, 4)
        m.cage(44, 16)
    return m


LEVELS: dict[int, object] = {
    1: level_01, 2: level_02, 3: level_03, 4: level_04, 5: level_05,
    6: lambda: market_level(1), 7: lambda: boss_level(1),
    8: level_08, 9: level_09, 10: level_10, 11: level_11, 12: level_12,
    13: lambda: market_level(2), 14: lambda: boss_level(2),
    15: level_15, 16: level_16, 17: level_17, 18: level_18, 19: level_19,
    20: lambda: market_level(3), 21: lambda: boss_level(3),
}


def main() -> int:
    failures = 0
    for index, builder in sorted(LEVELS.items()):
        level_map = builder()
        problems = level_map.issues()
        if problems:
            failures += 1
            print(f"CHYBA  level {index}  '{level_map.name}'")
            for line in problems:
                print("   -", line)
            continue
        level_map.save(index)
        print(
            f"ulozen level {index:>2}  '{level_map.name}'  "
            f"{level_map.width}x{level_map.height} dlazdic"
        )
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())

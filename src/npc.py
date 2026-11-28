"""NPC v levelech: postavičky, se kterými se dá mluvit, a obchodníci.

Každé NPC je jedna **persona** - vlastní sprite, jméno a repliky. Žádné dvě
persony nesdílejí sprite, takže portrét v okně vždycky sedí k tomu, kdo
mluví.

Postavy **nevysvětlují ovládání ani mechaniky**. Od toho je ve hře obrazovka
Ovládání (menu -> Ovládání, nebo O v pauze), kde si hráč klávesy i přečte,
i přenastaví. Postavy místo toho žijí svůj příběh: kdo jsou, co tu dělají a
co viděli. Repliky jsou záměrně tísnivé - napůl rada, napůl výhrůžka, jako
v Hollow Knightu nebo Undertale. Každé další oslovení posune postavu na
další sadu, aby neopakovala to samé.

Sprity a jejich detaily pro dialog jsou v assets/cast/. Styl vychazi z Rose.

Nepratelske postavy z teze davky (Mirren, Grimsby, Umbriel) tady nejsou -
ty nikde nestoji a vyskoci na hrace samy, viz src/encounters.py.
"""

import math

import pygame

from src import art, dialogue
from src.settings import TILE_SIZE, color

TALK_RANGE = 44        # jak blizko musi hrac stat, aby slo mluvit
BREATH_PIXELS = 1      # pohyb pri nadechu; chodidla zustavaji na zemi
FOOT_SINK = 2          # paty v trave, ne na spickach stebel


# klíč: (jméno, repliky po návštěvách), stejný klíč používá kresba
PERSONAS: dict[str, tuple] = {
    "moth_keeper": ("Můrka", [
        ["Vezmi si Astrální pečeť. Vidíš tu hvězdu? Září, i když ji schováš do dlaně.",
         "Za náspem stojí dolní brána hradu Černotrn. Až na bráně uvidíš stejnou hvězdu, otoč pečetí v zámku."],
        ["Na náspu už zahlédneš věže. Pod tou nejnižší hledej bránu."],
    ]),
    # ------------------------------------------------------------ akt 1
    "hood": ("Zakuklenec", [
        ["Další, co spadl. Nejsi první. Nebudeš poslední.",
         "Poznám to podle toho, jak se díváš nahoru. Za týden se budeš dívat pod nohy.",
         "Já se nedívám nikam. Mně už se nezdá ani o obloze."],
        ["Pořád tady? Já taky.",
         "Někdo tu zazdil truhly. Nevím kdo. Vím, že měl důvod, a to mi stačí."],
    ]),
    "farmer": ("Hollis", [
        ["Pěstuju tu mech. Nikdo ho nekupuje. Nikdo tu není.",
         "Ty jsi první zákazník za sto let. A nemáš zájem. To nevadí, stejně nemám co prodat."],
        ["Mech roste jen tam, kde někdo dlouho stál.",
         "Za mnou ho mám po kolena. Nedívej se tam."],
        ["Jmenuju se Hollis. Říkám to nahlas, abych to nezapomněl.",
         "Je to jediné slovo, které se tady dole neotlouklo."],
    ]),
    "ropegirl": ("Provaznice", [
        ["Liány jsem tu vázala já. Krátké. Dlouhé se moc houpaly a lidi z nich padali.",
         "Vázala jsem je pro ty, co šli nahoru. Zpátky po nich nešel nikdo."],
        ["Když spadneš, nikomu to neříkej. Já jsem nespadla nikdy. Oficiálně."],
    ]),
    "miner": ("Horník bez lampy", [
        ["Tohle bývala studna. Lidi sem shora házeli mince a přání.",
         "Mince jsem posbíral. Přání tady zůstala. Leží dole a páchnou."],
        ["Lampu jsem ztratil někde nahoře. Jestli ji najdeš, nech ji tam.",
         "Vidím líp bez ní. To mi došlo pozdě."],
    ]),
    "knight": ("Rytíř bez pána", [
        ["Hlídám tu bedny. Nikdo je nechce. Hlídám je stejně.",
         "Když člověk sto let nic nehlídá, přestane být rytíř. Tohle je levnější než přestat."],
        ["Kdysi jsem sloužil tomu nahoře. Teď sloužím bednám.",
         "Je to podobné. Taky nikdy neodpovědí."],
    ]),
    "blythe": ("Blythe", [
        ["Blythe. Taky archanděl. Taky spadlá. Jenom dřív než ty.",
         "Držím tu hůl, protože svatozář mi zhasla. Něco svítit musí.",
         "Neklaň se mi. Klaněli se mi nahoře a podívej, kde jsem."],
        ["Pamatuju si tvoje jméno ze seznamu. Byl to dlouhý seznam.",
         "Škrtali odshora. Ty jsi byl skoro dole. Proto ti to trvalo."],
        ["Až dojdeš k bráně, nebude tam nikdo, kdo by ti otevřel.",
         "To je ta dobrá zpráva. Ta špatná je, že tam nikdo nebyl nikdy."],
    ]),
    "angel": ("Andílek", [
        ["Ještě máš svatozář? Ukaž.",
         "...Aha. Nalomená. Tak to se vrátit nedáš. Aspoň ne tudy.",
         "Nahoře říkají, že kdo spadl, spadl právem. Já spadl schválně."],
        ["Až potkáš Strážce za těmi dveřmi, nemluv s ním. Nebo mluv. Vyjde to nastejno."],
    ]),
    "merchant": ("Barnaby", [
        ["Coiny? Beru coiny. Nikdo neví, k čemu jsou, tak je aspoň měním za věci.",
         "Neptej se, odkud to mám. Tam, odkud to mám, už to nikdo nepotřebuje."],
        ["Zase ty. Zboží je stejné. Ceny taky. Já taky.",
         "Barnaby. To jméno mi dal někdo shora. Zůstalo mi po něm jenom ono."],
    ]),
    "doorman": ("Počtář u dveří", [
        ["Počítám, kolik jich tam vešlo. Jsi sto devatenáctý.",
         "Zpátky jsem napočítal nulu. Nemám důvod myslet si, že se to změní."],
        ["Pořád sto devatenáct. Počítám vcházení, ne vycházení.",
         "Kdybych počítal obojí, byla by to smutná práce."],
    ]),
    "girl": ("Dívka", [
        ["Ty nejsi odsud. Odsud není nikdo.",
         "Sedím tu, protože dál to nejde. Aspoň pro mě. Ty máš meč, tak to máš jinak."],
        ["Když světlo shora zhasne, znamená to, že se někdo dostal ven.",
         "Nebo umřel. Většinou to druhé."],
    ]),
    # ------------------------------------------------------------ akt 2
    "widow": ("Vdova po kartografovi", [
        ["Můj muž kreslil mapy téhle šachty. Všechny končí na stejném místě.",
         "Tam, kde končí, jsem ho našla. Mapu ne."],
        ["Měl tužku za uchem. Kdybys ji někde viděl, nech ji ležet. Patří tam, kde je."],
    ]),
    "orc": ("Ork", [
        ["Nejsem nepřítel. Jen tak vypadám.",
         "Kdybych byl nepřítel, už bys to věděl. Nebo nevěděl. Tak to chodí."],
        ["Lidi se mě bojí, dokud nepromluvím. Pak se bojí víc.",
         "Zkoušel jsem mlčet. Bylo to horší."],
    ]),
    "twin_a": ("První dvojče", [
        ["Sestra ti řekne, že lžu. Má pravdu.",
         "Taky ti řekne, že sama nelže. Tam už pravdu nemá."],
        ["Až ji potkáš ve věži, neříkej jí, co jsem ti řekla. Stejně to ví."],
    ]),
    "twin_b": ("Druhé dvojče", [
        ["Sestra ti určitě řekla, že lžu. Má pravdu. Ona taky lže.",
         "Jsme tu tak dlouho, že nevíme, která z nás je která. Ty to nepoznáš taky."],
        ["Jednou jsme si vyměnily jména. Od té doby je to jedno."],
    ]),
    "gambler": ("Hráč", [
        ["Vsadím se, že ten most nevyjede. Vsadil jsem se už stokrát.",
         "Stokrát jsem prohrál. Proto jsem pořád tady. Dluhy se tu neodpouštějí."],
        ["Když vyhraješ, nikomu to neříkej. Tady dole se to nenosí."],
    ]),
    "monk": ("Mnich ticha", [
        ["...",
         "(Ukazuje nahoru. Pak dolů. Pak si položí prst na ústa.)"],
        ["(Podává ti něco. Je to kámen. Bere si ho zpátky.)"],
    ]),
    "merchant2": ("Marlow", [
        ["Vodopád? Ne, to je jen voda, co si myslí, že někam teče.",
         "Prodávám, co k ní naplavalo. Někdy i toho, kdo."],
        ["Kup si tonik. Nebo nekupuj. Voda poteče tak jako tak.",
         "Marlow jsem si řekl sám. Nikdo tu nebyl, kdo by mi to vyvrátil."],
    ]),
    "nerissa": ("Nerissa", [
        ["Já jsem Nerissa. Ne, nesežeru tě. To dělá můj bratr a dělá to špatně.",
         "Voda sem přitekla dřív než lidi. My jsme tu byli s ní."],
        ["Bratr tě někde potká. Pozná se snadno - mluví o zubech.",
         "Kdo mluví o zubech, ten si není jistý ničím jiným."],
        ["Až budeš nahoře, podívej se dolů. Já se dívám nahoru pořád.",
         "Jeden z nás dvou se toho druhého dočká. Sázím na sebe."],
    ]),
    "collector": ("Sběratel klíčů", [
        ["Mám sto klíčů. Ani jeden nepasuje k ničemu.",
         "Ten tvůj taky ne. Odemyká dveře, ne cestu. To není totéž."],
        ["Kdybys našel klíč, který pasuje k tomu nahoře, nevracej se. Neměl bys proč."],
    ]),
    "lamplighter": ("Lampář", [
        ["Zapaluju tu lucerny. Nikdo je nezhasíná. Nikdo tu není.",
         "To uprostřed arény není strom. Vypadá tak."],
        ["Když uvidíš lucernu, která nesvítí, jdi rychle. Nebo stůj. Ne pomalu."],
    ]),
    # ------------------------------------------------------------ akt 3
    "hermit": ("Poustevník", [
        ["Tady dole už nikdo nepadá. Tady dole se už jenom čeká.",
         "Na co? Na tebe, zřejmě. Tak jdi. Nečekej s námi."],
        ["Ten u brány se pořád usmívá. Nevěř mu to. Ani on tomu nevěří."],
    ]),
    "seer": ("Věštkyně bez očí", [
        ["Vidím tě. Ne očima. Očima nevidím nic už dlouho.",
         "Dojdeš nahoru. Pak zase spadneš. Pak zase dojdeš. Není to zlé. Je to pořád."],
        ["Někdy se ptají, jestli to skončí. Říkám, že ano. Neříkám kdy."],
    ]),
    "smith": ("Kovář", [
        ["Kov tady není. Kovám z toho, co spadne shora. Většinou z lidí.",
         "Ne z lidí. Z toho, co u sebe měli. To je rozdíl, na kterém mi záleží."],
        ["Tvůj meč je po někom, koho jsem znal. Drž ho pevně. Měl to rád."],
    ]),
    "mother": ("Matka", [
        ["Hledám syna. Odešel dolů. Je to sto let. Nebo týden. Tady se to plete.",
         "Když ho potkáš, řekni mu, že nečekám. Ale čekám."],
        ["Měl takové světlé vlasy. Jako ty.",
         "Ne, ty to nejsi. Ty jsi ještě tady."],
    ]),
    "child": ("Dítě", [
        ["Ty máš křídla! Rozbitá. Ale máš.",
         "Já nemám žádná. Máma říkala, že narostou. Máma už nic neříká."],
        ["Až se dostaneš nahoru, zamávej. Budu se dívat. Vždycky se dívám."],
    ]),
    "novice": ("Novicka", [
        ["Poslali mě sem, ať se naučím pokoře. Naučila jsem se, že dole je dole.",
         "Ty ses to nenaučil. To je dobře. Nebo špatně. Ještě se to učím."],
        ["Až uvidíš Škleba, nedívej se mu na zuby. Dívej se do očí. Tam ještě něco je."],
    ]),
    "merchant3": ("Orin", [
        ["Poslední trh, poslední zboží. Krám nosím na zádech, tak se nediv, že jdu pomalu.",
         "Za dveřmi už coiny nepotřebuješ. Tak je nech tady. Všechny."],
        ["Vrátil ses. Takže jsi ještě nedošel. Nebo došel a je to tam stejné.",
         "Orin. Pamatuj si to, až budeš nahoře vzpomínat, kdo byl na tebe slušný."],
    ]),
    "slime": ("Sliz", [
        ["...",
         "(Dívá se na tebe. Trochu se zavlní.)",
         "(Máš pocit, že ti právě něco prodal. Nevíš co.)"],
        ["(Zavlnil se znovu. Tentokrát výhružně. Nebo přátelsky. Nejde to poznat.)"],
    ]),
    "bird": ("Pták", [
        ["...", "(Dívá se na tebe. Dlouho.)",
         "(Má něco v zobáku. Vypadá to jako klíč. Není to klíč.)"],
        ["(Už tě nesleduje. Sleduje něco za tebou.)"],
    ]),
    "warden_ghost": ("Bývalý strážce", [
        ["Hlídal jsem bránu. Teď hlídám to, že jsem ji hlídal.",
         "Teď ji hlídá Škleb. Má vidle a úsměv. To druhé je horší."],
        ["Bosse jde ušetřit. Mě neušetřil nikdo. Nemysli na to. Nebo mysli."],
    ]),
    # záloha pro levely bez záznamu
    "sign": ("Cedule", [
        ["\"NAHORU\"", "(Ta šipka ukazuje dolů.)"],
        ["(Někdo pod to přeškrtl \"NAHORU\" a napsal \"PROČ\".)"],
    ]),
}

# Ktere persony stoji ve kterem levelu, v poradi zleva doprava. Diky tomu
# se zadna replika ve hre neopakuje a kazda mluvi o svem levelu. Level bez
# zaznamu dostane persony podle poradi z FALLBACK.
PLACEMENTS: dict[int, list[str]] = {
    102: ["moth_keeper"],
    1: ["hood"],
    2: ["farmer"],
    3: ["ropegirl"],
    4: ["miner"],
    5: ["knight", "girl"],
    6: ["angel", "merchant"],
    7: ["doorman"],
    8: ["widow"],
    9: ["orc"],
    10: ["collector", "twin_a"],
    11: ["twin_b"],
    12: ["gambler", "nerissa"],
    13: ["monk", "merchant2"],
    14: ["lamplighter"],
    15: ["bird", "hermit"],
    16: ["seer"],
    17: ["smith"],
    18: ["mother", "child"],
    19: ["novice", "blythe"],
    20: ["slime", "merchant3"],
    21: ["warden_ghost"],
}
FALLBACK = ["sign", "bird", "hood", "girl", "angel"]

MERCHANT_KEYS = {"merchant", "merchant2", "merchant3"}
IDLE_FRAMES = {"moth_keeper": 3, "knight": 2, "orc": 2, "slime": 5, "bird": 2, "warden_ghost": 4}
EXPRESSION_PORTRAITS = MERCHANT_KEYS | {"farmer", "blythe", "nerissa"}


def persona_for(level_index: int, order: int, merchant: bool = False) -> str:
    """Klic persony pro n-te NPC v levelu (obchodnik se bere zvlast)."""
    listed = PLACEMENTS.get(level_index, [])
    if merchant:
        for key in listed:
            if key in MERCHANT_KEYS:
                return key
        return "merchant"
    others = [key for key in listed if key not in MERCHANT_KEYS]
    if order < len(others):
        return others[order]
    return FALLBACK[(level_index * 3 + order) % len(FALLBACK)]


class NPC:
    def __init__(self, x: int, y: int, persona: str):
        self.persona = persona if persona in PERSONAS else "hood"
        self.name, self.scripts = PERSONAS[self.persona]
        self.visits = 0
        self.phase = (x * 0.05) % math.tau
        if self.persona == "sign":
            self.frames = [art.by_height("npc/npc_friendly_05.png", 54)]
        else:
            self.frames = [art.load(f"cast/{self.persona}/idle.png")]
            for i in range(2, IDLE_FRAMES.get(self.persona, 1) + 1):
                self.frames.append(art.load(f"cast/{self.persona}/idle_{i}.png"))
        self.frames = [frame for frame in self.frames if frame is not None]
        self.facing = -1

        width = self.frames[0].get_width() if self.frames else 32
        height = self.frames[0].get_height() if self.frames else 54
        # Pod nohama byva v predloze par prusvitnych radku (stin, prach) -
        # o ne se postava posune dolu, jinak stoji kousek nad zemi.
        self.foot_gap = art.foot_gap(self.frames)
        # stoji nohama na sve dlazdici
        self.rect = pygame.Rect(
            x + TILE_SIZE // 2 - width // 2, y + TILE_SIZE - height, width, height
        )
        self.shadow_width = width - 6
        if self.frames:
            lo, hi = art.base_span(self.frames[0], rows=6 + self.foot_gap)
            self.shadow_width = hi - lo + 12

    @property
    def is_merchant(self) -> bool:
        return self.persona in MERCHANT_KEYS

    @property
    def image(self) -> pygame.Surface | None:
        if not self.frames:
            return None
        if len(self.frames) > 1:
            rate = 280
            return self.frames[(pygame.time.get_ticks() // rate) % len(self.frames)]
        return self.frames[0]

    def near(self, player) -> bool:
        return (
            abs(player.rect.centerx - self.rect.centerx) < TALK_RANGE
            and abs(player.rect.bottom - self.rect.bottom) < TILE_SIZE
        )

    def portrait(self, expression: str = "talk") -> pygame.Surface | None:
        """Detail stejne kresby, ktera stoji pred hracem."""
        if self.persona == "sign":
            return self.image
        if self.persona in EXPRESSION_PORTRAITS and expression in ("calm", "happy", "shock"):
            return art.load(f"cast/{self.persona}/portrait_{expression}.png")
        return art.load(f"cast/{self.persona}/portrait.png")

    def talk(self) -> dialogue.Dialogue:
        """Vrati dialog pro tuhle navstevu; dalsi navsteva posune repliky."""
        script = self.scripts[min(self.visits, len(self.scripts) - 1)]
        self.visits += 1
        return dialogue.Dialogue(
            script,
            speaker=self.name,
            portrait=self.portrait(),
            head_above=self.persona != "sign",
        )

    def update(self, player) -> None:
        # otoci se k hraci
        self.facing = 1 if player.rect.centerx > self.rect.centerx else -1

    def draw(self, surface: pygame.Surface, camera, player=None) -> None:
        rect = camera.apply(self.rect)
        image = self.image
        if image is not None:
            if self.facing > 0 and self.persona != "sign":
                image = pygame.transform.flip(image, True, False)
            # Postava dycha: natahuje se a zase klesne, ale nohy zustavaji na
            # zemi. Driv se cela posouvala nahoru a dolu a pulku casu visela
            # dva pixely nad travou.
            if self.persona != "sign" and len(self.frames) == 1:
                breath = math.sin(pygame.time.get_ticks() * 0.004 + self.phase)
                stretch = max(0, round(breath * BREATH_PIXELS))
                if stretch:
                    image = pygame.transform.scale(
                        image, (image.get_width(), image.get_height() + stretch)
                    )
            ground = rect.bottom
            art.draw_shadow(surface, rect.centerx, ground, self.shadow_width)
            surface.blit(image, (rect.centerx - image.get_width() // 2,
                                 ground + self.foot_gap + FOOT_SINK - image.get_height()))
        else:
            pygame.draw.rect(surface, color("parchment"), rect, border_radius=6)

        if player is not None and self.near(player):
            dialogue.draw_prompt(surface, rect.centerx, rect.y - 8, "E")

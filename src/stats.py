"""Statistiky hrace a predmety - ve stylu Undertale.

Jedna zasoba zivotu pro plosinovku i souboj. LV roste ze zkusenosti (EXP),
kazda uroven prida zivoty a utok. Vybaveni (zbran, zbroj) se nosi, spotrebni
predmety se pouzivaji v souboji nebo z inventare.

`Inventory` tu zustava jako jmeno, protoze na nej odkazuje zbytek hry, ale
uz nese vsechno: penize, staty, vybaveni i batoh.
"""

from dataclasses import dataclass, field

BASE_HP = 20
BASE_ATK = 4
BAG_SIZE = 8            # stejne jako v Undertale - batoh je maly

# Odemykatelne schopnosti. Nejsou to predmety - nejdou koupit ani zahodit,
# hrac je dostane za bosse a uz mu zustanou (Inventory.abilities).
DASH = "dash"


@dataclass(frozen=True)
class ItemDef:
    key: str
    name: str
    kind: str              # "heal" | "weapon" | "armor"
    power: int             # heal = kolik zivotu, weapon = +ATK, armor = +DEF
    price: int
    sprite: str            # soubor v assets/collectibles_items/
    flavor: str            # text pri pouziti / prohlidce


# Katalog. Nazvy jsou zamerne trochu podivne - hra ma byt "shady".
ITEMS: dict[str, ItemDef] = {
    "berry": ItemDef("berry", "Sušená bobule", "heal", 5, 4,
                     "collectibles_items_09.png",
                     "Chutná jako loni. Nebo předloni."),
    "tonic": ItemDef("tonic", "Mechový tonik", "heal", 9, 8,
                     "collectibles_items_19.png",
                     "Voní po jeskyni. Uzdravuje přesto."),
    "feather": ItemDef("feather", "Andělské pírko", "heal", 15, 16,
                       "collectibles_items_15.png",
                       "Je tvoje? Radši se neptej."),
    "halo": ItemDef("halo", "Nalomená svatozář", "heal", 99, 60,
                    "collectibles_items_12.png",
                    "Svítí slabě, ale svítí. Doplní všechny životy."),

    "nail": ItemDef("nail", "Rezavý hřeb", "weapon", 2, 10,
                    "collectibles_items_04.png",
                    "Někdo ho vytáhl ze dveří, které už neexistují."),
    "ember": ItemDef("ember", "Rozžhavená čepel", "weapon", 5, 24,
                     "collectibles_items_05.png",
                     "Pořád teplá. Nikdo neví, po kom."),
    "relic": ItemDef("relic", "Kost světce", "weapon", 8, 50,
                     "collectibles_items_13.png",
                     "Světec by ji chtěl zpátky. Světec už ale nic nechce."),

    "plate": ItemDef("plate", "Dutý plát", "armor", 3, 12,
                     "collectibles_items_08.png",
                     "Zní dutě. Jako většina věcí tady dole."),
    "down": ItemDef("down", "Peří z křídel", "armor", 6, 28,
                    "collectibles_items_18.png",
                    "Měkké. Teplé. Neptá se, čí bylo."),
    "gatestone": ItemDef("gatestone", "Kámen z brány", "armor", 10, 55,
                         "collectibles_items_20.png",
                         "Kus brány, kterou jsi propadl. Teď tě chrání."),
}

# co se da najit v truhlach - bezna dava spotrebni veci, zlata vybaveni
CHEST_LOOT = ["berry", "berry", "tonic", "tonic", "feather"]
GOLDEN_LOOT = ["nail", "plate", "ember", "down", "relic", "gatestone"]

# co prodava obchodnik v kterem aktu (index = cislo aktu od 1)
SHOP_STOCK = {
    1: ["berry", "tonic", "nail", "plate"],
    2: ["tonic", "feather", "ember", "down"],
    3: ["feather", "halo", "relic", "gatestone"],
}


def exp_for_level(level: int) -> int:
    """Kolik EXP je potreba na dalsi uroven."""
    return 10 * level


@dataclass
class Inventory:
    coins: int = 0
    level: int = 1
    exp: int = 0
    hp: int = BASE_HP
    weapon: str | None = None
    armor: str | None = None
    bag: list[str] = field(default_factory=list)
    kills: int = 0          # kolik bossu padlo bojem (ne milosti)
    spared: int = 0         # kolik jich hrac usetril
    abilities: set[str] = field(default_factory=set)   # co uz hrac umi (DASH, ...)
    # Jmena uz osvobozenych tvorecku ("level:sloupec:radek", viz
    # src/rescue.py). Drzi se jmena, ne jen pocet - jinak by se po novem
    # nacteni levelu vratili do klecí a dali se pocitat znovu.
    rescued: set[str] = field(default_factory=set)
    # Klice prectenych kamennych desek ("L3-1", viz src/lore.py). Denik v
    # pauze z nich bere, co uz se da precist znovu.
    lore: set[str] = field(default_factory=set)

    violet_stage: str = "arrival"
    violet_star_level: int = 102
    violet_star: int = -1
    violet_loot: set[str] = field(default_factory=set)
    bell_pass_rung: set[int] = field(default_factory=set)
    bell_pass_scene_seen: bool = False
    outfits_unlocked: set[str] = field(default_factory=set)
    outfit_equipped: str = "default"

    # --- odvozene ---
    @property
    def max_hp(self) -> int:
        return BASE_HP + 4 * (self.level - 1)

    @property
    def atk(self) -> int:
        bonus = ITEMS[self.weapon].power if self.weapon else 0
        return BASE_ATK + (self.level - 1) + bonus

    @property
    def defense(self) -> int:
        return ITEMS[self.armor].power if self.armor else 0

    # --- kompatibilita se starym kodem plosinovky ---
    @property
    def armor_level(self) -> int:
        return self.defense

    @property
    def weapon_level(self) -> int:
        return ITEMS[self.weapon].power if self.weapon else 0

    @property
    def potions(self) -> int:
        return sum(1 for key in self.bag if ITEMS[key].kind == "heal")

    # --- zivoty a zkusenost ---
    def heal(self, amount: int) -> int:
        before = self.hp
        self.hp = min(self.max_hp, self.hp + amount)
        return self.hp - before

    def hurt(self, amount: int) -> int:
        dealt = max(1, amount - self.defense // 2)
        self.hp = max(0, self.hp - dealt)
        return dealt

    def gain_exp(self, amount: int) -> list[int]:
        """Prida EXP; vraci seznam novych urovni, ktere hrac ziskal."""
        self.exp += amount
        gained = []
        while self.exp >= exp_for_level(self.level):
            self.exp -= exp_for_level(self.level)
            self.level += 1
            self.hp = self.max_hp          # postup do urovne uzdravi
            gained.append(self.level)
        return gained

    # --- predmety ---
    def add_item(self, key: str) -> bool:
        """Prida predmet. Lepsi zbran nebo zbroj se rovnou nasadi, ostatni jde
        do batohu (kdyz je misto)."""
        if key not in ITEMS:
            return False
        if self.auto_equip(key):
            return True
        if len(self.bag) >= BAG_SIZE:
            return False
        self.bag.append(key)
        return True

    def auto_equip(self, key: str) -> bool:
        """Zbran/zbroj se nasadi, kdyz je lepsi nez soucasna. Stara jde do
        batohu, pokud je misto - jinak se zahodi (je horsi, nic se nedeje)."""
        item = ITEMS[key]
        if item.kind not in ("weapon", "armor"):
            return False
        current = getattr(self, item.kind)
        if current and ITEMS[current].power >= item.power:
            return False
        setattr(self, item.kind, key)
        if current and len(self.bag) < BAG_SIZE:
            self.bag.append(current)
        return True

    def is_equipped(self, key: str) -> bool:
        return key in (self.weapon, self.armor)

    # --- tvorecci v klecích (src/rescue.py) ---
    @property
    def rescued_count(self) -> int:
        return len(self.rescued)

    def is_rescued(self, name: str) -> bool:
        return name in self.rescued

    def rescue(self, name: str) -> bool:
        """Zapise osvobozeneho tvorecka. False, kdyz uz byl venku."""
        if name in self.rescued:
            return False
        self.rescued.add(name)
        return True

    # --- lore tabulky (src/lore.py) ---
    def has_read(self, key: str) -> bool:
        return key in self.lore

    def read_lore(self, key: str) -> bool:
        """Zapise prectenou desku. False, kdyz uz prectena byla."""
        if key in self.lore:
            return False
        self.lore.add(key)
        return True

    # --- schopnosti ---
    def has_ability(self, name: str) -> bool:
        return name in self.abilities

    def unlock_ability(self, name: str) -> bool:
        """Odemkne schopnost. False, kdyz ji hrac uz umel."""
        if name in self.abilities:
            return False
        self.abilities.add(name)
        return True

    def use_item(self, index: int) -> str:
        """Pouzije predmet z batohu; vraci text o tom, co se stalo."""
        if index < 0 or index >= len(self.bag):
            return ""
        item = ITEMS[self.bag.pop(index)]
        if item.kind == "heal":
            healed = self.heal(item.power)
            if healed == 0:
                return f"{item.name}. Zdraví už bylo plné."
            return f"{item.name}. +{healed} HP."
        if item.kind == "weapon":
            old = self.weapon
            self.weapon = item.key
            if old:
                self.bag.append(old)
            return f"Nasazeno: {item.name}. ÚTOK {self.atk}."
        if item.kind == "armor":
            old = self.armor
            self.armor = item.key
            if old:
                self.bag.append(old)
            return f"Nasazeno: {item.name}. OBRANA {self.defense}."
        return ""

    def drop_item(self, index: int) -> str:
        """Zahodi vec z batohu. Vraci text o tom, co se stalo.

        Jako v Undertale: misto v batohu je malo a nekdy se hodi vic nez to,
        co v nem lezi. Nasazenou zbran ani zbroj to nesundava - ta v batohu
        neni.
        """
        if index < 0 or index >= len(self.bag):
            return ""
        item = ITEMS[self.bag.pop(index)]
        return f"{item.name} zůstalo ležet. Tady dole to nikomu nechybí."

    def buy(self, key: str, price: int | None = None) -> bool:
        """Koupi predmet. `price` prebije cenu z katalogu (sleva za tvorecky)."""
        item = ITEMS[key]
        cost = item.price if price is None else max(0, price)
        if self.coins < cost or not self.add_item(key):
            return False
        self.coins -= cost
        return True

    # --- ulozeni ---
    def to_dict(self) -> dict:
        return {
            "coins": self.coins,
            "level": self.level,
            "exp": self.exp,
            "hp": self.hp,
            "weapon": self.weapon,
            "armor": self.armor,
            "bag": list(self.bag),
            "kills": self.kills,
            "spared": self.spared,
            # set se do JSON neulozi, do souboru jde serazeny seznam
            "abilities": sorted(self.abilities),
            "rescued": sorted(self.rescued),
            "lore": sorted(self.lore),
            "violet_stage": self.violet_stage,
            "violet_star_level": self.violet_star_level,
            "violet_star": self.violet_star,
            "violet_loot": sorted(self.violet_loot),
            "bell_pass_rung": sorted(self.bell_pass_rung),
            "bell_pass_scene_seen": self.bell_pass_scene_seen,
            "outfits_unlocked": sorted(self.outfits_unlocked),
            "outfit_equipped": self.outfit_equipped,
        }

    def load_dict(self, data: dict) -> None:
        self.coins = int(data.get("coins", 0))
        self.level = max(1, int(data.get("level", 1)))
        self.exp = int(data.get("exp", 0))
        self.weapon = data.get("weapon") if data.get("weapon") in ITEMS else None
        self.armor = data.get("armor") if data.get("armor") in ITEMS else None
        self.bag = [key for key in data.get("bag", []) if key in ITEMS][:BAG_SIZE]
        self.kills = int(data.get("kills", 0))
        self.spared = int(data.get("spared", 0))
        saved = data.get("abilities", [])
        if not isinstance(saved, list):
            saved = []
        self.abilities = {name for name in saved if isinstance(name, str)}
        freed = data.get("rescued", [])
        if not isinstance(freed, list):
            freed = []
        self.rescued = {name for name in freed if isinstance(name, str)}
        from src import violet
        stage = data.get("violet_stage")
        self.violet_stage = stage if stage in violet.STAGES else violet.INTRO
        self.violet_star_level = data.get("violet_star_level", violet.LEVEL)
        star = data.get("violet_star", -1)
        self.violet_star = star if type(star) is int else -1
        loot = data.get("violet_loot", [])
        self.violet_loot = {k for k in loot if isinstance(k, str)} if isinstance(loot, list) else set()
        old_bells = data.get("bell_pass_rung", [])
        self.bell_pass_rung = {g for g in old_bells if type(g) is int and 0 <= g <= 2} if isinstance(old_bells, list) else set()
        self.bell_pass_scene_seen = data.get("bell_pass_scene_seen") is True
        from src.outfits import COSTUMES
        costumes = data.get("outfits_unlocked", [])
        self.outfits_unlocked = {name for name in costumes if isinstance(name, str)
                                  and name in COSTUMES and name != "default"} if isinstance(costumes, list) else set()
        equipped = data.get("outfit_equipped", "default")
        self.outfit_equipped = equipped if equipped == "default" or equipped in self.outfits_unlocked else "default"
        read = data.get("lore", [])
        if not isinstance(read, list):
            read = []
        self.lore = {key for key in read if isinstance(key, str)}
        self.hp = max(1, min(self.max_hp, int(data.get("hp", self.max_hp))))

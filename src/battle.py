"""Souboj ve stylu Undertale - proti bossovi i proti nahodnemu setkani.

Tah hrace: menu BOJ / AKCE / PREDMET / MILOST.
    BOJ     - casovaci pruh, cim bliz stredu, tim vetsi poskozeni
    AKCE    - prohlidka nebo mluveni; nektere akce zvysi ochotu k milosti
    PREDMET - pouzije vec z batohu
    MILOST  - usetrit (jde az po dost akcich) nebo utect

Tah protivnika: hracova duse (srdicko) uhyba v ramecku pred strelami. Kazdy
protivnik ma vlastni vzor strel (`pattern`) a vlastni repliky.

Souboj se nesklada sam - dostane hotovou definici protivnika:
    boss_battle(act, inventory)         boss na konci aktu (utect nejde)
    encounter_battle(key, inventory)    kdo na hrace vyskocil cestou

Obe vedou na stejnou tridu `Battle`, jen s jinym slovnikem. Definice bossu
jsou nize v BOSS_DATA, nahodna setkani v src/encounters.py.

Stavovy automat:
    INTRO -> MENU -> (FIGHT_BAR | ACT_MENU | ITEM_MENU | MERCY_MENU)
          -> RESOLVE (text) -> ENEMY_TALK -> DODGE -> MENU ...
    WIN / SPARED / FLED / LOST ukoncuji souboj.
"""

import math
import random

import pygame

from src import art, battle_fx, dialogue, encounters, fonts, keybinds, sfx, stats
from src.settings import color
from src.view import VIEW

# strela pro nahodna setkani (bossove maji svoje, viz art.BULLET_SPRITES)
ENCOUNTER_BULLET = "particles_fx/particles_fx_10.png"

INTRO = "intro"
MENU = "menu"
FIGHT_BAR = "fight"
ACT_MENU = "act"
ITEM_MENU = "item"
MERCY_MENU = "mercy"
RESOLVE = "resolve"
ENEMY_TALK = "enemy_talk"
DODGE = "dodge"
WIN = "win"
SPARED = "spared"
FLED = "fled"          # jen u nahodnych setkani - boss utect nenecha
LOST = "lost"

BUTTONS = ["BOJ", "AKCE", "PŘEDMĚT", "MILOST"]
BUTTON_STATES = [FIGHT_BAR, ACT_MENU, ITEM_MENU, MERCY_MENU]   # co ktere tlacitko otevre
# svisle rozlozeni obrazovky (boss 40-300, okno, stav, tlacitka)
BOX_TOP = 318
BOX_H = 178
BOX_SIDE = BOX_H          # okno uhybani je ctverec, stejne vysoke jako textove okno
BOX_BORDER = 5            # tlusty bily ramecek jako v Undertale
MORPH_SPEED = 0.35        # jak rychle se okno meni mezi siroky a ctverec
SLASH_FRAMES = 14         # jak dlouho trva seknuti pres nepritele
BUTTON_ICON = 24          # sirka mista pro ikonku (nebo srdicko) v tlacitku
BUTTON_ICON_GAP = 8       # mezera mezi ikonkou a napisem
BUTTON_PAD = 14           # vnitrni okraj tlacitka
BUTTON_SPACE = 20         # mezera mezi tlacitky
SHAKE_FRAMES = 10         # jak dlouho se trese obraz po zasahu duse
STATS_Y = 514
BUTTONS_Y = 548

# Obtiznost souboje. Puvodni hodnoty byly na hranici toho, co sla uhrat:
# duse se hybala pomaleji nez strely, po zasahu mela kratkou nezranitelnost
# a ukazatel utoku letel tak rychle, ze stred se trefil spis nahodou.
SOUL_SPEED = 4.2          # duse je ted rychlejsi nez vetsina strel
SOUL_HURT_FRAMES = 60     # delsi nezranitelnost po zasahu (1 sekunda)
BAR_SPEED = 6.5           # pomalejsi ukazatel utoku - stred jde trefit zamerne
HIT_ZONE = 44             # sirka zeleneho stredu v pixelech (driv 26)

# --- definice bossu -------------------------------------------------------
# hp, atk, exp a coiny za vitezstvi, kolik akci je potreba k milosti,
# repliky a vlastni akce
BOSS_DATA = {
    1: {
        "hp": 44, "atk": 4, "exp": 30, "coins": 40, "mercy_after": 2,
        "intro": ["Hollow Warden se probudil. Kámen v něm skřípe.",
                  "\"Nikdo neprochází. Nikdo neprošel. Nikdo neprojde.\""],
        "acts": {
            "Prohlédnout": ["HOLLOW WARDEN. ÚTOK 4, OBRANA 4.",
                            "Kámen, který zapomněl, že byl socha. Hlídá dveře, "
                            "které nikam nevedou."],
            "Oslovit": ["\"Kdo tě poslal?\" Warden mlčí. Pak: \"...Nikdo. To je horší.\"",
                        "Zdá se, že ho to zaskočilo."],
            "Poklonit se": ["Ukloníš se. Warden se pokusí taky. Něco v něm praskne.",
                            "Vypadá... vděčně?"],
        },
        "taunts": ["\"Dveře jsou moje. Ty jsi jen prach před nimi.\"",
                   "\"Byl jsem tu před světlem. Budu tu po něm.\"",
                   "\"...Proč se mnou mluvíš? Nikdo se mnou nemluví.\""],
        "spare_line": "Warden ustoupí ode dveří. \"Jdi. Než si to rozmyslím. "
                      "Než si vzpomenu.\"",
        "kill_line": "Warden se rozpadá. Poslední kámen dopadne k tvým nohám. Je tichý.",
    },
    2: {
        "hp": 66, "atk": 5, "exp": 55, "coins": 70, "mercy_after": 3,
        "intro": ["Kořenář se vyhrabal z hlíny. Kořeny mu praskají z úst.",
                  "\"Ty jsi to světlo? Ne. Ty jsi jen to, co po něm zbylo.\""],
        "acts": {
            "Prohlédnout": ["KOŘENÁŘ. ÚTOK 5, OBRANA 2.",
                            "Roste ze všeho, co sem kdy spadlo. Včetně těch, co spadli."],
            "Zalít": ["Nemáš vodu. Předstíráš, že máš. Kořenář to nepozná.",
                      "Listy se mu narovnaly. Má radost."],
            "Zazpívat": ["Zpíváš. Falešně. Kořenář se kývá do rytmu.",
                         "\"...Nahoře takhle nezpívali. Tam nezpívali vůbec.\""],
        },
        "taunts": ["\"Zůstaň. Zapustíš kořeny. Všichni je zapustili.\"",
                   "\"Světlo shora je jed. Já to vím. Já pod ním rostu.\"",
                   "\"Není to hezké? Všechno tady dole roste. I ty.\""],
        "spare_line": "Kořenář se stáhne do země. Zůstane po něm květina. "
                      "Nesahej na ni.",
        "kill_line": "Kořenář uschne. Kořeny se pustí a hlína se zavře. "
                     "Jako by tu nikdy nebyl.",
    },
    3: {
        "hp": 88, "atk": 7, "exp": 90, "coins": 110, "mercy_after": 3,
        "intro": ["Před poslední branou stojí Škleb. Vidle za sebou táhne po kameni.",
                  "\"Svatozář? Až sem? Tak to ti ji vezmu osobně.\""],
        "acts": {
            "Prohlédnout": ["ŠKLEB. ÚTOK 7, OBRANA 3.",
                            "Kdysi taky nosil světlo. Teď nosí jen úsměv. "
                            "Ten mu nikdo nevzal, protože o něj nikdo nestál."],
            "Oplatit úsměv": ["Usměješ se na něj. Škleb se zarazí.",
                              "\"...Tohle se tu nedělá.\" Zuby mu trochu povolí."],
            "Zeptat se na rohy": ["\"Bolely, když rostly?\" Škleb chvíli mlčí.",
                                  "\"...Každou noc. Nikdo se nikdy nezeptal.\""],
            "Ukázat na bránu": ["Ukážeš nahoru, k bráně. Škleb se nepodívá.",
                                "\"Vím, kde je. Dívám se na ni celou věčnost.\""],
        },
        "taunts": ["\"Nahoře tě nechtěli. Dole tě chci já. Na vidle.\"",
                   "\"Pád bolí jen poprvé. Pak si zvykneš. Jako já.\"",
                   "\"Proč se pořád usmívám? Protože mi nic jiného nezbylo.\"",
                   "\"Brána je hned za mnou. Tak blízko. Tak daleko.\""],
        "spare_line": "Škleb sklopí vidle a ustoupí od brány. \"Jdi nahoru. "
                      "A až tam budeš... řekni jim, že jsem se usmíval.\"",
        "kill_line": "Škleb padne. Úsměv mu zůstane, i když už nikomu nepatří. "
                     "Brána je volná.",
    },
}


def draw_box(surface: pygame.Surface, rect: pygame.Rect) -> None:
    """Undertale okno: cerna vypln, tlusty bily ramecek, ostre rohy."""
    pygame.draw.rect(surface, (0, 0, 0), rect)
    pygame.draw.rect(surface, (255, 255, 255), rect, BOX_BORDER)


class Bullet:
    __slots__ = ("x", "y", "vx", "vy", "radius", "life", "homing")

    def __init__(self, x, y, vx, vy, radius=7, life=400, homing=0.0):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.radius = radius
        self.life = life
        self.homing = homing


def boss_battle(act: int, inventory: stats.Inventory, practice: bool = False) -> "Battle":
    """Souboj s bossem daneho aktu.

    `practice` = cvicny zapas na cvicisti (src/training.py): da se z nej
    utect, prohra nezabije a za vyhru nejsou odmeny.
    """
    act = act if act in BOSS_DATA else 1
    frames, name = art.BOSSES[act]
    data = dict(BOSS_DATA[act])
    data.update(
        name=name,
        frames=frames,
        bullet=art.BULLET_SPRITES[act],
        pattern=act,
        can_flee=practice,     # boss stoji mezi hracem a dvermi - krome cviciste
        practice=practice,
        poses=art.BOSS_POSES.get(act, {}),
        faces=art.BOSS_FACES.get(act, {}),
    )
    return Battle(data, inventory)


def encounter_battle(key: str, inventory: stats.Inventory) -> "Battle":
    """Souboj s nekym, kdo na hrace vyskocil cestou (viz src/encounters.py).

    Nepritel je kreslena postava z assets/npc/, takze mu staci jeden snimek
    a portret; a da se pred nim utect, protoze nic nehlida.
    """
    source = encounters.ENEMIES[key]
    data = dict(source)
    data.update(
        frames=[f"{art.NPC_ART_DIR}/{source['folder']}/sprite.png"],
        bullet=ENCOUNTER_BULLET,
        can_flee=True,
    )
    return Battle(data, inventory)


class Battle:
    """Jeden souboj. `data` popisuje protivnika - viz BOSS_DATA a encounters."""

    def __init__(self, data: dict, inventory: stats.Inventory):
        self.data = data
        self.pattern = data.get("pattern", 1)
        self.folder = data.get("folder")        # kreslena postava, kvuli vyrazum
        self.practice = data.get("practice", False)
        self.inventory = inventory
        self.boss_name = data["name"]
        self.frames = [art.load(path) for path in data.get("frames", ())]
        self.frames = [f for f in self.frames if f is not None]
        # utok / bolest / smrt, pokud je protivnik ma nakreslene
        self.poses = {
            name: [f for f in map(art.load, paths) if f is not None]
            for name, paths in data.get("poses", {}).items()
        }
        self.faces = data.get("faces", {})

        self.boss_hp = self.data["hp"]
        self.boss_max = self.data["hp"]
        self.mercy_points = 0
        self.turn = 0
        self.time = 0
        self.state = INTRO
        self.result: str | None = None      # "win" | "spared" | "lost"

        self.dialog: dialogue.Dialogue | None = self._say(
            self.data["intro"], "calm"
        )
        self.selected = 0
        self.sub_index = 0
        self.message = ""
        self.hurt_flash = 0

        # casovaci pruh
        self.bar_pos = 0.0
        self.bar_dir = 1

        # uhybaci faze
        self.box = pygame.Rect(0, 0, BOX_SIDE, BOX_SIDE)     # cil pro uhybani: ctverec
        self.box.center = (VIEW.center_x, BOX_TOP + BOX_H // 2)
        # okno, ktere se skutecne kresli; plynule se meni mezi textovym a ctvercem
        wide = self._text_box()
        self._frame_f = [float(wide.x), float(wide.y), float(wide.w), float(wide.h)]
        self.frame = wide.copy()
        self.soul = pygame.Rect(0, 0, 16, 16)
        self.soul.center = self.box.center
        self.soul_hurt = 0
        self.bullets: list[Bullet] = []
        self.dodge_left = 0
        self.bullet_sprite = art.load(self.data["bullet"])

        # efekty: plynuly pruh zivota, cisla poskozeni, seknuti, trasení, rozpad
        self.hp_shown = float(self.boss_hp)
        self.popups: list[battle_fx.FloatingText] = []
        self.slash = 0
        self.shake = 0
        self._shake_buf: pygame.Surface | None = None
        self.dust: battle_fx.Disintegrate | None = None
        self.spare_time = 0
        self._button_cache = None             # (sirka obrazovky, font, obdelniky)
        self._queued: list[list] = []        # [snimky do prehrani, jmeno zvuku]

        self.big = fonts.get(30)
        self.font = fonts.get(22)
        self.small = fonts.get(18)

    @property
    def spareable(self) -> bool:
        """Protivnik uz je presvedceny a da se usetrit."""
        return self.mercy_points >= self.data["mercy_after"]

    # --- vstup -----------------------------------------------------------
    def handle_event(self, event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        key = event.key
        confirm = keybinds.matches(key, "confirm", "interact", "jump")
        back = keybinds.matches(key, "cancel", "attack")

        if self.state in (INTRO, RESOLVE, ENEMY_TALK, WIN, SPARED, FLED, LOST):
            if confirm and self.dialog is not None:
                self.dialog.confirm()
            return

        if self.state == MENU:
            if keybinds.matches(key, "left"):
                self.selected = (self.selected - 1) % len(BUTTONS)
                sfx.play("menu_move")
            elif keybinds.matches(key, "right"):
                self.selected = (self.selected + 1) % len(BUTTONS)
                sfx.play("menu_move")
            elif confirm:
                self._open_button()
            return

        if self.state == FIGHT_BAR:
            if confirm:
                self._strike()
            return

        if self.state in (ACT_MENU, ITEM_MENU, MERCY_MENU):
            options = self._options()
            if keybinds.matches(key, "up"):
                self.sub_index = (self.sub_index - 1) % max(1, len(options))
                sfx.play("menu_move")
            elif keybinds.matches(key, "down"):
                self.sub_index = (self.sub_index + 1) % max(1, len(options))
                sfx.play("menu_move")
            elif back:
                sfx.play("menu_move")
                self.state = MENU
            elif confirm and options:
                self._choose(options[self.sub_index])

    def _open_button(self) -> None:
        sfx.play("menu_select")
        self.sub_index = 0
        # Podle stavu, ne podle textu na tlacitku. Kdyz napisy dostaly
        # diakritiku, porovnani s "PREDMET" prestalo sedet a tlacitko
        # PREDMET otviralo MILOST - v souboji neslo nic pouzit.
        state = BUTTON_STATES[self.selected]
        if state == FIGHT_BAR:
            self.bar_pos = 0.0
            self.bar_dir = 1
        self.state = state

    def _options(self) -> list[str]:
        if self.state == ACT_MENU:
            return list(self.data["acts"].keys())
        if self.state == ITEM_MENU:
            return [stats.ITEMS[key].name for key in self.inventory.bag] or ["(batoh je prázdný)"]
        if self.state == MERCY_MENU:
            return ["Ušetřit", "Utéct"]
        return []

    # --- tah hrace ---------------------------------------------------------
    def _strike(self) -> None:
        accuracy = 1.0 - abs(self.bar_pos - 0.5) * 2      # 1 = presne uprostred
        damage = max(1, int(self.inventory.atk * (0.6 + 1.6 * accuracy)))
        self.boss_hp = max(0, self.boss_hp - damage)
        self.hurt_flash = 14
        self.slash = SLASH_FRAMES
        sfx.play("slash")
        self._queued.append([8, "enemy_hit"])
        self.popups.append(battle_fx.FloatingText(
            str(damage), VIEW.center_x, 110,
            color("coin") if accuracy > 0.85 else color("spike"),
        ))
        note = "Přesný zásah!" if accuracy > 0.85 else ""
        self.message = f"Zásah za {damage}. {note}".strip()
        if self.boss_hp == 0:
            self._finish(WIN, self.data["kill_line"])
            return
        self._resolve([self.message])

    def _choose(self, option: str) -> None:
        if self.state == ACT_MENU:
            sfx.play("menu_select")
            lines = list(self.data["acts"][option])
            if option != "Prohlédnout":
                self.mercy_points += 1
                if self.mercy_points >= self.data["mercy_after"]:
                    lines.append(f"{self.boss_name} váhá. Dá se ušetřit.")
            self._resolve(lines)
        elif self.state == ITEM_MENU:
            if not self.inventory.bag:
                self._resolve(["Nemáš nic. Ani drobné. Ani dobré slovo."])
                return
            hp_before = self.inventory.hp
            text = self.inventory.use_item(self.sub_index)
            sfx.play("heal" if self.inventory.hp > hp_before else "menu_select")
            self._resolve([text])
        elif self.state == MERCY_MENU:
            if option == "Utéct":
                if not self.data.get("can_flee", False):
                    self._resolve([f"Není kam. {self.boss_name} stojí mezi tebou a dveřmi."])
                    return
                # utek je vzdy mozny, ale nic za nej neni - ani EXP, ani coiny
                self._finish(FLED, f"Utečeš. {self.boss_name} tě nehoní. To je horší.")
                return
            if self.mercy_points >= self.data["mercy_after"]:
                self._finish(SPARED, self.data["spare_line"])
            else:
                self._resolve([f"{self.boss_name} to nebere. Ještě ne."])

    def _say(self, lines: list[str], expression: str = "talk") -> dialogue.Dialogue:
        """Replika protivnika i s portretem.

        Kreslene postavy z assets/npc/ maji ctyri vyrazy, takze v okne je
        videt, jestli protivnik mluvi, usmiva se nebo se lekl. Bossove
        portret maji, jen kdyz k nim jsou nakreslene vyrazy (BOSS_FACES).
        """
        if self.faces:
            path = self.faces.get(expression) or self.faces.get("talk")
            portrait = art.trimmed(path) if path else None
        elif self.folder:
            portrait = art.npc_face(self.folder, expression)
        else:
            portrait = None
        return dialogue.Dialogue(lines, speaker=self.boss_name, portrait=portrait)

    def _resolve(self, lines: list[str]) -> None:
        self.state = RESOLVE
        self.dialog = dialogue.Dialogue(lines)

    def _finish(self, outcome: str, line: str) -> None:
        self.state = outcome
        if outcome == WIN:
            sfx.play("dust")
        elif outcome == SPARED:
            sfx.play("spare")
        if self.practice:
            # cvicny zapas - bez EXP, coinu i zapisu do statistik
            face = {WIN: "shock", SPARED: "happy", FLED: "calm"}.get(outcome, "talk")
            self.dialog = self._say([line, "Jen cvičně. Příště to bude doopravdy."], face)
            return
        if outcome == WIN:
            self.inventory.kills += 1
            self.inventory.coins += self.data["coins"]
            gained = self.inventory.gain_exp(self.data["exp"])
            extra = f" LV {gained[-1]}!" if gained else ""
            line = f"{line}\n+{self.data['exp']} EXP, +{self.data['coins']} coinů.{extra}"
        elif outcome == SPARED:
            self.inventory.spared += 1
            self.inventory.coins += self.data["coins"] // 2
            line = f"{line}\n+{self.data['coins'] // 2} coinů. Bez EXP. Něco lepšího."
        face = {WIN: "shock", SPARED: "happy", FLED: "calm"}.get(outcome, "talk")
        self.dialog = self._say([line], face)

    # --- tah bosse ---------------------------------------------------------
    def _update_effects(self) -> None:
        """Pruh zivota, cisla, seknuti, trasení, rozpad a zpozdene zvuky."""
        if self.hp_shown > self.boss_hp:
            drop = max(0.4, (self.hp_shown - self.boss_hp) * 0.1)
            self.hp_shown = max(float(self.boss_hp), self.hp_shown - drop)
        for popup in self.popups:
            popup.update()
        self.popups = [p for p in self.popups if not p.done]
        if self.slash > 0:
            self.slash -= 1
        if self.shake > 0:
            self.shake -= 1
        if self.dust is not None:
            self.dust.update()
        if self.state == SPARED:
            self.spare_time += 1
        for item in self._queued:
            item[0] -= 1
        due = [name for delay, name in self._queued if delay <= 0]
        self._queued = [item for item in self._queued if item[0] > 0]
        for name in due:
            sfx.play(name)

    def _morph(self, target: pygame.Rect) -> None:
        """Posune kreslene okno k cili; kdyz je blizko, prisadne presne."""
        goal = (target.x, target.y, target.w, target.h)
        for i in range(4):
            diff = goal[i] - self._frame_f[i]
            if abs(diff) < 2:
                self._frame_f[i] = float(goal[i])
            else:
                self._frame_f[i] += diff * MORPH_SPEED
        self.frame = pygame.Rect(*(round(v) for v in self._frame_f))

    def _start_enemy_turn(self) -> None:
        self.turn += 1
        taunt = random.choice(self.data["taunts"])
        self.state = ENEMY_TALK
        self.dialog = self._say([taunt], "talk")

    def _start_dodge(self) -> None:
        self.state = DODGE
        self.bullets.clear()
        self.soul.center = self.box.center
        # s kazdym tahem je faze o kousek delsi, ale zdaleka ne tak jako driv
        self.dodge_left = 200 + min(130, self.turn * 22)
        self.spawn_clock = 0

    def _spawn(self) -> None:
        """Vzor strel podle protivnika (`pattern` v jeho definici)."""
        box = self.box
        wave = self.turn
        reach = box.width * 0.6      # odkud se spawnuji strely kolem okna

        if self.pattern == "claws":
            # Mirren: dvojice skrabancu ze stran, rychle a nizko za sebou
            if self.spawn_clock % max(18, 34 - wave * 2) == 0:
                side = random.choice((-1, 1))
                x = box.left - 10 if side > 0 else box.right + 10
                y = random.randint(box.top + 14, box.bottom - 14)
                for step in (0, 26):
                    self.bullets.append(
                        Bullet(x - side * step, y + step // 3, side * 2.6, 0, 5)
                    )
            return

        if self.pattern == "teeth":
            # Grimsby: rada zubu zdola, uprostred vzdy dve mezery vedle sebe.
            # Jedna mezera byla na nahodne setkani moc - hrac na ni nestihl
            # dojet a rada ho sebrala skoro pokazde.
            if self.spawn_clock % max(36, 64 - wave * 4) == 0:
                slots = 5
                skip = random.randrange(slots - 1)
                for i in range(slots):
                    if i in (skip, skip + 1):
                        continue
                    x = box.left + (i + 0.5) * box.width / slots
                    self.bullets.append(Bullet(x, box.bottom + 10, 0, -2.0, 7))
            if wave >= 3 and self.spawn_clock % 90 == 0:
                self.bullets.append(
                    Bullet(box.left - 10, box.centery, 2.6, 0, 9)
                )
            return

        if self.pattern == "gaze":
            # Umbriel: navadene oci a k tomu prstenec, ktery se stahuje ke
            # stredu - pred samotnymi ocima se dalo jen ujizdet dokola.
            if self.spawn_clock % max(20, 38 - wave * 3) == 0:
                angle = random.uniform(0, math.tau)
                self.bullets.append(Bullet(
                    box.centerx + math.cos(angle) * reach,
                    box.centery + math.sin(angle) * reach,
                    0, 0, 6, life=240, homing=0.08,
                ))
            if self.spawn_clock % 80 == 0:
                for i in range(7):
                    a = i / 7 * math.tau + self.spawn_clock * 0.01
                    self.bullets.append(Bullet(
                        box.centerx + math.cos(a) * reach * 0.9,
                        box.centery + math.sin(a) * reach * 0.9,
                        -math.cos(a) * 1.9, -math.sin(a) * 1.9, 5,
                    ))
            return

        if self.pattern == 1:
            # padajici kameni shora, obcas dva vedle sebe
            if self.spawn_clock % max(16, 30 - wave * 2) == 0:
                x = random.randint(box.left + 8, box.right - 8)
                self.bullets.append(Bullet(x, box.top - 10, 0, random.uniform(1.8, 2.6), 8))
                if wave >= 4 and random.random() < 0.25:
                    x2 = min(box.right - 8, max(box.left + 8, x + random.choice((-70, 70))))
                    self.bullets.append(Bullet(x2, box.top - 10, 0, 2.2, 8))
        elif self.pattern == 2:
            # semena letici ze stran ve vlnach nahoru-dolu
            if self.spawn_clock % max(14, 26 - wave) == 0:
                side = random.choice((-1, 1))
                x = box.left - 10 if side > 0 else box.right + 10
                y = random.randint(box.top + 10, box.bottom - 10)
                self.bullets.append(Bullet(x, y, side * random.uniform(2.0, 2.8), 0, 6))
            if wave >= 3 and self.spawn_clock % 70 == 0:
                # klic z korenu ze zeme
                x = random.randint(box.left + 12, box.right - 12)
                self.bullets.append(Bullet(x, box.bottom + 8, 0, -2.2, 9))
        else:
            # navadene stripky, obcas prstenec
            if self.spawn_clock % max(20, 40 - wave * 3) == 0:
                angle = random.uniform(0, math.tau)
                r = reach
                x = box.centerx + math.cos(angle) * r
                y = box.centery + math.sin(angle) * r
                self.bullets.append(Bullet(x, y, 0, 0, 6, life=220, homing=0.06))
            if wave >= 3 and self.spawn_clock % 140 == 0:
                for i in range(6):
                    a = i / 6 * math.tau
                    self.bullets.append(
                        Bullet(box.centerx, box.top - 6, math.cos(a) * 2.2, math.sin(a) * 2.2 + 1.0, 5)
                    )

    def _update_dodge(self) -> None:
        if self.frame != self.box:
            return                  # okno se jeste zmensuje na ctverec
        keys = pygame.key.get_pressed()
        dx = keybinds.axis(keys, "left", "right")
        dy = keybinds.axis(keys, "up", "down")
        self.soul.x += int(dx * SOUL_SPEED)
        self.soul.y += int(dy * SOUL_SPEED)
        self.soul.clamp_ip(self.box.inflate(-2 * BOX_BORDER, -2 * BOX_BORDER))

        self.spawn_clock += 1
        self._spawn()

        if self.soul_hurt > 0:
            self.soul_hurt -= 1

        alive = []
        for b in self.bullets:
            if b.homing:
                b.vx += (self.soul.centerx - b.x) * b.homing * 0.03
                b.vy += (self.soul.centery - b.y) * b.homing * 0.03
                speed = math.hypot(b.vx, b.vy)
                if speed > 2.4:
                    b.vx, b.vy = b.vx / speed * 2.4, b.vy / speed * 2.4
            b.x += b.vx
            b.y += b.vy
            b.life -= 1
            if b.life <= 0:
                continue
            if not self.box.inflate(60, 60).collidepoint(b.x, b.y):
                continue
            if self.soul_hurt == 0 and math.hypot(b.x - self.soul.centerx, b.y - self.soul.centery) < b.radius + 6:
                dealt = self.inventory.hurt(self.data["atk"])
                self.soul_hurt = SOUL_HURT_FRAMES
                self.shake = SHAKE_FRAMES
                sfx.play("soul_hurt")
                self.message = f"-{dealt} HP"
                if self.inventory.hp <= 0:
                    self.state = LOST
                    if self.practice:
                        self.dialog = self._say(
                            [f"Klesneš na kolena. {self.boss_name} skloní zbraň.",
                             "Tady se neumírá. Tady se jen učí."], "happy")
                    else:
                        self.dialog = dialogue.Dialogue(
                            ["Světlo zhaslo. Někdo nahoře si toho ani nevšiml."]
                        )
                    return
                continue
            alive.append(b)
        self.bullets = alive

        self.dodge_left -= 1
        if self.dodge_left <= 0:
            self.bullets.clear()
            self.state = MENU
            self.message = ""

    # --- beh ---------------------------------------------------------------
    def update(self) -> None:
        self.time += 1
        if self.hurt_flash > 0:
            self.hurt_flash -= 1
        self._morph(self.box if self.state == DODGE else self._text_box())
        self._update_effects()

        if self.state == FIGHT_BAR:
            self.bar_pos += self.bar_dir * BAR_SPEED / 300
            if self.bar_pos >= 1.0 or self.bar_pos <= 0.0:
                self.bar_dir *= -1
                self.bar_pos = max(0.0, min(1.0, self.bar_pos))
            return

        if self.state == DODGE:
            self._update_dodge()
            return

        if self.dialog is not None:
            self.dialog.update()
            if self.dialog.done:
                self.dialog = None
                if self.state == INTRO:
                    self.state = MENU
                elif self.state == RESOLVE:
                    self._start_enemy_turn()
                elif self.state == ENEMY_TALK:
                    self._start_dodge()
                elif self.state in (WIN, SPARED, FLED, LOST):
                    self.result = self.state

    # --- kresleni ----------------------------------------------------------
    def draw(self, surface: pygame.Surface) -> None:
        if self.shake <= 0:
            self._render(surface)
            return
        # zasah duse: cely obraz se na chvili zatrese
        if self._shake_buf is None or self._shake_buf.get_size() != surface.get_size():
            self._shake_buf = pygame.Surface(surface.get_size())
        self._render(self._shake_buf)
        reach = 1 + self.shake // 2
        surface.fill((0, 0, 0))
        surface.blit(self._shake_buf, (random.randint(-reach, reach), random.randint(-reach, reach)))

    def _render(self, surface: pygame.Surface) -> None:
        surface.fill((0, 0, 0))
        self._draw_boss(surface)
        self._draw_stats(surface)

        if self.state == DODGE:
            self._draw_dodge(surface)
        elif self.frame != self._text_box():
            draw_box(surface, self.frame)       # okno se vraci do siroka, text az pak
        elif self.state == FIGHT_BAR:
            self._draw_fight_bar(surface)
        elif self.state in (ACT_MENU, ITEM_MENU, MERCY_MENU):
            self._draw_submenu(surface)
        elif self.dialog is not None:
            self._draw_dialog(surface)
        elif self.state == MENU:
            box = self._text_box()
            draw_box(surface, box)
            hint = self.font.render("* Co uděláš?", color("parchment"))
            surface.blit(hint, (box.x + 24, box.y + 24))

        self._draw_buttons(surface)

    def _text_box(self) -> pygame.Rect:
        """Bojove okno: pod bossem, nad stavovym radkem a tlacitky."""
        return pygame.Rect(dialogue.BOX_MARGIN, BOX_TOP, VIEW.width - dialogue.BOX_MARGIN * 2, BOX_H)

    def _draw_dialog(self, surface: pygame.Surface) -> None:
        """Dialog se kresli do stejneho okna jako zbytek souboje.

        Dialogue.draw si okno kresli pres dialogue.draw_box, tak ho na chvili
        podmenime za Undertale okno.
        """
        original = dialogue.draw_box
        dialogue.draw_box = draw_box
        try:
            self.dialog.draw(surface, self._text_box())
        finally:
            dialogue.draw_box = original

    def _draw_boss(self, surface: pygame.Surface) -> None:
        if not self.frames:
            return
        frame = self.frames[(self.time // 14) % len(self.frames)]
        if self.state == WIN and self.poses.get("death"):
            frame = self.poses["death"][0]
        elif self.hurt_flash > 0 and self.poses.get("hurt"):
            frame = self.poses["hurt"][0]
        elif self.state in (ENEMY_TALK, DODGE) and self.poses.get("attack"):
            attack = self.poses["attack"]
            frame = attack[(self.time // 18) % len(attack)]
        scale = 190 / frame.get_height()
        image = pygame.transform.scale(
            frame, (max(1, int(frame.get_width() * scale)), 190)
        )
        if self.hurt_flash > 0 and (self.hurt_flash // 3) % 2 == 0:
            white = image.copy()
            white.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGB_ADD)
            image = white
        bob = int(math.sin(self.time * 0.05) * 5)
        x = VIEW.center_x - image.get_width() // 2
        y = 70 + bob
        if self.hurt_flash > 0:
            x += int(math.sin(self.hurt_flash * 1.7) * 8)      # nepritel se otrese
        # mekka zare pod bossem
        glow = pygame.Surface((image.get_width() + 80, 40), pygame.SRCALPHA)
        pygame.draw.ellipse(glow, (*color("cave_light"), 90), glow.get_rect())
        if self.state != WIN:
            surface.blit(glow, (x - 40, y + image.get_height() - 14))
        if self.state == WIN:
            if self.dust is None:
                self.dust = battle_fx.Disintegrate(image, (x, y), seed=self.time)
            self.dust.draw(surface)
        else:
            if self.state == SPARED:
                image = image.copy()
                image.set_alpha(max(110, 255 - self.spare_time * 5))
            surface.blit(image, (x, y))
        if self.slash > 0:
            battle_fx.draw_slash(
                surface, (VIEW.center_x, y + image.get_height() // 2),
                1.0 - self.slash / SLASH_FRAMES,
            )

        # jmeno a pruh zivota bosse; kdo se da usetrit, ma jmeno zlute
        # jako v Undertale (napoveda v MILOSTI na to odkazuje)
        name_tint = color("coin") if self.spareable else color("parchment")
        label = self.small.render(self.boss_name.upper(), name_tint)
        surface.blit(label, (VIEW.center_x - label.get_width() // 2, 40))
        bar = pygame.Rect(VIEW.center_x - 110, 290, 220, 12)
        pygame.draw.rect(surface, color("hp_empty"), bar)
        pygame.draw.rect(
            surface, color("grass"),
            (bar.x, bar.y, int(bar.width * self.hp_shown / self.boss_max), bar.height),
        )
        pygame.draw.rect(surface, color("parchment"), bar, 1)
        for popup in self.popups:
            popup.draw(surface, self.big)

    def _draw_stats(self, surface: pygame.Surface) -> None:
        inv = self.inventory
        y = STATS_Y
        x = dialogue.BOX_MARGIN + 6
        name = self.small.render(f"ARCHANDĚL   LV {inv.level}", color("parchment"))
        surface.blit(name, (x, y))
        x += name.get_width() + 30
        hp_label = self.small.render("HP", color("parchment"))
        surface.blit(hp_label, (x, y))
        x += hp_label.get_width() + 8
        bar = pygame.Rect(x, y + 2, 120, 16)
        pygame.draw.rect(surface, color("spike"), bar)
        pygame.draw.rect(
            surface, color("coin"), (bar.x, bar.y, int(bar.width * inv.hp / inv.max_hp), bar.height)
        )
        x += bar.width + 8
        nums = self.small.render(f"{inv.hp} / {inv.max_hp}", color("parchment"))
        surface.blit(nums, (x, y))
        if self.message and self.state == DODGE:
            note = self.small.render(self.message, color("spike"))
            surface.blit(note, (VIEW.width - dialogue.BOX_MARGIN - note.get_width() - 6, y))

    def _button_layout(self):
        """Pismo a obdelniky tlacitek podle skutecne sirky napisu.

        Tlacitka jsou stejne siroka, siroka jako nejdelsi napis + ikonka. Kdyby
        se vsechna nevesla na obrazovku, pouzije se mensi pismo.
        """
        if self._button_cache is not None and self._button_cache[0] == VIEW.width:
            return self._button_cache[1], self._button_cache[2]
        total = len(BUTTONS)
        for font in (self.font, self.small):
            widest = max(font.size(name)[0] for name in BUTTONS)
            width = BUTTON_PAD * 2 + BUTTON_ICON + BUTTON_ICON_GAP + widest
            row = total * width + (total - 1) * BUTTON_SPACE
            if row <= VIEW.width - 48:
                break
        height = max(40, font.size("Ag")[1] + 16)
        start = VIEW.center_x - row // 2
        rects = [
            pygame.Rect(start + i * (width + BUTTON_SPACE), BUTTONS_Y, width, height)
            for i in range(total)
        ]
        self._button_cache = (VIEW.width, font, rects)
        return font, rects

    def _button_left(self, index: int) -> int:
        """X, kde zacina ikonka + napis uvnitr tlacitka (obsah je vycentrovany)."""
        font, rects = self._button_layout()
        group = BUTTON_ICON + BUTTON_ICON_GAP + font.size(BUTTONS[index])[0]
        return rects[index].centerx - group // 2

    def button_heart_pos(self, index: int = 0) -> tuple[int, int]:
        """Kam v ramecku souboje dopadne srdce po prechodu (stred ikonky na tlacitku BOJ)."""
        _font, rects = self._button_layout()
        return (self._button_left(index) + BUTTON_ICON // 2, rects[index].centery)

    def _button_heart(self) -> pygame.Surface | None:
        """Srdicko pro vybrane tlacitko: orezane o pruhledny okraj, vejde se do mista pro ikonku."""
        if getattr(self, "_button_heart_image", False) is False:
            try:
                sprite = art.trimmed(art.SOUL_SPRITE)
            except Exception:
                sprite = None
            sprite = sprite or art.load(art.SOUL_SPRITE)
            image = None
            if sprite is not None:
                scale = (BUTTON_ICON - 4) / max(sprite.get_size())
                size = (max(1, round(sprite.get_width() * scale)), max(1, round(sprite.get_height() * scale)))
                image = pygame.transform.scale(sprite, size)
            self._button_heart_image = image
        return self._button_heart_image

    def _draw_buttons(self, surface: pygame.Surface) -> None:
        """Tlacitka jako v Undertale: cerne, oranzovy ramecek, ikonka a napis.
        Vybrane je zlute a misto ikonky v nem sedi srdicko. Obsah se ořezává
        na vnitrek ramecku, takze z tlacitka nikdy nic necouha."""
        font, rects = self._button_layout()
        heart = self._button_heart()
        previous_clip = surface.get_clip()
        for i, (name, rect) in enumerate(zip(BUTTONS, rects)):
            # srdicko sedi na vybranem tlacitku uz od zacatku souboje
            active = self.state in (INTRO, MENU) and i == self.selected
            tint = battle_fx.YELLOW if active else battle_fx.ORANGE
            pygame.draw.rect(surface, (0, 0, 0), rect)
            pygame.draw.rect(surface, tint, rect, 3)

            icon = heart if (active and heart is not None) else battle_fx.button_icon(i, tint)
            label = font.render(name, tint)
            left = self._button_left(i)
            surface.set_clip(rect.inflate(-6, -6))
            surface.blit(icon, (left + (BUTTON_ICON - icon.get_width()) // 2,
                                rect.centery - icon.get_height() // 2))
            surface.blit(label, (left + BUTTON_ICON + BUTTON_ICON_GAP,
                                 rect.centery - label.get_height() // 2))
            surface.set_clip(previous_clip)

    def _draw_submenu(self, surface: pygame.Surface) -> None:
        box = self._text_box()
        draw_box(surface, box)
        options = self._options()
        for i, text in enumerate(options[:5]):
            active = i == self.sub_index
            tint = color("coin") if active else color("parchment")
            if self.state == MERCY_MENU and text == "Ušetřit" and self.spareable:
                tint = color("gold")
            label = self.font.render(("* " if active else "  ") + text, tint)
            surface.blit(label, (box.x + 24, box.y + 18 + i * 26))
        if self.state == ITEM_MENU and self.inventory.bag:
            item = stats.ITEMS[self.inventory.bag[self.sub_index]]
            tip = self.small.render(item.flavor[:56], color("gold"))
            surface.blit(tip, (box.x + 24, box.bottom - 30))
        if self.state == MERCY_MENU:
            ready = self.spareable
            tip = self.small.render(
                "Žluté jméno: dá se ušetřit." if ready else "Ještě ho nic nepřesvědčilo.",
                color("coin") if ready else color("text_dim"),
            )
            surface.blit(tip, (box.x + 24, box.bottom - 30))

    def _draw_fight_bar(self, surface: pygame.Surface) -> None:
        box = self._text_box()
        draw_box(surface, box)
        bar = pygame.Rect(box.x + 30, box.centery - 18, box.width - 60, 36)
        pygame.draw.rect(surface, color("cave_mid"), bar)
        # zeleny stred = presny zasah
        mid = pygame.Rect(0, bar.y, HIT_ZONE, bar.height)
        mid.centerx = bar.centerx
        pygame.draw.rect(surface, color("grass"), mid)
        pygame.draw.rect(surface, color("parchment"), bar, 2)
        cursor_x = bar.x + int(bar.width * self.bar_pos)
        pygame.draw.rect(surface, color("parchment"), (cursor_x - 3, bar.y - 6, 6, bar.height + 12))
        hint = self.small.render(
            f"{keybinds.describe('confirm')} = seknout, trefit se do zeleného",
            color("text_dim"),
        )
        surface.blit(hint, (box.x + 24, box.bottom - 30))

    def _draw_dodge(self, surface: pygame.Surface) -> None:
        draw_box(surface, self.frame)

        for b in self.bullets:
            if self.bullet_sprite is not None:
                size = b.radius * 3
                sprite = pygame.transform.scale(self.bullet_sprite, (size, size))
                surface.blit(sprite, (int(b.x) - size // 2, int(b.y) - size // 2))
            else:
                pygame.draw.circle(surface, color("parchment"), (int(b.x), int(b.y)), b.radius)

        if self.soul_hurt == 0 or (self.soul_hurt // 4) % 2 == 0:
            heart = art.load(art.SOUL_SPRITE)
            if heart is not None:
                icon = pygame.transform.scale(heart, (18, 18))
                surface.blit(icon, (self.soul.centerx - 9, self.soul.centery - 9))
            else:
                pygame.draw.circle(surface, color("spike"), self.soul.center, 7)

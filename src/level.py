"""Nacitani a beh levelu: dlazdice, sberatelne veci, puzzle prvky, kamera.

Level je textovy soubor v levels/. Legenda znaku:

    #  pevny blok            .  prazdno (i mezera)
    P  spawn hrace           D  dvere do dalsiho levelu
    K  klic                  T  truhla (6 coinu)
    Z  zlata truhla (15)     X  rozbitna zed
    ^  bodce                 =  pohybliva plosina
    b c  tlacitko v zemi     l k  paka (E)           - skupina 0 / 1
    m n  pridrzovaci tlacitko (drzi jen dokud na nem neco lezi) - skupina 2 / 3
    g h i j  mriz            e f x y  vytah          - skupiny 0 / 1 / 2 / 3
    - ~ + *  most z prken    E    kam vytah dojede
    s  odrazovy mustek       v  houpaci liana
    o  drolici se dlazdice   _  pruchozi plosina (da se na ni vyskocit zespodu)
    q  bedna (da se tlacit, drzi tlacitka, da se na ni vylezt)
    w  vzdusny proud (sloupec znaku w, gejzir je dole)
    @ &  portal - dva stejne znaky v levelu jsou propojene
    L  lucerna (sviti)       U  dekorace do pozadi (podle tematu levelu)
    N  NPC (mluvi)           M  obchodnik (otevre obchod)
    B  spawn bosse (jen boss levely)
    C  mince ve stope (jako Tingy v Raymanovi - vedou po oblouku skoku)
    t  klec s tvoreckem (utok ji rozsekne, viz src/rescue.py)
    d  kamenna deska s textem (E ji precte, texty v src/lore.py)
    S  ukladaci hvezda: kontrolni bod pri dotyku, E = ulozit a doplnit zivoty
    <  oblouk na cviciste    >  oblouk z cviciste zpatky do hry
    1 2 3  boss daneho aktu na podstavci (jen cviciste, viz src/training.py)

Market level je bezny level bez klice: dvere jsou otevrene rovnou.

Rozbitne zdi a truhly se otviraji utokem (X). Spinace a mechanismy se
paruji pres skupinu (viz src/puzzle.py): tlacitko `b` nebo paka `l` sepne
mrize `g`, vytahy `e` a mosty `-`; `c`/`k` sepnou `h`, `f` a `~`. Vytah
jede do radku se znackou `E` ve svem sloupci (nebo 4 dlazdice nahoru).
Pridrzovaci tlacitko `m`/`n` svou skupinu zase pusti, jakmile z nej hrac
nebo bedna sleze - mriz sjede, vytah se vrati, most se zasune.
Liana `v` visi z dane dlazdice dolu a da se na ni zhoupnout.

Vzhled levelu (skala, kulisa, tma, zvirena) urcuje jeho tema v src/art.py.

Prvni radek souboru muze byt komentar zacinajici na ";" - bere se jako nazev levelu.
"""

import math
import os
import random

import pygame

from src import violet, bell_pass
from src import (
    act_one_scenery, art, assets, birch_grove, scenery, critters, dialogue, flavor, lighting, lore, npc, puzzle, rescue, savepoint,
    stats, terrain, training,
)
from src.settings import (
    TILE_SIZE,
    color,
)
from src import player as player_module
from src import view as view_module
from src.view import VIEW

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEVEL_DIR = os.path.join(ROOT, "levels")


def _lerp(a: tuple, b: tuple, t: float) -> tuple:
    return (
        int(a[0] + (b[0] - a[0]) * t),
        int(a[1] + (b[1] - a[1]) * t),
        int(a[2] + (b[2] - a[2]) * t),
    )


def _scaled_cached(name: str, source: pygame.Surface, size: tuple[int, int]) -> pygame.Surface:
    """Zmenseny obrazek, ktery se kresli kazdy snimek - at se nepocita znovu."""
    key = f"level:{name}:{size}"
    found = art.cached(key)
    if found is None:
        found = pygame.transform.scale(source, size)
        art.store(key, found)
    return found


def _fade_bottom(image: pygame.Surface, share: float) -> None:
    """Spodni `share` obrazku plynule zmizi - vec vyrusta z mlhy."""
    width, height = image.get_size()
    start = int(height * (1 - share))
    span = max(1, height - start)
    ramp = pygame.Surface((1, height), pygame.SRCALPHA)
    for y in range(height):
        keep = 1.0 if y < start else max(0.0, 1 - (y - start) / span)
        ramp.set_at((0, y), (255, 255, 255, int(255 * keep * keep)))
    image.blit(pygame.transform.scale(ramp, (width, height)), (0, 0),
               special_flags=pygame.BLEND_RGBA_MULT)


def _tinted(base: tuple, tint: tuple | None) -> tuple:
    """Barva pronasobena nadechem aktu - stejne, jako se tonuje kulisa."""
    if not tint:
        return base
    return tuple(value * shade // 255 for value, shade in zip(base, tint))


class Camera:
    """Plynule sleduje hrace a nevyjede z mapy."""

    def __init__(self, world_width: int, world_height: int):
        self.world_width = world_width
        self.world_height = world_height
        self.x = 0.0
        self.y = 0.0

    def update(self, target: pygame.Rect, *, snap: bool = False) -> None:
        # pri zoomu je videt jen vyrez sveta o velikosti VIEW.world_size
        view_w, view_h = VIEW.world_size
        goal_x = target.centerx - view_w / 2
        goal_y = target.centery - view_h / 2 + 24      # kousek vic pod nohy
        # lerp pro mekky pohyb
        follow = 1.0 if snap else 0.12
        self.x += (goal_x - self.x) * follow
        self.y += (goal_y - self.y) * follow
        self.x = max(0.0, min(self.x, max(0, self.world_width - view_w)))
        self.y = max(0.0, min(self.y, max(0, self.world_height - view_h)))

    def apply(self, rect: pygame.Rect) -> pygame.Rect:
        return pygame.Rect(rect.x - int(self.x), rect.y - int(self.y), rect.width, rect.height)


class CoinPop:
    """Coin vyletujici z otevrene truhly. Jen efekt, sbirat se nemusi."""

    def __init__(self, x: int, y: int, dx: float, dy: float):
        self.x = float(x)
        self.y = float(y)
        self.dx = dx
        self.dy = dy
        self.spin = random.uniform(0.15, 0.3)
        self.phase = random.uniform(0, math.tau)
        self.life = 70

    @property
    def alive(self) -> bool:
        return self.life > 0

    def update(self) -> None:
        self.life -= 1
        self.x += self.dx
        self.y += self.dy
        self.dy += 0.24
        self.dx *= 0.97
        self.phase += self.spin

    def draw(self, surface: pygame.Surface, camera: Camera) -> None:
        # ke konci zivota coin zmizi blikanim
        if self.life < 16 and (self.life // 2) % 2 == 0:
            return
        rect = camera.apply(pygame.Rect(int(self.x), int(self.y), 16, 16))
        art.draw_coin(surface, rect.centerx, rect.centery, 8, self.phase)


class Key:
    def __init__(self, x: int, y: int):
        self.rect = pygame.Rect(x + 8, y + 6, 16, 20)
        self.collected = False
        self.home_y = self.rect.y
        self.bob = 0.0

    def update(self) -> None:
        self.bob += 0.08
        self.rect.y = self.home_y + int(4 * math.sin(self.bob))

    def draw(self, surface: pygame.Surface, camera: Camera) -> None:
        if self.collected:
            return
        rect = camera.apply(self.rect)
        sprite = art.fitted(art.KEY_ICON, (rect.width + 6, rect.height + 4))
        if sprite is not None:
            surface.blit(sprite, (rect.centerx - sprite.get_width() // 2, rect.y - 2))
            return
        texture = assets.load_texture("key", rect.size)
        if texture is not None:
            surface.blit(texture, rect)
            return
        pygame.draw.circle(surface, color("key"), (rect.centerx, rect.y + 6), 6, 2)
        pygame.draw.rect(surface, color("key"), (rect.centerx - 1, rect.y + 10, 3, 10))
        pygame.draw.rect(surface, color("key"), (rect.centerx + 2, rect.bottom - 6, 4, 3))


class TrailCoin:
    """Mince ve stope, jako Tingy v Raymanovi.

    Nelezi jen tak - vedou: obloukem pres propast ukazuji, kam skocit,
    sloupcem nad gejzirem, ze vynese nahoru, a carou k prasklne zdi, ze za ni
    neco je. Kazda je za jeden coin; truhly zustavaji velkou odmenou.
    """

    VALUE = 1
    RADIUS = 7

    def __init__(self, x: int, y: int):
        self.rect = pygame.Rect(x + 8, y + 8, 16, 16)
        self.collected = False
        self.phase = (x * 0.037 + y * 0.051) % math.tau
        self.sparkle = 0            # kratky zablesk po sebrani

    def update(self, player) -> bool:
        """True ve snimku, kdy ji hrac sebral."""
        if self.collected:
            if self.sparkle:
                self.sparkle -= 1
            return False
        self.phase += 0.12
        if self.rect.colliderect(player.rect):
            self.collected = True
            self.sparkle = 12
            assets.play("coin", 0.3)
            return True
        return False

    def draw(self, surface: pygame.Surface, camera: Camera, clock: int) -> None:
        rect = camera.apply(self.rect)
        if self.collected:
            if self.sparkle:
                # rozlety jiskry, kde mince byla
                spread = 12 - self.sparkle
                for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
                    pygame.draw.rect(surface, color("gold"),
                                     (rect.centerx + dx * spread, rect.centery + dy * spread, 2, 2))
            return
        bob = int(math.sin(clock * 0.08 + self.phase * 0.3) * 2)
        art.draw_coin(surface, rect.centerx, rect.centery + bob, self.RADIUS, self.phase)


DOOR_FOOT = 2        # o kolik je kolizni obdelnik dveri nad prahem


class Door:
    def __init__(self, x: int, y: int, region="grove", castle=False):
        self.castle = castle
        self.rect = pygame.Rect(x + 2, y - TILE_SIZE + 2, TILE_SIZE - 4, TILE_SIZE * 2 - 4)
        self.region = region

    def draw(self, surface: pygame.Surface, camera: Camera, unlocked: bool) -> None:
        rect = camera.apply(self.rect)
        state = "open" if unlocked else "locked"
        image = scenery.tile_image(self.region, ("door/castle_" if self.castle else "door/") + state)
        art.plant(surface, image, rect.centerx, rect.bottom + DOOR_FOOT)


class Spike:
    def __init__(self, x: int, y: int):
        self.rect = pygame.Rect(x + 2, y + TILE_SIZE // 2, TILE_SIZE - 4, TILE_SIZE // 2)

    def draw(self, surface: pygame.Surface, camera: Camera) -> None:
        rect = camera.apply(self.rect)
        fence = art.grounded(art.SPIKE_FENCE)
        if fence is not None:
            image = _scaled_cached("spikes", fence, (TILE_SIZE, 22))
            surface.blit(image, (rect.x - 2, rect.bottom + 2 - image.get_height()))
            return
        texture = assets.load_texture("spike", rect.size)
        if texture is not None:
            surface.blit(texture, rect)
            return
        # trny z drevnateho korene, ne kovove hroty
        for i in range(3):
            left = rect.x + i * (rect.width // 3)
            width = rect.width // 3
            points = [
                (left, rect.bottom),
                (left + width // 2, rect.top),
                (left + width, rect.bottom),
            ]
            pygame.draw.polygon(surface, color("root_dark"), points)
            inner = [
                (left + 2, rect.bottom),
                (left + width // 2, rect.top + 3),
                (left + width - 2, rect.bottom),
            ]
            pygame.draw.polygon(surface, color("root"), inner)
            # ostra spicka, at je nebezpeci videt
            pygame.draw.rect(surface, color("spike"), (left + width // 2 - 1, rect.top, 2, 4))


class Debris:
    """Odletujici kus zdi. Jen efekt, s nicim nekoliduje."""

    def __init__(self, x: int, y: int, dx: float, dy: float, size: int):
        self.x = float(x)
        self.y = float(y)
        self.dx = dx
        self.dy = dy
        self.size = size
        self.life = 46

    @property
    def alive(self) -> bool:
        return self.life > 0

    def update(self) -> None:
        self.life -= 1
        self.x += self.dx
        self.y += self.dy
        self.dy += 0.42
        self.dx *= 0.98

    def draw(self, surface: pygame.Surface, camera: Camera) -> None:
        rect = camera.apply(pygame.Rect(int(self.x), int(self.y), self.size, self.size))
        tint = color("stone") if self.life > 16 else color("stone_dark")
        pygame.draw.rect(surface, tint, rect)


class BreakableWall:
    """Prasklina ve zdi - da se rozbit utokem a odhali schovanou cestu."""

    HP = 2

    def __init__(self, x: int, y: int, region="grove"):
        self.rect = pygame.Rect(x, y, TILE_SIZE, TILE_SIZE)
        self.region = region
        self.hp = self.HP
        self.broken = False
        self.shake = 0

    def hit(self, damage: int) -> list[Debris]:
        """Vrati odletujici kusy. Prazdny seznam, kdyz zed jen zadrncala."""
        if self.broken:
            return []
        self.hp -= damage
        self.shake = 8
        if self.hp > 0:
            assets.play("wall_hit", 0.35)
            return []

        self.broken = True
        assets.play("wall_break", 0.45)
        pieces = []
        rng = random.Random(self.rect.x * 13 + self.rect.y)
        for _ in range(9):
            pieces.append(
                Debris(
                    rng.randrange(self.rect.x, self.rect.right - 6),
                    rng.randrange(self.rect.y, self.rect.bottom - 6),
                    rng.uniform(-2.4, 2.4),
                    rng.uniform(-4.0, -1.0),
                    rng.choice((3, 4, 6)),
                )
            )
        return pieces

    def update(self) -> None:
        if self.shake > 0:
            self.shake -= 1

    def draw(self, surface: pygame.Surface, camera: Camera) -> None:
        if self.broken:
            return
        rect = camera.apply(self.rect)
        if self.shake > 0:
            rect.x += (-2, 2)[self.shake % 2]

        state = "damaged" if self.hp < self.HP else "intact"
        surface.blit(scenery.tile_image(self.region, "wall/" + state), rect)


class Chest:
    """Truhla - jediny zdroj coinu ve hre. Otevre se utokem.

    Zlata varianta ('Z' v mape) byva zazdena a nese vyrazne vic.
    """

    def __init__(self, x: int, y: int, reward: int = 6, golden: bool = False):
        self.rect = pygame.Rect(x + 3, y + TILE_SIZE - 22, TILE_SIZE - 6, 22)
        self.reward = reward
        self.golden = golden
        self.opened = False
        self.open_anim = 0

    def open(self) -> int:
        """Vrati pocet coinu. Podruhe uz nic nedava."""
        if self.opened:
            return 0
        self.opened = True
        self.open_anim = 1
        assets.play("chest", 0.5)
        return self.reward

    def loot(self, seed: int) -> str | None:
        """Predmet z truhly (klic do stats.ITEMS). Zlata dava vybaveni."""
        rng = random.Random(seed)
        table = stats.GOLDEN_LOOT if self.golden else stats.CHEST_LOOT
        return rng.choice(table)

    def burst(self) -> list[CoinPop]:
        """Coiny, ktere z truhly vystrelí pri otevreni."""
        rng = random.Random(self.rect.x * 7 + self.rect.y)
        return [
            CoinPop(
                self.rect.centerx - 6,
                self.rect.y - 4,
                rng.uniform(-2.2, 2.2),
                rng.uniform(-5.2, -2.6),
            )
            for _ in range(min(10, max(4, self.reward // 2)))
        ]

    def update(self) -> None:
        if 0 < self.open_anim < 12:
            self.open_anim += 1

    def draw(self, surface: pygame.Surface, camera: Camera) -> None:
        rect = camera.apply(self.rect)
        name = "field_chest_open" if self.opened else "field_chest"
        image = scenery.image(name + ("_gold" if self.golden else ""))
        art.plant(surface, image, rect.centerx, rect.bottom, sink=1)


class LoreSlab:
    """Kamenna deska s textem ('d' v mape). Cte se akci interact.

    Text sama nenese - vybira se podle klice z src/lore.py, aby byly vsechny
    texty na jednom miste a daly se upravovat bez sahani do kodu. Deska bez
    textu se ve hre vubec neukaze (viz `Level._load`).
    """

    WIDTH = 24
    HEIGHT = 30
    RANGE = 34          # jak blizko musi hrac stat, aby se dala precist

    def __init__(self, x: int, y: int, key: str):
        self.key = key
        self.rect = pygame.Rect(
            x + (TILE_SIZE - self.WIDTH) // 2, y + TILE_SIZE - self.HEIGHT,
            self.WIDTH, self.HEIGHT,
        )
        self.tile = (x // TILE_SIZE, y // TILE_SIZE)
        self.read = False

    @property
    def tablet(self):
        return lore.get(self.key)

    def near(self, player) -> bool:
        feet_x, feet_y = player.rect.midbottom
        return (abs(self.rect.centerx - feet_x) < self.RANGE
                and abs(self.rect.bottom - feet_y) < TILE_SIZE)

    def draw(self, surface: pygame.Surface, camera: "Camera", clock: int, player=None) -> None:
        rect = camera.apply(self.rect)
        art.draw_shadow(surface, rect.centerx, rect.bottom, rect.width + 4)

        image = scenery.image("field_tablet_read" if self.read else "field_tablet")
        surface.blit(image, image.get_rect(midbottom=rect.midbottom))
        if player is not None and self.near(player):
            dialogue.draw_prompt(surface, rect.centerx, rect.y - 6)

    def add_light(self, scene, camera: "Camera") -> None:
        if self.read:
            return
        rect = camera.apply(self.rect)
        scene.add(lighting.Light(rect.centerx, rect.centery, 60, color("rune"),
                                 flicker=0.12, strength=0.45))


class MovingPlatform:
    """Vodorovna plosina, ktera se kyva mezi dvema body."""

    def __init__(self, x: int, y: int, span: int = 4):
        self.rect = pygame.Rect(x, y + TILE_SIZE // 2, TILE_SIZE, TILE_SIZE // 2)
        self.origin_x = x
        self.span = span * TILE_SIZE
        self.dx = 1.2
        self.dy = 0.0

    def update(self) -> None:
        self.rect.x += round(self.dx)
        if self.rect.x > self.origin_x + self.span or self.rect.x < self.origin_x:
            self.dx = -self.dx
            self.rect.x = max(self.origin_x, min(self.rect.x, self.origin_x + self.span))

    def draw(self, surface: pygame.Surface, camera: Camera) -> None:
        rect = camera.apply(self.rect)
        texture = assets.load_texture("platform", rect.size)
        if texture is not None:
            surface.blit(texture, rect)
            return
        # zarostle prkno - drevo zespodu, mech navrchu
        pygame.draw.rect(surface, color("root_dark"), rect)
        pygame.draw.rect(surface, color("root"), rect.inflate(-2, -2))
        pygame.draw.rect(surface, color("grass_dark"), (rect.x, rect.y, rect.width, 5))
        pygame.draw.rect(surface, color("grass"), (rect.x, rect.y, rect.width, 3))
        for bx in range(rect.x + 3, rect.right - 3, 9):
            pygame.draw.rect(surface, color("grass_light"), (bx, rect.y - 3, 2, 3))


class Level:
    def __init__(self, path: str, index: int):
        self.index = index
        self.name = f"Level {index}"
        self.rows: list[str] = []
        self.solid_rects: list[pygame.Rect] = []
        # dlazdice pro vykresleni: (rect, ma_travnaty_vrsek, visi_zespodu)
        self.tiles: list[tuple[pygame.Rect, bool, bool]] = []
        self.pops: list[CoinPop] = []
        self.keys: list[Key] = []
        self.spikes: list[Spike] = []
        self.walls: list[BreakableWall] = []
        self.chests: list[Chest] = []
        self.last_opened_chest = None
        self.debris: list[Debris] = []
        self.platforms: list[MovingPlatform] = []
        self.props: list[puzzle.Prop] = []
        self.plates: list[puzzle.PressurePlate] = []
        self.gates: list[puzzle.Gate] = []
        self.levers: list[puzzle.Lever] = []
        self.bells: list[bell_pass.Bell] = []
        self.last_bell: int | None = None
        self.lifts: list[puzzle.Lift] = []
        self.bridges: list[puzzle.Bridge] = []
        self.crumbles: list[puzzle.Crumble] = []
        self.oneways: list[puzzle.OneWay] = []
        self.isles: list[puzzle.Isle] = []
        self.trail: list[TrailCoin] = []
        self.stars: list[savepoint.SaveStar] = []
        self.triggered: set[int] = set()
        self.inspected: dict[tuple, int] = {}     # kolikrat si hrac kterou vec prohledl
        self.springs: list[puzzle.Spring] = []
        self.vines: list[puzzle.SwingVine] = []
        self.crates: list[puzzle.Crate] = []
        self.updrafts: list[puzzle.Updraft] = []
        self.portals: list[puzzle.Portal] = []
        self.npcs: list[npc.NPC] = []
        self.critters: list[critters.Critter] = []
        self.sitters: list[critters.Sitter] = []
        self.slabs: list[LoreSlab] = []         # kamenne desky s textem
        self.cages: list[rescue.Cage] = []      # tvorecci k osvobozeni
        self.freed: list[rescue.Freed] = []     # a zachraneni, co stoji na trhu
        self.passage: training.Passage | None = None
        self.statues: list[training.BossStatue] = []
        self.is_training = index == training.TRAINING_INDEX
        self.trio_spot = None
        self.castle_unlocked = False
        self.act = 3 if index in violet.MAPS else (index - 1) // 7 + 1
        self.theme = art.theme(index)
        self.clock = 0
        self.scene = lighting.LightScene(
            darkness=round(self.theme["darkness"] * 0.77), ambient=self.theme["ambient"]
        )
        self.door: Door | None = None
        self.boss_spawn: tuple[int, int] | None = None
        self.player_spawn = (TILE_SIZE * 2, TILE_SIZE * 2)
        self.has_key = False

        self._load(path)

    # --- Nacitani ---
    def _load(self, path: str) -> None:
        with open(path, encoding="utf-8") as handle:
            lines = handle.read().splitlines()

        if lines and lines[0].startswith(";"):
            self.name = lines[0][1:].strip() or self.name
            lines = lines[1:]

        self.rows = [line for line in lines if line.strip() != ""] or ["#" * 20]
        width = max(len(row) for row in self.rows)
        self.rows = [row.ljust(width, ".") for row in self.rows]

        self.pixel_width = width * TILE_SIZE
        self.pixel_height = len(self.rows) * TILE_SIZE

        # Desky se sbiraji zvlast a cislují se az nakonec zleva doprava -
        # klic do src/lore.py je "L<level>-<poradi>", a to musi vyjit stejne
        # pokazde, ne podle toho, ktery radek mapy se cetl driv.
        slab_spots: list[tuple[int, int]] = []

        for row_index, row in enumerate(self.rows):
            for col_index, char in enumerate(row):
                x = col_index * TILE_SIZE
                y = row_index * TILE_SIZE
                if char == "#":
                    rect = pygame.Rect(x, y, TILE_SIZE, TILE_SIZE)
                    self.solid_rects.append(rect)
                    # trava roste jen tam, kde je nad dlazdici volno,
                    # liany visi tam, kde je pod dlazdici volno
                    # nad hornim okrajem mapy je skala (kamera tam nikdy
                    # nevidi), takze tam zadna trava nerosti
                    above = self.rows[row_index - 1][col_index] if row_index > 0 else "#"
                    below = (
                        self.rows[row_index + 1][col_index]
                        if row_index + 1 < len(self.rows)
                        else "#"
                    )
                    self.tiles.append((rect, above not in "#X", below not in "#X"))
                elif char == "P":
                    # postava stoji nohama na dolni hrane sve dlazdice
                    self.player_spawn = (
                        x + (TILE_SIZE - player_module.PLAYER_WIDTH) // 2,
                        y + TILE_SIZE - player_module.PLAYER_HEIGHT,
                    )
                elif char == "!" and self.index == violet.GATEHOUSE:
                    self.trio_spot = (x + TILE_SIZE // 2, y + TILE_SIZE)
                elif char in "456" and self.index == violet.BELL_PASS:
                    self.bells.append(bell_pass.Bell(x, y, int(char) - 4))
                elif char == "K":
                    self.keys.append(Key(x, y))
                elif char == "C":
                    self.trail.append(TrailCoin(x, y))
                elif char == "S":
                    self.stars.append(savepoint.SaveStar(x, y, "biomes/violet/checkpoint" if self.index in violet.MAPS else "checkpoint"))
                elif char == "D":
                    self.door = Door(x, y, scenery.biome(self.index), castle=self.index in (violet.GATEHOUSE, violet.BELL_PASS))
                elif char == "^":
                    self.spikes.append(Spike(x, y))
                elif char == "X":
                    # rozbitna zed je solidni, dokud ji hrac nerozbije
                    wall = BreakableWall(x, y, scenery.biome(self.index))
                    self.walls.append(wall)
                    self.solid_rects.append(wall.rect)
                elif char == "d":
                    slab_spots.append((x, y))
                elif char == "t":
                    self.cages.append(rescue.Cage(x, y, self.index))
                elif char == "T":
                    self.chests.append(Chest(x, y, reward=6))
                elif char == "Z":
                    self.chests.append(Chest(x, y, reward=15, golden=True))
                elif char == "=":
                    self.platforms.append(MovingPlatform(x, y))
                elif char in puzzle.TRIGGER_GROUPS:
                    self.plates.append(puzzle.PressurePlate(x, y, puzzle.TRIGGER_GROUPS[char]))
                elif char in puzzle.HOLD_GROUPS:
                    self.plates.append(
                        puzzle.PressurePlate(x, y, puzzle.HOLD_GROUPS[char], hold=True)
                    )
                elif char == "q":
                    crate = puzzle.Crate(x, y)
                    self.crates.append(crate)
                    self.solid_rects.append(crate.rect)
                elif char in puzzle.PORTAL_PAIRS:
                    self.portals.append(puzzle.Portal(x, y, puzzle.PORTAL_PAIRS[char]))
                elif char == "w":
                    # sloupec proudu: navazuje se na nejvyssi 'w', zbytek je jeho vyska
                    above = self.rows[row_index - 1][col_index] if row_index > 0 else "."
                    if above != "w":
                        height = 1
                        probe = row_index + 1
                        while probe < len(self.rows) and self.rows[probe][col_index] == "w":
                            height += 1
                            probe += 1
                        self.updrafts.append(puzzle.Updraft(x, y, height))
                elif char in puzzle.GATE_GROUPS:
                    gate = puzzle.Gate(x, y, puzzle.GATE_GROUPS[char])
                    self.gates.append(gate)
                    self.solid_rects.append(gate.rect)
                elif char in puzzle.LEVER_GROUPS:
                    self.levers.append(puzzle.Lever(x, y, puzzle.LEVER_GROUPS[char]))
                elif char in puzzle.LIFT_GROUPS:
                    left = row[col_index - 1] if col_index > 0 else "."
                    if left != char:
                        width = 1
                        while col_index + width < len(row) and row[col_index + width] == char:
                            width += 1
                        lift = puzzle.Lift(
                            x, y, width, self._lift_target(col_index, row_index),
                            puzzle.LIFT_GROUPS[char], self._ceiling(col_index, row_index),
                        )
                        self.lifts.append(lift)
                        self.platforms.append(lift)
                elif char in puzzle.BRIDGE_GROUPS:
                    left = row[col_index - 1] if col_index > 0 else "."
                    if left != char:
                        width = 1
                        while col_index + width < len(row) and row[col_index + width] == char:
                            width += 1
                        self.bridges.append(
                            puzzle.Bridge(x, y, width, puzzle.BRIDGE_GROUPS[char])
                        )
                elif char == "o":
                    crumble = puzzle.Crumble(x, y, scenery.biome(self.index), self.theme["rock_tint"])
                    self.crumbles.append(crumble)
                    self.solid_rects.append(crumble.rect)
                elif char == "_":
                    self.oneways.append(puzzle.OneWay(x, y))
                elif char == "s":
                    self.springs.append(puzzle.Spring(x, y))
                elif char == "v":
                    # Delku liany urcuje sloupec znaku 'v' v mape - navazuje
                    # se jen na nejvyssi, zbytek uz patri k ni.
                    above = self.rows[row_index - 1][col_index] if row_index > 0 else "."
                    if above != "v":
                        length = 1
                        probe = row_index + 1
                        while probe < len(self.rows) and self.rows[probe][col_index] == "v":
                            length += 1
                            probe += 1
                        self.vines.append(puzzle.SwingVine(x, y, length_tiles=length))
                elif char == "L":
                    self.props.append(puzzle.Prop(x, y, "lantern"))
                elif char == "U":
                    self.props.append(
                        puzzle.Prop(x, y, "ruin", pool=(art.prop_pool(self.theme["props"]) if scenery.family(scenery.biome(self.index)) == "grove"
                                                  else ["scenery/crystals.png", "scenery/boulder.png"]
                                                  if scenery.family(scenery.biome(self.index)) == "cave"
                                                  else ["scenery/arch.png", "scenery/boulder.png"]))
                    )
                elif char == "N":
                    order = sum(1 for person in self.npcs if not person.is_merchant)
                    self.npcs.append(npc.NPC(x, y, npc.persona_for(self.index, order)))
                elif char == "M":
                    self.npcs.append(npc.NPC(x, y, npc.persona_for(self.index, 0, merchant=True)))
                elif char == "B":
                    self.boss_spawn = (x, y)
                elif char in training.PASSAGES:
                    self.passage = training.Passage(x, y, char)
                elif char in "123":
                    self.statues.append(training.BossStatue(x, y, int(char)))

        for order, (x, y) in enumerate(sorted(slab_spots)):
            key = lore.key_for(self.index, order)
            # deska bez napsaneho textu se nekresli, at hrac nemacka E naprazdno
            if lore.get(key) is not None:
                self.slabs.append(LoreSlab(x, y, key))

        self._link_gates()
        self._build_isles()
        self._place_benches()
        self._space_props()

        # portaly se paruji po dvojicich stejneho znaku
        for pair in set(puzzle.PORTAL_PAIRS.values()):
            gates = [portal for portal in self.portals if portal.pair == pair]
            if len(gates) >= 2:
                gates[0].link(gates[1])

        self.camera = Camera(self.pixel_width, self.pixel_height)
        self.backdrop = self._build_backdrop()
        self.terrain, self.grass_front = terrain.build(self)
        if self.index == 6:
            stall = act_one_scenery.market_stall()
            for person in self.npcs:
                if person.is_merchant:
                    x, base = person.rect.midbottom
                    self.terrain.blit(stall, stall.get_rect(midbottom=(x, base)))
        self.critters, self.sitters = critters.populate(self, self.theme)

        # level bez klice (market) ma dvere otevrene rovnou
        if self.index not in violet.MAPS and not self.keys and self.boss_spawn is None and not self.is_training:
            self.has_key = True

    def _space_props(self) -> None:
        """Keep a prop's visible silhouette clear of terrain and interactables."""
        barriers = list(self.solid_rects)
        for isle in self.isles:
            if isle.image is None:
                continue
            barriers.append(pygame.Rect(isle.x - puzzle.ISLE_SIDE, isle.y - isle.deck,
                                        *isle.image.get_size()))
        for group in (self.chests, self.slabs, self.cages, self.levers, self.bells, self.npcs,
                      self.springs, self.keys, self.portals, self.plates, self.crates):
            # A little breathing room for every interactable and story NPC.
            barriers.extend(obj.rect.inflate(64, 14) for obj in group)
        barriers.extend(star.rect.inflate(56, 8) for star in self.stars)
        if self.door:
            barriers.append(self.door.rect)
        # Test floor support with map coordinates; decorations never create new colliders.
        placed = []
        for prop in sorted(self.props, key=lambda obj: obj.kind != "lantern"):
            if prop.image is None:
                continue
            cx, floor = prop.ground
            for offset in (0, -1, 1, -2, 2, -3, 3, -4, 4):
                x = cx+offset*TILE_SIZE
                probe = prop.image.get_rect(midbottom=(x, floor))
                if probe.left < 0 or probe.right > self.pixel_width:
                    continue
                row, col = floor//TILE_SIZE, x//TILE_SIZE
                if row >= len(self.rows) or self.rows[row][col] not in "#_":
                    continue
                if probe.collidelist(barriers) >= 0:
                    continue
                # Collision-free is not necessarily visually uncluttered:
                # cap the number of big props in a single camera-sized view.
                if any(
                    abs(x - other.ground[0]) < (168 if prop.kind == other.kind == "lantern" else 228)
                    and abs(floor - other.ground[1]) < 126
                    for other in placed
                ):
                    continue
                prop.ground = (x, floor)
                prop.rect = probe.move(0, art.FOOT_SINK)
                placed.append(prop)
                barriers.append(probe.inflate(8, 0))
                break
        self.props = placed
        self.scenery_barriers = barriers

    def _place_benches(self) -> None:
        """K ukladaci hvezde postavi kamennou lavicku.

        Hvezda je misto, kde si hrac uklada a doplnuje zivoty - at je u ni
        videt, ze se tu da sednout. V mape se nic kreslit nemusi, lavicka se
        najde sama: hleda rovny kus zeme kousek vedle hvezdy a kdyz tam
        zadny neni (uzka rimsa), zadnou nepostavi.
        """
        # One bench per level is enough; a second checkpoint remains a
        # simple natural clearing rather than another identical rest stop.
        for star in self.stars[:1]:
            col = star.tile[0] // TILE_SIZE
            row = star.tile[1] // TILE_SIZE
            for spot in (col - 3, col + 3, col - 4, col + 4,
                         col - 2, col + 2, col - 5, col + 5, col - 6, col + 6):
                if self._bench_fits(spot, row):
                    self.props.append(puzzle.Prop(spot * TILE_SIZE, row * TILE_SIZE, "bench"))
                    break

    def _bench_fits(self, col: int, row: int) -> bool:
        """Tri prazdne dlazdice vedle sebe a pod nimi pevna zem."""
        if row + 1 >= len(self.rows):
            return False
        for probe in (col - 1, col, col + 1):
            if probe < 0 or probe >= len(self.rows[row]):
                return False
            if self.rows[row][probe] != "." or self.rows[row + 1][probe] != "#":
                return False
        return True

    def _build_isles(self) -> None:
        """Souvisle rady pruchozich plosin se kresli jako jeden ostruvek.

        V nebeskych levelech (mraky v kulise) je to obláček s kamenem, jinde
        travnaty ostruvek. Kolize zustava po dlazdicich v `oneways`.
        """
        cloud = self.theme["sky"] == "clouds"
        tiles = sorted((plank.rect.y, plank.rect.x) for plank in self.oneways)
        run_start = None
        last = None
        for y, x in tiles + [(None, None)]:
            if last is not None and (y != last[0] or x != last[1] + TILE_SIZE):
                self.isles.append(
                    puzzle.Isle(run_start, last[0], last[1] + TILE_SIZE - run_start, cloud, region=scenery.biome(self.index))
                )
                run_start = None
            if y is None:
                break
            if run_start is None:
                run_start = x
            last = (y, x)

    def _link_gates(self) -> None:
        """Spoji dlazdice jedne mrize do spolecne sachty.

        Mriz je v mape napsana jako nekolik znaku `g` pod sebou a kazdy z nich
        je vlastni objekt. Sachta je obdelnik celeho pruchodu - mriz se do nej
        kresli a vysouva se o celou jeho vysku, takze zmizi az ve stropu.
        """
        columns: dict[tuple[int, int], list[puzzle.Gate]] = {}
        for gate in self.gates:
            columns.setdefault((gate.home.x, gate.group), []).append(gate)

        for members in columns.values():
            members.sort(key=lambda gate: gate.home.y)
            run = [members[0]]
            for gate in members[1:]:
                if gate.home.y == run[-1].home.y + TILE_SIZE:
                    run.append(gate)          # navazuje - je to tataz mriz
                else:
                    self._assign_slot(run)
                    run = [gate]
            self._assign_slot(run)

    @staticmethod
    def _assign_slot(run: list) -> None:
        top = run[0].home.top
        slot = pygame.Rect(run[0].home.x, top, TILE_SIZE, run[-1].home.bottom - top)
        for gate in run:
            gate.set_slot(slot)

    def _ceiling(self, col: int, row: int) -> int:
        """Spodni hrana nejblizsi skaly nad danou dlazdici (nebo horni okraj
        mapy) - odtud visi retezy vytahu."""
        for probe in range(row - 1, -1, -1):
            if self.rows[probe][col] == "#":
                return (probe + 1) * TILE_SIZE
        return 0

    def _lift_target(self, col: int, row: int) -> int:
        """Radek se znackou E ve sloupci vytahu -> cilova y; jinak 4 nahoru."""
        for probe in range(row - 1, -1, -1):
            if self.rows[probe][col] == puzzle.LIFT_MARK:
                return probe * TILE_SIZE
        for probe in range(row + 1, len(self.rows)):
            if self.rows[probe][col] == puzzle.LIFT_MARK:
                return probe * TILE_SIZE
        return (row - puzzle.LIFT_DEFAULT_RISE) * TILE_SIZE

    @property
    def is_market(self) -> bool:
        return any(person.is_merchant for person in self.npcs)

    # --- spinace ---
    def trigger(self, group: int) -> None:
        """Sepne vsechny mechanismy dane skupiny: mrize, vytahy, mosty."""
        self.triggered.add(group)
        for gate in self.gates:
            if gate.group == group:
                gate.trigger()
        for lift in self.lifts:
            if lift.group == group:
                lift.trigger()
        for bridge in self.bridges:
            if bridge.group == group:
                bridge.trigger()

    def release(self, group: int) -> None:
        """Pridrzovaci tlacitko pustilo: mechanismy skupiny se vraci.

        Jen kdyz skupinu nedrzi jeste jine tlacitko nebo paka - dve
        tlacitka na jednu mriz se tak daji kombinovat.
        """
        if any(plate.group == group and plate.pressed for plate in self.plates):
            return
        if any(lever.group == group and lever.pulled for lever in self.levers):
            return
        self.triggered.discard(group)
        for gate in self.gates:
            if gate.group == group:
                gate.release()
        for lift in self.lifts:
            if lift.group == group:
                lift.release()
        for bridge in self.bridges:
            if bridge.group == group:
                bridge.release()

    INSPECT_RANGE = 34

    def inspect(self, player) -> list[str] | None:
        """Prohlednuti veci, u ktere hrac stoji - jako v Undertale. Vraci
        repliky, nebo None, kdyz tu neni nic k videni."""
        feet_x, feet_y = player.rect.midbottom

        def close(x: int, ground: int) -> bool:
            return abs(x - feet_x) < self.INSPECT_RANGE and abs(ground - feet_y) < TILE_SIZE

        def say(key: tuple, lines: list[str]) -> list[str]:
            visits = self.inspected.get(key, 0)
            self.inspected[key] = visits + 1
            return [flavor.line_for(lines, key[1] // TILE_SIZE, visits)]

        if self.door is not None and not self.door_unlocked and close(*self.door.rect.midbottom):
            return say(("door", self.door.rect.x), flavor.DOOR_LOCKED)
        for chest in self.chests:
            if chest.opened and close(*chest.rect.midbottom):
                return say(("chest", chest.rect.x), flavor.CHEST_EMPTY)
        nearest = None
        for prop in self.props:
            if close(*prop.ground):
                gap = abs(prop.ground[0] - feet_x)
                if nearest is None or gap < nearest[0]:
                    nearest = (gap, prop)
        if nearest is not None:
            prop = nearest[1]
            lines = flavor.LANTERN if prop.kind == "lantern" else flavor.for_prop(prop.source)
            return say(("prop", prop.ground[0]), lines)
        return None

    def interact(self, player) -> bool:
        """E u paky nebo zvonu: sepne prislusny mechanismus."""
        self.last_bell = None
        for bell in self.bells:
            if bell.near(player) and bell.ring():
                self.trigger(bell.group)
                self.last_bell = bell.group
                return True
        for lever in self.levers:
            if lever.near(player) and lever.pull():
                self.trigger(lever.group)
                return True
        return False

    # --- Beh ---
    @property
    def total_chests(self) -> int:
        return len(self.chests)

    @property
    def opened_chests(self) -> int:
        return sum(1 for chest in self.chests if chest.opened)

    def apply_lore(self, inventory) -> None:
        """Oznaci desky, ktere uz hrac cetl - jejich runy pak nesviti."""
        for slab in self.slabs:
            slab.read = inventory.has_read(slab.key)

    def slab_near(self, player) -> "LoreSlab | None":
        """Deska, u ktere hrac stoji - ta nejblizsi, kdyz je jich vic."""
        best = None
        for slab in self.slabs:
            if not slab.near(player):
                continue
            gap = abs(slab.rect.centerx - player.rect.centerx)
            if best is None or gap < best[0]:
                best = (gap, slab)
        return best[1] if best is not None else None

    @property
    def total_cages(self) -> int:
        return len(self.cages)

    @property
    def freed_cages(self) -> int:
        return sum(1 for cage in self.cages if cage.freed)

    def apply_rescued(self, inventory) -> None:
        """Srovna level s ulozenou hrou: kdo uz je venku, toho klec je prazdna.

        Na trhu navic postavi zachranene jako postavy - cim vic jich hrac
        pustil, tim je trh zivejsi (src/rescue.Freed).
        """
        for cage in self.cages:
            if inventory.is_rescued(cage.name):
                cage.mark_freed()
        self.freed = []
        if not self.is_market:
            return
        count = rescue.market_count(inventory.rescued_count)
        if count:
            for order, (x, ground) in enumerate(self._market_spots(count)):
                self.freed.append(rescue.Freed(x, ground, order))

    def _market_spots(self, count: int) -> list[tuple[int, int]]:
        """Kam na trhu postavit zachranene - na zem a nikomu do cesty.

        Bere volna mista na povrchu a vybira z nich rozestupene, aby
        tvorecci nestali v jedne kupe ani na NPC, hraci nebo ve dverich.
        """
        taken = [person.rect.centerx for person in self.npcs]
        if self.door is not None:
            taken.append(self.door.rect.centerx)
        taken.append(self.player_spawn[0])
        free: list[tuple[int, int]] = []
        for col in range(1, len(self.rows[0]) - 1):
            surface_row = None
            for probe in range(1, len(self.rows)):
                if self.rows[probe][col] == "#" and self.rows[probe - 1][col] == ".":
                    surface_row = probe
                    break
            if surface_row is None:
                continue
            x = col * TILE_SIZE + TILE_SIZE // 2
            if any(abs(x - other) < 56 for other in taken):
                continue
            free.append((x, surface_row * TILE_SIZE))
        if not free:
            return []
        step = max(1, len(free) // count)
        return free[::step][:count]

    @property
    def total_coins(self) -> int:
        """Kolik coinu level celkem skryva - v truhlach a ve stopach."""
        return sum(chest.reward for chest in self.chests) + len(self.trail) * TrailCoin.VALUE

    @property
    def trail_found(self) -> int:
        return sum(1 for coin in self.trail if coin.collected)

    def star_near(self, player) -> "savepoint.SaveStar | None":
        for star in self.stars:
            if star.near(player):
                return star
        return None

    @property
    def door_unlocked(self):
        if self.index == violet.GATEHOUSE:
            return self.castle_unlocked
        if self.index == violet.BELL_PASS:
            return self.has_key and len(self.bells) == 3 and all(b.rung for b in self.bells)
        return self.has_key

    def update(self, player) -> dict:
        """Posune svet a vrati udalosti pro herni stav."""
        events = {
            "coins": 0,
            "checkpoint": False,
            "key": False,
            "door": False,
            "damage": 0,
            "wall": False,
            "chest": False,
            "gate": False,
            "spring": False,
            "portal": False,
            "passage": False,
            "cage": None,          # klec, kterou hrac zrovna rozsekl
        }

        for key in self.keys:
            if not key.collected:
                key.update()
                if key.rect.colliderect(player.rect):
                    key.collected = True
                    self.has_key = True
                    events["key"] = True
                    assets.play("key", 0.45)

        self.clock += 1

        for platform in self.platforms:
            platform.update()

        for coin in self.trail:
            if coin.update(player):
                events["coins"] += coin.VALUE
        for star in self.stars:
            if star.touch(player):
                events["checkpoint"] = True

        for crate in self.crates:
            crate.fall(self.solid_rects, self.oneways)
            # bedna na bodcich se rozbije a vrati na start, at se level nezasekne
            if any(crate.rect.colliderect(spike.rect) for spike in self.spikes):
                crate.reset()
                assets.play("wall_break", 0.3)

        for plate in self.plates:
            change = plate.update(player, self.crates)
            if change == "on":
                self.trigger(plate.group)
                events["gate"] = True
            elif change == "off":
                self.release(plate.group)

        for bell in self.bells:
            bell.update()
        for bridge in self.bridges:
            added, removed = bridge.update()
            if added is not None:
                self.solid_rects.append(added)
            if removed is not None and removed in self.solid_rects:
                self.solid_rects.remove(removed)

        for crumble in self.crumbles:
            was_solid = crumble.solid
            crumble.update(player)
            if was_solid and not crumble.solid and crumble.rect in self.solid_rects:
                self.solid_rects.remove(crumble.rect)
            elif crumble.solid and not was_solid:
                self.solid_rects.append(crumble.rect)

        # Mrize zustavaji v pevne hmote porad a prekazi tam, kde prave jsou -
        # kdyz vyjedou nahoru, schovaji se do skaly nad pruchodem, kde stejne
        # nikdo nechodi. Driv se jejich obdelnik ze seznamu vyndaval a zase
        # vracel, jenze porovnava se podle hodnoty, takze vyjeta mriz umela
        # ze seznamu vyhodit dlazdici stropu, na ktere zrovna stala.
        blockers = [player.rect] + [crate.rect for crate in self.crates]
        for gate in self.gates:
            gate.update(blockers)

        for spring in self.springs:
            if spring.update(player):
                events["spring"] = True

        # brany se probouzi, kdyz k nim hrac jde, a jiskri i bez nej
        for portal in self.portals:
            portal.update(player)
        for portal in self.portals:
            if portal.carry(player):
                events["portal"] = True
                break

        for critter in self.critters:
            critter.update(self.clock)

        for vine in self.vines:
            vine.update(player)
            if player.vine is None:
                vine.try_grab(player)

        for person in self.npcs:
            person.update(player)

        swing = player.attack_rect()
        # sek pod sebe (pogo): co trefi, to hrace odrazi nahoru
        pogo = swing if player.attack_down else None

        for wall in self.walls:
            wall.update()
            if wall.broken or swing is None or not swing.colliderect(wall.rect):
                continue
            if pogo is not None:
                player.pogo_bounce()
                pogo = None
            pieces = wall.hit(player.attack_damage)
            if wall.broken:
                # od teto chvile se da projit
                if wall.rect in self.solid_rects:
                    self.solid_rects.remove(wall.rect)
                self.debris.extend(pieces)
                events["wall"] = True

        for chest in self.chests:
            chest.update()
            if not chest.opened and swing is not None and swing.colliderect(chest.rect):
                if pogo is not None:
                    player.pogo_bounce()
                    pogo = None
                events["coins"] += chest.open()
                self.last_opened_chest = chest
                events["chest"] = True
                self.pops.extend(chest.burst())

        # Klec se otevira utokem jako truhla - a kdo na ni sekne shora,
        # ten se o ni odrazi (pogo).
        for cage in self.cages:
            cage.update(self.clock)
            if cage.freed or swing is None or not swing.colliderect(cage.rect):
                continue
            if pogo is not None:
                player.pogo_bounce()
                pogo = None
            if cage.free():
                events["cage"] = cage

        for piece in self.debris:
            piece.update()
        self.debris = [piece for piece in self.debris if piece.alive]

        for pop in self.pops:
            pop.update()
        self.pops = [pop for pop in self.pops if pop.alive]

        # Bodce: kdo na ne sekne shora, ten se o ne odrazi a nic si neudela
        # (Hollow Knight). Jinak zraneni a respawn jako driv.
        if pogo is not None and any(pogo.colliderect(spike.rect) for spike in self.spikes):
            player.pogo_bounce()
        else:
            for spike in self.spikes:
                if spike.rect.colliderect(player.rect):
                    player.take_damage(1, respawn=True)
                    events["damage"] += 1
                    break

        if self.door is not None and self.door_unlocked and self.door.rect.colliderect(player.rect):
            events["door"] = True
        if self.passage is not None and self.passage.touches(player):
            events["passage"] = True

        self.camera.update(player.rect)
        return events

    # --- Vykresleni ---
    def draw(self, surface: pygame.Surface, player=None) -> None:
        self._draw_backdrop(surface)
        if self.index in violet.MAPS:
            floor = self.player_spawn[1] + player_module.PLAYER_HEIGHT - int(self.camera.y)
            if self.index == violet.BELL_PASS:
                bell_pass.backdrop(surface, self.camera, self.pixel_width, self.clock)
            else:
                if self.index != violet.LEVEL:
                    skyline = violet.image("blackthorn_skyline")
                    fraction = self.camera.x / max(1, self.pixel_width - surface.get_width())
                    x = round(surface.get_width() * .75 - fraction * skyline.get_width())
                    surface.blit(skyline, (x, floor - skyline.get_height() + 28))
                violet.woods(surface, self.camera.x, floor, self.clock)
        else:
            scenery.draw_motes(surface, self.camera, self.clock, self.index)

        # teren je uz vypeceny do jedne vrstvy, staci ho posunout
        surface.blit(self.terrain, (-int(self.camera.x), -int(self.camera.y)))
        for bell in self.bells:
            bell.draw(surface, self.camera, player)
        for prop in self.props:
            prop.draw(surface, self.camera)
        for star in self.stars:
            star.draw(surface, self.camera, self.clock, player)

        for portal in self.portals:
            portal.draw(surface, self.camera)
        if self.passage is not None:
            self.passage.draw(surface, self.camera, self.clock)
        for statue in self.statues:
            statue.draw(surface, self.camera, self.clock, player)
        for sitter in self.sitters:
            sitter.draw(surface, self.camera, self.clock)
        for critter in self.critters:
            critter.draw(surface, self.camera, self.clock)
        for person in self.npcs:
            person.draw(surface, self.camera, player)
        for platform in self.platforms:
            platform.draw(surface, self.camera)
        for gate in self.gates:
            gate.draw(surface, self.camera)
        for bridge in self.bridges:
            bridge.draw(surface, self.camera)
        for isle in self.isles:
            isle.draw(surface, self.camera)
        if not self.isles or self.isles[0].image is None:
            for oneway in self.oneways:
                oneway.draw(surface, self.camera)
        for crumble in self.crumbles:
            crumble.draw(surface, self.camera)
        for lever in self.levers:
            lever.draw(surface, self.camera, player)
        for plate in self.plates:
            plate.draw(surface, self.camera)
        for draft in self.updrafts:
            draft.draw(surface, self.camera)
        for crate in self.crates:
            crate.draw(surface, self.camera)
        for spring in self.springs:
            spring.draw(surface, self.camera)
        for vine in self.vines:
            vine.draw(surface, self.camera)
        for spike in self.spikes:
            spike.draw(surface, self.camera)
        for key in self.keys:
            key.draw(surface, self.camera)
        if self.door is not None:
            self.door.draw(surface, self.camera, self.door_unlocked)
        for chest in self.chests:
            chest.draw(surface, self.camera)
        for slab in self.slabs:
            slab.draw(surface, self.camera, self.clock, player)
        for cage in self.cages:
            cage.draw(surface, self.camera, self.clock)
        for person in self.freed:
            person.draw(surface, self.camera, self.clock, player)
        for wall in self.walls:
            wall.draw(surface, self.camera)
        for piece in self.debris:
            piece.draw(surface, self.camera)
        for pop in self.pops:
            pop.draw(surface, self.camera)
        for coin in self.trail:
            coin.draw(surface, self.camera, self.clock)

    def draw_bubbles(self, surface: pygame.Surface) -> None:
        """Hlasky osvobozenych tvorecku - kresli se az nakonec, nad vsim."""
        for cage in self.cages:
            cage.draw_bubble(surface, self.camera)

    def draw_front(self, surface: pygame.Surface) -> None:
        """Predni stebla travy - az po vecech na zemi a po hraci, at maji
        paty v trave. Kresli se jen to, co je zrovna videt."""
        view = pygame.Rect(int(self.camera.x), int(self.camera.y), *surface.get_size())
        for x, y, strip in self.grass_front:
            if view.colliderect((x, y, strip.get_width(), strip.get_height())):
                surface.blit(strip, (x - view.x, y - view.y))

    def draw_lighting(self, surface: pygame.Surface, player=None, boss=None) -> None:
        """Polozi pres hotovou scenu tmu se svetly. Vola se az po hraci."""
        self.scene.clear()

        for prop in self.props:
            prop.add_light(self.scene, self.camera)
        for star in self.stars:
            star.add_light(self.scene, self.camera)
        for bell in self.bells:
            # An unlit brass bell is still readable against the dark pass.
            r = self.camera.apply(bell.rect)
            tint = bell_pass.BELL_COLORS[bell.group]
            self.scene.add(lighting.Light(r.centerx, r.centery-62,
                75 if bell.rung else 45, tint, flicker=0.06,
                strength=0.82 if bell.rung else 0.48))
        for vine in self.vines:
            vine.add_light(self.scene, self.camera)
        for draft in self.updrafts:
            draft.add_light(self.scene, self.camera)
        for portal in self.portals:
            portal.add_light(self.scene, self.camera)
        if self.passage is not None:
            self.passage.add_light(self.scene, self.camera)
        for statue in self.statues:
            statue.add_light(self.scene, self.camera)
        for critter in self.critters:
            critter.add_light(self.scene, self.camera)
        for slab in self.slabs:
            slab.add_light(self.scene, self.camera)
        for cage in self.cages:
            cage.add_light(self.scene, self.camera)
        for chest in self.chests:
            if chest.opened:
                rect = self.camera.apply(chest.rect)
                self.scene.add(
                    lighting.Light(rect.centerx, rect.centery, 28, color("gold"), flicker=0.07, strength=0.48)
                )
        for key in self.keys:
            if not key.collected:
                rect = self.camera.apply(key.rect)
                self.scene.add(
                    lighting.Light(rect.centerx, rect.centery, 40, color("key"), flicker=0.08, strength=0.65)
                )
        if self.door is not None and self.door_unlocked:
            rect = self.camera.apply(self.door.rect)
            self.scene.add(
                lighting.Light(rect.centerx, rect.centery, 62, color("gold"), flicker=0.08, strength=0.72)
            )
        if boss is not None:
            boss.add_light(self.scene, self.camera)
        if player is not None and not player.dead:
            rect = self.camera.apply(player.rect)
            self.scene.add(
                lighting.Light(rect.centerx, rect.centery - 6, 52, (28, 32, 42), strength=0.50)
            )

        self.scene.render(surface, self.clock)

    # --- Vrstvy pozadi ---
    def _build_backdrop(self) -> pygame.Surface:
        # Bake one continuous native-pixel panorama; no cut-out layers or stretched bands.
        region = scenery.biome(self.index)
        wooded_or_deep = self.index in (2, 4, 6, 8, 11, 13, 14, 15, 18, 21)
        asset_name = "horizon_deep" if wooded_or_deep else "horizon"
        image = scenery.tile_image(region, asset_name).copy()
        tint = self.theme["backdrop"]
        mix = tuple(139 + channel * 76 // 255 for channel in tint)
        image.fill(mix, special_flags=pygame.BLEND_RGB_MULT)
        w, h = image.get_size()
        start = (self.index * 317) % w
        width = max(view_module.WIDTH_MAX, self.pixel_width)
        panorama = pygame.Surface((width, h))
        mirrored = pygame.transform.flip(image, True, False)
        for part, x in enumerate(range(-start, width, w)):
            panorama.blit(mirrored if (part + self.index) % 2 else image, (x, 0))
        return panorama

    def _draw_backdrop(self, surface: pygame.Surface) -> None:
        w, h = surface.get_size()
        dx = min(round(self.camera.x * 0.32), max(0, self.backdrop.get_width()-w))
        travel = max(1, self.pixel_height-h)
        dy = round(self.camera.y * max(0, self.backdrop.get_height()-h) / travel)
        surface.fill(self.backdrop.get_at((0, self.backdrop.get_height()-1)))
        surface.blit(self.backdrop, (-max(0,dx), -max(0,dy)))


def level_path(index: int) -> str:
    """Soubor levelu se jmenuje podle jeho poradi: level_01.txt, level_02.txt, ..."""
    return os.path.join(LEVEL_DIR, f"level_{index:02d}.txt")


def level_exists(index: int) -> bool:
    return os.path.isfile(level_path(index))


def load_training() -> Level:
    """Cviciste nalevo od startu (levels/training.txt)."""
    return Level(training.TRAINING_PATH, training.TRAINING_INDEX)


def load_level(index: int) -> Level | None:
    """Nacte level podle poradi (1 = prvni). Vrati None kdyz soubor neexistuje."""
    path = level_path(index)
    if not os.path.isfile(path):
        return None
    return Level(path, index)

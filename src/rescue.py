"""Tvorecci v klecich - schovana odmena za hledani, a odmeny za ne.

Klec je maly objekt na zemi ('t' v mape) a da se rozsekat utokem, jako
truhla nebo prasklna zed. Uvnitr se hybe tvorecek; po osvobozeni vyskoci,
neco rekne a odleti. Kdo uz zachraneny je, se pamatuje v Inventory
(`rescued`), takze po novem nacteni levelu je jeho klec prazdna.

Tvorecek neni nepritel - nemuze ublizit a nejde zabit. Od zvireny v
src/critters.py se lisi tim, ze se do nej da zasahnout a ze se pocita.

Odmeny za zachranene resi:
    obchod      `discount` a `unlocked` (pouziva src/market.py)
    trh         `Freed` - zachraneni tu postupne stoji jako postavy
    konec hry   main.Game._ending
"""

import math
import os
import random

import pygame

from src import art, dialogue, fonts, lighting, sfx
from src.settings import TILE_SIZE, color

# Druhy tvorecku. Snimky se berou z uz existujici zvireny, takze na ne
# neni potreba novy art - az tym dodá vlastni, staci vymenit tyhle cesty.
FLYERS = ("flies", "bats", "ghosts")
SITTERS = ("slime", "snail", "blob")
KINDS = FLYERS + SITTERS

CREATURE_HEIGHT = 18        # tvorecek je maly, musi se vejit do klece
CAGE_WIDTH = 28
CAGE_HEIGHT = 28

BUBBLE_FRAMES = 150        # jak dlouho visi hlaska nad klecí (asi 2,5 s)
BUBBLE_WIDTH = 240         # px, za kterymi se hlaska zalomi
BUBBLE_LINES = 3           # vic radku uz by bublina nepobrala
BUBBLE_FADE = 20           # snimku, po ktere se na konci rozplyne
ESCAPE_FRAMES = 80         # jak dlouho tvorecek stoupa, nez zmizi
BREAK_FRAMES = 14          # jak dlouho se mrize rozletuji

# Co rekne osvobozeny tvorecek. Vybira se podle polohy klece, takze dva
# vedle sebe nerikaji totez. Kratke vety schvalne - delsi se do bubliny
# nad klecí nevejdou (hlida to kontrola na BUBBLE_LINES).
LINES = [
    "Díky!",
    "Konečně!",
    "Já věděl, že někdo přijde.",
    "Vzduch! Pořád stejný. Ale venku.",
    "Kdo tě poslal? Nikdo? Tím líp.",
    "Nezavírej to za mnou.",
    "Ty nahoru, já dolů. Dole taky někdo sedí.",
    "Byl jsem tam dlouho. Nebo chvíli. Nevím.",
    "Ty jsi první, kdo se podíval sem.",
    "Nevím, kdo mě zavřel. Vím, že se vrátí.",
    "Mříže byly zvenku. Někdo si mě nechal.",
    "Už nevím, co jsem venku chtěl dělat.",
]

# Kratke hlasky zachranenych, kteri pak stoji na trhu.
MARKET_LINES = [
    ["Z klece. Tvoje práce.", "Teď tu stojím. Je to lepší. Trochu."],
    ["Prodávám nic. Jde to dobře - nikdo nekupuje."],
    ["Našli jsme se tu. Nikdo z nás nevíme, co dál.",
     "Čekáme na tebe. Ty jdeš nahoru, tak to víš."],
    ["Mříže si nosím v hlavě. Ale nosím je venku."],
    ["Děkovat se mi zdá málo. Jiné slovo ale neznám."],
    ["Viděl jsem, kdo ty klece staví. Měl ruce.", "Víc ti neřeknu. Víc si nepamatuju."],
    ["Spočítal jsem nás. Je nás tu víc než včera."],
    ["Zůstanu tady. Až se vrátíš, budu vědět, že jsi došel."],
]

# Kolik tvorecku staci na dalsi odmenu, o kolik procent pak obchodnik slevi
# a co novyho zacne prodavat (klic do stats.ITEMS).
MILESTONES = (
    (10, 10, "feather"),
    (25, 20, "down"),
    (40, 30, "halo"),
)

MARKET_MAX = 8             # vic nez tolik zachranenych se na trh nevejde
MARKET_PER = 5             # jeden stojici tvorecek za kazdych pet


def _creature_frames(kind: str) -> list[pygame.Surface]:
    """Snimky tvorecka, male a bez prusvitneho smeti kolem kresby."""
    key = f"rescue:{kind}"
    cached = art.cached(key)
    if cached is not None:
        return cached
    paths = art.CRITTER_FRAMES.get(kind) or art.SITTER_FRAMES.get(kind, [])
    frames = []
    for path in paths:
        source = art.load(path)
        if source is None:
            continue
        piece = art.clean(source)
        scale = CREATURE_HEIGHT / max(1, piece.get_height())
        frames.append(pygame.transform.scale(
            piece, (max(1, int(piece.get_width() * scale)), CREATURE_HEIGHT)
        ))
    art.store(key, frames)
    return frames


# Ulozeni pouziva souradnice puvodnich kleci. Prestavena mapa si proto
# ponecha puvodni identitu tvorecka, vcetne jeho druhu a repliky.
ORIGINAL_CAGE_TILES = {
    1: {
        (29, 14): (16, 11),
        (54, 18): (67, 10),
        (69, 13): (39, 13),
    },
    2: {
        (25, 11): (39, 18),
        (63, 19): (79, 10),
        (77, 14): (74, 13),
    },
    3: {
        (19, 11): (2, 13),
        (48, 12): (60, 13),
        (74, 16): (73, 13),
    },
    4: {
        (25, 25): (8, 16),
        (55, 9): (20, 25),
        (64, 16): (19, 4),
    },
    5: {
        (8, 17): (47, 14),
        (46, 13): (45, 14),
        (74, 16): (77, 18),
    },
    7: {
        (6, 8): (6, 13),
        (67, 10): (60, 13),
    },
    8: {
        (72, 14): (74, 12),
    },
    9: {
        (32, 21): (32, 18),
    },
    10: {
        (80, 7): (79, 11),
    },
    11: {
        (5, 33): (5, 32),
    },
    14: {
        (21, 16): (9, 13),
    },
    16: {
        (71, 16): (71, 13),
    },
    17: {
        (3, 15): (3, 13),
    },
    18: {
        (47, 23): (47, 21),
    },
    21: {
        (21, 16): (9, 13),
        (44, 16): (55, 13),
    },
}


class Cage:
    """Klec s tvoreckem. Otevre se utokem, pak uz zustane prazdna."""

    def __init__(self, x: int, y: int, level_index: int):
        self.rect = pygame.Rect(
            x + (TILE_SIZE - CAGE_WIDTH) // 2, y + TILE_SIZE - CAGE_HEIGHT,
            CAGE_WIDTH, CAGE_HEIGHT,
        )
        self.level_index = level_index
        self.tile = (x // TILE_SIZE, y // TILE_SIZE)
        col, row = ORIGINAL_CAGE_TILES.get(level_index, {}).get(self.tile, self.tile)
        self.name = f"{level_index}:{col}:{row}"
        rng = random.Random((col * 7919 + row * 31) * TILE_SIZE + level_index)
        self.kind = KINDS[rng.randrange(len(KINDS))]
        self.frames = _creature_frames(self.kind)
        self.phase = rng.uniform(0, math.tau)
        self.flip = rng.random() < 0.5
        self.line = LINES[(col + row + level_index) % len(LINES)]

        self.freed = False
        self.bubble = 0        # snimku, co jeste visi hlaska
        self.escape = 0        # jak dlouho tvorecek stoupa (0 = jeste sedi)
        self.breaking = 0      # jak dlouho se mrize rozletuji

    # --- stav ---
    def free(self) -> bool:
        """Osvobodi tvorecka. False, kdyz uz byl venku."""
        if self.freed:
            return False
        self.freed = True
        self.bubble = BUBBLE_FRAMES
        self.escape = 1
        self.breaking = BREAK_FRAMES
        sfx.play("wall_break")
        sfx.play("spare")
        return True

    def mark_freed(self) -> None:
        """Klec uz byla otevrena v minulem zivote - zacina prazdna a ticha."""
        self.freed = True
        self.escape = ESCAPE_FRAMES
        self.bubble = 0
        self.breaking = 0

    @property
    def gone(self) -> bool:
        """Je tvorecek uz z obrazu venku?"""
        return self.escape >= ESCAPE_FRAMES

    def update(self, clock: int) -> None:
        if self.bubble > 0:
            self.bubble -= 1
        if self.breaking > 0:
            self.breaking -= 1
        if self.freed and self.escape < ESCAPE_FRAMES:
            self.escape += 1

    # --- kresleni ---
    def _creature(self, clock: int) -> pygame.Surface | None:
        if not self.frames:
            return None
        frame = self.frames[(clock // 9 + self.tile[0]) % len(self.frames)]
        return pygame.transform.flip(frame, True, False) if self.flip else frame

    def draw(self, surface: pygame.Surface, camera, clock: int) -> None:
        rect = camera.apply(self.rect)
        self._draw_creature(surface, rect, clock)
        self._draw_bars(surface, rect)

    def _draw_creature(self, surface: pygame.Surface, rect: pygame.Rect, clock: int) -> None:
        image = self._creature(clock)
        if image is None:
            return
        if not self.freed:
            # v kleci se jen vlní, aby bylo videt, ze je zivy
            wobble = math.sin(clock * 0.06 + self.phase) * 2
            surface.blit(image, (rect.centerx - image.get_width() // 2,
                                 int(rect.centery - image.get_height() // 2 + wobble)))
            return
        if self.gone:
            return
        # po osvobozeni stoupa a bledne
        t = self.escape / ESCAPE_FRAMES
        shown = image.copy()
        shown.set_alpha(int(255 * (1 - t)))
        drift = math.sin(self.escape * 0.2 + self.phase) * 6
        surface.blit(shown, (int(rect.centerx - image.get_width() // 2 + drift),
                             int(rect.centery - image.get_height() // 2 - t * 70)))

    def _draw_bars(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        metal = color("chest_metal") if not self.freed else color("stone_dark")
        frame_tint = color("wood_dark")
        art.draw_shadow(surface, rect.centerx, rect.bottom, rect.width)

        # podstavec a strisku ma klec vzdycky, mrize jen dokud je zavrena
        pygame.draw.rect(surface, frame_tint, (rect.x, rect.bottom - 4, rect.width, 4))
        pygame.draw.rect(surface, frame_tint, (rect.x, rect.y, rect.width, 4))
        for side in (rect.x, rect.right - 3):
            pygame.draw.rect(surface, frame_tint, (side, rect.y, 3, rect.height))

        if self.freed:
            # otevrena klec: mrize jsou vylamane, zustal jen ram
            if self.breaking > 0:
                spread = (BREAK_FRAMES - self.breaking) * 2
                for i, bar in enumerate(range(rect.x + 7, rect.right - 6, 7)):
                    offset = spread * (1 if i % 2 else -1)
                    pygame.draw.line(surface, metal, (bar + offset, rect.y + 4),
                                     (bar + offset // 2, rect.bottom - 5), 2)
            return

        for bar in range(rect.x + 7, rect.right - 6, 7):
            pygame.draw.line(surface, metal, (bar, rect.y + 4), (bar, rect.bottom - 5), 2)
        pygame.draw.line(surface, metal, (rect.x + 3, rect.centery),
                         (rect.right - 3, rect.centery), 1)

    def draw_bubble(self, surface: pygame.Surface, camera) -> None:
        """Hlaska nad klecí. Kresli se az nakonec, at ji nic neprekryje.

        Pismo si bere sama (jako bublina "E" nad NPC) a dlouhou hlasku
        zalomi - svet se kresli do mensiho platna, takze sirsi bublina by
        po zvetseni zabrala pul obrazovky.
        """
        if self.bubble <= 0:
            return
        font = fonts.get(16)
        labels = [font.render(line, color("cave_deep"))
                  for line in dialogue.wrap_px(self.line, font, BUBBLE_WIDTH)[:BUBBLE_LINES]]
        if not labels:
            return
        pad = 6
        step = labels[0].get_height()
        box = pygame.Rect(0, 0, max(item.get_width() for item in labels) + pad * 2,
                          step * len(labels) + pad)
        rect = camera.apply(self.rect)
        box.midbottom = (rect.centerx, rect.y - 10)
        # na kraji obrazovky se bublina zastrci dovnitr, at neuteče z obrazu
        box.clamp_ip(pygame.Rect(4, 4, surface.get_width() - 8, surface.get_height() - 8))

        layer = pygame.Surface((box.width, box.height + 7), pygame.SRCALPHA)
        pygame.draw.rect(layer, color("parchment"), (0, 0, box.width, box.height),
                         border_radius=5)
        pygame.draw.rect(layer, color("gold_dark"), (0, 0, box.width, box.height), 1,
                         border_radius=5)
        pygame.draw.polygon(layer, color("parchment"), [
            (box.width // 2 - 5, box.height - 1), (box.width // 2 + 5, box.height - 1),
            (box.width // 2, box.height + 6),
        ])
        for i, item in enumerate(labels):
            layer.blit(item, (pad, pad // 2 + i * step))
        if self.bubble < BUBBLE_FADE:
            layer.set_alpha(int(255 * self.bubble / BUBBLE_FADE))
        surface.blit(layer, box.topleft)

    def add_light(self, scene, camera) -> None:
        """Zavrena klec slabe svití - ve tme je tak vubec videt."""
        if self.freed:
            return
        rect = camera.apply(self.rect)
        scene.add(lighting.Light(rect.centerx, rect.centery, 54, color("rune"),
                                 flicker=0.25, strength=0.5))


class Freed:
    """Zachraneny tvorecek, ktery pak stoji na trhu. Da se s nim mluvit."""

    TALK_RANGE = 40

    def __init__(self, x: int, ground_y: int, order: int):
        self.kind = KINDS[order % len(KINDS)]
        self.frames = _creature_frames(self.kind)
        self.order = order
        width = self.frames[0].get_width() if self.frames else 16
        self.rect = pygame.Rect(x - width // 2, ground_y - CREATURE_HEIGHT,
                                max(14, width), CREATURE_HEIGHT)
        self.flip = order % 2 == 0
        self.visits = 0

    @property
    def lines(self) -> list[str]:
        return MARKET_LINES[self.order % len(MARKET_LINES)]

    def near(self, player) -> bool:
        return (abs(self.rect.centerx - player.rect.centerx) < self.TALK_RANGE
                and abs(self.rect.bottom - player.rect.bottom) < TILE_SIZE)

    def talk(self) -> list[str]:
        self.visits += 1
        return list(self.lines)

    def draw(self, surface: pygame.Surface, camera, clock: int, player=None) -> None:
        if not self.frames:
            return
        frame = self.frames[(clock // 10 + self.order) % len(self.frames)]
        if self.flip:
            frame = pygame.transform.flip(frame, True, False)
        rect = camera.apply(self.rect)
        hop = abs(math.sin(clock * 0.05 + self.order)) * 3
        art.draw_shadow(surface, rect.centerx, rect.bottom, frame.get_width() + 4)
        surface.blit(frame, (rect.centerx - frame.get_width() // 2,
                             int(rect.bottom - frame.get_height() - hop)))
        if player is not None and self.near(player):
            dialogue.draw_prompt(surface, rect.centerx, rect.y - 6)


# --- kolik jich ve hre vubec je --------------------------------------------
_total: int | None = None


def total_in_game() -> int:
    """Kolik klecí je ve vsech levelech dohromady.

    Cte se ze souboru levelu, aby cislo nebylo potreba psat rucne - pri
    kazde zmene tools/build_levels.py se spocita samo. Prvni radek souboru
    je nazev levelu, ten se preskakuje (muze obsahovat 't').
    """
    global _total
    if _total is not None:
        return _total
    from src import level as level_module

    found = 0
    for index in range(1, 100):
        path = level_module.level_path(index)
        if not os.path.isfile(path):
            continue
        try:
            with open(path, encoding="utf-8") as handle:
                for line in handle:
                    if line.startswith(";"):
                        continue
                    found += line.count("t")
        except OSError:
            continue
    _total = found
    return found


# --- odmeny ----------------------------------------------------------------
def reached(count: int) -> list[tuple[int, int, str]]:
    """Kterych odmen uz hrac dosahl."""
    return [stone for stone in MILESTONES if count >= stone[0]]


def discount(count: int) -> int:
    """O kolik procent obchodnik slevi."""
    done = reached(count)
    return done[-1][1] if done else 0


def unlocked(count: int) -> list[str]:
    """Co obchodnik zacal prodavat navic (klice do stats.ITEMS)."""
    return [stone[2] for stone in reached(count)]


def next_milestone(count: int) -> tuple[int, int, str] | None:
    for stone in MILESTONES:
        if count < stone[0]:
            return stone
    return None


def price_of(item, count: int) -> int:
    """Cena po sleve. Zaokrouhluje se dolu, nikdy ne pod jeden coin.

    Dolu schvalne: pri zaokrouhlovani nahoru by sleva 10 % nechala
    nejlevnejsi veci na stejne cene a hraci by to prislo jako podvod.
    """
    cut = discount(count)
    if not cut:
        return item.price
    return max(1, int(item.price * (100 - cut) / 100))


def market_count(count: int) -> int:
    """Kolik zachranenych stoji na trhu."""
    return min(MARKET_MAX, count // MARKET_PER)


def merchant_pages(count: int, items: dict) -> list[str]:
    """Co obchodnik rekne o tvoreccích, nez otevre krám.

    `items` je stats.ITEMS - predava se, aby rescue.py nemusel na stats
    sahat (stats o tvoreccích nic nevi).
    """
    if count <= 0:
        return ["* Někde v chodbách visí klece. Obchodník se tváří, že o nich neví."]
    cut = discount(count)
    if not cut:
        stone = next_milestone(count)
        need = stone[0] - count if stone else 0
        return [f"\"Pustil jsi {count}. Viděl jsem je. Ještě {need} a budeme se bavit o ceně.\""]
    extra = unlocked(count)
    name = items[extra[-1]].name if extra else ""
    return [
        f"\"{count} puštěných. Chodí sem a mluví o tobě. Prodávat se mi pak vede lépe.\"",
        f"\"Máš u mě {cut} % dolů. A vytáhl jsem pro tebe {name} - to normálně nemám.\"",
    ]

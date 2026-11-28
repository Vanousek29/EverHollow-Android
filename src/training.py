"""Cviciste - arena nalevo od startu, kde se da zkusit kterykoli boss.

Z prvniho levelu vede doleva kamenny oblouk (znak `<` v mape). Za nim je
samostatna mapa levels/training.txt: na podstavcich stoji vsichni bossove
(znaky `1`, `2`, `3` podle aktu) a u kazdeho staci zmacknout E. Zapas je
cvicny - kdo v nem padne, jen se vrati zpatky na hriste, a po souboji se
zivoty i batoh vrati tam, kde byly. Zpatky do hry vede oblouk `>`.
"""

import math
import os

import pygame

from src import art, dialogue, fonts, lighting
from src.settings import TILE_SIZE, color

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRAINING_PATH = os.path.join(ROOT, "levels", "training.txt")
TRAINING_INDEX = 0          # cviciste nema poradi; tema ma v art.THEMES pod 0

# znak v mape -> (popisek na cedulce, sipka)
PASSAGES = {
    "<": ("CVIČIŠTĚ", "misc_other/misc_other_09.png"),
    ">": ("ZPĚT", "misc_other/misc_other_08.png"),
}
ARCH = "ruins_structures/ruins_structures_03.png"
ARCH_HEIGHT = 112
PLINTH = "ruins_structures/ruins_structures_05.png"   # zaloha, kdyz chybi boss
HALO = "misc_other/misc_other_05.png"                 # nad bossem, ktery uz padl

STATUE_HEIGHT = 92          # jak vysoky je boss na podstavci
STATUE_RANGE = 60           # jak blizko musi hrac byt, aby sel zapas zacit
PEDESTAL_W = 64
PEDESTAL_H = 30
# kazdy boss sviti trochu jinak, at je hned videt, kdo je kdo
STATUE_LIGHT = {
    1: (226, 206, 170),     # kamen
    2: (170, 236, 170),     # koreny
    3: (236, 96, 96),       # ohen a zuby
}


def _scaled(path: str, height: int) -> pygame.Surface | None:
    # vycisteny obrazek - oblouk ani podstavec pak nevisi nad zemi
    source = art.grounded(path)
    if source is None:
        return None
    scale = height / source.get_height()
    return pygame.transform.scale(
        source, (max(1, round(source.get_width() * scale)), height)
    )


def _plate(text: str, fg: tuple, size: int = 14) -> pygame.Surface:
    """Malá pergamenova cedulka s napisem."""
    label = fonts.get(size).render(text, fg)
    pad_x, pad_y = 6, 3
    plate = pygame.Surface(
        (label.get_width() + pad_x * 2, label.get_height() + pad_y * 2), pygame.SRCALPHA
    )
    rect = plate.get_rect()
    pygame.draw.rect(plate, (*color("cave_deep"), 210), rect, border_radius=4)
    pygame.draw.rect(plate, color("gold_dark"), rect, 1, border_radius=4)
    plate.blit(label, (pad_x, pad_y))
    return plate


class Passage:
    """Kamenny oblouk s cedulkou. Kdo do nej vejde, presune se jinam."""

    def __init__(self, x: int, y: int, char: str):
        self.char = char
        label, arrow = PASSAGES[char]
        self.image = _scaled(ARCH, ARCH_HEIGHT)
        width = self.image.get_width() if self.image else TILE_SIZE * 2
        bottom = y + TILE_SIZE
        self.rect = pygame.Rect(0, 0, width, ARCH_HEIGHT)
        self.rect.midbottom = (x + TILE_SIZE // 2, bottom)
        # spousti se az uvnitr oblouku, ne o nej zavadenim
        self.trigger = pygame.Rect(0, 0, TILE_SIZE, TILE_SIZE * 2)
        self.trigger.midbottom = self.rect.midbottom

        self.sign = _plate(label, color("gold"))
        self.arrow = _scaled(arrow, 14)

    def touches(self, player) -> bool:
        return self.trigger.colliderect(player.rect)

    def exit_point(self, player_width: int) -> tuple[int, int]:
        """Kam postavit hrace, ktery se timhle obloukem vraci - kousek vedle."""
        step = TILE_SIZE * 2
        x = self.rect.right + step if self.char == "<" else self.rect.left - step - player_width
        return x, self.rect.bottom

    def draw(self, surface: pygame.Surface, camera, clock: int) -> None:
        rect = camera.apply(self.rect)
        # zlaty opar v pruchodu, at je z dalky videt, ze se tudy da projit
        glow = pygame.Surface((rect.width - 20, rect.height - 16), pygame.SRCALPHA)
        pulse = 60 + int(math.sin(clock * 0.05) * 20)
        for i in range(6):
            alpha = max(0, pulse - i * 10)
            pygame.draw.ellipse(
                glow, (*color("gold"), alpha),
                glow.get_rect().inflate(-i * 6, -i * 10),
            )
        surface.blit(glow, (rect.x + 10, rect.y + 16))

        if self.image is not None:
            art.plant(surface, self.image, rect.centerx, rect.bottom)
        else:
            pygame.draw.rect(surface, color("stone"), rect, 4, border_radius=6)

        # cedulka nad obloukem, sipka ukazuje smer
        bob = int(math.sin(clock * 0.06) * 2)
        sign_x = rect.centerx - self.sign.get_width() // 2
        sign_y = rect.y - self.sign.get_height() - 6 + bob
        surface.blit(self.sign, (sign_x, sign_y))
        if self.arrow is not None:
            ax = sign_x - self.arrow.get_width() - 3 if self.char == "<" \
                else sign_x + self.sign.get_width() + 3
            surface.blit(self.arrow, (ax, sign_y + (self.sign.get_height() - self.arrow.get_height()) // 2))

    def add_light(self, scene, camera) -> None:
        rect = camera.apply(self.rect)
        scene.add(lighting.Light(rect.centerx, rect.centery, 150, color("gold"), flicker=0.08))


class BossStatue:
    """Boss na podstavci. Stoji, dycha a ceka, az ho nekdo vyzve."""

    def __init__(self, x: int, y: int, act: int):
        self.act = act
        paths, self.name = art.BOSSES[act]
        self.frames = [f for f in (_scaled(p, STATUE_HEIGHT) for p in paths) if f is not None]
        if not self.frames:
            fallback = _scaled(PLINTH, STATUE_HEIGHT)
            self.frames = [fallback] if fallback else []
        self.cleared = False        # uz ho hrac na cvicisti porazil nebo usetril

        self.base = pygame.Rect(0, 0, PEDESTAL_W, PEDESTAL_H)
        self.base.midbottom = (x + TILE_SIZE // 2, y + TILE_SIZE)
        self.rect = pygame.Rect(0, 0, TILE_SIZE * 2, STATUE_HEIGHT)
        self.rect.midbottom = self.base.midtop

        self.halo = _scaled(HALO, 12)
        self._plates = {
            False: _plate(self.name, color("parchment")),
            True: _plate(self.name, color("gold")),
        }
        self.act_label = fonts.get(12).render(f"AKT {act}", color("gold"))

    def near(self, player) -> bool:
        return (
            abs(player.rect.centerx - self.base.centerx) < STATUE_RANGE
            and abs(player.rect.bottom - self.base.bottom) < TILE_SIZE
        )

    def draw(self, surface: pygame.Surface, camera, clock: int, player=None) -> None:
        base = camera.apply(self.base)
        tint = STATUE_LIGHT.get(self.act, color("gold"))

        # stin a podstavec: kamenny sokl s rimsou nahore i dole a zlatym
        # napisem aktu, at boss nestoji v trave jako zapomenuta figurka
        shadow = pygame.Surface((base.width + 30, 12), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (0, 0, 0, 110), shadow.get_rect())
        surface.blit(shadow, (base.x - 15, base.bottom - 7))
        body = base.inflate(-10, -12)
        pygame.draw.rect(surface, color("stone_dark"), body)
        pygame.draw.rect(surface, color("stone"), body.inflate(-4, 0))
        pygame.draw.line(surface, color("stone_lit"), (body.x + 2, body.y), (body.x + 2, body.bottom - 1))
        for slab in (pygame.Rect(base.x, base.y, base.width, 6),
                     pygame.Rect(base.x + 2, base.bottom - 6, base.width - 4, 6)):
            pygame.draw.rect(surface, color("stone_dark"), slab, border_radius=2)
            pygame.draw.rect(surface, color("stone_lit"), slab.inflate(-2, -2).move(0, -1), border_radius=2)
        label = self.act_label
        surface.blit(label, (base.centerx - label.get_width() // 2,
                             body.centery - label.get_height() // 2))

        # boss na podstavci - jemne se nadechuje, ale od podstavce se neodlepi
        if self.frames:
            frame = self.frames[(clock // 16) % len(self.frames)]
            lift = 2 if (clock // 40) % 2 else 0
            image = pygame.transform.scale(frame, (frame.get_width(), frame.get_height() - lift))
            # mekka zare za bossem v jeho barve
            aura = pygame.Surface((image.get_width() + 40, image.get_height() + 20), pygame.SRCALPHA)
            strength = 50 + int(math.sin(clock * 0.04 + self.act) * 18)
            pygame.draw.ellipse(aura, (*tint, strength), aura.get_rect())
            surface.blit(aura, (base.centerx - aura.get_width() // 2, base.y - aura.get_height() + 8))
            # nohy kousek v podstavci, ne na jeho hrane
            surface.blit(image, (base.centerx - image.get_width() // 2, base.y + 2 - image.get_height()))
            top = base.y - image.get_height()
        else:
            top = base.y - STATUE_HEIGHT

        # jmeno nad hlavou; kdo uz padl, ma zlate jmeno a svatozar
        name = self._plates[self.cleared]
        bob = int(math.sin(clock * 0.05 + self.act) * 2)
        name_y = top - name.get_height() - 8 + bob
        surface.blit(name, (base.centerx - name.get_width() // 2, name_y))
        if self.cleared and self.halo is not None:
            surface.blit(self.halo, (base.centerx - self.halo.get_width() // 2, name_y - self.halo.get_height() - 2))

        if player is not None and self.near(player):
            dialogue.draw_prompt(surface, base.centerx, name_y - 16, "E - zápas")

    def add_light(self, scene, camera) -> None:
        rect = camera.apply(self.rect)
        scene.add(lighting.Light(
            rect.centerx, rect.centery, 130, STATUE_LIGHT.get(self.act, color("gold")),
            flicker=0.1, strength=0.8,
        ))

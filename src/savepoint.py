"""Ukladaci hvezda - SAVE z Undertale a kontrolni bod z Raymana v jednom.

Kdo se hvezdy dotkne, ma u ni kontrolni bod: po padu do bodcu se vrati sem,
ne na zacatek levelu. Kdo u ni zmackne akci `interact`, ulozi hru a doplni si
zivoty - a hvezda mu k tomu neco rekne, jako v Undertale.

Co rekne, zalezi na tom, jak hrac dosud bojoval (`Inventory.kills` /
`spared`). Hvezda si vsimne, kdyz za nim zustava vic padlych nez usetrenych.
"""

import pygame

from src import art, lighting
from src.settings import TILE_SIZE, color

FRAME_SIZE = (32, 48)
BURST_STEP = 4
BURST_TICKS = 8 * BURST_STEP
TOUCH_RANGE = 30

# Repliky se stridaji podle toho, kolikata navsteva to je.
LINES = [
    "* (Hvězda tiše hřeje. Někde nad tebou je pořád nebe.)",
    "* (Světlo hvězdy ti sedne na ramena jako peří.)",
    "* (Hvězda bliká v rytmu tvého srdce. Nebo naopak.)",
    "* (Na chvíli je slyšet zvony. Pak zase jen kapky.)",
]
# Kdo jen zabiji, tomu hvezda nerekne nic hezkeho.
LINES_COLD = [
    "* (Hvězda svítí. Ty ne.)",
    "* (Světlo se ti vyhne. Jako by nevědělo, kam s tebou.)",
]
RESOLVE = "* Naplňuje tě odhodlání."
SAVED = "* Uloženo. Zdraví doplněno."


class SaveStar:
    def __init__(self, x: int, y: int, folder="checkpoint"):
        self.folder = folder
        self.tile = (x, y)
        self.rect = pygame.Rect(0, 0, TOUCH_RANGE * 2, TILE_SIZE * 2)
        self.rect.midbottom = (x + TILE_SIZE // 2, y + TILE_SIZE)
        self.lit = False            # hrac se ji uz dotkl - je to jeho kontrolni bod
        self.visits = 0
        self.flash = 0              # rozzari se, kdyz ji hrac aktivuje

    def spawn_for(self, width: int, height: int) -> tuple[float, float]:
        """Kam postavit hrace po padu do bodcu - na zem pod hvezdou."""
        x, y = self.tile
        return float(x + (TILE_SIZE - width) // 2), float(y + TILE_SIZE - height)

    def touch(self, player) -> bool:
        """True ve chvili, kdy se z hvezdy stane novy kontrolni bod."""
        if self.flash:
            self.flash -= 1
        if not self.rect.colliderect(player.rect):
            return False
        player.spawn = self.spawn_for(player.rect.width, player.rect.height)
        if self.lit:
            return False
        self.lit = True
        self.flash = BURST_TICKS
        return True

    def near(self, player) -> bool:
        return self.rect.colliderect(player.rect)

    def talk(self, inventory) -> list[str]:
        """Repliky pri ulozeni. Hvezda vi, jak hrac bojoval."""
        cold = inventory.kills > 0 and inventory.kills > inventory.spared * 2
        pool = LINES_COLD if cold else LINES
        line = pool[self.visits % len(pool)]
        self.visits += 1
        return [line, RESOLVE if not cold else "* Odhodlání.", SAVED]

    def draw(self, surface: pygame.Surface, camera, clock: int, player=None) -> None:
        if self.flash:
            state, frame = "burst", (BURST_TICKS - self.flash) // BURST_STEP
        elif self.lit:
            state, frame = "on", (clock // 7) % 6
        else:
            state, frame = "off", 0
        sheet = art.load(f"{self.folder}/checkpoint_{state}.png")
        foot = camera.apply(self.rect).midbottom
        w, h = FRAME_SIZE
        if sheet is not None:
            # All three strips share the same cell and baseline, even in the burst.
            surface.blit(sheet, (foot[0] - w // 2, foot[1] - h), (frame * w, 0, w, h))
        if player is not None and self.near(player):
            from src import dialogue
            dialogue.draw_prompt(surface, foot[0], foot[1] - h - 6, "E")

    def add_light(self, scene: lighting.LightScene, camera) -> None:
        if self.lit:
            x, y = camera.apply(self.rect).midbottom
            scene.add(lighting.Light(x, y - 34, 88 + self.flash, color("gold"),
                                     flicker=0.08, strength=0.65))

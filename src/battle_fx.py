"""Efekty souboje: ikony tlacitek, rozpad nepritele, cisla poskozeni, seknuti.

Modul jen kresli, o hre nic nevi - pouziva se pouze pygame.
"""

import random

import pygame

ORANGE = (255, 127, 39)       # tlacitka v klidu
YELLOW = (255, 255, 0)        # vybrane tlacitko

# --- ikony tlacitek (BOJ, AKCE, PREDMET, MILOST) ---------------------------
ICON_PX = 12                  # ikony se kresli na 12x12 a pak se zvetsi
ICON_SCALE = 2


def _fight(s, c):             # mec
    pygame.draw.line(s, c, (10, 1), (5, 6), 2)
    pygame.draw.line(s, c, (3, 4), (7, 8), 1)
    pygame.draw.line(s, c, (5, 6), (2, 9), 2)


def _act(s, c):               # bublina s teckami
    pygame.draw.rect(s, c, (0, 1, 12, 8), 1)
    pygame.draw.polygon(s, c, [(2, 9), (2, 11), (5, 9)])
    for x in (3, 6, 9):
        s.set_at((x, 5), c)


def _item(s, c):              # taska s drzadlem
    pygame.draw.rect(s, c, (1, 5, 10, 7), 1)
    pygame.draw.lines(s, c, False, [(3, 5), (3, 2), (8, 2), (8, 5)], 1)
    pygame.draw.line(s, c, (1, 8), (10, 8), 1)


def _mercy(s, c):             # krizek
    pygame.draw.line(s, c, (1, 1), (10, 10), 2)
    pygame.draw.line(s, c, (10, 1), (1, 10), 2)


_ICONS = [_fight, _act, _item, _mercy]
_icon_cache: dict[tuple, pygame.Surface] = {}


def button_icon(index: int, tint: tuple) -> pygame.Surface:
    """Ikona k tlacitku podle poradi v BUTTONS, v dane barve."""
    key = (index, tuple(tint))
    if key not in _icon_cache:
        small = pygame.Surface((ICON_PX, ICON_PX), pygame.SRCALPHA)
        _ICONS[index](small, tint)
        size = ICON_PX * ICON_SCALE
        _icon_cache[key] = pygame.transform.scale(small, (size, size))
    return _icon_cache[key]


# --- cislo poskozeni ------------------------------------------------------
class FloatingText:
    """Cislo, ktere vyskoci nad nepritele, chvili zustane a zmizi."""

    def __init__(self, text: str, x: int, y: int, tint: tuple, life: int = 60):
        self.text, self.x, self.y, self.tint = text, x, y, tint
        self.life, self.age = life, 0

    def update(self) -> None:
        self.age += 1

    @property
    def done(self) -> bool:
        return self.age >= self.life

    def draw(self, surface: pygame.Surface, font) -> None:
        rise = min(self.age, 14) * 1.6                # vyskoci a zustane stat
        image = font.render(self.text, self.tint)
        fade = min(1.0, (self.life - self.age) / 15)  # poslednich 15 snimku mizi
        if fade < 1.0:
            image = image.copy()
            image.set_alpha(int(255 * max(0.0, fade)))
        surface.blit(image, (self.x - image.get_width() // 2, int(self.y - rise)))


# --- seknuti --------------------------------------------------------------
def draw_slash(surface: pygame.Surface, center: tuple, progress: float) -> None:
    """Tri sikme zablesky pres nepritele; progress 0 az 1."""
    cx, cy = center
    p = max(0.0, min(1.0, progress))
    for shift, shade in ((-26, (255, 255, 255)), (0, YELLOW), (26, (255, 255, 255))):
        start = (cx - 60 + shift, cy - 90)
        goal = (cx + 60 + shift, cy + 90)
        end = (int(start[0] + (goal[0] - start[0]) * p), int(start[1] + (goal[1] - start[1]) * p))
        pygame.draw.line(surface, shade, start, end, 6)


# --- rozpad nepritele -----------------------------------------------------
class Disintegrate:
    """Obrazek se rozpadne po svislych prouzcich: kazdy zacne mizet v jinou
    chvili, vzlitne a vybledne. Zleva doprava jako prach."""

    STRIP = 4
    SPREAD = 40               # snimku mezi prvnim a poslednim prouzkem
    FADE = 40                 # za jak dlouho jeden prouzek zmizi

    def __init__(self, image: pygame.Surface, pos: tuple, seed: int = 0):
        self.pos = pos
        self.t = 0
        rnd = random.Random(seed)
        width, height = image.get_size()
        self.width = width
        self.parts = []
        for x in range(0, width, self.STRIP):
            part = image.subsurface(pygame.Rect(x, 0, min(self.STRIP, width - x), height)).copy()
            self.parts.append((x, part, rnd.uniform(-1.0, 1.0), rnd.uniform(0.7, 1.3)))

    def update(self) -> None:
        self.t += 1

    @property
    def done(self) -> bool:
        return self.t > self.SPREAD + self.FADE * 1.4

    def draw(self, surface: pygame.Surface) -> None:
        ox, oy = self.pos
        for x, part, drift, speed in self.parts:
            delay = x / max(1, self.width) * self.SPREAD
            p = (self.t - delay) / self.FADE * speed
            if p >= 1.0:
                continue
            if p <= 0.0:
                surface.blit(part, (ox + x, oy))
                continue
            part.set_alpha(int(255 * (1.0 - p)))
            surface.blit(part, (int(ox + x + drift * 28 * p), int(oy - 36 * p)))

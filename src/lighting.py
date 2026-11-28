"""Osvetleni sceny.

Princip je stejny jako v Hollow Knightu: cela scena se ztmavi jednou vrstvou
a do ni se pak "vykousnou" svetla. Bez toho vypada vsechno stejne nasvicene
a plocha.

    1. tmava vrstva pres celou obrazovku
    2. kazde svetlo z ni radialnim prechodem ubere (BLEND_RGBA_SUB)
    3. vrstva se polozi na scenu
    4. navrch jde jeste teply zavoj kolem svetel (BLEND_RGB_ADD)

Pozor na jednu vec: pri BLEND_RGB_ADD se alfa ignoruje, scita se cela barva.
Sila zare se proto musi zapocitat uz do RGB (viz `_glow_sprite`), jinak
kazde svetlo vysviti obraz do bila.

Radialni prechody se pocitaji jednou a drzi se v cache - kreslit je kazdy
snimek by bylo zbytecne drahe.
"""

import math

import pygame

_hole_cache: dict[tuple, pygame.Surface] = {}
_glow_cache: dict[tuple, pygame.Surface] = {}

# Prechod se kresli v male predloze a teprve pak se hladce zvetsi. Kdyby se
# kruhy kreslily rovnou v cilove velikosti, byly by v zari videt prstence -
# pygame kresli kruhy bez vyhlazeni a kazdy krok alfy udela viditelny schod.
STEPS = 44
SOURCE = 96


def _hole_sprite(radius: int, power: float) -> pygame.Surface:
    """Kotouc, ktery se odecita od tmy.

    RGB musi byt predvynasobene alfou: BLEND_RGBA_SUB odecita i barevne
    kanaly, takze bily kotouc by i tam, kde uz je alfa nulova, srazil barvu
    tmy na cernou - kolem kazdeho svetla by byl videt ostry kruh.
    """
    key = (radius, round(power, 2))
    cached = _hole_cache.get(key)
    if cached is not None:
        return cached

    small = pygame.Surface((SOURCE, SOURCE), pygame.SRCALPHA)
    mid = SOURCE // 2
    for i in range(STEPS, 0, -1):
        t = i / STEPS
        alpha = int(255 * (1 - t) ** power)
        if alpha <= 0:
            continue
        pygame.draw.circle(small, (alpha, alpha, alpha, alpha), (mid, mid), max(1, int(mid * t)))

    size = radius * 2
    surface = pygame.transform.smoothscale(small, (size, size))
    _hole_cache[key] = surface
    return surface


def _glow_sprite(radius: int, tint: tuple[int, int, int], strength: float) -> pygame.Surface:
    """Barevny kotouc na cerne - pricita se. Sila uz je zapocitana v RGB."""
    key = (radius, tint, round(strength, 2))
    cached = _glow_cache.get(key)
    if cached is not None:
        return cached

    small = pygame.Surface((SOURCE, SOURCE))
    small.fill((0, 0, 0))
    mid = SOURCE // 2
    for i in range(STEPS, 0, -1):
        t = i / STEPS
        level = strength * (1 - t) ** 2.4
        shade = (int(tint[0] * level), int(tint[1] * level), int(tint[2] * level))
        if max(shade) <= 0:
            continue
        pygame.draw.circle(small, shade, (mid, mid), max(1, int(mid * t)))

    size = radius * 2
    surface = pygame.transform.smoothscale(small, (size, size))
    _glow_cache[key] = surface
    return surface


class Light:
    """Jedno svetlo. `flicker` rozkmita jas, aby lucerny nebyly mrtve."""

    __slots__ = ("x", "y", "radius", "tint", "flicker", "phase", "strength")

    def __init__(
        self,
        x: int,
        y: int,
        radius: int,
        tint: tuple[int, int, int] = (255, 232, 180),
        flicker: float = 0.0,
        strength: float = 1.0,
    ):
        self.x = x
        self.y = y
        self.radius = radius
        self.tint = tint
        self.flicker = flicker
        self.phase = (x * 0.7 + y * 1.3) % math.tau
        self.strength = strength

    def level(self, time: int) -> float:
        if not self.flicker:
            return self.strength
        wobble = math.sin(time * 0.09 + self.phase) * 0.6 + math.sin(time * 0.21 + self.phase) * 0.4
        return max(0.3, self.strength * (1.0 + self.flicker * wobble))


class LightScene:
    """Sbira svetla za snimek a slozi z nich vrstvu tmy a zare."""

    def __init__(self, darkness: int = 118, ambient: tuple[int, int, int] = (10, 16, 40)):
        self.darkness = darkness
        self.ambient = ambient
        self.lights: list[Light] = []
        # vrstvy se drzi mezi snimky; alokovat dve plnoplosne plochy kazdy
        # snimek stalo vic nez samotne kresleni svetel
        self._shadow: pygame.Surface | None = None
        self._glow: pygame.Surface | None = None

    def _layers(self, size) -> tuple[pygame.Surface, pygame.Surface]:
        if self._shadow is None or self._shadow.get_size() != size:
            self._shadow = pygame.Surface(size, pygame.SRCALPHA)
            self._glow = pygame.Surface(size)
        return self._shadow, self._glow

    def add(self, light: Light) -> None:
        self.lights.append(light)

    def clear(self) -> None:
        self.lights.clear()

    def render(self, surface: pygame.Surface, time: int) -> None:
        """Polozi na scenu tmu se svetly a pak teplou zari."""
        shadow, glow = self._layers(surface.get_size())
        shadow.fill((*self.ambient, self.darkness))
        glow.fill((0, 0, 0))

        for light in self.lights:
            strength = light.level(time)
            radius = max(4, int(light.radius))

            # 1) ubrat tmu - mekky prechod, at neni videt hrana kotouce
            hole = _hole_sprite(radius, 2.3)
            if strength < 0.99:
                hole = hole.copy()
                hole.set_alpha(int(255 * min(1.0, strength)))
            shadow.blit(
                hole,
                (light.x - radius, light.y - radius),
                special_flags=pygame.BLEND_RGBA_SUB,
            )

            # 2) teple jadro; sila je zapocitana primo v barve
            warm_radius = max(3, int(radius * 0.55))
            warm = _glow_sprite(warm_radius, light.tint, 0.30 * min(1.5, strength))
            glow.blit(
                warm,
                (light.x - warm_radius, light.y - warm_radius),
                special_flags=pygame.BLEND_RGB_ADD,
            )

        surface.blit(shadow, (0, 0))
        surface.blit(glow, (0, 0), special_flags=pygame.BLEND_RGB_ADD)


_ray_cache: dict[tuple, pygame.Surface] = {}


def _ray_layer(size) -> pygame.Surface:
    """Vrstva pro paprsky - drzi se mezi snimky, jen se vycisti."""
    layer = _ray_cache.get(size)
    if layer is None:
        layer = pygame.Surface(size, pygame.SRCALPHA)
        _ray_cache[size] = layer
    layer.fill((0, 0, 0, 0))
    return layer


def draw_god_rays(
    surface: pygame.Surface,
    time: int,
    drift: int,
    top: int,
    tint: tuple[int, int, int],
    count: int = 4,
    reach: int = 560,
) -> None:
    """Sikme pruhy svetla shora. Dychaji, aby scena nebyla ztuhla.

    Kresli se pruhledne, ne pricitanim - pricteni cele barvy by z pruhu
    udelalo bile pasy pres pul obrazovky.
    """
    width = surface.get_width()
    layer = _ray_layer(surface.get_size())

    for i in range(count):
        breath = 0.5 + 0.5 * math.sin(time * 0.008 + i * 1.7)
        x = (i * 340 - drift) % (width + 680) - 340
        beam = 46 + int(22 * breath)
        slant = 150
        alpha = int(9 + 9 * breath)
        points = [
            (x, top),
            (x + beam, top),
            (x + beam + slant, top + reach),
            (x + slant, top + reach),
        ]
        pygame.draw.polygon(layer, (*tint, alpha), points)

    surface.blit(layer, (0, 0))

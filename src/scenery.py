"""Native-resolution surface art and ambient particles for the three regions."""

import math
import json
from pathlib import Path
from functools import lru_cache

import pygame

from src import art


BANK_DECK = 8
PLANTS = {
    "grove": ("plant_01", "plant_02", "plant_03", "plant_04"),
    "cave": ("plant_05", "plant_06", "plant_07", "plant_08"),
    "ruin": ("plant_09", "plant_10", "plant_11", "plant_12"),
}
MOTES = {"grove": "leaf", "cave": "dust", "ruin": "ember"}

# Natural ground cover. Green for woods, cool lichen in caves and muted
# plants among the ruined stones. Violet keeps its own magical grass.
TURF_PALETTES = {
    "grove": ((62, 94, 58), (100, 135, 74), (143, 160, 95)),
    "cave": ((53, 83, 86), (82, 117, 116), (112, 141, 137)),
    "mist_well": ((54, 90, 104), (82, 130, 144), (134, 166, 170)),
    "amber_quarry": ((91, 85, 65), (133, 127, 89), (168, 150, 105)),
    "ruin": ((74, 79, 72), (107, 112, 98), (139, 144, 114)),
    "violet": ((75, 52, 85), (118, 81, 130), (163, 111, 162)),
    "bell_pass": ((60, 57, 75), (105, 96, 119), (151, 130, 151)),
}


def turf_tufts(band, rng, region):
    """Small native-resolution blade clusters that read as a turf layer.

    The old 265x24 bank has only occasional 2px sprouts. We paint several
    taller clusters within its existing transparent top eight pixels, so
    actors stand on green/mossy ground without introducing new colliders.
    """
    colors = TURF_PALETTES.get(region, TURF_PALETTES[family(region)])
    density = (25, 38) if region in ("grove", "violet") else (35, 52)
    x = rng.randrange(8, 21)
    width = band.get_width()
    while x < width - 5:
        span = rng.choice((5, 7, 9, 11))
        base = rng.choice((10, 11, 12))
        height = rng.randrange(5, 10) if region in ("grove", "violet") else rng.randrange(3, 8)
        darker, mid, glow = colors
        pygame.draw.line(band, darker, (x-span//2, base), (x, base-1), 2)
        pygame.draw.line(band, mid, (x, base), (x-1, base-height), 1)
        pygame.draw.line(band, mid, (x+1, base), (x+3, base-height+2), 1)
        if rng.randrange(4) != 0:
            pygame.draw.line(band, glow, (x-2, base-1), (x-4, base-height+2), 1)
        x += rng.randint(*density)
    return band


BIOMES = Path(art.ASSET_DIR) / "biomes"
FAMILIES = {}
LEVEL_BIOMES = {}
for descriptor in sorted(BIOMES.glob("*/biome.json")):
    definition = json.loads(descriptor.read_text(encoding="utf-8"))
    name = descriptor.parent.name
    FAMILIES[name] = definition["family"]
    for level in definition["levels"]:
        if level in LEVEL_BIOMES:
            raise ValueError(f"Level {level} has two biomes")
        LEVEL_BIOMES[level] = name


def biome(index):
    return LEVEL_BIOMES.get(index, "cave")


def family(name):
    return FAMILIES[name]


@lru_cache(maxsize=None)
def tile_image(region, name):
    folder = region if (BIOMES / region / (name + ".png")).is_file() else family(region)
    return art.load(f"biomes/{folder}/{name}.png")


@lru_cache(maxsize=None)
def crumble_images(region):
    paths = sorted((BIOMES / region / "crumble").glob("*.png"))
    if not paths:
        paths = sorted((BIOMES / family(region) / "crumble").glob("*.png"))
    return tuple(art.load(path.relative_to(art.ASSET_DIR).as_posix()) for path in paths)


def image(name):
    return art.load(f"scenery/{name}.png")


def bank(width, rng, region):
    """Stamp a continuous turf cap; row BANK_DECK is the physical floor."""
    strip = tile_image(region, "bank")
    band = pygame.Surface((width, strip.get_height()), pygame.SRCALPHA)
    step = strip.get_width()
    pos = -rng.randrange(step)
    reversed_strip = pygame.transform.flip(strip, True, False)
    flip = bool(rng.getrandbits(1))
    while pos < width:
        band.blit(reversed_strip if flip else strip, (pos, 0))
        pos += step
        flip = not flip
    return turf_tufts(band, rng, region)


MOTE_COLORS = {"grove": (140, 134, 78), "cave": (126, 130, 147), "ruin": (170, 112, 85)}


def draw_motes(surface, camera, clock, index):
    """Wind carries leaves, dust or embers through the open air behind the terrain."""
    region = family(biome(index))
    mote = image("mote_" + MOTES[region])
    cam_x, cam_y = int(camera.x), int(camera.y)
    w, h = surface.get_size()
    for col in range(cam_x // 128 - 1, (cam_x + w) // 128 + 1):
        for row in range(cam_y // 96 - 1, (cam_y + h) // 96 + 1):
            seed = (col * 4831 + row * 7321 + index * 331) % 997
            t = (clock + seed) % 220
            if t < 22 or t >= 188 or seed % 3 == 0:
                continue
            x = col * 128 + seed % 68 + t // 5 - cam_x
            y = row * 96 + seed % 59 - cam_y
            if region == "grove":
                y += t // 6 + round(4 * math.sin((t + seed) / 21))
            else:
                y -= t // 8
                x += round(3 * math.sin((t + seed) / 24))
            if 32 <= t <= 177:
                surface.blit(mote, (x, y))
            else:
                surface.fill(MOTE_COLORS[region], (x, y, 1, 1))

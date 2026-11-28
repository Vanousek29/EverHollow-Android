"""Native-size artwork for Březový háj. Coordinates here are world pixels."""

import math
import random

import pygame

from src import art, scenery
from src.settings import TILE_SIZE


DECK = scenery.BANK_DECK


def _stone_fill(surface, region="grove"):
    tile = scenery.tile_image(region, "stone")
    if tile is None:
        surface.fill((66, 54, 59))
        return
    w, h = tile.get_size()
    for y in range(0, surface.get_height(), h):
        for x in range(0, surface.get_width(), w):
            surface.blit(tile, (x, y))


def ground(level, cells, mask, top_runs):
    surface = pygame.Surface(mask.get_size(), pygame.SRCALPHA)
    region = scenery.biome(level.index)
    _stone_fill(surface, region)
    surface.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    # Let the stone recede below each exposed bank without visible tile-row bands.
    ramp = pygame.Surface((1, level.pixel_height), pygame.SRCALPHA)
    for y in range(ramp.get_height()):
        ramp.set_at((0, y), (24, 26, 38, min(93, max(0, y - 12) // 2)))
    depths = {}
    for col, row in cells:
        if (col, row - 1) in cells:
            continue
        end = row + 1
        while (col, end) in cells:
            end += 1
        h = (end - row) * TILE_SIZE
        if h not in depths:
            depths[h] = pygame.transform.scale(
                ramp.subsurface((0, 0, 1, h)), (TILE_SIZE, h)
            )
        surface.blit(depths[h], (col * TILE_SIZE, row * TILE_SIZE))
    for col, row in cells:
        x, y = col * TILE_SIZE, row * TILE_SIZE
        if (col - 1, row) not in cells:
            pygame.draw.rect(surface, (57, 51, 56), (x, y, 2, TILE_SIZE))
        if (col + 1, row) not in cells:
            pygame.draw.rect(
                surface, (40, 38, 46), (x + TILE_SIZE - 2, y, 2, TILE_SIZE)
            )
        if (col, row + 1) not in cells:
            pygame.draw.rect(
                surface, (40, 37, 43), (x, y + TILE_SIZE - 2, TILE_SIZE, 2)
            )
    rng = random.Random(level.index * 7919)
    front = []
    sprigs = [scenery.image(name) for name in scenery.PLANTS["grove"]]
    for row, col, length in top_runs:
        x, y, width = col * TILE_SIZE, row * TILE_SIZE, length * TILE_SIZE
        band = scenery.bank(width, rng, region)
        surface.blit(band, (x, y - DECK))
        front.append((x, y - DECK, band.subsurface((0, 0, width, DECK + 2)).copy()))
        px = rng.randint(10, 31)
        while px < width - 6:
            sprig = rng.choice(sprigs)
            if sprig is not None:
                if rng.getrandbits(1):
                    sprig = pygame.transform.flip(sprig, True, False)
                box = sprig.get_rect(midbottom=(x + px, y))
                if box.collidelist(level.scenery_barriers) < 0:
                    surface.blit(sprig, box.move(0, 1))
            px += rng.randint(105, 165)
    return surface, front


def island(width, seed, region="grove"):
    rng = random.Random(seed)
    h = 23 + min(11, width // 12)
    image = pygame.Surface((width, h), pygame.SRCALPHA)
    _stone_fill(image, region)
    shape = pygame.Surface(image.get_size(), pygame.SRCALPHA)
    edge = [(2, DECK + 1), (width - 3, DECK + 1), (width - 1, DECK + 5)]
    for x in range(width - 2, 1, -4):
        t = x / width
        y = (
            DECK
            + 8
            + round((h - DECK - 10) * math.sin(math.pi * t) ** 0.7)
            + rng.randint(-2, 2)
        )
        edge.append((x, min(h - 1, y)))
    pygame.draw.polygon(shape, (255, 255, 255), edge)
    image.blit(shape, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    image.blit(scenery.bank(width, rng, region), (0, 0))
    # Keep the grass tips while cutting the floating stone into a tapered silhouette.
    pygame.draw.rect(shape, (255, 255, 255), (2, 0, width - 4, DECK + 2))
    image.blit(shape, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    return image


def _tree(variant, height, layer, mirror):
    key = f"grove:tree:{variant}:{height}:{layer}:{mirror}"
    tree = art.cached(key)
    if tree is None:
        source = scenery.image("birch") if variant == 2 else art.load(f"grove/birch_{variant}.png")
        if source is None:
            return None
        size = (
            max(1, round(source.get_width() * height / source.get_height())),
            height,
        )
        tree = pygame.transform.scale(source, size)
        if mirror:
            tree = pygame.transform.flip(tree, True, False)
        # Distance compresses the palette, including the pale bark. Each trunk stays solid.
        gain, haze = ((80, (94, 116, 123)), (143, (50, 66, 69)), (226, (14, 19, 21)))[
            layer
        ]
        tree.fill((gain, gain, gain), special_flags=pygame.BLEND_RGB_MULT)
        tree.fill(haze, special_flags=pygame.BLEND_RGB_ADD)
        art.store(key, tree)
    return tree


def forest(surface):
    width, height = surface.get_size()
    rng = random.Random(2741)
    # Low-contrast bands of morning cloud, built on the same grid as the canopy.
    for x in range(-70, width, 138):
        base = rng.randrange(height // 12, height // 3)
        start = x + rng.randrange(44)
        for offset, rise, length in (
            (0, 0, 48),
            (13, -3, 53),
            (28, -8, 32),
            (51, -4, 37),
        ):
            rect = (start + offset, base + rise, length, 6 - rise)
            pygame.draw.ellipse(surface, (124, 145, 158), rect)
        pygame.draw.line(
            surface, (134, 152, 163), (start + 18, base + 5), (start + 69, base + 5), 2
        )
    banks = [(126, 149, 153), (100, 129, 129), (75, 105, 101)]
    for layer, tone in enumerate(banks):

        def ridge(x):
            wave = 9 * math.sin(x / 105 + layer) + 12 * math.sin(x / 249 - layer)
            return round((height * (0.50 + 0.116 * layer) + wave) / 2) * 2

        points = [(x, ridge(x)) for x in range(0, width + 12, 12)]
        pygame.draw.polygon(surface, tone, [*points, (width, height), (0, height)])
        x = rng.randint(-60, -18)
        while x < width + 65:
            tree = _tree(
                rng.randrange(1, 4),
                rng.choice(((55, 67, 78), (80, 99, 110), (104, 128, 148))[layer]),
                layer,
                bool(rng.getrandbits(1)),
            )
            base = ridge(x) + rng.randrange(2, 12)
            if tree is not None:
                surface.blit(tree, tree.get_rect(midbottom=(x, base)))
            x += rng.randint(42 + 12 * layer, 83 + 22 * layer)
        # Quiet shadow banks follow the slope beneath the trunks.
        for x in range(0, width, 13):
            y = ridge(x) + rng.randint(10, 31)
            tint = tuple(max(0, v - 5) for v in tone)
            pygame.draw.line(surface, tint, (x, y), (x + rng.randint(4, 13), y))

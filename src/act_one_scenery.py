"""Scenery for the first act, painted once when the map loads."""

import math
import random

import pygame

from src import art


def _stamp(surface, path, x, base, height, tint, opacity, *, flip=False):
    source = art.grounded(path)
    if source is None:
        return
    width = max(1, round(source.get_width() * height / source.get_height()))
    image = pygame.transform.scale(source, (width, height))
    if flip:
        image = pygame.transform.flip(image, True, False)
    image.fill(tint, special_flags=pygame.BLEND_RGB_MULT)
    image.set_alpha(opacity)
    surface.blit(image, image.get_rect(midbottom=(x, base)))


def _ridge(x, height, layer):
    wave = 14 * math.sin(x / 88 + layer) + 17 * math.sin(x / 225 + layer)
    return int(height * (0.46 + 0.12 * layer) + wave) // 2 * 2


def _birch_tree(path):
    """Keep the original foliage and bark shading, with a pale, marked trunk."""
    key = "birch:" + path
    image = art.cached(key)
    if image is not None:
        return image
    source = art.grounded(path)
    if source is None:
        return None
    image = source.copy()
    w, h = image.get_size()
    for y in range(h // 4, h):
        for x in range(w):
            r, g, b, a = image.get_at((x, y))
            if a and r > g * 1.08 and g > b * 0.90:
                shade = min(205, 54 + r)
                if (y + (x // 4) % 2) % 9 < 2 and (x // 5 + y // 9) % 3:
                    shade = max(42, shade - 57)
                image.set_at((x, y), (shade + 8, shade + 9, shade, a))
    art.store(key, image)
    return image


def forest(surface, index):
    """Paint the distant tree line, stream, and nearer bank in depth order."""
    width, height = surface.get_size()
    rng = random.Random(1000 + index)
    birches = index == 2
    banks = {1: ((105, 142, 149), (76, 120, 113), (52, 92, 80)),
             2: ((120, 141, 155), (89, 118, 123), (69, 93, 96)),
             6: ((154, 127, 131), (125, 103, 98), (90, 79, 73))}[index]
    for layer, color in enumerate(banks):
        points = [(x, _ridge(x, height, layer)) for x in range(0, width + 8, 8)]
        pygame.draw.polygon(surface, color, [*points, (width, height), (0, height)])
        # Beyond the bank the ground falls away into mist; preserve its texture
        # with small clumps of the game's original grass, flowers and stones.
        for _ in range(width // 7):
            x = rng.randrange(width)
            base = _ridge(x, height, layer) + rng.randrange(3, 65)
            path = rng.choice(("decorations_props/decorations_props_12.png",
                               "decorations_props/decorations_props_16.png",
                               "tiles_environment/tiles_environment_43.png"))
            _stamp(surface, path, x, base, rng.randint(5, 15), (175, 201, 185), 75)
        x = -25
        while x < width + 70:
            base = _ridge(x, height, layer) + rng.randint(3, 16)
            h = rng.randint(34, 75) + 34 * layer
            path = rng.choice((art.BIG_TREE, "scenery/birch.png", "decor_extra/decor_extra_05.png"))
            if birches:
                tree = _birch_tree(path)
                if tree is not None:
                    size = (max(8, int(h * rng.uniform(0.28, 0.46))), h)
                    shown = pygame.transform.scale(tree, size)
                    shown.set_alpha(140 + layer * 40)
                    surface.blit(shown, shown.get_rect(midbottom=(x, base)))
            else:
                _stamp(surface, path, x, base, h, (184, 214, 181), 118 + 40 * layer,
                       flip=bool(rng.randrange(2)))
            x += rng.choice((21, 39, 56, 75, 92)) + 12 * layer
        if layer == 1 and index == 1:
            edge = [(x, _ridge(x, height, 1) + 18) for x in range(0, width + 8, 8)]
            pygame.draw.polygon(surface, (81, 137, 146),
                                edge + [(x, y + 10) for x, y in reversed(edge)])
            for x in range(0, width, 18):
                y = _ridge(x, height, 1) + rng.randint(20, 25)
                pygame.draw.line(surface, (132, 173, 169), (x, y), (x + rng.randint(3, 8), y))


def underground(surface, index):
    """Use the game's cave art for depth cues unique to each underground map."""
    width, height = surface.get_size()
    rng = random.Random(2000 + index)
    paths, stride, heights, tint = {
        3: (("scenery/crystals.png", "decorations_props/decorations_props_03.png"),
            130, (104, 180), (139, 166, 196)),
        4: ((art.WATERFALL, *art.WATERFALLS), 252, (195, 340), (150, 215, 221)),
        5: (("tiles_environment/tiles_environment_53.png",), 144, (135, 174), (231, 176, 116)),
        7: ((art.RUIN_ARCH, *art.RUIN_PILLARS), 151, (132, 220), (193, 168, 183)),
    }[index]
    for x in range(0, width + stride, stride):
        x += rng.randrange(stride // 3)
        base = _ridge(x, height, 2) + rng.randrange(24)
        _stamp(surface, rng.choice(paths), x, base, rng.randint(*heights),
               tint, 130, flip=bool(rng.randrange(2)))


def market_stall():
    """Barnaby's striped awning borrows the timber and brass colors of the lamps."""
    w, h = 146, 106
    surface = pygame.Surface((w, h), pygame.SRCALPHA)
    dark, wood, light = (53, 41, 53), (95, 64, 58), (145, 100, 75)
    for x in (9, w - 14):
        pygame.draw.rect(surface, dark, (x, 16, 8, h - 16))
        pygame.draw.rect(surface, wood, (x + 1, 18, 5, h - 18))
        pygame.draw.line(surface, light, (x + 1, 19), (x + 1, h - 2))
    pygame.draw.line(surface, wood, (14, 53), (42, 24), 4)
    pygame.draw.line(surface, wood, (w - 12, 52), (w - 41, 25), 4)
    for i, x in enumerate(range(0, w - 2, 16)):
        base = ((129, 71, 80), (168, 132, 99))[i % 2]
        hem = ((96, 56, 72), (128, 96, 80))[i % 2]
        pygame.draw.polygon(surface, base, [(x + 8, 5), (x + 24, 5), (x + 16, 25), (x, 25)])
        pygame.draw.polygon(surface, hem, [(x, 25), (x + 16, 25), (x + 15, 31),
                                          (x + 8, 35), (x + 1, 31)])
    pygame.draw.line(surface, wood, (8, 4), (w - 1, 4), 3)
    return surface

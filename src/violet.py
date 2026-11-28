"""Magical Forest, the current final chapter."""

import math
from functools import lru_cache
from pathlib import Path

import pygame

from src import art, assets
from src.settings import TILE_SIZE

LEVEL = 102
CAUSEWAY = 103
GATEHOUSE = 104
BELL_PASS = 105   # after the Slime Trio gatehouse; castle interior follows later
MAPS = (LEVEL, CAUSEWAY, GATEHOUSE, BELL_PASS)
KEY_NAME = "Astrální pečeť"
CLEARING = -2  # The safe return point after the trio hands back the key.
INTRO, WITH_KEY, DUEL, RECONCILE, COMPLETE = (
    "arrival",
    "with_key",
    "duel",
    "reconcile",
    "complete",
)
STAGES = (INTRO, WITH_KEY, DUEL, RECONCILE, COMPLETE)
MUSIC = Path(art.ASSET_DIR) / "sounds" / "SlimeTrio"
FACES = ("idle", "laugh", "shock", "scared", "cry", "guard")


def play_theme(filename, *, loops, fade_in_ms):
    try:
        assets.play_music(str(MUSIC / filename), loops=loops, fade_in_ms=fade_in_ms)
    except (pygame.error, OSError) as error:
        import sys

        print(f"[Slime Trio] {filename}: {error}", file=sys.stderr)


def next_level(index):
    return {21: LEVEL, LEVEL: CAUSEWAY, CAUSEWAY: GATEHOUSE,
            GATEHOUSE: BELL_PASS}.get(
        index, index + 1
    )


@lru_cache(None)
def image(name):
    return art.load(f"biomes/violet/{name}.png")


@lru_cache(None)
def face(orange, mood, direction):
    strip = image("orange" if orange else "navy")
    sprite = strip.subsurface((FACES.index(mood) * 32, 0, 32, 24))
    return sprite if direction > 0 else pygame.transform.flip(sprite, True, False)


def key(surface, x, y, monochrome=False):
    x, y = round(x), round(y)
    edge = (255, 255, 255) if monochrome else (213, 193, 255)
    gem = (0, 0, 0) if monochrome else (126, 77, 199)
    pygame.draw.line(surface, edge, (x - 9, y + 6), (x + 4, y - 4), 2)
    pygame.draw.line(surface, edge, (x - 7, y + 5), (x - 4, y + 8), 2)
    points = [(x + 6, y - 12), (x + 9, y - 7), (x + 14, y - 5),
              (x + 9, y - 3), (x + 6, y + 2), (x + 3, y - 3), (x - 1, y - 5), (x + 3, y - 7)]
    pygame.draw.polygon(surface, gem, points)
    pygame.draw.polygon(surface, edge, points, 1)
    surface.set_at((x + 6, y - 5), edge)



def draw_slime(
    surface,
    index,
    x,
    base,
    time,
    *,
    mood="idle",
    direction=1,
    motion="idle",
    scale=1.0,
    carries=False,
    grounded=True,
    key_offset=None,
):
    phase = time * (11 if motion == "run" else 4) + index * 1.6
    arc = abs(math.sin(phase))
    lift = arc * (13 if motion == "run" else 1)
    stretch = (arc - 0.5) * (0.29 if motion == "run" else 0.07)
    if motion == "slide":
        stretch, lift = -0.22, 0
    if mood == "cry":
        stretch, lift = -0.27 + 0.03 * math.sin(phase * 3), 0
    w, h = round(30 * scale * (1 - stretch * 0.6)), round(23 * scale * (1 + stretch))
    x, base = round(x), round(base)
    if grounded:
        pygame.draw.ellipse(surface, (44, 29, 52), (x - w // 2, base - 3, w, 5))
    rect = pygame.Rect(0, 0, w, h)
    rect.midbottom = (x, base - round(lift))
    surface.blit(
        pygame.transform.scale(face(index == 0, mood, direction), rect.size), rect
    )
    if mood == "cry":
        drop = round((time * 13) % max(4, h // 3))
        pygame.draw.circle(
            surface,
            (141, 221, 229),
            (x + direction * w // 6, rect.centery + drop),
            max(1, w // 26),
        )
    if carries:
        offset = direction * (w // 2 - 1) if key_offset is None else key_offset
        key(surface, x + offset, rect.centery - 2)
    return rect


def decorate(level, surface, top_runs, bottom_runs, rng):
    props = ("caps", "flowers", "stone_prop", "bush", "roots")
    for row, start, length in top_runs:
        ground = row * TILE_SIZE
        # Grass is now continuous; leave large quiet gaps between mushrooms
        # and stones instead of scattering a prop every other tile.
        last_x = -10000
        for col in range(start + 2, start + length - 1, 5):
            if rng.random() < 0.22:
                continue
            x = col * TILE_SIZE + rng.randrange(-10, 12)
            if x - last_x < 120:
                continue
            stamp = image(rng.choice(props))
            rect = stamp.get_rect(midbottom=(x, ground + 1))
            if rect.move(0, -2).collidelist(level.scenery_barriers) < 0:
                surface.blit(stamp, rect)
                last_x = x
    for row, start, length in bottom_runs:
        if length >= 2:
            surface.blit(
                image("vine"), (start * TILE_SIZE + 5, (row + 1) * TILE_SIZE - 2)
            )


def woods(surface, camera_x, floor, clock):
    """Middle-distance grove, independent of the far panorama and collision plane."""
    w, h = surface.get_size()
    offset = int(camera_x * 0.63)
    for i in range(offset // 222 - 1, (offset + w) // 222 + 2):
        tree = image(f"tree_{1 + i % 2}")
        px = i * 222 - offset + int(31 * math.sin(i * 7.1))
        # The original silhouettes have asymmetric roots, to the right of
        # their image centre. Plant them on a shared ground plane and add a
        # subdued contact shadow so their trunks do not look suspended.
        tree_foot = floor + 20
        pygame.draw.ellipse(surface, (47, 31, 61),
                            (round(px + 38 - 49), tree_foot - 7, 98, 11))
        surface.blit(tree, tree.get_rect(midbottom=(px, tree_foot)))
    for i in range(22):
        x = (i * 89 - offset * 0.76 + 12 * math.sin(clock * 0.016 + i)) % (w + 40) - 20
        y = floor - 25 - (i * 47) % 165 + 7 * math.sin(clock * 0.024 + i)
        if math.sin(clock * 0.034 + i * 4) > -0.35:
            c = (133, 223, 203) if i % 4 else (246, 182, 111)
            surface.fill(c, (round(x), round(y), 2, 2))
            if i % 5 == 0:
                surface.fill(c, (round(x) - 1, round(y) + 1, 4, 1))

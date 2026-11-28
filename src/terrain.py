"""Vypeceni terenu levelu do jedne velke vrstvy.

Drive se kazda dlazdice kreslila zvlast, takze byla v zemi videt mrizka
32x32 - kazdy blok mel vlastni okraj i vlastni kus textury. Tady se misto
toho slozi cely teren najednou:

    1. z mapy vznikne maska pevnych dlazdic
    2. maska se vyplni velkou skalni texturou (128 px misto 32) - opakovani
       uz neni na prvni pohled poznat
    3. po odkrytych hornich hranach se potahne souvisly travnaty pruh
    4. silueta dostane tmavy lem a vnitrek se ztmavi smerem do hloubky
    5. na hrany se rozsazi trsy, kameny a visici liany

Vysledkem je jeden obrazek velikosti levelu, ktery se za behu jen posouva.

K nemu vznikne jeste **predni pruh travy**: horni okraj kazdeho travnateho
pruhu se kresli podruhe, az po vsech vecech a po hraci. Lucerny, truhly,
postavy i hrac tak maji paty v trave, misto aby stali na jeji spicce.
"""

import random

import pygame

from src import art, birch_grove, scenery, violet
from src.settings import TILE_SIZE, color

RIM = 3                  # tloustka tmaveho lemu siluety
GRASS_LIFT = scenery.BANK_DECK           # o kolik trci travnaty pruh nad horni hranu dlazdice
BOULDER_SINK = 6         # o kolik je balvan zaboreny v trave
FRONT_DEPTH = 4          # kolik pixelu travy pod hranou jde jeste pred veci


def _runs(cells: set, cols: int, rows: int, direction: int) -> list[tuple[int, int, int]]:
    """Souvisle vodorovne useky odkrytych hran. direction -1 = horni, 1 = spodni."""
    found = []
    for row in range(rows):
        start = None
        for col in range(cols + 1):
            # za okrajem mapy je skala - nahore tam neroste trava a dole
            # pod mapou nevisi koreny, ktere by stejne nikdo nevidel
            exposed = (
                col < cols
                and (col, row) in cells
                and (col, row + direction) not in cells
                and 0 <= row + direction < rows
            )
            if exposed and start is None:
                start = col
            elif not exposed and start is not None:
                found.append((row, start, col - start))
                start = None
    return found


def build(level) -> tuple[pygame.Surface, list[tuple[int, int, pygame.Surface]]]:
    """Slozi teren celeho levelu do jedne vrstvy s pruhlednym pozadim.

    Vraci (teren, predni pruhy travy). Pruhy jsou (x, y, obrazek) ve svete
    a kresli se az po vsem, co na zemi stoji.
    """
    width_px = level.pixel_width
    height_px = level.pixel_height
    cells = {(rect.x // TILE_SIZE, rect.y // TILE_SIZE) for rect, _grass, _hang in level.tiles}
    cols = width_px // TILE_SIZE
    rows = height_px // TILE_SIZE

    surface = pygame.Surface((width_px, height_px), pygame.SRCALPHA)

    # --- 1. maska pevne hmoty ---
    mask = pygame.Surface((width_px, height_px), pygame.SRCALPHA)
    for col, row in cells:
        pygame.draw.rect(
            mask, (255, 255, 255, 255), (col * TILE_SIZE, row * TILE_SIZE, TILE_SIZE, TILE_SIZE)
        )

    if level.index == 2:
        return birch_grove.ground(level, cells, mask, _runs(cells, cols, rows, -1))

    # --- 2. vypln velkoplosnou skalou ---
    theme = getattr(level, "theme", None) or art.theme(level.index)
    region = scenery.biome(level.index)
    rock = scenery.tile_image(region, "stone").copy()
    rock.fill(theme["rock_tint"], special_flags=pygame.BLEND_RGB_MULT)
    # razitka v texture pretekaji pres okraj na protejsi stranu, takze
    # dlazdice na sebe navazuji bez svu i bez zrcadleni
    body = pygame.Surface((width_px, height_px), pygame.SRCALPHA)
    for y in range(0, height_px, rock.get_height()):
        for x in range(0, width_px, rock.get_width()):
            body.blit(rock, (x, y))
    body.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    surface.blit(body, (0, 0))

    rng = random.Random(level.index * 7919 + cols)

    # --- 3. hloubkove ztmaveni: cim dal od povrchu, tim tmavsi ---
    # Interpolate only the lighting. The rock art stays on its native pixel grid.
    spacing = TILE_SIZE // 4
    size = (width_px // spacing, height_px // spacing)
    multiply = pygame.Surface(size)
    addition = pygame.Surface(size)
    deep = color("cave_deep")
    for x in range(size[0]):
        depth = 0
        for y in range(size[1]):
            if (x * spacing // TILE_SIZE, y * spacing // TILE_SIZE) in cells:
                alpha = min(125, (depth + spacing // 2) * 125 // 112)
                depth += spacing
            else:
                depth = alpha = 0
            multiply.set_at((x, y), (255 - alpha,) * 3)
            addition.set_at((x, y), tuple(c * alpha // 255 for c in deep))
    size = surface.get_size()
    surface.blit(pygame.transform.smoothscale(multiply, size), (0, 0),
                 special_flags=pygame.BLEND_RGB_MULT)
    surface.blit(pygame.transform.smoothscale(addition, size), (0, 0),
                 special_flags=pygame.BLEND_RGB_ADD)

    # --- 4. tmavy lem siluety ---
    rim = pygame.Surface((width_px, height_px), pygame.SRCALPHA)
    tint = (*color("cave_deep"), 210)
    for col, row in cells:
        x0, y0 = col * TILE_SIZE, row * TILE_SIZE
        if (col, row + 1) not in cells:
            pygame.draw.rect(rim, tint, (x0, y0 + TILE_SIZE - RIM, TILE_SIZE, RIM))
        if (col - 1, row) not in cells:
            pygame.draw.rect(rim, tint, (x0, y0, RIM, TILE_SIZE))
        if (col + 1, row) not in cells:
            pygame.draw.rect(rim, tint, (x0 + TILE_SIZE - RIM, y0, RIM, TILE_SIZE))
    surface.blit(rim, (0, 0))

    # --- 5. travnaty pruh po odkrytych hornich hranach (az pres lem) ---
    top_runs = _runs(cells, cols, rows, -1)
    front: list[tuple[int, int, pygame.Surface]] = []
    for row, col, length in top_runs:
        x0 = col * TILE_SIZE
        y0 = row * TILE_SIZE
        run_px = length * TILE_SIZE
        band = scenery.bank(run_px, rng, region)
        if theme["grass_tint"] != (255, 255, 255):
            band.fill(theme["grass_tint"], special_flags=pygame.BLEND_RGB_MULT)
        surface.blit(band, (x0, y0 - GRASS_LIFT))
        front.append((x0, y0 - GRASS_LIFT,
                      band.subsurface((0, 0, run_px, GRASS_LIFT + FRONT_DEPTH)).copy()))

    bottom_runs = _runs(cells, cols, rows, 1)
    if region == "violet":
        violet.decorate(level, surface, top_runs, bottom_runs, rng)
    else:
        _scatter(level, surface, top_runs, bottom_runs, rng, scenery.family(region))
    return surface, front


def _scatter(level, surface, top_runs, bottom_runs, rng, region) -> None:
    """Trsy, kvetiny a balvany na hrany, liany pod odkryta dna."""
    for row, col, length in top_runs:
        x0 = col * TILE_SIZE
        y0 = row * TILE_SIZE
        # Na delsi hranu jeden balvan: velky tvar, o ktery se oko zachyti.
        # Mezi dlazdicemi a trsy jinak neni nic, co by melo vlastni objem.
        if length >= 5 and rng.random() < 0.24:
            stone = art.boulder(rng.randrange(1 << 30))
            if stone is not None:
                px = rng.randrange(x0 + TILE_SIZE, x0 + (length - 1) * TILE_SIZE)
                box = stone.get_rect(midbottom=(px, y0))
                if box.collidelist(level.scenery_barriers) < 0:
                    surface.blit(stone, box.move(0, BOULDER_SINK))
        last_plant = -10000
        for _ in range(max(1, length // 4)):
            if rng.random() > 0.65:
                continue
            prop = scenery.image(rng.choice(scenery.PLANTS[region]))
            if rng.getrandbits(1):
                prop = pygame.transform.flip(prop, True, False)
            px = rng.randrange(x0, x0 + length * TILE_SIZE)
            if px - last_plant < 92 and abs(px - last_plant) < 92:
                continue
            box = prop.get_rect(midbottom=(px, y0))
            if box.collidelist(level.scenery_barriers) < 0:
                surface.blit(prop, box.move(0, 2))
                last_plant = px

    vine = scenery.image("vine")
    cave_variants = (
        scenery.image("dripstone"),
        scenery.image("dripstone_tall"),
        scenery.image("dripstone_cluster"),
    )
    for row, col, length in bottom_runs:
        if length < 2:
            continue
        ceiling = (row + 1) * TILE_SIZE
        left, right = col * TILE_SIZE, (col + length) * TILE_SIZE
        if region == "grove":
            # Roots should be a sparse accent, not a curtain over the route.
            if length < 4 or rng.random() > 0.4:
                continue
            stamps = (vine,)
            step = 170
        elif region == "cave":
            # Longer, different silhouettes make the cave ceilings legible.
            stamps = cave_variants
            step = 84
        else:
            stamps = (cave_variants[0],)
            step = 170
        x = left + rng.randrange(15, 38)
        while x + 20 < right:
            stamp = rng.choice(stamps)
            if rng.getrandbits(1):
                stamp = pygame.transform.flip(stamp, True, False)
            if x + stamp.get_width() > right:
                break
            # Leave enough apparent headroom for the hero to run beneath.
            # An attractive 59px fang in a two-tile-high tunnel would
            # visually block a perfectly walkable passage.
            midpoint = min(len(level.rows[0]) - 1, (x + stamp.get_width() // 2) // TILE_SIZE)
            first_below = ceiling // TILE_SIZE
            floor_row = first_below
            while floor_row < len(level.rows) and level.rows[floor_row][midpoint] not in "#X":
                floor_row += 1
            vertical_gap = (floor_row - first_below) * TILE_SIZE
            if vertical_gap < stamp.get_height() + 44:
                stamp = cave_variants[0]
            if vertical_gap < stamp.get_height() + 44:
                x += rng.randrange(step - 22, step + 25)
                continue
            # Collision-test the free space *below* the ceiling. The final
            # 2px overlap belongs to the visual attachment, not the test,
            # otherwise every stalactite collides with its own roof tile.
            box = stamp.get_rect(topleft=(x, ceiling))
            if box.collidelist(level.scenery_barriers) < 0:
                surface.blit(stamp, box.move(0, -2))
            x += rng.randrange(step - 22, step + 25)

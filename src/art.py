"""Pristup k dodanym spritum z assets/.

Sprity nejsou dlazdicova mrizka, ale jednotlive vyrezy ruznych velikosti.
Tenhle modul je pojmenuje, nacte s cache a pripravi z nich to, co hra
potrebuje - hlavne dlazdice terenu, ktere se vyriznou z vetsich kusu, aby
na sebe navazovaly bez viditelne mrizky.
"""

import math
import os
import random

import pygame

from src.settings import TILE_SIZE

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSET_DIR = os.path.join(ROOT, "assets")

_image_cache: dict[str, pygame.Surface | None] = {}
_tile_cache: dict[str, list[pygame.Surface]] = {}


def load(relative_path: str) -> pygame.Surface | None:
    """Nacte obrazek z assets/. None, kdyz soubor chybi."""
    if relative_path in _image_cache:
        return _image_cache[relative_path]

    path = os.path.join(ASSET_DIR, *relative_path.split("/"))
    surface: pygame.Surface | None = None
    if os.path.isfile(path):
        try:
            surface = pygame.image.load(path).convert_alpha()
        except pygame.error:
            surface = None
    if surface is not None and relative_path.startswith(CLEAR_TOP_ROW):
        surface.fill((0, 0, 0, 0), (0, 0, surface.get_width(), 1))

    _image_cache[relative_path] = surface
    return surface


def cached(key: str) -> pygame.Surface | None:
    """Uz jednou spocitany obrazek, nebo None."""
    return _image_cache.get(key)


def store(key: str, surface: pygame.Surface) -> None:
    """Ulozi spocitany obrazek, at se nestavi znovu."""
    _image_cache[key] = surface


def trimmed(relative_path: str) -> pygame.Surface | None:
    """Obrazek orezany na viditelne pixely.

    Skoro kazda dodana kresba ma kolem sebe par pruhlednych radku. Kdyz se
    takovy obrazek postavi spodni hranou na zem a jeste se zvetsi, pruhledny
    okraj se zvetsi s nim a vec pak visi kousek nad zemi - lucerny, dvere a
    paky takhle levitovaly. Proto se vsechno kresli az z orezaneho obrazku.
    """
    key = f"trim:{relative_path}"
    if key in _image_cache:
        return _image_cache[key]

    source = load(relative_path)
    result = source
    if source is not None:
        box = source.get_bounding_rect()
        if box.width and box.height and box.size != source.get_size():
            result = source.subsurface(box).copy()
    _image_cache[key] = result
    return result


def fitted(relative_path: str, size: tuple[int, int]) -> pygame.Surface | None:
    """Orezany obrazek zvetseny na danou velikost (nearest-neighbour)."""
    key = f"fit:{relative_path}@{size[0]}x{size[1]}"
    if key in _image_cache:
        return _image_cache[key]
    source = trimmed(relative_path)
    result = pygame.transform.scale(source, size) if source is not None else None
    _image_cache[key] = result
    return result


# --- Usazeni na zem ----------------------------------------------------------
# `trimmed()` nestacil. Dodane kresby maji kolem sebe poloprůhledne smeti:
# mekky stin pod predmetem, prach, u lucerny tmavou "zar" kolem skla. Oko ho
# skoro nevidi, ale get_bounding_rect() bere kazdy pixel s alfou nad nulou -
# orez pak skoncil az pod smetim a vec se postavila o 3-6 px vys, nez kde ma
# skutecne paticku. Tak levitovaly lampy, tlacitka, brany i sloupy.
#
# `grounded()` proto nejdriv smaze vsechno, co je prusvitnejsi nez
# SOLID_ALPHA, zahodi drobne odlepene kousky (prach) a teprve pak orizne.
# Stojici veci se navic kousek zabori do travy (FOOT_SINK), dostanou pod
# sebe kontaktni stin a pres patu jim pak prejde predni pruh travy
# (terrain.build), takze jsou opravdu "v zemi", ne na ni.
SOLID_ALPHA = 120        # slabsi pixely jsou smeti z predlohy, ne kresba
DUST_SHARE = 0.08        # odlepeny kousek mensi nez tohle (vuci nejvetsimu) je prach
# Tmava zar (lucerna ma kolem skla cerny kotouc) je tmava a prusvitna zaroven.
# Obrys pixel artu je taky tmavy, ale vzdy plne kryci - ten zustane.
HALO_ALPHA = 235
HALO_DARK = 150          # soucet R+G+B, pod kterym je prusvitny pixel "tma"
FOOT_SINK = 3            # o kolik pixelu se stojici veci zabori do travy
SHADOW_COLOR = (8, 6, 18)


def _drop_dark_halo(surface: pygame.Surface) -> pygame.Surface:
    """Smaze tmavou zar kolem kresby. Bezi jednou pri nacteni.

    Zar je na okraji prusvitna, ale u skla lucerny uz skoro kryci - prah na
    alfu by z ni nechal cerny kotouc s ostrou hranou. Proto se loupe: od
    prusvitnych tmavych pixelu dovnitr pres dalsi tmave, dokud se nenarazi
    na pixel, ktery sousedi se svetlou kresbou. Obrys lucerny (tmavy pixel
    hned u svetleho) tak zustane, tmava zar okolo zmizi.
    """
    result = surface.copy()
    width, height = result.get_size()
    pixels = {}
    for y in range(height):
        for x in range(width):
            pixels[x, y] = tuple(result.get_at((x, y)))

    def dark(p) -> bool:
        return p[3] > 0 and p[0] + p[1] + p[2] < HALO_DARK

    def bright(p) -> bool:
        return p[3] >= HALO_ALPHA and p[0] + p[1] + p[2] >= HALO_DARK

    seeds = [xy for xy, p in pixels.items() if dark(p) and p[3] < HALO_ALPHA]

    def near_bright(x: int, y: int) -> bool:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                p = pixels.get((x + dx, y + dy))
                if p is not None and bright(p):
                    return True
        return False

    removed = set()
    queue = list(seeds)
    while queue:
        x, y = queue.pop()
        if (x, y) in removed:
            continue
        p = pixels[x, y]
        if not dark(p) or (p[3] >= HALO_ALPHA and near_bright(x, y)):
            continue
        removed.add((x, y))
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if (x + dx, y + dy) in pixels and (x + dx, y + dy) not in removed:
                queue.append((x + dx, y + dy))
    for x, y in removed:
        result.set_at((x, y), (0, 0, 0, 0))
    return result


def clean(surface: pygame.Surface, halo: bool = False) -> pygame.Surface:
    """Kopie obrazku bez poloprůhledneho smeti a prachu, orezana na kresbu.

    `halo` = obrazek ma kolem sebe tmavou zar (lucerna, hvezda) a ta se
    odloupe. Jinde by loupani snedlo tmave plochy kresby, treba vnitrek dveri.
    """
    if halo:
        surface = _drop_dark_halo(surface)
    width, height = surface.get_size()
    solid = pygame.mask.from_surface(surface, SOLID_ALPHA)
    # Smeti je jen to prusvitne, co je venku - spojene s okrajem obrazku.
    # Prusvitna mista uzavrena kresbou (vnitrek dveri, stin pod ostruvkem)
    # patri k ni a zustavaji.
    around = pygame.mask.Mask((width + 2, height + 2), fill=True)
    around.erase(solid, (1, 1))
    outside = around.connected_component((0, 0))
    inside = pygame.mask.Mask((width + 2, height + 2), fill=True)
    inside.erase(outside, (0, 0))
    mask = pygame.mask.Mask((width, height))
    mask.draw(inside, (-1, -1))
    parts = mask.connected_components()
    if len(parts) > 1:
        biggest = max(part.count() for part in parts)
        keep = pygame.mask.Mask(surface.get_size())
        for part in parts:
            if part.count() >= biggest * DUST_SHARE:
                keep.draw(part, (0, 0))
        mask = keep
    result = mask.to_surface(setsurface=surface, unsetcolor=(0, 0, 0, 0))
    box = result.get_bounding_rect()
    if box.width and box.height and box.size != result.get_size():
        result = result.subsurface(box).copy()
    return result


def grounded(relative_path: str, halo: bool = False) -> pygame.Surface | None:
    """Obrazek pro veci, ktere na necem stoji - bez smeti, orezany na kresbu."""
    key = f"ground:{relative_path}:{halo}"
    if key in _image_cache:
        return _image_cache[key]
    source = load(relative_path)
    result = clean(source, halo) if source is not None else None
    _image_cache[key] = result
    return result


def grounded_height(relative_path: str, height: int, halo: bool = False) -> pygame.Surface | None:
    """`grounded()` zmenseny na danou vysku, sirka podle pomeru."""
    key = f"ground:{relative_path}:{halo}@h{height}"
    if key in _image_cache:
        return _image_cache[key]
    source = grounded(relative_path, halo)
    result = None
    if source is not None and source.get_height() > 0 and height > 0:
        scale = height / source.get_height()
        result = pygame.transform.scale(
            source, (max(1, round(source.get_width() * scale)), height)
        )
    _image_cache[key] = result
    return result


def glow_point(image: pygame.Surface) -> tuple[int, int]:
    """Stred svitici casti obrazku (sklo lucerny, jadro hvezdy).

    Svetlo se dřív davalo "nekam doprava nahoru" od stredu sloupu a sedelo
    na tramu misto ve skle. Tady se najde podle nejsvetlejsich teplych pixelu.
    """
    mask = pygame.mask.from_threshold(image, (255, 230, 150, 255), (70, 90, 150, 255))
    if mask.count() == 0:
        return image.get_width() // 2, image.get_height() // 2
    return mask.centroid()


def foot_gap(frames) -> int:
    """Kolik pruhlednych radku je pod nohama v animaci (nejnizsi noha ze vsech
    snimku). Postavy ze sheetu se neorezavaji po snimcich - poskakovaly by -
    takze se o tuhle mezeru jen posunou dolu."""
    gaps = []
    for frame in frames:
        box = pygame.mask.from_surface(frame, SOLID_ALPHA).get_bounding_rects()
        if box:
            gaps.append(frame.get_height() - max(rect.bottom for rect in box))
    return min(gaps) if gaps else 0


def base_span(image: pygame.Surface, rows: int = 4) -> tuple[int, int]:
    """Odkud kam saha paticka obrazku (spodnich par radku) - podle ni se
    kresli stin. Lampa ma uzky sloup, i kdyz je cela siroka."""
    height = image.get_height()
    rows = min(rows, height)
    box = image.subsurface((0, height - rows, image.get_width(), rows)).get_bounding_rect(
        SOLID_ALPHA
    )
    if not box.width:
        return 0, image.get_width()
    return box.left, box.right


def shadow(width: int) -> pygame.Surface:
    """Mekky elipsovity stin pod paticku. Bez nej i dobre usazena vec pusobi,
    ze se zeme jen dotyka."""
    width = max(8, int(width))
    key = f"shadow:{width}"
    found = _image_cache.get(key)
    if found is not None:
        return found
    height = max(5, width // 4)
    result = pygame.Surface((width, height), pygame.SRCALPHA)
    for step, alpha in ((0, 34), (1, 34), (2, 40)):
        inset = step * width // 7
        rect = pygame.Rect(inset, step * height // 6, width - 2 * inset, height - step * height // 3)
        if rect.width > 0 and rect.height > 0:
            layer = pygame.Surface((width, height), pygame.SRCALPHA)
            pygame.draw.ellipse(layer, (*SHADOW_COLOR, alpha), rect)
            result.blit(layer, (0, 0))
    _image_cache[key] = result
    return result


def draw_shadow(surface: pygame.Surface, centerx: int, ground_y: int, width: int) -> None:
    """Stin na zemi, stredem pod danym bodem."""
    image = shadow(width)
    surface.blit(image, (centerx - image.get_width() // 2, ground_y - image.get_height() // 2))


def plant(surface: pygame.Surface, image: pygame.Surface, centerx: int, ground_y: int,
          sink: int = FOOT_SINK, with_shadow: bool = True) -> pygame.Rect:
    """Postavi obrazek na zem: spodni hrana `sink` pixelu pod povrchem, pod
    paticku stin. Souradnice jsou uz na obrazovce (po kamere)."""
    left = centerx - image.get_width() // 2
    if with_shadow:
        lo, hi = base_span(image)
        draw_shadow(surface, left + (lo + hi) // 2, ground_y, (hi - lo) + 10)
    top = ground_y + sink - image.get_height()
    surface.blit(image, (left, top))
    return pygame.Rect(left, top, image.get_width(), image.get_height())


def deck_top(surface: pygame.Surface) -> int:
    """Radek, kde v obrazku plosiny zacina samotne prkno.

    Visici plosina ma nahore retez nebo lano a teprve pod nim desku, na
    ktere se stoji. Hledá se první řádek, který je aspoň ze 60 % plný -
    to je deska, provaz je uzky. Diky tomu se da sprite posadit tak, aby
    hrac stal na desce, a ne ve vzduchu nad ni.
    """
    width = surface.get_width()
    if width <= 0:
        return 0
    for y in range(surface.get_height()):
        row = surface.subsurface((0, y, width, 1)).get_bounding_rect()
        if row.width >= width * 0.6:
            return y
    return 0


def scaled(relative_path: str, size: tuple[int, int]) -> pygame.Surface | None:
    """Obrazek zvetseny/zmenseny nearest-neighbourem, at zustane pixelovy."""
    key = f"{relative_path}@{size[0]}x{size[1]}"
    if key in _image_cache:
        return _image_cache[key]

    source = load(relative_path)
    result = pygame.transform.scale(source, size) if source is not None else None
    _image_cache[key] = result
    return result


# --- Teren ---------------------------------------------------------------
# Z techto kusu se vyrezavaji dlazdice. Cisla jsou vyrezy (x, y, w, h)
# z vnitrku sprite, aby se do dlazdice nedostal tmavy obrys a nevznikla
# viditelna mrizka.

GRASS_SOURCES = [
    ("platform_tiles/platform_tiles_07.png", (10, 2, 44, 46)),
    ("platform_tiles/platform_tiles_07.png", (58, 2, 44, 46)),
    ("platform_tiles/platform_tiles_07.png", (96, 2, 44, 46)),
    ("platform_tiles/platform_tiles_06.png", (12, 2, 44, 46)),
    ("platform_tiles/platform_tiles_06.png", (72, 2, 44, 46)),
    ("platform_tiles/platform_tiles_03.png", (8, 2, 44, 44)),
    ("platform_tiles/platform_tiles_01.png", (14, 8, 44, 44)),
    ("platform_tiles/platform_tiles_16.png", (20, 4, 44, 44)),
    ("platform_tiles/platform_tiles_16.png", (104, 4, 44, 44)),
    ("platform_tiles/platform_tiles_05.png", (10, 2, 44, 42)),
]

DIRT_SOURCES = [
    ("platform_tiles/platform_tiles_13.png", (8, 26, 44, 40)),
    ("platform_tiles/platform_tiles_21.png", (14, 34, 44, 40)),
    ("platform_tiles/platform_tiles_15.png", (6, 12, 40, 38)),
    ("platform_tiles/platform_tiles_12.png", (6, 28, 44, 40)),
    ("platform_tiles/platform_tiles_18.png", (8, 26, 44, 40)),
    ("platform_tiles/platform_tiles_20.png", (12, 32, 44, 44)),
    ("platform_tiles/platform_tiles_22.png", (14, 44, 60, 56)),
    ("platform_tiles/platform_tiles_22.png", (60, 52, 56, 56)),
    ("cliffs_walls/cliffs_walls_01.png", (18, 90, 74, 74)),
    ("cliffs_walls/cliffs_walls_01.png", (14, 180, 74, 74)),
    ("cliffs_walls/cliffs_walls_03.png", (24, 120, 90, 90)),
    ("cliffs_walls/cliffs_walls_05.png", (10, 80, 50, 50)),
]

# kus travnate dlazdice trci nad blok, aby hrana nebyla rovna linka
GRASS_OVERHANG = 10


def _cut(sources: list, size: tuple[int, int]) -> list[pygame.Surface]:
    """Vyrizne a zvetsi vsechny varianty na pozadovanou velikost."""
    frames = []
    for relative_path, (x, y, width, height) in sources:
        source = load(relative_path)
        if source is None:
            continue
        area = pygame.Rect(x, y, width, height).clip(source.get_rect())
        if area.width <= 0 or area.height <= 0:
            continue
        frames.append(pygame.transform.scale(source.subsurface(area).copy(), size))
    return frames


def grass_tiles() -> list[pygame.Surface]:
    if "grass" not in _tile_cache:
        _tile_cache["grass"] = _cut(GRASS_SOURCES, (TILE_SIZE, TILE_SIZE + GRASS_OVERHANG))
    return _tile_cache["grass"]


def dirt_tiles() -> list[pygame.Surface]:
    if "dirt" not in _tile_cache:
        _tile_cache["dirt"] = _cut(DIRT_SOURCES, (TILE_SIZE, TILE_SIZE))
    return _tile_cache["dirt"]


def pick(frames: list[pygame.Surface], seed: int) -> pygame.Surface | None:
    """Stabilne vybere variantu podle pozice - stejny blok vypada vzdy stejne."""
    if not frames:
        return None
    return frames[random.Random(seed).randrange(len(frames))]


# --- Dekorace ------------------------------------------------------------
# Trsy travy a kvetiny, ktere se sazi na travnate hrany.
GRASS_DECOR = [
    "decorations_props/decorations_props_09.png",
    "decorations_props/decorations_props_13.png",
    "decorations_props/decorations_props_14.png",
    "decorations_props/decorations_props_36.png",
    "decorations_props/decorations_props_06.png",
    "decorations_props/decorations_props_07.png",
    "decorations_props/decorations_props_08.png",
    "decorations_props/decorations_props_12.png",
    "decorations_props/decorations_props_16.png",
]

# Vetsi kusy do pozadi levelu.
BACKDROP_PROPS = [
    "ruins_structures/ruins_structures_01.png",
    "ruins_structures/ruins_structures_03.png",
    "ruins_structures/ruins_structures_04.png",
    "ruins_structures/ruins_structures_05.png",
    "decorations_props/decorations_props_02.png",
    "nature_environment/nature_environment_09.png",
]

HANGING_VINES = [
    "scenery/vine.png",
    "vines/ruins_structures_02.png",
    "decorations_props/decorations_props_04.png",
    "decorations_props/decorations_props_05.png",
]

# Vetsi rostliny z nove sady (assets/plants_flowers). Jsou kreslene o dost
# detailneji nez trsy z dlazdic, takze se sazi vyssi - na 20 px by z nich
# byla jen zelena smouha.
PLANTS = [f"plants_flowers/plant_{i:02d}.png" for i in
          (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 14, 16)]
# plant_13 je trs krystalu v kameni - patri ke kamenum, ne k travinam.
CRYSTAL_TUFT = "plants_flowers/plant_13.png"

# Balvany na hrany terenu (assets/rocks). Posledni cislo je, jak vysoky
# kamen ve hre je - od drobnych odstepku po balvan vyssi nez hrac.
BOULDERS = [
    ("scenery/boulder.png", 32),
    ("scenery/boulder.png", 44),
    ("rocks/rock_01.png", 46),
    ("rocks/rock_02.png", 30),
    ("rocks/rock_03.png", 44),
    ("rocks/rock_04.png", 62),
    ("rocks/rock_05.png", 64),
    ("rocks/rock_06.png", 60),
    ("rocks/rock_07.png", 40),
    ("rocks/rock_08.png", 54),
    ("rocks/rock_09.png", 58),
    ("rocks/rock_10.png", 36),
]

# Kamenne lavicky obrostle brectanem - stoji u ukladacich hvezd jako misto
# k odpocinku.
BENCHES = [
    "benches/bench_01.png",
    "benches/bench_02.png",
]
BENCH_HEIGHT = 62

# Mechove ostruvky pro pruchozi plosiny (assets/moss_platforms). Driv se na
# kazdou sirku natahoval jediny sprite, takze u dlouhych plosin byly liany
# rozmazane do stran. Tady se pro kazdou sirku vybere kus, jehoz tvar sedi
# nejlip. platform_08 je sikmy, do vodorovne plosiny se nehodi.
MOSS_ISLES = [
    "moss_platforms/platform_02.png",
    "moss_platforms/platform_03.png",
    "moss_platforms/platform_04.png",
    "moss_platforms/platform_05.png",
    "moss_platforms/platform_06.png",
    "moss_platforms/platform_07.png",
    "moss_platforms/platform_01.png",
]

# Ptaci do kulisy. Ze slozky background_elements jsou pouzitelne jen tyhle
# dva kusy: 01-04 jsou cele koncepty (maly vyrez roztazeny na vysku levelu
# by byl rozmazana kase) a 07-09 jsou jen proužky palety, ne kresba.
SKY_BIRDS = [
    "background_elements/background_elements_05.png",
    "background_elements/background_elements_06.png",
]


# --- Konkretni sprity pouzite jako herni prvky ---
SPRING = "platform_tiles/platform_variants_01.png"
HANGING_PLATFORM = "platform_tiles/platform_variants_02.png"
FLOATING_ISLAND = "platform_tiles/platform_variants_04.png"
CLOUD_PLATFORM = "platform_tiles/platform_variants_05.png"
VINE_ROPE = "decorations_props/decorations_props_04.png"
VINE_LEAF = "nature_environment/nature_environment_15.png"

RUIN_PILLARS = [
    "ruins_structures/ruins_structures_04.png",
    "ruins_structures/ruins_structures_05.png",
    "ruins_structures/ruins_structures_01.png",
]
RUIN_ARCH = "scenery/arch.png"
WATERFALL = "nature_environment/nature_environment_02.png"
WATERFALL_POOL = "nature_environment/nature_environment_09.png"
BIG_TREE = "decorations_props/decorations_props_02.png"

# --- Nove dodane sprity (druha davka) ---------------------------------
# Herni prvky maji ted vlastni kresby, uz se nemusi kreslit kodem.
CHEST_SPRITE = "interactables/interactables_03.png"
DOOR_SPRITE = "interactables/interactables_07.png"
SPRING_SPRITE = "interactables/interactables_06.png"
PLATE_SPRITE = "interactables/interactables_08.png"
CRACKED_WALL_SPRITE = "interactables/interactables_09.png"
LEVER_SPRITE = "interactables/interactables_11.png"
PLANK_SPRITE = "interactables/interactables_10.png"     # mosty, pruchozi plosiny
CRUMBLE_SPRITE = "platform_tiles/platform_tiles_15.png"  # drolici se dlazdice
LAMP_POST = "tiles_environment/tiles_environment_57.png"

# Zemina: teple hnede balvany s travou nahore. (cesta, radek, kde pod travou
# zacina skala) - z kazde dlazdice se bere vnitrek skaly jako razitko a horni
# travnaty okraj jako pruh na hrany.
GROUND_TILES = [
    ("tiles_environment/tiles_environment_03.png", 16),
    ("tiles_environment/tiles_environment_04.png", 18),
    ("tiles_environment/tiles_environment_07.png", 18),
    ("tiles_environment/tiles_environment_13.png", 17),
    ("tiles_environment/tiles_environment_14.png", 16),
    ("tiles_environment/tiles_environment_15.png", 15),
    ("tiles_environment/tiles_environment_17.png", 16),
    ("tiles_environment/tiles_environment_19.png", 19),
    ("tiles_environment/tiles_environment_23.png", 16),
    ("tiles_environment/tiles_environment_24.png", 17),
    ("tiles_environment/tiles_environment_27.png", 13),
]
# Kusy s korenem visicim dolu - lepi se pod stropy a previsy.
HANGING_ROOTS = [
    ("tiles_environment/tiles_environment_05.png", 19),
    ("tiles_environment/tiles_environment_08.png", 19),
    ("tiles_environment/tiles_environment_22.png", 16),
    ("tiles_environment/tiles_environment_28.png", 22),
    ("tiles_environment/tiles_environment_42.png", 7),
    ("tiles_environment/tiles_environment_54.png", 17),
    ("tiles_environment/tiles_environment_56.png", 16),
]
# Kvetiny a trsy z nove sady - na horni hrany.
FLOWERS = [
    "tiles_environment/tiles_environment_11.png",
    "tiles_environment/tiles_environment_12.png",
    "tiles_environment/tiles_environment_33.png",
    "tiles_environment/tiles_environment_34.png",
    "tiles_environment/tiles_environment_35.png",
    "tiles_environment/tiles_environment_36.png",
    "tiles_environment/tiles_environment_37.png",
    "tiles_environment/tiles_environment_38.png",
    "tiles_environment/tiles_environment_39.png",
    "tiles_environment/tiles_environment_41.png",
    "tiles_environment/tiles_environment_43.png",
    "tiles_environment/tiles_environment_44.png",
    "tiles_environment/tiles_environment_45.png",
    "decor_extra/decor_extra_07.png",
    "decor_extra/decor_extra_08.png",
    "decor_extra/decor_extra_09.png",
    "decor_extra/decor_extra_10.png",
    "decor_extra/decor_extra_11.png",
]
CRYSTAL_ROCK = "tiles_environment/tiles_environment_29.png"
# Mensi ruiny: dreveny ram, rozcestniky, cedule - stridaji se se sloupy.
RUIN_SMALL = [
    "tiles_environment/tiles_environment_53.png",
    "tiles_environment/tiles_environment_58.png",
    "tiles_environment/tiles_environment_59.png",
    "tiles_environment/tiles_environment_67.png",
]
SKY_CLOUDS = [
    "tiles_environment/tiles_environment_63.png",
    "tiles_environment/tiles_environment_64.png",
    "tiles_environment/tiles_environment_65.png",
    "tiles_environment/tiles_environment_69.png",
    "tiles_environment/tiles_environment_70.png",
    "tiles_environment/tiles_environment_73.png",
    "decor_extra/decor_extra_02.png",
    "decor_extra/decor_extra_03.png",
    "decor_extra/decor_extra_04.png",
]
GEYSER = "tiles_environment/tiles_environment_66.png"
SPIKE_FENCE = "tiles_environment/tiles_environment_71.png"
RUIN_COLUMNS = [
    "tiles_environment/tiles_environment_46.png",
    "tiles_environment/tiles_environment_47.png",
    "tiles_environment/tiles_environment_48.png",
    "tiles_environment/tiles_environment_52.png",
]
RUIN_ARCHES = [
    "scenery/arch.png",
    "tiles_environment/tiles_environment_49.png",
    "tiles_environment/tiles_environment_50.png",
]
WATERFALLS = [
    "scenery/waterfall.png",
    "tiles_environment/tiles_environment_61.png",
    "tiles_environment/tiles_environment_62.png",
]

# Pozadi po aktech. Vsechny akty stoji na siroke kulise z parallaxu - je to
# jediny dodany obrazek, ktery je dost velky na to, aby se dal kreslit 1:1.
# Male vyrezy (131x161) se predtim roztahovaly skoro petkrat na vysku levelu
# a byla z nich rozmazana kase; ted slouzi jako vzdalene silhouety.
ACT_BACKGROUNDS = {1: "scenery/depth_grove.png", 2: "scenery/depth_cave.png",
                   3: "scenery/depth_ruin.png"}

# bossove po aktech: (sprite snimky, jmeno)
BOSSES = {
    1: (["enemies_rock_golem/enemies_rock_golem_01.png",
         "enemies_rock_golem/enemies_rock_golem_02.png",
         "enemies_rock_golem/enemies_rock_golem_03.png",
         "enemies_rock_golem/enemies_rock_golem_02.png"], "Hollow Warden"),
    2: (["enemies_plant/enemies_plant_01.png",
         "enemies_plant/enemies_plant_02.png",
         "enemies_plant/enemies_plant_03.png",
         "enemies_plant/enemies_plant_04.png"], "Kořenář"),
    # finalni boss: rohaty demon s vidlemi (assets/enemies/colored_*),
    # viz BOSS_POSES
    3: (["enemies/colored_poses/idle.png",
         "enemies/colored_poses/walk_1.png",
         "enemies/colored_poses/idle.png",
         "enemies/colored_poses/walk_2.png"], "Škleb"),
}

# Dalsi pozy bosse v souboji: utok behem jeho tahu, bolest po zasahu
# a smrt, kdyz padne bojem. Bossove bez zaznamu maji jen zakladni snimky.
BOSS_POSES = {
    3: {
        "attack": ["enemies/colored_poses/attack_1.png",
                   "enemies/colored_poses/attack_2.png"],
        "hurt": ["enemies/colored_poses/hurt.png"],
        "death": ["enemies/colored_poses/death.png"],
    },
}
# Portrety bosse do dialogoveho okna - stejne vyrazy jako u NPC (NPC_FACES).
BOSS_FACES = {
    3: {
        "calm": "enemies/colored_expressions/expr_01.png",
        "happy": "enemies/colored_expressions/expr_03.png",
        "talk": "enemies/colored_expressions/talk.png",
        "shock": "enemies/colored_expressions/expr_10.png",
    },
}
# Pozy demona maji v hornim radku sedou caru, zbytek po orezu z archu.
# Nakresli se bez ni, samotne soubory zustavaji netknute.
CLEAR_TOP_ROW = ("enemies/colored_poses/",)

# strely bosse v souboji
BULLET_SPRITES = {
    1: "particles_fx/particles_fx_05.png",
    2: "particles_fx/particles_fx_10.png",
    3: "particles_fx/particles_fx_14.png",
}

# UI
HEART_FULL = "ui_hud/ui_hud_02.png"
HEART_HALF = "ui_hud/ui_hud_03.png"
HEART_EMPTY = "ui_hud/ui_hud_04.png"
SOUL_SPRITE = "ui_hud/ui_hud_02.png"
COIN_ICON = "ui_hud/ui_hud_06.png"
KEY_ICON = "ui_hud/ui_hud_10.png"
TEXTBOX_DARK = "textbox_styles/textbox_styles_01.png"
DIALOGUE_BOX = "dialogue_box/dialogue_box_01.png"
MENU_BUTTONS = {
    "Nova hra": "ui_hud/ui_hud_12.png",
    "Pokracovat": "ui_hud/ui_hud_13.png",
    "Nastaveni": "ui_hud/ui_hud_14.png",
    "Konec": "ui_hud/ui_hud_17.png",
}


def item_sprite(name: str) -> pygame.Surface | None:
    """Sprite predmetu z katalogu - nazev je soubor v collectibles_items/."""
    return load(f"collectibles_items/{name}")


def background(act: int) -> pygame.Surface | None:
    """Kulisa jeskyne pro dany akt: orezany ramecek a barevny nadech.

    Vraci se v puvodni velikosti. Nikdo ji nesmi roztahovat na vysku levelu -
    pixel kulisy ma byt stejne velky jako pixel terenu, jinak je pozadi
    rozmazane.
    """
    return load(ACT_BACKGROUNDS.get(act, ACT_BACKGROUNDS[1]))


LANTERNS = [
    "lanterns_lights/lanterns_lights_03.png",
    "lanterns_lights/lanterns_lights_04.png",
]

CLOUDS = [
    "clouds_sky/clouds_sky_01.png",
    "clouds_sky/clouds_sky_02.png",
    "clouds_sky/clouds_sky_04.png",
    "clouds_sky/clouds_sky_05.png",
    "clouds_sky/clouds_sky_08.png",
]

PARALLAX = "background_parallax/background_parallax_01.png"
# obrazek ma kolem dokola tmavy ramecek - bez orezu by pri skladani vedle
# sebe delal svisle tmave pruhy pres cely level
# Obrazek ma kolem sebe tmavy ramecek a posledni radek je uz jen jeho zbytek.
# Driv to nevadilo - kulisa se roztahovala a tmavy radek skoncil uplne dole.
# Ted se kulisa zrcadli, takze by z toho radku byla tenka cara pres celou
# obrazovku; vyrez je proto o pixel tesnejsi.
# Vpravo nahore (od x = 658) je v predloze cerny obdelnik - neni to nebe, ale
# nedokreslene platno. Pri skladani kulisy vedle sebe z nej byl tmavy sloup
# v kazdem druhem dilu, proto vyrez konci pred nim.
PARALLAX_CROP = (5, 6, 652, 279)


# V predloze lucerny zustaly vpravo dole dva cerne fleky - kusy jineho
# sprite, ktere se pri vyrezu svezly s sebou. Tahle oblast se pri nacteni
# vygumuje, jinak by u kazde lampy visely ve vzduchu cerne skvrny.
LANTERN_SMUDGE = (30, 130, 60, 50)


def lantern_post(index: int = 0) -> pygame.Surface | None:
    """Stojaci lampa uz bez cernych fleku z predlohy."""
    key = f"lantern:{index}"
    if key in _image_cache:
        return _image_cache[key]

    source = load(BIG_LANTERNS[index % len(BIG_LANTERNS)])
    result = None
    if source is not None:
        result = source.copy()
        area = pygame.Rect(LANTERN_SMUDGE).clip(result.get_rect())
        if area.width and area.height:
            result.fill((0, 0, 0, 0), area)
    _image_cache[key] = result
    return result


def parallax() -> pygame.Surface | None:
    """Pozadi jeskyne uz bez tmaveho ramecku."""
    key = "parallax:cropped"
    if key in _image_cache:
        return _image_cache[key]

    source = load(PARALLAX)
    result = None
    if source is not None:
        area = pygame.Rect(PARALLAX_CROP).clip(source.get_rect())
        result = source.subsurface(area).copy()
    _image_cache[key] = result
    return result

COIN_SHEET = ("items/coin.png", 12, 1)
_coin_frames: list[pygame.Surface] | None = None


def coin_frames() -> list[pygame.Surface]:
    """Snimky otacejiciho se coinu. Prazdny seznam, kdyz sprite chybi."""
    global _coin_frames
    if _coin_frames is None:
        from src import assets

        _coin_frames = assets.load_sheet(*COIN_SHEET)
    return _coin_frames


_coin_sized: dict[int, list[pygame.Surface]] = {}


def _coin_frames_sized(size: int) -> list[pygame.Surface]:
    """Snimky coinu v dane velikosti - ve stope jich je naraz desitky, at se
    kazda nezvetsuje znovu v kazdem snimku."""
    if size not in _coin_sized:
        frames = coin_frames()
        _coin_sized[size] = [
            frame if frame.get_size() == (size, size)
            else pygame.transform.scale(frame, (size, size))
            for frame in frames
        ]
    return _coin_sized[size]


def draw_coin(surface: pygame.Surface, cx: int, cy: int, radius: int, phase: float) -> None:
    """Coin na zadane souradnice. Bez sprite se vykresli jednoducha mince."""
    size = radius * 2
    frames = _coin_frames_sized(size)
    if frames:
        frame = frames[int(phase * 2.2) % len(frames)]
        surface.blit(frame, (cx - radius, cy - radius))
        return

    from src.settings import color

    width = max(3, int(size * abs(math.cos(phase))))
    rect = pygame.Rect(cx - width // 2, cy - radius, width, size)
    pygame.draw.ellipse(surface, color("coin_dark"), rect)
    if width > 4:
        pygame.draw.ellipse(surface, color("coin"), rect.inflate(-2, -3))


MENU_SIDE_PLATFORMS = [
    "platform_tiles/platform_tiles_16.png",
    "platform_tiles/platform_tiles_01.png",
    "platform_tiles/platform_tiles_06.png",
]

BIG_LANTERNS = [
    "lanterns_lights/lanterns_lights_01.png",
    "lanterns_lights/lanterns_lights_02.png",
]


# --- Postavicky z nove davky ------------------------------------------------
# Sady male_char01-08 / female_char01-08 maji chuzi ve ctyrech smerech po
# trech snimcich (~50x100 px). Farmer, Knight a Orc jsou vodorovne sprite
# sheety 7 snimku po 44 px (postava je v nich jen ~20 px vysoka).
NPC_SET_SCALE = 0.6        # 100 px vysoka postava -> 60 px, k hraci (55 px)
NPC_SHEET_SCALE = 3        # 20 px -> 60 px, celociselne, at zustane pixel art
SHEET_FRAME = 44


def npc_set_frames(folder: str, direction: str = "left") -> list[pygame.Surface]:
    """Tri snimky chuze dane sady v jednom smeru, zmensene na herni velikost."""
    key = f"npcset:{folder}:{direction}"
    cached = _image_cache.get(key)
    if cached is not None:
        return cached
    frames = []
    for i in (1, 2, 3):
        source = load(f"npc/{folder}/{direction}_{i}.png")
        if source is None:
            continue
        box = source.get_bounding_rect()
        piece = source.subsurface(box).copy()
        size = (max(1, int(box.width * NPC_SET_SCALE)), max(1, int(box.height * NPC_SET_SCALE)))
        frames.append(pygame.transform.scale(piece, size))
    _image_cache[key] = frames
    return frames


def sheet_frames(relative_path: str, frame_width: int = SHEET_FRAME,
                 scale: int = NPC_SHEET_SCALE) -> list[pygame.Surface]:
    """Rozreze vodorovny sprite sheet na snimky a celociselne je zvetsi.

    Snimky se orezavaji na spolecny obdelnik obsahu, aby postava pri
    animaci neposkakovala."""
    key = f"sheet:{relative_path}:{frame_width}:{scale}"
    cached = _image_cache.get(key)
    if cached is not None:
        return cached
    source = load(relative_path)
    frames: list[pygame.Surface] = []
    if source is not None:
        count = max(1, source.get_width() // frame_width)
        cells = [source.subsurface((i * frame_width, 0, frame_width, source.get_height()))
                 for i in range(count)]
        union = None
        for cell in cells:
            box = cell.get_bounding_rect()
            if box.width and box.height:
                union = box if union is None else union.union(box)
        if union is not None:
            for cell in cells:
                piece = cell.subsurface(union).copy()
                frames.append(pygame.transform.scale(
                    piece, (piece.get_width() * scale, piece.get_height() * scale)
                ))
    _image_cache[key] = frames
    return frames


# --- Kreslene postavy z assets/npc/<jmeno>/ ----------------------------------
# Nova davka postav ma kazda vlastni slozku a v ni vzdy stejnou petici:
#
#     sprite.png     cela postava - stoji v levelu, v souboji je videt cela
#     head_big.png   velka hlava - portret do dialogoveho okna
#     expr_tl/tr/bl/br.png   ctyri vyrazy teze hlavy
#
# Vyrazy jsou v obrazcich ulozene po rozich jedne predlohy, proto ty nazvy.
# Poradi odpovida tomu, jak jsou nakreslene: klid, usmev, rec, leknuti.
NPC_ART_DIR = "npc"
NPC_FACES = {
    "calm": "expr_tl",
    "happy": "expr_tr",
    "talk": "expr_bl",
    "shock": "expr_br",
}


def by_height(relative_path: str, height: int) -> pygame.Surface | None:
    """Orezany obrazek zmenseny na danou vysku, sirka dopoctena podle pomeru."""
    key = f"height:{relative_path}@{height}"
    if key in _image_cache:
        return _image_cache[key]

    source = trimmed(relative_path)
    result = None
    if source is not None and source.get_height() > 0 and height > 0:
        scale = height / source.get_height()
        result = pygame.transform.scale(
            source, (max(1, round(source.get_width() * scale)), height)
        )
    _image_cache[key] = result
    return result


def npc_sprite(folder: str, height: int) -> pygame.Surface | None:
    """Cela postava z assets/npc/<folder>/sprite.png v dane vysce."""
    return by_height(f"{NPC_ART_DIR}/{folder}/sprite.png", height)


def npc_face(folder: str, expression: str = "calm") -> pygame.Surface | None:
    """Portret postavy: jeden ze ctyr vyrazu, nebo velka hlava (`"head"`).

    Kdyz vyraz chybi, spadne se na velkou hlavu a z ni na celou postavu -
    dialogove okno tak nikdy nezustane bez obrazku.
    """
    names = []
    if expression in NPC_FACES:
        names.append(NPC_FACES[expression])
    names.append("head_big")
    names.append("sprite")
    for name in names:
        found = trimmed(f"{NPC_ART_DIR}/{folder}/{name}.png")
        if found is not None:
            return found
    return None


# --- Nove herni prvky (treti davka) ------------------------------------------
CRATE_SPRITE = "interactables/interactables_05.png"       # bedna na tlaceni
VINE_KNOT = "tiles_environment/tiles_environment_42.png"  # koren, ze ktereho visi liana
WISP = "particles_fx/particles_fx_12.png"                 # oblacek ve vzdusnem proudu
PORTAL_SWIRL = "particles_fx/particles_fx_08.png"         # vir v portalu
# Ram portalu je kamenny oblouk z ruin. Driv to byl tentyz sprite jako dvere
# do dalsiho levelu, takze hrac nepoznal branu od vychodu.
PORTAL_FRAME = "tiles_environment/tiles_environment_50.png"
BARREL = "interactables/interactables_04.png"
SIGNPOST = "interactables/interactables_02.png"

# Bloudici zvirena do pozadi - neublizi, jen at je jeskyne ziva.
CRITTER_FRAMES = {
    "bats": [f"enemies_bat/enemies_bat_0{i}.png" for i in (1, 2, 3, 4, 5)],
    "flies": [f"enemies_fly/enemies_fly_0{i}.png" for i in (1, 2, 3, 4, 5, 6)],
    "ghosts": [f"enemies_ghost/enemies_ghost_0{i}.png" for i in (1, 2, 3, 4)],
}
SITTER_FRAMES = {
    "slime": [f"enemies_slime/enemies_slime_0{i}.png" for i in (1, 2, 3, 4, 5)],
    "snail": ["enemies_snail/enemies_snail_02.png", "enemies_snail/enemies_snail_05.png"],
    "blob": [f"enemies_spiked_blob/enemies_spiked_blob_0{i}.png" for i in (2, 3, 4, 5, 6)],
}

# Bazeny dekoraci pro znak U - podle tematu levelu.
PROP_POOLS = {
    "ruins": RUIN_COLUMNS + RUIN_ARCHES + RUIN_SMALL,
    "mine": [BARREL, SIGNPOST, "tiles_environment/tiles_environment_53.png",
             "tiles_environment/tiles_environment_58.png", BARREL],
    "grove": ["decorations_props/decorations_props_02.png",
              "decor_extra/decor_extra_05.png",
              "decorations_props/decorations_props_02.png",
              "tiles_environment/tiles_environment_59.png"],
    "crystal": ["tiles_environment/tiles_environment_29.png",
                "tiles_environment/tiles_environment_46.png",
                CRYSTAL_TUFT,
                "tiles_environment/tiles_environment_48.png"],
}
# Male kusy (sudy, cedule, krystaly) se kresli nizsi nez sloupy a oblouky.
PROP_SMALL = set(RUIN_SMALL) | {
    BARREL, SIGNPOST, "tiles_environment/tiles_environment_53.png",
    "tiles_environment/tiles_environment_58.png", "tiles_environment/tiles_environment_59.png",
    "tiles_environment/tiles_environment_29.png", "decor_extra/decor_extra_05.png",
    CRYSTAL_TUFT,
}

# --- Vizualni tema kazdeho levelu ---------------------------------------------
# Kazdy level ma jinou skalu, jiny nadech kulisy, jinou tmu i jinou zviren.
# Bez toho vypadaly vsechny levely jako jeden a tentyz kout jeskyne.
#
#   rock        index sady skalni textury (terrain.ROCK_SETS)
#   rock_tint   nasobic barvy skaly            grass_tint  nasobic travy
#   backdrop    nasobic kulisy v pozadi        sky         "clouds" | "falls" | "stars" | None
#   top/bottom  barvy prechodu za kulisou
#   ambient     barva tmy                      darkness    sila tmy (0-255)
#   rays        barva paprsku shora            critters    "bats" | "flies" | "ghosts" | None
#   sitters     "slime" | "snail" | "blob" | None   props   klic do PROP_POOLS
THEME_DEFAULT = dict(
    rock=0, rock_tint=(255, 255, 255), grass_tint=(255, 255, 255),
    backdrop=(255, 255, 255), sky="clouds", top=(28, 40, 78), bottom=(18, 14, 28),
    ambient=(10, 16, 40), darkness=118, rays=(196, 216, 255),
    critters=None, sitters=None, props="ruins", critter_count=4,
)
THEMES = {
    102: dict(darkness=24, sky="stars", ambient=(40, 26, 59)),
    103: dict(darkness=20, sky="stars", ambient=(39, 32, 58)),
    104: dict(darkness=24, sky="stars", ambient=(40, 26, 59)),
    105: dict(rock=4, darkness=108, sky="stars", props="ruins",
              rock_tint=(159, 130, 171), grass_tint=(179, 149, 183),
              backdrop=(150, 110, 180), ambient=(24, 14, 40),
              top=(36, 22, 58), bottom=(13, 9, 29), rays=(197, 152, 196),
              critters=None, sitters=None, critter_count=0),
    # --- cviciste (levels/training.txt): teple zlate odpoledne pod nebem ---
    0: dict(rock=0, rock_tint=(255, 236, 210), grass_tint=(250, 255, 215),
            backdrop=(255, 238, 215), sky="clouds", top=(118, 104, 168), bottom=(56, 40, 72),
            ambient=(40, 26, 30), darkness=64, rays=(255, 224, 170),
            critters=None, sitters="snail", props="ruins"),
    # --- akt 1: z otevreneho lesa do nadvori Strazce ---
    1: dict(rock=0, rock_tint=(237, 233, 207), grass_tint=(217, 248, 178),
            sky="clouds", top=(94, 140, 162), bottom=(158, 177, 145), ambient=(20, 35, 31),
            darkness=71, rays=(255, 234, 172), sitters="snail", props="grove"),
    2: dict(rock=1, rock_tint=(207, 215, 202), grass_tint=(211, 232, 177),
            sky="clouds", top=(106, 128, 166), bottom=(159, 167, 160), ambient=(19, 31, 45),
            darkness=85, rays=(231, 236, 216), critters="flies", props="grove"),
    3: dict(rock=2, rock_tint=(175, 193, 219), grass_tint=(174, 191, 177), backdrop=(172, 189, 221),
            sky=None, top=(48, 68, 98), bottom=(15, 27, 43), ambient=(10, 16, 29), darkness=132,
            rays=(180, 208, 241), critters="bats", props="ruins"),
    4: dict(rock=4, rock_tint=(175, 222, 215), grass_tint=(184, 240, 205), backdrop=(165, 225, 217),
            sky="falls", top=(72, 125, 141), bottom=(24, 53, 66), ambient=(12, 32, 39),
            darkness=102, rays=(190, 244, 230), critters="flies", props="crystal"),
    5: dict(rock=1, rock_tint=(251, 203, 155), grass_tint=(229, 207, 154), backdrop=(229, 187, 156),
            sky=None, top=(110, 79, 69), bottom=(46, 32, 38), ambient=(37, 19, 15),
            darkness=115, rays=(255, 205, 141), critters="bats", props="mine"),
    6: dict(rock=0, rock_tint=(246, 217, 185), grass_tint=(233, 219, 170),
            sky="clouds", top=(136, 110, 142), bottom=(208, 157, 125), ambient=(46, 26, 31),
            darkness=79, rays=(255, 211, 159), sitters="snail", props="grove"),
    7: dict(rock=5, rock_tint=(206, 193, 208), grass_tint=(200, 196, 166), backdrop=(196, 172, 192),
            sky=None, top=(84, 66, 99), bottom=(29, 22, 38), ambient=(28, 16, 29),
            darkness=134, rays=(243, 195, 177), props="ruins"),
    # --- akt 2: u vody, zelena a modra ---
    8: dict(rock=2, rock_tint=(190, 208, 240), backdrop=(180, 210, 240), sky="falls",
            top=(30, 60, 100), bottom=(10, 20, 40), ambient=(6, 18, 40), darkness=124,
            rays=(190, 230, 255), critters="flies", props="ruins"),
    9: dict(rock=1, rock_tint=(225, 200, 165), grass_tint=(235, 215, 160), backdrop=(215, 200, 170),
            sky="falls", top=(60, 50, 40), bottom=(20, 14, 10), ambient=(24, 14, 6), darkness=132,
            rays=(255, 220, 170), critters="bats", sitters="blob", props="mine"),
    10: dict(rock=4, rock_tint=(185, 232, 222), grass_tint=(200, 245, 215), backdrop=(170, 225, 215),
             sky="falls", top=(20, 70, 70), bottom=(6, 24, 26), ambient=(4, 22, 24), darkness=116,
             rays=(180, 255, 240), critters="flies", sitters="slime", props="ruins"),
    11: dict(rock=5, rock_tint=(215, 215, 228), grass_tint=(215, 225, 215), backdrop=(215, 215, 235),
             sky="clouds", top=(70, 80, 130), bottom=(22, 24, 48), darkness=106, rays=(230, 235, 255),
             critters=None, props="ruins", critter_count=2),
    12: dict(rock=3, rock_tint=(175, 195, 240), grass_tint=(190, 220, 210), backdrop=(160, 185, 240),
             sky="falls", top=(20, 40, 110), bottom=(6, 12, 40), ambient=(4, 10, 40), darkness=136,
             rays=(180, 210, 255), critters="flies", props="crystal"),
    13: dict(rock=2, rock_tint=(200, 225, 230), backdrop=(190, 225, 230), sky="falls",
             top=(30, 70, 90), bottom=(10, 24, 34), ambient=(6, 20, 30), darkness=102,
             rays=(200, 240, 255), critters="flies", sitters="snail", props="mine"),
    14: dict(rock=1, rock_tint=(190, 240, 180), grass_tint=(200, 255, 190), backdrop=(180, 235, 170),
             sky=None, top=(20, 60, 30), bottom=(6, 20, 10), ambient=(4, 22, 8), darkness=146,
             rays=(190, 255, 190), critters=None, props="grove"),
    # --- akt 3: hluboko, fialova a chlad ---
    15: dict(rock=3, rock_tint=(215, 190, 240), grass_tint=(205, 200, 240), backdrop=(200, 180, 240),
             sky="stars", top=(50, 30, 90), bottom=(14, 8, 30), ambient=(16, 6, 34), darkness=150,
             rays=(220, 200, 255), critters="ghosts", props="crystal"),
    16: dict(rock=5, rock_tint=(235, 180, 200), grass_tint=(225, 190, 200), backdrop=(220, 170, 200),
             sky=None, top=(70, 20, 50), bottom=(20, 6, 16), ambient=(26, 6, 18), darkness=160,
             rays=(255, 190, 220), critters="ghosts", sitters="blob", props="ruins"),
    17: dict(rock=2, rock_tint=(185, 185, 245), grass_tint=(190, 210, 240), backdrop=(180, 180, 245),
             sky="stars", top=(30, 30, 100), bottom=(8, 8, 36), ambient=(8, 8, 40), darkness=140,
             rays=(200, 200, 255), critters="bats", props="crystal"),
    18: dict(rock=4, rock_tint=(200, 195, 215), grass_tint=(190, 200, 200), backdrop=(180, 175, 200),
             sky=None, top=(30, 26, 50), bottom=(4, 4, 10), ambient=(8, 6, 16), darkness=172,
             rays=(190, 190, 220), critters="ghosts", props="mine", critter_count=3),
    19: dict(rock=0, rock_tint=(240, 225, 250), grass_tint=(225, 225, 245), backdrop=(235, 220, 250),
             sky="stars", top=(70, 50, 120), bottom=(20, 14, 40), ambient=(14, 8, 36), darkness=130,
             rays=(240, 220, 255), critters="ghosts", sitters="slime", props="ruins", critter_count=5),
    20: dict(rock=1, rock_tint=(225, 200, 245), backdrop=(215, 195, 245), sky="stars",
             top=(60, 40, 100), bottom=(18, 12, 36), ambient=(14, 8, 34), darkness=120,
             rays=(230, 210, 255), critters="ghosts", sitters="snail", props="mine"),
    21: dict(rock=5, rock_tint=(200, 215, 255), grass_tint=(200, 215, 240), backdrop=(190, 205, 255),
             sky="stars", top=(30, 40, 110), bottom=(6, 8, 30), ambient=(6, 10, 40), darkness=166,
             rays=(210, 225, 255), critters="ghosts", props="crystal", critter_count=6),
}


def theme(index: int) -> dict:
    """Tema levelu s doplnenymi vychozimi hodnotami."""
    merged = dict(THEME_DEFAULT)
    merged.update(THEMES.get(index, {}))
    return merged


def prop_pool(theme_name: str) -> list[str]:
    return PROP_POOLS.get(theme_name) or PROP_POOLS["ruins"]


def moss_isle(width: int, max_height: int) -> pygame.Surface | None:
    """Mechovy ostruvek pro plosinu dane sirky.

    Vybere kus, jehoz pomer stran je nejbliz pozadovanemu: uzka plosina
    dostane uzky kus s dlouhymi lianami, siroka plosina dlouhou polici.
    Driv se na kazdou sirku natahoval jediny sprite a u dlouhych plosin z
    lian byly svisle smouhy.
    """
    key = f"mossisle:{width}:{max_height}"
    if key in _image_cache:
        return _image_cache[key]

    want = width / max(1, max_height)
    best: pygame.Surface | None = None
    best_score = None
    for path in MOSS_ISLES:
        source = grounded(path)
        if source is None or source.get_height() == 0:
            continue
        score = abs(source.get_width() / source.get_height() - want)
        if best_score is None or score < best_score:
            best, best_score = source, score

    result = None
    if best is not None:
        height = min(max_height, round(best.get_height() * width / best.get_width()))
        result = pygame.transform.scale(best, (max(1, width), max(1, height)))
    _image_cache[key] = result
    return result


def boulder(seed: int) -> pygame.Surface | None:
    """Balvan na hranu terenu - stabilne podle pozice, at se nemeni."""
    rng = random.Random(seed)
    path, height = rng.choice(BOULDERS)
    stone = grounded_height(path, height)
    if stone is None:
        return None
    if rng.random() < 0.5:
        stone = pygame.transform.flip(stone, True, False)
    return stone


STARS = [
    "particles_fx/particles_fx_03.png",
    "particles_fx/particles_fx_04.png",
    "particles_fx/particles_fx_10.png",
    "particles_fx/particles_fx_15.png",
    "particles_fx/particles_fx_18.png",
]


def anim_frames(paths: list[str], height: int) -> list[pygame.Surface]:
    """Snimky animace z jednotlivych souboru, vsechny na stejnou vysku.

    Pro postavicky slozene z volnych obrazku (duch, slimak, hlemyzd), kde
    kazdy snimek ma jinou velikost - bez sjednoceni by postava poskakovala."""
    key = f"anim:{'|'.join(paths)}:{height}"
    cached = _image_cache.get(key)
    if cached is not None:
        return cached
    frames: list[pygame.Surface] = []
    for path in paths:
        source = load(path)
        if source is None:
            continue
        box = source.get_bounding_rect()
        if not box.width or not box.height:
            continue
        piece = source.subsurface(box).copy()
        scale = height / box.height
        frames.append(pygame.transform.scale(
            piece, (max(1, int(box.width * scale)), height)
        ))
    _image_cache[key] = frames
    return frames


def nine_slice(relative_path: str, size: tuple[int, int], border: int) -> pygame.Surface | None:
    """Ramecek natazeny na libovolnou velikost: rohy zustanou ostre, hrany a
    stred se roztahnou. Pouziva se na dialogove okno z dodaneho textboxu."""
    key = f"nine:{relative_path}:{size[0]}x{size[1]}:{border}"
    cached = _image_cache.get(key)
    if cached is not None:
        return cached
    source = load(relative_path)
    if source is None:
        return None
    sw, sh = source.get_size()
    tw, th = size
    b = min(border, sw // 3, sh // 3)
    result = pygame.Surface(size, pygame.SRCALPHA)
    xs = [(0, b, 0, b), (b, sw - 2 * b, b, tw - 2 * b), (sw - b, b, tw - b, b)]
    ys = [(0, b, 0, b), (b, sh - 2 * b, b, th - 2 * b), (sh - b, b, th - b, b)]
    for sx, sw_part, dx, dw in xs:
        for sy, sh_part, dy, dh in ys:
            if sw_part <= 0 or sh_part <= 0 or dw <= 0 or dh <= 0:
                continue
            piece = source.subsurface((sx, sy, sw_part, sh_part))
            result.blit(pygame.transform.scale(piece, (dw, dh)), (dx, dy))
    _image_cache[key] = result
    return result

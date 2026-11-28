"""Snimky hlavni postavy z assets/character_01, pripravene pro hru.

Dodane sheety jsou velke ilustrace (postava ma pres 400 px) a bez upravy
animace poskakuje. Tenhle modul je jednou pri prvnim kresleni prevede na
herni snimky:

- Snimky nejsou v pravidelne mrizce, takze se nerezou na policka. Kazda
  postava je souvisly utvar a hleda se jako utvar; kde se sousedni postavy
  dotykaji vlasy, rozdeli se podle tel (_split).
- Kolem postavy je skoro pruhledny sum (zluta a cervena zar s alfou pod 16).
  Oko ho nevidi, ale orez podle alfy ho bere. Proto se nejdriv zahodi vsechno
  prusvitnejsi nez SOLID_ALPHA a drobne odlepene kousky.
- Kazdy sheet je nakresleny v jinem meritku: skok asi o tretinu mensi, idle
  o desetinu vetsi nez chuze. Kdyby se kazdy snimek natahl na stejnou vysku,
  postava by se pri skrceni nafukovala. Meritko se proto bere z plochy
  obleceni (bunda, kalhoty, boty), ktera se s pozou skoro nemeni.
- Kotva snimku je stred obleceni (vodorovne) a spodek podrazek (svisle).
  Vlasy vlaji, kam chteji, telo zustava na miste.
"""

import math
import os

import pygame

FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      "assets", "character_01")

HERO_HEIGHT = 68         # jak vysoka je stojici postava ve hre (vlasy az podrazky)
SOLID_ALPHA = 128        # prusvitnejsi pixely jsou sum z exportu, ne kresba
SPECK_SHARE = 0.01       # odlepeny kousek mensi nez tohle (vuci postave) je smeti
SPECK_MIN = 64           # ...a uplne drobnosti se ani nepocitaji
EDGE_ALPHA = 120         # po zmenseni: slabsi okrajovy pixel pryc, silnejsi plny
# Obleceni je tmave (bunda, kalhoty, boty) a od svetlych vlasu se dobre lisi.
CLOTHES_COLOR = (0, 0, 0, 255)
CLOTHES_RANGE = (64, 72, 112, 255)
# o kolik pixelu za krok roste postava pri deleni srostlych snimku (_split)
GROW_STEPS = ((-2, 0), (2, 0), (0, -2), (0, 2), (-1, -1), (1, -1), (-1, 1), (1, 1))

LEFT, RIGHT = -1, 1

# nazev: (soubor, snimku v radku, radku, ktery radek, kam postava kouka)
ANIMATIONS = {
    "idle": ("idle/idle.png", 10, 1, 0, LEFT),
    # chuze ma pro kazdy smer vlastni radek - neotaci se, kresli se zvlast
    "walk_left": ("walk/walk.png", 4, 2, 0, LEFT),
    "walk_right": ("walk/walk.png", 4, 2, 1, RIGHT),
    "jump": ("jump/jump.png", 8, 1, 0, RIGHT),
    "glide": ("glide/glide.png", 6, 1, 0, LEFT),
    "land": ("glide/přistání.png", 8, 1, 0, LEFT),
}
# V idle postava stoji rovne - podle nej se pozna, jak je vysoka vuci obleceni.
REFERENCE = "idle"

Frame = tuple[pygame.Surface, tuple[int, int]]
_frames: dict[tuple[str, int], list[Frame]] = {}
_info: dict[str, dict] = {}      # co se s kterou animaci stalo (pro _report)
_prepared = False


def frames(name: str, facing: int) -> list[Frame]:
    """Snimky animace otocene danym smerem: (obrazek, kotva).

    Kotva je bod obrazku, ktery patri hraci pod nohy (stred spodni hrany
    kolizniho obdelniku). Prazdny seznam = sheet chybi, kresli se zaloha.
    """
    _prepare()
    side = RIGHT if facing > 0 else LEFT
    key = (name, side)
    if key not in _frames:
        source = _frames.get((name, ANIMATIONS[name][4]), [])
        _frames[key] = [_flip(frame) for frame in source]
    return _frames[key]


def _flip(frame: Frame) -> Frame:
    image, (anchor_x, anchor_y) = frame
    return pygame.transform.flip(image, True, False), (image.get_width() - anchor_x, anchor_y)


def _prepare() -> None:
    """Rozreze vsechny sheety, zmeri je a zmensi. Bezi jednou."""
    global _prepared
    if _prepared:
        return
    _prepared = True

    cut: dict[str, list[tuple[pygame.Surface, pygame.Mask]]] = {}
    for name, (path, columns, rows, row, _side) in ANIMATIONS.items():
        cut[name] = _cut_sheet(path, columns, rows, row)

    # Stojici postava je ratio-krat vyssi nez odmocnina plochy jejiho obleceni.
    reference = cut.get(REFERENCE)
    if not reference:
        return
    ratio = (_median([image.get_height() for image, _mask in reference])
             / _median([_clothes_size(mask, image) for image, mask in reference]))

    for name, pieces in cut.items():
        if not pieces:
            continue
        size = _median([_clothes_size(mask, image) for image, mask in pieces])
        scale = HERO_HEIGHT / (ratio * size)
        side = ANIMATIONS[name][4]
        _frames[(name, side)] = [_shrink(image, mask, scale) for image, mask in pieces]
        _info[name] = {"scale": scale, "source": _median([image.get_height() for image, _mask in pieces])}


def _cut_sheet(path: str, columns: int, rows: int, row: int) -> list[tuple[pygame.Surface, pygame.Mask]]:
    """Vyreze z jednoho radku sheetu snimky - ocistene a orezane na postavu."""
    full_path = os.path.join(FOLDER, *path.split("/"))
    if not os.path.isfile(full_path):
        return []
    try:
        sheet = pygame.image.load(full_path).convert_alpha()
    except pygame.error:
        return []

    width, height = sheet.get_size()
    solid = pygame.mask.from_surface(sheet, SOLID_ALPHA - 1)
    if rows > 1:
        edges = [0] + _row_gaps(solid, rows) + [height]
        band = pygame.Rect(0, edges[row], width, edges[row + 1] - edges[row])
        sheet = sheet.subsurface(band)
        cropped = pygame.mask.Mask(band.size)
        cropped.draw(solid, (0, -band.top))
        solid = cropped

    masks = _figures(solid, columns, sheet)
    if not masks:
        return []
    pieces = []
    for mask in masks:
        box = mask.get_bounding_rects()
        box = box[0].unionall(box[1:])
        # Mimo postavu musi byt (0, 0, 0, 0) - zmenseni pak jde vratit na plne barvy.
        clean = mask.to_surface(setsurface=sheet, unsetcolor=(0, 0, 0, 0))
        trimmed = pygame.mask.Mask(box.size)
        trimmed.draw(mask, (-box.left, -box.top))
        pieces.append((clean.subsurface(box).copy(), trimmed))
    return pieces


def _row_gaps(solid: pygame.Mask, rows: int) -> list[int]:
    """Hranice mezi radky sheetu: nejprazdnejsi radek v okoli rovnomerneho deleni."""
    surface = solid.to_surface()
    height = surface.get_height()
    line = pygame.transform.smoothscale(surface, (1, height))
    profile = [line.get_at((0, y)).r for y in range(height)]
    reach = height // rows // 2
    result = []
    for i in range(1, rows):
        center = height * i // rows
        span = range(max(0, center - reach), min(height, center + reach))
        result.append(min(span, key=lambda y: (profile[y], abs(y - center))))
    return result


def _figures(solid: pygame.Mask, count: int, sheet: pygame.Surface) -> list[pygame.Mask]:
    """Masky jednotlivych postav v radku, zleva doprava.

    Postava je souvisly utvar (vlasy drzi na hlave). Drobnosti jsou sum a
    pryc; vetsi odlepeny kousek (pramen vlasu) patri nejblizsi postave. Kdyz
    se sousedni postavy dotykaji vlasy, utvar je sirsi nez jeden snimek a
    rozdeli se podle tel (_split).
    """
    parts = solid.connected_components(SPECK_MIN)
    if not parts:
        return []
    biggest = max(part.count() for part in parts)
    parts = [part for part in parts if part.count() >= biggest * SPECK_SHARE]

    expected = solid.get_size()[0] / count      # sirka jednoho snimku
    bodies, loose = [], []
    for part in parts:
        box = part.get_bounding_rects()
        width = box[0].unionall(box[1:]).width
        (bodies if width >= expected / 2 else loose).append([part, width, 1])
    if not bodies:
        return []

    # kolik snimku je v kterem utvaru - podle sirky, at jich je dohromady count
    for body in bodies:
        body[2] = max(1, round(body[1] / expected))
    while sum(body[2] for body in bodies) < count:
        max(bodies, key=lambda body: body[1] / body[2])[2] += 1
    while sum(body[2] for body in bodies) > count:
        candidates = [body for body in bodies if body[2] > 1]
        if not candidates:
            return []
        min(candidates, key=lambda body: body[1] / body[2])[2] -= 1

    clothes = _clothes_mask(sheet, solid)
    figures = []
    for part, _width, inside in bodies:
        if inside == 1:
            figures.append(part)
            continue
        split = _split(part, clothes, inside)
        if split is None:
            return []
        figures.extend(split)
    figures.sort(key=lambda mask: mask.centroid()[0])

    for part, _width, _inside in loose:
        x = part.centroid()[0]
        nearest = min(figures, key=lambda mask: abs(mask.centroid()[0] - x))
        nearest.draw(part, (0, 0))
    return figures


def _split(body: pygame.Mask, clothes: pygame.Mask, count: int) -> list[pygame.Mask] | None:
    """Rozdeli count srostlych postav podle tel.

    Tela se nikdy nedotykaji, jen konecky vlasu. Kazda postava proto roste
    od sveho obleceni po kresbe, pixel po pixelu, dokud se s ostatnimi
    nepotkaji - hranice padne na misto, kde se vlasy dotykaji.
    """
    cores = clothes.overlap_mask(body, (0, 0)).connected_components(SPECK_MIN)
    if len(cores) < count:
        return None
    biggest = max(core.count() for core in cores)
    cores = [core for core in cores if core.count() >= biggest * 0.05]
    if len(cores) < count:
        return None
    # mezi postavami jsou nejvetsi vodorovne mezery mezi kusy obleceni
    cores.sort(key=lambda core: core.centroid()[0])
    xs = [core.centroid()[0] for core in cores]
    widest = sorted(range(1, len(cores)), key=lambda i: xs[i] - xs[i - 1])[len(cores) - count:]
    seeds = []
    start = 0
    for end in sorted(widest) + [len(cores)]:
        seed = pygame.mask.Mask(body.get_size())
        for core in cores[start:end]:
            seed.draw(core, (0, 0))
        seeds.append(seed)
        start = end

    taken = pygame.mask.Mask(body.get_size())
    for seed in seeds:
        taken.draw(seed, (0, 0))
    growing = True
    while growing:
        growing = False
        for seed in seeds:
            ring = seed.copy()
            for step in GROW_STEPS:
                ring.draw(seed, step)
            ring = ring.overlap_mask(body, (0, 0))
            ring.erase(taken, (0, 0))
            if ring.count():
                seed.draw(ring, (0, 0))
                taken.draw(ring, (0, 0))
                growing = True
    return seeds


def _clothes_mask(image: pygame.Surface, solid: pygame.Mask) -> pygame.Mask:
    """Tmave obleceni (bunda, kalhoty, boty) - jen tam, kde je kresba."""
    clothes = pygame.mask.from_threshold(image, CLOTHES_COLOR, CLOTHES_RANGE)
    return clothes.overlap_mask(solid, (0, 0))


def _clothes_size(mask: pygame.Mask, image: pygame.Surface) -> float:
    """Odmocnina plochy obleceni - delka, ktera roste s meritkem kresby."""
    return math.sqrt(max(1, _clothes_mask(image, mask).count()))


def _shrink(image: pygame.Surface, mask: pygame.Mask, scale: float) -> Frame:
    """Zmensi snimek a urci jeho kotvu (stred obleceni, spodek podrazek)."""
    clothes = _clothes_mask(image, mask)
    center_x = clothes.centroid()[0] if clothes.count() else image.get_width() // 2

    size = (max(1, round(image.get_width() * scale)), max(1, round(image.get_height() * scale)))
    # Sample cell centres from the unmodified drawing. Averaging here would
    # mix eyelashes with skin or the dark jacket with Rose's pale hair.
    small = pygame.Surface(size, pygame.SRCALPHA)
    xs = [min(image.get_width() - 1, (2 * x + 1) * image.get_width() // (2 * size[0]))
          for x in range(size[0])]
    for y in range(size[1]):
        sy = min(image.get_height() - 1, (2 * y + 1) * image.get_height() // (2 * size[1]))
        for x, sx in enumerate(xs):
            r, g, b, a = image.get_at((sx, sy))
            if a >= EDGE_ALPHA:
                small.set_at((x, y), (r, g, b, 255))
    box = small.get_bounding_rect()
    return small, (round(center_x * scale), box.bottom if box.height else size[1])


def _report() -> None:
    """Diagnostika: python src/hero.py  ->  vypise cisla a ulozi hero_check.png."""
    pygame.init()
    pygame.display.set_mode((64, 64))
    _prepare()
    print(f"{'animace':10} {'snimku':>6} {'zdroj px':>9} {'meritko':>8} {'vyska px':>9}")
    rows = []
    for name in ANIMATIONS:
        key = (name, ANIMATIONS[name][4])
        shown = _frames.get(key, [])
        info = _info.get(name)
        if not shown or info is None:
            print(f"{name:10} chybi")
            continue
        height = _median([image.get_height() for image, _anchor in shown])
        print(f"{name:10} {len(shown):6d} {info['source']:9.0f} {info['scale']:8.3f} {height:9.0f}")
        rows.append((name, shown))

    if not rows:
        print("zadna animace se nenacetla - zkontroluj assets/character_01")
        return
    zoom = 4
    pad = 8
    width = max(sum(image.get_width() * zoom + pad for image, _a in shown) for _n, shown in rows) + pad
    height = sum(max(image.get_height() for image, _a in shown) * zoom + 28 for _n, shown in rows) + pad
    sheet = pygame.Surface((width, height))
    sheet.fill((40, 36, 52))
    font = pygame.font.Font(None, 22)
    y = pad
    for name, shown in rows:
        sheet.blit(font.render(name, True, (255, 230, 150)), (pad, y))
        y += 22
        x = pad
        for image, _anchor in shown:
            big = pygame.transform.scale(image, (image.get_width() * zoom, image.get_height() * zoom))
            sheet.blit(big, (x, y))
            x += big.get_width() + pad
        y += max(image.get_height() for image, _a in shown) * zoom + 6
    pygame.image.save(sheet, "hero_check.png")
    print("ulozeno: hero_check.png (kazdy snimek zvetseny 4x, bez vyhlazeni)")


def _median(values: list[float]) -> float:
    ordered = sorted(values)
    return ordered[len(ordered) // 2] if ordered else 1.0


if __name__ == "__main__":
    _report()

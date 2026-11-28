"""Kosmeticky satnik Rose.

Odemcene outfity jsou jen vizualni, ale na rozdil od puvodni verze nejde jen o
prebarveni. Kazdy outfit pridava samostatne pixel-art vrstvy (kapuce, plaste,
lem satu, halo, kvety, zvonecky...) a tim meni i siluetu. Zachovavaji se vsak
vlasy, oblicej, proporce, animace i kotveni puvodni postavy.
"""
from __future__ import annotations

import pygame

# key, Czech display name, blouse, leggings, trim, wings, description
COSTUMES = {
    "default": ("Původní Rose", (33, 45, 68), (26, 25, 38), (112, 128, 152), (230, 199, 158), "Původní vzhled Rose."),
    "fallen": ("Fallen Hoodie", (46, 39, 79), (27, 26, 49), (149, 110, 194), (176, 146, 204), "Velká kapuce, dlouhá mikina a tlumené noční tóny."),
    "chapel": ("Chapel Remnant", (207, 199, 214), (109, 101, 135), (229, 184, 97), (245, 231, 205), "Světlé šaty, závoj a zlatý lem staré kaple."),
    "wander": ("Wanderveil", (83, 110, 111), (42, 57, 70), (183, 155, 126), (174, 211, 196), "Cestovní plášť, šála a brašna poutnice."),
    "thorn": ("Thornbound Grace", (99, 35, 69), (49, 23, 48), (171, 83, 117), (176, 111, 148), "Gotické šaty s trny a růžemi."),
    "astral": ("Astral Veil", (66, 37, 111), (25, 23, 67), (177, 150, 253), (155, 124, 245), "Hvězdný plášť a astrální záře."),
    "bell": ("Bellkeeper Rose", (68, 57, 72), (31, 31, 42), (199, 154, 77), (196, 166, 107), "Zvonový plášť a starozlaté ozdoby."),
    "midnight": ("Midnight Bloom", (57, 27, 77), (24, 20, 39), (219, 103, 172), (171, 93, 188), "Noční květy, koruna a dlouhá sukně."),
    "sleepwear": ("Halo Sleepwear", (181, 167, 213), (133, 122, 172), (251, 218, 170), (238, 221, 243), "Měkká hoodie nightdress se svatozáří a bambulkami."),
    "velvet": ("Velvet Nocturne", (113, 35, 62), (35, 21, 38), (219, 165, 159), (153, 96, 137), "Sametové šaty, dlouhý plášť a mašle."),
}

# index: 0-based poradi zlatych truhel zleva nahoru v level.chests
LOCATIONS = {
    1: [(0, "fallen")],
    4: [(0, "chapel")],
    8: [(0, "wander")],
    12: [(0, "thorn")],
    16: [(0, "astral")],
    105: [(0, "bell")],
    5: [(1, "midnight")],
    10: [(0, "sleepwear")],
    19: [(0, "velvet")],
}


def chest_costume(level, chest):
    if not chest.golden:
        return None
    gold = [c for c in level.chests if c.golden]
    try:
        index = gold.index(chest)
    except ValueError:
        return None
    return dict(LOCATIONS.get(level.index, ())).get(index)


def unlocked(inventory):
    return ["default"] + [name for name in COSTUMES if name != "default" and name in inventory.outfits_unlocked]


_sprite_cache: dict[tuple[int, str, str, int], tuple[pygame.Surface, tuple[int, int]]] = {}
_ALPHA = 100
_PAD_X = 14
_PAD_TOP = 16
_PAD_BOTTOM = 10


def _shade(color, factor: float) -> tuple[int, int, int]:
    return tuple(max(0, min(255, int(c * factor))) for c in color)


def _lerp(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return tuple(int(x + (y - x) * t) for x, y in zip(a, b))


def _inside(surf: pygame.Surface, x: int, y: int) -> bool:
    return 0 <= x < surf.get_width() and 0 <= y < surf.get_height()


def _put(surf: pygame.Surface, x: int, y: int, color, size: int = 1) -> None:
    for oy in range(size):
        for ox in range(size):
            px, py = x + ox, y + oy
            if _inside(surf, px, py):
                surf.set_at((px, py), color)


def _tiny_flower(surf, x, y, petal, center):
    for dx, dy in ((0, -1), (-1, 0), (1, 0), (0, 1)):
        _put(surf, x + dx, y + dy, (*petal, 230))
    _put(surf, x, y, (*center, 255))


def _recolor_base(source: pygame.Surface, upper, lower) -> pygame.Surface:
    sprite = source.copy()
    width, height = source.get_size()
    for y in range(height):
        for x in range(width):
            r, g, b, a = source.get_at((x, y))
            if a < _ALPHA:
                continue
            # tmava modra vrchni cast (mikina / bunda)
            if 12 < r < 113 and 12 < g < 125 and 18 < b < 155 and b > r * 1.12 and b > g * 1.02:
                lum = max(0.39, min(1.26, (r + g + b) / 155))
                color = tuple(min(255, int(c * lum)) for c in upper)
                sprite.set_at((x, y), (*color, a))
            # kalhoty a tmave casti dole
            elif 7 < r < 76 and 5 < g < 80 and 9 < b < 110 and b <= r * 1.5 and b <= g * 1.5:
                lum = max(0.48, min(1.32, (r + g + b) / 95))
                color = tuple(min(255, int(c * lum)) for c in lower)
                sprite.set_at((x, y), (*color, a))
    return sprite


def _recolor_wings(target: pygame.Surface, wings, cx: int, cy: int, animation: str) -> None:
    """Prebarvi pera kridel (jen pri glide) do odstinu outfitu.

    Cte i zapisuje na canvas, kam je uz postava vykreslena - diri se tedy
    jeho souradnicemi, ne puvodnim (mensim) snimkem.
    """
    if animation != "glide":
        return
    width, height = target.get_size()
    min_y = max(0, cy - 54)
    max_y = min(height, cy - 14)
    for y in range(min_y, max_y):
        for x in range(width):
            if abs(x - cx) < 23:
                continue
            r, g, b, a = target.get_at((x, y))
            if a > 180 and r > 105 and g > 79 and r >= b:
                target.set_at((x, y), ((r * 3 + wings[0]) // 4, (g * 3 + wings[1]) // 4, (b * 3 + wings[2]) // 4, a))


def _make_canvas(sprite: pygame.Surface, anchor: tuple[int, int]):
    canvas = pygame.Surface((sprite.get_width() + _PAD_X * 2, sprite.get_height() + _PAD_TOP + _PAD_BOTTOM), pygame.SRCALPHA)
    canvas.blit(sprite, (_PAD_X, _PAD_TOP))
    return canvas, (_PAD_X + anchor[0], _PAD_TOP + anchor[1])


def _cloak(canvas, cx, cy, body, *, top=-56, half_top=11, half_bot=17, bottom=-12, alpha=225):
    """Stinovany plast za telem - nasvicena leva hrana, stineny pravy okraj a
    par zahybu, aby neslehl do ploche skvrny."""
    mid = _shade(body, 0.6)
    dk = _shade(body, 0.42)
    lt = _shade(body, 0.8)
    pygame.draw.polygon(canvas, (*mid, alpha), [(cx - half_top, cy + top), (cx + half_top, cy + top), (cx + half_bot, cy + bottom), (cx - half_bot, cy + bottom)])
    pygame.draw.polygon(canvas, (*lt, alpha), [(cx - half_top, cy + top), (cx - half_top + 3, cy + top), (cx - half_bot + 4, cy + bottom), (cx - half_bot, cy + bottom)])
    pygame.draw.polygon(canvas, (*dk, alpha), [(cx + half_top - 3, cy + top), (cx + half_top, cy + top), (cx + half_bot, cy + bottom), (cx + half_bot - 4, cy + bottom)])
    for fx in (-5, 5):
        x2 = cx + int(fx * half_bot / max(1, half_top))
        pygame.draw.line(canvas, (*dk, 150), (cx + fx, cy + top + 6), (x2, cy + bottom - 2), 1)


def _dress(canvas, cx, cy, body, trim, *, top=-34, waist=8, hem=13, hemy=-11, point=-6, hem_line=True):
    """Stinovane saty pres nohy - zuzene v pasu, rozsirene dole, s nasvicenym
    panelem, zahyby a lemem. Boty zustavaji videt pod lemem."""
    lt = _shade(body, 1.22)
    dk = _shade(body, 0.66)
    pts = [(cx - waist, cy + top), (cx + waist, cy + top), (cx + hem, cy + hemy), (cx, cy + point), (cx - hem, cy + hemy)]
    pygame.draw.polygon(canvas, (*body, 250), pts)
    pygame.draw.polygon(canvas, (*lt, 150), [(cx - waist, cy + top), (cx - waist + 4, cy + top), (cx - hem + 5, cy + hemy), (cx - hem, cy + hemy)])
    for fx in (-4, 2, 7):
        x2 = cx + int(fx * hem / max(1, waist))
        pygame.draw.line(canvas, (*dk, 140), (cx + fx, cy + top + 4), (x2, cy + hemy - 1), 1)
    if hem_line:
        pygame.draw.lines(canvas, (*trim, 240), False, [(cx - hem, cy + hemy), (cx, cy + point), (cx + hem, cy + hemy)], 1)


def _bodice(canvas, cx, cy, body, *, top=-45, bottom=-22, half_top=8, half_bot=11):
    """Mikina/zivurtek pres trup - mirne rozsireny lem, nasvicena leva strana,
    stineny pravy okraj, stredni sev a lem, aby to nebyl placaty obdelnik."""
    lt = _shade(body, 1.2)
    dk = _shade(body, 0.64)
    md = _shade(body, 0.86)
    pts = [(cx - half_top, cy + top), (cx + half_top, cy + top), (cx + half_bot, cy + bottom), (cx - half_bot, cy + bottom)]
    pygame.draw.polygon(canvas, (*body, 248), pts)
    pygame.draw.polygon(canvas, (*lt, 165), [(cx - half_top, cy + top), (cx - half_top + 3, cy + top), (cx - half_bot + 3, cy + bottom), (cx - half_bot, cy + bottom)])
    pygame.draw.polygon(canvas, (*dk, 150), [(cx + half_top - 3, cy + top), (cx + half_top, cy + top), (cx + half_bot, cy + bottom), (cx + half_bot - 3, cy + bottom)])
    pygame.draw.line(canvas, (*dk, 120), (cx, cy + top + 2), (cx, cy + bottom - 1), 1)
    pygame.draw.line(canvas, (*md, 210), (cx - half_bot, cy + bottom), (cx + half_bot, cy + bottom), 1)


def _hood(canvas, cx, cy, body, trim):
    """Splihla kapuce slozena za krkem a rameny."""
    dk = _shade(body, 0.52)
    lt = _shade(body, 0.86)
    pygame.draw.polygon(canvas, (*dk, 235), [(cx - 12, cy - 54), (cx + 12, cy - 54), (cx + 14, cy - 40), (cx - 14, cy - 40)])
    pygame.draw.polygon(canvas, (*lt, 235), [(cx - 10, cy - 53), (cx + 10, cy - 53), (cx + 11, cy - 44), (cx - 11, cy - 44)])
    pygame.draw.line(canvas, (*trim, 170), (cx - 11, cy - 44), (cx + 11, cy - 44), 1)


def _draw_back(canvas: pygame.Surface, outfit: str, cx: int, cy: int, facing: int, upper, lower, trim, wings, animation: str):
    glow = _lerp(trim, wings, 0.45)

    if outfit == "fallen":
        _cloak(canvas, cx, cy, upper, top=-50, half_top=12, half_bot=15, bottom=-18, alpha=230)
        _hood(canvas, cx, cy, upper, trim)
    elif outfit == "chapel":
        _cloak(canvas, cx, cy, _shade(upper, 1.04), top=-52, half_top=10, half_bot=17, bottom=-8, alpha=175)
        pygame.draw.ellipse(canvas, (*trim, 160), (cx - 12, cy - 55, 24, 7))  # zavoj za hlavou
        pygame.draw.ellipse(canvas, (*trim, 230), (cx - 11, cy - 69, 22, 6), 1)  # svatozar
    elif outfit == "wander":
        # plast prehozeny pres jedno rameno (asymetricky)
        _cloak(canvas, cx, cy, upper, top=-54, half_top=13, half_bot=18, bottom=-16, alpha=225)
        pygame.draw.polygon(canvas, (*_shade(upper, 0.5), 220), [(cx + 2, cy - 54), (cx + 15, cy - 50), (cx + 19, cy - 20), (cx + 4, cy - 16)])
    elif outfit == "thorn":
        _cloak(canvas, cx, cy, upper, top=-54, half_top=12, half_bot=16, bottom=-15, alpha=225)
        for pts in (((cx - 14, cy - 42), (cx - 19, cy - 35), (cx - 15, cy - 30)), ((cx + 14, cy - 41), (cx + 19, cy - 36), (cx + 15, cy - 29))):
            pygame.draw.lines(canvas, trim, False, pts, 1)
    elif outfit == "astral":
        _cloak(canvas, cx, cy, upper, top=-56, half_top=12, half_bot=18, bottom=-10, alpha=210)
        for dx, dy in ((-16, -48), (18, -38), (-10, -24), (13, -18)):
            for ox, oy, a in ((0, 0, 235), (-1, 0, 190), (1, 0, 190), (0, -1, 190), (0, 1, 190)):
                _put(canvas, cx + dx + ox, cy + dy + oy, (*glow, a), 1)
    elif outfit == "bell":
        _cloak(canvas, cx, cy, upper, top=-55, half_top=13, half_bot=18, bottom=-13, alpha=225)
        # zvednuty limec
        pygame.draw.polygon(canvas, (*_shade(upper, 0.5), 235), [(cx - 10, cy - 60), (cx + 10, cy - 60), (cx + 14, cy - 46), (cx - 14, cy - 46)])
        pygame.draw.line(canvas, (*trim, 210), (cx - 13, cy - 47), (cx + 13, cy - 47), 1)
    elif outfit == "midnight":
        _cloak(canvas, cx, cy, upper, top=-55, half_top=13, half_bot=19, bottom=-12, alpha=225)
        # korunka z kvetu
        for dx in (-7, 0, 7):
            _tiny_flower(canvas, cx + dx, cy - 64, trim, _shade(trim, 0.6))
        for dx, dy in ((-15, -30), (16, -34)):
            _tiny_flower(canvas, cx + dx, cy + dy, trim, _shade(trim, 0.6))
    elif outfit == "sleepwear":
        pygame.draw.ellipse(canvas, (*trim, 235), (cx - 12, cy - 69, 24, 6), 1)  # svatozar
        _cloak(canvas, cx, cy, _shade(upper, 0.92), top=-53, half_top=11, half_bot=16, bottom=-16, alpha=215)
    elif outfit == "velvet":
        _cloak(canvas, cx, cy, upper, top=-56, half_top=14, half_bot=20, bottom=-12, alpha=225)
        # zlaty lem u krku plaste
        pygame.draw.line(canvas, (*_shade(trim, 0.8), 210), (cx - 8, cy - 54), (cx + 8, cy - 54), 1)


def _draw_front(canvas: pygame.Surface, outfit: str, cx: int, cy: int, facing: int, upper, lower, trim, wings, animation: str):
    shadow = _shade(lower, 0.86)

    if outfit == "fallen":
        # dlouha mikina - trup + kapsa + stahovaci snurky
        _bodice(canvas, cx, cy, upper, top=-46, bottom=-21, half_top=8, half_bot=11)
        pygame.draw.rect(canvas, (*_shade(upper, 0.78), 235), (cx - 6, cy - 30, 12, 7), 1)  # klokani kapsa
        pygame.draw.line(canvas, (*trim, 230), (cx - 3, cy - 44), (cx - 3, cy - 33), 1)
        pygame.draw.line(canvas, (*trim, 230), (cx + 3, cy - 44), (cx + 3, cy - 33), 1)
        _put(canvas, cx - 3, cy - 32, (*trim, 240))
        _put(canvas, cx + 3, cy - 32, (*trim, 240))
    elif outfit == "chapel":
        _dress(canvas, cx, cy, _shade(upper, 1.0), trim, top=-36, waist=8, hem=13, hemy=-10, point=-5)
        # zlaty krizek na zivurtku
        pygame.draw.line(canvas, (*trim, 250), (cx, cy - 33), (cx, cy - 18), 1)
        pygame.draw.line(canvas, (*trim, 240), (cx - 3, cy - 27), (cx + 3, cy - 27), 1)
    elif outfit == "wander":
        # sala kolem krku + popruh brasny + brasna u boku
        pygame.draw.line(canvas, (*_shade(upper, 1.15), 245), (cx - 7, cy - 45), (cx + 7, cy - 43), 2)
        _put(canvas, cx - 7, cy - 42, (*_shade(upper, 1.15), 235))
        _put(canvas, cx - 6, cy - 39, (*_shade(upper, 1.15), 210))
        pygame.draw.line(canvas, (*trim, 235), (cx - 8 * facing, cy - 44), (cx + 9 * facing, cy - 22), 1)
        bag_x = cx + (5 if facing > 0 else -12)
        pygame.draw.rect(canvas, (*shadow, 240), (bag_x, cy - 24, 8, 8))
        pygame.draw.rect(canvas, (*_shade(lower, 1.1), 220), (bag_x, cy - 24, 8, 3))
        pygame.draw.line(canvas, (*trim, 210), (bag_x + 3, cy - 24), (bag_x + 3, cy - 21), 1)
    elif outfit == "thorn":
        _dress(canvas, cx, cy, lower, trim, top=-35, waist=8, hem=13, hemy=-10, point=-5)
        pygame.draw.lines(canvas, (*trim, 240), False, [(cx - 8, cy - 31), (cx - 3, cy - 25), (cx - 6, cy - 19)], 1)
        pygame.draw.lines(canvas, (*trim, 240), False, [(cx + 8, cy - 30), (cx + 3, cy - 24), (cx + 6, cy - 18)], 1)
        _tiny_flower(canvas, cx - 8, cy - 27, trim, _shade(trim, 0.55))
        _tiny_flower(canvas, cx + 8, cy - 26, trim, _shade(trim, 0.55))
    elif outfit == "astral":
        _dress(canvas, cx, cy, lower, trim, top=-35, waist=8, hem=13, hemy=-10, point=-5)
        pygame.draw.line(canvas, (*trim, 150), (cx, cy - 32), (cx, cy - 13), 1)
        for dx, dy in ((-6, -29), (6, -24), (-3, -18), (7, -15)):
            _put(canvas, cx + dx, cy + dy, (*trim, 255))
            for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                _put(canvas, cx + dx + ox, cy + dy + oy, (*trim, 150))
    elif outfit == "bell":
        _dress(canvas, cx, cy, lower, trim, top=-35, waist=8, hem=14, hemy=-11, point=-6, hem_line=False)
        pygame.draw.line(canvas, (*trim, 235), (cx - 6, cy - 28), (cx + 6, cy - 28), 1)
        pygame.draw.line(canvas, (*trim, 215), (cx - 8, cy - 18), (cx + 8, cy - 18), 1)
        for bx in (-8, 0, 8):  # zvonecky na lemu
            pygame.draw.circle(canvas, (*trim, 245), (cx + bx, cy - 12), 2)
            _put(canvas, cx + bx, cy - 15, (*_shade(trim, 1.2), 255))
            _put(canvas, cx + bx, cy - 9, (*_shade(trim, 0.5), 255))
    elif outfit == "midnight":
        _dress(canvas, cx, cy, lower, trim, top=-35, waist=8, hem=14, hemy=-10, point=-5)
        _tiny_flower(canvas, cx - 4, cy - 30, trim, _shade(trim, 0.55))
        _tiny_flower(canvas, cx + 5, cy - 23, trim, _shade(trim, 0.55))
        _tiny_flower(canvas, cx - 1, cy - 16, trim, _shade(trim, 0.55))
    elif outfit == "sleepwear":
        # mekka hoodie nocni kosile + bambulky
        _bodice(canvas, cx, cy, upper, top=-45, bottom=-19, half_top=8, half_bot=11)
        pygame.draw.line(canvas, (*trim, 220), (cx - 8, cy - 20), (cx + 8, cy - 20), 1)
        pygame.draw.line(canvas, (*trim, 245), (cx - 5, cy - 30), (cx - 9, cy - 20), 1)
        pygame.draw.line(canvas, (*trim, 245), (cx + 5, cy - 30), (cx + 9, cy - 20), 1)
        pygame.draw.circle(canvas, (*trim, 250), (cx - 9, cy - 19), 2)
        pygame.draw.circle(canvas, (*trim, 250), (cx + 9, cy - 19), 2)
        pygame.draw.line(canvas, (*trim, 210), (cx - 7, cy - 44), (cx + 7, cy - 44), 1)
    elif outfit == "velvet":
        _dress(canvas, cx, cy, lower, trim, top=-35, waist=9, hem=14, hemy=-11, point=-6)
        # masle na hrudi
        pygame.draw.polygon(canvas, (*trim, 240), [(cx, cy - 33), (cx - 5, cy - 37), (cx - 4, cy - 30), (cx, cy - 32), (cx + 4, cy - 30), (cx + 5, cy - 37)])
        _put(canvas, cx, cy - 33, (*_shade(trim, 0.6), 255))
        # sametovy lesk na sukni
        pygame.draw.line(canvas, (*_shade(lower, 1.3), 120), (cx - 3, cy - 30), (cx - 6, cy - 14), 1)
        _put(canvas, cx - 7, cy - 24, (*trim, 235))
        _put(canvas, cx + 7, cy - 20, (*trim, 235))


def _style_frame(image: pygame.Surface, anchor: tuple[int, int], outfit: str, animation: str, facing: int):
    if outfit == "default" or outfit not in COSTUMES:
        return image, anchor
    key = (id(image), outfit, animation, 1 if facing > 0 else -1)
    if key in _sprite_cache:
        return _sprite_cache[key]

    _name, upper, lower, trim, wings, _desc = COSTUMES[outfit]
    base = _recolor_base(image.convert_alpha(), upper, lower)
    canvas, new_anchor = _make_canvas(base, anchor)
    cx, cy = new_anchor

    _draw_back(canvas, outfit, cx, cy, facing, upper, lower, trim, wings, animation)
    canvas.blit(base, (_PAD_X, _PAD_TOP))
    _recolor_wings(canvas, wings, cx, cy, animation)
    _draw_front(canvas, outfit, cx, cy, facing, upper, lower, trim, wings, animation)

    _sprite_cache[key] = (canvas, new_anchor)
    return canvas, new_anchor


def frames(name, facing, outfit):
    from src import hero

    original = hero.frames(name, facing)
    if outfit not in COSTUMES or outfit == "default":
        return original
    return [_style_frame(image, anchor, outfit, name, facing) for image, anchor in original]

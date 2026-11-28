"""Pixel widgets for menus and the field HUD."""

import pygame

from src import art, dialogue, fonts, keybinds

INK = (29, 24, 32)
PANEL = (41, 34, 44)
ROW = (52, 43, 55)
EDGE = (82, 68, 83)
PAPER = (249, 241, 232)
MUTED = (202, 184, 196)
MINT = (151, 223, 192)
DEEP = (26, 49, 42)
ROSE = (241, 151, 151)


def text(surface, value, x, y, size=16, color=PAPER, anchor="topleft"):
    glyphs = fonts.get(size).render(str(value), color, outline_width=0)
    rect = glyphs.get_rect(**{anchor: (x, y)})
    surface.blit(glyphs, rect)
    return rect


def box(surface, rect, fill=PANEL, edge=EDGE, cut=4):
    rect = pygame.Rect(rect)
    def corners(r, c):
        x, y, w, h = r
        return [(x+c,y),(x+w-1-c,y),(x+w-1,y+c),(x+w-1,y+h-1-c),
                (x+w-1-c,y+h-1),(x+c,y+h-1),(x,y+h-1-c),(x,y+c)]
    pygame.draw.polygon(surface, edge, corners(rect, cut))
    pygame.draw.polygon(surface, fill, corners(rect.inflate(-2,-2), max(0,cut-1)))


def focus(surface, rect, chosen):
    box(surface, rect, MINT if chosen else ROW, MINT if chosen else ROW)
    return DEEP if chosen else PAPER


def key(action):
    keys = keybinds.keys_for(action)
    return keybinds.key_label(keys[0]) if keys else "-"


def hints(surface, pairs, x, y):
    for button, label in pairs:
        w = fonts.get(16).size(button)[0] + 14
        box(surface, (x, y, w, 24), ROW, EDGE, 2)
        text(surface, button, x+w//2, y+12, 16, PAPER, "center")
        end = text(surface, label, x+w+7, y+12, 16, MUTED, "midleft")
        x = end.right + 22


def window(surface, title, width, height, veil=True):
    if veil:
        shade = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        shade.fill((*INK, 185))
        surface.blit(shade, (0, 0))
    rect = pygame.Rect(0, 0, min(width,surface.get_width()-32), height)
    rect.center = surface.get_rect().center
    box(surface, rect.move(4,5), INK, INK, 8)
    box(surface, rect, PANEL, EDGE, 8)
    x, y = rect.x+26, rect.y+16
    text(surface, title, x, y, 32)
    surface.fill(EDGE, (x,rect.y+58,rect.width-52,1))
    surface.fill(MINT, (x,rect.y+57,40,3))
    return rect


def paragraph(surface, message, x, y, width, color=PAPER, step=23):
    for line in dialogue.wrap_px(message, fonts.get(16), width):
        text(surface, line, x, y, 16, color)
        y += step
    return y


def item_icon(surface, filename, rect):
    icon = art.item_sprite(filename)
    if icon is None:
        return
    source = icon.get_bounding_rect(min_alpha=32)
    if not source.width or not source.height:
        return
    target = source.fit(rect)
    surface.blit(pygame.transform.scale(icon.subsurface(source), target.size), target)


def meter(surface, rect, value, maximum, color=MINT):
    pygame.draw.rect(surface, EDGE, rect)
    filled = min(rect.width, max(0, round(rect.width * value / max(maximum,1))))
    if filled:
        surface.fill(color, (rect.x, rect.y, filled, rect.height))


def field_background(size):
    backdrop = pygame.Surface(size)
    backdrop.fill(INK)
    scene = art.load("scenery/depth_grove.png")
    if scene is not None:
        area = scene.get_rect()
        area.centerx = scene.get_width()//2
        backdrop.blit(scene, ((size[0]-area.width)//2,(size[1]-area.height)//2))
    return backdrop

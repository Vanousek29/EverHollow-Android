"""Průsmyk zapomenutých zvonů: bells, environmental storytelling and finale.

Only the new 105th map imports these objects. No existing act mechanics change.
"""

import math
import pygame

from src import art, fonts
from src.settings import TILE_SIZE

MAP = 105
BELL_COLORS = ((196, 154, 213), (139, 199, 207), (237, 178, 123))


class Bell:
    """Permanent interactable switch, deliberately using the level trigger API."""
    def __init__(self, x: int, y: int, group: int):
        self.group = group
        self.rect = pygame.Rect(x, y, TILE_SIZE, TILE_SIZE)
        self.rung = False
        self.pulse = 0

    def near(self, player) -> bool:
        return (abs(player.rect.centerx - self.rect.centerx) <= 46
                and abs(player.rect.bottom - self.rect.bottom) < TILE_SIZE * 2)

    def ring(self) -> bool:
        if self.rung:
            return False
        self.rung = True
        self.pulse = 86
        return True

    def update(self) -> None:
        self.pulse = max(0, self.pulse - 1)

    def draw(self, surface: pygame.Surface, camera, player=None) -> None:
        foot = camera.apply(self.rect)
        x, y = foot.centerx, foot.bottom
        frame = art.load('biomes/bell_pass/bell_frame.png')
        body = art.load('biomes/bell_pass/bell_body.png')
        surface.blit(frame, frame.get_rect(midbottom=(x, y + 3)))
        offset = math.sin((86 - self.pulse) * 0.29) * 9 * self.pulse / 86 if self.pulse else math.sin(self.group * 2) * 1.1
        rotated = pygame.transform.rotate(body, offset)
        surface.blit(rotated, rotated.get_rect(center=(x, y - 63)))
        tint = BELL_COLORS[self.group]
        if self.rung:
            pygame.draw.circle(surface, tint, (x, y - 63), 3)
            for step in range(3):
                k = self.pulse - step * 19
                if k > 0:
                    radius = int((86 - k) * 1.3 + 12)
                    if radius < 120:
                        pygame.draw.arc(surface, tint,
                            (x - radius, y - 63 - radius, radius*2, radius*2),
                            -1.05, 1.05, max(1, 3-step))
        elif player is not None and self.near(player):
            label = fonts.get(15).render('E  ZAZVONIT', (241, 213, 177))
            surface.blit(label, label.get_rect(center=(x, y - 118)))


def backdrop(surface: pygame.Surface, camera, pixel_width: int, clock: int) -> None:
    """Parallax castle and individual ruined arches, all planted into world rock.

    The castle is buried by the terrain layer drawn later; it never hangs
    above the player as a freestanding cut-out.
    """
    w, h = surface.get_size()
    castle = art.load('biomes/bell_pass/castle.png')
    span = max(1, pixel_width - w)
    progress = max(0, min(1, camera.x / span))
    # Quantised zoom keeps the cache to sixteen pictures instead of one per frame.
    scale = 0.82 + 0.80 * (round(progress * 15) / 15)
    cw, ch = round(castle.get_width()*scale), round(castle.get_height()*scale)
    picture = art.cached(f'bell-pass-castle:{cw}:{ch}')
    if picture is None:
        picture = pygame.transform.scale(castle, (cw, ch))
        art.store(f'bell-pass-castle:{cw}:{ch}', picture)
    far_floor = 21*TILE_SIZE - int(camera.y) + 58
    # Slow parallax makes the castle appear much closer at the end.
    bx = round(w*.86 - cw*.60 - camera.x * .042)
    surface.blit(picture, picture.get_rect(midbottom=(bx, far_floor)))
    ruined_arch = art.load('biomes/bell_pass/ruined_arch.png')
    spire = art.load('biomes/bell_pass/spire.png')
    for world_x, ground_row, kind in (
        (12*32, 21, 'arch'), (53*32, 21, 'spire'),
        (70*32, 21, 'arch'), (109*32, 21, 'spire'),
        (143*32, 17, 'arch'), (169*32, 21, 'spire')):
        img = ruined_arch if kind == 'arch' else spire
        x = round(world_x - camera.x * .78)
        y = ground_row*32 - camera.y + 15
        if -img.get_width() < x < w + img.get_width():
            surface.blit(img, img.get_rect(midbottom=(x, round(y))))
    # Three depth layers of drifting pale violet dust; restrained, not cluttered.
    for i in range(30):
        x = int((i*137 - camera.x*.3 + clock*(.08+(i%3)*.04)) % (w+80)) - 40
        y = int((i*47 + 36*math.sin(clock*.008+i)) % max(1,h-45))
        surface.fill(((166, 125, 189) if i%4 else (209, 171, 182)), (x,y,2,2))


class GateVision:
    """Short skippable, text-led cinematic. Leaves story answers for the castle."""
    DURATION = 420
    LINES = (
        'Tři zvony utichly.',
        'Ze zdí hradu se však ozval čtvrtý.',
        'Někdo uvnitř už o Rose ví.',
    )

    def __init__(self):
        self.frame = 0

    def advance(self) -> bool:
        self.frame += 1
        return self.frame >= self.DURATION

    def draw(self, surface: pygame.Surface) -> None:
        w, h = surface.get_size()
        alpha = min(178, self.frame*6, (self.DURATION-self.frame)*7)
        dark = pygame.Surface((w,h), pygame.SRCALPHA)
        dark.fill((11, 7, 25, max(0, alpha)))
        surface.blit(dark, (0,0))
        pygame.draw.rect(surface, (15, 10, 26), (0,0,w,46))
        pygame.draw.rect(surface, (15, 10, 26), (0,h-60,w,60))
        ix = min(2, self.frame//137)
        line = self.LINES[ix]
        start = ix * 137 + 22
        reveal = max(0, (self.frame-start)//3)
        line = line[:reveal]
        if line:
            rendered = fonts.get(25).render(line, (240, 223, 228), shadow=(38, 22, 54))
            surface.blit(rendered, rendered.get_rect(center=(w//2, h-90)))
        if self.frame > 330:
            hint = fonts.get(14).render('Na druhé straně hradeb čekají odpovědi.', (188, 159, 199))
            surface.blit(hint, hint.get_rect(center=(w//2, h-27)))

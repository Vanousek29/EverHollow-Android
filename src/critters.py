"""Zvirena do pozadi levelu: netopyri, svetlusky, duchove, slimaci.

Nic z toho hraci neublizi - podle konceptu hry nejsou bezni nepratele,
nebezpeci jsou bodce, propasti a bossove. Zvirena je tu jen proto, aby
jeskyne nebyla mrtva a kazdy level mel jiny zivot: v prvnim aktu netopyri,
u vody svetlusky, v hloubce duchove.

Letajici (`Critter`) blouma mezi dvema body a vlni se; sedici (`Sitter`)
stoji na rimse a jen se animuje.
"""

import math
import random

import pygame

from src import art, lighting
from src.settings import TILE_SIZE, color


class Critter:
    """Letajici tvor. Krouzi mezi `left` a `right` ve vysce `y`."""

    SPEEDS = {"bats": 1.6, "flies": 0.9, "ghosts": 0.5}
    SIZES = {"bats": 30, "flies": 22, "ghosts": 34}
    ALPHAS = {"bats": 235, "flies": 220, "ghosts": 150}
    GLOW = {"flies": (255, 244, 170), "ghosts": (170, 200, 255)}

    def __init__(self, kind: str, left: int, right: int, y: int, seed: int):
        self.kind = kind
        self.left = left
        self.right = right
        self.base_y = y
        rng = random.Random(seed)
        self.x = float(rng.randint(left, right))
        self.y = float(y)
        self.dir = rng.choice((-1, 1))
        self.speed = self.SPEEDS.get(kind, 1.0) * rng.uniform(0.8, 1.25)
        self.phase = rng.uniform(0, math.tau)
        self.wobble = rng.uniform(8, 22)
        self.frame_offset = rng.randrange(8)
        self.frames = self._frames(kind)

    @classmethod
    def _frames(cls, kind: str) -> list[pygame.Surface]:
        key = f"critter:{kind}"
        cached = art.cached(key)
        if cached is not None:
            return cached
        frames = []
        height = cls.SIZES.get(kind, 28)
        for path in art.CRITTER_FRAMES.get(kind, []):
            source = art.load(path)
            if source is None:
                continue
            box = source.get_bounding_rect()
            piece = source.subsurface(box).copy()
            scale = height / max(1, piece.get_height())
            frames.append(pygame.transform.scale(
                piece, (max(1, int(piece.get_width() * scale)), height)
            ))
        art.store(key, frames)
        return frames

    def update(self, clock: int) -> None:
        self.x += self.dir * self.speed
        if self.x < self.left:
            self.x = float(self.left)
            self.dir = 1
        elif self.x > self.right:
            self.x = float(self.right)
            self.dir = -1
        self.y = self.base_y + math.sin(clock * 0.04 + self.phase) * self.wobble

    def draw(self, surface: pygame.Surface, camera, clock: int) -> None:
        if not self.frames:
            return
        rate = 6 if self.kind == "bats" else 10
        frame = self.frames[((clock + self.frame_offset) // rate) % len(self.frames)]
        if self.dir > 0:
            frame = pygame.transform.flip(frame, True, False)
        rect = camera.apply(pygame.Rect(int(self.x), int(self.y), 1, 1))
        shown = frame
        alpha = self.ALPHAS.get(self.kind, 255)
        if alpha < 255:
            shown = frame.copy()
            shown.set_alpha(alpha)
        surface.blit(shown, (rect.x - frame.get_width() // 2, rect.y - frame.get_height() // 2))

    def add_light(self, scene, camera) -> None:
        tint = self.GLOW.get(self.kind)
        if tint is None:
            return
        rect = camera.apply(pygame.Rect(int(self.x), int(self.y), 1, 1))
        radius = 40 if self.kind == "flies" else 70
        scene.add(lighting.Light(rect.x, rect.y, radius, tint, flicker=0.3, strength=0.6))


class Sitter:
    """Tvor sedici na rimse - slimak, hlemyzd. Jen se hybe na miste."""

    SIZES = {"slime": 26, "snail": 24, "blob": 26}

    def __init__(self, kind: str, x: int, ground_y: int, seed: int):
        self.kind = kind
        self.frames = self._frames(kind)
        rng = random.Random(seed)
        self.flip = rng.random() < 0.5
        self.frame_offset = rng.randrange(30)
        width = self.frames[0].get_width() if self.frames else 24
        height = self.frames[0].get_height() if self.frames else 24
        self.rect = pygame.Rect(x + TILE_SIZE // 2 - width // 2, ground_y - height + 2, width, height)

    @classmethod
    def _frames(cls, kind: str) -> list[pygame.Surface]:
        key = f"sitter:{kind}"
        cached = art.cached(key)
        if cached is not None:
            return cached
        frames = []
        height = cls.SIZES.get(kind, 24)
        for path in art.SITTER_FRAMES.get(kind, []):
            source = art.load(path)
            if source is None:
                continue
            # bez prusvitneho smeti pod brichem - jinak by slimak visel
            piece = art.clean(source)
            scale = height / max(1, piece.get_height())
            frames.append(pygame.transform.scale(
                piece, (max(1, int(piece.get_width() * scale)), height)
            ))
        art.store(key, frames)
        return frames

    def draw(self, surface: pygame.Surface, camera, clock: int) -> None:
        if not self.frames:
            return
        rate = 14 if self.kind == "snail" else 9
        frame = self.frames[((clock + self.frame_offset) // rate) % len(self.frames)]
        if self.flip:
            frame = pygame.transform.flip(frame, True, False)
        rect = camera.apply(self.rect)
        art.draw_shadow(surface, rect.centerx, rect.bottom - 2, frame.get_width() + 4)
        surface.blit(frame, (rect.centerx - frame.get_width() // 2, rect.bottom - frame.get_height()))


def populate(level, theme: dict) -> tuple[list[Critter], list[Sitter]]:
    """Rozmisti zvirenu podle tematu levelu do volnych mist mapy."""
    rng = random.Random(level.index * 4241 + 3)
    rows = level.rows
    height = len(rows)
    width = len(rows[0]) if rows else 0

    def free(col: int, row: int) -> bool:
        return 0 <= col < width and 0 <= row < height and rows[row][col] == "."

    critters: list[Critter] = []
    kind = theme.get("critters")
    if kind:
        count = theme.get("critter_count", 4)
        tries = 0
        while len(critters) < count and tries < 200:
            tries += 1
            col = rng.randrange(width)
            row = rng.randrange(1, max(2, height - 3))
            # potrebuje kus volneho vzduchu: 3 radky nad sebou a pod sebou
            if not all(free(col, r) for r in range(row - 1, row + 2)):
                continue
            # koridor doleva a doprava, po kterem bude letat
            left = col
            while left > 0 and free(left - 1, row):
                left -= 1
            right = col
            while right < width - 1 and free(right + 1, row):
                right += 1
            if right - left < 4:
                continue
            critters.append(Critter(
                kind, left * TILE_SIZE + 16, right * TILE_SIZE + 16,
                row * TILE_SIZE + 16, rng.randrange(1 << 30),
            ))

    sitters: list[Sitter] = []
    kind = theme.get("sitters")
    if kind:
        spots = []
        for row in range(1, height):
            for col in range(width):
                if rows[row][col] == "#" and rows[row - 1][col] == ".":
                    # ne vedle spawnu, dveri ani NPC - at nekazi cestu
                    near = rows[row - 1][max(0, col - 2):col + 3]
                    if any(ch in "PDNMBK" for ch in near):
                        continue
                    spots.append((col, row))
        rng.shuffle(spots)
        for col, row in spots[: max(1, width // 22)]:
            sitters.append(Sitter(kind, col * TILE_SIZE, row * TILE_SIZE, rng.randrange(1 << 30)))
    return critters, sitters


def draw_stars(backdrop: pygame.Surface, width: int, height: int, rng: random.Random) -> None:
    """Jiskry a hvezdy do tmy - pro treti akt, kde uz neni nebe ani voda."""
    for _ in range(max(8, width // 90)):
        star = art.load(rng.choice(art.STARS))
        if star is None:
            continue
        size = rng.randint(10, 26)
        shown = pygame.transform.scale(star, (size, size)).copy()
        shown.set_alpha(rng.randint(60, 150))
        backdrop.blit(shown, (rng.randrange(width), rng.randrange(0, int(height * 0.6))))
    for _ in range(max(4, width // 190)):
        x, y = rng.randrange(width), rng.randrange(max(1, height * 3 // 5))
        tint = rng.choice(((102, 118, 136), (118, 104, 139), (145, 129, 127)))
        backdrop.fill(tint, (x, y, 2, 1))
        backdrop.fill(tint, (x, y - 1, 1, 3))

"""Smrt jako v Undertale: srdce praskne, rozsype se a pak zazni melodie.

Prubeh (snimky hry, 60 FPS):
    0           svet nebo souboj zamrzne ve snimku smrti a behem FADE
                vybledne do sedi a do cerne. Zustane jen srdce, a to tam, kde
                hrac umrel - v souboji duse v ramecku, v levelu hrud postavy.
                Pri tom se zvetsi z velikosti, kterou melo ve hre.
    CRACK_AT    srdce praskne po klikate care: pulky od sebe odskoci, obraz
                sebou trhne a z praskliny odpadne par drobku.
    (TREMBLE)   pulky se chveji a objevi se na nich jemne praskliny - prave
                tudy se za chvili rozpadnou. Tesne pred koncem zbelaji.
    SHATTER_AT  srdce se rozleti na strepy. Jsou to skutecne kusy obrazku
                srdce, ne obecne ctverecky: kazda pulka se rozdeli na nekolik
                kusu (Voronoi), ty se toci, padaji a mizi. K tomu jiskry a
                slaby prstenec.
    MELODY_AT   kratke ticho po strepech skonci melodii (assets/sounds/Game
                Over/) a rozsviti se KONEC HRY. Pak se pise povzbuzeni a
                nakonec napoveda.
    odchod      po potvrzeni vse zcerna a hudba dozni; main.py pak nacte level
                znovu (RETRY), nebo menu (MENU).

Pixely zustavaji hranate i pri otaceni strepu: kus se otoci v puvodni
velikosti obrazku a az potom se celociselne zvetsi o SCALE.

Zvuky a melodii vyrabi tools/make_death_sounds.py. Kdyz chybi art srdce,
nakresli se nahradni z palety; kdyz chybi zvuk, jen nehraje.
"""

import math
import random

import pygame

from src import art, assets, fonts, keybinds, sfx
from src.intro import dim
from src.settings import color
from src.view import VIEW

RETRY = "retry"
MENU = "menu"

# --- srdce -----------------------------------------------------------------
SCALE = 2                 # pixel obrazku srdce = 2x2 pixely obrazovky
START_SIZE = 18           # tak velke je srdce ve hre (duse v souboji i prechod do nej)
PIECES_PER_HALF = 5       # na kolik strepu se rozpadne kazda pulka
SOLID_ALPHA = 40          # pruhlednejsi pixely k srdci nepatri
CRACK_DARK = 0.5          # lom podel hlavni praskliny je tmavy
FRACTURE_DARK = 0.7       # jemne praskliny pred rozbitim jsou svetlejsi
JOLT = (3, -3, 2, -2, 1, -1)   # trhnuti pri prasknuti (px do stran)

# --- casovani (snimky) -----------------------------------------------------
FADE = 36                 # svet zcerna
GROW = 32                 # srdce dorusta na velikost smrti
POP_IN = 10               # v levelu srdce vyjde z postavy (v souboji uz je videt)
CRACK_AT = 56
TREMBLE = 28              # jak dlouho pred rozbitim se pulky chveji
FLARE = 4                 # posledni snimky pred rozbitim je srdce bile
SHATTER_AT = 122
MELODY_AT = SHATTER_AT + 96     # strepy uz zmizely, chvili je ticho
RING = 18                 # prstenec pri rozbiti - kratke pruknuti, ne vlna pres obrazovku
RING_REACH = 17           # jak daleko se rozbehne (pixely obrazku srdce)

TITLE_IN = 100            # od zacatku melodie
TEXT_AT = 110             # od zacatku melodie
CHAR_FRAMES = 3           # psaci stroj: pomaleji nez v dialogu, jako v Undertale
PAUSE_FRAMES = 12         # navic po tecce, carce a vykricniku
LINE_GAP = 24
HINT_AT = 14              # po dopsani
HINT_IN = 30
LEAVE = 50                # po potvrzeni zcerna...
LEAVE_HOLD = 14           # ...a chvili zustane cerna

MUSIC_OUT_MS = 500        # hudba levelu pri smrti rychle zmlkne
LEAVE_MUSIC_MS = 900

# --- strepy (pixely obrazovky za snimek) ------------------------------------
GRAVITY = 0.16
DRAG = 0.992
SPIN_STEP = 15            # otaceni po 15 stupnich - jako snimky animace, ne rozmazane
SHARD_FADE = 22

MARGIN_X = 70             # srdce zustane cele na obrazovce i se strepy kolem
MARGIN_TOP = 70
MARGIN_BOTTOM = 90
OFFSCREEN = 120           # odkud nejdal muze srdce vyjet (pad do propasti)

TITLE = "KONEC HRY"
TITLE_TOP = 0.26          # zlomek vysky obrazovky
MESSAGE_TOP = 0.6

# Povzbuzeni po smrti - kazda smrt jedno, jako hlas v Undertale. Druhy radek
# osloví Rose jmenem. Zadny radek nezacina velkym S, Z ani C s hackem: font
# je kresli jako mala pismena (src/fonts.py).
MESSAGES = [
    ("Nesmíš to teď vzdát...", "Rose! Drž se odhodlání..."),
    ("Tohle ještě nemůže být konec...", "Rose! Brána nahoře pořád čeká..."),
    ("Světlo zhaslo...", "...ale ty víš, jak ho znovu rozsvítit."),
    ("I andělé někdy padají...", "Rose! Zvedni se a zkus to znovu..."),
    ("Nebe je pořád nad tebou...", "Rose! Neztrácej naději..."),
]
_last_message: int | None = None


def pick_message(rnd: random.Random) -> tuple[str, str]:
    """Nahodne povzbuzeni, ale nikdy dvakrat po sobe stejne."""
    global _last_message
    choices = [i for i in range(len(MESSAGES)) if i != _last_message] or [0]
    _last_message = rnd.choice(choices)
    return MESSAGES[_last_message]


def _ease_out(p: float) -> float:
    p = max(0.0, min(1.0, p))
    return 1 - (1 - p) ** 3


def _shade(tint: pygame.Color, k: float) -> pygame.Color:
    return pygame.Color(int(tint.r * k), int(tint.g * k), int(tint.b * k), tint.a)


def _big(image: pygame.Surface) -> pygame.Surface:
    """Celociselne zvetseni (nearest) - pixely srdce zustanou ctverecky."""
    return pygame.transform.scale(image, (image.get_width() * SCALE, image.get_height() * SCALE))


def _whitened(image: pygame.Surface) -> pygame.Surface:
    white = image.copy()
    white.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGB_ADD)
    return white


def heart_art() -> pygame.Surface:
    """Srdce v puvodnich pixelech, orezane na viditelnou cast.

    Bez artu se nakresli nahradni, at smrt funguje i bez assets/.
    """
    image = art.trimmed(art.SOUL_SPRITE)
    if image is not None:
        return image
    image = pygame.Surface((19, 18), pygame.SRCALPHA)
    red = color("spike")
    pygame.draw.circle(image, red, (5, 5), 5)
    pygame.draw.circle(image, red, (13, 5), 5)
    pygame.draw.polygon(image, red, [(0, 6), (18, 6), (9, 17)])
    return image


def _start_scale() -> float:
    """Pomer mezi srdcem ve hre a srdcem v puvodnich pixelech.

    Ve hre se kresli cely obrazek (i s pruhlednym okrajem) na START_SIZE.
    """
    full = art.load(art.SOUL_SPRITE)
    return START_SIZE / full.get_width() if full is not None else 0.65


# --- geometrie praskliny a strepu ----------------------------------------
def crack_line(width: int, height: int, rnd: random.Random) -> list[tuple[float, float]]:
    """Klikata cara od zarezu nahore ke spicce dole (v pixelech obrazku)."""
    mid = width / 2
    zigs = 4
    sign = rnd.choice((-1, 1))
    points = [(mid, 0.0)]
    for k in range(1, zigs):
        swing = sign * (2.0 if k % 2 else -2.0) + rnd.uniform(-0.5, 0.5)
        points.append((mid + swing, height * k / zigs + rnd.uniform(-0.8, 0.8)))
    points.append((mid, float(height)))
    return points


def crack_x(line: list[tuple[float, float]], y: float) -> float:
    """Kde v danem radku vede prasklina."""
    for (x0, y0), (x1, y1) in zip(line, line[1:]):
        if y <= y1:
            f = (y - y0) / (y1 - y0) if y1 > y0 else 0.0
            return x0 + (x1 - x0) * f
    return line[-1][0]


def split_pieces(pixels: list[tuple[int, int]], count: int, rnd: random.Random) -> list[list]:
    """Rozdeli pulku srdce na kusy podobne velikosti.

    Semena se rozhodi nahodne a par kol k-means je rozestavi rovnomerne, takze
    nevznikne jeden obri kus a hromada drobku. Hranice mezi kusy jsou rovne
    (Voronoi) - vypada to jako rozbite sklo.
    """
    count = max(1, min(count, len(pixels)))
    seeds = [(x + 0.5, y + 0.5) for x, y in rnd.sample(pixels, count)]
    groups: list[list] = []
    for _ in range(5):
        groups = [[] for _ in seeds]
        for p in pixels:
            nearest = min(range(len(seeds)),
                          key=lambda i: (p[0] + 0.5 - seeds[i][0]) ** 2 + (p[1] + 0.5 - seeds[i][1]) ** 2)
            groups[nearest].append(p)
        seeds = [
            (sum(x for x, _ in g) / len(g) + 0.5, sum(y for _, y in g) / len(g) + 0.5) if g else s
            for g, s in zip(groups, seeds)
        ]
    return [g for g in groups if g]


class Speck:
    """Drobek z praskliny nebo jiskra pri rozbiti - jeden ctverecek."""

    __slots__ = ("x", "y", "vx", "vy", "drag", "gravity", "size", "tint", "age", "life")

    def __init__(self, x, y, vx, vy, size, tint, life, drag=0.9, gravity=0.06):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.size, self.tint, self.life = size, tint, life
        self.drag, self.gravity = drag, gravity
        self.age = 0

    def update(self) -> None:
        self.age += 1
        self.vx *= self.drag
        self.vy = self.vy * self.drag + self.gravity
        self.x += self.vx
        self.y += self.vy

    @property
    def done(self) -> bool:
        return self.age >= self.life

    def draw(self, surface: pygame.Surface) -> None:
        if self.life - self.age < 8 and self.age % 2:
            return                      # ke konci dobliká
        surface.fill(self.tint, (int(self.x), int(self.y), self.size, self.size))


class Shard:
    """Kus srdce: po rozbiti odleti od stredu, toci se, pada a vybledne."""

    def __init__(self, image: pygame.Surface, centroid: tuple[float, float], side: int):
        self.image = image              # v pixelech obrazku srdce
        self.centroid = centroid
        self.side = side
        self.x = self.y = 0.0
        self.vx = self.vy = 0.0
        self.angle = 0.0
        self.spin = 0.0
        self.age = 0
        self.life = 1
        self._turns: dict[int, pygame.Surface] = {}

    def launch(self, x: float, y: float, middle: tuple[float, float], rnd: random.Random) -> None:
        """Rozlet ze stredu srdce: dal od stredu, k tomu nahoru."""
        self.x, self.y = x, y
        dx, dy = self.centroid[0] - middle[0], self.centroid[1] - middle[1]
        reach = math.hypot(dx, dy) or 1.0
        speed = rnd.uniform(1.6, 3.6)
        self.vx = dx / reach * speed + rnd.uniform(-0.6, 0.6)
        self.vy = dy / reach * speed - rnd.uniform(1.8, 3.2)
        # leva pulka se toci doleva, prava doprava - rozpad pak drzi tvar
        self.spin = rnd.uniform(4.0, 11.0) * (-1 if self.side == 0 else 1)
        self.life = rnd.randint(64, 92)

    def update(self) -> None:
        self.age += 1
        self.vx *= DRAG
        self.vy = self.vy * DRAG + GRAVITY
        self.x += self.vx
        self.y += self.vy
        self.angle += self.spin

    @property
    def done(self) -> bool:
        return self.age >= self.life

    def draw(self, surface: pygame.Surface) -> None:
        step = int(round(self.angle / SPIN_STEP)) % (360 // SPIN_STEP)
        image = self._turns.get(step)
        if image is None:
            image = _big(pygame.transform.rotate(self.image, step * SPIN_STEP))
            self._turns[step] = image
        image.set_alpha(int(255 * max(0.0, min(1.0, (self.life - self.age) / SHARD_FADE))))
        surface.blit(image, image.get_rect(center=(int(self.x), int(self.y))))


class DeathScreen:
    """Cela smrt od zamrznuti po napovedu. Kdyz je `finished`, `choice` rekne,
    jestli hrac chce zkusit level znovu (RETRY), nebo do menu (MENU).

    `backdrop`  posledni snimek sveta nebo souboje (bez srdce), nebo None
    `heart_at`  kde na obrazovce srdce bylo
    `pop_in`    True v levelu: srdce neni videt, vyjde z postavy
    """

    def __init__(self, backdrop: pygame.Surface | None, heart_at: tuple[int, int],
                 pop_in: bool = False, seed: int | None = None):
        self.rnd = random.Random(seed)
        self.time = 0
        self.after = 0                  # snimky od zacatku melodie
        self.leaving: int | None = None
        self.choice: str | None = None
        self.pop_in = pop_in

        self.backdrop = backdrop
        grayscale = getattr(pygame.transform, "grayscale", None)    # pygame >= 2.1.4
        self.mono = grayscale(backdrop) if backdrop is not None and grayscale else None

        self.heart = heart_art()
        self.start_scale = _start_scale()
        w, h = self.heart.get_size()
        self.size = (w * SCALE, h * SCALE)
        self.origin = (
            max(-OFFSCREEN, min(VIEW.width + OFFSCREEN, heart_at[0])),
            max(-OFFSCREEN, min(VIEW.height + OFFSCREEN, heart_at[1])),
        )
        self.center = (
            max(MARGIN_X, min(VIEW.width - MARGIN_X, heart_at[0])),
            max(MARGIN_TOP, min(VIEW.height - MARGIN_BOTTOM, heart_at[1])),
        )
        self._build()

        self.specks: list[Speck] = []
        self.shards: list[Shard] = []
        self.wobble = ((0, 0), (0, 0))

        self.lines = pick_message(self.rnd)
        self.title_font = fonts.get(64)
        self.text_font = fonts.get(24)
        self.hint_font = fonts.get(18)
        self.title = self.title_font.render(TITLE, color("parchment"))
        self.schedules = [self._schedule(line) for line in self.lines]

        assets.stop_music(MUSIC_OUT_MS)

    # --- priprava srdce ---
    def _build(self) -> None:
        """Pulky podle praskliny, kusy kazde pulky a vsechny jejich podoby."""
        heart = self.heart
        w, h = heart.get_size()
        self.line = crack_line(w, h, self.rnd)
        side_of: dict[tuple[int, int], int] = {}
        sides: tuple[list, list] = ([], [])
        for y in range(h):
            edge = crack_x(self.line, y + 0.5)
            for x in range(w):
                if heart.get_at((x, y)).a < SOLID_ALPHA:
                    continue
                side = 0 if x + 0.5 < edge else 1
                side_of[(x, y)] = side
                sides[side].append((x, y))

        piece_of: dict[tuple[int, int], int] = {}
        groups: list[tuple[int, list]] = []
        for side in (0, 1):
            for group in split_pieces(sides[side], PIECES_PER_HALF, self.rnd):
                for p in group:
                    piece_of[p] = len(groups)
                groups.append((side, group))

        def pixel(p: tuple[int, int], fractured: bool) -> pygame.Color:
            x, y = p
            tint = heart.get_at(p)
            side = side_of[p]
            if any(side_of.get(n) == 1 - side for n in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1))):
                return _shade(tint, CRACK_DARK)            # hrana hlavniho lomu
            if fractured and any(
                side_of.get(n) == side and piece_of[n] != piece_of[p] for n in ((x + 1, y), (x, y + 1))
            ):
                return _shade(tint, FRACTURE_DARK)          # tudy se pulka rozpadne
            return tint

        halves, fractured = [], []
        for side in (0, 1):
            for target, broken in ((halves, False), (fractured, True)):
                image = pygame.Surface((w, h), pygame.SRCALPHA)
                for p in sides[side]:
                    image.set_at(p, pixel(p, broken))
                target.append(_big(image))
        self.halves = halves
        self.fractured = fractured
        self.flare = [_whitened(image) for image in fractured]
        self.whole = _big(heart)

        self.pieces: list[Shard] = []
        for side, group in groups:
            x0 = min(x for x, _ in group)
            y0 = min(y for _, y in group)
            x1 = max(x for x, _ in group) + 1
            y1 = max(y for _, y in group) + 1
            image = pygame.Surface((x1 - x0, y1 - y0), pygame.SRCALPHA)
            for p in group:
                image.set_at((p[0] - x0, p[1] - y0), pixel(p, False))
            centroid = ((x0 + x1) / 2, (y0 + y1) / 2)
            self.pieces.append(Shard(image, centroid, side))

        # barvy drobku a jisker podle srdce samotneho
        solid = [heart.get_at(p) for p in side_of]
        solid.sort(key=lambda c: c.r + c.g + c.b)
        self.dark_tint = tuple(solid[len(solid) // 4])[:3]
        self.bright_tint = tuple(solid[-1])[:3]

    def _schedule(self, text: str) -> list[int]:
        """Snimek, kdy se objevi kazde pismeno; po interpunkci se chvili ceka."""
        times, t = [], 0
        for char in text:
            t += CHAR_FRAMES
            times.append(t)
            if char in ".,!?":
                t += PAUSE_FRAMES
        return times

    # --- prubeh ---
    @property
    def finished(self) -> bool:
        return self.leaving is not None and self.leaving >= LEAVE + LEAVE_HOLD

    def _line_start(self, index: int) -> int:
        start = TEXT_AT
        for schedule in self.schedules[:index]:
            start += schedule[-1] + LINE_GAP
        return start

    def _text_end(self) -> int:
        return self._line_start(len(self.schedules) - 1) + self.schedules[-1][-1]

    def handle_event(self, event) -> None:
        """Do zacatku melodie se nic neodklikne - smrt se ma dohrat."""
        if event.type != pygame.KEYDOWN or self.leaving is not None or self.time < MELODY_AT:
            return
        if keybinds.matches(event.key, "confirm", "jump", "interact"):
            if self.after < self._text_end():
                self.after = self._text_end()           # dopsat najednou
            else:
                self._leave(RETRY)
        elif keybinds.matches(event.key, "cancel"):
            self._leave(MENU)

    def _leave(self, choice: str) -> None:
        self.choice = choice
        self.leaving = 0
        sfx.play("menu_select")
        assets.stop_music(LEAVE_MUSIC_MS)

    def update(self) -> None:
        self.time += 1
        t = self.time
        if self.leaving is not None:
            self.leaving += 1
        if t >= MELODY_AT:
            if t == MELODY_AT:
                assets.play_music(assets.resolve_game_over_music(), fade_in_ms=0, loops=0)
            self.after += 1

        if t == CRACK_AT:
            sfx.play("soul_crack")
            self._crumbs()
        elif t == SHATTER_AT:
            sfx.play("soul_shatter")
            self._shatter()

        if CRACK_AT <= t < SHATTER_AT and t >= SHATTER_AT - TREMBLE:
            # chveni zhoustne ke konci: nejdriv kazdy druhy snimek, pak kazdy
            if t >= SHATTER_AT - 10 or t % 2 == 0:
                self.wobble = (self._roll(), self._roll())

        for speck in self.specks:
            speck.update()
        self.specks = [s for s in self.specks if not s.done]
        for shard in self.shards:
            shard.update()
        self.shards = [s for s in self.shards if not s.done]

    def _roll(self) -> tuple[int, int]:
        """Posun jedne pulky pri chveni - o pixel kamkoliv, nebo nikam."""
        return self.rnd.choice((-1, 0, 1)), self.rnd.choice((-1, 0, 1))

    def _heart_center(self) -> tuple[float, float]:
        """Srdce vyjede z mista smrti do bezpecne casti obrazovky."""
        p = _ease_out(self.time / GROW)
        return (self.origin[0] + (self.center[0] - self.origin[0]) * p,
                self.origin[1] + (self.center[1] - self.origin[1]) * p)

    def _top_left(self) -> tuple[int, int]:
        return self.center[0] - self.size[0] // 2, self.center[1] - self.size[1] // 2

    def _crumbs(self) -> None:
        """Par drobku, ktere z praskliny odpadnou."""
        x0, y0 = self._top_left()
        for _ in range(5):
            y = self.rnd.uniform(2, self.heart.get_height() - 3)
            x = crack_x(self.line, y)
            self.specks.append(Speck(
                x0 + x * SCALE, y0 + y * SCALE,
                self.rnd.uniform(-0.8, 0.8), self.rnd.uniform(-1.4, -0.3),
                SCALE, self.dark_tint, self.rnd.randint(30, 46), drag=0.98, gravity=0.14,
            ))

    def _shatter(self) -> None:
        """Pulky se rozpadnou na kusy a ty se rozletnou; k tomu jiskry."""
        x0, y0 = self._top_left()
        w, h = self.heart.get_size()
        middle = (w / 2, h / 2)
        spread = 2
        for shard in self.pieces:
            shift = -spread if shard.side == 0 else spread
            shard.launch(x0 + shift + shard.centroid[0] * SCALE, y0 + shard.centroid[1] * SCALE,
                         middle, self.rnd)
        self.shards = list(self.pieces)

        cx, cy = self.center
        for i in range(16):
            angle = self.rnd.uniform(0, math.tau)
            speed = self.rnd.uniform(2.5, 6.0)
            tint = (255, 255, 255) if i % 3 == 0 else self.bright_tint
            self.specks.append(Speck(
                cx + self.rnd.uniform(-6, 6), cy + self.rnd.uniform(-6, 6),
                math.cos(angle) * speed, math.sin(angle) * speed - 1.0,
                SCALE * (2 if i % 5 == 0 else 1), tint, self.rnd.randint(16, 34),
            ))

    # --- kresleni ---
    def draw(self, surface: pygame.Surface) -> None:
        surface.fill((0, 0, 0))
        self._draw_backdrop(surface)
        self._draw_heart(surface)
        self._draw_ring(surface)
        for shard in self.shards:
            shard.draw(surface)
        for speck in self.specks:
            speck.draw(surface)
        if self.time >= MELODY_AT:
            self._draw_words(surface)
        if self.leaving is not None:
            dim(surface, max(0.0, 1 - self.leaving / LEAVE))

    def _draw_backdrop(self, surface: pygame.Surface) -> None:
        """Snimek smrti nejdriv zesedne a pak zcerna - barvy odejdou prvni."""
        if self.backdrop is None or self.time >= FADE:
            return
        k = self.time / FADE
        surface.blit(self.backdrop, (0, 0))
        if self.mono is not None:
            self.mono.set_alpha(int(255 * min(1.0, k * 2.2)))
            surface.blit(self.mono, (0, 0))
        dim(surface, (1 - k) ** 2)

    def _draw_heart(self, surface: pygame.Surface) -> None:
        t = self.time
        if t >= SHATTER_AT:
            return
        if t < CRACK_AT:
            if t < GROW:
                # dorusta z velikosti ve hre - necele meritko jen behem pohybu
                k = self.start_scale + (SCALE - self.start_scale) * _ease_out(t / GROW)
                w, h = self.heart.get_size()
                image = pygame.transform.scale(self.heart, (max(1, round(w * k)), max(1, round(h * k))))
                if self.pop_in and t < POP_IN:
                    image.set_alpha(int(255 * t / POP_IN))
                cx, cy = self._heart_center()
                surface.blit(image, image.get_rect(center=(int(cx), int(cy))))
            else:
                surface.blit(self.whole, self._top_left())
            return

        k = t - CRACK_AT
        spread = 3 if k < 3 else 2              # pri prasknuti odskoci, pak se usadi
        jolt = JOLT[k] if k < len(JOLT) else 0
        halves = self.halves
        wobble = ((0, 0), (0, 0))
        if t >= SHATTER_AT - TREMBLE:
            halves = self.fractured
            wobble = self.wobble
        if t >= SHATTER_AT - FLARE:
            halves = self.flare
        x0, y0 = self._top_left()
        for side, image in enumerate(halves):
            shift = -spread if side == 0 else spread
            dx, dy = wobble[side]
            surface.blit(image, (x0 + shift + jolt + dx, y0 + dy))

    def _draw_ring(self, surface: pygame.Surface) -> None:
        """Slaby prstenec od mista rozbiti - kresleny v pixelech srdce."""
        k = self.time - SHATTER_AT
        if not 0 <= k < RING:
            return
        p = k / RING
        radius = int(4 + RING_REACH * _ease_out(p))
        ring = pygame.Surface((radius * 2 + 3, radius * 2 + 3), pygame.SRCALPHA)
        pygame.draw.circle(ring, (255, 228, 232), (radius + 1, radius + 1), radius, 1)
        ring = _big(ring)
        ring.set_alpha(int(170 * (1 - p) ** 2))
        surface.blit(ring, ring.get_rect(center=self.center))

    def _draw_words(self, surface: pygame.Surface) -> None:
        """KONEC HRY, pod nim povzbuzeni psacim strojem a nakonec napoveda."""
        a = self.after
        title = self.title
        title.set_alpha(int(255 * (1 - (1 - min(1.0, a / TITLE_IN)) ** 2)))
        surface.blit(title, (VIEW.center_x - title.get_width() // 2,
                             int(VIEW.height * TITLE_TOP) - title.get_height() // 2))

        y = int(VIEW.height * MESSAGE_TOP)
        for index, (line, schedule) in enumerate(zip(self.lines, self.schedules)):
            elapsed = a - self._line_start(index)
            shown = sum(1 for at in schedule if at <= elapsed)
            if shown <= 0:
                break
            # zarovnani podle cele vety, at se text pri psani neposouva
            left = VIEW.center_x - self.text_font.size(line)[0] // 2
            surface.blit(self.text_font.render(line[:shown], color("parchment")), (left, y))
            y += self.text_font.size(line)[1] + 16

        since = a - self._text_end() - HINT_AT
        if since > 0:
            hint = self.hint_font.render(
                f"{keybinds.describe('confirm')} = zkusit znovu     "
                f"{keybinds.describe('cancel')} = menu",
                color("gold"),
            )
            hint.set_alpha(int(255 * min(1.0, since / HINT_IN)))
            surface.blit(hint, (VIEW.center_x - hint.get_width() // 2, VIEW.height - 70))

"""Puzzle prvky levelu: tlacitko, brana, odrazovy mustek, houpaci liana,
bedna, pridrzovaci tlacitko, vzdusny proud a portal.

Vsechno jsou samostatne objekty, ktere si level drzi v seznamech. Kolizni
casti (brana, mustek, bedna) hlasi levelu, kdy se ma prepocitat pevna hmota.
"""

import math
import random

import pygame

from src import scenery
from src import art, assets, lighting
from src.settings import GRAVITY, TILE_SIZE, color

# --- odrazovy mustek ---
SPRING_SPEED = -19.5      # silnejsi nez normalni skok (-13.5)

# --- houpaci liana ---
VINE_SEGMENT = 10         # delka clanku pri vykreslovani
# Kyvadlo: zrychleni je -g * sin(uhel), kde g = SWING_GRAVITY * (REF / delka).
# Kratka liana se tak houpe rychleji nez dlouha, jako doopravdy. Liany ve hre
# maji 3-4 dlazdice: perioda 4-dlazdicove vychazi na 60 snimku = sekunda,
# takze jeden kmit tam a zpet se da nacasovat okem a nikdo na ni nevisi vecnost.
SWING_GRAVITY = 0.0048
SWING_REF_TILES = 9
SWING_DAMPING = 0.995
SWING_PUSH = 0.00115      # kolik svihu prida drzeni sipky
# Strop rychlosti se zadava jako rychlost KONCE liany v pixelech za snimek,
# ne jako uhlova rychlost. Kratka liana ma pri stejnem uhlovem stropu
# malou obvodovou rychlost a hrace by nikam nedohodila; takhle 3-dlazdicova
# liana hazi stejne daleko jako 6-dlazdicova, jen se tocí rychleji.
SWING_MAX_TIP = 13.0
SWING_MAX_ANGLE = 1.3     # dal uz se liana nevyhoupne (asi 75 stupnu)
RELEASE_BOOST = -10.0     # zdvih pri pusteni - vys = delsi let = sirsi okno
MIN_HOLD = 40             # nejkratsi kus liany, za ktery se da chytit
SLIDE_SPEED = 3.2         # jak rychle hrac sjede po liane az na konec
VINE_DEFAULT_TILES = 4


def swing_cap(length: float) -> float:
    """Strop uhlove rychlosti pro lianu dane delky (px)."""
    return SWING_MAX_TIP / max(TILE_SIZE, length)


# stary nazev, na ktery se odkazuje kontrola dohratelnosti
SWING_MAX = swing_cap(VINE_DEFAULT_TILES * TILE_SIZE)

# --- vzdusny proud (gejzir) ---
# Tah je silnejsi nez gravitace (0.75) natolik, ze chyti i hrace, ktery
# sloupcem jen prochazi - jinak by pres nej prebehl s malym poskokem a
# musel by se v nem schvalne zastavit.
UPDRAFT_LIFT = 2.0        # o kolik snimek co snimek ubyde padu / pribude stoupani
UPDRAFT_MAX = -8.0        # nejrychlejsi stoupani

# --- portal ---
PORTAL_COOLDOWN = 36      # snimku, nez portal hrace zase vezme (at ho nevraci hned zpatky)
PORTAL_FOOT = 2           # brana konci 2 px nad zemi (kolize), kresba az na zemi

# Brana (portal). Kamenny oblouk je vyssi nez hrac a v pruchodu se toci vir
# v barve paru. Kdyz hrac prijde blizko, brana se probudi: runy na sloupech
# se rozsviti odspodu nahoru a vir zrychli. Pri pruchodu se vstupni brana
# stahne do sebe a vystupni vyhodi hrace s razovou vlnou a jiskrami.
PORTAL_HEIGHT = 80        # vyska oblouku v px (2,5 dlazdice, hrac ma 48)
PORTAL_WIDEN = 10         # o kolik px predlohy se roztahne pruchod mezi sloupy
PORTAL_AWAKE = 4 * TILE_SIZE   # z jake vzdalenosti si brana hrace vsimne
PORTAL_BURST = 42         # jak dlouho trva zablesk po pruchodu (snimku)
PORTAL_SPIN_FRAMES = 24   # snimku jedne otacky viru (predpocitane)
# Barvy paru: (hluboka, stredni, svetla). Par 0 je modra brana, par 1 ruzova -
# tak se jim rika i v README a v napovedach k levelum.
PORTAL_COLORS = {
    0: ((16, 30, 92), (58, 140, 250), (188, 238, 255)),
    1: ((66, 14, 66), (222, 88, 190), (255, 212, 242)),
}
# Runy vytesane do sloupu (3x5 pixelu), rozsveci se po probuzeni brany.
PORTAL_RUNES = (
    ("010", "111", "010", "101", "010"),
    ("110", "010", "011", "010", "110"),
    ("101", "111", "101", "010", "010"),
)

# --- bedna ---
CRATE_PUSH_SPEED = 2.6    # jak rychle jde bedna tlacit (hrac se u toho zpomali)


class Prop:
    """Nesbiratelna dekorace. Lucerna navic sviti."""

    def __init__(self, x: int, y: int, kind: str, pool: list | None = None):
        self.kind = kind
        self.image = None
        self.rect = pygame.Rect(x, y, TILE_SIZE, TILE_SIZE)
        self.source = art.LAMP_POST
        # kde se dekorace dotyka zeme: stred dlazdice, jeji spodni hrana
        self.ground = (x + TILE_SIZE // 2, y + TILE_SIZE)
        self.glow = (0, 0)

        if kind == "lantern":
            self.source = "scenery/field_lamp.png"
            source = art.load(self.source)
            height = source.get_height()
        elif kind == "bench":
            # kamenna lavicka obrostla brectanem - stoji u ukladacich hvezd
            self.source = art.BENCHES[(x // TILE_SIZE) % len(art.BENCHES)]
            source = art.grounded(self.source)
            height = art.BENCH_HEIGHT
        else:
            # velke kusy (sloupy, oblouky, stromy) se stridaji s mensimi
            # (sudy, cedule, krystaly); bazen dava tema levelu
            pool = pool or art.prop_pool("ruins")
            choice = pool[(x // TILE_SIZE * 7 + y // TILE_SIZE) % len(pool)]
            self.source = choice
            source = art.grounded(choice)
            if choice.startswith("scenery/"):
                height = source.get_height()
            elif choice in art.PROP_SMALL:
                height = 64 if choice in (art.BARREL, art.SIGNPOST,
                                          "tiles_environment/tiles_environment_29.png") else 96
            else:
                height = 128

        if source is not None:
            scale = height / source.get_height()
            self.image = pygame.transform.scale(
                source, (max(1, int(source.get_width() * scale)), height)
            )
            # dekorace stoji paticku kousek v trave, ne na jeji spicce
            self.rect = pygame.Rect(
                self.ground[0] - self.image.get_width() // 2,
                self.ground[1] + art.FOOT_SINK - self.image.get_height(),
                self.image.get_width(),
                self.image.get_height(),
            )
            if kind == "lantern":
                self.glow = art.glow_point(self.image)

    def draw(self, surface: pygame.Surface, camera) -> None:
        if self.image is not None:
            ground = camera.apply(pygame.Rect(*self.ground, 1, 1))
            art.plant(surface, self.image, ground.x, ground.y)

    def add_light(self, scene, camera) -> None:
        if self.kind != "lantern" or self.image is None:
            return
        rect = camera.apply(self.rect)
        # svetlo sedi ve skle lucerny, ne ve stredu sloupu ani na tramu
        scene.add(
            lighting.Light(
                rect.x + self.glow[0], rect.y + self.glow[1], 59,
                color("lantern_glow"), flicker=0.16,
            )
        )


# Spinace a mechanismy se paruji pres skupinu. Znak v mape urcuje skupinu:
# tlacitko b/c nebo paka l/k sepne mrize g/h, vytahy e/f a mosty -/~ se
# stejnym cislem (skupiny 0 a 1). Pridrzovaci tlacitka m/n maji vlastni
# skupiny 2 a 3 - drzi je jen dokud na nich neco stoji (hrac nebo bedna q)
# a ovladaji mrize i/j, vytahy x/y a mosty +/*. Diky oddelenym skupinam se
# v jednom levelu nepletou s beznymi tlacitky.
TRIGGER_GROUPS = {"b": 0, "c": 1}
HOLD_GROUPS = {"m": 2, "n": 3}
LEVER_GROUPS = {"l": 0, "k": 1}
GATE_GROUPS = {"g": 0, "h": 1, "i": 2, "j": 3}
LIFT_GROUPS = {"e": 0, "f": 1, "x": 2, "y": 3}
BRIDGE_GROUPS = {"-": 0, "~": 1, "+": 2, "*": 3}
PORTAL_PAIRS = {"@": 0, "&": 1}
LIFT_MARK = "E"           # kam az vytah dojede (stejny sloupec jako vytah)
LIFT_DEFAULT_RISE = 4     # dlazdic, kdyz znacka chybi
LIFT_SPEED = 1.5
LIFT_PAUSE = 50           # snimku, co vytah stoji v koncove poloze, nez se vrati
BRIDGE_STEP = 7           # snimku mezi vysunutim dvou prken
CRUMBLE_HOLD = 20         # snimku, nez se drolici dlazdice utrhne
CRUMBLE_RESPAWN = 200     # snimku, po kterych se vrati (at se level nezasekne)


class PressurePlate:
    """Tlacitko v zemi.

    Bezne tlacitko zustane po slapnuti sepnute napořád. Pridrzovaci (`hold`)
    drzi jen dokud na nem neco lezi - hrac, nebo bedna, kterou tam dotlacil.
    Tim vznika klasicka hadanka "polož bednu na tlacitko, at zustane mriz
    otevrena".
    """

    def __init__(self, x: int, y: int, group: int = 0, hold: bool = False):
        self.group = group
        self.hold = hold
        self.rect = pygame.Rect(x + 2, y + TILE_SIZE - 12, TILE_SIZE - 4, 12)
        self.pressed = False
        self.anim = 0.0

    def weighted(self, player, crates=()) -> bool:
        zone = self.rect.inflate(0, 8)
        if player is not None and player.rect.colliderect(zone):
            return True
        return any(crate.rect.colliderect(zone) for crate in crates)

    def update(self, player, crates=()) -> str | None:
        """Vraci "on" ve snimku sepnuti, "off" ve snimku uvolneni, jinak None."""
        weighted = self.weighted(player, crates)
        if self.pressed:
            self.anim = min(1.0, self.anim + 0.2)
            if self.hold and not weighted:
                self.pressed = False
                return "off"
            return None
        self.anim = max(0.0, self.anim - 0.2)
        if weighted:
            self.pressed = True
            assets.play("plate", 0.5)
            return "on"
        return None

    def draw(self, surface: pygame.Surface, camera) -> None:
        rect = camera.apply(self.rect)
        drop = int(6 * self.anim)

        sprite = art.grounded(art.PLATE_SPRITE)
        if sprite is not None:
            size = (rect.width + 12, 18 - drop)
            image = pygame.transform.scale(sprite, size)
            if self.hold:
                # pridrzovaci tlacitko je modre, at je na prvni pohled jine
                image = image.copy()
                image.fill((0, 30, 80), special_flags=pygame.BLEND_RGB_ADD)
            if self.pressed:
                image = image.copy()
                image.fill((40, 30, 0), special_flags=pygame.BLEND_RGB_ADD)
            # tlacitko je zapustene v zemi, ne polozene na ni
            art.plant(surface, image, rect.centerx, rect.bottom, sink=4)
            return

        pygame.draw.rect(surface, color("stone_dark"), (rect.x - 4, rect.bottom - 6, rect.width + 8, 6))
        top = pygame.Rect(rect.x, rect.y + drop, rect.width, rect.height - drop)
        pygame.draw.rect(surface, color("wood_dark"), top, border_radius=3)
        pygame.draw.rect(surface, color("gold") if self.pressed else color("wood"),
                         top.inflate(-4, -3), border_radius=3)
        if self.pressed:
            pygame.draw.rect(surface, color("gold"), top, 1, border_radius=3)


class Gate:
    """Mriz, ktera po sepnuti vyjede nahoru do stropu a uvolni cestu.

    Mriz byva vic dlazdic vysoka a kazda dlazdice je vlastni Gate. Vsechny
    dlazdice jedne mrize ale sdileji **sachtu** (`slot`) - obdelnik celeho
    pruchodu. Mriz se vysune o celou svou vysku, takze zajede do stropu a
    zmizi; driv se posunula jen o jednu dlazdici a pak se prestala kreslit,
    takze uprostred cesty zustala viset pulka mrize a pak lupla pryc.

    Kresleni je orezane na sachtu, takze pruty opravdu mizi za stropem, a ne
    pres nej. Barvy jsou teple kovove jako truhly, klice a lucerny - mriz uz
    nevypada, ze patri do jine hry nez zbytek jeskyne.
    """

    SPEED = 1.6

    def __init__(self, x: int, y: int, group: int = 0):
        self.group = group
        self.home = pygame.Rect(x, y, TILE_SIZE, TILE_SIZE)
        self.rect = self.home.copy()
        # nez level mrize spoji, je sachta jen tahle jedna dlazdice
        self.slot = self.home.copy()
        self.open = False
        self.offset = 0.0

    def set_slot(self, slot: pygame.Rect) -> None:
        """Sachta cele mrize - dopocita ji level podle sousednich dlazdic."""
        self.slot = slot

    @property
    def travel(self) -> int:
        """O kolik se mriz vysune: o celou svou vysku, at zmizi ve stropu."""
        return self.slot.height

    @property
    def solid(self) -> bool:
        """Mriz prekazi, dokud jeji spodni hrana visi do pruchodu."""
        return self.rect.bottom > self.slot.top

    @property
    def is_bottom(self) -> bool:
        return self.home.bottom >= self.slot.bottom

    @property
    def is_top(self) -> bool:
        return self.home.top <= self.slot.top

    def trigger(self) -> None:
        if not self.open:
            self.open = True
            assets.play("gate", 0.45)

    def release(self) -> None:
        """Pridrzovaci tlacitko pustilo - mriz zase sjede dolu."""
        if self.open:
            self.open = False
            assets.play("gate", 0.3)

    def update(self, blockers=()) -> None:
        if self.open:
            self.offset = min(self.travel, self.offset + self.SPEED)
        elif self.offset > 0:
            # nesjede na nikoho, kdo prave stoji v pruchodu - pocka, az odejde
            if any(self.slot.colliderect(body) for body in blockers):
                return
            self.offset = max(0.0, self.offset - self.SPEED)
        self.rect.y = self.home.y - int(self.offset)

    def draw(self, surface: pygame.Surface, camera) -> None:
        slot = camera.apply(self.slot)
        rect = camera.apply(self.rect)

        # pruty se kresli jen uvnitr sachty, takze nahore mizi za stropem
        clip = surface.get_clip()
        surface.set_clip(slot.clip(clip))

        for i in range(4):
            bar = pygame.Rect(rect.x + 3 + i * 7, rect.y, 4, rect.height)
            pygame.draw.rect(surface, color("gold_dark"), bar)
            pygame.draw.rect(surface, color("chest_metal"), bar.inflate(-2, 0))

        # vodorovna vzpera, at mriz neni jen ctyri cary
        brace = pygame.Rect(rect.x + 1, rect.y + 7, rect.width - 2, 5)
        pygame.draw.rect(surface, color("gold_dark"), brace)
        pygame.draw.rect(surface, color("chest_metal"), brace.inflate(-2, -2))

        if self.is_bottom:
            # spodni okraj mrize ma hroty - hned je videt, ze je to mriz
            for i in range(4):
                tip = rect.x + 5 + i * 7
                pygame.draw.polygon(
                    surface,
                    color("gold_dark"),
                    [(tip - 3, rect.bottom - 5), (tip + 3, rect.bottom - 5),
                     (tip, rect.bottom + 3)],
                )
        surface.set_clip(clip)

        if self.is_top:
            # kamenny preklad, do ktereho mriz zajizdi
            lintel = pygame.Rect(slot.x - 3, slot.y - 8, slot.width + 6, 9)
            pygame.draw.rect(surface, color("root_dark"), lintel)
            pygame.draw.rect(surface, color("root"), lintel.inflate(-4, -3))
            for side in (lintel.x + 2, lintel.right - 6):
                pygame.draw.rect(surface, color("chest_metal"), (side, lintel.y + 2, 4, 4))


class Spring:
    """Odrazovy mustek - vystreli hrace vys, nez dokaze skokem."""

    def __init__(self, x: int, y: int):
        self.rect = pygame.Rect(x + 2, y + TILE_SIZE - 20, TILE_SIZE - 4, 20)
        self.squash = 0.0
        self.image = None

        self.ground = y + TILE_SIZE
        source = art.grounded(art.SPRING_SPRITE) or art.grounded(art.SPRING)
        if source is not None:
            width = TILE_SIZE + 10
            scale = width / source.get_width()
            height = max(1, int(source.get_height() * scale))
            self.image = pygame.transform.scale(source, (width, height))
            # Kolizni obdelnik je presne viditelna pruzina: hrac se odrazi
            # od jeji horni hrany, ne odnekud z jejiho bricha. Paticka je
            # zabořena v trave, takze nad zemi z ni trci o FOOT_SINK mene.
            self.rect = pygame.Rect(
                x + 2, self.ground + art.FOOT_SINK - height, TILE_SIZE - 4,
                height - art.FOOT_SINK,
            )

    def update(self, player) -> bool:
        """Vraci True, kdyz hrace prave vystrelil."""
        self.squash = max(0.0, self.squash - 0.08)
        if player.vy < 0:
            return False
        if not player.rect.colliderect(self.rect.inflate(0, 6)):
            return False
        if player.rect.bottom > self.rect.bottom:
            return False

        player.rect.bottom = self.rect.top
        player.vy = SPRING_SPEED
        player.on_ground = False
        self.squash = 1.0
        assets.play("spring", 0.5)
        return True

    def draw(self, surface: pygame.Surface, camera) -> None:
        rect = camera.apply(self.rect)
        squeeze = int(9 * self.squash)

        if self.image is not None:
            size = (self.image.get_width(), max(6, self.image.get_height() - squeeze))
            shown = pygame.transform.scale(self.image, size)
            art.plant(surface, shown, rect.centerx, rect.bottom)
            return

        body = pygame.Rect(rect.x, rect.y + squeeze, rect.width, rect.height - squeeze)
        pygame.draw.rect(surface, color("stone_dark"), body, border_radius=4)
        pygame.draw.rect(surface, color("chest_metal"), body.inflate(-4, -6), border_radius=4)


class SwingVine:
    """Liana, na ktere se hrac zhoupne a pusti se dal.

    Chova se jako kyvadlo: uhel roste gravitaci, sipky do nej pridavaji svih
    a skok hrace pusti rychlosti, kterou ma prave ted.
    """

    # Chytit se da kdekoliv po delce liany, ne jen za konec. Puvodni
    # okenko 40x40 px u spicky bylo tak male, ze devet skoku z deseti
    # proletelo vedle.
    GRAB_RADIUS = 44

    def __init__(self, x: int, y: int, length_tiles: int = VINE_DEFAULT_TILES):
        self.anchor = (x + TILE_SIZE // 2, y + TILE_SIZE)
        self.length = length_tiles * TILE_SIZE
        self.hold = self.length          # kde na liane hrac visi
        self.angle = 0.0
        self.speed = 0.0
        self.rider = None
        # kazda liana se ve vetru kyve s jinym fazovym posunem, at se vsechny
        # nehoupou jako jeden
        self.sway_home = (x * 0.03) % math.tau
        self.sway = self.sway_home

    def reset(self) -> None:
        """Vrati lianu do klidu - po smrti hrace i mezi pokusy v testech."""
        self.rider = None
        self.hold = self.length
        self.angle = 0.0
        self.speed = 0.0
        self.sway = self.sway_home

    # --- geometrie ---
    def point_at(self, distance: float) -> tuple[int, int]:
        """Bod na liane `distance` pixelu od kotvy."""
        return (
            int(self.anchor[0] + math.sin(self.angle) * distance),
            int(self.anchor[1] + math.cos(self.angle) * distance),
        )

    def tip(self) -> tuple[int, int]:
        return self.point_at(self.length)

    def hold_point(self) -> tuple[int, int]:
        return self.point_at(self.hold)

    def closest_hold(self, point: tuple[int, int]) -> tuple[float, float]:
        """Nejblizsi misto na liane k danemu bodu: (vzdalenost od kotvy, odstup)."""
        ax, ay = self.anchor
        tx, ty = self.tip()
        dx, dy = tx - ax, ty - ay
        span = dx * dx + dy * dy
        if span == 0:
            return 0.0, float("inf")

        t = ((point[0] - ax) * dx + (point[1] - ay) * dy) / span
        t = max(0.0, min(1.0, t))
        cx, cy = ax + dx * t, ay + dy * t
        gap = math.hypot(point[0] - cx, point[1] - cy)
        return t * self.length, gap

    # --- beh ---
    def update(self, player) -> None:
        if self.rider is None:
            # prazdna liana se jen lehce kyve ve vetru
            self.hold = self.length
            self.sway += 0.02
            self.angle = math.sin(self.sway) * 0.06
            self.speed = 0.0
            return

        # hrac po liane sjede az na konec, kde ma nejdelsi rameno a nejvetsi svih
        if self.hold < self.length:
            self.hold = min(self.length, self.hold + SLIDE_SPEED)

        # Hybe se vzdy tim, kdo na liane visi - ne tim, kdo prisel v argumentu.
        # Kdyz se to plete, liana se zapomenutym jezdcem tahala noveho hrace
        # k sobe pres pul levelu.
        rider = self.rider
        self.angle, self.speed = self.step_swing(
            self.angle, self.speed, rider.swing_input, self.length
        )

        x, y = self.hold_point()
        rider.rect.centerx = x
        rider.rect.top = y
        rider.vx = 0.0
        rider.vy = 0.0
        rider.facing = 1 if self.speed > 0 else -1

    @staticmethod
    def step_swing(angle: float, speed: float, swing_input: int,
                   length: float = SWING_REF_TILES * TILE_SIZE) -> tuple[float, float]:
        """Jeden snimek kyvadla. Vraci novy (uhel, rychlost).

        Je to zamerne jedina funkce bez stavu - kontrola dohratelnosti
        (tools/reachability.py) pocita lianu prave timhle, takze se vypocet
        ve hre a v testu nemuze rozejit. Driv byly vzorce opsane na dvou
        mistech a ve hre se ztratil clen -sin(uhel): liana pak nekmitala,
        ale tocila se dokola.
        """
        gravity = SWING_GRAVITY * (SWING_REF_TILES * TILE_SIZE) / max(TILE_SIZE, length)
        speed += -gravity * math.sin(angle)
        speed += SwingVine.pump(swing_input, speed)
        speed *= SWING_DAMPING
        cap = swing_cap(length)
        speed = max(-cap, min(cap, speed))
        angle += speed

        # strop vychylky - jinak by dost dlouhe drzeni sipky lianu vyhouplo
        # az nad vodorovnou rovinu a hrac by se s ni protocil
        if abs(angle) > SWING_MAX_ANGLE:
            angle = math.copysign(SWING_MAX_ANGLE, angle)
            speed = 0.0
        return angle, speed

    @staticmethod
    def pump(keys: int, speed: float) -> float:
        """Prirustek svihu.

        Sipka prida energii ve smeru, kterym se liana prave pohybuje - jako
        kdyz clovek na houpacce zabere v pravou chvili. Kdyby se pridavalo
        porad stejnym smerem, kyvadlo by se jen ustalilo v mirnem naklonu
        a nikam by se nezhouplo.
        """
        if not keys:
            return 0.0
        if abs(speed) < 0.004:
            return SWING_PUSH * keys
        return SWING_PUSH * (1 if speed > 0 else -1)

    def try_grab(self, player) -> bool:
        if self.rider is not None or player.vine_cooldown > 0:
            return False

        distance, gap = self.closest_hold(player.rect.center)
        if gap > self.GRAB_RADIUS or distance < MIN_HOLD:
            return False

        self.hold = distance
        self.rider = player
        player.vine = self
        # Pocatecni svih podle toho, jak rychle hrac priletel. Minimum je
        # tu proto, aby se dalo chytit i z mista a liana se pak rozhoupala.
        carry = player.vx if abs(player.vx) > 1.5 else 2.5 * player.facing
        cap = swing_cap(self.length)
        self.speed = max(-cap, min(cap, carry * 0.012))
        assets.play("vine", 0.4)
        return True

    def release(self) -> tuple[float, float]:
        """Pusti hrace a vrati jeho rychlost."""
        self.rider = None
        radius = self.hold
        self.hold = self.length
        vx = self.speed * radius * math.cos(self.angle)
        vy = -self.speed * radius * math.sin(self.angle) + RELEASE_BOOST
        return vx, vy

    def draw(self, surface: pygame.Surface, camera) -> None:
        anchor = camera.apply(pygame.Rect(self.anchor[0], self.anchor[1], 1, 1))
        tip_x, tip_y = self.tip()
        tip = camera.apply(pygame.Rect(tip_x, tip_y, 1, 1))

        # Uchyt nahore: koren vyrustajici ze skaly, ze ktere liana visi.
        knot = art.trimmed(art.VINE_KNOT)
        if knot is not None:
            size = (34, 22)
            image = art.fitted(art.VINE_KNOT, size)
            surface.blit(image, (anchor.x - size[0] // 2, anchor.y - size[1] + 4))
        else:
            beam = pygame.Rect(anchor.x - 22, anchor.y - 14, 44, 14)
            pygame.draw.rect(surface, color("root_dark"), beam, border_radius=3)
            pygame.draw.rect(surface, color("root"), beam.inflate(-4, -5), border_radius=3)
        pygame.draw.circle(surface, color("root_dark"), (anchor.x, anchor.y - 2), 5)
        pygame.draw.circle(surface, color("vine"), (anchor.x, anchor.y - 2), 3)

        dx = tip.x - anchor.x
        dy = tip.y - anchor.y
        steps = max(6, self.length // VINE_SEGMENT)
        leaf = art.load(art.VINE_LEAF)

        # lodyha se mirne vlni, aby nepusobila jako tyc
        points = []
        for i in range(steps + 1):
            t = i / steps
            wave = math.sin(t * math.pi * 2.4 + self.angle * 2) * 4 * math.sin(t * math.pi)
            points.append((anchor.x + dx * t - wave, anchor.y + dy * t))
        whole = [(int(x), int(y)) for x, y in points]

        for width, tint in ((9, color("root_dark")), (5, color("vine")), (2, color("leaf"))):
            pygame.draw.lines(surface, tint, False, whole, width)

        if leaf is not None:
            for i in range(2, steps, 3):
                x, y = whole[i]
                side = 1 if (i // 3) % 2 == 0 else -1
                size = 26 if i % 2 == 0 else 20
                blade = pygame.transform.scale(leaf, (size, int(size * 0.8)))
                if side < 0:
                    blade = pygame.transform.flip(blade, True, False)
                surface.blit(blade, (x + side * 3 - (size if side < 0 else 0), y - size // 3))

        # uchopovaci konec - svitici bobule, at je jasne kam skocit
        pygame.draw.circle(surface, color("root_dark"), (tip.x, tip.y), 12)
        pygame.draw.circle(surface, color("leaf"), (tip.x, tip.y), 9)
        pygame.draw.circle(surface, color("grass_light"), (tip.x - 3, tip.y - 3), 4)

        # kdyz hrac visi vys, oznac i misto, kde drzi
        if self.rider is not None and self.hold < self.length - 4:
            hx, hy = self.hold_point()
            held = camera.apply(pygame.Rect(hx, hy, 1, 1))
            pygame.draw.circle(surface, color("leaf"), (held.x, held.y), 6)

    def add_light(self, scene, camera) -> None:
        """Konec liany slabe sviti, aby byl videt i v setmelych mistech."""
        tip_x, tip_y = self.tip()
        tip = camera.apply(pygame.Rect(tip_x, tip_y, 1, 1))
        scene.add(
            lighting.Light(tip.x, tip.y, 70, color("leaf"), flicker=0.1, strength=0.7)
        )


def apply_gravity_hint() -> float:
    """Gravitace, se kterou pocita kyvadlo - drzi se herni konstanty."""
    return GRAVITY


class Lever:
    """Paka na zdi. Hrac ji prehodi klavesou E, stejne jako mluvi s NPC."""

    INTERACT_RANGE = 40

    def __init__(self, x: int, y: int, group: int = 0):
        self.group = group
        self.rect = pygame.Rect(x, y, TILE_SIZE, TILE_SIZE)
        self.pulled = False
        self.image = scenery.image("field_lever")
        self.pulled_image = pygame.transform.flip(self.image, True, False)

    def near(self, player) -> bool:
        return (
            abs(player.rect.centerx - self.rect.centerx) < self.INTERACT_RANGE
            and abs(player.rect.bottom - self.rect.bottom) < TILE_SIZE
        )

    def pull(self) -> bool:
        """Vraci True, kdyz se paka prave prehodila."""
        if self.pulled:
            return False
        self.pulled = True
        assets.play("plate", 0.5)
        return True

    def draw(self, surface: pygame.Surface, camera, player=None) -> None:
        rect = camera.apply(self.rect)
        if self.image is not None:
            image = self.image
            if self.pulled:
                image = self.pulled_image
            art.plant(surface, image, rect.centerx, rect.bottom, sink=1)
        else:
            pygame.draw.rect(surface, color("stone_dark"), (rect.x + 6, rect.bottom - 10, 20, 10))
            tip = (rect.centerx + (10 if self.pulled else -10), rect.bottom - 30)
            pygame.draw.line(surface, color("chest_metal"), (rect.centerx, rect.bottom - 8), tip, 3)
            pygame.draw.circle(surface, color("coin"), tip, 4)
        if player is not None and not self.pulled and self.near(player):
            _prompt(surface, rect.centerx, rect.y + 4)


def _prompt(surface, x, y) -> None:
    # import az tady - dialogue tahne fonty a view, puzzle ma zustat lehky
    from src import dialogue
    dialogue.draw_prompt(surface, x, y, "E")


class Lift:
    """Plosina na retezech. Po sepnuti sve skupiny jezdi mezi domovskou a
    cilovou polohou porad dokola - kdo ji zmeska, pocka na dalsi jizdu a
    level se nikdy nezasekne s vytahem na spatnem konci.

    Nese hrace jako pohybliva plosina - kolize jen shora, takze hrace pod ni
    nikdy nerozmackne. Kdyz skupinu pusti pridrzovaci tlacitko, vrati se
    domu a zustane stat.
    """

    def __init__(self, x: int, y: int, width_tiles: int, target_y: int,
                 group: int = 0, ceiling_y: int = 0):
        self.group = group
        self.rect = pygame.Rect(x, y + 6, width_tiles * TILE_SIZE, TILE_SIZE - 6)
        self.home_y = self.rect.y
        self.target_y = target_y + 6
        self.ceiling_y = ceiling_y      # odkud visi retezy (strop nad sachtou)
        self.active = False
        self.heading_home = False       # kterym smerem prave jede (jen kdyz je active)
        self.pause = 0
        self.dx = 0.0
        self.dy = 0.0
        self.image = None
        # `deck` je posun od horni hrany obrazku k prknu, na kterem se stoji.
        # Bez nej se sprite kreslil od horniho okraje a hrac pak "jel" ve
        # vzduchu asi pul dlazdice nad viditelnou plosinou.
        self.deck = 0
        source = art.trimmed(art.HANGING_PLATFORM)
        if source is not None:
            width = self.rect.width + 14
            scale = width / source.get_width()
            self.image = pygame.transform.scale(
                source, (width, max(1, int(source.get_height() * scale)))
            )
            self.deck = art.deck_top(self.image)

    @property
    def arrived(self) -> bool:
        return self.active and self.rect.y == self.target_y

    @property
    def goal_y(self) -> int:
        if not self.active:
            return self.home_y
        return self.home_y if self.heading_home else self.target_y

    def trigger(self) -> None:
        if not self.active:
            self.active = True
            self.heading_home = False
            self.pause = 0
            assets.play("gate", 0.4)

    def release(self) -> None:
        """Skupina se uvolnila - vytah se vraci domu a stoji."""
        if self.active:
            self.active = False
            assets.play("gate", 0.3)

    def update(self) -> None:
        self.dy = 0.0
        goal = self.goal_y
        if self.rect.y == goal:
            if self.active:
                # v koncove poloze chvili pocka a jede zpatky
                self.pause += 1
                if self.pause >= LIFT_PAUSE:
                    self.pause = 0
                    self.heading_home = not self.heading_home
            return
        if abs(goal - self.rect.y) <= LIFT_SPEED:
            self.dy = goal - self.rect.y
            self.rect.y = goal
        else:
            self.dy = LIFT_SPEED if goal > self.rect.y else -LIFT_SPEED
            self.rect.y += round(self.dy)

    def draw(self, surface: pygame.Surface, camera) -> None:
        rect = camera.apply(self.rect)
        anchor_y = rect.y - (self.rect.y - self.ceiling_y)
        top = rect.y - self.deck          # kam prijde horni okraj obrazku
        # retezy od stropu k zavesu plosiny
        for cx in (rect.x + 8, rect.right - 8):
            y = anchor_y
            while y < top:
                pygame.draw.rect(surface, color("chest_metal"), (cx - 2, y, 4, 6))
                pygame.draw.rect(surface, color("stone_dark"), (cx - 1, y + 6, 2, 4))
                y += 10
        if self.image is not None:
            surface.blit(self.image, (rect.x - 7, top))
        else:
            pygame.draw.rect(surface, color("root_dark"), rect)
            pygame.draw.rect(surface, color("root"), rect.inflate(-4, -4))


class Bridge:
    """Most z prken, ktery se po sepnuti vysune pres propast, prkno po prknu.

    Kazde vysunute prkno je pevny blok - tenky, jen horni cast dlazdice.
    """

    def __init__(self, x: int, y: int, width_tiles: int, group: int = 0):
        self.group = group
        self.x = x
        self.y = y
        self.width_tiles = width_tiles
        self.active = False
        self.extended = 0
        self.timer = 0
        self.image = None
        source = art.trimmed(art.PLANK_SPRITE)
        if source is not None:
            self.image = pygame.transform.scale(source, (TILE_SIZE, 16))

    def segment(self, index: int) -> pygame.Rect:
        return pygame.Rect(self.x + index * TILE_SIZE, self.y, TILE_SIZE, 14)

    @property
    def solids(self) -> list[pygame.Rect]:
        return [self.segment(i) for i in range(self.extended)]

    def trigger(self) -> None:
        if not self.active:
            self.active = True
            assets.play("gate", 0.4)

    def release(self) -> None:
        if self.active:
            self.active = False

    def update(self) -> tuple[pygame.Rect | None, pygame.Rect | None]:
        """Vraci (nove vysunute prkno, prave zasunute prkno) - kolizni
        obdelniky, nebo None."""
        if self.active and self.extended < self.width_tiles:
            self.timer += 1
            if self.timer < BRIDGE_STEP:
                return None, None
            self.timer = 0
            self.extended += 1
            return self.segment(self.extended - 1), None
        if not self.active and self.extended > 0:
            self.timer += 1
            if self.timer < BRIDGE_STEP:
                return None, None
            self.timer = 0
            self.extended -= 1
            return None, self.segment(self.extended)
        return None, None

    def draw(self, surface: pygame.Surface, camera) -> None:
        for i in range(self.extended):
            rect = camera.apply(self.segment(i))
            if self.image is not None:
                surface.blit(self.image, (rect.x, rect.y - 1))
            else:
                pygame.draw.rect(surface, color("root_dark"), rect)
                pygame.draw.rect(surface, color("root"), rect.inflate(-2, -4))
        if self.extended < self.width_tiles:
            # naznak, kam most povede: kolik na protejsi strane
            end = camera.apply(self.segment(self.width_tiles - 1))
            pygame.draw.rect(surface, color("root_dark"), (end.right - 4, end.y - 4, 4, 10))


class Crumble:
    """Drolici se dlazdice: chvili po slapnuti se utrhne a spadne."""

    def __init__(self, x: int, y: int, region="grove", tint=(255, 255, 255)):
        self.rect = pygame.Rect(x, y, TILE_SIZE, TILE_SIZE)
        self.home_y = y
        self.timer = 0
        self.state = "intact"       # intact | shaking | falling | gone
        self.fall = 0.0
        self.respawn = 0
        variants = scenery.crumble_images(region)
        col, row = x // TILE_SIZE, y // TILE_SIZE
        self.image = variants[(col + row * 13) % len(variants)].copy()
        self.image.fill(tint, special_flags=pygame.BLEND_RGB_MULT)

    @property
    def solid(self) -> bool:
        return self.state in ("intact", "shaking")

    def update(self, player) -> bool:
        """Vraci True ve snimku, kdy dlazdice prestane byt pevna."""
        if self.state == "intact":
            standing = (
                player.on_ground
                and abs(player.rect.bottom - self.rect.top) <= 2
                and player.rect.right > self.rect.left + 2
                and player.rect.left < self.rect.right - 2
            )
            if standing:
                self.state = "shaking"
                self.timer = 0
            return False
        if self.state == "shaking":
            self.timer += 1
            if self.timer >= CRUMBLE_HOLD:
                self.state = "falling"
                self.fall = 0.0
                assets.play("wall", 0.3)
                return True
            return False
        if self.state == "falling":
            self.fall += 0.4
            self.rect.y += int(self.fall)
            if self.rect.y > self.home_y + TILE_SIZE * 3:
                self.state = "gone"
                self.respawn = CRUMBLE_RESPAWN
            return False
        self.respawn -= 1
        if self.respawn <= 0:
            self.state = "intact"
            self.rect.y = self.home_y
        return False

    def draw(self, surface: pygame.Surface, camera) -> None:
        if self.state == "gone":
            return
        rect = camera.apply(self.rect)
        shake = (self.timer % 4) - 2 if self.state == "shaking" else 0
        if self.image is not None:
            image = self.image
            if self.state == "falling":
                image = image.copy()
                image.set_alpha(max(40, 255 - int(self.fall * 40)))
            surface.blit(image, (rect.x + shake, rect.y))
        else:
            pygame.draw.rect(surface, color("stone"), rect.move(shake, 0))


class OneWay:
    """Tenka plosina, na kterou se da vyskocit zespodu a stoupnout shora."""

    def __init__(self, x: int, y: int):
        self.rect = pygame.Rect(x, y, TILE_SIZE, 10)
        self.image = None
        source = art.trimmed(art.PLANK_SPRITE)
        if source is not None:
            self.image = pygame.transform.scale(source, (TILE_SIZE, 14))

    def draw(self, surface: pygame.Surface, camera) -> None:
        rect = camera.apply(self.rect)
        if self.image is not None:
            surface.blit(self.image, (rect.x, rect.y - 2))
        else:
            pygame.draw.rect(surface, color("root"), rect)


ISLE_SIDE = 6            # o kolik pixelu ostruvek presahuje plosinu do stran
ISLE_MAX_HEIGHT = 78     # vys uz by visel pres plosinu pod sebou
ISLE_SINK = 2            # hrac stoji kousek v trave ostruvku, ne na stebelech


class Isle:
    """Souvisla rada pruchozich plosin nakreslena jako letajici ostruvek.

    Driv to byla prkna visici v prazdnu - bez provazu, bez sloupu, bez
    niceho, a vypadala jako zapomenuta kulisa. Ostruvek (nebo obláček v
    nebeskych levelech) ve vzduchu viset ma - presne jako v Raymanovi.
    Kolize zustava na `OneWay`, tohle je jen obrazek.
    """

    def __init__(self, x: int, y: int, width_px: int, cloud: bool = False, *, region: str = "grove"):
        self.x = x
        self.y = y
        self.width = width_px
        self.image = None
        self.deck = 0
        width = width_px + 2 * ISLE_SIDE
        if cloud and scenery.family(region) == "ruin":
            self.image = _scaled_isle(art.grounded(art.CLOUD_PLATFORM), width)
            if self.image is not None:
                self.deck = _solid_row(self.image)
        else:
            from src import birch_grove
            self.image = birch_grove.island(width, x * 673 + y, region)
            self.deck = scenery.BANK_DECK + ISLE_SINK

    def draw(self, surface: pygame.Surface, camera) -> bool:
        """False = obrazek chybi a maji se kreslit puvodni prkna."""
        if self.image is None:
            return False
        spot = camera.apply(pygame.Rect(self.x, self.y, 1, 1))
        surface.blit(self.image, (spot.x - ISLE_SIDE, spot.y - self.deck + ISLE_SINK))
        return True


def _scaled_isle(source: pygame.Surface | None, width: int) -> pygame.Surface | None:
    """Ostruvek roztazeny na sirku plosiny, zastropovany na vysku."""
    if source is None or source.get_width() == 0:
        return None
    height = min(ISLE_MAX_HEIGHT, round(source.get_height() * width / source.get_width()))
    return pygame.transform.scale(source, (max(1, width), max(1, height)))


def _solid_row(image: pygame.Surface, share: float = 0.7) -> int:
    """Prvni radek, ktery je z vetsi casti plny - zacatek travy pod stebly."""
    width, height = image.get_size()
    for y in range(height):
        filled = sum(1 for x in range(width) if image.get_at((x, y)).a >= art.SOLID_ALPHA)
        if filled >= width * share:
            return y
    return 0


class Crate:
    """Bedna, kterou hrac tlaci pred sebou.

    Pada, stoji na zemi, drzi tlacitka a da se na ni vylezt - o jednu
    dlazdici vys, nez kam hrac vyskoci sam. Kdyz spadne na bodce, rozbije
    se a objevi se zase tam, kde byla na zacatku, aby se level nezasekl.
    """

    def __init__(self, x: int, y: int):
        self.rect = pygame.Rect(x, y, TILE_SIZE, TILE_SIZE)
        self.spawn = (x, y)
        self.vy = 0.0
        self.on_ground = False
        self.wobble = 0
        # o par pixelu vyssi nez kolize: horni hrana sedi s tou, na ktere se
        # stoji, a spodek je zaboreny v trave
        source = art.grounded(art.CRATE_SPRITE)
        self.image = (
            pygame.transform.scale(source, (TILE_SIZE, TILE_SIZE + art.FOOT_SINK))
            if source is not None else None
        )

    def reset(self) -> None:
        self.rect.topleft = self.spawn
        self.vy = 0.0
        self.wobble = 12

    def others(self, solids: list[pygame.Rect]) -> list[pygame.Rect]:
        """Pevne bloky bez vlastniho obdelniku (ten je v seznamu levelu taky)."""
        return [tile for tile in solids if tile is not self.rect]

    def fall(self, solids: list[pygame.Rect], oneways=()) -> None:
        """Gravitace a dopad. Bedna nikdy neleti nahoru."""
        self.vy = min(self.vy + GRAVITY, 12.0)
        previous_bottom = self.rect.bottom
        self.rect.y += round(self.vy)
        self.on_ground = False
        for tile in self.others(solids):
            if self.rect.colliderect(tile):
                self.rect.bottom = tile.top
                self.on_ground = True
                self.vy = 0.0
        for plank in oneways:
            if previous_bottom <= plank.rect.top + 1 and self.rect.colliderect(plank.rect):
                self.rect.bottom = plank.rect.top
                self.on_ground = True
                self.vy = 0.0
        if self.wobble > 0:
            self.wobble -= 1

    def push(self, dx: int, solids: list[pygame.Rect]) -> int:
        """Posune bednu o `dx`, dokud nenarazi. Vraci skutecny posun."""
        if dx == 0:
            return 0
        moved = self.rect.copy()
        moved.x += dx
        for tile in self.others(solids):
            if moved.colliderect(tile):
                if dx > 0:
                    moved.right = tile.left
                else:
                    moved.left = tile.right
        actual = moved.x - self.rect.x
        self.rect.x = moved.x
        return actual

    def draw(self, surface: pygame.Surface, camera) -> None:
        rect = camera.apply(self.rect)
        shake = (self.wobble % 4) - 2 if self.wobble else 0
        if self.image is not None:
            if self.on_ground:
                art.draw_shadow(surface, rect.centerx, rect.bottom, rect.width + 10)
            surface.blit(self.image, (rect.x + shake, rect.y))
        else:
            pygame.draw.rect(surface, color("wood_dark"), rect.move(shake, 0))
            pygame.draw.rect(surface, color("wood"), rect.inflate(-6, -6).move(shake, 0))


class Updraft:
    """Vzdusny proud z gejziru. Kdo do nej vleti, stoupa - archandel s
    potrhanymi kridly aspon takhle vyleti, kam by nedoskocil."""

    def __init__(self, x: int, y: int, height_tiles: int):
        self.rect = pygame.Rect(x + 3, y, TILE_SIZE - 6, height_tiles * TILE_SIZE)
        self.base = (x + TILE_SIZE // 2, y + height_tiles * TILE_SIZE)
        self.height_tiles = height_tiles
        self.phase = (x * 0.013) % math.tau

    def lift(self, body) -> bool:
        """Zvedne teleso (hrac), kdyz je v proudu. Vraci True, kdyz zvedlo."""
        if not self.rect.colliderect(body.rect):
            return False
        body.vy = max(UPDRAFT_MAX, body.vy - UPDRAFT_LIFT)
        return True

    def draw(self, surface: pygame.Surface, camera) -> None:
        rect = camera.apply(self.rect)
        time = pygame.time.get_ticks()

        # zdroj dole - gejzir; sedi na dlazdici pod sloupcem
        geyser = art.trimmed(art.GEYSER)
        if geyser is not None:
            size = (TILE_SIZE + 16, 40)
            image = art.fitted(art.GEYSER, size)
            surface.blit(image, (rect.centerx - size[0] // 2, rect.bottom - size[1] + 6))

        # stoupajici obláčky - kazdy ma svou fazi, at netvori sloupec kulicek
        wisp = art.trimmed(art.WISP)
        count = max(3, self.height_tiles * 2)
        for i in range(count):
            t = ((time * 0.0011) + i / count + self.phase) % 1.0
            y = rect.bottom - t * rect.height
            x = rect.centerx + math.sin(t * 9 + i) * (rect.width // 2 - 4)
            size = int(14 + 10 * (1 - t))
            alpha = int(200 * (1 - t) * min(1.0, t * 6))
            if wisp is not None:
                image = art.fitted(art.WISP, (size, size)).copy()
                image.set_alpha(alpha)
                surface.blit(image, (int(x) - size // 2, int(y) - size // 2))
            else:
                pygame.draw.circle(surface, color("cave_glow"), (int(x), int(y)), size // 3)

    def add_light(self, scene, camera) -> None:
        rect = camera.apply(self.rect)
        scene.add(lighting.Light(rect.centerx, rect.bottom - 10, 90, color("rune"), flicker=0.2,
                                 strength=0.8))


def _mix(a: tuple, b: tuple, t: float) -> tuple:
    t = max(0.0, min(1.0, t))
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class _GateArt:
    """Hotovy oblouk brany: obrazek, pruchod a mista run (vse v px obrazku)."""

    def __init__(self, image: pygame.Surface, opening: pygame.Rect,
                 runes: list[tuple[int, int]]):
        self.image = image
        self.opening = opening
        self.runes = runes


_GATE_ART: dict[int, "_GateArt | None"] = {}
_VORTEX: dict[tuple, list[pygame.Surface]] = {}


def _runs(image: pygame.Surface, y: int) -> list[tuple[int, int, bool]]:
    """Useky radku `y`: (od, do, je_kamen). Kamen = alfa nad prahem kresby."""
    runs: list[tuple[int, int, bool]] = []
    for x in range(image.get_width()):
        solid = image.get_at((x, y)).a > art.SOLID_ALPHA
        if runs and runs[-1][2] == solid:
            runs[-1] = (runs[-1][0], x + 1, solid)
        else:
            runs.append((x, x + 1, solid))
    return runs


def _gate_art(height: int) -> "_GateArt | None":
    """Oblouk brany s rozsirenym pruchodem.

    Dodany oblouk ma mezi sloupy jen uzkou skulinu (ctvrtinu sirky) a tentyz
    obrazek stoji v ruinach i jako kulisa - brana od nej nesla poznat. Proto
    se tu oblouk rozstrihne v pulce pruchodu a sloupy se od sebe odsunou;
    preklad nad pruchodem se doplni opakovanim jeho prostredniho kusu.
    Pruchod a sloupy se hledaji v obrazku, ne natvrdo, at sedi i jina kresba.
    """
    if height in _GATE_ART:
        return _GATE_ART[height]
    source = art.grounded(art.PORTAL_FRAME)
    result = None
    if source is not None:
        w, h = source.get_size()
        probe = int(h * 0.6)
        runs = _runs(source, probe)
        gaps = [run for run in runs[1:-1] if not run[2]]
        if gaps:
            gap = max(gaps, key=lambda run: run[1] - run[0])
            left_pillar = runs[runs.index(gap) - 1]
            right_pillar = runs[runs.index(gap) + 1]
            middle = (gap[0] + gap[1]) // 2
            top = probe
            while top > 0 and source.get_at((middle, top - 1)).a <= art.SOLID_ALPHA:
                top -= 1
            widen = PORTAL_WIDEN
            wide = pygame.Surface((w + widen, h), pygame.SRCALPHA)
            wide.blit(source, (0, 0), pygame.Rect(0, 0, middle, h))
            wide.blit(source, (middle + widen, 0), pygame.Rect(middle, 0, w - middle, h))
            # preklad: prostredni kus nad pruchodem se zopakuje do mezery
            strip = pygame.Rect(middle - widen // 2, 0, widen, top)
            wide.blit(source, (middle, 0), strip)

            scale = height / h
            size = (max(1, round((w + widen) * scale)), height)
            image = pygame.transform.scale(wide, size)
            opening = pygame.Rect(
                round(gap[0] * scale), round(top * scale),
                round((gap[1] - gap[0] + widen) * scale),
                height - art.FOOT_SINK - round(top * scale),
            )
            pillars = (
                round((left_pillar[0] + left_pillar[1]) / 2 * scale),
                round(((right_pillar[0] + right_pillar[1]) / 2 + widen) * scale),
            )
            rows = [round(h * share * scale) for share in (0.80, 0.64, 0.48)]
            runes = [(x, y) for y in rows for x in pillars]
            result = _GateArt(image, opening, runes)
    _GATE_ART[height] = result
    return result


def _vortex_frames(size: tuple[int, int], pair: int) -> list[pygame.Surface]:
    """Predpocitana otacka viru v pruchodu - spirala ve trech barvach paru.

    Jas je stupnovany do peti urovni, at to drzi pixel art a neni to hladky
    prechod jako z jineho programu.
    """
    key = (size, pair)
    if key in _VORTEX:
        return _VORTEX[key]
    w, h = size
    deep, mid, bright = PORTAL_COLORS[pair]
    cx, cy = (w - 1) / 2, h * 0.58
    frames = []
    for index in range(PORTAL_SPIN_FRAMES):
        phase = math.tau * index / PORTAL_SPIN_FRAMES
        image = pygame.Surface((w, h), pygame.SRCALPHA)
        for y in range(h):
            for x in range(w):
                dx = (x - cx) / (w / 2)
                dy = (y - cy) / (h / 2)
                r = math.hypot(dx, dy)
                arm = math.sin(3 * math.atan2(dy, dx) + 6.0 * r - phase)
                core = max(0.0, 1.0 - r * 1.6)
                edge = max(0.0, abs(dx) - 0.75) * 2.5
                level = 0.28 + 0.24 * arm * (1.0 - core) + 0.8 * core + edge
                level = round(max(0.0, min(1.0, level)) * 4) / 4
                if level < 0.5:
                    shade = _mix(deep, mid, level * 2)
                else:
                    shade = _mix(mid, bright, (level - 0.5) * 2)
                image.set_at((x, y), (*shade, 236))
        frames.append(image)
    _VORTEX[key] = frames
    return frames


class Portal:
    """Brana, ktera hrace presune k druhe brane stejneho paru.

    Stoji na zemi jako dvere. Po pruchodu ma hrac chvili klid, aby ho druha
    brana neposlala hned zase zpatky.

    Kolize (`rect`) je uzka a uprostred pruchodu; kresba je kolem ni o dost
    vetsi - kamenny oblouk vyssi nez hrac, vir, runy a jiskry.
    """

    def __init__(self, x: int, y: int, pair: int = 0):
        self.pair = pair
        self.rect = pygame.Rect(x + 6, y - TILE_SIZE + 6, TILE_SIZE - 12, TILE_SIZE * 2 - 8)
        self.other: "Portal | None" = None
        self.phase = (x * 0.02) % math.tau
        self.tick = 0
        self.spin = 0.0
        self.charge = 0.0         # 0 = brana spi, 1 = hrac stoji u ni
        self.burst = 0            # odpocet zablesku po pruchodu
        self.arrival = False      # zablesk vystupni brany (vlna ven), jinak vstupni (dovnitr)
        # jiskry: [x, y, vx, vy, zbyva, celkem], x/y vuci stredu prahu
        self.sparks: list[list[float]] = []
        self.rng = random.Random(x * 31 + y)
        # Oblouk a otacka viru se spocitaji uz pri nacteni levelu (vir asi
        # 70 ms na barvu) - ne az pri prvnim kresleni, kdy by se hra zadrhla.
        gate = _gate_art(PORTAL_HEIGHT)
        if gate is not None:
            _vortex_frames(gate.opening.size, pair)

    def link(self, other: "Portal") -> None:
        self.other = other
        other.other = self

    def carry(self, body) -> bool:
        """Presune teleso k druhe brane. Vraci True, kdyz k tomu doslo.

        Po pruchodu hrac stoji v druhe brane; dokud z ni neodejde, zadna
        brana ho nebere - jinak by ho to hned poslalo zpatky."""
        if self.other is None or not self.rect.colliderect(body.rect):
            return False
        if body.portal_cooldown > 0:
            body.portal_cooldown = max(body.portal_cooldown, 2)
            return False
        body.rect.centerx = self.other.rect.centerx
        body.rect.bottom = self.other.rect.bottom
        body.portal_cooldown = PORTAL_COOLDOWN
        assets.play("portal", 0.45)
        self.flare(arrival=False)
        self.other.flare(arrival=True)
        return True

    def flare(self, arrival: bool) -> None:
        """Zablesk po pruchodu: vstupni brana nasaje, vystupni vyhodi."""
        self.burst = PORTAL_BURST
        self.arrival = arrival
        self.charge = 1.0
        dist = self.rect.width * 2.2      # odkud se jiskry stahuji do vstupni brany
        for i in range(18):
            angle = math.tau * i / 18 + self.rng.uniform(-0.15, 0.15)
            speed = self.rng.uniform(1.2, 2.6)
            if arrival:
                # z pruchodu ven na vsechny strany, vic do stran nez nahoru
                self.sparks.append([0.0, -TILE_SIZE, math.cos(angle) * speed * 1.3,
                                    math.sin(angle) * speed, 34, 34])
            else:
                # z okoli do stredu pruchodu
                self.sparks.append([math.cos(angle) * dist, -TILE_SIZE + math.sin(angle) * dist,
                                    -math.cos(angle) * speed, -math.sin(angle) * speed, 20, 20])

    def update(self, player=None) -> None:
        self.tick += 1
        near = (
            player is not None
            and abs(player.rect.centerx - self.rect.centerx) < PORTAL_AWAKE
            and abs(player.rect.bottom - self.rect.bottom) < 3 * TILE_SIZE
        )
        self.charge += ((1.0 if near else 0.0) - self.charge) * (0.06 if near else 0.03)
        if self.burst:
            self.burst -= 1
        # spici vir se toci pomalu (otacka za ~2 s), probuzeny za necelou
        # sekundu a pri zablesku se roztoci naplno
        self.spin += 0.18 + 0.32 * self.charge + 0.04 * self.burst

        # jiskry stoupaji od prahu; probuzena brana jich chrli vic
        every = 12 - int(8 * self.charge)
        if self.tick % max(2, every) == 0:
            spread = self.rect.width // 2 + 2
            life = self.rng.randint(40, 70)
            self.sparks.append([self.rng.uniform(-spread, spread), -2.0,
                                self.rng.uniform(-0.15, 0.15), -self.rng.uniform(0.35, 0.9),
                                life, life])
        alive = []
        for spark in self.sparks:
            spark[0] += spark[2]
            spark[1] += spark[3]
            spark[4] -= 1
            if spark[4] > 0:
                alive.append(spark)
        self.sparks = alive

    def _rune_light(self, index: int) -> float:
        """Jak moc sviti runa: spici brana jen doutna, probuzena se rozsviti
        odspodu nahoru (runy jsou serazene od spodnich)."""
        row = index // 2
        idle = 0.18 + 0.1 * math.sin(self.tick * 0.05 + self.phase + row)
        awake = max(0.0, min(1.0, self.charge * 3.0 - row))
        return max(idle, awake)

    def draw(self, surface: pygame.Surface, camera) -> None:
        rect = camera.apply(self.rect)
        ground = rect.bottom + PORTAL_FOOT
        deep, mid, bright = PORTAL_COLORS.get(self.pair, PORTAL_COLORS[0])
        gate = _gate_art(PORTAL_HEIGHT)
        if gate is None:
            pygame.draw.ellipse(surface, color("rune"), rect.inflate(-4, 0), 3)
            return
        image = gate.image
        # pruchod (ne stred obrazku) ma sedet na kolizi brany
        left = rect.centerx - gate.opening.centerx
        top = ground + art.FOOT_SINK - image.get_height()
        opening = gate.opening.move(left, top)
        flash = self.burst / PORTAL_BURST

        # vir v pruchodu - za obloukem, sloupy ho po stranach prekryji
        frames = _vortex_frames(gate.opening.size, self.pair)
        veil = frames[int(self.spin) % len(frames)].copy()
        # spici vir je pritmeny, probuzeny sviti naplno a pri pruchodu zbelá
        dim = int(150 + 105 * max(self.charge, flash))
        veil.fill((dim, dim, dim), special_flags=pygame.BLEND_RGB_MULT)
        boost = int(150 * flash)
        if boost:
            veil.fill((boost, boost, boost), special_flags=pygame.BLEND_RGB_ADD)
        surface.blit(veil, opening.topleft)

        art.plant(surface, image, left + image.get_width() // 2, ground)

        # runy na sloupech
        for index, (x, y) in enumerate(gate.runes):
            light = self._rune_light(index)
            glyph = PORTAL_RUNES[(index + self.pair) % len(PORTAL_RUNES)]
            dots = [(left + x - 1 + col, top + y - 2 + row)
                    for row, line in enumerate(glyph)
                    for col, bit in enumerate(line) if bit == "1"]
            if light > 0.4:
                # rozsvicena runa ma kolem sebe zar, jinak by na kameni zanikla
                halo = _mix(deep, mid, light)
                for gx, gy in dots:
                    surface.fill(halo, (gx - 1, gy - 1, 3, 3))
            shade = _mix(deep, bright, light)
            for gx, gy in dots:
                surface.fill(shade, (gx, gy, 1, 1))

        # zarici prah
        glow = int(80 + 60 * self.charge + 100 * flash + 20 * math.sin(self.tick * 0.08 + self.phase))
        sill = pygame.Rect(opening.x - 2, ground - 3, opening.width + 4, 4)
        surface.fill(_mix(mid, bright, glow / 255), sill.inflate(-4, -2))
        surface.fill(tuple(min(255, c * glow // 255) for c in mid), sill,
                     special_flags=pygame.BLEND_RGB_ADD)

        # jiskry
        cx = opening.centerx
        for x, y, _vx, _vy, left_life, full in self.sparks:
            share = left_life / full
            shade = _mix(deep, bright, share)
            size = 2 if share > 0.6 else 1
            surface.fill(shade, (int(cx + x), int(ground + y), size, size))

        # razova vlna: vystupni brana ji posle ven, vstupni ji stahne dovnitr
        # - prstenec z jisker, ne hladka cara, at sedi k pixel artu
        if self.burst:
            done = 1.0 - flash
            reach = done if self.arrival else 1.0 - done
            radius = 6 + reach * 40
            shade = _mix(mid, bright, flash)
            size = 2 if flash > 0.4 else 1
            turn = self.tick * (0.08 if self.arrival else -0.12)
            for i in range(20):
                angle = math.tau * i / 20 + turn
                dot_x = cx + math.cos(angle) * radius * 0.7
                dot_y = opening.centery + math.sin(angle) * radius * 0.9
                surface.fill(shade, (int(dot_x), int(dot_y), size, size))

    def add_light(self, scene, camera) -> None:
        rect = camera.apply(self.rect)
        _deep, mid, bright = PORTAL_COLORS.get(self.pair, PORTAL_COLORS[0])
        flash = self.burst / PORTAL_BURST
        scene.add(lighting.Light(rect.centerx, rect.centery, int(110 + 50 * self.charge + 70 * flash),
                                 _mix(mid, bright, 0.5), flicker=0.18,
                                 strength=min(1.0, 0.7 + 0.2 * self.charge + 0.3 * flash)))

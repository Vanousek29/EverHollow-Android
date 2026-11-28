"""Kontrola, jestli se level da dohrat.

Prochazi level skutecnou fyzikou hry: z kazdeho mista, kde hrac dosahne zeme,
zkousi vsechny rozumne skoky a chuze a diva se, kam dopadne. Z toho vznikne
mnozina mist, kam se hrac muze dostat - a proti ni se overi klic, truhly,
klece s tvorecky, lore tabulky, rozbitne zdi a dvere.

Fyzika je tu prepsana znovu (ne pres src.player), protoze BFS potrebuje
desetitisice simulaci a puvodni kod prochazi pri kazdem snimku seznam vsech
bloku levelu. Aby se obe verze nerozesly, `cross_check()` porovna vysledky
obou implementaci na nahodnych sekvencich vstupu.

Spusteni:  python tools/reachability.py
"""

import math
import os
import sys
from collections import deque

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

from src.player import AIR_DRAG, DOUBLE_JUMP_WINDOW, PLAYER_HEIGHT, PLAYER_WIDTH, Player  # noqa: E402
from src import puzzle  # noqa: E402
from src.puzzle import SwingVine  # noqa: E402
from src.settings import (  # noqa: E402
    COYOTE_TIME,
    GLIDE_FALL_SPEED,
    GRAVITY,
    JUMP_SPEED,
    MAX_FALL_SPEED,
    PLAYER_ACCEL,
    PLAYER_FRICTION,
    PLAYER_SPEED,
    TILE_SIZE,
)

ATTACK_REACH = 22          # dosah utoku bez vylepseni zbrane
ALL_GROUPS = (
    set(puzzle.TRIGGER_GROUPS.values()) | set(puzzle.LEVER_GROUPS.values())
    | set(puzzle.HOLD_GROUPS.values())
)
SPRING_SPEED = puzzle.SPRING_SPEED
# Konstanty liany se neopisuji, ale berou primo ze hry. Kdyz se driv psaly
# na dvou mistech, rozesly se a kontrola merila jinou lianu, nez jaka byla
# ve hre.
RELEASE_BOOST = puzzle.RELEASE_BOOST
SWING_FRAMES = (20, 30, 40, 50, 60, 75, 90, 110)   # kdy se hrac z liany pusti
CELL = 8                   # jemnost mrizky, do ktere se zaznamenava pohyb
STATE_SNAP = 8             # dve dopadnuti blizsi nez tohle jsou totez misto
MAX_FLIGHT = 200           # snimku na jednu akci

# (smer, kolik snimku se drzi skok). 999 = druhy stisk ve vzduchu spusti plachteni.
JUMP_ACTIONS = [
    (direction, hold)
    for direction in (-1, 0, 1)
    for hold in (5, 12, 25, 999)
]
# Ve vzdusnem proudu: kolik snimku hrac stoupa rovne, nez vyrazi do strany.
DRAFT_RISES = (10, 20, 30, 45, 60, 80, 100)


class Body:
    """Hrac oproseteny na to, co ovlivnuje pohyb."""

    __slots__ = ("x", "y", "vx", "vy", "on_ground", "coyote", "jump_buffer", "jump_held",
                 "portal_cooldown", "jump_started", "double_jump_window", "glide_requested")

    vine = None
    press_jump = Player.press_jump
    release_jump = Player.release_jump

    def __init__(self, x: int, y: int):
        self.x = x
        self.y = y
        self.vx = 0.0
        self.vy = 0.0
        self.on_ground = False
        self.coyote = 0
        self.jump_buffer = 0
        self.jump_started = False
        self.glide_requested = False
        self.double_jump_window = 0
        self.jump_held = False
        self.portal_cooldown = 0

    def copy(self) -> "Body":
        other = Body(self.x, self.y)
        other.vx = self.vx
        other.vy = self.vy
        other.on_ground = self.on_ground
        other.coyote = self.coyote
        other.jump_buffer = self.jump_buffer
        other.jump_started = self.jump_started
        other.glide_requested = self.glide_requested
        other.double_jump_window = self.double_jump_window
        other.jump_held = self.jump_held
        other.portal_cooldown = self.portal_cooldown
        return other

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(self.x, self.y, PLAYER_WIDTH, PLAYER_HEIGHT)

    @rect.setter
    def rect(self, value: pygame.Rect) -> None:
        self.x, self.y = value.x, value.y


class World:
    """Pevne bloky levelu v mrizce, at jde kolize resit lokalne."""

    def __init__(
        self,
        level,
        ignore_breakables: bool = False,
        open_gates: bool = False,
        use_springs: bool = True,
        use_vines: bool = True,
        triggered: set | None = None,
        use_lifts: bool = True,
        use_bridges: bool = True,
        use_crumble: bool = True,
        use_oneways: bool = True,
        crates: tuple | None = None,
        use_crates: bool = True,
        use_updrafts: bool = True,
        use_portals: bool = True,
        broken: set | None = None,
    ):
        """`triggered` = skupiny spinacu, ktere uz jsou sepnute; `open_gates`
        je zkratka pro "vsechny". Mrize techto skupin jsou pryc, vytahy stoji
        v cili a mosty jsou vysunute.

        `crates` = polohy beden (x, y) v teto konfiguraci; None = tam, kde
        zacinaji. Bedna je pevny blok a tlacitko pod ni je sepnute."""
        self.width = level.pixel_width
        self.height = level.pixel_height
        if crates is None:
            crates = tuple((c.rect.x, c.rect.y) for c in level.crates)
        self.crates = crates if use_crates else ()
        self.triggered = set(triggered or ())
        # bedna na tlacitku ho drzi - i pridrzovaci
        for plate in level.plates:
            zone = plate.rect.inflate(0, 8)
            if any(zone.colliderect(pygame.Rect(x, y, TILE_SIZE, TILE_SIZE)) for x, y in self.crates):
                self.triggered.add(plate.group)
        if open_gates:
            self.triggered = set(ALL_GROUPS)

        # `broken` = zdi, na ktere uz hrac dosahl a rozbil je; `ignore_breakables`
        # je zkratka pro "vsechny". Zbytek zdi jeste stoji a prekazi.
        skip = set()
        if ignore_breakables:
            skip |= {(wall.rect.x // TILE_SIZE, wall.rect.y // TILE_SIZE) for wall in level.walls}
        elif broken:
            skip |= set(broken)
        # po sepnuti mrize vyjedou nahoru a prestanou prekazet
        skip |= {
            (gate.home.x // TILE_SIZE, gate.home.y // TILE_SIZE)
            for gate in level.gates if gate.group in self.triggered
        }
        if not use_crumble:
            skip |= {(c.rect.x // TILE_SIZE, c.rect.y // TILE_SIZE) for c in level.crumbles}
        # bedny se berou z konfigurace, ne z vychozi polohy v levelu
        skip |= {(c.rect.x // TILE_SIZE, c.rect.y // TILE_SIZE) for c in level.crates}

        self.solid: set[tuple[int, int]] = set()
        for rect in level.solid_rects:
            cell = (rect.x // TILE_SIZE, rect.y // TILE_SIZE)
            if cell not in skip:
                self.solid.add(cell)
        for x, y in self.crates:
            self.solid.add((x // TILE_SIZE, y // TILE_SIZE))

        self.updrafts = [d.rect for d in level.updrafts] if use_updrafts else []
        self.portals: list[tuple[pygame.Rect, pygame.Rect]] = []
        if use_portals:
            for portal in level.portals:
                if portal.other is not None:
                    self.portals.append((portal.rect, portal.other.rect))
        # vysunuty most = pevna prkna
        if use_bridges:
            for bridge in level.bridges:
                if bridge.group in self.triggered:
                    for i in range(bridge.width_tiles):
                        seg = bridge.segment(i)
                        self.solid.add((seg.x // TILE_SIZE, seg.y // TILE_SIZE))

        self.spikes = [spike.rect for spike in level.spikes]
        self.springs = [spring.rect for spring in level.springs] if use_springs else []
        self.vines = (
            [(vine.anchor, vine.length) for vine in level.vines] if use_vines else []
        )
        # plosiny, ktere drzi jen shora: pruchozi prkna a vytahy (doma, nebo
        # v cili, kdyz je jejich skupina sepnuta)
        self.oneways: list[pygame.Rect] = []
        if use_oneways:
            self.oneways += [ow.rect for ow in level.oneways]
        # Vytah: nastoupit se da doma; kdyz je jeho skupina sepnuta, sveze
        # hrace do cile. Obe polohy jsou plosiny, jizda je hrana v explore().
        self.rides: list[tuple[pygame.Rect, pygame.Rect]] = []
        if use_lifts:
            for lift in level.lifts:
                home = lift.rect.copy()
                home.y = lift.home_y
                self.oneways.append(home)
                if lift.group in self.triggered:
                    target = lift.rect.copy()
                    target.y = lift.target_y
                    self.oneways.append(target)
                    # vytah jezdi porad dokola, sveze obema smery
                    self.rides.append((home, target))
                    self.rides.append((target, home))

    def candidates(self, rect: pygame.Rect) -> list[pygame.Rect]:
        """Bloky kolem hrace, v poradi po radcich - stejne jako v level.py."""
        left = rect.left // TILE_SIZE - 1
        right = rect.right // TILE_SIZE + 1
        top = rect.top // TILE_SIZE - 1
        bottom = rect.bottom // TILE_SIZE + 1

        found = []
        for row in range(top, bottom + 1):
            for col in range(left, right + 1):
                if (col, row) in self.solid:
                    found.append(
                        pygame.Rect(col * TILE_SIZE, row * TILE_SIZE, TILE_SIZE, TILE_SIZE)
                    )
        return found

    def on_spikes(self, rect: pygame.Rect) -> bool:
        return any(rect.colliderect(spike) for spike in self.spikes)


def step(body: Body, world: World, direction: int, hold_jump: bool) -> None:
    """Jeden snimek. Poradi ukonu presne kopiruje Player.update a Player._move."""
    # vodorovny vstup (Player.handle_input) vcetne udrzeni rozletu
    if abs(body.vx) > PLAYER_SPEED:
        body.vx *= PLAYER_FRICTION if body.on_ground else AIR_DRAG
        if direction and (direction > 0) != (body.vx > 0):
            body.vx += PLAYER_ACCEL * direction
    elif direction:
        body.vx += PLAYER_ACCEL * direction
        body.vx = max(-PLAYER_SPEED, min(PLAYER_SPEED, body.vx))
    else:
        body.vx *= PLAYER_FRICTION
        if abs(body.vx) < 0.1:
            body.vx = 0.0

    if body.double_jump_window > 0:
        body.double_jump_window -= 1
    # skok z bufferu
    if body.jump_buffer > 0 and (body.on_ground or body.coyote > 0):
        body.jump_started = True
        body.glide_requested = False
        body.double_jump_window = DOUBLE_JUMP_WINDOW
        body.vy = JUMP_SPEED
        body.on_ground = False
        body.coyote = 0
        body.jump_buffer = 0
    if body.jump_buffer > 0:
        body.jump_buffer -= 1

    body.vy += GRAVITY
    gliding = body.glide_requested and not body.on_ground and body.vy > 0
    body.vy = min(body.vy, GLIDE_FALL_SPEED if gliding else MAX_FALL_SPEED)

    # vzdusny proud zvedne hrace (stejne jako Player.update)
    if body.portal_cooldown > 0:
        body.portal_cooldown -= 1
    rect = body.rect
    for draft in world.updrafts:
        if draft.colliderect(rect):
            body.vy = max(puzzle.UPDRAFT_MAX, body.vy - puzzle.UPDRAFT_LIFT)
            body.on_ground = False
            break

    # --- pohyb po osach zvlast ---
    rect = body.rect
    rect.x += round(body.vx)
    for tile in world.candidates(rect):
        if rect.colliderect(tile):
            if body.vx > 0:
                rect.right = tile.left
            elif body.vx < 0:
                rect.left = tile.right
            body.vx = 0.0

    body.on_ground = False
    previous_bottom = rect.bottom
    rect.y += round(body.vy)
    for tile in world.candidates(rect):
        if rect.colliderect(tile):
            if body.vy > 0:
                rect.bottom = tile.top
                body.on_ground = True
            elif body.vy < 0:
                rect.top = tile.bottom
            body.vy = 0.0

    # pruchozi plosiny a vytahy drzi jen shora (stejne jako Player._move)
    if body.vy >= 0:
        for plank in world.oneways:
            if previous_bottom <= plank.top + 1 and rect.colliderect(plank):
                rect.bottom = plank.top
                body.on_ground = True
                body.vy = 0.0

    rect.left = max(rect.left, 0)
    rect.right = min(rect.right, world.width)

    # odrazovy mustek vystreli hrace vys, nez dokaze skokem
    if body.vy >= 0:
        for spring in world.springs:
            if rect.colliderect(spring.inflate(0, 6)) and rect.bottom <= spring.bottom:
                rect.bottom = spring.top
                body.vy = SPRING_SPEED
                body.on_ground = False
                break

    # portal presune hrace k druhe brane (stejne jako Portal.carry)
    for here, there in world.portals:
        if not here.colliderect(rect):
            continue
        if body.portal_cooldown > 0:
            body.portal_cooldown = max(body.portal_cooldown, 2)
        else:
            rect.centerx = there.centerx
            rect.bottom = there.bottom
            body.portal_cooldown = puzzle.PORTAL_COOLDOWN
        break

    body.x, body.y = rect.x, rect.y

    if body.on_ground:
        body.jump_started = False
        body.glide_requested = False
        body.double_jump_window = 0
        body.coyote = COYOTE_TIME
    elif body.coyote > 0:
        body.coyote -= 1


def run_action(
    body: Body, world: World, direction, jump_hold: int | None, visited: set
) -> Body | None:
    """Odsimuluje jednu akci. Vraci stav po dopadu, nebo None kdyz to nevyslo.

    `direction` je bud cislo (-1/0/1 po celou akci), nebo dvojice
    (kolik snimku stat na miste, smer potom) - to je stoupani v proudu a
    nasledny odlet do strany.
    """
    body = body.copy()
    if jump_hold is not None:
        body.press_jump()
    if isinstance(direction, tuple):
        # vzdusny proud: dojit do sloupce, stat a nechat se vynest, pak uhnout
        approach, toward, rise, later = direction

        def direction_at(frame: int) -> int:
            if frame < approach:
                return toward
            if frame < approach + rise:
                return 0
            return later

        settle_after = approach + 2
    else:
        def direction_at(frame: int) -> int:
            return direction

        settle_after = 2

    frames = 0
    while frames < MAX_FLIGHT:
        if jump_hold == 999 and frames == DOUBLE_JUMP_WINDOW - 2:
            body.release_jump()
            body.press_jump()
        if jump_hold is not None and frames == jump_hold:
            # pusteni skoku zkrati vysku, stejne jako Player.release_jump
            body.release_jump()

        step(body, world, direction_at(frames), body.jump_held)
        frames += 1

        rect = body.rect
        if world.on_spikes(rect):
            return None                       # bodce = smrt, tudy cesta nevede
        if rect.top > world.height:
            return None                       # pad mimo mapu

        _mark(visited, rect)

        if body.on_ground and frames > settle_after:
            # dochodit setrvacnost, at se stav ustali
            for _ in range(12):
                if abs(body.vx) < 0.2:
                    break
                step(body, world, 0, False)
                if world.on_spikes(body.rect):
                    return None
                _mark(visited, body.rect)
            return body if body.on_ground else None

    return None


def swing_from(body: Body, world: World, anchor, length, hold: int, visited: set) -> Body | None:
    """Zhoupnuti na liane: kyvadlo, pak pusteni a dolet.

    Pocitá se stejnymi vzorci jako src/puzzle.SwingVine, aby kontrola
    neschvalovala skoky, ktere ve hre nevyjdou.
    """
    body = body.copy()

    # uhel, pod kterym hrac lianu chytil
    angle = math.asin(max(-0.99, min(0.99, (body.x + PLAYER_WIDTH / 2 - anchor[0]) / length)))
    carry = body.vx if abs(body.vx) > 1.5 else 2.5
    cap = puzzle.swing_cap(length)
    speed = max(-cap, min(cap, carry * 0.012))

    for frame in range(hold):
        # hrac drzi sipku a nabira svih; stejna funkce, jakou pocita hra
        angle, speed = SwingVine.step_swing(angle, speed, 1, length)

        body.x = int(anchor[0] + math.sin(angle) * length - PLAYER_WIDTH / 2)
        body.y = int(anchor[1] + math.cos(angle) * length)
        _mark(visited, body.rect)
        if world.on_spikes(body.rect):
            return None

    body.vx = speed * length * math.cos(angle)
    body.vy = -speed * length * math.sin(angle) + RELEASE_BOOST
    body.jump_held = True
    body.on_ground = False

    # dolet po pusteni
    for _ in range(MAX_FLIGHT):
        step(body, world, 1 if body.vx > 0 else -1, body.jump_held)
        rect = body.rect
        if world.on_spikes(rect) or rect.top > world.height:
            return None
        _mark(visited, rect)
        if body.on_ground:
            return body
    return None


def _mark(visited: set, rect: pygame.Rect) -> None:
    """Zaznamena, ktere bunky mrizky hrac behem letu zabral."""
    for cx in range(rect.left // CELL, rect.right // CELL + 1):
        for cy in range(rect.top // CELL, rect.bottom // CELL + 1):
            visited.add((cx, cy))


def explore(level, ignore_breakables: bool = False, **world_options) -> tuple[set, list]:
    """Vrati (obsazene bunky mrizky, seznam mist kde hrac stoji na zemi)."""
    world = World(level, ignore_breakables, **world_options)
    start = Body(*level.player_spawn)

    visited: set = set()
    grounded: list[Body] = []
    seen: set[tuple[int, int]] = set()

    # hrac spawnuje ve vzduchu, nejdriv ho nech dopadnout
    settle = run_action(start, world, 0, None, visited)
    if settle is None:
        settle = start
    queue = deque([settle])
    seen.add((settle.x // STATE_SNAP, settle.y // STATE_SNAP))
    grounded.append(settle)

    while queue:
        body = queue.popleft()

        actions: list[tuple] = [(-1, None), (1, None)]
        actions += [(d, h) for d, h in JUMP_ACTIONS]
        # u vzdusneho proudu: dojit do sloupce, nechat se vynest a pak
        # vyrazit do strany (s kridly i bez)
        feet = body.rect
        for draft in world.updrafts:
            if feet.bottom < draft.top or feet.top > draft.bottom:
                continue
            gap = draft.centerx - feet.centerx
            if abs(gap) > TILE_SIZE * 3:
                continue
            toward = 1 if gap > 0 else -1
            approach = int(abs(gap) / PLAYER_SPEED) + 2 if abs(gap) > 6 else 0
            for rise in DRAFT_RISES:
                for later in (-1, 1):
                    actions.append(((approach, toward, rise, later), None))
                    actions.append(((approach, toward, rise, later), 999))

        for direction, hold in actions:
            landed = run_action(body, world, direction, hold, visited)
            if landed is None:
                continue
            key = (landed.x // STATE_SNAP, landed.y // STATE_SNAP)
            if key in seen:
                continue
            seen.add(key)
            grounded.append(landed)
            queue.append(landed)

        # vytah: kdo stoji na plosine doma, sveze se do cile
        for home, target in world.rides:
            feet = body.rect
            if feet.bottom == home.top and feet.right > home.left and feet.left < home.right:
                rider = body.copy()
                rider.y = target.top - PLAYER_HEIGHT
                rider.vx = rider.vy = 0.0
                rider.on_ground = True
                _mark(visited, rider.rect)
                key = (rider.x // STATE_SNAP, rider.y // STATE_SNAP)
                if key not in seen:
                    seen.add(key)
                    grounded.append(rider)
                    queue.append(rider)

        # liany: chytit se da kdekoliv po delce (hra sjede hrace na konec),
        # proto staci, kdyz let protne dolni dve tretiny liany
        for anchor, length in world.vines:
            top = anchor[1] + max(puzzle.MIN_HOLD, length // 3)
            tip = pygame.Rect(anchor[0] - 24, top, 48, anchor[1] + length + 24 - top)
            if not touches(visited, tip):
                continue
            perch = body.copy()
            perch.x = anchor[0] - PLAYER_WIDTH // 2
            perch.y = anchor[1] + length
            for hold in SWING_FRAMES:
                landed = swing_from(perch, world, anchor, length, hold, visited)
                if landed is None:
                    continue
                key = (landed.x // STATE_SNAP, landed.y // STATE_SNAP)
                if key in seen:
                    continue
                seen.add(key)
                grounded.append(landed)
                queue.append(landed)

    return visited, grounded


def touches(visited: set, rect: pygame.Rect) -> bool:
    """Dostane se hrac telem na tohle misto?"""
    for cx in range(rect.left // CELL, rect.right // CELL + 1):
        for cy in range(rect.top // CELL, rect.bottom // CELL + 1):
            if (cx, cy) in visited:
                return True
    return False


def can_attack(grounded: list, target: pygame.Rect) -> bool:
    """Muze hrac odnekud, kde stoji, na tohle doseknout?"""
    for body in grounded:
        rect = body.rect
        for facing in (-1, 1):
            if facing > 0:
                swing = pygame.Rect(rect.right, rect.y + 4, ATTACK_REACH, rect.height - 8)
            else:
                swing = pygame.Rect(
                    rect.left - ATTACK_REACH, rect.y + 4, ATTACK_REACH, rect.height - 8
                )
            if swing.colliderect(target):
                return True
    return False


def _crate_push(world: World, crates: tuple, index: int, direction: int, level) -> tuple | None:
    """Kam se dostane bedna `index`, kdyz ji hrac tlaci danym smerem.

    Tlaci se po dlazdicich, dokud bedna nenarazi, nespadne z hrany, nebo
    nedojede na "zajimave" misto: na tlacitko, nebo pod rimsu, na kterou se
    z ni da vylezt. Mezilehle polohy na rovne podlaze se preskakuji - hrac
    ji tam stejne dotlaci jednim tahem a kontrola by jinak prochazela
    desitky poloh, ktere nic nemeni. None = nejde strcit ani o kousek.
    """
    x, y = crates[index]
    col, row = x // TILE_SIZE, y // TILE_SIZE
    others = set(world.solid)
    others.discard((col, row))
    rows = world.height // TILE_SIZE
    cols = world.width // TILE_SIZE
    plates = [plate.rect.inflate(0, 8) for plate in level.plates]

    def landing(c: int, r: int) -> int | None:
        while r + 1 < rows and (c, r + 1) not in others:
            below = pygame.Rect(c * TILE_SIZE, (r + 1) * TILE_SIZE, TILE_SIZE, TILE_SIZE)
            if any(plank.colliderect(below) and plank.top >= below.top for plank in world.oneways):
                return r
            r += 1
        return r if r + 1 < rows else None

    def interesting(c: int, r: int) -> bool:
        crate = pygame.Rect(c * TILE_SIZE, r * TILE_SIZE, TILE_SIZE, TILE_SIZE)
        if any(zone.colliderect(crate) for zone in plates):
            return True
        for cc in (c - 1, c, c + 1):
            for rr in range(r - 5, r):
                if (cc, rr) in others:
                    return True
        return False

    steps = 0
    while steps < 60:
        next_col = col + direction
        if next_col < 0 or next_col >= cols or (next_col, row) in others:
            break
        next_row = landing(next_col, row)
        if next_row is None:
            return None
        if world.on_spikes(pygame.Rect(next_col * TILE_SIZE, next_row * TILE_SIZE, TILE_SIZE, TILE_SIZE)):
            return "reset"
        fell = next_row != row
        col, row = next_col, next_row
        steps += 1
        if fell or interesting(col, row):
            break
    if steps == 0:
        return None
    return (col * TILE_SIZE, row * TILE_SIZE)


def explore_crates(level, ignore_breakables: bool = False, **world_options) -> tuple[set, list]:
    """explore() pres vsechny polohy beden, do kterych je hrac dokaze dotlacit.

    Bedna se strka po dlazdicich: hrac musi stat na zemi tesne vedle ni.
    Vysledek je sjednoceni vsech konfiguraci - kam se hrac dostane v
    kterekoliv z nich.
    """
    if not level.crates or not world_options.get("use_crates", True):
        return explore(level, ignore_breakables, **world_options)

    start = tuple((c.rect.x, c.rect.y) for c in level.crates)
    seen = {start}
    queue = deque([start])
    all_visited: set = set()
    all_grounded: list[Body] = []
    while queue:
        config = queue.popleft()
        visited, grounded = explore(level, ignore_breakables, crates=config, **world_options)
        all_visited |= visited
        all_grounded += grounded
        world = World(level, ignore_breakables, crates=config, **world_options)
        for index, (cx, cy) in enumerate(config):
            crate = pygame.Rect(cx, cy, TILE_SIZE, TILE_SIZE)
            for body in grounded:
                feet = body.rect
                if feet.bottom <= crate.top + 6 or feet.top >= crate.bottom - 6:
                    continue
                if abs(feet.right - crate.left) <= 4:
                    direction = 1
                elif abs(feet.left - crate.right) <= 4:
                    direction = -1
                else:
                    continue
                moved = _crate_push(world, config, index, direction, level)
                if moved is None:
                    continue
                if moved == "reset":
                    moved = start[index]
                new = tuple(moved if i == index else pos for i, pos in enumerate(config))
                if new not in seen:
                    seen.add(new)
                    queue.append(new)
    return all_visited, all_grounded


def goals_reached(level, **kwargs) -> bool:
    """Da se pri danych podminkach dojit ke klici i ke dverim?"""
    visited, grounded = explore_crates(level, ignore_breakables=True, **kwargs)
    for key in level.keys:
        if not touches(visited, key.rect):
            return False
    if level.door is not None and not touches(visited, level.door.rect):
        return False
    return True


def mechanic_report(level) -> list[str]:
    """Rekne, jestli jsou mustky, liany, spinace a plosiny opravdu potreba.

    Kdyz se level da dohrat i bez nich, je prvek jen na ozdobu - presne to,
    co ve hre pusobi, ze "tlacitka nic nedelaji".
    """
    notes = []

    def note(label: str, count: int, needed: bool, strict: bool = True) -> None:
        # mustky a pruchozi prkna smeji vest jen k truhle (odbocka), to neni
        # chyba - u spinacu, lian a beden by to znamenalo mrtvou mechaniku
        if needed:
            verdict = "nutne"
        else:
            verdict = "JEN NA OZDOBU" if strict else "odbocka (jen k truhle)"
        notes.append(f"{label} ({count}): {verdict}")

    if level.springs:
        note("mustky", len(level.springs),
             not goals_reached(level, open_gates=True, use_springs=False), strict=False)
    if level.vines:
        note("liany", len(level.vines), not goals_reached(level, open_gates=True, use_vines=False))
    hold_groups = set(puzzle.HOLD_GROUPS.values())
    latched_gates = [gate for gate in level.gates if gate.group not in hold_groups]
    if latched_gates:
        # mrize jsou potreba, kdyz bez sepnuti jejich skupin nejde dojit k cili
        # (mrize na pridrzovaci tlacitko patri k bednam, viz nize)
        groups = {gate.group for gate in latched_gates}
        note("tlacitko + mrize", len(latched_gates),
             not goals_reached(level, triggered=ALL_GROUPS - groups))
    if level.lifts:
        note("vytahy", len(level.lifts), not goals_reached(level, open_gates=True, use_lifts=False))
    if level.bridges:
        note("mosty", len(level.bridges), not goals_reached(level, open_gates=True, use_bridges=False))
    if level.levers:
        groups = {lever.group for lever in level.levers} - {p.group for p in level.plates}
        if groups:
            note("paky", len(level.levers), not goals_reached(level, triggered=ALL_GROUPS - groups))
    if level.crumbles:
        note("drolici se dlazdice", len(level.crumbles),
             not goals_reached(level, open_gates=True, use_crumble=False))
    if level.oneways:
        note("pruchozi plosiny", len(level.oneways),
             not goals_reached(level, open_gates=True, use_oneways=False), strict=False)
    if level.crates:
        # bez beden zustanou pridrzovaci tlacitka nesepnuta a bedna neni schod
        hold_groups = {plate.group for plate in level.plates if plate.hold}
        note("bedny", len(level.crates),
             not goals_reached(level, triggered=ALL_GROUPS - hold_groups, use_crates=False))
    if level.updrafts:
        note("vzdusne proudy", len(level.updrafts),
             not goals_reached(level, open_gates=True, use_updrafts=False))
    if level.portals:
        note("portaly", len(level.portals),
             not goals_reached(level, open_gates=True, use_portals=False))

    return notes


def check(level) -> list[str]:
    """Vrati seznam problemu levelu. Prazdny seznam = level je dohratelny."""
    problems: list[str] = []

    # 1) Spinace se sepinaji postupne: nejdriv ty, ke kterym se da dojit
    #    hned; kdyz neco otevrou, mozna se tim odemkne dalsi spinac. Opakuje
    #    se, dokud pribyvaji skupiny. Co zbude nesepnute, je nedosazitelne.
    # Postupuje se jako ve hre: co je po ruce, to hrac sepne nebo rozbije, a
    # tim se mu casto otevre cesta k dalsimu spinaci. Rozbitna zed je taky
    # "odemknuti" - tlacitko muze byt schovane v zazdene komurce.
    triggered: set = set()
    broken: set = set()
    while True:
        visited, grounded = explore_crates(
            level, ignore_breakables=False, triggered=triggered, broken=broken
        )
        reached = set()
        for plate in level.plates:
            # pridrzovaci tlacitko hrac sam nesepne "natrvalo" - to resi bedny
            if plate.hold:
                continue
            if plate.group not in triggered and touches(visited, plate.rect.inflate(0, 12)):
                reached.add(plate.group)
        for lever in level.levers:
            if lever.group not in triggered and touches(visited, lever.rect.inflate(48, 8)):
                reached.add(lever.group)

        opened = {
            (wall.rect.x // TILE_SIZE, wall.rect.y // TILE_SIZE)
            for wall in level.walls
            if (wall.rect.x // TILE_SIZE, wall.rect.y // TILE_SIZE) not in broken
            and can_attack(grounded, wall.rect)
        }
        if not reached and not opened:
            break
        triggered |= reached
        broken |= opened
    for plate in level.plates:
        if plate.hold:
            if not touches(visited, plate.rect.inflate(0, 12)):
                problems.append(f"k pridrzovacimu tlacitku na {plate.rect.topleft} se neda dojit")
            continue
        if plate.group not in triggered:
            problems.append(f"na tlacitko na {plate.rect.topleft} se neda stoupnout")
    for lever in level.levers:
        if lever.group not in triggered:
            problems.append(f"k pace na {lever.rect.topleft} se neda dojit")

    # 2) na kazdou zed musi jit doseknout. `broken` uz drzi ty, na ktere hrac
    #    dosahl v prvnim kroku; zbytek se overi s otevrenymi mrizemi - zed za
    #    zavrenou mrizi je pochopitelne nedosazitelna, dokud se mriz neotevre.
    _, grounded = explore_crates(level, ignore_breakables=False, open_gates=True)
    for wall in level.walls:
        cell = (wall.rect.x // TILE_SIZE, wall.rect.y // TILE_SIZE)
        if cell not in broken and not can_attack(grounded, wall.rect):
            problems.append(f"na rozbitnou zed na {wall.rect.topleft} se neda doseknout")

    # 3) zdi zbourane, mrize otevrene: klic, truhly a dvere
    visited, grounded = explore_crates(level, ignore_breakables=True, open_gates=True)

    for key in level.keys:
        if not touches(visited, key.rect):
            problems.append(f"klic na {key.rect.topleft} je nedosazitelny")

    for chest in level.chests:
        if not can_attack(grounded, chest.rect):
            problems.append(f"truhla na {chest.rect.topleft} je nedosazitelna")

    # Klec se otevira utokem jako truhla. Schovana byt ma, nedosazitelna ne -
    # tvorecek za nedoseknutelnou mrizi by se uz nikdy nedostal venku.
    for cage in level.cages:
        if not can_attack(grounded, cage.rect):
            problems.append(f"na klec na {cage.tile} se neda doseknout")

    # Lore tabulka se cte zblizka, takze u ni hrac musi umet stat.
    for slab in level.slabs:
        if not touches(visited, slab.rect):
            problems.append(f"k lore tabulce na {slab.tile} se neda dojit")

    if level.door is not None and not touches(visited, level.door.rect):
        problems.append(f"dvere na {level.door.rect.topleft} jsou nedosazitelne")

    # Stopa minci ma vest - mince, na kterou nikdo nedosahne, by hrace
    # navadela na skok, ktery neexistuje.
    for coin in level.trail:
        if not touches(visited, coin.rect):
            problems.append(
                f"mince na ({coin.rect.x // TILE_SIZE},{coin.rect.y // TILE_SIZE}) je mimo dosah"
            )
    for star in level.stars:
        if not touches(visited, star.rect):
            problems.append(f"ukladaci hvezda na {star.tile} je nedosazitelna")

    return problems


def cross_check(level, seed: int = 7, runs: int = 12) -> list[str]:
    """Overi, ze rychla fyzika tady dava stejne vysledky jako src.player.

    Bez toho by kontrola mohla schvalovat levely podle jinych pravidel,
    nez jakymi se hraje.
    """
    import random

    from src.market import Inventory
    from src.player import Player

    world = World(level)
    rng = random.Random(seed)
    problems = []

    for run in range(runs):
        plan = [
            (rng.choice((-1, 0, 1)), rng.random() < 0.25, rng.random() < 0.5)
            for _ in range(60)
        ]

        body = Body(*level.player_spawn)
        real = Player(*level.player_spawn, inventory=Inventory())

        for direction, press, hold in plan:
            if press:
                body.press_jump()
                real.press_jump()
            if not hold and body.jump_held:
                body.release_jump()
                real.release_jump()

            step(body, world, direction, body.jump_held)

            # stejny vodorovny vstup jako u rychle verze
            keys = {pygame.K_LEFT: direction < 0, pygame.K_RIGHT: direction > 0}
            real.handle_input(_Keys(keys))
            real.update(level)
            # mustky a portaly resi az level.update, takze se musi pridat i sem
            for spring in level.springs:
                spring.update(real)
            for portal in level.portals:
                if portal.carry(real):
                    break

            if (real.rect.x, real.rect.y) != (body.x, body.y):
                problems.append(
                    f"beh {run}: rychla fyzika {(body.x, body.y)} != "
                    f"src.player {(real.rect.x, real.rect.y)}"
                )
                break

    return problems


class _Keys:
    """Napodobuje pygame.key.get_pressed() pro cross_check."""

    def __init__(self, pressed: dict):
        self.pressed = pressed

    def __getitem__(self, key):
        return self.pressed.get(key, False)


def dump(level) -> str:
    """Mapa s vyznacenymi misty, kam se hrac dostane - na ladeni levelu.

    `o` = hrac se tudy dostane, `:` = volne misto, kam se nedostane.
    """
    visited, _ = explore_crates(level, ignore_breakables=True, open_gates=True)
    lines = []
    for row_index, row in enumerate(level.rows):
        line = []
        for col_index, char in enumerate(row):
            if char in "#X":
                line.append(char)
                continue
            rect = pygame.Rect(
                col_index * TILE_SIZE + 4, row_index * TILE_SIZE + 4, TILE_SIZE - 8, TILE_SIZE - 8
            )
            if char != ".":
                line.append(char)
            else:
                line.append("o" if touches(visited, rect) else ":")
        lines.append(f"{row_index:>3} " + "".join(line))

    ruler = "    " + "".join(str(c % 10) for c in range(len(level.rows[0])))
    return "\n".join([ruler, *lines, ruler])


def main() -> int:
    pygame.init()
    pygame.display.set_mode((320, 240))

    from src import level as level_module

    # `python tools/reachability.py 3` vypise mapu levelu 3 s dosahem
    if len(sys.argv) > 1 and sys.argv[1].isdigit():
        index = int(sys.argv[1])
        level = level_module.Level(level_module.level_path(index), index)
        print(dump(level))
        print()
        for line in check(level) or ["level je dohratelny"]:
            print(" -", line)
        pygame.quit()
        return 0

    failures = 0
    index = 1
    while True:
        path = level_module.level_path(index)
        if not os.path.isfile(path):
            if index > 10:
                break
            index += 1
            continue

        level = level_module.Level(path, index)

        drift = cross_check(level)
        if drift:
            print(f"POZOR level {index}: fyzika kontroly se lisi od hry")
            for line in drift[:3]:
                print("   ", line)
            failures += 1

        problems = check(level)
        if problems:
            print(f"NEDOHRATELNY  level {index}  '{level.name}'")
            for line in problems:
                print("   -", line)
            failures += 1
        else:
            print(f"OK  level {index:>2}  '{level.name}'  dohratelny")
        for note in mechanic_report(level):
            flag = "   !" if "OZDOBU" in note else "    "
            print(f"{flag} {note}")
            if "OZDOBU" in note:
                failures += 1

        index += 1

    pygame.quit()
    print()
    print("Vse dohratelne." if failures == 0 else f"Problemovych levelu: {failures}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())

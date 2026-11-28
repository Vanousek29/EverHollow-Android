"""Hrac - svrzeny archandel. Pohyb, kolize, zivoty, vybaveni, animace."""

import math

import pygame

from src import art, assets, hero, keybinds, sfx, stats, outfits
from src.puzzle import CRATE_PUSH_SPEED
from src.settings import (
    COYOTE_TIME,
    DASH_COOLDOWN,
    DASH_FRAMES,
    DASH_SPEED,
    GLIDE_FALL_SPEED,
    GRAVITY,
    INVULN_FRAMES,
    JUMP_BUFFER,
    JUMP_CUT_MULTIPLIER,
    JUMP_SPEED,
    MAX_FALL_SPEED,
    PLAYER_ACCEL,
    PLAYER_FRICTION,
    PLAYER_MAX_HP,
    PLAYER_SPEED,
    POGO_BOUNCE,
    TILE_SIZE,
    color,
)

# Kolizni obdelnik je uzsi a nizsi nez sprite - vlasy a obleceni maji trcet ven,
# aniz by se o ne postava zasekavala o zdi.
PLAYER_WIDTH = 24
PLAYER_HEIGHT = 48

# Snimky postavy pripravuje src/hero.py (rozrezani, meritko, kotva). Tady se
# jen vybira, ktery snimek patri k tomu, co postava zrovna dela. Cisla jsou
# poradi snimku v sheetu zleva od nuly.
IDLE_TICKS_PER_FRAME = 8        # stani: 10 snimku dokola za 1,3 s
WALK_STRIDE = 20                # kolik pixelu ujde za jeden snimek chuze
# Skok se nehraje podle casu, ale podle svisle rychlosti - odraz, stoupani,
# vrchol a pad pak sedi s tim, kam postava opravdu leti.
JUMP_TAKEOFF = 1                # odraz, prvni TAKEOFF_TICKS po vyskoku
TAKEOFF_TICKS = 3
JUMP_RISE_FAST = 2
JUMP_RISE = 3
JUMP_PEAK = 4                   # i na liane - skrcena, drzi se rukama
JUMP_FALL = 5
JUMP_FALL_FAST = 6
JUMP_LANDING = 7
# Plachteni: jednou naklon, pak vlasy vlaji tam a zpet.
GLIDE_ENTRY = 1
GLIDE_ENTRY_TICKS = 5
GLIDE_LOOP = (2, 3, 4, 3)
GLIDE_TICKS_PER_FRAME = 7
# Dopad: z vysky nebo z plachteni cely dopad do drepu a zpet nahoru,
# z bezneho skoku jen kratke podrepnuti. Kdo pri dopadu bezi, dostane vzdy
# to kratke - jinak by klouzal po zemi v drepu.
LAND_LONG = ("land", (2, 3, 4, 5, 6, 7), 3)    # (animace, snimky, tiku na snimek)
LAND_SHORT = ("jump", (JUMP_LANDING,), 5)
LONG_FALL_TICKS = 40            # tak dlouhy let uz je "z vysky" (bezny skok ~36)
SHORT_FALL_TICKS = 6            # kratsi poskok se dopadem neoznacuje
LAND_INTERRUPT = 4              # po tolika tikach dopadu uz chuze dopad prerusi
DOUBLE_JUMP_WINDOW = 18         # snimku na druhy stisk pro aktivaci glide
# Jak pomalu se ve vzduchu ztraci rozlet z liany nebo z mustku. Bez tohohle
# by chodecke ovladani srazilo rychlost zpatky na PLAYER_SPEED uz v prvnim
# snimku a hrac by se po pusteni liany zastavil jako o zed.
AIR_DRAG = 0.988

FOOT_SINK = 2          # paty v trave, ne na spickach stebel
SHADOW_WIDTH = 34      # stin pod nohama, kdyz stoji na zemi

ATTACK_DURATION = 12   # snimku, kdy je utok aktivni
ATTACK_COOLDOWN = 22
POGO_REACH = 26        # jak hluboko pod chodidla dosahne sek dolu
POGO_WIDEN = 4         # a o kolik je sirsi nez postava, at se bodce trefi

DASH_TRAIL_EVERY = 2   # kazdy druhy snimek dashe za sebou necha obrys
DASH_TRAIL_LIFE = 14   # jak dlouho obrys mizi
DASH_TRAIL_ALPHA = 150

# stavy animace
IDLE = "idle"
WALK = "walk"
JUMP = "jump"
FALL = "fall"
GLIDE = "glide"
SWING = "swing"
LAND = "land"


def _pick(frames: list, index: int):
    """Snimek animace dokola podle poradi, nebo None, kdyz snimky chybi."""
    return frames[index % len(frames)] if frames else None


class Player:
    def __init__(self, x: float, y: float, inventory=None):
        self.rect = pygame.Rect(int(x), int(y), PLAYER_WIDTH, PLAYER_HEIGHT)
        self.vx = 0.0
        self.vy = 0.0
        self.facing = 1          # 1 = doprava, -1 = doleva
        self.on_ground = False
        self.coyote = 0
        self.jump_buffer = 0
        self.jump_held = False
        self.jump_started = False
        self.glide_requested = False
        self.double_jump_window = 0
        self.gliding = False

        self.max_hp = PLAYER_MAX_HP
        self.hp = inventory.hp if inventory is not None else PLAYER_MAX_HP
        self.invuln = 0
        self.dead = False

        # vybaveni z marketu drzi Inventory (viz src/market.py)
        self.inventory = inventory
        self.attack_timer = 0
        self.attack_cooldown = 0
        self.attack_down = False     # sek pod sebe (pogo), ne pred sebe

        # dash - az po odemceni (odmena za bosse prvniho aktu)
        self.dash_timer = 0
        self.dash_cooldown = 0
        self.dash_dir = 1
        self.dash_air_used = False   # ve vzduchu jen jeden dash na skok
        self.trail: list[list] = []  # obrysy za postavou pri dashi

        self.spawn = (float(x), float(y))

        # zaveseni na liane
        self.vine = None
        self.vine_cooldown = 0
        self.swing_input = 0
        # po pruchodu portalem chvili zadny dalsi nebere
        self.portal_cooldown = 0
        # tlaci prave bednu (zpomaluje a meni animaci)
        self.pushing = False

        # animace
        self.state = IDLE
        self.state_ticks = 0         # jak dlouho uz stav trva
        self.walk_phase = 0.0        # pro zalozni kreslenou postavu (_draw_angel)
        self.idle_phase = 0.0
        self.walk_distance = 0.0     # kolik toho ushla - podle toho se stridaji kroky
        self.air_ticks = 0           # jak dlouho je ve vzduchu
        self.glided = False          # v tomhle letu plachtila
        self.landing = None          # probihajici dopad (viz LAND_LONG)
        self.land_ticks = 0

    # --- Vlastnosti odvozene z vybaveni ---
    @property
    def armor(self) -> int:
        return self.inventory.armor_level if self.inventory else 0

    @property
    def weapon(self) -> int:
        return self.inventory.weapon_level if self.inventory else 0

    @property
    def attack_damage(self) -> int:
        return 1 + self.weapon

    @property
    def attacking(self) -> bool:
        return self.attack_timer > 0

    def attack_rect(self) -> pygame.Rect | None:
        """Zasah utoku pred hracem, jen kdyz utok bezi."""
        if not self.attacking:
            return None
        if self.attack_down:
            # sek pod sebe sahne dolu, ne dopredu - sirsi nez telo, at se
            # trefi i bodce, nad kterymi hrac stoji jen jednou nohou
            return pygame.Rect(
                self.rect.x - POGO_WIDEN, self.rect.bottom,
                self.rect.width + 2 * POGO_WIDEN, POGO_REACH + 2 * self.weapon,
            )
        reach = 22 + 4 * self.weapon
        if self.facing > 0:
            return pygame.Rect(self.rect.right, self.rect.y + 4, reach, self.rect.height - 8)
        return pygame.Rect(self.rect.left - reach, self.rect.y + 4, reach, self.rect.height - 8)

    # --- Vstup ---
    def handle_input(self, keys) -> None:
        # klavesy se ctou pres akce, aby si je hrac mohl prebindovat
        # (viz src/keybinds.py a obrazovka Ovladani)
        if self.dash_timer > 0:
            # behem dashe vstup nic nemeni - ani smer, do ktereho se leti
            return

        direction = keybinds.axis(keys, "left", "right")

        if self.vine is not None:
            # na liane sipky nehybou telem, ale pridavaji svih
            self.swing_input = direction
            return

        if direction:
            self.facing = direction

        if abs(self.vx) > PLAYER_SPEED:
            # Rozlet z liany nebo z mustku. Drzi se dal, jen pomalu slabne;
            # opacnou sipkou se da brzdit, na zemi ho utlumi treni.
            self.vx *= PLAYER_FRICTION if self.on_ground else AIR_DRAG
            if direction and (direction > 0) != (self.vx > 0):
                self.vx += PLAYER_ACCEL * direction
            return

        if direction:
            self.vx += PLAYER_ACCEL * direction
            self.vx = max(-PLAYER_SPEED, min(PLAYER_SPEED, self.vx))
        else:
            self.vx *= PLAYER_FRICTION
            if abs(self.vx) < 0.1:
                self.vx = 0.0

    def press_jump(self) -> None:
        if self.vine is not None:
            self.let_go()
            return
        if (
            not self.on_ground
            and self.jump_started
            and self.double_jump_window > 0
            and not self.glide_requested
        ):
            self.glide_requested = True
            self.jump_held = True
            return
        self.jump_buffer = JUMP_BUFFER
        self.jump_held = True

    def let_go(self) -> None:
        """Pusti lianu a odnese si z ni rychlost."""
        if self.vine is None:
            return
        self.vx, self.vy = self.vine.release()
        self.vine = None
        self.vine_cooldown = 22
        self.jump_held = True
        self.swing_input = 0

    def release_jump(self) -> None:
        self.jump_held = False
        # kratsi skok pri brzkem pusteni
        if self.vy < 0:
            self.vy *= JUMP_CUT_MULTIPLIER

    def press_attack(self, down: bool = False) -> None:
        """Sek. S `down` ve vzduchu sekne pod sebe (pogo jako v Hollow Knight)."""
        if self.attack_cooldown:
            return
        self.attack_down = down and not self.on_ground and self.vine is None
        self.attack_timer = ATTACK_DURATION
        self.attack_cooldown = ATTACK_COOLDOWN
        assets.play("attack", 0.3)
        if self.attack_down:
            sfx.play("slash")

    def press_dash(self) -> None:
        """Dash - kratky rychly let vodorovne. Bez odemceni nedela nic.

        Na zemi ho drzi jen cooldown, ve vzduchu navic jen jeden na skok,
        at se nad propasti neda letet dal a dal.
        """
        if not self.has_ability(stats.DASH):
            return
        if self.dash_timer or self.dash_cooldown or self.vine is not None:
            return
        if not self.on_ground:
            if self.dash_air_used:
                return
            self.dash_air_used = True
        self.dash_timer = DASH_FRAMES
        self.dash_cooldown = DASH_FRAMES + DASH_COOLDOWN
        self.dash_dir = self.facing
        sfx.play("dust")

    def has_ability(self, name: str) -> bool:
        """Umi uz hrac tuhle schopnost? Drzi je Inventory, takze se ukladaji."""
        return self.inventory is not None and self.inventory.has_ability(name)

    def pogo_bounce(self) -> None:
        """Sek dolu neco trefil - hrac se odrazi nahoru, jako by skocil.

        Zavola to level, kdyz sek pod sebe zasahne bodce, truhlu nebo
        prasklou zed (viz src/level.py). Odraz zacina novy skok: jde z nej
        plachtit a vybiji se tim i dash ve vzduchu.
        """
        self.vy = POGO_BOUNCE
        self.on_ground = False
        self.attack_down = False     # jeden sek odrazi jen jednou
        self.attack_timer = 0
        self.jump_started = True
        self.glide_requested = False
        self.double_jump_window = DOUBLE_JUMP_WINDOW
        self.dash_air_used = False
        # odraz je novy let - dopad se pak nehraje jako pad z vysky
        self.air_ticks = 0
        self.glided = False
        self.landing = None
        sfx.play("enemy_hit")

    # --- Update ---
    def update(self, level) -> None:
        if self.dead:
            return

        if self.invuln > 0:
            self.invuln -= 1
        if self.attack_timer > 0:
            self.attack_timer -= 1
        if self.attack_cooldown > 0:
            self.attack_cooldown -= 1
        if self.vine_cooldown > 0:
            self.vine_cooldown -= 1
        if self.portal_cooldown > 0:
            self.portal_cooldown -= 1
        if self.double_jump_window > 0:
            self.double_jump_window -= 1
        if self.dash_cooldown > 0:
            self.dash_cooldown -= 1
        self._fade_trail()

        if self.vine is not None:
            # o polohu se stara liana, gravitace se neuplatnuje
            self.dash_timer = 0        # na liane dash skonci, jinak by sebral vstup
            self.state = SWING
            self.on_ground = False
            self.idle_phase += 0.07
            # let se pocita az od pusteni liany
            self.air_ticks = 0
            self.glided = False
            self.landing = None
            return

        if self.dash_timer > 0:
            if self.vy < 0:
                # mustek nebo vzdusny proud hrace vystrelil - dash ustoupi,
                # at se let nezahodi tim, ze dash drzi vy na nule
                self.dash_timer = 0
            else:
                # dash si bere cely snimek - gravitace ani skok do nej nemluvi
                self._dash(level)
                return

        # skok (s coyote time a bufferem)
        if self.jump_buffer > 0 and (self.on_ground or self.coyote > 0):
            self.vy = JUMP_SPEED
            self.on_ground = False
            self.coyote = 0
            self.jump_buffer = 0
            self.jump_started = True
            self.glide_requested = False
            self.double_jump_window = DOUBLE_JUMP_WINDOW
            assets.play("jump", 0.3)
        if self.jump_buffer > 0:
            self.jump_buffer -= 1

        # gravitace / vznaseni
        self.vy += GRAVITY
        self.gliding = self.glide_requested and not self.on_ground and self.vy > 0
        if self.gliding and not self.glided:
            sfx.play("glide")          # jednou na zacatku plachteni, ne kazdy snimek
        limit = GLIDE_FALL_SPEED if self.gliding else MAX_FALL_SPEED
        self.vy = min(self.vy, limit)

        # vzdusny proud zvedne hrace nahoru - i kdyz stoji u gejziru na zemi
        for draft in getattr(level, "updrafts", ()):
            if draft.lift(self):
                self.on_ground = False
                break

        self._move(level)
        self._animate()

        if self.on_ground:
            self.coyote = COYOTE_TIME
            self.jump_started = False
            self.glide_requested = False
            self.double_jump_window = 0
        elif self.coyote > 0:
            self.coyote -= 1

        # pad mimo mapu
        if self.rect.top > level.pixel_height + TILE_SIZE * 3:
            self.take_damage(1, respawn=True)

    def _dash(self, level) -> None:
        """Snimek dashe: vodorovny let bez gravitace a obrys za postavou.

        Kolize se resi stejne jako jinde (`_move`). Kdyz hrac narazi do zdi,
        `_move` mu vynuluje vx - tim dash skonci, at nezustane viset u zdi.
        """
        self.dash_timer -= 1
        self.vx = DASH_SPEED * self.dash_dir
        self.vy = 0.0
        self.gliding = False
        if self.dash_timer % DASH_TRAIL_EVERY == 0:
            self._leave_trail()

        self._move(level)
        self._animate()

        if self.on_ground:
            self.coyote = COYOTE_TIME
            self.jump_started = False
            self.glide_requested = False
            self.double_jump_window = 0
            self.dash_air_used = False
        if self.vx == 0.0:
            self.dash_timer = 0

    def _leave_trail(self) -> None:
        """Ulozi, jak postava prave vypada - obrys pak chvili dozniva."""
        self.trail.append([self.rect.copy(), self._sprite(), DASH_TRAIL_LIFE])

    def _fade_trail(self) -> None:
        for ghost in self.trail:
            ghost[2] -= 1
        self.trail = [ghost for ghost in self.trail if ghost[2] > 0]

    def _move(self, level) -> None:
        """Kolize se resi po osach zvlast - klasicky a spolehlivy postup."""
        solids = level.solid_rects

        self.rect.x += round(self.vx)
        self._push_crates(level)
        for tile in solids:
            if self.rect.colliderect(tile):
                if self.vx > 0:
                    self.rect.right = tile.left
                elif self.vx < 0:
                    self.rect.left = tile.right
                self.vx = 0.0

        self.on_ground = False
        previous_bottom = self.rect.bottom
        self.rect.y += round(self.vy)
        for tile in solids:
            if self.rect.colliderect(tile):
                if self.vy > 0:
                    self.rect.bottom = tile.top
                    self.on_ground = True
                elif self.vy < 0:
                    self.rect.top = tile.bottom
                self.vy = 0.0

        # pruchozi plosiny drzi jen shora: zespodu se skrz ne vyskoci
        if self.vy >= 0:
            for oneway in level.oneways:
                if previous_bottom <= oneway.rect.top + 1 and self.rect.colliderect(oneway.rect):
                    self.rect.bottom = oneway.rect.top
                    self.on_ground = True
                    self.vy = 0.0

        # pohyblive plosiny nesou hrace s sebou
        for platform in level.platforms:
            if self.rect.colliderect(platform.rect) and self.vy >= 0:
                if self.rect.bottom - platform.rect.top <= abs(platform.dy) + 12:
                    self.rect.bottom = platform.rect.top
                    self.rect.x += round(platform.dx)
                    self.on_ground = True
                    self.vy = 0.0

        # drz hrace v hranicich mapy
        self.rect.left = max(self.rect.left, 0)
        self.rect.right = min(self.rect.right, level.pixel_width)

    def _push_crates(self, level) -> None:
        """Bedna, do ktere hrac zboku vrazi, se posune pred nim.

        Bedna je zaroven pevny blok (aby se na ni dalo stoupnout), takze se
        tlaci jeste pred kolizi s pevnou hmotou: bedna popojede, hrac se
        zarovna k jeji hrane a bezna kolize uz nema co resit. Rychlost se
        pri tom nenuluje - jinak by se hrac kazdy snimek rozjizdel znovu a
        bedna by lezla krokem.
        """
        self.pushing = False
        for crate in getattr(level, "crates", ()):
            if not self.rect.colliderect(crate.rect):
                continue
            # jen zboku - ne kdyz na ni stoji nebo do ni narazi hlavou
            if self.rect.bottom <= crate.rect.top + 6 or self.rect.top >= crate.rect.bottom - 6:
                continue
            if self.vx > 0:
                overlap = self.rect.right - crate.rect.left
                crate.push(min(overlap, CRATE_PUSH_SPEED), level.solid_rects)
                self.rect.right = crate.rect.left
            elif self.vx < 0:
                overlap = crate.rect.right - self.rect.left
                crate.push(-min(overlap, CRATE_PUSH_SPEED), level.solid_rects)
                self.rect.left = crate.rect.right
            else:
                continue
            self.pushing = True
            self.vx = max(-CRATE_PUSH_SPEED, min(CRATE_PUSH_SPEED, self.vx))

    # --- Animace ---
    def _animate(self) -> None:
        """Urci stav animace podle toho, co se ve fyzice opravdu stalo."""
        self.idle_phase += 0.07

        if not self.on_ground:
            self.air_ticks += 1
            self.glided = self.glided or self.gliding
            self.landing = None
            # ve vzduchu se nohy prestanou hybat a zustanou pokrcene
            self.walk_phase *= 0.85
            self._set_state(GLIDE if self.gliding else (JUMP if self.vy < 0 else FALL))
            return

        moving = abs(self.vx) > 0.4
        if self.air_ticks:
            # prave dopadla - sek pod sebe uz nema kam sahat
            self.attack_down = False
            self.landing = self._landing(moving)
            if self.landing is not None:
                sfx.play("land")       # jen po opravdovem padu, ne po drobnem seskoku
            self.land_ticks = 0
            self.air_ticks = 0
            self.glided = False
        elif self.landing is not None:
            self.land_ticks += 1
            _name, frames, ticks = self.landing
            if self.land_ticks >= len(frames) * ticks or (moving and self.land_ticks >= LAND_INTERRUPT):
                self.landing = None

        if moving:
            # kroky se stridaji podle usle drahy, ne podle casu - nohy neklouzou
            self.walk_distance += abs(self.vx)
            self.walk_phase += 0.16 + abs(self.vx) * 0.04
        else:
            self.walk_phase *= 0.7
        self._set_state(LAND if self.landing else (WALK if moving else IDLE))

    def _landing(self, moving: bool):
        """Jaky dopad prehrat - podle toho, odkud a jak dlouho padala."""
        if self.air_ticks < SHORT_FALL_TICKS:
            return None
        if (self.glided or self.air_ticks >= LONG_FALL_TICKS) and not moving:
            return LAND_LONG
        return LAND_SHORT

    def _set_state(self, state: str) -> None:
        if state == self.state:
            self.state_ticks += 1
        else:
            self.state = state
            self.state_ticks = 0

    # --- Zdravi ---
    def take_damage(self, amount: int, respawn: bool = False) -> None:
        if self.invuln > 0 and not respawn:
            return
        if self.dead:
            return
        if self.inventory is not None:
            # Platform hazards cost four shared HP before armor, as shown on the HUD.
            self.inventory.hurt(4 * amount if respawn else amount)
            self.hp = self.inventory.hp
        else:
            self.hp -= max(1, amount - self.armor)
        self.invuln = INVULN_FRAMES
        assets.play("hurt", 0.4)
        if self.hp <= 0:
            self.hp = 0
            self.dead = True
        elif respawn:
            self.respawn()

    def respawn(self) -> None:
        if self.vine is not None:
            # liana se vrati do klidu, at nezustane rozhoupana po mrtvem hraci
            self.vine.reset()
            self.vine = None
        if self.inventory is not None:
            self.hp = self.inventory.hp
            self.dead = self.hp <= 0
        self.swing_input = 0
        self.vine_cooldown = 22
        self.state = IDLE
        self.state_ticks = 0
        self.rect.topleft = (int(self.spawn[0]), int(self.spawn[1]))
        self.vx = 0.0
        self.vy = 0.0
        self.on_ground = False
        self.coyote = 0
        self.jump_buffer = 0
        self.jump_held = False
        self.jump_started = False
        self.glide_requested = False
        self.double_jump_window = 0
        self.gliding = False
        self.attack_timer = 0
        self.attack_down = False
        self.dash_timer = 0
        self.dash_air_used = False
        self.trail.clear()
        # pad do propasti se nepocita - na spawnu se nema krcit jako po skoku z vysky
        self.air_ticks = 0
        self.glided = False
        self.landing = None

    def heal_full(self) -> None:
        self.hp = self.inventory.hp if self.inventory is not None else self.max_hp
        self.dead = self.hp <= 0

    # --- Vykresleni ---
    def draw(self, surface: pygame.Surface, camera) -> None:
        # stopa po dashi se kresli i pres blikani - jinak by zmizela v puli
        self._draw_trail(surface, camera)

        # blikani pri neporazitelnosti
        if self.invuln > 0 and (self.invuln // 4) % 2 == 0:
            return

        rect = camera.apply(self.rect)
        sprite = self._sprite()
        if sprite is None:
            self._draw_angel(surface, rect)
        else:
            image, (anchor_x, anchor_y) = sprite
            if self.on_ground:
                art.draw_shadow(surface, rect.centerx, rect.bottom, SHADOW_WIDTH)
            # kotva snimku (stred tela, spodek podrazek) jde hraci pod nohy
            surface.blit(image, (rect.centerx - anchor_x, rect.bottom + FOOT_SINK - anchor_y))

        swing = self.attack_rect()
        if swing is not None:
            self._draw_swing(surface, camera.apply(swing))

    def portrait(self) -> pygame.Surface | None:
        """Rose do dialogoveho okna: prvni snimek stani, otoceny k textu."""
        frames = outfits.frames("idle", hero.RIGHT, self._outfit())
        return frames[0][0] if frames else None

    def _outfit(self):
        return self.inventory.outfit_equipped if self.inventory else "default"

    def _sprite(self):
        """(obrazek, kotva) podle stavu. None = snimky chybi, kresli se zaloha."""
        if self.state == WALK:
            name = "walk_right" if self.facing > 0 else "walk_left"
            return _pick(outfits.frames(name, self.facing, self._outfit()), int(self.walk_distance / WALK_STRIDE))
        if self.state == LAND and self.landing:
            name, frames, ticks = self.landing
            step = min(self.land_ticks // ticks, len(frames) - 1)
            return _pick(outfits.frames(name, self.facing, self._outfit()), frames[step])
        if self.state == GLIDE:
            if self.state_ticks < GLIDE_ENTRY_TICKS:
                index = GLIDE_ENTRY
            else:
                step = (self.state_ticks - GLIDE_ENTRY_TICKS) // GLIDE_TICKS_PER_FRAME
                index = GLIDE_LOOP[step % len(GLIDE_LOOP)]
            return _pick(outfits.frames("glide", self.facing, self._outfit()), index)
        if self.state in (JUMP, FALL):
            return _pick(outfits.frames("jump", self.facing, self._outfit()), self._air_frame())
        if self.state == SWING:
            return _pick(outfits.frames("jump", self.facing, self._outfit()), JUMP_PEAK)
        return _pick(outfits.frames("idle", self.facing, self._outfit()), self.state_ticks // IDLE_TICKS_PER_FRAME)

    def _air_frame(self) -> int:
        """Snimek skoku podle svisle rychlosti."""
        if self.jump_started and self.vy < 0 and self.air_ticks <= TAKEOFF_TICKS:
            return JUMP_TAKEOFF
        if self.vy < -7:
            return JUMP_RISE_FAST
        if self.vy < -2.5:
            return JUMP_RISE
        if self.vy < 2.5:
            return JUMP_PEAK
        if self.vy < 8:
            return JUMP_FALL
        return JUMP_FALL_FAST

    def _draw_angel(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        """Svrzeny archandel slozeny z pixelovych dilu.

        Postava se kresli odspodu: nohy, roucho, ruce, hlava, svatozar.
        Kridla jdou za telo, takze se vykresli uplne prvni.
        """
        breathe = int(math.sin(self.idle_phase) * 1.5) if self.state == IDLE else 0
        cx = rect.centerx
        bottom = rect.bottom

        self._draw_wings(surface, cx, rect.y + 10 + breathe)
        self._draw_legs(surface, cx, bottom)

        # roucho - nahore uzke, dole se rozsiruje
        torso_top = rect.y + 11 + breathe
        torso_bottom = bottom - 7
        robe = [
            (cx - 4, torso_top),
            (cx + 4, torso_top),
            (cx + 8, torso_bottom),
            (cx - 8, torso_bottom),
        ]
        pygame.draw.polygon(surface, color("angel_robe_dark"), robe)
        pygame.draw.polygon(
            surface,
            color("angel_robe"),
            [(cx - 3, torso_top), (cx + 3, torso_top), (cx + 6, torso_bottom - 1), (cx - 6, torso_bottom - 1)],
        )
        # zlaty lem u zeme
        pygame.draw.rect(surface, color("angel_trim"), (cx - 8, torso_bottom - 3, 16, 3))

        self._draw_arms(surface, cx, torso_top)

        # hlava
        head_y = rect.y + 3 + breathe
        pygame.draw.rect(surface, color("angel_skin_dark"), (cx - 5, head_y, 10, 9))
        pygame.draw.rect(surface, color("angel_skin"), (cx - 4, head_y, 9, 8))
        pygame.draw.rect(surface, color("angel_hair"), (cx - 5, head_y, 10, 3))
        eye_x = cx + (2 if self.facing > 0 else -4)
        pygame.draw.rect(surface, color("angel_hair"), (eye_x, head_y + 4, 2, 2))

        # svatozar - uz jen prasklina z ni zbyla, takze neni cela
        halo_y = head_y - 4
        pygame.draw.rect(surface, color("angel_halo"), (cx - 6, halo_y, 5, 2))
        pygame.draw.rect(surface, color("angel_halo"), (cx + 2, halo_y, 5, 2))

    def _draw_legs(self, surface: pygame.Surface, cx: int, bottom: int) -> None:
        """Dve nohy - pri chuzi se strida predni a zadni, ve vzduchu se pokrci."""
        swing = math.sin(self.walk_phase)
        lift = abs(math.cos(self.walk_phase))

        if self.state in (JUMP, FALL, GLIDE, SWING):
            # ve vzduchu: predni noha vpred, zadni pokrcena vzad
            offsets = ((self.facing * 3, 2), (-self.facing * 3, 4))
        elif self.state == WALK:
            offsets = (
                (int(swing * 5), int(lift * 3) if swing > 0 else 0),
                (int(-swing * 5), int(lift * 3) if swing < 0 else 0),
            )
        else:
            offsets = ((-2, 0), (2, 0))

        for i, (dx, raise_by) in enumerate(offsets):
            leg_tint = color("angel_skin") if i == 0 else color("angel_skin_dark")
            top = bottom - 8
            x = cx - 4 + dx + (i * 4)
            pygame.draw.rect(surface, leg_tint, (x, top, 3, 8 - raise_by))
            # chodidlo
            foot_y = bottom - raise_by - 2
            pygame.draw.rect(
                surface, color("angel_hair"), (x - 1 + (1 if self.facing > 0 else -1), foot_y, 5, 2)
            )

    def _draw_arms(self, surface: pygame.Surface, cx: int, torso_top: int) -> None:
        """Ruce kyvou proti nohám, pri utoku jde predni ruka dopredu."""
        if self.attacking:
            front = (self.facing * 9, 2)
            back = (-self.facing * 6, 5)
        elif self.state == WALK:
            swing = math.sin(self.walk_phase)
            front = (6 + int(-swing * 3), 4)
            back = (-7 + int(swing * 3), 4)
        else:
            front = (6, 5)
            back = (-7, 5)

        for dx, dy in (back, front):
            pygame.draw.rect(
                surface, color("angel_skin_dark"), (cx - 1 + dx, torso_top + dy, 3, 7)
            )

    def _draw_wings(self, surface: pygame.Surface, cx: int, top: int) -> None:
        """Potrhana kridla. Pri vznaseni se roztahnou a mavaji."""
        if self.state == GLIDE:
            spread = 11 + int(math.sin(self.idle_phase * 3) * 3)
            height = 14
        elif self.state in (JUMP, FALL):
            spread = 8
            height = 12
        else:
            spread = 8
            height = 11

        for side in (-1, 1):
            base_x = cx + side * 3
            tip_x = cx + side * spread
            wing = [
                (base_x, top),
                (tip_x, top + 2),
                (tip_x - side * 2, top + height // 2),
                (tip_x, top + height - 3),
                (base_x, top + height),
            ]
            pygame.draw.polygon(surface, color("angel_wing_dark"), wing)
            inner = [(x - side, y) for x, y in wing]
            pygame.draw.polygon(surface, color("angel_wing"), inner)

    def _draw_trail(self, surface: pygame.Surface, camera) -> None:
        """Afterimage po dashi - prusvitne kopie postavy, ktere dozniva."""
        for rect, sprite, life in self.trail:
            ghost = camera.apply(rect)
            alpha = int(DASH_TRAIL_ALPHA * life / DASH_TRAIL_LIFE)
            if sprite is None:
                # bez snimku staci svetly obrys tela
                shape = pygame.Surface(ghost.size, pygame.SRCALPHA)
                shape.fill((*color("angel_halo"), alpha // 2))
                surface.blit(shape, ghost)
                continue
            image, (anchor_x, anchor_y) = sprite
            faded = image.copy()
            faded.set_alpha(alpha)
            surface.blit(faded, (ghost.centerx - anchor_x, ghost.bottom + FOOT_SINK - anchor_y))

    def _draw_swing(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        """Sek - obloucek svetla pred postavou, pri pogu pod chodidly."""
        arc = pygame.Surface(rect.size, pygame.SRCALPHA)
        fade = self.attack_timer / ATTACK_DURATION
        alpha = int(200 * fade)
        if self.attack_down:
            # Sek dolu: prohnuty oblouk pod nohama. Elipsa je dvakrat vyssi
            # nez platno a zacina nad nim, takze se vykresli jen jeji spodek.
            bowl = pygame.Rect(0, -rect.height, rect.width, rect.height * 2)
            pygame.draw.ellipse(arc, (*color("angel_halo"), alpha), bowl, 3)
            pygame.draw.line(
                arc, (*color("angel_trim"), alpha),
                (rect.width // 2, 0), (rect.width // 2, rect.height - 3), 2,
            )
        else:
            pygame.draw.ellipse(arc, (*color("angel_halo"), alpha), arc.get_rect(), 3)
        surface.blit(arc, rect)

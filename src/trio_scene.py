"""Choreography in seconds. Actor tracks use feet as anchors in a 640x344 shot."""

import math
from time import monotonic

import pygame

from src import assets, field_ui as ui, hero, outfits, sfx, violet

HIT = 56.48
MUSIC_END = 57.0
TRANSFORM = 61.5
TITLE_START = 65.5
END = TITLE_START + 6.5
RETURN_KEY = 5.25
OUTRO_END = 8.4
GROUND = 272
SIZE = (640, 344)
# World coordinates anchor both set pieces: scenery arrives WITH the camera.
CHASE_TREE_WORLD_X = 1080
BRANCH_TREE_WORLD_X = 2075  # stationary tree seen from the return portal
# The hideout is a separate landmark farther down the trail, not a shrub
# tucked beside the tree. Camera movement reveals it only after the orbit.
HIDE_BUSH_WORLD_X = 1710
ORBIT_END = 14.6
BUSH_ENTRY = (19.25, 19.10, 18.90)  # orange, blue, blue
# The three actual thresholds are on the same floor. The last escape is a portal.
DOORS = [
    (130, GROUND, 64, 104, -2),
    (323, GROUND, 66, 108, 2),
    (500, GROUND, 68, 106, -2),
]


def unit(t, a, b):
    return max(0.0, min(1.0, (t - a) / (b - a)))


def travel(t, *points):
    for (a, x), (b, y) in zip(points, points[1:]):
        if t < b:
            u = unit(t, a, b)
            return x + (y - x) * u
    return points[-1][1]


def forest(surface, scroll, t):
    horizon = violet.image("horizon")
    offset = round(scroll * 0.30) % horizon.get_width()
    for x in (-offset, horizon.get_width() - offset):
        surface.blit(horizon, (x, -49))
    violet.woods(surface, scroll, GROUND, t * 60)
    bank = violet.image("bank")
    stone = violet.image("stone")
    for x in range(
        -int(scroll) % stone.get_width() - stone.get_width(), 640, stone.get_width()
    ):
        surface.blit(stone, (x, GROUND + 5))
    for x in range(
        -int(scroll) % bank.get_width() - bank.get_width(), 640, bank.get_width()
    ):
        surface.blit(bank, (x, GROUND - 8))
    for i in range(int(scroll) // 116 - 1, (int(scroll) + 640) // 116 + 1):
        plant = violet.image(("caps", "roots", "flowers", "stone_prop")[i % 4])
        surface.blit(plant, plant.get_rect(midbottom=(i * 116 - int(scroll), GROUND)))


def room_back(surface):
    """A coherent, enchanted hall: three grounded doors, not floating scenery."""
    d = pygame.draw
    # Depth comes from the concentric architecture and the retreating floor,
    # rather than six unrelated doorframes floating at different heights.
    for y in range(344):
        u = y / 344
        surface.fill((round(26 + 23*u), round(22 + 14*u), round(44 + 24*u)), (0, y, 640, 1))
    for x, r in ((63, 116), (320, 170), (600, 122)):
        for k in range(4, 0, -1):
            d.ellipse(surface, (40 + 5*k, 29 + 5*k, 64 + 6*k),
                      (x - r//2 - k*9, 68 - k*6, r + k*18, 182 + k*11), 1)
    # Supporting arches visibly share a perspective, unlike the old zigzag walls.
    for x in (-28, 210, 432, 668):
        d.line(surface, (81, 59, 106), (x, 0), (x, 231), 9)
        d.line(surface, (125, 87, 149), (x - 3, 0), (x - 3, 219), 2)
        for y in (56, 118, 185):
            d.line(surface, (74, 49, 101), (x - 8, y), (x + 8, y), 3)
    for center in (130, 323, 500):
        for r in (78, 90, 104):
            d.arc(surface, (80 + (r-78)//3, 56, 111 + (r-78)//2),
                  (center-r//2, 91-(r-78)//2, r, 155+(r-78)//2), math.pi, 2*math.pi, 2)
    # Long planar floor and regular grout lines keep every foot grounded.
    d.polygon(surface, (57, 46, 78), ((0, 259), (640, 259), (640, 344), (0, 344)))
    d.line(surface, (139, 94, 157), (0, 259), (640, 259), 3)
    d.line(surface, (79, 61, 110), (0, 264), (640, 264), 2)
    for y in (286, 316):
        d.line(surface, (75, 58, 101), (0, y), (640, y), 2)
    for x in range(-200, 900, 68):
        d.line(surface, (82, 61, 105), (320+(x-320)*0.50, 259), (x, 344), 1)
    # A few tiny stars make the chamber feel like the same magical forest.
    for i in range(29):
        x = 11 + (i * 173) % 617
        y = 15 + (i * 47) % 148
        surface.set_at((x, y), (151, 120, 198))


def door(surface, index, openness, outside=False):
    """Hinged door with foreshortening, rather than a panel shrinking sideways."""
    x, y, w, h, lean = DOORS[index]
    d = pygame.draw
    left = x - w // 2
    top = y - h
    outer = [(left-7, y+2), (left+lean-7, top-8),
             (left+lean+w+7, top-8), (left+w+7, y+2)]
    d.polygon(surface, (37, 27, 59), outer)
    d.lines(surface, (176, 125, 189), False, outer[:3], 3)
    d.line(surface, (123, 81, 153), outer[2], outer[3], 3)
    d.polygon(surface, (17, 16, 39), [(left, y), (left+lean, top),
                                       (left+lean+w, top), (left+w, y)])
    if openness > 0.03:
        glow = round(110 * openness)
        for k in range(3):
            d.line(surface, (46+glow//3, 67+glow//2, 100+glow//2),
                   (left+9+k*8, top+12), (left+9+k*8, y-7), 1)
        d.ellipse(surface, (103, 185, 166), (x-14, y-10, 28, 5), 1)
    # The near edge is the fixed hinge, while the far edge recedes into depth.
    opening = max(0, min(1, openness))
    shown_w = max(2, round(w * math.cos(opening * math.pi * 0.44)))
    far_shift = round(9 * math.sin(opening * math.pi / 2))
    panel = [(left, y), (left+lean, top),
             (left+lean+shown_w, top-far_shift), (left+shown_w, y-far_shift)]
    d.polygon(surface, [(93, 62, 103), (79, 62, 119), (98, 64, 113)][index], panel)
    d.lines(surface, (172, 123, 173), True, panel, 2)
    if shown_w > 15:
        midx = left + shown_w // 2
        d.line(surface, (65, 43, 91), (midx, top+17), (midx, y-18), 2)
        d.line(surface, (119, 83, 143), (left+8, top+30),
               (left+shown_w-7, top+30-far_shift), 2)
        d.line(surface, (119, 83, 143), (left+8, y-29),
               (left+shown_w-7, y-29-far_shift), 2)
        d.circle(surface, (231, 208, 162),
                 (left+shown_w-9, y-h//2-far_shift), 3)
    d.line(surface, (34, 27, 53), (left, y+2), (left+shown_w, y+2), 3)


def gate(surface, x, y, size, t):
    """A living violet tear in space: layered, rippling, and visibly pulling."""
    if size <= 0:
        return
    size = min(1.2, size)
    w, h = max(3, round(63*size)), max(5, round(108*size))
    rect = pygame.Rect(0, 0, w, h)
    rect.midbottom = (round(x), round(y))
    d = pygame.draw
    d.ellipse(surface, (16, 15, 37), rect)
    inner = rect.inflate(-max(2, round(12*size)), -max(2, round(14*size)))
    d.ellipse(surface, (36, 34, 80), inner)
    for i in range(5):
        a = t * 2.7 + i*1.25
        ry = round(rect.centery + math.sin(a)*h*0.24)
        rx = round(rect.centerx + math.cos(a*0.7)*w*0.17)
        d.line(surface, (78+i*10, 63+i*10, 134+i*9),
               (rx-round(11*size), ry), (rx+round(11*size), ry-round(4*size)), max(1,round(size)))
    for i, color in enumerate(((77, 67, 149), (156, 100, 213), (174, 236, 206))):
        ring = rect.inflate(-round(i*5*size), -round(i*5*size))
        d.ellipse(surface, color, ring, max(1, round((5-i)*size)))
    for n in range(10):
        a = t*2.1+n*math.tau/10
        px = round(rect.centerx+math.cos(a)*w*(0.53 + (n%3)*0.06))
        py = round(rect.centery+math.sin(a)*h*0.52)
        if 0 <= px < 640 and 0 <= py < 344:
            d.circle(surface, (183, 229, 216) if n%3 else (198, 142, 231),
                     (px, py), max(1, round(size*(1+n%2))))



def hide_bush(surface, x, t):
    """Oversized foreground thicket; rustles while its occupants are hiding."""
    sprite = violet.image("trio_hide_bush")
    # The shrub is rooted to the floor, not drifting around independently.
    rustle = unit(t, 20.35, 20.65) * (1-unit(t, 22.50, 22.85))
    sway = round(2.3 * math.sin(t*20) * rustle)
    surface.blit(sprite, sprite.get_rect(midbottom=(round(x+sway), GROUND+4)))


def hidden_eyes(surface, x, t):
    """Three barely-visible pairs of eyes betray the trio when Rose approaches."""
    if not 21.85 <= t < 22.73:
        return
    reveal = unit(t, 21.85, 22.35)
    for index, dx in enumerate((-36, 3, 36)):
        if (int(t*7)+index) % 8 == 0:
            continue  # different blink moments
        y = round(GROUND-47 - 7*reveal + (index%2)*4)
        x0 = round(x + dx)
        c = (202, 229, 226) if index else (252, 215, 148)
        for offset in (-5, 5):
            pygame.draw.rect(surface, c, (x0+offset, y, 3, 3))


def rose(surface, x, base, t, direction, motion, outfit="default"):
    name = "idle"
    if motion == "run":
        name = "walk_right" if direction > 0 else "walk_left"
    if motion == "jump":
        name = "jump"
    if motion in ("brace", "reach"):
        name = "land"
    frames = outfits.frames(name, direction, outfit)
    if frames:
        if motion == "jump":
            index = 4
        elif motion in ("brace", "reach"):
            index = 2 if motion == "brace" else 3
        else:
            index = int(t * (13 if motion == "run" else 6))
        image, (ax, ay) = frames[index % len(frames)]
        if motion in ("brace", "reach"):
            # Tilt from the soles, so the weight shift does not slide the feet.
            angle = (-10 if motion == "reach" else 7) * direction
            center = pygame.Vector2(
                image.get_width() / 2 - ax, image.get_height() / 2 - ay
            )
            center = center.rotate(-angle)
            image = pygame.transform.rotate(image, angle)
            surface.blit(
                image,
                image.get_rect(center=(round(x + center.x), round(base + center.y))),
            )
        else:
            surface.blit(image, (round(x) - ax, round(base) - ay))


class Scene:
    def __init__(self, outro=False, outfit="default"):
        self.outfit = outfit
        self.outro = outro
        self.frame = pygame.Surface(SIZE)
        self.flash = pygame.Surface(SIZE, pygame.SRCALPHA)
        self.room = pygame.Surface(SIZE)
        room_back(self.room)
        hero.frames("idle", 1)
        if not outro:
            violet.play_theme("Bonetrousle.wav", fade_in_ms=0, loops=0)
        self.start = monotonic()
        self.time = 0.0

    def advance(self, now=None):
        old = self.time
        self.time = (monotonic() if now is None else now) - self.start
        cues = (
            ((RETURN_KEY, "item_get"),)
            if self.outro
            else (
                (3.3, "coin"),
                (29.25, "portal"),
                (47.45, "portal"),
                (HIT, "bonk"),
                (TRANSFORM, "flash"),
            )
        )
        for at, sound in cues:
            if old < at <= self.time:
                sfx.play(sound)
        if not self.outro and old < MUSIC_END <= self.time:
            assets.stop_music(0)
        return self.time >= (OUTRO_END if self.outro else END)

    def draw(self, canvas):
        t = self.time
        if not self.outro and t >= TITLE_START:
            canvas.fill((0, 0, 0))
            cx, cy = canvas.get_rect().center
            elapsed = t - TITLE_START
            for cue, line, y, size in (
                (0, "A TRIO BLOCKS YOUR PATH...", -166, 24),
                (0.75, "BINGUS", -94, 48),
                (1.5, "BONGUS", -30, 48),
                (2.22, "AND", 23, 20),
                (2.85, "BUNGUS", 78, 48),
                (3.85, "* The three idiots have arrived.", 163, 24),
            ):
                if elapsed >= cue:
                    ui.text(canvas, line, cx, cy + y, size, (255, 255, 255), "center")
            return
        if self.outro:
            self._outro(t)
        elif 32 <= t < 51:
            self._doors(t)
        else:
            self._forest(t)
        # A short lavender flash conceals the otherwise abrupt room/forest
        # background cut, as though the camera itself crosses the rift.
        flash = max(0.0, 1-abs(t-32.0)/0.30,
                    1-abs(t-49.55)/0.28) if not self.outro else 0.0
        if flash:
            self.flash.fill((207, 163, 248, round(flash*228)))
            self.frame.blit(self.flash, (0, 0))
        view = self.frame.get_rect().fit(canvas.get_rect())
        canvas.fill((19, 16, 30))
        focus = self.frame.get_rect()
        if self.outro:
            zoom = travel(t, (0, 1), (2.6, 1), (4.6, 1.65), (6.2, 1.65), (8.4, 1.15))
            center = (242, 215)
        else:
            zoom = travel(
                t,
                (0, 1.08),
                (1.9, 1.33),
                (4, 1.55),
                (6.5, 1.18),
                (7, 1),
                (49.4, 1),
                (50.2, 1.07),
                (51, 1),
                (52.9, 1),
                (54.7, 1.12),
                (56.45, 1.36),
                (58.5, 1.35),
                (61.5, 1),
                (END, 1),
            )
            center = (242, 206) if t < 7 else (373, 206)
        focus.size = (round(SIZE[0] / zoom), round(SIZE[1] / zoom))
        focus.center = center
        focus.clamp_ip(self.frame.get_rect())
        canvas.blit(
            pygame.transform.scale(self.frame.subsurface(focus), view.size), view
        )
        ui.text(
            canvas,
            ui.key("cancel") + "  Přeskočit",
            canvas.get_width() - 14,
            canvas.get_height() - 12,
            12,
            ui.MUTED,
            "bottomright",
        )

    def _forest(self, t):
        s = self.frame
        scroll = travel(
            t,
            (0, 0),
            (7, 0),
            (12, 760),
            (ORBIT_END, 760),
            (18, 1050),
            (19.3, 1200),
            (24, 1300),
            (29, 1530),
            (32, 1720),
            (51, 1503),
            (53, 1520),
        )
        forest(s, scroll, t)
        # The tree appears first. Much later the distant thicket enters at the
        # RIGHT edge as the chase leaves the tree behind. No prop is spawned
        # into the middle of the shot.
        bush_x = HIDE_BUSH_WORLD_X - scroll
        if ((t < 18 or 24 <= t < 32) and -100 < bush_x < 740):
            hide_bush(s, bush_x, t)
        positions = [150, 325, 369, 410]  # Rose, orange, blue, blue
        moods = ["idle"] * 4
        motions = ["idle"] * 4
        directions = [1, -1, -1, -1]
        layer = False
        scale = 1.0
        ys = [GROUND] * 4
        if t < 7:
            # Two blues form the base and the middle. Orange climbs to Rose's hand.
            positions[0] = travel(
                t,
                (0, 105), (1.85, 165), (3.3, 165),
                (3.68, 150), (4.15, 143), (4.50, 145), (7, 180),
            )
            # Rose does not run while planted, nor jump vertically on the spot.
            # The theft makes her recoil, pause, then launch into pursuit.
            if t < 1.85:
                motions[0] = "run"
            elif t < 3.3:
                motions[0] = "idle"
            elif t < 4.15:
                motions[0] = "brace"
            elif t < 4.50:
                motions[0] = "idle"
            else:
                motions[0] = "run"
            positions[3] = travel(
                t, (0, 335), (1.45, 201), (3.72, 201), (4.75, 262), (7, 370)
            )
            positions[2] = travel(
                t, (0, 367), (0.68, 295), (1.9, 201), (3.65, 201), (4.65, 286), (7, 333)
            )
            positions[1] = travel(
                t,
                (0, 397),
                (1.28, 279),
                (2.5, 201),
                (3.18, 199),
                (3.65, 194),
                (4.55, 250),
                (7, 304),
            )
            mid = unit(t, 0.95, 1.9) * (1 - unit(t, 3.65, 4.48))
            top = unit(t, 1.68, 2.5) * (1 - unit(t, 3.65, 4.55))
            ys[2] -= 20 * mid + 14 * math.sin(math.pi * mid)
            ys[1] -= 40 * top + 21 * math.sin(math.pi * top)
            for i, arrive in [(1, 2.5), (2, 1.9), (3, 1.45)]:
                motions[i] = "idle" if arrive <= t <= 3.65 else "run"
                directions[i] = (-1 if i == 1 and t < 3.3 else
                                 (-1 if t < 3.65 and i != 1 else 1))
            if t > 4:
                moods[1:] = ["laugh"] * 3
            if 3.5 < t < 4.3:
                ui.text(s, "!", positions[0], ys[0] - 85, 22, ui.PAPER, "center")
        elif t < 12:
            u = unit(t, 7, 12)
            positions = [180 + 60 * u, 304 + 85 * u, 333 + 100 * u, 370 + 112 * u]
            motions = ["run"] * 4
            directions = [1] * 4
        elif t < 18:
            # Only a short loop around the unique tree. The rest of the beat
            # becomes a proper run toward a DIFFERENT landmark farther away.
            layer = t < ORBIT_END
            phases = [-0.9, 0.55, 1.05, 1.5]
            orbit_time = min(t, ORBIT_END)
            angles = [(orbit_time-12)*2.45 + p for p in phases]
            positions = [320+133*math.sin(a) for a in angles]
            ys = [GROUND-8-9*math.cos(a) for a in angles]
            # Blend the incoming sprint into the first loop; the shot cannot
            # jump 20-30 pixels when the clock crosses exactly 12 seconds.
            arrival = unit(t, 12, 13)
            positions = [initial*(1-arrival)+x*arrival for initial,x in
                         zip((240,389,433,482),positions)]
            ys = [GROUND*(1-arrival)+y*arrival for y in ys]
            if t >= ORBIT_END:
                # Exit from each actor's actual last orbit position. The camera
                # then follows a long run while the tree leaves the frame.
                exit_x = (220, 350, 390, 420)
                u = unit(t, ORBIT_END, 18)
                positions = [x+(target-x)*u for x,target in zip(positions,exit_x)]
                ys = [y+(GROUND-y)*u for y in ys]
                directions = [1]*4
            else:
                directions = [1 if math.cos(a)>0 else -1 for a in angles]
            motions = ["run"]*4
        elif t < 24:
            # Hiding game: the bush exists in world space, everyone enters it,
            # Rose investigates, reveals the trio, and only THEN do they flee.
            bush_x = HIDE_BUSH_WORLD_X-scroll
            positions[0] = travel(
                t, (18,220), (18.9,252), (19.65,282), (20.45,298),
                (21.10,304), (21.82,273), (22.40,308),
                (22.77,315), (23.21,286), (24,259),
            )
            directions[0] = -1 if 21.45 <= t < 22.18 else 1
            if t < 19.65 or t >= 23.1:
                motions[0] = "run"
            elif 20.50 <= t < 21.30 or 22.20 <= t < 22.65:
                motions[0] = "reach"
            elif 22.65 <= t < 23.10:
                motions[0] = "brace"
            else:
                motions[0] = "idle"
            starts = (350,390,420)
            offsets = (-24,0,25)
            escapes = (450,475,500)
            for i in (1,2,3):
                enter = BUSH_ENTRY[i-1]
                if t < enter:
                    u = unit(t,18,enter)
                    positions[i] = starts[i-1]+(bush_x+offsets[i-1]-starts[i-1])*u
                    motions[i] = "run"
                elif t < 22.57:
                    positions[i] = bush_x+offsets[i-1]
                    motions[i] = "idle"
                else:
                    # All three hop clear as soon as Rose discovers them.
                    positions[i] = travel(t,
                        (22.57,bush_x+offsets[i-1]),
                        (23.08,bush_x+offsets[i-1]+19),
                        (23.56,escapes[i-1]-13),
                        (24,escapes[i-1]),
                    )
                    ys[i] -= 63*math.sin(math.pi*unit(t,22.57,23.30))
                    motions[i] = "run"
                directions[i] = 1
                moods[i] = "shock" if t >= 22.57 else "scared"
        elif t < 29:
            positions = [
                travel(t, (24, 259), (26.6, 399), (27.4, 437), (29, 284)),
                travel(t, (24, 450), (26.6, 450), (27.2, 462), (29, 367)),
                travel(t, (24, 475), (26.6, 457), (29, 457)),
                travel(t, (24, 500), (26.6, 504), (29, 504)),
            ]
            ys[0] -= 28 * math.sin(math.pi * unit(t, 26.2, 27.55))
            motions = ["jump" if 26.2 < t < 27.55 else "run",
                       "slide" if 26.4 < t < 27.45 else "run", "run", "run"]
            moods[2:] = ["shock", "shock"]
            directions = [1] * 4
        elif t < 32:
            # The portal tears directly through the already-visible woodland.
            # No additional tree suddenly materializes beside it.
            gate(s, 536, GROUND, unit(t, 29.0, 30.2), t)
            for i, start in enumerate((284, 367, 457, 504)):
                enter = (31.94, 31.47, 31.63, 31.79)[i]
                u = unit(t, 29.4+i*0.08, enter)
                positions[i] = start + (536-start)*u
                ys[i] -= 17*math.sin(math.pi*unit(u, 0.45, 1))
                if u >= 1:
                    positions[i] = 800
            directions = [1]*4
            motions = ["run"]*4
        elif t < 53:
            # They come back out of a portal, NOT one of the room's doors.
            stack = unit(t, 52.15, 52.92)
            # Slimes lead from the moment they leave the return portal;
            # Rose follows behind rather than overtaking them before the gag.
            positions = [travel(t, (51, 155), (53, 245)),
                         travel(t, (51, 267), (53, 386)),
                         travel(t, (51, 287), (53, 386)),
                         travel(t, (51, 307), (53, 386))]
            ys[1] -= 24 * stack
            ys[2] -= 48 * stack
            motions = ["run"]*4
            directions = [1]*4
        elif t < 57:
            # The slimes make a ridiculous three-high running tower:
            # blue base, orange/key middle, blue top.
            group_x = travel(t, (53, 386), (55.5, 418),
                             (56.30, 452), (HIT, 466), (57, 458))
            positions[0] = travel(t, (53, 245), (54.65, 294),
                                  (55.6, 320), (HIT, 347), (57, 348))
            positions[1:] = [group_x]*3
            ys[1] -= 24 + 2*math.sin(t*14)
            ys[2] -= 48 + 3*math.sin(t*14)
            motions = ["run"]*4
            directions = [1]*4
            if t >= HIT:
                # Rose reacts to the collision FROM BEHIND the fleeing stack.
                motions[0] = "brace"
            if t >= HIT:
                # The upper blue hits the fixed branch, recoils and wobbles.
                bump = unit(t, HIT, 56.83)
                positions[2] -= 18*bump
                positions[1] -= 6*bump
                ys[2] -= 12*math.sin(math.pi*unit(t, HIT, 57))
                motions[2] = "slide"
                moods[2] = "cry"
                moods[1] = moods[3] = "shock"
        else:
            # The tower untangles on the ground. They stop to face Rose and
            # finally grow into the boss; no falling branch is involved.
            positions[0] = travel(t, (57, 348), (58, 352), (58.85, 357),
                                  (59.7, 358), (60.7, 343), (62.6, 275),
                                  (64.4, 180), (TITLE_START, 164))
            positions[1] = travel(t, (57, 452), (58.3, 433), (60, 401), (61.5, 410), (64.4, 325))
            positions[2] = travel(t, (57, 440), (58.3, 450), (60, 465), (61.5, 460), (64.4, 410))
            positions[3] = travel(t, (57, 458), (58.3, 475), (60, 505), (61.5, 500), (64.4, 490))
            tower = 1 - unit(t, 57, 58.2)
            ys[1] -= 24*tower
            ys[2] -= 48*tower
            # Stay facing the fleeing trio while recovering from the crash.
            # Only turn left when the suddenly-growing enemies force a retreat.
            if t < 57.70:
                motions[0] = "brace"
            elif t < 58.5:
                motions[0] = "idle"
            elif t < 59.4:
                motions[0] = "reach"
            elif t < 61.15:
                motions[0] = "brace" if t > 60.25 else "idle"
            elif t < 64.4:
                motions[0] = "run"
            else:
                motions[0] = "brace"
            motions[1:] = ["run" if 57.8 < t < 59.8 else "idle"]*3
            moods[1:] = ["guard", "cry" if t < 58.9 else "guard", "guard"]
            directions = [-1 if t >= 61.15 else 1, -1, -1, -1]
            scale = 1 + 5*unit(t, TRANSFORM, 64.6)**1.3
            if t >= TRANSFORM:
                spread = unit(t, TRANSFORM, 64.6)
                positions[1] -= 34*spread
                positions[2] += 8*spread
                positions[3] += 55*spread

        def actor(i):
            if i == 0:
                rose(s, positions[i], ys[i], t, directions[i], motions[i], self.outfit)
                if t < 3.3:
                    # Held beside Rose's shoulder at a fixed height. The
                    # stacked orange slime reaches THIS exact location by 3.3s
                    # and its own carried-key rendering takes over seamlessly.
                    violet.key(s, positions[i] + 16, ys[i] - 53)
            else:
                violet.draw_slime(
                    s,
                    i - 1,
                    positions[i],
                    ys[i],
                    t,
                    mood=moods[i],
                    direction=directions[i],
                    motion=motions[i],
                    scale=scale,
                    grounded=ys[i] >= GROUND - 2 or layer,
                    carries=i == 1 and t >= 3.3,
                    key_offset=(travel(t, (3.3, -14), (3.80, -14),
                                       (4.40, 14)) if i == 1 and t >= 3.3
                                and t < 7 else None),
                )

        # The trunk never vanishes mid-shot: it stays until the camera has
        # moved far enough past it to push it off the LEFT side of the frame.
        tree_visible = 9 <= t < 29
        tree_x = CHASE_TREE_WORLD_X-scroll
        if layer:
            for i, a in enumerate(angles):
                if math.cos(a) >= 0:
                    actor(i)
            trunk = violet.image("trio_chase_tree")
            s.blit(trunk, trunk.get_rect(midbottom=(round(tree_x),GROUND+4)))
            for i, a in enumerate(angles):
                if math.cos(a) < 0:
                    actor(i)
        else:
            if tree_visible:
                trunk = violet.image("trio_chase_tree")
                s.blit(trunk, trunk.get_rect(midbottom=(round(tree_x),GROUND+4)))
            if t >= 51:
                # Same stationary branch tree already seen when the return
                # portal opens, so it cannot suddenly pop into this shot.
                self._branch_tree(t, BRANCH_TREE_WORLD_X - scroll)
            order = [3, 1, 2, 0] if 52.2 <= t < 58.2 else [3, 2, 1, 0]
            if 18 <= t < 24:
                # Actors run BEHIND the leaves as they reach the bush, not on
                # top of a tiny sprite. Rose remains visible on the left.
                for i in (3,2,1):
                    if t < BUSH_ENTRY[i-1]:
                        actor(i)
                actor(0)
                hide_bush(s, HIDE_BUSH_WORLD_X-scroll, t)
                hidden_eyes(s, HIDE_BUSH_WORLD_X-scroll, t)
                if t >= 22.57:
                    for i in (3,2,1):
                        actor(i)
                if 20.15 <= t < 21.90:
                    ui.text(s, "?", positions[0]+10, GROUND-83, 24, ui.PAPER, "center")
                if 22.48 <= t < 23.10:
                    ui.text(s, "!", positions[0]+12, GROUND-88, 27, ui.PAPER, "center")
            else:
                for i in order:
                    actor(i)
            if HIT <= t < 57.25:
                # A single cheeky impact effect at the head of the top blue.
                x, y = round(positions[2]+5), round(ys[2]-19)
                for n in range(6):
                    a = n*math.tau/6
                    r = 9 + 14*unit(t, HIT, 57.25)
                    pygame.draw.line(s, (250, 218, 126),
                                     (x+round(r*math.cos(a)), y+round(r*math.sin(a))),
                                     (x+round((r+6)*math.cos(a)), y+round((r+6)*math.sin(a))), 2)
        if TRANSFORM < t < 64.9:
            for i in range(39):
                a = i * 2.4 + t * 1.5
                x = round(370 + math.sin(a) * (80 + i * 3))
                y = round(GROUND - ((t * 78 + i * 17) % 158))
                s.fill((198, 169, 227), (x, y, 2, 4))
        if 59.7 < t < 61.6:
            ui.text(
                s, "Počkejte… já chci jen svůj klíč.", 315, 61, 14, ui.PAPER, "center"
            )

    def _branch_tree(self, t, x):
        trunk = violet.image("tree_2")
        self.frame.blit(trunk, trunk.get_rect(midbottom=(round(x), GROUND + 5)))
        self._branch(t, round(x) - 555)

    def _branch(self, t, dx=0):
        """The branch stays attached to the tree. The runner hits it instead."""
        s = self.frame
        shake = (4 * math.sin((t-HIT)*38) * (1-unit(t, HIT, 56.92))
                 if HIT <= t < 56.92 else 0)
        tip = (455 + dx, round(205+shake))
        join = (521 + dx, round(189+shake/2))
        pygame.draw.lines(s, (71, 49, 78), False,
                          [tip, join, (568 + dx, 160)], 9)
        pygame.draw.lines(s, (143, 98, 119), False,
                          [(459 + dx, tip[1]-3), (521 + dx, join[1]-4),
                           (567 + dx, 157)], 3)
        pygame.draw.line(s, (90, 61, 93), (490 + dx, 197), (483 + dx, 178), 4)
        pygame.draw.line(s, (90, 61, 93), (537 + dx, 180), (550 + dx, 166), 4)
        for x, y in ((481 + dx, 177), (499 + dx, 185), (548 + dx, 159)):
            pygame.draw.ellipse(s, (88, 77, 123), (x-7, y-6, 14, 10))
            pygame.draw.ellipse(s, (115, 99, 156), (x-5, y-7, 10, 7))

    @staticmethod
    def _hall_actor(t, i):
        """A single ordered chase across the impossible hall.

        Invisible intervals happen ONLY when an actor is inside a doorway.
        The next position starts at that doorway's paired exit. No on-screen
        teleports, contradictory running directions, or stationary run cycles.
        """
        # i=0 Rose; i=1 orange; i=2/3 blue slimes. Blue scouts first,
        # the key-carrier follows, and Rose is visibly one beat behind.
        entrance = (33.12, 32.39, 32.24, 32.10)
        far_door = (40.13, 37.70, 37.55, 37.40)
        mid_exit = (40.77, 38.98, 38.82, 38.66)
        near_door = (44.50, 42.96, 42.80, 42.64)
        mid_return = (45.18, 44.58, 44.42, 44.26)
        leave = (49.49, 49.32, 49.18, 49.04)
        if t < entrance[i]:
            return None
        if t < far_door[i]:
            # Entering the strange hall, then sprinting into its far door.
            progress = unit(t, entrance[i], far_door[i])
            x = 90 + 410 * progress ** 0.88
            return x, GROUND, 1, "run"
        if t < mid_exit[i]:
            return None  # crossed the far-right door threshold
        if t < near_door[i]:
            # The right door unexpectedly leads to the MIDDLE one.
            # Everyone now runs left; Rose follows their actual route.
            x = 323 - 193 * unit(t, mid_exit[i], near_door[i])
            return x, GROUND, -1, "run"
        if t < mid_return[i]:
            return None  # leftmost door returns to the middle one
        if t < leave[i]:
            # The trio rushes straight toward the exit portal. Rose hesitates
            # for half a beat after the impossible loop, then gives chase.
            if i == 0:
                x = travel(t, (45.18, 323), (45.72, 323),
                           (47.48, 373), (48.55, 416), (49.49, 536))
                motion = "brace" if t < 45.72 else "run"
            else:
                x = 323 + 213 * unit(t, mid_return[i], leave[i])
                motion = "run"
            return x, GROUND, 1, motion
        return None

    def _doors(self, t):
        s = self.frame
        outside = t >= 49.55
        if outside:
            outside_scroll = 1470 + (t-49.55)*23
            forest(s, outside_scroll, t)
            self._branch_tree(t, BRANCH_TREE_WORLD_X - outside_scroll)
        else:
            s.blit(self.room, (0, 0))
            for n in range(22):
                px = (n*139 + round(t*8*(1 if n%2 else -1))) % 640
                py = 65 + (n*41) % 180
                s.fill((125, 100, 171), (px, py, 2, 2))
            # Each opening responds to an actual actor passing through it.
            # The impossible geometry is the trick, not random teleport jitter.
            intervals = (
                ((42.35, 45.30),),
                ((38.45, 41.20), (43.98, 45.65)),
                ((36.95, 40.53),),
            )
            for i, events in enumerate(intervals):
                opening = max((unit(t, start, start+0.35) *
                               (1-unit(t, end-0.35, end))
                               for start, end in events), default=0)
                door(s, i, opening)
        if t < 35:
            gate(s, 90, GROUND, 1-unit(t, 33.7, 34.85), t)
        if 47.25 <= t < 49.55:
            gate(s, 536, GROUND, unit(t, 47.25, 47.85)
                 * (1-unit(t, 49.43, 49.68)), t)
        if outside:
            gate(s, 89, GROUND, 1-unit(t, 50.27, 51.03), t)
        for i in (3, 2, 1, 0):
            if not outside:
                track = self._hall_actor(t, i)
                if track is None:
                    continue
                x, y, face, motion = track
                # Slight dust trail: running is physically tied to motion.
                if motion == "run" and 0 < int(t*12+i*3) % 4 < 3:
                    s.fill((112, 83, 139), (round(x-face*16), GROUND-3, 3, 2))
            else:
                # The slimes get a real head-start. Rose crosses much later,
                # emerges after all three and has to chase them again.
                emerge = (50.60, 49.88, 49.75, 49.62)[i]
                if t < emerge:
                    continue
                end_x = (155, 267, 287, 307)[i]
                x = travel(t, (emerge, 89), (51, end_x))
                y, face, motion = GROUND, 1, "run"
            if i == 0:
                rose(s, x, y, t, face, motion, self.outfit)
            else:
                violet.draw_slime(s, i-1, x, y, t, direction=face,
                                  motion=motion, carries=i==1,
                                  mood="scared" if not outside and t >= 43 else
                                       "laugh" if not outside and t >= 37 else "idle")

    def _outro(self, t):
        s = self.frame
        forest(s, 1520, t)
        scale = 6 - 5 * unit(t, 0.4, 2.8)
        rose_x = travel(
            t,
            (0, 138),
            (1.2, 126),
            (2.6, 140),
            (4.1, 153),
            (5.25, 146),
            (6.1, 151),
            (7.3, 169),
            (OUTRO_END, 177),
        )
        rose(
            s,
            rose_x,
            GROUND,
            t,
            1,
            "reach" if 3.9 < t < 5.6 else "brace" if t < 1.2 else "run",
            self.outfit,
        )
        for i, start in enumerate([238, 375, 518]):
            x = travel(
                t,
                (0, start),
                (2.8, start),
                (4.8, [178, 282, 330][i]),
                (6.1, [178, 282, 330][i]),
                (8, [229, 290, 339][i]),
            )
            violet.draw_slime(
                s,
                i,
                x,
                GROUND,
                t,
                scale=scale,
                direction=-1,
                mood="laugh" if t > 6 else "idle",
                motion="run" if 3 < t < 4.7 else "idle",
                carries=i == 0 and t < 4.8,
            )
        if t >= 4.8:
            u = unit(t, 4.8, RETURN_KEY)
            violet.key(
                s,
                (1 - u) * 168 + u * (rose_x + 15),
                GROUND - 14 - 18 * u - 14 * math.sin(math.pi * u),
            )
        if 2.9 < t < 5.2:
            line = "Rose: Jen ten klíč. Kamarádovi neublížím."
        elif t >= RETURN_KEY:
            line = "Astrální pečeť znovu září v její dlani."
        else:
            line = ""
        if line:
            ui.text(s, line, 285, 129, 14, ui.PAPER, "center")

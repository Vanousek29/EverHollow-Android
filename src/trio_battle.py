"""Four telegraphed enemy turns using Everhollow's normal soul, items and damage."""

import math

import pygame

from src import battle, field_ui as ui, sfx, violet
from src.view import VIEW

WAVE_FRAMES = (198, 210, 222, 276)
DAMAGE = 3
PRESSURE_HP = 32
PHASES = ("Kapky", "Kutálení", "Jiskry", "Společný útok")
CUES = (
    "Bingus se přikrčí. Kapky jednou odskočí od dna.",
    "Bongus se roztočí. Sleduj okraje arény.",
    "Bungus zamíří na místo, kde právě stojíš.",
    "Jeden poskok, jedno kutálení, jedna jiskra. Tentokrát společně.",
)
DATA = dict(
    name="Bingus, Bongus a Bungus",
    hp=PRESSURE_HP,
    atk=DAMAGE,
    bullet="biomes/violet/navy.png",
    intro=["Dva slizáci roztáhnou těla před třetím. Rose pomalu otevře prázdnou dlaň."],
    acts={
        "Prohlédnout": ["Chvějí se. Dívají se pořád po svém kamarádovi."],
        "Ukázat dlaň": ["Rose otevře dlaň. Bungus se podívá na klíč."],
        "Ustoupit": ["Rose ustoupí od zraněného. Slizáci trochu povolí."],
    },
    mercy_after=4,
    coins=0,
    exp=0,
)


class Drop(battle.Bullet):
    def __init__(self, x, y, vx, vy, kind):
        super().__init__(x, y, vx, vy, radius=5 if kind == "spark" else 6)
        self.kind = kind
        self.bounced = False


class TrioBattle(battle.Battle):
    def __init__(self, inventory):
        super().__init__(DATA, inventory)
        self.shorter = 0
        strip = violet.image("trio_ink")
        self.ink_frames = [strip.subsurface((i * 54, 0, 54, 42)) for i in range(4)]

    def _start_enemy_turn(self):
        self.turn += 1
        self.state = battle.ENEMY_TALK
        self.dialog = self._say([CUES[self.turn - 1]])

    def _start_dodge(self):
        super()._start_dodge()
        base = WAVE_FRAMES[self.turn - 1]
        fatigue = round(base * 0.14 * (1 - self.boss_hp / self.boss_max))
        self.dodge_left = base - self.shorter - fatigue
        self.wave_length = self.dodge_left
        self.shorter = 0

    def _strike(self):
        accuracy = max(0, 1 - abs(self.bar_pos - 0.5) * 2)
        force = max(1, round(self.inventory.atk * (0.6 + accuracy)))
        self.boss_hp = max(1, self.boss_hp - force)
        self.shorter = min(WAVE_FRAMES[self.turn] // 3, force * 4)
        self.hurt_flash = 10
        sfx.play("slash")
        self._resolve(["Rose odrazí první salvu. Další útok bude kratší."])

    def _choose(self, option):
        if self.state == battle.ACT_MENU:
            if option != "Prohlédnout":
                self.shorter = 30
            self._resolve(self.data["acts"][option])
        elif self.state == battle.MERCY_MENU:
            self._resolve(["Rose dá trojici čas. Slizáci ještě hlídají kamaráda."])
            self.shorter = 20
        else:
            super()._choose(option)

    def _options(self):
        if self.state == battle.MERCY_MENU:
            return ["Vyčkat"]
        return super()._options()

    def _spawn(self):
        n = self.spawn_clock
        box = self.box
        phase = self.turn
        if phase in (1, 4) and n % 39 == 12:
            x = box.left + 17 + (n // 39 * 43) % (box.w - 34)
            self.bullets.append(Drop(x, box.top + 2, 0.45, 1.1, "drop"))
        if phase in (2, 4) and n % (42 if phase == 2 else 60) == 18:
            k = n // (42 if phase == 2 else 60)
            x = box.left if k % 2 == 0 else box.right
            y = box.top + 22 + (k * 37) % (box.h - 44)
            self.bullets.append(Drop(x, y, 2.55 if k % 2 == 0 else -2.55, 0, "roll"))
        if phase in (3, 4) and n % 47 == 24:
            k = n // 47
            x = box.right - 9 if k % 2 else box.left + 9
            y = box.top + 3
            angle = math.atan2(self.soul.centery - y, self.soul.centerx - x)
            for offset, speed in [(-0.20, 1.5), (0.18, 2.25)]:
                self.bullets.append(
                    Drop(
                        x,
                        y,
                        speed * math.cos(angle + offset),
                        speed * math.sin(angle + offset),
                        "spark",
                    )
                )
        for shot in self.bullets:
            if shot.kind == "drop":
                shot.vy += 0.075
                if not shot.bounced and shot.y >= box.bottom - 8:
                    shot.vy = -3.4
                    shot.bounced = True

    def _update_dodge(self):
        super()._update_dodge()
        if self.state == battle.MENU and self.turn == len(PHASES):
            self.state = battle.SPARED
            self.dialog = self._say(
                ["Třetí slizák přestane plakat. Oranžový sklopí oko k tomu, co drží."]
            )
            sfx.play("spare")

    def _draw_boss(self, surface):
        x = VIEW.center_x
        active = (1, 2, 0, None)[max(0, self.turn - 1)]
        ui.text(surface, self.boss_name.upper(), x, 45, 24, ui.PAPER, "center")
        for i, dx in [(1, -145), (2, 145), (0, 0)]:
            leading = self.turn and (active == i or active is None)
            beat = (self.time + i * 13) % 90
            frame_index = 3 if 84 <= beat < 89 else (beat // 12) % 3
            sprite = self.ink_frames[frame_index]
            if i == 2:
                sprite = pygame.transform.flip(sprite, True, False)
            hop = (
                abs(math.sin(self.time * 0.14))
                if leading and self.state == battle.DODGE
                else 0
            )
            size = (140 - round(hop * 7), 110 + round(hop * 5))
            sprite = pygame.transform.scale(sprite, size)
            rect = sprite.get_rect(midbottom=(x + dx, 242 - round(hop * 15)))
            surface.blit(sprite, rect)
            if i == 0:
                violet.key(surface, rect.right - 8, rect.centery + 9, monochrome=True)
        phase = max(0, self.turn - 1)
        ui.text(
            surface, f"{phase + 1} / 4   {PHASES[phase]}", x, 279, 18, ui.MINT, "center"
        )

    def _draw_dodge(self, surface):
        battle.draw_box(surface, self.frame)
        if self.frame == self.box:
            width = round(self.box.width * self.dodge_left / self.wave_length)
            pygame.draw.rect(
                surface,
                (75, 64, 85),
                (self.box.x, self.box.bottom + 4, self.box.width, 3),
            )
            pygame.draw.rect(
                surface, ui.MINT, (self.box.x, self.box.bottom + 4, width, 3)
            )
        old_clip = surface.get_clip()
        surface.set_clip(self.frame.inflate(-4, -4))
        for shot in self.bullets:
            pos = (round(shot.x), round(shot.y))
            tone = (255, 163, 80) if shot.kind == "spark" else (119, 170, 224)
            pygame.draw.circle(surface, (53, 52, 77), pos, shot.radius + 1)
            pygame.draw.circle(surface, tone, pos, shot.radius)
            pygame.draw.circle(surface, (240, 236, 216), (pos[0] - 2, pos[1] - 2), 2)
        if self.soul_hurt == 0 or self.soul_hurt // 4 % 2 == 0:
            heart = self._button_heart()
            if heart:
                surface.blit(
                    pygame.transform.scale(heart, (18, 18)),
                    (self.soul.centerx - 9, self.soul.centery - 9),
                )
            else:
                pygame.draw.circle(surface, ui.ROSE, self.soul.center, 7)
        surface.set_clip(old_clip)

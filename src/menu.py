"""Hlavní menu v zahradě a původní titulková animace pro příběhové intro."""

import math

import pygame

from src import field_ui as ui

from src import art, keybinds, lighting, sfx
from src.settings import TITLE, color
from src.view import VIEW


def title_light(cx: int, top: int) -> lighting.Light:
    """Zlata zare za nazvem hry. Sviti v menu i po intru, kdyz se ukaze svet."""
    return lighting.Light(cx, top + 40, 340, color("gold"), strength=0.85)


def draw_title(surface: pygame.Surface, font, cx: int, top: int, time: int) -> None:
    """Nazev hry s halo, lehce se houpe. Kresli ho menu i konec intra."""
    title = font.render(
        TITLE,
        color("parchment"),
        outline=color("cave_deep"),
        outline_width=3,
        shadow=color("gold_dark"),
        shadow_offset=4,
    )
    x = cx - title.get_width() // 2
    y = top + int(math.sin(time * 0.02) * 3)

    _draw_halo(surface, cx, y - 26, time)
    surface.blit(title, (x, y))


def _draw_halo(surface: pygame.Surface, cx: int, cy: int, time: int) -> None:
    """Zlate halo nad nazvem a par paprsku, jako v predloze."""
    pulse = 0.5 + 0.5 * math.sin(time * 0.03)
    pygame.draw.ellipse(surface, color("gold_dark"), (cx - 46, cy - 10, 92, 22), 4)
    pygame.draw.ellipse(surface, color("gold"), (cx - 44, cy - 9, 88, 19), 3)

    for i in range(-2, 3):
        if i == 0:
            continue
        length = 16 + int(6 * pulse)
        start_x = cx + i * 62
        pygame.draw.line(
            surface,
            color("gold"),
            (start_x, cy - 6),
            (start_x + i * 8, cy - 6 - length),
            3,
        )


class MainMenu:
    def __init__(self, options: list[str] | None = None):
        self.options = options or ["Nová hra", "Nastavení", "Ovládání", "Konec"]
        self.index = 0
        self.time = 0
        self.resize()

    def resize(self):
        self.background = ui.field_background(VIEW.size)
        w = VIEW.width
        edge = max(384, w * 2 // 5)
        self.left = max(32, (edge-344)//2)
        # The stepped cut opens onto the garden; keep the field art at its native scale.
        # Dress the title scene with the same turf and stone as the playable grove.
        floor = VIEW.height-138
        ledge = w*3//5
        soil = art.load("scenery/stone_grove.png")
        bank = art.load("scenery/bank_grove.png")
        for y in range(floor, VIEW.height, soil.get_height()):
            for x in range(ledge, w, soil.get_width()):
                self.background.blit(soil, (x,y))
        for x in range(ledge, w, bank.get_width()):
            self.background.blit(bank, (x, floor-8))
        self.beacon = art.load("checkpoint/checkpoint_on.png")
        self.beacon_pos = ((ledge+w)//2-48, floor-144)
        for y in range(0, VIEW.height, 8):
            x = edge + 8 * ((VIEW.height-y)//88)
            self.background.fill(ui.EDGE, (0,y,x+2,8))
            self.background.fill(ui.INK, (0,y,x,8))

    def set_options(self, options: list[str]) -> None:
        if options != self.options:
            self.options = options
            self.index = min(self.index, len(options) - 1)

    def move(self, delta: int) -> None:
        self.index = (self.index + delta) % len(self.options)

    @property
    def selected(self) -> str:
        return self.options[self.index]

    def handle_event(self, event) -> str | None:
        """Vrati vybranou polozku pri potvrzeni, jinak None."""
        if event.type != pygame.KEYDOWN:
            return None
        if keybinds.matches(event.key, "up"):
            self.move(-1)
            sfx.play("menu_move")
        elif keybinds.matches(event.key, "down"):
            self.move(1)
            sfx.play("menu_move")
        elif keybinds.matches(event.key, "confirm", "jump") or event.key == pygame.K_KP_ENTER:
            sfx.play("menu_select")
            return self.selected
        return None

    # --- Beh ---
    def update(self) -> None:
        self.time += 1

    def draw(self, surface: pygame.Surface) -> None:
        surface.blit(self.background, (0,0))
        x = self.left
        frame = (self.time//7)%6
        lantern = self.beacon.subsurface((frame*32,0,32,48))
        surface.blit(pygame.transform.scale(lantern,(96,144)), self.beacon_pos)
        for i in range(13):
            px = (VIEW.width//2 + (i*167+self.time//5) % (VIEW.width//2-8))
            py = (i*53-self.time//7) % VIEW.height
            surface.fill(ui.MINT if i%3 == 0 else (95,153,137), (px,py,2,2))
        ui.text(surface, TITLE, x, 108, 40)
        surface.fill(ui.MINT, (x,164,45,4))
        for i, label in enumerate(self.options):
            rect = pygame.Rect(x,218+i*52,322,44)
            tint = ui.focus(surface, rect, i == self.index)
            ui.text(surface, label, x+16,rect.centery,24,tint,"midleft")
            if i == self.index:
                ui.text(surface, ">", rect.right-16, rect.centery, 24, tint, "midright")
        ui.hints(surface, [(ui.key("confirm"), "Vybrat")], x, VIEW.height-55)

def preview() -> None:
    """Samostatny nahled menu bez zbytku hry."""
    pygame.init()
    screen = pygame.display.set_mode(VIEW.size)
    pygame.display.set_caption(f"{TITLE} - menu")
    clock = pygame.time.Clock()
    menu = MainMenu(["Nova hra", "Pokracovat", "Nastaveni", "Konec"])

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                running = False
            elif menu.handle_event(event) == "Konec":
                running = False
        menu.update()
        menu.draw(screen)
        pygame.display.flip()
        clock.tick(60)
    pygame.quit()


if __name__ == "__main__":
    preview()

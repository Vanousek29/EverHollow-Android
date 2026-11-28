"""Obrazovka nastaveni - video, audio a odchod ze hry.

Ovladani:
    sipky nahoru/dolu = vyber radku
    sipky vlevo/vpravo = zmena hodnoty
    enter = potvrzeni u tlacitek
    esc = zpet do menu (nastaveni se ulozi)
"""

import pygame

from src import field_ui as ui

from src import keybinds, sfx
from src.config import CONFIG, RESOLUTIONS
from src.view import VIEW

# vysledky, ktere obrazovka vraci do main.py
BACK = "back"
QUIT = "quit"
CONTROLS = "controls"
VIDEO_CHANGED = "video_changed"


class Row:
    """Jeden radek nastaveni. Sekce a mezery jsou taky radky, jen nevolitelne."""

    def __init__(self, kind: str, label: str = "", key: str = ""):
        self.kind = kind          # section | toggle | choice | slider | action
        self.label = label
        self.key = key

    @property
    def selectable(self) -> bool:
        return self.kind != "section"


def _build_rows() -> list[Row]:
    return [
        Row("section", "OBRAZ"),
        Row("toggle", "Režim", "fullscreen"),
        Row("choice", "Rozlišení", "scale_index"),
        Row("toggle", "VSync", "vsync"),
        Row("section", "ZVUK"),
        Row("slider", "Hlasitost", "master_volume"),
        Row("slider", "Hudba", "music_volume"),
        Row("slider", "Efekty", "sfx_volume"),
        Row("action", "Ovládání", CONTROLS),
        Row("action", "Zpět do menu", BACK),
        Row("action", "Ukončit hru", QUIT),
    ]


class OptionsScreen:
    def __init__(self):
        self.rows = _build_rows()
        self.index = next(i for i, row in enumerate(self.rows) if row.selectable)

        self.resize()

    def resize(self) -> None:
        """Postavi pozadi znovu pro aktualni sirku pohledu."""
        self.background = ui.field_background(VIEW.size)

    def set_back_label(self, label):
        next(row for row in self.rows if row.key == BACK).label = label

    # --- Ovladani ---
    def _move(self, delta: int) -> None:
        index = self.index
        for _ in range(len(self.rows)):
            index = (index + delta) % len(self.rows)
            if self.rows[index].selectable:
                self.index = index
                return

    def handle_event(self, event) -> str | None:
        if event.type != pygame.KEYDOWN:
            return None

        if keybinds.matches(event.key, "cancel"):
            sfx.play("menu_move")
            CONFIG.save()
            return BACK

        if keybinds.matches(event.key, "up"):
            self._move(-1)
            sfx.play("menu_move")
            return None
        if keybinds.matches(event.key, "down"):
            self._move(1)
            sfx.play("menu_move")
            return None

        row = self.rows[self.index]

        if keybinds.matches(event.key, "left"):
            return self._change(row, -1)
        if keybinds.matches(event.key, "right"):
            return self._change(row, 1)
        if keybinds.matches(event.key, "confirm", "jump") or event.key == pygame.K_KP_ENTER:
            if row.kind == "action":
                sfx.play("menu_select")
                CONFIG.save()
                return row.key
            return self._change(row, 1)
        return None

    def _change(self, row: Row, delta: int) -> str | None:
        if row.kind == "toggle":
            if row.key == "fullscreen":
                CONFIG.toggle_fullscreen()
            else:
                CONFIG.toggle_vsync()
            sfx.play("menu_select")
            return VIDEO_CHANGED
        if row.kind == "choice":
            CONFIG.cycle_scale(delta)
            sfx.play("menu_select")
            return VIDEO_CHANGED
        if row.kind == "slider":
            # krok po 5, at se da doladit i rychle projet
            CONFIG.nudge_volume(row.key, delta * 5)
            if pygame.mixer.get_init():
                pygame.mixer.music.set_volume(CONFIG.music_gain)   # hudba se prizpusobi hned, ne az po restartu
            sfx.play("menu_move")      # efekty: hned je slyset, jak hlasite jsou
            return None
        return None

    # --- Hodnoty ---
    def _value_text(self, row: Row) -> str:
        if row.key == "fullscreen":
            return "Celá obrazovka" if CONFIG.fullscreen else "Okno"
        if row.key == "vsync":
            return "Zapnuto" if CONFIG.vsync else "Vypnuto"
        if row.key == "scale_index":
            if CONFIG.fullscreen:
                return "podle plochy"
            width, height = RESOLUTIONS[CONFIG.scale_index]
            return f"{width}x{height}"
        if row.kind == "slider":
            return f"{getattr(CONFIG, row.key)}"
        return ""

    # --- Beh ---
    def update(self) -> None:
        pass

    def draw(self, surface: pygame.Surface) -> None:
        surface.blit(self.background, (0, 0))
        panel = ui.window(surface, "Nastavení", 820, 570)
        x, right = panel.x+26, panel.right-26
        cursor_y = panel.y+65
        for i, row in enumerate(self.rows):
            if row.kind == "section":
                ui.text(surface, row.label, x, cursor_y+4, 16, ui.MINT)
                cursor_y += 29
                continue
            if row.key == CONTROLS:
                cursor_y += 9
                surface.fill(ui.EDGE, (x,cursor_y-4,right-x,1))
            rect = pygame.Rect(x, cursor_y, right-x, 36)
            active = i == self.index
            tint = ui.focus(surface, rect, active)
            ui.text(surface, row.label, x+14, rect.centery, 16, tint, "midleft")
            if row.kind == "slider":
                value = getattr(CONFIG, row.key)
                meter = pygame.Rect(right-270, rect.centery-3, 152, 6)
                ui.meter(surface, meter, value, 100, ui.DEEP if active else ui.MINT)
                ui.text(surface, f"{value} %", right-16, rect.centery, 16, tint, "midright")
            elif row.kind == "action":
                ui.text(surface, ">", right-16, rect.centery, 16, tint, "midright")
            else:
                value = self._value_text(row)
                if active:
                    value = "<  " + value + "  >"
                ui.text(surface, value, right-16, rect.centery, 16, tint, "midright")
            cursor_y += 41
        ui.hints(surface, [(ui.key("left")+"/"+ui.key("right"), "Změnit"),
                           (ui.key("confirm"), "Vybrat"), (ui.key("cancel"), "Zpět")], x, panel.bottom-40)

def preview() -> None:
    """Samostatny nahled nastaveni."""
    pygame.init()
    screen = pygame.display.set_mode((VIEW.width, VIEW.height))
    pygame.display.set_caption("EverHollow - nastaveni")
    clock = pygame.time.Clock()
    screen_state = OptionsScreen()

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif screen_state.handle_event(event) in (BACK, QUIT):
                running = False
        screen_state.update()
        screen_state.draw(screen)
        pygame.display.flip()
        clock.tick(60)
    pygame.quit()


if __name__ == "__main__":
    preview()

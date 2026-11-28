"""Obrazovka ovládání - ukáže, co která klávesa dělá, a nechá to přebindovat.

Tohle je místo, kde se hráč dozví, jak se hra hraje. Postavy v levelech o
mechanikách nemluví, jenom žijí svůj příběh.

Ovládání obrazovky:
    šipky nahoru/dolů = výběr řádku
    šipky vlevo/vpravo = hlavní / záložní klávesa
    enter = nastavit klávesu (pak stiskni tu, kterou chceš)
    delete = vymazat záložní klávesu
    esc = zpět
"""

import pygame

from src import field_ui as ui

from src import keybinds, sfx
from src.view import VIEW

BACK = "back"

# Radky se musi vejit nad napovedu dole - s kazdou novou akci (dash, denik)
# se vyska radku a odsazeni shora trochu stahnou.

# co která akce znamená ve hře - krátká nápověda pod seznamem
HINTS = {
    "left": "Chůze doleva. V menu posun vlevo.",
    "right": "Chůze doprava. V menu posun vpravo.",
    "up": "V menu výběr nahoru, v souboji pohyb duše.",
    "down": "V menu výběr dolů, v souboji pohyb duše.",
    "jump": "Skok. Druhý rychlý stisk ve vzduchu aktivuje glide.",
    "attack": "Sekne mečem - truhly, zdi, klece. Ve vzduchu se šipkou dolů sekne pod sebe.",
    "dash": "Krátký rychlý skluz dopředu. Odemkne se po bossovi 1. aktu.",
    "interact": "Mluví s postavou, přehodí páku, vejde do brány.",
    "item": "Otevře batoh - předměty, staty a co s nimi.",
    "journal": "Deník: znovu přečte kamenné desky, na které jsi narazil.",
    "confirm": "Potvrzení v menu a posun textu v dialogu.",
    "cancel": "Ve hře pauza, v menu krok zpět.",
}


class Row:
    def __init__(self, kind: str, action: str = "", label: str = ""):
        self.kind = kind            # bind | action
        self.action = action
        self.label = label


def _build_rows() -> list[Row]:
    rows = [
        Row("bind", action, keybinds.LABELS[action])
        for action in keybinds.ORDER
    ]
    rows.append(Row("action", "reset", "Obnovit výchozí ovládání"))
    rows.append(Row("action", BACK, "Zpět"))
    return rows


class ControlsScreen:
    def __init__(self):
        self.rows = _build_rows()
        self.index = 0
        self.slot = 0
        self.capturing = False      # čeká se na stisk klávesy
        self.message = ""

        self.resize()

    def resize(self) -> None:
        self.background = ui.field_background(VIEW.size)

    @property
    def row(self) -> Row:
        return self.rows[self.index]

    # --- vstup -----------------------------------------------------------
    def handle_event(self, event) -> str | None:
        if event.type != pygame.KEYDOWN:
            return None

        # čekání na novou klávesu - bere se syrový stisk, ne akce
        if self.capturing:
            self._capture(event.key)
            return None

        if keybinds.matches(event.key, "cancel"):
            keybinds.save()
            return BACK
        if keybinds.matches(event.key, "up"):
            self.index = (self.index - 1) % len(self.rows)
            sfx.play("menu_move")
            self.message = ""
            return None
        if keybinds.matches(event.key, "down"):
            self.index = (self.index + 1) % len(self.rows)
            sfx.play("menu_move")
            self.message = ""
            return None
        if keybinds.matches(event.key, "left"):
            self.slot = 0
            sfx.play("menu_move")
            return None
        if keybinds.matches(event.key, "right"):
            self.slot = keybinds.SLOTS - 1
            sfx.play("menu_move")
            return None

        row = self.row
        if keybinds.matches(event.key, "confirm", "jump", "interact"):
            if row.kind == "action":
                sfx.play("menu_select")
                if row.action == BACK:
                    keybinds.save()
                    return BACK
                keybinds.reset()
                self.message = "Ovládání je zpátky na výchozích klávesách."
                return None
            self.capturing = True
            sfx.play("menu_select")
            self.message = ""
            return None

        if event.key == pygame.K_DELETE and row.kind == "bind":
            before = keybinds.slots(row.action)[self.slot]
            keybinds.clear(row.action, self.slot)
            if before is not None and keybinds.slots(row.action)[self.slot] is not None:
                self.message = "Poslední klávesu akce smazat nejde."
            return None
        return None

    def _capture(self, key: int) -> None:
        """Přiřadí stisknutou klávesu vybranému slotu."""
        self.capturing = False
        if key == pygame.K_ESCAPE:
            self.message = "Zrušeno, klávesa zůstala."
            return
        if key in keybinds.FORBIDDEN:
            self.message = "Tuhle klávesu si hra nechává pro sebe."
            sfx.play("deny")
            return

        row = self.row
        taken = keybinds.conflicts(row.action, key)
        if not keybinds.assign(row.action, self.slot, key):
            self.message = "Tuhle klávesu použít nejde."
            sfx.play("deny")
            return
        name = keybinds.key_label(key)
        sfx.play("menu_select")
        if taken:
            others = ", ".join(keybinds.LABELS[action].lower() for action in taken)
            self.message = f"{name} nastaveno. Pozor, používá se i pro: {others}."
        else:
            self.message = f"{name} nastaveno."

    # --- běh -------------------------------------------------------------
    def update(self) -> None:
        pass

    def draw(self, surface: pygame.Surface) -> None:
        surface.blit(self.background, (0,0))
        panel = ui.window(surface, "Ovládání", 860, 612)
        x, right = panel.x+26, panel.right-26
        cell_w = 151
        for slot, heading in enumerate(("HLAVNÍ", "ZÁLOŽNÍ")):
            ui.text(surface, heading, right-(2-slot)*cell_w+cell_w//2, panel.y+66, 16, ui.MINT, "midtop")
        y = panel.y+90
        for i, row in enumerate(self.rows):
            active = i == self.index
            rect = pygame.Rect(x,y,right-x,26)
            if row.kind == "bind":
                if active:
                    ui.box(surface, rect, ui.ROW, ui.EDGE)
                ui.text(surface, row.label, x+9, rect.centery, 16, ui.PAPER if active else ui.MUTED, "midleft")
                for slot, code in enumerate(keybinds.slots(row.action)):
                    cell = pygame.Rect(right-(2-slot)*cell_w+3, y, cell_w-6, 26)
                    editing = active and self.slot == slot
                    tint = ui.focus(surface, cell, editing)
                    label = "Stiskni klávesu" if editing and self.capturing else keybinds.key_label(code)
                    ui.text(surface, label, *cell.center, 16, tint, "center")
            else:
                tint = ui.focus(surface, rect, active)
                ui.text(surface, row.label, x+10, rect.centery, 16, tint, "midleft")
            y += 30
        note = self.message or HINTS.get(self.row.action, "")
        ui.paragraph(surface, note, x, y+8, right-x, ui.MUTED, 20)
        ui.hints(surface, [(ui.key("confirm"), "Nastavit"), ("DEL", "Smazat"), (ui.key("cancel"), "Zpět")], x, panel.bottom-39)

def preview() -> None:
    """Samostatný náhled obrazovky ovládání."""
    pygame.init()
    screen = pygame.display.set_mode(VIEW.size)
    pygame.display.set_caption("EverHollow - ovládání")
    clock = pygame.time.Clock()
    controls = ControlsScreen()

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif controls.handle_event(event) == BACK:
                running = False
        controls.update()
        controls.draw(screen)
        pygame.display.flip()
        clock.tick(60)
    pygame.quit()


if __name__ == "__main__":
    preview()

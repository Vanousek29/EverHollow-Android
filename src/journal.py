"""Denik - prectene kamenne desky, aby se daly precist znovu.

Otevira se akci `journal` (prebindovatelna jako vsechno ostatni) a je to
okno pres hru, stejne jako batoh. Vlevo seznam desek rozdeleny po aktech,
vpravo text te vybrane.

Co hrac jeste nenasel, tu neni videt vubec - ani kolik toho chybi. Desky se
maji najit ve svete, ne vycist ze seznamu. Texty jsou v src/lore.py.

Ovladani (vsechno pres akce):
    nahoru / dolu     vyber desky
    zpet / denik      zavre
"""

import pygame

from src import field_ui as ui

from src import keybinds, lore, sfx

VISIBLE = 11            # kolik radku seznamu se vejde nad napovedu


class Journal:
    """Otevreny denik. `finished` rekne hre, ze se ma zavrit."""

    def __init__(self, inventory):
        self.inventory = inventory
        self.finished = False
        self.selected = 0
        self.scroll = 0
        # Radky seznamu: ("act", cislo) nebo ("tablet", deska). Nadpisy aktu
        # se nedaji vybrat, prochazi se jen desky.
        self.rows: list[tuple[str, object]] = []
        for act, tablets in lore.by_act(self.inventory.lore):
            self.rows.append(("act", act))
            for tablet in tablets:
                self.rows.append(("tablet", tablet))
        self.picks = [i for i, (kind, _what) in enumerate(self.rows) if kind == "tablet"]

    # --- stav ---
    @property
    def count(self) -> int:
        return len(self.picks)

    @property
    def current(self) -> lore.Tablet | None:
        if not self.picks:
            return None
        row = self.rows[self.picks[min(self.selected, self.count - 1)]]
        return row[1]

    def _follow(self) -> None:
        """Posune vypis tak, aby vybrana deska byla videt."""
        if not self.picks:
            return
        index = self.picks[self.selected]
        if index < self.scroll + 1:
            self.scroll = max(0, index - 1)
        elif index >= self.scroll + VISIBLE:
            self.scroll = index - VISIBLE + 1

    # --- vstup ---
    def handle_event(self, event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        if keybinds.matches(event.key, "cancel", "journal"):
            self.finished = True
            return
        if not self.picks:
            if keybinds.matches(event.key, "confirm", "interact", "jump", "attack"):
                self.finished = True
            return
        if keybinds.matches(event.key, "up"):
            self.selected = (self.selected - 1) % self.count
            self._follow()
            sfx.play("menu_move")
        elif keybinds.matches(event.key, "down"):
            self.selected = (self.selected + 1) % self.count
            self._follow()
            sfx.play("menu_move")

    def update(self) -> None:
        pass

    # --- kresleni ---
    def draw(self, surface: pygame.Surface) -> None:
        panel = ui.window(surface, "Deník", 880, 520)
        x, y, right = panel.x+26, panel.y, panel.right-26
        ui.text(surface, f"Přečtené desky: {self.count}", right, y+36, 16, ui.MUTED, "midright")
        if not self.picks:
            ui.text(surface, "První zápis tě teprve čeká.", x, y+103, 24)
            ui.paragraph(surface, f"U kamenné desky stiskni {ui.key('interact')}. Její text pak najdeš tady.", x, y+151, panel.width-52, ui.MUTED)
        else:
            split = x+284
            surface.fill(ui.EDGE, (split, y+78, 1, 364))
            chosen = self.picks[self.selected]
            for offset, (kind, entry) in enumerate(self.rows[self.scroll:self.scroll+VISIBLE]):
                ry = y+80+offset*32
                if kind == "act":
                    ui.text(surface, f"AKT {entry}", x+6, ry+6, 16, ui.MINT)
                else:
                    rect = pygame.Rect(x,ry,split-x-12,30)
                    tint = ui.focus(surface, rect, self.scroll+offset == chosen)
                    ui.text(surface, entry.title, x+9, rect.centery, 16, tint, "midleft")
            tablet = self.current
            tx = split+22
            ui.text(surface, f"Akt {tablet.act}  /  Úroveň {tablet.level}", tx, y+83, 16, ui.MINT)
            ty = ui.paragraph(surface, tablet.title, tx, y+120, right-tx)
            for line in tablet.lines:
                ty = ui.paragraph(surface, line, tx, ty+11, right-tx, ui.MUTED)
        ui.hints(surface, [(ui.key("cancel"), "Zavřít")], x, panel.bottom-38)


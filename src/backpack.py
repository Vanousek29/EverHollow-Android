"""Batoh ve stylu Undertale - okno pres hru, ne samostatna obrazovka.

V Undertale se inventar otevre z menu a u kazde veci se vybira, co s ni:
POUZIT / INFO / ZAHODIT. Tohle dela totez a k tomu vpravo ukazuje staty,
protoze nase hra ma navic nasazenou zbran a zbroj.

Ovladani (vsechno pres akce, takze prebindovani plati i tady):
    nahoru / dolu     vyber veci
    potvrdit          otevre nabidku, co s ni
    vlevo / vpravo    vyber akce
    zpet              o krok zpet, z prvni urovne zavre batoh

Stavy jsou dva: `LIST` (vybira se vec) a `ACTION` (vybira se, co s ni).
"""

import pygame

from src import field_ui as ui

from src import assets, keybinds, sfx, stats

LIST = "list"
ACTION = "action"

USE = "POUŽÍT"
INFO = "INFO"
DROP = "ZAHODIT"
ACTIONS = [USE, INFO, DROP]


class Backpack:
    """Otevreny batoh. `finished` rekne hre, ze se ma zavrit."""

    def __init__(self, inventory: stats.Inventory):
        self.inventory = inventory
        self.state = LIST
        self.selected = 0
        self.action = 0
        self.message = self._idle_message()
        self.finished = False

    # --- stav -----------------------------------------------------------
    @property
    def items(self) -> list[stats.ItemDef]:
        return [stats.ITEMS[key] for key in self.inventory.bag]

    @property
    def current(self) -> stats.ItemDef | None:
        items = self.items
        if not items:
            return None
        return items[min(self.selected, len(items) - 1)]

    def _idle_message(self) -> str:
        """Co se pise dole, kdyz se zrovna nic nestalo.

        Seznam nahore drzi jen jmena (jako v Undertale), aby se dlouhy nazev
        nepral s cislem. K cemu vec je, se pise sem - a INFO pak prida to,
        co si o ni hra mysli.
        """
        if not self.inventory.bag:
            return "Batoh je prázdný. Aspoň je lehký."
        item = self.current
        if item is None:
            return "Co s tím?"
        effect = {
            "heal": f"vypít, +{item.power} HP",
            "weapon": f"nasadit, +{item.power} ÚTOK",
            "armor": f"nasadit, +{item.power} OBRANA",
        }[item.kind]
        return f"{item.name} - {effect}."

    def _clamp(self) -> None:
        count = len(self.inventory.bag)
        if count == 0:
            self.selected = 0
            self.state = LIST
        else:
            self.selected = max(0, min(self.selected, count - 1))

    # --- vstup ----------------------------------------------------------
    def handle_event(self, event) -> None:
        if event.type != pygame.KEYDOWN:
            return

        if keybinds.matches(event.key, "cancel", "item"):
            if self.state == ACTION:
                self.state = LIST
                self.message = self._idle_message()
            else:
                self.finished = True
            return

        if self.state == LIST:
            self._list_key(event.key)
        else:
            self._action_key(event.key)

    def _list_key(self, key) -> None:
        count = len(self.inventory.bag)
        if count == 0:
            if keybinds.matches(key, "confirm", "interact", "jump", "attack"):
                self.finished = True
            return
        if keybinds.matches(key, "up"):
            self.selected = (self.selected - 1) % count
            sfx.play("menu_move")
            self.message = self._idle_message()
        elif keybinds.matches(key, "down"):
            self.selected = (self.selected + 1) % count
            sfx.play("menu_move")
            self.message = self._idle_message()
        elif keybinds.matches(key, "confirm", "interact", "jump", "attack"):
            self.state = ACTION
            self.action = 0
            sfx.play("menu_select")

    def _action_key(self, key) -> None:
        if keybinds.matches(key, "left"):
            self.action = (self.action - 1) % len(ACTIONS)
            sfx.play("menu_move")
        elif keybinds.matches(key, "right"):
            self.action = (self.action + 1) % len(ACTIONS)
            sfx.play("menu_move")
        elif keybinds.matches(key, "confirm", "interact", "jump", "attack"):
            self._do(ACTIONS[self.action])

    def _do(self, what: str) -> None:
        item = self.current
        if item is None:
            return

        if what == INFO:
            # prohlidka veci batoh nemeni, takze se zustava v nabidce
            self.message = f"{item.name} - {item.flavor}"
            sfx.play("menu_select")
            return

        if what == USE:
            if item.kind == "heal" and self.inventory.hp >= self.inventory.max_hp:
                self.message = "Zdraví je plné. Škoda to vypít nazmar."
                sfx.play("deny")
                return
            self.message = self.inventory.use_item(self.selected)
            assets.play("buy" if item.kind != "heal" else "coin", 0.35)
        else:
            self.message = self.inventory.drop_item(self.selected)
            sfx.play("menu_select")

        self._clamp()
        self.state = LIST
        if not self.inventory.bag:
            self.message += "  Batoh je prázdný."

    def update(self) -> None:
        pass

    # --- kresleni -------------------------------------------------------
    def draw(self, surface: pygame.Surface) -> None:
        panel = ui.window(surface, "Batoh", 860, 534)
        x, right = panel.x+26, panel.right-26
        y = panel.y
        inv = self.inventory
        ui.text(surface, f"{len(inv.bag)} / {stats.BAG_SIZE} míst", right, y+35, 16, ui.MUTED, "midright")
        split = x + 430
        surface.fill(ui.EDGE, (split, y+78, 1, 301))
        ui.text(surface, "PŘEDMĚTY", x, y+75, 16, ui.MINT)
        for i, item in enumerate(self.items):
            rect = pygame.Rect(x, y+102+i*33, 409, 30)
            selected = i == self.selected
            tint = ui.focus(surface, rect, selected)
            ui.item_icon(surface, item.sprite, pygame.Rect(rect.x+10, rect.y+3, 24, 24))
            ui.text(surface, item.name, rect.x+46, rect.centery, 16, tint, "midleft")
            if selected:
                ui.text(surface, ">", rect.right-12, rect.centery, 16, tint, "midright")
        if not self.items:
            ui.text(surface, "Zatím tu nic není.", x, y+114, 16, ui.MUTED)
        sx = split+23
        ui.text(surface, "ROSE", sx, y+75, 16, ui.MINT)
        ui.text(surface, f"Úroveň {inv.level}", right, y+75, 16, ui.PAPER, "topright")
        for i, (name, value) in enumerate((
            ("Zdraví", f"{inv.hp} / {inv.max_hp}"), ("Útok", inv.atk), ("Obrana", inv.defense),
            ("Zkušenosti", f"{inv.exp} / {stats.exp_for_level(inv.level)}"), ("Mince", inv.coins)
        )):
            row_y = y+109+i*26
            ui.text(surface, name, sx, row_y, 16, ui.MUTED)
            ui.text(surface, value, right, row_y, 16, ui.PAPER, "topright")
        surface.fill(ui.EDGE, (sx, y+247, right-sx, 1))
        for i, (name, gear, empty) in enumerate((("Zbraň", inv.weapon, "Holé ruce"), ("Zbroj", inv.armor, "Bez zbroje"))):
            row_y = y+259+i*51
            ui.text(surface, name, sx, row_y, 16, ui.MUTED)
            ui.text(surface, stats.ITEMS[gear].name if gear else empty, sx, row_y+20, 16)
        surface.fill(ui.EDGE, (x, y+382, right-x, 1))
        if self.items:
            label = "Použít" if self.current.kind == "heal" else "Nasadit"
            for i, name in enumerate((label, "Informace", "Zahodit")):
                rect = pygame.Rect(x+i*141, y+394, 132, 32)
                tint = ui.focus(surface, rect, self.state == ACTION and self.action == i)
                ui.text(surface, name, *rect.center, 16, tint, "center")
        ui.paragraph(surface, self.message, x, y+439, right-x)
        ui.hints(surface, [(ui.key("confirm"), "Vybrat"), (ui.key("cancel"), "Zpět")], x, panel.bottom-39)


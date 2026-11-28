"""Obchod - otevre se rozhovorem s obchodnikem v market levelu.

Uz to neni samostatna obrazovka, ale okno pres hru. Zbozi se bere z
`stats.SHOP_STOCK` podle aktu, ceny z katalogu predmetu.

Kdo pustil tvorecky z klecí (src/rescue.py), ma u obchodnika slevu a navic
zbozi, ktere by v tomhle aktu normalne nemel. Puvodni cena se u slevneneho
zbozi porad pise - at je videt, co hrac uhral.
"""

import pygame

from src import field_ui as ui

from src import assets, keybinds, rescue, sfx, stats

# stary nazev, na ktery odkazuje zbytek hry
Inventory = stats.Inventory


class Shop:
    def __init__(self, inventory: stats.Inventory, act: int):
        self.inventory = inventory
        self.act = act
        self.rescued = inventory.rescued_count
        self.discount = rescue.discount(self.rescued)
        keys = list(stats.SHOP_STOCK.get(act, stats.SHOP_STOCK[1]))
        # odemcene zbozi se pripoji na konec, krome toho, co uz tu stoji
        keys += [key for key in rescue.unlocked(self.rescued) if key not in keys]
        self.stock = [stats.ITEMS[key] for key in keys]
        self.selected = 0
        self.message = self._greeting()
        self.finished = False

    def _greeting(self) -> str:
        if self.discount:
            return (f"\"Tvorečci o tobě mluví. Máš {self.discount} % dolů. "
                    f"Nerozmazluj se.\"")
        return "Vyber si. Nebo nevybírej. Coiny stejně nikomu nechybí."

    def price(self, item: stats.ItemDef) -> int:
        """Cena, kterou hrac opravdu zaplatí."""
        return rescue.price_of(item, self.rescued)

    def handle_event(self, event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        if keybinds.matches(event.key, "up"):
            self.selected = (self.selected - 1) % (len(self.stock) + 1)
            sfx.play("menu_move")
        elif keybinds.matches(event.key, "down"):
            self.selected = (self.selected + 1) % (len(self.stock) + 1)
            sfx.play("menu_move")
        elif keybinds.matches(event.key, "confirm", "interact", "jump"):
            if self.selected == len(self.stock):
                self.finished = True
            else:
                self._buy(self.stock[self.selected])
        elif keybinds.matches(event.key, "cancel", "attack"):
            self.finished = True

    def _buy(self, item: stats.ItemDef) -> None:
        inv = self.inventory
        cost = self.price(item)
        if inv.coins < cost:
            self.message = "Málo coinů. Vrať se, až budeš mít. Nebo nevracej."
            sfx.play("deny")
        elif inv.buy(item.key, cost):
            if inv.is_equipped(item.key):
                stat = f"ÚTOK {inv.atk}" if item.kind == "weapon" else f"OBRANA {inv.defense}"
                self.message = f"{item.name} - nasazeno, {stat}. {item.flavor}"
            else:
                self.message = f"{item.name}. {item.flavor}"
            assets.play("buy", 0.4)
        else:
            self.message = "Batoh je plný. Něco vyhoď. Nebo sněz."
            sfx.play("deny")

    def update(self) -> None:
        pass

    def draw(self, surface: pygame.Surface) -> None:
        panel = ui.window(surface, "Obchod", 860, 532)
        x, y, right = panel.x+26, panel.y, panel.right-26
        inv = self.inventory
        ui.text(surface, f"Mince {inv.coins}   Batoh {len(inv.bag)}/{stats.BAG_SIZE}", right, y+34, 16, ui.MUTED, "midright")
        ui.text(surface, "ZBOŽÍ", x, y+72, 16, ui.MINT)
        ui.text(surface, "ÚČINEK", x+385, y+72, 16, ui.MINT)
        ui.text(surface, "CENA", right-10, y+72, 16, ui.MINT, "topright")
        step = 32 if len(self.stock) > 6 else 38
        ry = y+100
        for i, item in enumerate(self.stock):
            rect = pygame.Rect(x, ry, right-x, step-4)
            active = i == self.selected
            tint = ui.focus(surface, rect, active)
            ui.item_icon(surface, item.sprite, pygame.Rect(x+10,ry+3,26,26))
            ui.text(surface, item.name, x+52, rect.centery, 16, tint, "midleft")
            stat = {"heal": "HP", "weapon": "útok", "armor": "obrana"}[item.kind]
            effect = f"+{item.power} {stat}"
            if inv.is_equipped(item.key):
                effect += " (nosíš)"
            ui.text(surface, effect, x+385, rect.centery, 16, tint, "midleft")
            cost = self.price(item)
            money_color = tint if active or inv.coins >= cost else ui.ROSE
            value = ui.text(surface, cost, right-12, rect.centery, 16, money_color, "midright")
            if cost != item.price:
                old = ui.text(surface, item.price, value.left-15, rect.centery, 16, tint if active else ui.MUTED, "midright")
                pygame.draw.line(surface, tint, old.midleft, old.midright, 2)
            ry += step
        rect = pygame.Rect(x, ry+3, 150, 32)
        tint = ui.focus(surface, rect, self.selected == len(self.stock))
        ui.text(surface, "Odejít", *rect.center, 16, tint, "center")
        surface.fill(ui.EDGE, (x, y+379, right-x, 1))
        ui.paragraph(surface, self.message, x, y+393, right-x)
        info = f"Útok {inv.atk}   Obrana {inv.defense}"
        if self.discount:
            info += f"   Sleva {self.discount} %"
        ui.text(surface, info, x, y+452, 16, ui.MUTED)
        ui.hints(surface, [(ui.key("confirm"), "Vybrat"), (ui.key("cancel"), "Odejít")], x, panel.bottom-39)


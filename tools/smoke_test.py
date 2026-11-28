"""Rychla kontrola bez okna: nacte vsechny levely a odsimuluje par sekund hry.

Spusteni:  python tools/smoke_test.py
Nesahat na to jako na plnohodnotne testy - jde jen o to, ze nic nespadne
a ze kazdy level ma spawn, klic a dvere.
"""

import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

from src import level as level_module  # noqa: E402
from src import stats  # noqa: E402
from src.player import Player  # noqa: E402
from src.settings import is_boss_level, is_market_level  # noqa: E402

Inventory = stats.Inventory

FAILURES: list[str] = []


def check(condition: bool, message: str) -> None:
    if not condition:
        FAILURES.append(message)


def main() -> int:
    pygame.init()
    pygame.display.set_mode((320, 240))
    surface = pygame.Surface((960, 640))

    index = 1
    while True:
        level = level_module.load_level(index)
        if level is None:
            break

        inventory = Inventory()
        player = Player(*level.player_spawn, inventory=inventory)
        if is_boss_level(index):
            check(level.boss_spawn is not None, f"level {index}: boss level bez 'B'")
        elif is_market_level(index):
            check(level.is_market, f"level {index}: trh bez obchodnika 'M'")
            check(len(level.npcs) >= 2, f"level {index}: na trhu je malo postav")
        else:
            check(len(level.keys) >= 1, f"level {index}: chybi klic 'K'")

        check(level.door is not None, f"level {index}: chybi dvere 'D'")
        # v kazdem levelu je kam ulozit (Undertale) a kde se po padu objevit
        check(len(level.stars) >= 1, f"level {index}: chybi ukladaci hvezda 'S'")
        check(level.total_chests > 0, f"level {index}: zadna truhla - nejsou coiny")

        # truhla musi stat na pevnem bloku nebo na pruchozim prkne, jinak visi
        # ve vzduchu (truhla na prknech je zamerna odbocka - skace se k ni zespodu)
        supports = level.solid_rects + [plank.rect for plank in level.oneways]
        for chest in level.chests:
            under = pygame.Rect(chest.rect.x, chest.rect.bottom, chest.rect.width, 4)
            check(
                any(under.colliderect(tile) for tile in supports),
                f"level {index}: truhla na {chest.rect.topleft} nema pod sebou zem",
            )

        # hrac nesmi startovat zaseknuty ve zdi
        check(
            not any(player.rect.colliderect(tile) for tile in level.solid_rects),
            f"level {index}: spawn hrace je uvnitr bloku",
        )

        # 600 snimku simulace s drzenym pohybem doprava a obcasnym skokem
        for frame in range(600):
            if frame % 45 == 0:
                player.press_jump()
            if frame % 45 == 20:
                player.release_jump()
            if frame % 30 == 0:
                player.press_attack()
            player.vx = 3.0
            player.facing = 1
            player.update(level)
            level.update(player)
            if player.dead:
                player.hp = player.max_hp
                player.dead = False
                player.respawn()

        level.draw(surface, player)
        player.draw(surface, level.camera)

        broken = sum(1 for wall in level.walls if wall.broken)
        opened = sum(1 for chest in level.chests if chest.opened)
        golden = sum(1 for chest in level.chests if chest.golden)
        print(f"OK  level {index:>2}  '{level.name}'  {level.pixel_width}x{level.pixel_height}px  "
              f"truhly={len(level.chests)} (z toho zlate {golden})  "
              f"coinu v nich={level.total_coins}  zdi={len(level.walls)}  "
              f"[simulace: otevreno {opened}, rozbito {broken}]")
        index += 1

    # dohratelnost - proti skutecne fyzice hry, ne od oka
    from tools import reachability

    index = 1
    while True:
        level = level_module.load_level(index)
        if level is None:
            break
        for problem in reachability.check(level):
            FAILURES.append(f"level {index}: {problem}")
        index += 1
    print("OK  dohratelnost vsech levelu overena")

    # nic nesmi viset nad zemi - lampy, dvere, postavy, ostruvky
    from tools import grounding

    for index in range(1, 100):
        level = level_module.load_level(index)
        if level is None:
            break
        for problem in grounding.check_level(level, Player):
            FAILURES.append(f"level {index}: {problem}")
    for problem in grounding.check_level(level_module.load_training(), Player):
        FAILURES.append(f"cviciste: {problem}")
    print("OK  nic nelevituje")

    # obchod a predmety
    inventory = Inventory()
    inventory.coins = 500
    for act, names in stats.SHOP_STOCK.items():
        for name in names:
            check(name in stats.ITEMS, f"obchod akt {act}: neznamy predmet {name}")
    for name, item in stats.ITEMS.items():
        inventory.bag.clear()
        inventory.weapon = inventory.armor = 0
        check(inventory.buy(name), f"obchod: nelze koupit {name} ({item.price} c)")
    inventory.bag = ["berry"]
    inventory.hp = 1
    check(inventory.use_item(0) and inventory.hp == 1 + stats.ITEMS["berry"].power,
          "predmet: bobule nelecí")
    print(f"OK  obchod a predmety  zbylo coinu: {inventory.coins}")

    # cviciste: oblouk tam i zpet a socha kazdeho bosse
    training = level_module.load_training()
    check(training.passage is not None and training.passage.char == ">",
          "cviciste: chybi oblouk zpatky (>)")
    acts = sorted(statue.act for statue in training.statues)
    check(acts == [1, 2, 3], f"cviciste: sochy bossu {acts}, cekano [1, 2, 3]")
    first = level_module.load_level(1)
    check(first.passage is not None and first.passage.char == "<",
          "level 1: chybi oblouk na cviciste (<)")
    print(f"OK  cviciste  sochy {acts}")

    pygame.quit()

    if FAILURES:
        print("\nPROBLEMY:")
        for failure in FAILURES:
            print(f"  - {failure}")
        return 1
    print("\nVse v poradku.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

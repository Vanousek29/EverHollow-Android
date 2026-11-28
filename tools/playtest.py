"""Zmeri, jestli jde liana chytit a preletet i rukama, ne jen teoreticky.

tools/reachability.py dokazuje, ze cesta existuje - hrace si ale na lianu
postavi. Tenhle nastroj hraje jako clovek: rozbehne se po rimse, skoci v
ruznych chvilich, zkusi se chytit, chvili se houpe a pusti se. Z toho vyjde,
v kolika procentech pokusu to vyslo.

Diky tomu se chytlo, ze puvodni kratka liana sla chytit jen v 16 % skoku,
i kdyz kontrola dohratelnosti level povazovala za v poradku.

Spusteni:  python tools/playtest.py
"""

import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

from src import level as level_module  # noqa: E402
from src.market import Inventory  # noqa: E402
from src.player import Player  # noqa: E402
from src.settings import TILE_SIZE  # noqa: E402

# pod tyhle hranice by se uz hralo spatne
MIN_CATCH = 60      # procent skoku, pri kterych se liana chyti
MIN_WINDOW = 12     # snimku v rade, kdy pusteni doleti na druhou stranu

JUMP_TIMES = range(0, 30, 2)
JUMP_HOLDS = (8, 16, 200)
# Kdy se hrac z liany pusti. Musi to pokryt cely kmit (asi 100 snimku).
#
# Drive se pocital podil vsech pokusu, ktere doleti. To ale merilo neco
# jineho, nez co hrac citi: liana je kyvadlo, takze pusteni vyjde jen ve
# spravne pulce kmitu a druha pulka se pocitala jako neuspech. Podstatne je,
# jestli je okno na pusteni souvisle a dost siroke, aby se do nej dalo
# okem trefit - to merime ted.
SWING_TIMES = tuple(range(8, 140, 2))


class Keys:
    """Napodobuje pygame.key.get_pressed() - hrac drzi jeden smer."""

    def __init__(self, direction: int = 0):
        self.direction = direction

    def __getitem__(self, key) -> bool:
        if key in (pygame.K_RIGHT, pygame.K_d):
            return self.direction > 0
        if key in (pygame.K_LEFT, pygame.K_a):
            return self.direction < 0
        return False


def launch_spot(level, vine) -> tuple[int, int] | None:
    """Najde hranu rimsy, ze ktere se na lianu skace - nejblizsi vlevo od ni."""
    anchor_col = vine.anchor[0] // TILE_SIZE
    best = None
    for rect, grass, _hang in level.tiles:
        if not grass:
            continue
        col = rect.x // TILE_SIZE
        if col >= anchor_col:
            continue
        # hrana = nad ni volno a vpravo od ni uz zadna zem
        right_solid = any(
            other.x == rect.x + TILE_SIZE and other.y == rect.y
            for other, _g, _h in level.tiles
        )
        if right_solid:
            continue
        if best is None or col > best[0]:
            best = (col, rect.y // TILE_SIZE)
    return best


def attempt(level, vine_index, spot, jump_at, hold, swing_for) -> str:
    """Jeden pokus. Level se necte znovu - jen se liana vrati do klidu,
    jinak by se na kazdy pokus znovu pekl teren a test by trval minuty."""
    # vsechny liany do klidu - i ta, na ktere minuly pokus skoncil
    for other in level.vines:
        other.reset()
    player = Player(*level.player_spawn, inventory=Inventory())

    col, row = spot
    player.rect.centerx = col * TILE_SIZE + TILE_SIZE // 2
    player.rect.bottom = row * TILE_SIZE
    for _ in range(90):
        player.handle_input(Keys(0))
        player.update(level)
        level.update(player)
        if player.on_ground:
            break
    if not player.on_ground:
        return "nestoji"

    # cil = prvni zem vpravo od kotvy v radku rimsy, ze ktere se skace
    vine = level.vines[vine_index]
    anchor_col = vine.anchor[0] // TILE_SIZE
    target_col = anchor_col + 6
    for probe in range(anchor_col + 1, len(level.rows[0])):
        if level.rows[row][probe] == "#":
            target_col = probe
            break
    grabbed_at = None
    for frame in range(320):
        if frame == jump_at:
            player.press_jump()
        if frame == jump_at + hold:
            player.release_jump()
        if player.vine is not None:
            if grabbed_at is None:
                grabbed_at = frame
            elif frame - grabbed_at >= swing_for:
                player.press_jump()

        player.handle_input(Keys(1))
        player.update(level)
        level.update(player)

        if grabbed_at is not None and player.vine is None and player.on_ground:
            return "preletel" if player.rect.centerx // TILE_SIZE >= target_col else "spadl"
        if player.rect.top > level.pixel_height:
            return "spadl"
    return "chytil" if grabbed_at is not None else "minul"


def measure(level, vine_index, spot) -> tuple[int, int, int]:
    """Vraci (pokusu, chyceni, nejdelsi souvisle okno na pusteni ve snimcich)."""
    tries = catches = 0
    best_window = 0
    for jump_at in JUMP_TIMES:
        for hold in JUMP_HOLDS:
            run = 0
            previous = None
            for swing_for in SWING_TIMES:
                tries += 1
                result = attempt(level, vine_index, spot, jump_at, hold, swing_for)
                if result in ("preletel", "spadl", "chytil"):
                    catches += 1
                if result == "preletel":
                    # SWING_TIMES jde po dvou snimcich, okno se meri ve snimcich
                    step = 2 if previous is not None and swing_for - previous == 2 else 1
                    run += step if run else 1
                    best_window = max(best_window, run)
                    previous = swing_for
                else:
                    run = 0
                    previous = None
    return tries, catches, best_window


def main() -> int:
    pygame.init()
    pygame.display.set_mode((320, 240))

    failures = 0
    index = 1
    while True:
        path = level_module.level_path(index)
        if not os.path.isfile(path):
            if index > 10:
                break
            index += 1
            continue

        level = level_module.Level(path, index)
        for vine_index, vine in enumerate(level.vines):
            spot = launch_spot(level, vine)
            if spot is None:
                print(f"level {index}: k liane nevede zadna rimsa")
                failures += 1
                continue

            tries, catches, window = measure(level, vine_index, spot)
            catch_rate = 100 * catches / tries
            bad = catch_rate < MIN_CATCH or window < MIN_WINDOW
            mark = "!" if bad else " "
            print(
                f"{mark} level {index:>2}  liana z rimsy c{spot[0]}r{spot[1]}:  "
                f"chyceni {catch_rate:.0f} %   okno na pusteni {window} snimku "
                f"({window / 60:.2f} s)   (delka {vine.length // TILE_SIZE} dlazdic)"
            )
            if bad:
                failures += 1
        index += 1

    pygame.quit()
    print()
    if failures:
        print(f"Lian, ktere se spatne chytaji nebo nedoleti: {failures}")
        print(f"Cil je aspon {MIN_CATCH} % chyceni a okno {MIN_WINDOW} snimku.")
        return 1
    print("Vsechny liany jdou chytit i preletet.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

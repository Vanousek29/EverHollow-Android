"""Zmeri, jestli jde bossfight uhrat - a jak draze.

tools/reachability.py rika, jestli se level da dojit; tohle rika totez o
souboji. Odehraje cely souboj proti kazdemu bossovi: hrac utoci s danou
presnosti a v uhybaci fazi se vyhyba jednoduchou strategii - utika od
nejblizsi strely a jinak se drzi u stredu ramecku. Navic nereaguje kazdy
snimek, ale jednou za `REACTION` snimku, aby to bylo blizsi cloveku nez
robotovi.

Vypise, kolikrat z osmi pokusu souboj vyhral a kolik HP ho to stalo. Kdyz
simulace prohrava, hrac to bude mit jeste tezsi - tenhle "hrac" totiz vidi
polohu vsech strel presne a nikdy se neuklepne.

Diky tomu se chytlo, ze puvodni Korenar (90 HP, utok 8, dlouha uhybaci
faze) sel uhrat jen ve ctyrech pripadech z osmi a stal skoro cely zivot.

Spusteni:  python tools/boss_sim.py
"""

import math
import os
import random
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

from src import battle as battle_module  # noqa: E402
from src import stats  # noqa: E402

RUNS = 8            # kolik pokusu na kazdy souboj
REACTION = 10       # snimku, nez hrac zmeni smer (cim vic, tim horsi hrac)
ACCURACY = 0.75     # jak presne se trefuje do stredu ukazatele utoku
DANGER = 110        # na jakou vzdalenost uz hrac pred strelou utika
MIN_WINS = 6        # pod tim je souboj moc tezky
MAX_COST = 0.6      # a nad tim taky (podil zivotu, ktery souboj sebere)

# (akt, uroven hrace, zbran, popis) - takhle na bosse hrac realne prijde
SETUPS = [
    (1, 1, None, "akt 1, LV1, bez zbrane"),
    (1, 2, "nail", "akt 1, LV2 + rezavy hreb"),
    (2, 3, "nail", "akt 2, LV3 + rezavy hreb"),
    (2, 4, "ember", "akt 2, LV4 + cepel"),
    (3, 5, "ember", "akt 3, LV5 + cepel"),
    (3, 6, "relic", "akt 3, LV6 + kost svetce"),
]

# Nahodna setkani (src/encounters.py). Na ta hrac narazi nepripraveny a
# uprostred levelu, takze musi byt vyrazne snazsi nez boss - a hlavne se
# pred nimi da utect, coz simulace nezkousi.
ENCOUNTERS = [
    ("mirren", 1, None, "Mirren, LV1 bez zbrane"),
    ("mirren", 2, "nail", "Mirren, LV2 + rezavy hreb"),
    ("grimsby", 3, "nail", "Grimsby, LV3 + rezavy hreb"),
    ("grimsby", 4, "ember", "Grimsby, LV4 + cepel"),
    ("umbriel", 5, "ember", "Umbriel, LV5 + cepel"),
    ("umbriel", 6, "relic", "Umbriel, LV6 + kost svetce"),
]


class Keys:
    """Napodobuje pygame.key.get_pressed() podle rozhodnuti simulovaneho hrace."""

    def __init__(self):
        self.dx = 0
        self.dy = 0

    def __getitem__(self, key) -> bool:
        if key in (pygame.K_LEFT, pygame.K_a):
            return self.dx < 0
        if key in (pygame.K_RIGHT, pygame.K_d):
            return self.dx > 0
        if key in (pygame.K_UP, pygame.K_w):
            return self.dy < 0
        if key in (pygame.K_DOWN, pygame.K_s):
            return self.dy > 0
        return False


def _steer(fight, keys: Keys, rng: random.Random) -> None:
    """Rozhodne, kam se duse pohne."""
    soul = fight.soul
    box = fight.box
    closest, best = None, float("inf")
    for bullet in fight.bullets:
        distance = math.hypot(bullet.x - soul.centerx, bullet.y - soul.centery)
        if distance < best:
            closest, best = bullet, distance

    if closest is None or best > DANGER:
        # nic nehrozi - zpatky do stredu, odtud je kam uhnout
        keys.dx = (box.centerx > soul.centerx) - (box.centerx < soul.centerx)
        keys.dy = (box.centery > soul.centery) - (box.centery < soul.centery)
        return

    away_x = soul.centerx - closest.x
    away_y = soul.centery - closest.y
    keys.dx = 1 if away_x > 6 else (-1 if away_x < -6 else rng.choice((-1, 1)))
    keys.dy = 1 if away_y > 6 else (-1 if away_y < -6 else rng.choice((-1, 1)))

    # o stenu ramecku se neda opirat - tam uz neni kam uhnout
    if soul.centerx < box.left + 30:
        keys.dx = 1
    elif soul.centerx > box.right - 30:
        keys.dx = -1
    if soul.centery < box.top + 30:
        keys.dy = 1
    elif soul.centery > box.bottom - 30:
        keys.dy = -1


def dodge_phase(fight, keys: Keys, rng: random.Random) -> int:
    """Odehraje jednu uhybaci fazi. Vraci, kolik HP hrace stala."""
    before = fight.inventory.hp
    fight._start_dodge()

    original = pygame.key.get_pressed
    pygame.key.get_pressed = lambda: keys
    try:
        frame = 0
        while fight.state == battle_module.DODGE and fight.inventory.hp > 0:
            frame += 1
            if frame % REACTION == 0:
                _steer(fight, keys, rng)
            # Dokoncit i zmenseni arény; dokud probiha, samotny DODGE ceka.
            fight.update()
    finally:
        pygame.key.get_pressed = original
    return before - fight.inventory.hp


def fight_once(make, level: int, weapon: str | None, seed: int) -> dict:
    """Jeden cely souboj. `make(inventory)` postavi protivnika.

    Vraci vysledek a kolik HP souboj stal.
    """
    rng = random.Random(seed)
    random.seed(seed)          # vzory strel si losuji z globalniho random

    inventory = stats.Inventory()
    inventory.level = level
    inventory.weapon = weapon
    inventory.hp = inventory.max_hp
    max_hp = inventory.max_hp

    fight = make(inventory)
    keys = Keys()
    turns = 0
    damage = 0

    while fight.boss_hp > 0 and inventory.hp > 0 and turns < 40:
        turns += 1
        # utok: ukazatel se zastavi tim bliz stredu, cim presnejsi hrac je
        miss = (1.0 - ACCURACY) * rng.random()
        fight.bar_pos = 0.5 + rng.choice((-1, 1)) * miss * 0.5
        fight._strike()
        if fight.boss_hp <= 0:
            break
        damage += dodge_phase(fight, keys, rng)

    return {
        "won": fight.boss_hp <= 0 and inventory.hp > 0,
        "turns": turns,
        "damage": damage,
        "max_hp": max_hp,
    }


def main() -> int:
    pygame.init()
    pygame.display.set_mode((320, 240))

    print(f"Simulovany hrac: reaguje jednou za {REACTION} snimku, "
          f"presnost utoku {ACCURACY:.0%}")
    print()

    failures = 0
    rows = [
        (lambda inv, a=act: battle_module.boss_battle(a, inv), level, weapon, label)
        for act, level, weapon, label in SETUPS
    ]
    rows += [
        (lambda inv, k=key: battle_module.encounter_battle(k, inv), level, weapon, label)
        for key, level, weapon, label in ENCOUNTERS
    ]

    for make, level, weapon, label in rows:
        runs = [fight_once(make, level, weapon, seed) for seed in range(1, RUNS + 1)]
        wins = sum(1 for run in runs if run["won"])
        damage = sum(run["damage"] for run in runs) / len(runs)
        turns = sum(run["turns"] for run in runs) / len(runs)
        cost = damage / runs[0]["max_hp"]

        bad = wins < MIN_WINS or cost > MAX_COST
        mark = "!" if bad else " "
        print(
            f"{mark} {label:<30} vyhra {wins}/{RUNS}   kol {turns:.1f}   "
            f"stalo {damage:.1f} z {runs[0]['max_hp']} HP ({cost:.0%})"
        )
        if bad:
            failures += 1

    print()
    mercy = {act: battle_module.BOSS_DATA[act]["mercy_after"] for act in (1, 2, 3)}
    print(f"Na milost staci akci: {mercy}  (kdo nechce bojovat, ma i tuhle cestu)")

    pygame.quit()
    if failures:
        print(f"\nPrilis tezkych souboju: {failures}")
        print(f"Cil je aspon {MIN_WINS}/{RUNS} vyher a nejvys {MAX_COST:.0%} zivotu.")
        return 1
    print("\nVsechny souboje jdou uhrat.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

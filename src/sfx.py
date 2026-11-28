"""Kratke zvukove efekty. Hlasitost se ridi nastavenim ze hry (Hlasitost x Efekty).

Zvuky se hledaji v assets/sounds/battle, world a encounter jako
<jmeno>.wav (nebo .ogg). Chybi-li soubor, hra nespadne, jen se jednou vypise
radek s [sfx], proc zvuk nehraje.

Konecna hlasitost = BASE * RELATIVE[zvuk] * CONFIG.sfx_gain. BASE urcuje, jak
hlasite jsou tyhle efekty oproti zvukum z assets.play; RELATIVE doladi
jednotlive zvuky. Celkovou hlasitost si hrac nastavi v Nastaveni.
"""

from pathlib import Path

import pygame

from src.config import CONFIG

ROOT = Path(__file__).resolve().parent.parent / "assets" / "sounds"
FOLDERS = ("battle", "world", "encounter")

BASE = 0.4
RELATIVE = {
    "alert": 0.8, "flash": 0.8,
    "menu_move": 0.5, "menu_select": 0.6,
    "slash": 0.9, "enemy_hit": 1.0, "soul_hurt": 1.0,
    "dust": 0.9, "spare": 0.8, "heal": 0.8,
    "heart_break": 1.0, "heart_shatter": 0.9,
    # plosinovka
    "land": 0.5, "glide": 0.5,
    "coin": 0.5, "chest": 0.8, "item_get": 0.8,
    "checkpoint": 0.8, "save": 0.9,
    "lever": 0.8, "gate": 0.8, "portal": 0.7, "wall_break": 1.0,
    "bonk": 0.8,
    "bell_1": 0.92, "bell_2": 0.92, "bell_3": 0.92,
    "bell_ominous": 0.65,
    "level_clear": 0.8, "pause": 0.6, "unpause": 0.6, "deny": 0.6,
}

_cache: dict[str, pygame.mixer.Sound | None] = {}


def _load(name: str):
    if name in _cache:
        return _cache[name]
    sound = None
    for folder in FOLDERS:
        for ext in (".wav", ".ogg"):
            path = ROOT / folder / (name + ext)
            if not path.exists():
                continue
            try:
                sound = pygame.mixer.Sound(str(path))
            except pygame.error as err:
                print(f"[sfx] {path}: {err}")
            break
        if sound is not None:
            break
    if sound is None:
        print(f"[sfx] zvuk '{name}' nenalezen v {ROOT}")
    _cache[name] = sound
    return sound


def play(name: str) -> None:
    if not pygame.mixer.get_init():
        return
    sound = _load(name)
    if sound is None:
        return
    sound.set_volume(min(1.0, BASE * RELATIVE.get(name, 1.0) * CONFIG.sfx_gain))
    sound.play()

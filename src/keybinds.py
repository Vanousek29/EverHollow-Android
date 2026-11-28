"""Ovládání: co která klávesa dělá a jak si to hráč může přebindovat.

Celá hra se ptá na akci (`jump`, `attack`, ...), ne na konkrétní klávesu.
Díky tomu stačí změnit přiřazení tady a změní se všude - v plošinovce,
v menu i v souboji.

Každá akce má dva sloty: hlavní a záložní klávesu. Kterýkoliv slot může
zůstat prázdný. Přiřazení se ukládá do keybinds.json vedle main.py, takže
přežije zavření hry; když soubor chybí nebo je rozbitý, použijí se výchozí
klávesy - hra se kvůli ovládání nikdy nesmí rozbít.
"""

import json
import os

import pygame

from android.platform import storage_dir

BINDINGS_PATH = os.path.join(storage_dir(), "keybinds.json")

SLOTS = 2

# (klíč akce, popis do obrazovky ovládání, výchozí klávesy)
ACTIONS: list[tuple[str, str, tuple]] = [
    ("left", "Doleva", (pygame.K_LEFT, pygame.K_a)),
    ("right", "Doprava", (pygame.K_RIGHT, pygame.K_d)),
    ("up", "Nahoru", (pygame.K_UP, pygame.K_w)),
    ("down", "Dolů", (pygame.K_DOWN, pygame.K_s)),
    ("jump", "Skok / plachtění", (pygame.K_SPACE, pygame.K_UP)),
    ("attack", "Útok", (pygame.K_x, pygame.K_j)),
    ("dash", "Dash", (pygame.K_c, pygame.K_LSHIFT)),
    ("interact", "Mluvit / páka / prohlédnout", (pygame.K_e, pygame.K_f)),
    ("item", "Batoh (předměty a staty)", (pygame.K_q, None)),
    ("journal", "Deník", (pygame.K_TAB, pygame.K_r)),
    ("confirm", "Potvrdit", (pygame.K_RETURN, pygame.K_z)),
    ("cancel", "Zpět / pauza", (pygame.K_ESCAPE, pygame.K_BACKSPACE)),
]

ORDER = [action for action, _label, _keys in ACTIONS]
LABELS = {action: label for action, label, _keys in ACTIONS}
DEFAULTS = {action: list(keys) for action, _label, keys in ACTIONS}

# Krátké české názvy kláves, které by jinak měly anglický název z SDL.
# Co tu není, se vezme z pygame.key.name() a převede na velká písmena.
KEY_NAMES = {
    pygame.K_LEFT: "VLEVO",
    pygame.K_RIGHT: "VPRAVO",
    pygame.K_UP: "NAHORU",
    pygame.K_DOWN: "DOLŮ",
    pygame.K_SPACE: "MEZERNÍK",
    pygame.K_RETURN: "ENTER",
    pygame.K_KP_ENTER: "NUM ENTER",
    pygame.K_ESCAPE: "ESC",
    pygame.K_BACKSPACE: "BACKSPACE",
    pygame.K_TAB: "TAB",
    pygame.K_DELETE: "DELETE",
    pygame.K_INSERT: "INSERT",
    pygame.K_HOME: "HOME",
    pygame.K_END: "END",
    pygame.K_PAGEUP: "PAGE UP",
    pygame.K_PAGEDOWN: "PAGE DOWN",
    pygame.K_LSHIFT: "LEVÝ SHIFT",
    pygame.K_RSHIFT: "PRAVÝ SHIFT",
    pygame.K_LCTRL: "LEVÝ CTRL",
    pygame.K_RCTRL: "PRAVÝ CTRL",
    pygame.K_LALT: "LEVÝ ALT",
    pygame.K_RALT: "PRAVÝ ALT",
    pygame.K_COMMA: ",",
    pygame.K_PERIOD: ".",
    pygame.K_MINUS: "-",
    pygame.K_PLUS: "+",
    pygame.K_SEMICOLON: ";",
}

# klávesy, které si hra nechává pro sebe - přebindovat je nedává smysl
FORBIDDEN = {pygame.K_F1, pygame.K_F2, pygame.K_F3, pygame.K_F4, pygame.K_F11, pygame.K_F12}

_bindings: dict[str, list[int | None]] = {
    action: list(keys) for action, keys in DEFAULTS.items()
}


# --- dotazy ---------------------------------------------------------------
def slots(action: str) -> list[int | None]:
    """Obě klávesy akce (druhá může být None)."""
    return _bindings.get(action, DEFAULTS.get(action, [None, None]))


def keys_for(action: str) -> list[int]:
    return [key for key in slots(action) if key is not None]


def pressed(held, action: str) -> bool:
    """Drží hráč klávesu akce? `held` je pygame.key.get_pressed()."""
    return any(held[key] for key in keys_for(action))


def axis(held, negative: str, positive: str) -> int:
    """-1 / 0 / 1 podle toho, která ze dvou akcí je držená."""
    return (1 if pressed(held, positive) else 0) - (1 if pressed(held, negative) else 0)


def matches(key: int, *actions: str) -> bool:
    """Patří stisknutá klávesa některé z akcí?"""
    return any(key in keys_for(action) for action in actions)


def describe(action: str) -> str:
    """Klávesy akce jako text do nápovědy, např. 'MEZERNÍK / NAHORU'."""
    names = [key_label(key) for key in keys_for(action)]
    return " / ".join(names) if names else "-"


def key_label(key: int | None) -> str:
    if key is None:
        return "-"
    name = KEY_NAMES.get(key)
    if name is not None:
        return name
    try:
        return pygame.key.name(key).upper()
    except Exception:       # noqa: BLE001 - neznámá klávesa nesmí shodit hru
        return "?"


# --- změny ----------------------------------------------------------------
def assign(action: str, slot: int, key: int) -> bool:
    """Přiřadí klávesu do slotu. Stejnou klávesu odebere z ostatních slotů
    téže akce, aby si akce nedržela jednu klávesu dvakrát."""
    if action not in _bindings or key in FORBIDDEN:
        return False
    current = _bindings[action]
    for index, existing in enumerate(current):
        if existing == key and index != slot:
            current[index] = None
    current[slot] = key
    save()
    return True


def clear(action: str, slot: int) -> None:
    """Vyprázdní slot - ale nikdy neuvolní obě klávesy akce najednou,
    jinak by se akce nedala vyvolat vůbec."""
    if action not in _bindings:
        return
    current = _bindings[action]
    if sum(1 for key in current if key is not None) <= 1:
        return
    current[slot] = None
    save()


def conflicts(action: str, key: int) -> list[str]:
    """Které jiné akce už tuhle klávesu používají (jen pro upozornění)."""
    return [
        other for other in ORDER
        if other != action and key in keys_for(other)
    ]


def reset() -> None:
    for action, keys in DEFAULTS.items():
        _bindings[action] = list(keys)
    save()


# --- uložení --------------------------------------------------------------
def to_dict() -> dict:
    return {action: list(keys) for action, keys in _bindings.items()}


def load() -> None:
    if not os.path.isfile(BINDINGS_PATH):
        return
    try:
        with open(BINDINGS_PATH, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return
    if not isinstance(data, dict):
        return
    for action in ORDER:
        saved = data.get(action)
        if not isinstance(saved, list):
            continue
        keys: list[int | None] = []
        for value in saved[:SLOTS]:
            keys.append(value if isinstance(value, int) else None)
        while len(keys) < SLOTS:
            keys.append(None)
        # akce bez jediné klávesy by se nedala vyvolat - vrátí se výchozí
        if any(key is not None for key in keys):
            _bindings[action] = keys


def save() -> None:
    try:
        with open(BINDINGS_PATH, "w", encoding="utf-8") as handle:
            json.dump(to_dict(), handle, indent=2)
    except OSError:
        pass


load()

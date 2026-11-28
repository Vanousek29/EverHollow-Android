"""Dotykove ovladani pro EverHollow bez zasahu do herni logiky.

Princip
-------
Hra cte vstup dvema zpusoby:
  1) drzene klavesy: pygame.key.get_pressed() -> player.handle_input(keys),
     keybinds.pressed(held, action). Indexuje se held[key].
  2) diskretni akce: pygame.KEYDOWN / KEYUP -> keybinds.matches(event.key, action).

Tenhle modul proto u kazdeho virtualniho tlacitka:
  * prida reprezentativni klavesu akce do mnoziny "virtualne drzenych"
    (monkeypatch pygame.key.get_pressed, ktery OR-uje realny stav s virtualnim)
    -> funguje chuze a cokoliv drzeneho,
  * postne syntetický pygame.KEYDOWN / KEYUP te klavesy
    -> funguji skok, utok, pauza... bez upravy existujicich handleru.

Diky tomu se herni logika nemeni. Na PC je dotyk defaultne vypnuty
(viz android.platform.touch_enabled), takze nerusi ovladani klavesnici.

Zapojeni v main.py (viz PROMPT.md):
    from android import touch_controls
    touch_controls.install()
    touch_controls.resize(screen.get_size())          # a znovu pri zmene velikosti
    touch_controls.set_mode("play" | "menu")          # podle herniho stavu
    touch_controls.handle_event(event)                # prvni vec v event cyklu
    touch_controls.draw(screen)                        # na konci draw(), pred flip()
"""

import pygame

from src import keybinds
from android import platform as _platform

# ---------------------------------------------------------------------------
# Stav
# ---------------------------------------------------------------------------
_enabled = False
_installed = False
_mode = "play"
_screen_size = (0, 0)

# akce -> True, pokud je prave drzena dotykem
_held_actions: set[str] = set()
# prst (finger_id / "mouse") -> jmeno tlacitka, ktere drzi
_active_pointers: dict[object, str] = {}

_real_get_pressed = None


class _Button:
    __slots__ = ("name", "action", "label", "rect", "shape")

    def __init__(self, name, action, label, shape="round"):
        self.name = name
        self.action = action      # klic do keybinds (napr. "jump")
        self.label = label        # co se napise na tlacitko
        self.shape = shape        # "round" | "rect"
        self.rect = pygame.Rect(0, 0, 0, 0)


# Dve rozlozeni: hra (D-pad + akce) a menu (nahoru/dolu + potvrdit/zpet).
_BUTTONS = {
    "play": [
        _Button("left",     "left",     "<", "rect"),
        _Button("right",    "right",    ">", "rect"),
        _Button("up",       "up",       "^", "rect"),
        _Button("down",     "down",     "v", "rect"),
        _Button("jump",     "jump",     "A"),
        _Button("attack",   "attack",   "B"),
        _Button("dash",     "dash",     "»"),
        _Button("interact", "interact", "E"),
        _Button("item",     "item",     "BAG", "rect"),
        _Button("journal",  "journal",  "DENÍK", "rect"),
        _Button("pause",    "cancel",   "II", "rect"),
    ],
    "menu": [
        _Button("up",      "up",      "^", "rect"),
        _Button("down",    "down",    "v", "rect"),
        _Button("left",    "left",    "<", "rect"),
        _Button("right",   "right",   ">", "rect"),
        _Button("confirm", "confirm", "OK"),
        _Button("cancel",  "cancel",  "ZPĚT", "rect"),
    ],
}


# ---------------------------------------------------------------------------
# Monkeypatch pygame.key.get_pressed
# ---------------------------------------------------------------------------
class _MergedKeys:
    """Obal nad realnym vysledkem get_pressed(): OR-uje virtualne drzene klavesy."""

    __slots__ = ("_real", "_virtual")

    def __init__(self, real, virtual_keys):
        self._real = real
        self._virtual = virtual_keys

    def __getitem__(self, key):
        try:
            if self._real[key]:
                return True
        except (IndexError, TypeError):
            pass
        return key in self._virtual

    def __len__(self):
        return len(self._real)


def _virtual_keys() -> set:
    keys = set()
    for action in _held_actions:
        for key in keybinds.keys_for(action):
            keys.add(key)
    return keys


def _patched_get_pressed(*args, **kwargs):
    real = _real_get_pressed(*args, **kwargs)
    if not _enabled or not _held_actions:
        return real
    return _MergedKeys(real, _virtual_keys())


def install() -> None:
    """Zapne dotyk (jen kdyz ma smysl) a napatchuje get_pressed. Volat jednou."""
    global _installed, _enabled, _real_get_pressed
    _enabled = _platform.touch_enabled()
    if _installed or not _enabled:
        return
    _real_get_pressed = pygame.key.get_pressed
    pygame.key.get_pressed = _patched_get_pressed
    _installed = True


# ---------------------------------------------------------------------------
# Reprezentativni klavesa akce (pro syntetické KEYDOWN/KEYUP)
# ---------------------------------------------------------------------------
def _primary_key(action: str):
    keys = keybinds.keys_for(action)
    return keys[0] if keys else None


def _post(kind: int, action: str) -> None:
    key = _primary_key(action)
    if key is None:
        return
    pygame.event.post(pygame.event.Event(kind, key=key, mod=0, unicode="", scancode=0))


# ---------------------------------------------------------------------------
# Stisk / pusteni tlacitka
# ---------------------------------------------------------------------------
def _press(button: "_Button") -> None:
    if button.action in _held_actions:
        return
    _held_actions.add(button.action)
    _post(pygame.KEYDOWN, button.action)


def _release(action: str) -> None:
    if action not in _held_actions:
        return
    _held_actions.discard(action)
    _post(pygame.KEYUP, action)


def _button_at(x: int, y: int):
    for button in _BUTTONS.get(_mode, ()):
        if button.rect.collidepoint(x, y):
            return button
    return None


# ---------------------------------------------------------------------------
# Rozlozeni tlacitek podle velikosti obrazovky
# ---------------------------------------------------------------------------
def resize(size) -> None:
    global _screen_size
    _screen_size = size
    w, h = size
    if w <= 0 or h <= 0:
        return

    unit = min(w, h)
    pad = int(unit * 0.03)
    big = int(unit * 0.17)     # akcni tlacitka
    dsz = int(unit * 0.13)     # velikost policka D-padu
    small = int(unit * 0.11)

    def b(mode, name):
        for btn in _BUTTONS[mode]:
            if btn.name == name:
                return btn
        return None

    # --- PLAY: D-pad vlevo dole ---
    dpad_cx = pad + dsz + dsz // 2
    dpad_cy = h - pad - dsz - dsz // 2
    b("play", "left").rect  = pygame.Rect(dpad_cx - dsz - dsz // 2, dpad_cy - dsz // 2, dsz, dsz)
    b("play", "right").rect = pygame.Rect(dpad_cx + dsz // 2,       dpad_cy - dsz // 2, dsz, dsz)
    b("play", "up").rect    = pygame.Rect(dpad_cx - dsz // 2, dpad_cy - dsz - dsz // 2, dsz, dsz)
    b("play", "down").rect  = pygame.Rect(dpad_cx - dsz // 2, dpad_cy + dsz // 2,       dsz, dsz)

    # --- PLAY: akcni tlacitka vpravo dole (A/B + dash/interact) ---
    ax = w - pad - big
    ay = h - pad - big
    b("play", "jump").rect     = pygame.Rect(ax, ay, big, big)
    b("play", "attack").rect   = pygame.Rect(ax - big - pad, ay + big // 3, big, big)
    b("play", "dash").rect     = pygame.Rect(ax - big // 3, ay - big - pad, int(big * 0.8), int(big * 0.8))
    b("play", "interact").rect = pygame.Rect(ax - big - pad - int(big * 0.8), ay - big // 2, int(big * 0.8), int(big * 0.8))

    # --- PLAY: horni rada (pauza / batoh / denik) ---
    b("play", "pause").rect   = pygame.Rect(w - pad - small, pad, small, small)
    b("play", "item").rect    = pygame.Rect(pad, pad, int(small * 1.4), small)
    b("play", "journal").rect = pygame.Rect(pad + int(small * 1.4) + pad, pad, int(small * 1.8), small)

    # --- MENU: sipky vlevo, OK/ZPET vpravo ---
    mcx = pad + dsz + dsz // 2
    mcy = h - pad - dsz - dsz // 2
    b("menu", "up").rect    = pygame.Rect(mcx - dsz // 2, mcy - dsz - dsz // 2, dsz, dsz)
    b("menu", "down").rect  = pygame.Rect(mcx - dsz // 2, mcy + dsz // 2,       dsz, dsz)
    b("menu", "left").rect  = pygame.Rect(mcx - dsz - dsz // 2, mcy - dsz // 2, dsz, dsz)
    b("menu", "right").rect = pygame.Rect(mcx + dsz // 2,       mcy - dsz // 2, dsz, dsz)
    b("menu", "confirm").rect = pygame.Rect(w - pad - big, h - pad - big, big, big)
    b("menu", "cancel").rect  = pygame.Rect(w - pad - big - pad - int(big * 1.2), h - pad - big + big // 3, int(big * 1.2), int(big * 0.8))


def set_mode(mode: str) -> None:
    """Prepne rozlozeni mezi "play" a "menu". Pri zmene pusti vsechna tlacitka."""
    global _mode
    if mode == _mode or mode not in _BUTTONS:
        return
    # pri prepnuti kontextu pust vse, at nic "nezustane drzene"
    for action in list(_held_actions):
        _release(action)
    _active_pointers.clear()
    _mode = mode


# ---------------------------------------------------------------------------
# Zpracovani vstupu
# ---------------------------------------------------------------------------
def _norm_to_px(x, y):
    w, h = _screen_size
    return int(x * w), int(y * h)


def handle_event(event) -> None:
    if not _enabled:
        return

    et = event.type

    # --- dotyk (Android) ---
    if et == pygame.FINGERDOWN:
        px, py = _norm_to_px(event.x, event.y)
        btn = _button_at(px, py)
        if btn is not None:
            _active_pointers[event.finger_id] = btn.name
            _press(btn)
    elif et == pygame.FINGERUP:
        name = _active_pointers.pop(event.finger_id, None)
        if name is not None:
            _release_by_name(name)
    elif et == pygame.FINGERMOTION:
        # prst sjel na jine/zadne tlacitko -> prepni drzeni
        px, py = _norm_to_px(event.x, event.y)
        _repoint(event.finger_id, px, py)

    # --- mys (PC test, EVERHOLLOW_TOUCH=1) ---
    elif et == pygame.MOUSEBUTTONDOWN and event.button == 1:
        btn = _button_at(*event.pos)
        if btn is not None:
            _active_pointers["mouse"] = btn.name
            _press(btn)
    elif et == pygame.MOUSEBUTTONUP and event.button == 1:
        name = _active_pointers.pop("mouse", None)
        if name is not None:
            _release_by_name(name)
    elif et == pygame.MOUSEMOTION and (event.buttons[0] if event.buttons else 0):
        _repoint("mouse", *event.pos)


def _release_by_name(name: str) -> None:
    # pust akci jen kdyz ji nedrzi jiny prst na stejnem tlacitku
    if name in _active_pointers.values():
        return
    for button in _BUTTONS.get(_mode, ()):
        if button.name == name:
            _release(button.action)
            return


def _repoint(pointer, px, py) -> None:
    old_name = _active_pointers.get(pointer)
    new_btn = _button_at(px, py)
    new_name = new_btn.name if new_btn else None
    if new_name == old_name:
        return
    if old_name is not None:
        del _active_pointers[pointer]
        _release_by_name(old_name)
    if new_btn is not None:
        _active_pointers[pointer] = new_name
        _press(new_btn)


# ---------------------------------------------------------------------------
# Vykresleni
# ---------------------------------------------------------------------------
_FONT = None


def _font(size):
    global _FONT
    if _FONT is None or _FONT.get_height() < size - 2 or _FONT.get_height() > size + 6:
        _FONT = pygame.font.SysFont(None, size)
    return _FONT


def draw(surface) -> None:
    if not _enabled:
        return
    for button in _BUTTONS.get(_mode, ()):
        r = button.rect
        if r.width <= 0:
            continue
        held = button.action in _held_actions
        overlay = pygame.Surface((r.width, r.height), pygame.SRCALPHA)
        fill = (255, 255, 255, 110) if held else (255, 255, 255, 55)
        edge = (255, 255, 255, 220)
        if button.shape == "round":
            pygame.draw.circle(overlay, fill, (r.width // 2, r.height // 2), r.width // 2)
            pygame.draw.circle(overlay, edge, (r.width // 2, r.height // 2), r.width // 2, 3)
        else:
            pygame.draw.rect(overlay, fill, overlay.get_rect(), border_radius=10)
            pygame.draw.rect(overlay, edge, overlay.get_rect(), 3, border_radius=10)
        surface.blit(overlay, r.topleft)

        label = _font(max(14, r.height // 2)).render(button.label, True, (255, 255, 255))
        surface.blit(label, label.get_rect(center=r.center))

"""Detekce Androidu a zapisovatelna slozka pro ukladani.

Na Androidu nejde zapisovat vedle main.py (APK je read-only). Save, keybinds a
nastaveni musi jit do app-private slozky. Na PC vracime koren repa, aby se
chovani hry na pocitaci vubec nezmenilo.
"""

import os
import sys

_STORAGE_CACHE = None


def is_android() -> bool:
    """Bezime na Androidu (uvnitr APK z python-for-android)?"""
    return "ANDROID_ARGUMENT" in os.environ or hasattr(sys, "getandroidapilevel")


def _repo_root() -> str:
    # tenhle soubor je repo/android/platform.py -> koren je o dve urovne vys
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def storage_dir() -> str:
    """Slozka, kam je bezpecne zapisovat (savegame.json, keybinds.json, settings.json).

    Android: app-private uloziste (nepotrebuje zadne opravneni).
    PC:      koren repa - stejne misto jako doted, takze zadna zmena chovani.
    """
    global _STORAGE_CACHE
    if _STORAGE_CACHE is not None:
        return _STORAGE_CACHE

    if is_android():
        path = None
        try:
            from android.storage import app_storage_path  # type: ignore
            path = app_storage_path()
        except Exception:
            path = os.environ.get("ANDROID_PRIVATE") or os.environ.get("HOME") or "."
    else:
        path = _repo_root()

    try:
        os.makedirs(path, exist_ok=True)
    except OSError:
        path = _repo_root()

    _STORAGE_CACHE = path
    return path


def touch_enabled() -> bool:
    """Ma se zapnout dotykove ovladani?

    - Na Androidu vzdy.
    - Na PC jen kdyz si ho vynutis promennou EVERHOLLOW_TOUCH=1 (pro testovani),
      jinak je vypnute a nerusi klasicke ovladani klavesnici.
    """
    if is_android():
        return True
    return os.environ.get("EVERHOLLOW_TOUCH", "") not in ("", "0", "false", "False")

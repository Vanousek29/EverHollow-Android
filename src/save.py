"""Ulozeni postupu do savegame.json.

Na PC lezi vedle main.py, na Androidu v zapisovatelne app-private slozce
(viz android.platform.storage_dir)."""

import json
import os

from android.platform import storage_dir

SAVE_PATH = os.path.join(storage_dir(), "savegame.json")


def save(level_index: int, inventory) -> None:
    data = {"level": level_index, "inventory": inventory.to_dict()}
    try:
        with open(SAVE_PATH, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2)
    except OSError:
        # ulozeni neni kriticke - hra bezi dal
        pass


def load() -> dict | None:
    if not os.path.isfile(SAVE_PATH):
        return None
    try:
        with open(SAVE_PATH, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, json.JSONDecodeError):
        return None


def clear() -> None:
    try:
        os.remove(SAVE_PATH)
    except OSError:
        pass

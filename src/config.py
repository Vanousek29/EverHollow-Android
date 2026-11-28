"""Nastaveni hry (video + audio), ktere prezije zavreni hry.

Uklada se do settings.json vedle main.py. Kdyz soubor chybi nebo je rozbity,
pouziji se vychozi hodnoty - hra se kvuli nastaveni nikdy nesmi rozbit.
"""

import json
import os

from android.platform import storage_dir

CONFIG_PATH = os.path.join(storage_dir(), "settings.json")

# nabidka rozliseni okna. Vyska pohledu je vzdy 640 px, takze sirsi rozliseni
# neznamena mensi postavu - jen je videt kousek sveta navic po stranach.
RESOLUTIONS = [
    (960, 640),
    (1280, 720),
    (1600, 900),
    (1920, 1080),
]


class Config:
    def __init__(self):
        self.fullscreen = False
        self.scale_index = 0        # index do RESOLUTIONS
        self.vsync = True
        self.master_volume = 80
        self.music_volume = 60
        self.sfx_volume = 80
        self.load()

    # --- Odvozene hodnoty ---
    @property
    def resolution(self) -> tuple[int, int]:
        return RESOLUTIONS[self.scale_index]

    @property
    def sfx_gain(self) -> float:
        """Nasobitel pro zvukove efekty, 0.0 - 1.0."""
        return (self.master_volume / 100) * (self.sfx_volume / 100)

    @property
    def music_gain(self) -> float:
        return (self.master_volume / 100) * (self.music_volume / 100)

    # --- Zmeny ---
    def cycle_scale(self, delta: int) -> None:
        self.scale_index = (self.scale_index + delta) % len(RESOLUTIONS)

    def toggle_fullscreen(self) -> None:
        self.fullscreen = not self.fullscreen

    def toggle_vsync(self) -> None:
        self.vsync = not self.vsync

    def nudge_volume(self, field: str, delta: int) -> None:
        value = getattr(self, field) + delta
        setattr(self, field, max(0, min(100, value)))

    # --- Ulozeni ---
    def to_dict(self) -> dict:
        return {
            "fullscreen": self.fullscreen,
            "scale_index": self.scale_index,
            "vsync": self.vsync,
            "master_volume": self.master_volume,
            "music_volume": self.music_volume,
            "sfx_volume": self.sfx_volume,
        }

    def load(self) -> None:
        if not os.path.isfile(CONFIG_PATH):
            return
        try:
            with open(CONFIG_PATH, encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, ValueError):
            return

        self.fullscreen = bool(data.get("fullscreen", self.fullscreen))
        self.vsync = bool(data.get("vsync", self.vsync))
        index = int(data.get("scale_index", self.scale_index))
        self.scale_index = index if 0 <= index < len(RESOLUTIONS) else 0
        for field in ("master_volume", "music_volume", "sfx_volume"):
            value = int(data.get(field, getattr(self, field)))
            setattr(self, field, max(0, min(100, value)))

    def save(self) -> None:
        try:
            with open(CONFIG_PATH, "w", encoding="utf-8") as handle:
                json.dump(self.to_dict(), handle, indent=2)
        except OSError:
            pass


# jedna sdilena instance pro celou hru
CONFIG = Config()

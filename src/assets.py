"""Nacitani textur a zvuku s bezpecnym fallbackem.

Art se teprve kresli, takze kdyz textura chybi, hra nespadne - jen se
vykresli placeholder z palety. Az budou soubory v assets/textures/,
zacnou se pouzivat automaticky.
"""

import os
import random

import pygame

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEXTURE_DIR = os.path.join(ROOT, "assets", "textures")
SOUND_DIR = os.path.join(ROOT, "assets", "sounds")
MUSIC_DIR = os.path.join(SOUND_DIR, "Background Music")
MENU_MUSIC_DIR = os.path.join(SOUND_DIR, "Menu")
INTRO_MUSIC_DIR = os.path.join(SOUND_DIR, "Intro")

_texture_cache: dict[str, pygame.Surface | None] = {}
_sound_cache: dict[str, "pygame.mixer.Sound | None"] = {}


def load_texture(name: str, size: tuple[int, int] | None = None) -> pygame.Surface | None:
    """Vrati texturu z assets/textures/<name>.png, nebo None kdyz neexistuje."""
    key = f"{name}@{size}"
    if key in _texture_cache:
        return _texture_cache[key]

    path = os.path.join(TEXTURE_DIR, f"{name}.png")
    surface: pygame.Surface | None = None
    if os.path.isfile(path):
        try:
            surface = pygame.image.load(path).convert_alpha()
            if size is not None:
                # nearest-neighbour, aby pixel art zustal ostry
                surface = pygame.transform.scale(surface, size)
        except pygame.error:
            surface = None

    _texture_cache[key] = surface
    return surface


ASSET_DIR = os.path.join(ROOT, "assets")
_sheet_cache: dict[str, list[pygame.Surface]] = {}


def load_sheet(relative_path: str, columns: int, rows: int = 1) -> list[pygame.Surface]:
    """Rozseka spritesheet na jednotlive snimky (po radcich zleva doprava).

    Vraci prazdny seznam, kdyz soubor neexistuje - volajici pak kresli zalohu.
    """
    key = f"{relative_path}:{columns}x{rows}"
    if key in _sheet_cache:
        return _sheet_cache[key]

    frames: list[pygame.Surface] = []
    path = os.path.join(ASSET_DIR, *relative_path.split("/"))
    if os.path.isfile(path):
        try:
            sheet = pygame.image.load(path).convert_alpha()
            width = sheet.get_width() // columns
            height = sheet.get_height() // rows
            for row in range(rows):
                for column in range(columns):
                    frames.append(
                        sheet.subsurface((column * width, row * height, width, height)).copy()
                    )
        except (pygame.error, ValueError):
            frames = []

    _sheet_cache[key] = frames
    return frames


def load_sound(name: str):
    """Vrati zvuk z assets/sounds/<name>.wav, nebo None kdyz neexistuje."""
    if name in _sound_cache:
        return _sound_cache[name]

    sound = None
    if pygame.mixer.get_init():
        for ext in (".wav", ".ogg"):
            path = os.path.join(SOUND_DIR, f"{name}{ext}")
            if os.path.isfile(path):
                try:
                    sound = pygame.mixer.Sound(path)
                except pygame.error:
                    sound = None
                break

    _sound_cache[name] = sound
    return sound


def _music_candidates(root: str, token: str | None = None) -> list[str]:
    """Vrati vse audio soubory ve slozce, pripadne filtrovane tokenem."""
    if not os.path.isdir(root):
        return []
    matches: list[str] = []
    for entry in sorted(os.listdir(root)):
        full = os.path.join(root, entry)
        if not os.path.isfile(full):
            continue
        lower = entry.lower()
        if not lower.endswith((".wav", ".ogg", ".mp3")):
            continue
        if token is not None and token.lower() not in lower:
            continue
        matches.append(full)
    return matches


def resolve_menu_music() -> str | None:
    """Vrati hudbu pro menu z Menu/ slozky."""
    tracks = _music_candidates(MENU_MUSIC_DIR)
    if tracks:
        return tracks[0]
    return _music_candidates(SOUND_DIR, "menu")[0] if _music_candidates(SOUND_DIR, "menu") else None


def resolve_intro_music() -> str | None:
    """Hudba pod uvodnim videem z Intro/ slozky."""
    tracks = _music_candidates(INTRO_MUSIC_DIR)
    return tracks[0] if tracks else None


def resolve_game_over_music() -> str | None:
    """Find the death melody used after the heart breaks."""
    tracks = _music_candidates(os.path.join(SOUND_DIR, "Game Over"))
    return tracks[0] if tracks else None


def _pick_theme_track(theme: str) -> str | None:
    """Vybere nahodnou variantu pro danou kategorii."""
    tracks = _music_candidates(MUSIC_DIR, theme.lower())
    if not tracks:
        fallback = _music_candidates(MUSIC_DIR)
        return fallback[0] if fallback else None
    return random.choice(tracks)


def resolve_level_music(level_index: int) -> str | None:
    """Vybere hudbu podle levelu: field/cave/dungeon/night."""
    if level_index <= 4:
        return _pick_theme_track("field")
    if level_index <= 8:
        return _pick_theme_track("cave")
    if level_index <= 14:
        return _pick_theme_track("dungeon")
    return _pick_theme_track("night")


def play_music(track: str | None, fade_in_ms: int = 3000, fade_out_ms: int = 0,
               loops: int = -1) -> None:
    """Spusti hudbu s plynulym fade in/out; pokud je `track` None, hudbu jen tichne vypne.

    `loops` = -1 hraje dokola, 0 jen jednou (hudba pod intrem).
    """
    if not pygame.mixer.get_init():
        return

    if track is None:
        if fade_out_ms > 0:
            pygame.mixer.music.fadeout(fade_out_ms)
        else:
            pygame.mixer.music.stop()
        return

    if not os.path.isfile(track):
        return

    if fade_out_ms > 0 and pygame.mixer.music.get_busy():
        pygame.mixer.music.fadeout(fade_out_ms)

    from src.config import CONFIG

    pygame.mixer.music.load(track)
    pygame.mixer.music.set_volume(CONFIG.music_gain)
    pygame.mixer.music.play(loops, fade_ms=fade_in_ms)


def stop_music(fade_out_ms: int = 3000) -> None:
    """Vypne hudbu plynule."""
    if pygame.mixer.get_init():
        if fade_out_ms > 0:
            pygame.mixer.music.fadeout(fade_out_ms)
        else:
            pygame.mixer.music.stop()


def play(name: str, volume: float = 0.5) -> None:
    """Prehraje zvuk, pokud existuje. Jinak tise nic.

    Vysledna hlasitost je jeste vynasobena nastavenim z menu.
    """
    from src.config import CONFIG

    sound = load_sound(name)
    if sound is not None:
        sound.set_volume(volume * CONFIG.sfx_gain)
        sound.play()

"""Prehrani predrenderovaneho intra na Androidu - cisty pygame, bez PyAV.

Cte assets/intro/prerender/ (vyrobene na PC skriptem tools/prerender_intro.py):
    meta.json          fps, rozmer, pocet snimku
    frames/NNNNNN.jpg  snimky
    audio.wav          zvuk (volitelne)

Trida FramesIntro ma stejne rozhrani jako src/intro.Intro, takze ji main.py
muze pouzit misto nej:
    finished (property), update(), draw(surface), handle_event(event), skip()

Zapojeni v src/intro.py (viz PROMPT.md) - zjednodusene:
    from android import platform as _plat
    def make_intro():
        if _plat.is_android() and FramesIntro.available():
            return FramesIntro()
        return Intro()          # puvodni PyAV cesta na PC
"""

import json
import os

import pygame

try:
    from src import keybinds
    from src.view import VIEW
except Exception:   # noqa: BLE001 - at jde modul importovat i mimo hru
    keybinds = None
    VIEW = None

PRERENDER_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "assets", "intro", "prerender",
)

BLACK_HOLD = 50          # snimku cerne po konci (stejne jako puvodni intro)
SKIP_HINT = 180


def _meta_path() -> str:
    return os.path.join(PRERENDER_DIR, "meta.json")


class FramesIntro:
    """Prehravac predrenderovaneho intra."""

    @staticmethod
    def available() -> bool:
        return os.path.isfile(_meta_path())

    def __init__(self):
        with open(_meta_path(), encoding="utf-8") as fh:
            self.meta = json.load(fh)

        self.fps = max(1, int(self.meta.get("fps", 24)))
        self.frame_count = int(self.meta.get("frames", 0))
        self.size = (int(self.meta.get("width", 960)), int(self.meta.get("height", 540)))
        self.frames_dir = os.path.join(PRERENDER_DIR, "frames")

        self._cache_index = -1
        self._cache_surface = None

        self.playing = self.frame_count > 0
        self.black = 0
        self.hint = 0
        self.started = pygame.time.get_ticks()

        self.channel = None
        self._start_sound()

    # --- zvuk ---
    def _start_sound(self) -> None:
        audio = self.meta.get("audio")
        if not audio:
            return
        path = os.path.join(PRERENDER_DIR, audio)
        if not os.path.isfile(path) or pygame.mixer.get_init() is None:
            return
        try:
            self._sound = pygame.mixer.Sound(path)
            self.channel = self._sound.play()
        except pygame.error:
            self.channel = None

    def _stop_sound(self, fade_ms: int = 400) -> None:
        if self.channel is not None:
            try:
                self.channel.fadeout(fade_ms)
            except pygame.error:
                pass
            self.channel = None

    # --- snimky ---
    def _frame_surface(self, index: int):
        index = max(1, min(index, self.frame_count))
        if index == self._cache_index and self._cache_surface is not None:
            return self._cache_surface
        path = os.path.join(self.frames_dir, f"{index:06d}.jpg")
        try:
            surface = pygame.image.load(path).convert()
        except (pygame.error, FileNotFoundError):
            return self._cache_surface
        self._cache_index = index
        self._cache_surface = surface
        return surface

    # --- rozhrani jako src/intro.Intro ---
    @property
    def finished(self) -> bool:
        return not self.playing and self.black >= BLACK_HOLD

    def skip(self) -> None:
        if self.playing:
            self.playing = False
            self._stop_sound(1000)

    def handle_event(self, event) -> None:
        if event.type != pygame.KEYDOWN or not self.playing:
            return
        skip_now = True
        if keybinds is not None:
            skip_now = keybinds.matches(event.key, "confirm", "cancel", "jump")
        if self.hint > 0 and skip_now:
            self.skip()
        else:
            self.hint = SKIP_HINT

    def update(self) -> None:
        if self.hint > 0:
            self.hint -= 1
        if not self.playing:
            self.black += 1
            return
        elapsed = (pygame.time.get_ticks() - self.started) / 1000.0
        index = int(elapsed * self.fps) + 1
        if index >= self.frame_count:
            self.playing = False
            self._stop_sound(600)

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill((0, 0, 0))
        frame = self._cache_surface
        if self.playing:
            elapsed = (pygame.time.get_ticks() - self.started) / 1000.0
            frame = self._frame_surface(int(elapsed * self.fps) + 1)
        if frame is not None:
            rect = self._fit_rect(surface, frame.get_size())
            if rect.size != frame.get_size():
                frame = pygame.transform.smoothscale(frame, rect.size)
            surface.blit(frame, rect.topleft)

        if self.playing and self.hint > 0 and keybinds is not None:
            font = pygame.font.SysFont(None, 22)
            text = font.render(f"{keybinds.describe('confirm')} = přeskočit", True, (200, 200, 200))
            text.set_alpha(min(255, self.hint * 8))
            surface.blit(text, (surface.get_width() - text.get_width() - 24,
                                surface.get_height() - text.get_height() - 20))

    def _fit_rect(self, surface, frame_size) -> pygame.Rect:
        sw, sh = surface.get_size()
        fw, fh = frame_size
        scale = min(sw / fw, sh / fh)
        rect = pygame.Rect(0, 0, round(fw * scale), round(fh * scale))
        rect.center = (sw // 2, sh // 2)
        return rect

"""Pixelovy text.

Vlastni font jeste nemame, takze se text vykresli maly a pak se zvetsi
nearest-neighbourem - diky tomu ma chunky pixel look misto vyhlazeneho
systemoveho fontu.

Az bude font hotovy, staci hodit .ttf do assets/fonts/ a pouzije se
automaticky (bere se prvni soubor podle abecedy, nebo ten pojmenovany
podle FONT_NAME).

Ceskou diakritiku PixelOperator8 umi celou (overeno pres `font.metrics()`),
takze texty ve hre se piší normalne cesky. Jedina vyjimka: velke **Z, S a C
s hackem** maji stejny glyf jako mala, takze veta, ktera jimi zacina, vypada
jako preklep. Takove vety jsou preformulovane - viz treba "Ani jeden
nepasuje k nicemu" misto "Zadny nepasuje k nicemu".
"""

import os

import pygame

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT_DIR = os.path.join(ROOT, "assets", "fonts")

# preferovany nazev souboru (bez pripony), kdyz jich bude v adresari vic
FONT_NAME = "everhollow"

# Zakladni velikost pixel fontu. PixelOperator8 je kresleny na 8 px; kdyz se
# vykresli v nasobku teto velikosti, zustanou tahy stejne siroke.
BASE_PIXEL_SIZE = 8

_cache: dict[tuple, "PixelFont"] = {}
_custom_path: str | None | bool = False  # False = jeste nehledano


def custom_font_path() -> str | None:
    """Cesta k vlastnimu .ttf/.otf, nebo None kdyz zadny nemame."""
    global _custom_path
    if _custom_path is not False:
        return _custom_path  # type: ignore[return-value]

    _custom_path = None
    if os.path.isdir(FONT_DIR):
        files = sorted(
            f for f in os.listdir(FONT_DIR) if f.lower().endswith((".ttf", ".otf"))
        )
        if files:
            preferred = [f for f in files if os.path.splitext(f)[0].lower() == FONT_NAME]
            _custom_path = os.path.join(FONT_DIR, (preferred or files)[0])
    return _custom_path  # type: ignore[return-value]


class PixelFont:
    """Font s volitelnym obrysem a stinem, vzdy s ostrymi pixely."""

    def __init__(self, size: int, scale: int = 3):
        path = custom_font_path()
        if path is not None:
            # Pixel font ma navrzenou jednu velikost (PixelOperator8 = 8 px).
            # Kdyz se vykresli primo na 84 px, tahy vyjdou nestejne siroke,
            # proto se vzdy kresli v zakladni velikosti a zvetsuje celociselne.
            self.scale = max(1, round(size / BASE_PIXEL_SIZE))
            self.font = pygame.font.Font(path, BASE_PIXEL_SIZE)
        else:
            self.scale = max(1, scale)
            self.font = pygame.font.SysFont("consolas", max(6, size // self.scale), bold=True)

    def _scaled(self, text: str, tint: tuple) -> pygame.Surface:
        surface = self.font.render(text, False, tint)
        if self.scale > 1:
            surface = pygame.transform.scale(
                surface, (surface.get_width() * self.scale, surface.get_height() * self.scale)
            )
        return surface

    def render(
        self,
        text: str,
        fg: tuple,
        outline: tuple | None = None,
        outline_width: int = 2,
        shadow: tuple | None = None,
        shadow_offset: int = 3,
    ) -> pygame.Surface:
        """Obrys i stin se pridavaji az po zvetseni.

        Kdyby se kreslily pred nim, zvetsily by se spolu s pismem a u velkych
        nadpisu by z posunu o 2 px byl posun o pul pismene.
        """
        base = self._scaled(text, fg)
        pad = outline_width + (shadow_offset if shadow else 0)
        canvas = pygame.Surface(
            (base.get_width() + pad * 2, base.get_height() + pad * 2), pygame.SRCALPHA
        )
        origin = (pad, pad)

        if shadow is not None:
            canvas.blit(
                self._scaled(text, shadow),
                (origin[0] + shadow_offset, origin[1] + shadow_offset),
            )

        if outline is not None:
            edge = self._scaled(text, outline)
            for dx in range(-outline_width, outline_width + 1):
                for dy in range(-outline_width, outline_width + 1):
                    if dx or dy:
                        canvas.blit(edge, (origin[0] + dx, origin[1] + dy))

        canvas.blit(base, origin)
        return canvas

    def size(self, text: str) -> tuple[int, int]:
        width, height = self.font.size(text)
        return width * self.scale, height * self.scale


def get(size: int, scale: int = 3) -> PixelFont:
    key = (size, scale, custom_font_path())
    if key not in _cache:
        _cache[key] = PixelFont(size, scale)
    return _cache[key]

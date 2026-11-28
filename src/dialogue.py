"""Dialogove okno ve stylu Undertale: psaci stroj, strany, portret.

Jedna instance `Dialogue` drzi frontu stran. Kazdy snimek prida par pismen;
potvrzeni bud dopise stranu, nebo prejde na dalsi. Kdyz dojdou strany,
okno se zavre a hra pokracuje.

Text se zalamuje podle **skutecne sirky pisma**, ne podle poctu znaku.
Drive se lamalo na 52 znaku a pri portretu nebo uzsim okne text pretekl
pres ram; a co se neveslo do ctyr radku, se proste nevykreslilo. Ted se
kazda strana pri vytvoreni rozdeli tak, aby se do okna vesla cela - dlouha
replika se rozpadne na vic stran sama.

Texty se piši spravnou cestinou vcetne diakritiky - dodany PixelOperator8
ma vsechny ceske znaky (overeno pres `font.metrics()`), takze se nemusi
psat "Prevoznice" misto "Prevoznice". Zaloha pres SysFont("consolas") je
ma taky.
"""

import pygame

from src import art, fonts
from src.settings import color
from src.view import VIEW

CHARS_PER_FRAME = 0.55      # rychlost psani
BOX_HEIGHT = 150
BOX_MARGIN = 26
LINE_SPACING = 30
MAX_LINES = 4               # kolik radku se vejde do okna
MAX_LINE_CHARS = 52         # zaloha pro zalamovani bez fontu
TEXT_PAD_LEFT = 22
TEXT_PAD_RIGHT = 30
PORTRAIT_GAP = 18

# Velka hlava nad oknem (styl, ve kterem jsou kresleny postavy z assets/npc -
# viz assets/npc/dialogue_examples). Hlava stoji nad ramem a spodnim okrajem
# do nej kousek zasahuje, takze vypada, ze se pres okno naklani.
HEAD_HEIGHT = 112
HEAD_LEFT = 16          # odsazeni hlavy od leveho okraje okna
HEAD_SINK = 14          # o kolik hlava zajizdi do okna
HEAD_NAME_GAP = 14      # mezera mezi hlavou a jmenovkou


def wrap(text: str, width: int = MAX_LINE_CHARS) -> list[str]:
    """Zalomi text na radky podle poctu znaku (kdyz neni po ruce font)."""
    return wrap_px(text, None, width)


def wrap_px(text: str, font, limit: int) -> list[str]:
    """Zalomi text tak, aby zadny radek nebyl sirsi nez `limit`.

    S fontem se meri v pixelech, bez fontu je `limit` pocet znaku. Prazdne
    radky (dvojity \\n) se zachovaji.
    """

    def width_of(line: str) -> int:
        return font.size(line)[0] if font is not None else len(line)

    lines: list[str] = []
    for paragraph in text.split("\n"):
        current = ""
        for word in paragraph.split(" "):
            candidate = f"{current} {word}".strip()
            if width_of(candidate) > limit and current:
                lines.append(current)
                current = word
            else:
                current = candidate
        lines.append(current)
    return lines


def paginate(pages: list[str], font, limit: int, max_lines: int = MAX_LINES) -> list[str]:
    """Rozdeli strany tak, aby se kazda vesla do okna. Vraci nove strany,
    uz zalomene (radky oddelene \\n), takze kresleni je zalomi stejne."""
    result: list[str] = []
    for page in pages:
        lines = wrap_px(page, font, limit)
        for start in range(0, len(lines), max_lines):
            chunk = lines[start:start + max_lines]
            result.append("\n".join(chunk))
    return result or ["..."]


def default_box() -> pygame.Rect:
    return pygame.Rect(
        BOX_MARGIN, VIEW.height - BOX_HEIGHT - BOX_MARGIN,
        VIEW.width - BOX_MARGIN * 2, BOX_HEIGHT,
    )


class Dialogue:
    """Fronta stran textu. `speaker` se zobrazi nad oknem, `portrait` vlevo.

    `portrait` muze byt cesta v assets/ nebo hotovy obrazek (napr. snimek
    postavy, se kterou hrac mluvi).

    `head_above` prehodi portret nad okno a nechá pod nim text pres celou
    sirku - tak jsou kresleny nove postavy z assets/npc/. V souboji se
    nepouziva: tam nad oknem stoji cely protivnik a hlava by mu lezla do
    obrazku.
    """

    def __init__(self, pages: list[str], speaker: str = "", portrait=None,
                 head_above: bool = False):
        self.speaker = speaker
        if isinstance(portrait, pygame.Surface):
            self.portrait = portrait
        else:
            self.portrait = art.load(portrait) if portrait else None
        self.head_above = head_above and self.portrait is not None
        self.font = fonts.get(24)
        self.name_font = fonts.get(20)

        self.portrait_shown = self._fit_portrait(default_box())
        self.pages = paginate(
            [page for page in pages if page], self.font, self._text_width(default_box())
        )
        self.index = 0
        self.shown = 0.0
        self.done = False

    # --- rozmery ---
    def _fit_portrait(self, box: pygame.Rect) -> pygame.Surface | None:
        if self.portrait is None:
            return None
        size = HEAD_HEIGHT if self.head_above else box.height - 28
        scale = size / self.portrait.get_height()
        return pygame.transform.scale(
            self.portrait, (max(1, int(self.portrait.get_width() * scale)), size)
        )

    def _text_x(self, box: pygame.Rect) -> int:
        # hlava nad oknem text neodsouva - pod ni je misto na celou sirku
        if self.portrait_shown is None or self.head_above:
            return box.x + TEXT_PAD_LEFT
        return box.x + 16 + self.portrait_shown.get_width() + PORTRAIT_GAP

    def _text_width(self, box: pygame.Rect) -> int:
        return box.right - TEXT_PAD_RIGHT - self._text_x(box)

    # --- stav ---
    def add_pages(self, pages: list[str]) -> None:
        """Prida dalsi strany na konec rozhovoru.

        Zalamuji se stejne jako ty puvodni, takze se da k hotove replice
        pripojit neco navic (napr. co obchodnik rekne o tvoreccích).
        """
        self.pages.extend(paginate(
            [page for page in pages if page], self.font, self._text_width(default_box())
        ))

    @property
    def page(self) -> str:
        return self.pages[self.index]

    @property
    def page_finished(self) -> bool:
        return self.shown >= len(self.page)

    def update(self) -> None:
        if not self.page_finished:
            self.shown = min(len(self.page), self.shown + CHARS_PER_FRAME)

    def confirm(self) -> None:
        """Potvrzeni: nejdriv dopise stranu, podruhe prejde dal."""
        if not self.page_finished:
            self.shown = len(self.page)
            return
        self.index += 1
        self.shown = 0.0
        if self.index >= len(self.pages):
            self.done = True
            self.index = len(self.pages) - 1

    # --- kresleni ---
    def draw(self, surface: pygame.Surface, box: pygame.Rect | None = None) -> None:
        if box is None:
            box = default_box()
        draw_box(surface, box)

        text_x = self._text_x(box)
        name_x = box.x + 12
        if self.portrait_shown is not None:
            if self.head_above:
                # hlava stoji na hornim ramu a kousek do nej zapada
                head_x = box.x + HEAD_LEFT
                surface.blit(
                    self.portrait_shown,
                    (head_x, box.y + HEAD_SINK - self.portrait_shown.get_height()),
                )
                # jmenovka se odsune vedle hlavy, at ji neprekryva
                name_x = head_x + self.portrait_shown.get_width() + HEAD_NAME_GAP
            else:
                surface.blit(self.portrait_shown, (box.x + 16, box.y + 14))

        if self.speaker:
            # jmenovka ma vlastni ramecek nad oknem - driv lezela pres horni
            # hranu a ta ji podtrhavala
            tag = self.name_font.render(self.speaker, color("gold"))
            plate = pygame.Rect(0, 0, tag.get_width() + 28, tag.get_height() + 12)
            plate.bottomleft = (name_x, box.y + 6)
            draw_box(surface, plate)
            surface.blit(tag, (plate.x + 14, plate.y + 6))

        visible = self.page[: int(self.shown)]
        y = box.y + 22
        max_lines = max(1, (box.height - 22) // LINE_SPACING)
        for line in wrap_px(visible, self.font, self._text_width(box))[:max_lines]:
            rendered = self.font.render(line, color("parchment"))
            surface.blit(rendered, (text_x, y))
            y += LINE_SPACING

        if self.page_finished:
            # blikajici trojuhelnik = pokracuj; u vice stran i pocitadlo
            if (pygame.time.get_ticks() // 400) % 2 == 0:
                cx, cy = box.right - 26, box.bottom - 20
                pygame.draw.polygon(
                    surface, color("gold"), [(cx - 7, cy - 5), (cx + 7, cy - 5), (cx, cy + 5)]
                )
            if len(self.pages) > 1:
                counter = fonts.get(16).render(
                    f"{self.index + 1}/{len(self.pages)}", color("text_dim")
                )
                surface.blit(counter, (box.right - 44 - counter.get_width(), box.bottom - 24))


BOX_BORDER = 12     # sirka rohu dodaneho textboxu, ktera se pri natazeni nemeni
TEXTBOX_CLEAN = "textbox:clean"


def _clean_textbox() -> str:
    """Predloha textboxu ma v pravem dolnim rohu zapeceny bily trojuhelnik
    (sipku "pokracuj"). Pri natazeni by z nej byl velky klin, proto se ram
    sklada z leve poloviny a jejiho zrcadla - sipka se kresli zvlast."""
    if art.cached(TEXTBOX_CLEAN) is None:
        source = art.load(art.TEXTBOX_DARK)
        if source is None:
            return art.TEXTBOX_DARK
        half = source.get_width() // 2
        left = source.subsurface((0, 0, half, source.get_height())).copy()
        clean = pygame.Surface((half * 2, source.get_height()), pygame.SRCALPHA)
        clean.blit(left, (0, 0))
        clean.blit(pygame.transform.flip(left, True, False), (half, 0))
        art.store(TEXTBOX_CLEAN, clean)
    return TEXTBOX_CLEAN


def draw_box(surface: pygame.Surface, rect: pygame.Rect) -> None:
    """Okno z dodaneho textboxu (assets/textbox_styles), natazene 9-slice.

    Kdyz sprite chybi, kresli se tmave okno s dvojitym ramem jako v Undertale.
    """
    frame = art.nine_slice(_clean_textbox(), rect.size, BOX_BORDER)
    if frame is not None:
        surface.blit(frame, rect.topleft)
        return
    panel = pygame.Surface(rect.size, pygame.SRCALPHA)
    panel.fill((*color("cave_deep"), 236))
    surface.blit(panel, rect.topleft)
    pygame.draw.rect(surface, color("parchment"), rect, 3)
    pygame.draw.rect(surface, color("cave_deep"), rect.inflate(-6, -6), 2)
    pygame.draw.rect(surface, color("gold_dark"), rect.inflate(-10, -10), 1)


def draw_prompt(surface: pygame.Surface, x: int, y: int, text: str = "E") -> None:
    """Mala bublina nad NPC, ze se s nim da mluvit."""
    font = fonts.get(18)
    label = font.render(text, color("cave_deep"))
    pad = 6
    box = pygame.Rect(0, 0, label.get_width() + pad * 2, label.get_height() + pad)
    box.midbottom = (x, y)
    bob = (pygame.time.get_ticks() // 250) % 2
    box.y -= bob * 2
    pygame.draw.rect(surface, color("parchment"), box, border_radius=4)
    pygame.draw.rect(surface, color("gold_dark"), box, 1, border_radius=4)
    surface.blit(label, (box.x + pad, box.y + pad // 2))

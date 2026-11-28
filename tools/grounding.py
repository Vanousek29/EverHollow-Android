"""Kontrola, jestli veci v levelech opravdu stoji na zemi.

Lucerny, dvere, tlacitka i sloupy se driv kreslily o par pixelu nad travou:
dodane kresby maji pod sebou prusvitne smeti (stin, prach, zar) a orez se
podle nej ridil. Tady se kazda stojici vec vykresli sama na pruhlednou
plochu a zmeri se, kde ma nejnizsi kryci pixel - a ten se porovna s povrchem
zeme pod ni.

    nad zemi (zaporne cislo)    vec levituje
    0 az SINK_MAX               stoji v trave, jak ma
    vic                         je zaborena moc hluboko

Spusteni:  python tools/grounding.py
"""

import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

SOLID = 120          # stejny prah jako art.SOLID_ALPHA - slabsi pixely jsou stin
SINK_MAX = 6         # hloubeji uz to nevypada jako "v trave", ale "v zemi"
PAD = 160            # okraj kolem veci, aby se vesla cela


class LocalCamera:
    """Kamera, ktera posune svet tak, aby `origin` byl v bode (PAD, PAD)."""

    def __init__(self, origin: tuple[int, int]):
        self.x = origin[0] - PAD
        self.y = origin[1] - PAD

    def apply(self, rect: pygame.Rect) -> pygame.Rect:
        return pygame.Rect(rect.x - int(self.x), rect.y - int(self.y), rect.width, rect.height)


def lowest_solid(surface: pygame.Surface) -> int | None:
    """Nejnizsi radek s kryci kresbou, nebo None, kdyz je plocha prazdna."""
    rects = pygame.mask.from_surface(surface, SOLID).get_bounding_rects()
    if not rects:
        return None
    return max(rect.bottom for rect in rects) - 1


def measure(draw, ground: tuple[int, int], ticks=(0,)) -> int | None:
    """Nejhorsi odstup paticky od zeme v pixelech (zaporne = visi ve vzduchu).

    `draw(surface, camera)` vec nakresli; `ticks` jsou casy, ve kterych se to
    zkusi - postavy dychaji, takze se meri vic snimku."""
    real_ticks = pygame.time.get_ticks
    worst = None
    try:
        for tick in ticks:
            pygame.time.get_ticks = lambda tick=tick: tick
            surface = pygame.Surface((PAD * 2, PAD * 2), pygame.SRCALPHA)
            draw(surface, LocalCamera(ground))
            bottom = lowest_solid(surface)
            if bottom is None:
                continue
            # ground je v lokalnich souradnicich na radku PAD; pixel PAD je
            # prvni radek pod povrchem, takze stojici vec ma bottom >= PAD
            offset = bottom - (PAD - 1)
            if worst is None or offset < worst:
                worst = offset
    finally:
        pygame.time.get_ticks = real_ticks
    return worst


def items(level, player_class):
    """(popis, kresleni, bod na zemi, casy) pro vsechno, co v levelu stoji."""
    found = []
    for prop in level.props:
        found.append((f"{prop.kind} {os.path.basename(prop.source)}", prop.draw, prop.ground, (0,)))
    for chest in level.chests:
        found.append(("truhla", chest.draw, chest.rect.midbottom, (0,)))
    if level.door is not None:
        door = level.door
        found.append(("dvere", lambda s, c: door.draw(s, c, False),
                      (door.rect.centerx, door.rect.bottom + 2), (0,)))
    breaths = tuple(range(0, 1600, 80))
    for person in level.npcs:
        found.append((f"postava {person.persona}", lambda s, c, p=person: p.draw(s, c),
                      person.rect.midbottom, breaths))
    for plate in level.plates:
        found.append(("tlacitko", plate.draw, plate.rect.midbottom, (0,)))
    for lever in level.levers:
        found.append(("paka", lambda s, c, l=lever: l.draw(s, c), lever.rect.midbottom, (0,)))
    for spring in level.springs:
        found.append(("mustek", spring.draw, (spring.rect.centerx, spring.ground), (0,)))
    for portal in level.portals:
        found.append(("brana", portal.draw, (portal.rect.centerx, portal.rect.bottom + 2), (0,)))
    for crate in level.crates:
        crate.on_ground = True
        found.append(("bedna", crate.draw, crate.rect.midbottom, (0,)))
    for sitter in level.sitters:
        found.append((f"zviratko {sitter.kind}", lambda s, c, t=sitter: t.draw(s, c, 0),
                      (sitter.rect.centerx, sitter.rect.bottom - 2), (0,)))
    if level.passage is not None:
        passage = level.passage
        found.append(("oblouk", lambda s, c: passage.draw(s, c, 0), passage.rect.midbottom, (0,)))
    for statue in level.statues:
        found.append((f"socha {statue.act}", lambda s, c, t=statue: t.draw(s, c, 0),
                      statue.base.midbottom, (0,)))
    for spike in level.spikes[:1]:
        found.append(("bodce", spike.draw, spike.rect.midbottom, (0,)))

    hero = player_class(*level.player_spawn)
    hero.on_ground = True
    found.append(("hrac", hero.draw, hero.rect.midbottom, (0,)))
    return found


def check_level(level, player_class) -> list[str]:
    problems = []
    for label, draw, ground, ticks in items(level, player_class):
        offset = measure(draw, ground, ticks)
        if offset is None:
            continue
        col, row = ground[0] // 32, ground[1] // 32
        if offset < 0:
            problems.append(f"{label} u ({col},{row}) visi {-offset} px nad zemi")
        elif offset > SINK_MAX:
            problems.append(f"{label} u ({col},{row}) je {offset} px pod povrchem")

    # ostruvky: hrac na nich stoji v trave, ne nad ni ani v hline pod ni
    for isle in level.isles:
        surface = pygame.Surface((PAD * 2 + isle.width, PAD * 2), pygame.SRCALPHA)
        if not isle.draw(surface, LocalCamera((isle.x, isle.y))):
            continue
        offset = first_full_row(surface) - PAD
        if not 0 <= offset <= SINK_MAX:
            problems.append(
                f"ostruvek u ({isle.x // 32},{isle.y // 32}): trava je {offset} px od plosiny"
            )
    return problems


def first_full_row(surface: pygame.Surface, share: float = 0.7) -> int:
    """Prvni radek, ktery je z vetsi casti kryci - povrch travy ostruvku."""
    box = surface.get_bounding_rect()
    for y in range(box.top, box.bottom):
        row = surface.subsurface((box.x, y, box.width, 1))
        filled = pygame.mask.from_surface(row, SOLID).count()
        if filled >= box.width * share:
            return y
    return box.top


def main() -> int:
    pygame.init()
    pygame.display.set_mode((320, 240))

    from src import level as level_module
    from src.player import Player

    levels = [level_module.load_training()]
    index = 1
    while level_module.level_exists(index):
        levels.append(level_module.load_level(index))
        index += 1

    failures = 0
    for level in levels:
        problems = check_level(level, Player)
        tag = "cviciste" if level.is_training else f"level {level.index:>2}"
        if problems:
            failures += 1
            print(f"LEVITUJE  {tag}  '{level.name}'")
            for line in problems:
                print("   -", line)
        else:
            print(f"OK  {tag}  '{level.name}'  vse stoji na zemi")

    pygame.quit()
    print()
    print("Nic nelevituje." if not failures else f"Levelu s problemem: {failures}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())

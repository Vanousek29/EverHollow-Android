"""Globalni konstanty a barevna paleta hry EverHollow."""

# --- Okno a vykreslovani ---
TILE_SIZE = 32
SCREEN_WIDTH = 960
SCREEN_HEIGHT = 640
FPS = 60
TITLE = "EverHollow"

# --- Fyzika (v pixelech za snimek) ---
GRAVITY = 0.75
MAX_FALL_SPEED = 16.0
PLAYER_SPEED = 4.5
PLAYER_ACCEL = 0.9
PLAYER_FRICTION = 0.75
JUMP_SPEED = -13.5
# Rayman-like: kratky skok pri brzkem pusteni tlacitka
JUMP_CUT_MULTIPLIER = 0.45
# Male tolerance, aby ovladani nebylo frustrujici
COYOTE_TIME = 6      # snimku po opusteni zeme, kdy jde jeste skocit
JUMP_BUFFER = 6      # snimku pred dopadem, kdy se skok zapamatuje
# Vznaseni (Rayman vrtulnik) - pomaly pad pri drzeni skoku ve vzduchu
GLIDE_FALL_SPEED = 2.2
# Sek pod sebe (pogo jako v Hollow Knight) - odraz po zasahu je skoro skok
POGO_BOUNCE = -12.0
# Dash - odmena za bosse prvniho aktu (src/stats.py, Inventory.abilities)
DASH_SPEED = 12.0
DASH_FRAMES = 6      # jak dlouho dash trva
DASH_COOLDOWN = 5 * FPS  # pet sekund po skonceni dashe

# --- Progrese ---
LEVELS_PER_ACT = 7   # 5 bezne levely, 6. trh, 7. boss
MARKET_EVERY = 6     # sesty level aktu je trh
BOSS_EVERY = 7       # sedmy level aktu je boss


def act_of(index: int) -> int:
    """Cislo aktu (1-3) pro dany level."""
    return (index - 1) // LEVELS_PER_ACT + 1


def is_market_level(index: int) -> bool:
    return index % LEVELS_PER_ACT == MARKET_EVERY


def is_boss_level(index: int) -> bool:
    return index % LEVELS_PER_ACT == 0
PLAYER_MAX_HP = 5
INVULN_FRAMES = 60   # neporazitelnost po zasahu

# --- Vlastni barevna paleta (tepla, kontrastni; NE cernobila) ---
PALETTE = {
    "void": (18, 14, 28),         # pozadi nejhlubsi vrstvy
    "bg_deep": (32, 24, 48),      # pozadi levelu
    "bg_mid": (52, 38, 72),       # vzdalene kulisy
    "bg_near": (78, 54, 96),      # blizke kulisy
    "stone": (104, 82, 122),      # bloky - telo
    "stone_lit": (146, 118, 158),  # bloky - horni hrana
    "stone_dark": (66, 50, 84),   # bloky - stin
    "moss": (96, 168, 122),       # dekorace / bezpecne plochy
    # hrac je svrzeny archandel - svetle roucho, zlaty lem, potrhana kridla
    "player": (240, 196, 128),    # zustava jako zaloha
    "player_dark": (188, 132, 92),
    "player_eye": (34, 26, 44),
    "angel_robe": (242, 238, 230),
    "angel_robe_dark": (198, 192, 212),
    "angel_skin": (246, 214, 178),
    "angel_skin_dark": (206, 168, 134),
    "angel_hair": (86, 70, 112),
    "angel_halo": (250, 226, 132),
    "angel_wing": (252, 250, 246),
    "angel_wing_dark": (206, 202, 224),
    "angel_trim": (232, 196, 108),
    "coin": (244, 206, 84),
    "coin_dark": (198, 148, 44),
    "key": (128, 220, 232),
    "door": (176, 106, 168),
    "door_locked": (96, 66, 100),
    "spike": (232, 96, 104),
    "enemy": (214, 96, 148),
    "enemy_dark": (150, 56, 104),
    "boss": (226, 84, 84),
    "hp": (232, 96, 104),
    "hp_empty": (66, 50, 84),
    "text": (240, 234, 226),
    "text_dim": (162, 148, 172),
    "accent": (128, 220, 232),

    # hlina + trava - bloky, na kterych stoji coiny (i v menu)
    # tlumenejsi, prirodnejsi zelen - ne krikava travnikova
    "grass_light": (156, 180, 112),
    "grass": (120, 148, 86),
    "grass_dark": (88, 112, 66),
    "dirt_light": (152, 110, 78),
    "dirt": (118, 82, 58),
    "dirt_dark": (86, 58, 42),
    "pebble": (160, 124, 96),

    # liany na pozadi
    "vine": (86, 140, 90),
    "vine_dark": (58, 102, 68),
    "leaf": (122, 184, 110),
    "leaf_dark": (78, 138, 88),

    # podzemi - prosvetlena hlina, ne tmavy sklep
    "soil_sky": (214, 226, 236),    # prouzek denniho svetla uplne nahore
    "soil_top": (176, 136, 96),     # ornice hned pod povrchem
    "soil_mid": (140, 102, 70),
    "soil_low": (112, 80, 56),
    "soil_deep": (88, 62, 46),      # nejhloubeji
    "strata_light": (164, 124, 88),
    "strata_dark": (104, 74, 52),
    "root": (122, 92, 58),
    "root_dark": (92, 66, 42),
    "sun_shaft": (255, 244, 206),
    "shadow": (54, 36, 28),

    # modra jeskyne podle predlohy menu - pozadi levelu i menu
    "cave_deep": (16, 22, 48),
    "cave_mid": (28, 40, 78),
    "cave_light": (52, 76, 126),
    "cave_glow": (196, 216, 255),
    "wood": (122, 80, 52),
    "wood_light": (158, 108, 68),
    "wood_dark": (78, 50, 34),
    "gold": (238, 196, 106),
    "gold_dark": (168, 126, 56),
    "parchment": (246, 238, 214),
    "lantern_glow": (255, 206, 128),
    "rune": (150, 226, 255),

    # puzzle prvky
    "crack": (74, 50, 34),          # praskliny v rozbitne zdi
    "stone_in_dirt": (150, 138, 128),
    "chest_wood": (150, 102, 60),
    "chest_wood_dark": (104, 68, 40),
    "chest_metal": (226, 190, 108),
}


# --- Heavenly paleta pro menu / nebeske obrazovky ---
# Teple svetlo shora (brana), chladny opar dole, utesy jako tmava silueta.
HEAVEN = {
    "sky_top": (255, 247, 226),
    "sky_high": (250, 230, 192),
    "sky_mid": (232, 216, 206),
    "sky_low": (202, 208, 226),
    "sky_bottom": (166, 176, 208),
    "haze": (255, 250, 236),

    "cloud": (255, 253, 246),
    "cloud_shade": (226, 224, 236),

    "cliff_lit": (132, 122, 158),
    "cliff": (92, 84, 122),
    "cliff_dark": (60, 54, 88),
    "cliff_edge": (170, 158, 186),

    "gate_stone": (248, 236, 206),
    "gate_shade": (214, 192, 158),
    "gate_glow": (255, 246, 214),
    "gate_core": (255, 252, 240),

    # slunce - vykukuje jen kousek nad hornim okrajem
    "sun_core": (255, 253, 242),
    "sun_body": (255, 240, 190),
    "sun_rim": (252, 220, 148),
    "sun_ray": (255, 246, 214),

    "coin": (246, 208, 96),
    "coin_dark": (206, 152, 48),
    "coin_shine": (255, 244, 206),

    "title": (252, 230, 158),
    "title_outline": (58, 50, 84),
    "title_shadow": (120, 104, 148),

    "item": (72, 64, 104),
    "item_selected": (58, 50, 84),
    "item_dim": (140, 132, 164),
}


def color(name: str) -> tuple:
    """Bezpecny pristup do palety."""
    return PALETTE[name]


def heaven(name: str) -> tuple:
    """Barva z heavenly palety (menu)."""
    return HEAVEN[name]

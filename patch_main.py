"""Opravi prechod do souboje v main.py (Undertale: ! -> cernobily zablesk -> srdce -> BOJ).

Spusteni z korene projektu:   python patch_main.py
Zalohu najdes v main.py.bak. Skript se da pustit jen jednou - podruhe se zastavi.
"""
import re
import shutil
import sys

PATH = sys.argv[1] if len(sys.argv) > 1 else "main.py"

raw = open(PATH, newline="", encoding="utf-8").read()
crlf = "\r\n" in raw
text = raw.replace("\r\n", "\n")

if "_snapshot_world" in text:
    sys.exit("main.py uz je opraveny, nic se nedelo.")


def sub(pattern, repl):
    """Nahradi presne jeden vyskyt, jinak skript skonci a nic nezmeni."""
    global text
    new, n = re.subn(pattern, lambda m: repl.replace("\\1", m.group(1)) if m.groups() else repl,
                     text, count=0, flags=re.M)
    if n != 1:
        sys.exit(f"Nenasel jsem presne jedno misto ({n}x) pro: {pattern}\n"
                 "Posli mi aktualni main.py a upravim skript.")
    text = new


# 1. import
sub(r"^(import sys\n)", "import sys\nfrom pathlib import Path\n")

# 2. konstanty
sub(r"^(BLINK_FRAMES = 30)",
    "FLASH_FRAMES = 24        # cernobily zablesk: cb, cerna, inverze, cerna\n"
    "SFX_DIR = Path(__file__).parent / \"assets\" / \"sounds\" / \"encounter\"   # alert.wav, flash.wav\n"
    "\\1")

# 3. promenne v __init__
sub(r"^(        self\.alert = False[^\n]*\n)",
    "\\1        self.flash_mono = None       # snimek sveta cernobile (zablesk pred soubojem)\n"
    "        self.flash_inverted = None   # a jeho inverze\n"
    "        self._sounds = {}\n")

# 4. zvuk, kdyz zacne zablesk po vykricniku
sub(r"^(            self\.transition \+= 1\n)",
    "\\1            if self.alert and self.transition == ALERT_FRAMES:\n"
    "                self._sfx(\"flash\")\n")

# 5. _begin_battle: snimek sveta a zvuk
sub(r"^(        self\.state = ENCOUNTER\n)",
    "\\1        self._snapshot_world()\n"
    "        self._sfx(\"alert\" if alert else \"flash\")\n")

# 6. delka prechodu
sub(r"return \(ALERT_FRAMES if self\.alert else 0\) \+ BLINK_FRAMES \+ FLY_FRAMES",
    "return (ALERT_FRAMES if self.alert else 0) + FLASH_FRAMES + BLINK_FRAMES + FLY_FRAMES")

# 7. pomocne metody (pred _game_over)
sub(r"^(    def _game_over\(self\) -> None:)",
    '''    def _sfx(self, name: str) -> None:
        """Prehraje SFX_DIR/<name>.wav (nebo .ogg). Chybejici soubor se tise preskoci."""
        if not pygame.mixer.get_init():
            return
        if name not in self._sounds:
            self._sounds[name] = None
            for ext in (".wav", ".ogg"):
                try:
                    self._sounds[name] = pygame.mixer.Sound(str(SFX_DIR / (name + ext)))
                    break
                except (pygame.error, FileNotFoundError):
                    continue
        if self._sounds[name] is not None:
            self._sounds[name].play()

    def _snapshot_world(self) -> None:
        """Svet bez HUD jako cernobily a invertovany snimek pro zablesk."""
        self._draw_world()
        grayscale = getattr(pygame.transform, "grayscale", None)   # pygame >= 2.1.4
        if grayscale is not None:
            mono = grayscale(self.canvas)
        else:
            mono = self.canvas.copy()
            mono.fill((255, 255, 255), special_flags=pygame.BLEND_RGB_MULT)
        inverted = pygame.Surface(mono.get_size())
        inverted.fill((255, 255, 255))
        inverted.blit(mono, (0, 0), special_flags=pygame.BLEND_RGB_SUB)
        self.flash_mono, self.flash_inverted = mono, inverted

\\1''')

# 8. kresleni prechodu: zablesk pred blikanim srdce
sub(r"^        self\.canvas\.fill\(\(0, 0, 0\)\)\n        heart = self\._heart\(HEART_SIZE\)\n"
    r"        if heart is None:\n            return\n        k = t - alert\n()",
    '''        heart = self._heart(HEART_SIZE)
        k = t - alert
        if k < FLASH_FRAMES:
            step = k // 6                       # 0 cb, 1 cerna, 2 inverze, 3 cerna
            if step % 2 == 0 and self.flash_mono is not None:
                self.canvas.blit(self.flash_mono if step == 0 else self.flash_inverted, (0, 0))
            else:
                self.canvas.fill((0, 0, 0))
            if heart is not None:
                self.canvas.blit(heart, heart.get_rect(center=self.heart_from))
            return
        self.canvas.fill((0, 0, 0))
        if heart is None:
            return
        k -= FLASH_FRAMES
''')

# 9. srdce leti na tlacitko BOJ jako v Undertale
sub(r"^        goal = \(VIEW\.center_x, battle_module\.BOX_TOP \+ battle_module\.BOX_H // 2\)\n",
    "        goal = battle_module.fight_button_heart()\n")

shutil.copy(PATH, PATH + ".bak")
open(PATH, "w", newline="", encoding="utf-8").write(text.replace("\n", "\r\n") if crlf else text)
print("Hotovo. Zaloha: " + PATH + ".bak")

"""Uvodni video pri nove hre a prichod do sveta po nem.

Prubeh:
    Intro     prehraje se assets/intro/*.mp4 az do konce - srdce na konci
              zhasne samo - a chvili zustane cerna. Tempo videa drzi hodiny,
              ne pocet snimku hry (video ma 30 snimku za sekundu, hra 60).
    Arrival   uz ve hre (stav ARRIVAL v main.py): svet se rozsviti s kamerou
              nahore v mape a nad nim nazev hry jako v menu. Nazev zhasne,
              kamera sjede dolu na Rose a Rose promluvi.

Video dekoduje PyAV (`pip install av`) - pygame samo mp4 neprehraje. Kdyz
PyAV neni nainstalovane nebo video chybi, hra nespadne: po chvilce cerne se
rovnou rozsviti svet s nazvem.

Zvuk si intro bere ze stopy videa, a kdyz zadnou nema, ze samostatneho
souboru vedle nej v assets/intro/ - PyAV precte i formaty, ktere pygame samo
neumi, treba .webm z Chrome. Kdyz tam neni ani ten, hraje pod videem hudba z
assets/sounds/Intro/ a ztlumi se, kdyz se mistnost pred srdcem zatemni.
"""

import os

import pygame

from src import assets, fonts, keybinds, lighting
from src.config import CONFIG
from src.menu import draw_title, title_light
from src.settings import color
from src.view import VIEW

INTRO_DIR = os.path.join(assets.ASSET_DIR, "intro")
AUDIO_TYPES = (".webm", ".opus", ".ogg", ".mp3", ".m4a", ".aac", ".wav", ".flac")

MUSIC_FADE_AT = 55.5        # s ve videu: mistnost zacina tmavnout, hudba s ni
MUSIC_FADE_MS = 2500
SKIP_FADE_MS = 1200
TAIL_FADE_MS = 600          # ztiseni zvuku intra, az se otevira svet
BLACK_HOLD = 50             # snimku cerne po konci videa, nez se otevre svet
SKIP_HINT = 180             # jak dlouho po stisku visi napoveda k preskoceni

# Prichod do sveta, ve snimcich hry (60 FPS)
WORLD_IN = 90               # svet se rozsviti z cerne, kamera stoji nahore
TITLE_START = 30            # nazev se zacne rozsvecovat o chvili pozdeji
TITLE_IN = 90
TITLE_HOLD = 150
TITLE_OUT = 70              # nazev zhasne...
PAN = 230                   # ...a pak kamera sjede dolu na Rose
PAN_START = TITLE_START + TITLE_IN + TITLE_HOLD + TITLE_OUT
TITLE_TOP = 0.26            # kde stoji nazev, jako zlomek vysky obrazovky


def find_video() -> str | None:
    """Prvni .mp4 ve slozce assets/intro/ - na jmenu souboru nezalezi."""
    if not os.path.isdir(INTRO_DIR):
        return None
    for entry in sorted(os.listdir(INTRO_DIR)):
        if entry.lower().endswith(".mp4"):
            return os.path.join(INTRO_DIR, entry)
    return None


def find_audio() -> str | None:
    """Prvni zvukovy soubor ve slozce assets/intro/, nebo None.

    Sem patri zvuk k intru, kdyz ho export videa zahodil - nahraje se vedle
    videa a nemusi se nic prevadet, dekoduje ho PyAV jako obraz.
    """
    if not os.path.isdir(INTRO_DIR):
        return None
    for entry in sorted(os.listdir(INTRO_DIR)):
        if entry.lower().endswith(AUDIO_TYPES):
            return os.path.join(INTRO_DIR, entry)
    return None


def to_surface(frame, size: tuple[int, int]) -> pygame.Surface:
    """Snimek z PyAV jako pygame obrazek v dane velikosti.

    Zmenseni a prevod barev dela ffmpeg (v C), v Pythonu se jen kopiruji
    bajty. Bez numpy: radky obrazu jsou v pameti zarovnane, takze kdyz je
    radek delsi nez sirka * 3, musi se ta vata na konci vynechat.
    """
    width, height = size
    plane = frame.reformat(width=width, height=height, format="rgb24").planes[0]
    row = width * 3
    data = memoryview(plane)
    if plane.line_size == row:
        pixels = data[: row * height].tobytes()
    else:
        stride = plane.line_size
        pixels = b"".join(data[y * stride: y * stride + row] for y in range(height))
    return pygame.image.frombytes(pixels, size, "RGB")


def load_audio(path: str | None):
    """Zvukova stopa videa jako jeden zvuk pro mixer, nebo None.

    None znamena, ze video zvuk nema (nebo ze ho neumime prevest) - pod
    videem pak hraje hudba z Intro/ jako driv. Stopa se dekoduje cela
    dopredu: minuta zvuku zabere asi 10 MB a sync s obrazem pak drzi mixer
    sam, bez dolevani po kouscich za behu.
    """
    init = pygame.mixer.get_init()
    if path is None or init is None:
        return None
    rate, size, channels = init
    if size != -16 or channels not in (1, 2):
        return None                 # neobvykly format mixeru neprevadime
    try:
        # az tady, stejne jako u obrazu - bez intra neni PyAV potreba
        import av
        from av.audio.resampler import AudioResampler
    except ImportError:
        return None

    container = None
    try:
        container = av.open(path)
        if not container.streams.audio:
            return None
        stream = container.streams.audio[0]
        stream.thread_type = "AUTO"
        resampler = AudioResampler(
            format="s16", layout="stereo" if channels == 2 else "mono", rate=rate,
        )
        chunks: list[bytes] = []
        frames = container.decode(stream)
        while True:
            frame = next(frames, None)
            for out in resampler.resample(frame):
                # plane je v pameti zarovnany, takze muze byt delsi nez
                # vzorky v nem - vata na konci do zvuku nepatri
                used = out.samples * channels * 2
                chunks.append(memoryview(out.planes[0])[:used].tobytes())
            if frame is None:
                break               # None resampler dolil, konec stopy
    except Exception:  # noqa: BLE001 - rozbity zvuk nesmi shodit hru
        return None
    finally:
        if container is not None:
            try:
                container.close()
            except Exception:  # noqa: BLE001
                pass

    if not chunks:
        return None
    try:
        return pygame.mixer.Sound(buffer=b"".join(chunks))
    except pygame.error:
        return None


def dim(surface: pygame.Surface, level: float) -> None:
    """Ztmavi obraz: 1 = beze zmeny, 0 = cerna."""
    if level >= 1.0:
        return
    k = max(0, int(255 * level))
    surface.fill((k, k, k), special_flags=pygame.BLEND_RGB_MULT)


class Intro:
    """Uvodni video. Kdyz je `finished`, main.py nacte prvni level."""

    def __init__(self):
        self.hint_font = fonts.get(18)
        self.path: str | None = None
        self.container = None
        self.stream = None
        self.frames = None          # generator dekoderu
        self.upcoming = None        # (cas, snimek) - dalsi snimek, ceka na svuj cas
        self.decoded = 0
        self.video_size = (1920, 1080)
        self.image: pygame.Surface | None = None    # prave zobrazeny snimek

        self.black = 0              # snimky cerne po konci videa
        self.hint = 0
        self.music_fading = False
        self.sound = None           # zvukova stopa videa, kdyz ji video ma
        self.channel = None         # kanal mixeru, na kterem hraje

        self.playing = self._open()
        if self.playing:
            # Zvuk jde na radu driv nez cas videa: dekodovani stopy chvili
            # trva a obraz by jinak o tu chvili zvuku utekl.
            self._start_sound()
            self.started = pygame.time.get_ticks()
        else:
            assets.stop_music(1500)

    # --- Video ---
    def _open(self) -> bool:
        path = find_video()
        if path is None:
            return False
        try:
            # az tady: import trva desetinu sekundy a bez intra neni potreba
            import av
        except ImportError:
            return False
        try:
            self.container = av.open(path)
            self.stream = self.container.streams.video[0]
            self.stream.thread_type = "AUTO"    # dekoduje se ve vlaknech na pozadi
            context = self.stream.codec_context
            self.video_size = (context.width or 1920, context.height or 1080)
            self.frames = self.container.decode(self.stream)
        except Exception:  # noqa: BLE001 - rozbite video nesmi shodit hru
            self._close()
            return False
        self.upcoming = self._decode()
        if self.upcoming is None:
            self._close()
            return False
        self.path = path
        return True

    # --- Zvuk ---
    def _start_sound(self) -> None:
        """Rozehraje zvuk intra, nebo misto nej hudbu z assets/sounds/Intro/.

        Nejdriv zkusi stopu ve videu, pak samostatny soubor vedle nej.
        Hlasitost se vezme z nastaveni jednou na zacatku - behem intra se do
        nastaveni nejde dostat, takze neni co dorovnavat.
        """
        self.sound = load_audio(self.path)
        if self.sound is None:
            self.sound = load_audio(find_audio())
        if self.sound is None:
            assets.play_music(assets.resolve_intro_music(), fade_in_ms=1500, loops=0)
            return
        self.sound.set_volume(CONFIG.music_gain)
        self.channel = self.sound.play()

    def _decode(self) -> tuple[float, object] | None:
        """Dalsi snimek videa s casem, nebo None na konci videa."""
        try:
            frame = next(self.frames)
        except Exception:  # noqa: BLE001 - konec i poskozeny snimek = konec videa
            return None
        self.decoded += 1
        if frame.time is not None:
            return frame.time, frame
        # bez casove znacky se cas dopocita z poradi snimku
        rate = float(self.stream.average_rate or 30)
        return (self.decoded - 1) / rate, frame

    def _close(self) -> None:
        if self.container is not None:
            try:
                self.container.close()
            except Exception:  # noqa: BLE001
                pass
        self.container = None
        self.frames = None
        self.upcoming = None

    def _play(self, now: float) -> None:
        """Dekoduje az ke snimku, ktery patri do casu `now`.

        Na obrazek se prevede jen ten posledni - kdyz hra na chvili zamrzne,
        video snimky preskoci, misto aby se zpozdilo za hudbou.
        """
        # Hudba z Intro/ se ztlumi, az kdyz mistnost pred srdcem tmavne.
        # Vlastni zvuk videa se nechava hrat - do cizi stopy nemame co mluvit.
        if self.sound is None and not self.music_fading and now >= MUSIC_FADE_AT:
            self._fade_music(MUSIC_FADE_MS)

        shown = None
        while self.upcoming is not None and self.upcoming[0] <= now:
            shown = self.upcoming
            self.upcoming = self._decode()
        if shown is not None:
            self.image = to_surface(shown[1], self._area().size)
        if self.upcoming is None:
            self._stop()

    def _stop(self) -> None:
        """Konec videa - dal uz jen cerna.

        Zvuk intra se tu nechava hrat: nahrava se zvlast, takze byva o chlup
        delsi nez obraz a ten konec patri do cerne. Ztisi se az pred svetem.
        """
        self.playing = False
        self.image = None
        if not self.music_fading:
            self._fade_music(MUSIC_FADE_MS)
        self._close()

    def _fade_music(self, ms: int) -> None:
        """Ztisi hudbu z assets/sounds/Intro/."""
        self.music_fading = True
        assets.stop_music(ms)

    def _fade_sound(self, ms: int) -> None:
        """Ztisi zvuk intra, pokud nejaky hraje."""
        if self.channel is not None:
            self.channel.fadeout(ms)

    def skip(self) -> None:
        """Preskoceni videa: rovnou do cerne, ze ktere se otevre svet."""
        if self.playing:
            self._fade_music(SKIP_FADE_MS)
            self._fade_sound(SKIP_FADE_MS)
            self._stop()

    # --- Beh ---
    @property
    def finished(self) -> bool:
        return not self.playing and self.black >= BLACK_HOLD

    def handle_event(self, event) -> None:
        """Prvni stisk jen ukaze napovedu, video preskoci az dalsi potvrzeni.

        Kdo v menu odklepne Novou hru dvakrat, intro tim neprejede.
        """
        if event.type != pygame.KEYDOWN or not self.playing:
            return
        if self.hint > 0 and keybinds.matches(event.key, "confirm", "cancel", "jump"):
            self.skip()
        else:
            self.hint = SKIP_HINT

    def update(self) -> None:
        if self.hint > 0:
            self.hint -= 1
        if self.playing:
            self._play((pygame.time.get_ticks() - self.started) / 1000)
        else:
            self.black += 1
            if self.black == BLACK_HOLD:
                # svet se otevira, zbytek zvuku do nej uz nepatri
                self._fade_sound(TAIL_FADE_MS)

    # --- Kresleni ---
    def _area(self) -> pygame.Rect:
        """Kam patri video: cele videt, zbytek obrazovky cerny."""
        width, height = self.video_size
        scale = min(VIEW.width / width, VIEW.height / height)
        rect = pygame.Rect(0, 0, round(width * scale), round(height * scale))
        rect.center = (VIEW.center_x, VIEW.height // 2)
        return rect

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill((0, 0, 0))
        if self.image is not None:
            surface.blit(self.image, self.image.get_rect(center=self._area().center))
        if self.playing and self.hint > 0:
            text = self.hint_font.render(
                f"{keybinds.describe('confirm')} = přeskočit", color("text_dim")
            )
            text.set_alpha(min(255, self.hint * 8))     # na konci se rozplyne
            surface.blit(text, (VIEW.width - text.get_width() - 24,
                                VIEW.height - text.get_height() - 20))


def make_intro():
    """Vrati prehravac intra podle platformy.

    Na Androidu PyAV (`import av`) neni k dispozici, takze se misto nej pouzije
    predrenderovana sekvence snimku + zvuk (android/intro_player.py), pokud ji
    `tools/prerender_intro.py` vyrobil a je v APK. Jinak (a vzdy na PC) se
    pouzije puvodni Intro s PyAV. Rozhrani obou je stejne (finished, update,
    draw, handle_event, skip), takze main.py si nevsimne rozdilu.
    """
    try:
        from android import platform as _plat
        from android.intro_player import FramesIntro
    except Exception:  # noqa: BLE001 - chybejici modul nesmi shodit hru
        return Intro()
    if _plat.is_android() and FramesIntro.available():
        return FramesIntro()
    return Intro()


class Arrival:
    """Konec intra uz ve hre: svet a nazev, pak sjezd kamery na Rose.

    Sama kameru nehybe - rika jen, jak daleko ma sjet (`pan`, 0 = horni
    okraj mapy, 1 = u Rose). Kameru posouva main.py, protoze zna level.
    """

    def __init__(self):
        self.time = 0
        self.title_font = fonts.get(72)
        # zare za nazvem jako v menu; tma se nepridava, svet ma vlastni
        self.scene = lighting.LightScene(darkness=0)
        self.glow: pygame.Surface | None = None
        self.layer: pygame.Surface | None = None

    @property
    def finished(self) -> bool:
        return self.time >= PAN_START + PAN

    @property
    def pan(self) -> float:
        """Jak daleko kamera sjela - rozjede se a zase dobrzdi."""
        t = max(0.0, min(1.0, (self.time - PAN_START) / PAN))
        return t * t * (3 - 2 * t)

    def _title_level(self) -> float:
        t = self.time - TITLE_START
        if t <= 0:
            return 0.0
        if t < TITLE_IN:
            rise = t / TITLE_IN
            return 1 - (1 - rise) ** 2      # rychle se chytne, pomalu dojede
        t -= TITLE_IN + TITLE_HOLD
        if t <= 0:
            return 1.0
        return max(0.0, 1 - t / TITLE_OUT)

    def update(self) -> None:
        self.time += 1

    def draw(self, surface: pygame.Surface) -> None:
        """Kresli se pres hotovy svet: ztmaveni, pak zare a nazev."""
        dim(surface, min(1.0, self.time / WORLD_IN))
        level = self._title_level()
        if level <= 0:
            return

        size = surface.get_size()
        if self.layer is None or self.layer.get_size() != size:
            self.glow = pygame.Surface(size)
            self.layer = pygame.Surface(size, pygame.SRCALPHA)
        top = int(VIEW.height * TITLE_TOP)

        # Zare se pricita (jako v menu). Pri pricitani se alfa nebere,
        # takze se slabsi zare dela ztmavenim cele vrstvy.
        self.glow.fill((0, 0, 0))
        self.scene.clear()
        self.scene.add(title_light(VIEW.center_x, top))
        self.scene.render(self.glow, self.time)
        dim(self.glow, level)
        surface.blit(self.glow, (0, 0), special_flags=pygame.BLEND_RGB_ADD)

        self.layer.fill((0, 0, 0, 0))
        draw_title(self.layer, self.title_font, VIEW.center_x, top, self.time)
        self.layer.set_alpha(int(255 * level))
        surface.blit(self.layer, (0, 0))

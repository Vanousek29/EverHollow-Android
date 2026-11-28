"""Aktualni velikost herniho pohledu.

Vyska je pevna (640 px), takze postava i skoky maji vzdy stejne meritko.
Sirka se dopocita podle pomeru stran okna - diky tomu fullscreen vyplni
celou obrazovku, misto aby zbyly cerne pruhy po stranach. Na sirsim
monitoru je proste videt kousek sveta navic.

Vsechny obrazovky se kresli podle VIEW.width / VIEW.height, ne podle
konstant, aby zmena rozliseni nic neposunula.
"""

from src.settings import SCREEN_HEIGHT, SCREEN_WIDTH

WIDTH_MIN = SCREEN_WIDTH     # uzsi uz by se menu neveslo
WIDTH_MAX = 1760             # sirsi uz by davalo nefer vyhled dopredu


# Priblizeni kamery ve hre. Svet se kresli do mensiho platna a to se pak
# zvetsi, takze postava i teren jsou na obrazovce vetsi. Menu a HUD zoom
# nepouzivaji.
PREFERRED_WORLD_HEIGHT = SCREEN_HEIGHT / 1.55


class View:
    def __init__(self):
        self.width = SCREEN_WIDTH
        self.height = SCREEN_HEIGHT
        self.output_size = (SCREEN_WIDTH, SCREEN_HEIGHT)
        self.pixel_scale = 1
        self.fit(self.output_size)

    @property
    def size(self) -> tuple[int, int]:
        return self.width, self.height

    @property
    def world_width(self) -> int:
        """Sirka vyrezu sveta, ktery je pri zoomu videt."""
        return self.output_size[0] // self.pixel_scale

    @property
    def world_height(self) -> int:
        return self.output_size[1] // self.pixel_scale

    @property
    def world_size(self) -> tuple[int, int]:
        return self.world_width, self.world_height

    @property
    def center_x(self) -> int:
        return self.width // 2

    def fit(self, window: tuple[int, int]) -> bool:
        """Fit the interface to the window and the world to whole display pixels."""
        window_w, window_h = window
        if window_w <= 0 or window_h <= 0:
            return False
        previous = (self.width, self.output_size, self.pixel_scale)
        width = round(window_w * self.height / window_h)
        self.width = max(WIDTH_MIN, min(WIDTH_MAX, width - width % 2))
        fit = min(window_w / self.width, window_h / self.height)
        w = max(1, round(self.width * fit))
        h = max(1, round(self.height * fit))
        self.pixel_scale = max(1, round(h / PREFERRED_WORLD_HEIGHT))
        self.output_size = (w - w % self.pixel_scale, h - h % self.pixel_scale)
        return previous != (self.width, self.output_size, self.pixel_scale)


VIEW = View()

"""Start at the forest entrance, with a save slot isolated from the campaign."""
import os
from tempfile import TemporaryDirectory

if __name__ == "__main__":
    from _startup import ensure_dependencies
    ensure_dependencies(__file__)
    from main import Game
    from src import save, violet

    with TemporaryDirectory(prefix="everhollow-violet-") as slot:
        save.SAVE_PATH = os.path.join(slot, "savegame.json")
        game = Game()
        game.enter_level(violet.LEVEL)
        game.run()

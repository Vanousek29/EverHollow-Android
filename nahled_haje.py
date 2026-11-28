"""Start the playable grove preview next to Hollis using a temporary save slot."""

import os
from tempfile import TemporaryDirectory


def start_preview():
    from main import Game
    from src import save

    with TemporaryDirectory(prefix="everhollow-haj-") as session:
        original_path = save.SAVE_PATH
        try:
            save.SAVE_PATH = os.path.join(session, "savegame.json")
            game = Game()
            game.enter_level(2)
            hollis = next(
                person for person in game.level.npcs if person.persona == "farmer"
            )
            player = game.player
            player.rect.midbottom = (hollis.rect.centerx - 39, hollis.rect.bottom)
            player.spawn = player.rect.topleft
            player.facing = 1
            player.on_ground = True
            hollis.update(player)
            game.level.camera.update(player.rect, snap=True)
            game.banner_timer = 0
            game.run()
        finally:
            save.SAVE_PATH = original_path


if __name__ == "__main__":
    from _startup import ensure_dependencies

    ensure_dependencies()
    start_preview()

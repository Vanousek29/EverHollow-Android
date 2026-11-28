"""Playable standalone preview of the new bell pass, without touching saves."""

import os
from tempfile import TemporaryDirectory


def start_preview():
    from main import Game
    from src import save, violet

    original_path = save.SAVE_PATH
    with TemporaryDirectory(prefix='everhollow-bells-') as slot:
        try:
            save.SAVE_PATH = os.path.join(slot, 'savegame.json')
            game = Game()
            # The Slime Trio restores the Astral Seal in the previous chapter.
            game.inventory.violet_stage = violet.COMPLETE
            game.enter_level(violet.BELL_PASS)
            game.run()
        finally:
            save.SAVE_PATH = original_path


if __name__ == '__main__':
    from _startup import ensure_dependencies
    ensure_dependencies()
    start_preview()

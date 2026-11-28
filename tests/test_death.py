"""Smrt (src/death.py): strepy, prubeh a navrat do hry.

Spusteni z adresare source/:  python -m unittest tests.test_death
"""

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402

from src import assets, death, keybinds  # noqa: E402

pygame.init()
pygame.display.set_mode((1, 1))     # art.load potrebuje okno kvuli convert_alpha


def key_event(action: str) -> pygame.event.Event:
    return pygame.event.Event(pygame.KEYDOWN, key=keybinds.keys_for(action)[0], mod=0, unicode="")


def run(screen: death.DeathScreen, frames: int) -> None:
    for _ in range(frames):
        screen.update()


class HeartShatterTests(unittest.TestCase):
    def setUp(self):
        self.screen = death.DeathScreen(None, (480, 300), seed=3)

    def test_shards_are_the_whole_heart(self):
        """Kazdy pixel srdce patri prave do jednoho strepu - nic nezmizi ani se nezdvoji."""
        heart = death.heart_art()
        solid = sum(
            1
            for y in range(heart.get_height())
            for x in range(heart.get_width())
            if heart.get_at((x, y)).a >= death.SOLID_ALPHA
        )
        in_shards = sum(
            1
            for shard in self.screen.pieces
            for y in range(shard.image.get_height())
            for x in range(shard.image.get_width())
            if shard.image.get_at((x, y)).a > 0
        )
        self.assertEqual(solid, in_shards)

    def test_each_half_breaks_into_several_pieces(self):
        sides = [shard.side for shard in self.screen.pieces]
        self.assertGreaterEqual(sides.count(0), 3)
        self.assertGreaterEqual(sides.count(1), 3)

    def test_crack_runs_from_notch_to_tip(self):
        line = self.screen.line
        width, height = death.heart_art().get_size()
        self.assertEqual(line[0][1], 0.0)
        self.assertEqual(line[-1][1], float(height))
        self.assertTrue(all(0 < x < width for x, _ in line))

    def test_shards_fly_and_vanish_before_the_melody(self):
        run(self.screen, death.SHATTER_AT + 1)
        self.assertTrue(self.screen.shards)
        run(self.screen, death.MELODY_AT - death.SHATTER_AT - 1)
        self.assertFalse(self.screen.shards, "strepy maji zmizet, nez zacne melodie")

    def test_heart_stays_on_screen(self):
        """Pad do propasti: srdce vyjede zpod okraje a zustane cele videt."""
        screen = death.DeathScreen(None, (-500, 5000), pop_in=True, seed=1)
        x, y = screen.center
        self.assertGreaterEqual(x, death.MARGIN_X)
        self.assertLessEqual(y, 640 - death.MARGIN_BOTTOM)


class SequenceTests(unittest.TestCase):
    def test_keys_do_nothing_until_the_melody(self):
        screen = death.DeathScreen(None, (480, 300), seed=2)
        for _ in range(death.MELODY_AT - 1):
            screen.handle_event(key_event("confirm"))
            screen.handle_event(key_event("cancel"))
            screen.update()
        self.assertIsNone(screen.leaving)

    def test_confirm_finishes_text_then_retries(self):
        screen = death.DeathScreen(None, (480, 300), seed=2)
        run(screen, death.MELODY_AT + 5)
        screen.handle_event(key_event("confirm"))
        self.assertIsNone(screen.leaving, "prvni potvrzeni jen dopise text")
        screen.handle_event(key_event("confirm"))
        self.assertEqual(screen.choice, death.RETRY)
        run(screen, death.LEAVE + death.LEAVE_HOLD)
        self.assertTrue(screen.finished)

    def test_cancel_goes_to_menu(self):
        screen = death.DeathScreen(None, (480, 300), seed=2)
        run(screen, death.MELODY_AT + 1)
        screen.handle_event(key_event("cancel"))
        run(screen, death.LEAVE + death.LEAVE_HOLD)
        self.assertTrue(screen.finished)
        self.assertEqual(screen.choice, death.MENU)

    def test_draws_every_phase(self):
        backdrop = pygame.Surface((960, 640))
        backdrop.fill((40, 80, 120))
        screen = death.DeathScreen(backdrop, (480, 300), pop_in=True, seed=4)
        canvas = pygame.Surface((960, 640))
        for _ in range(death.MELODY_AT + 400):
            screen.update()
            screen.draw(canvas)


class MessageTests(unittest.TestCase):
    def test_no_line_starts_with_capital_hacek(self):
        """PixelOperator8 kresli velke S, Z a C s hackem jako mala (src/fonts.py)."""
        for pair in death.MESSAGES:
            for line in pair:
                self.assertNotIn(line.lstrip(".")[0], "ŠŽČŘĎŤŇ", line)

    def test_message_never_repeats_twice_in_a_row(self):
        import random

        rnd = random.Random(0)
        previous = None
        for _ in range(30):
            current = death.pick_message(rnd)
            self.assertNotEqual(current, previous)
            previous = current


class SoundFileTests(unittest.TestCase):
    def test_game_over_melody_resolves(self):
        track = assets.resolve_game_over_music()
        self.assertIsNotNone(track)
        self.assertTrue(track.lower().endswith((".wav", ".ogg", ".mp3")))

    def test_shatter_sounds_exist(self):
        for name in ("soul_crack", "soul_shatter"):
            path = os.path.join(assets.SOUND_DIR, "battle", name + ".wav")
            self.assertTrue(os.path.isfile(path), path)


if __name__ == "__main__":
    unittest.main()

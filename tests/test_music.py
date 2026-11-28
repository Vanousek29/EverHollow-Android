import unittest

from src import assets


class MusicSelectionTests(unittest.TestCase):
    def test_menu_music_resolves(self):
        music = assets.resolve_menu_music()
        self.assertIsNotNone(music)
        self.assertTrue(music.lower().endswith((".wav", ".ogg", ".mp3")))

    def test_field_music_is_selected_for_early_levels(self):
        music = assets.resolve_level_music(1)
        self.assertIsNotNone(music)
        self.assertTrue(any(tag in music.lower() for tag in ("field", "cave")))

    def test_later_levels_have_dungeon_or_night_theme(self):
        music = assets.resolve_level_music(18)
        self.assertIsNotNone(music)
        self.assertTrue(any(tag in music.lower() for tag in ("dungeon", "night", "cave")))


if __name__ == "__main__":
    unittest.main()

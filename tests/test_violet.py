"""Regression through the campaign, checkpoint, cutscene, combat and return."""

import os
import tempfile
import unittest
from collections import defaultdict
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import main
from src import battle, keybinds, save, trio_battle, trio_scene, violet


def press(action):
    return pygame.event.Event(pygame.KEYDOWN, key=keybinds.keys_for(action)[0])


class VioletForestTest(unittest.TestCase):
    def setUp(self):
        slot = tempfile.TemporaryDirectory()
        self.addCleanup(slot.cleanup)
        self.enterContext(
            patch.object(save, "SAVE_PATH", str(Path(slot.name) / "test.json"))
        )
        self.g = main.Game()
        self.g.enter_level(violet.LEVEL)

    def walk_until(self, condition):
        game = self.g
        right = defaultdict(bool, {keybinds.keys_for("right")[0]: True})
        with patch.object(pygame.key, "get_pressed", return_value=right):
            for _ in range(1600):
                if condition():
                    return
                self.assertEqual(game.state, main.PLAYING)
                near_exit = (
                    game.level.door
                    and game.player.rect.right >= game.level.door.rect.left - 64
                )
                if (
                    near_exit
                    and game.player.rect.centerx >= game.level.door.rect.centerx
                ):
                    right.clear()
                    if game.player.rect.left > game.level.door.rect.right:
                        right[keybinds.keys_for("left")[0]] = True
                if not near_exit and (
                    game.player.on_ground or game.player.vine is not None
                ):
                    game._playing_event(press("jump"))
                game.update()
        self.fail(f"Stopped at {game.player.rect}, state {game.state}")

    def skip(self):
        pygame.event.post(press("cancel"))
        self.g.handle_events()

    def test_campaign_chase_four_turns_and_return(self):
        g = self.g
        self.assertEqual(violet.next_level(2), 3)
        g.enter_level(21)
        g.boss_defeated = True
        g.level.has_key = True
        g.player.rect.midbottom = g.level.door.rect.midbottom
        g.update()
        self.assertEqual(g.state, main.LEVEL_CLEAR)
        self.assertEqual(save.load()["level"], violet.LEVEL)
        g._prompt_event(press("confirm"))
        self.assertEqual(g.inventory.violet_stage, violet.INTRO)
        self.assertFalse(g.level.has_key)
        self.walk_until(lambda: g.state == main.TALK)
        self.assertTrue(g.level.has_key)
        self.assertEqual(g.dialog.speaker, "Můrka")
        while g.state == main.TALK:
            g._talk_event(press("confirm"))
            g.update()
        for target in (violet.CAUSEWAY, violet.GATEHOUSE):
            self.walk_until(lambda: g.state == main.LEVEL_CLEAR)
            self.assertEqual(save.load()["level"], target)
            g._prompt_event(press("confirm"))
            self.assertEqual(g.level_index, target)
            self.assertTrue(g.level.has_key)
            if target == violet.CAUSEWAY:
                self.assertIsNone(g.level.trio_spot)
                self.assertIsNone(g.trio_scene)
                self.assertGreater(g.level.pixel_width, 4000)
            else:
                self.assertFalse(g.level.door_unlocked)
        self.walk_until(lambda: g.state == main.TRIO_SCENE)
        scene = g.trio_scene
        with (
            patch("src.trio_scene.monotonic") as now,
            patch.object(trio_scene.sfx, "play") as sound,
        ):
            for t in (
                0,
                3.31,
                7,
                12.2,
                18.5,
                25,
                31.9,
                32,
                36,
                40,
                45,
                50,
                51,
                54,
                56.49,
                56.99,
                57,
                60,
                64.9,
                trio_scene.TITLE_START,
                trio_scene.END - 0.1,
            ):
                now.return_value = scene.start + t
                g.update()
                self.assertEqual(g.state, main.TRIO_SCENE)
                self.assertEqual(g.level.has_key, t < 3.3)
                scene.draw(g.canvas)
                if 56.49 <= t < 57:
                    self.assertIn(
                        unittest.mock.call("bonk"), sound.call_args_list
                    )
            self.assertEqual(
                sound.call_args_list.count(unittest.mock.call("portal")), 2
            )
            now.return_value = scene.start + trio_scene.END + 0.01
            g.update()
        self.assertEqual(g.state, main.BATTLE)
        self.assertEqual(save.load()["inventory"]["violet_stage"], violet.DUEL)
        b = g.battle
        phases = set()
        for frame in range(4000):
            if g.state != main.BATTLE:
                break
            if b.state == battle.DODGE:
                phases.add(b.turn)
                if b.spawn_clock == 60:
                    b.draw(g.canvas)
            else:
                b.handle_event(press("confirm"))
            g.update()
        self.assertEqual(phases, {1, 2, 3, 4})
        self.assertEqual(g.state, main.TRIO_SCENE)
        self.assertTrue(g.trio_scene.outro)
        self.assertEqual(g.inventory.kills, 0)
        self.assertFalse(g.level.has_key)
        g.continue_game()
        g.update()
        self.assertTrue(g.trio_scene.outro)
        scene = g.trio_scene
        with patch("src.trio_scene.monotonic") as now:
            for t in (1, 3, 5.3, 8.5):
                now.return_value = scene.start + t
                g.update()
                g.draw()
                self.assertEqual(g.level.has_key, t >= trio_scene.RETURN_KEY)
        self.assertEqual(g.state, main.PLAYING)
        g.continue_game()
        self.assertTrue(g.level.has_key)
        self.walk_until(lambda: g.state == main.VICTORY)
        g.draw()
        self.assertEqual(save.load()["level"], violet.GATEHOUSE)
        g.continue_game()
        self.assertEqual(g.level_index, violet.GATEHOUSE)
        self.assertEqual(g.inventory.violet_stage, violet.COMPLETE)

    def test_trio_portal_return_and_branch_collision(self):
        """The exit is a portal, and the stack runs into a stationary limb."""
        scene = trio_scene.Scene()
        with (
            patch.object(trio_scene, "gate") as portal,
            patch.object(trio_scene, "door") as doors,
        ):
            scene._doors(50.2)
            doors.assert_not_called()
            self.assertTrue(
                any(call.args[1] == 89 for call in portal.call_args_list)
            )
        with patch.object(violet, "draw_slime", wraps=violet.draw_slime) as draw:
            scene._forest(56.30)
        feet = {call.args[1]: call.args[3] for call in draw.call_args_list}
        self.assertEqual(set(feet), {0, 1, 2})
        self.assertLess(feet[1], feet[0])  # the blue top sits over orange
        self.assertLess(feet[0], feet[2])  # the orange sits over blue base
        with patch.object(pygame.draw, "lines", wraps=pygame.draw.lines) as lines:
            scene._branch(54.0)
            first = lines.call_args_list[0].args[3]
            lines.reset_mock()
            scene._branch(56.30)
            second = lines.call_args_list[0].args[3]
        self.assertEqual(first, second)  # no downward-moving branch

    def test_chase_tree_and_bush_search_storyboard(self):
        """Both landmarks pre-exist the gag; hiding precedes the escape."""
        scene = trio_scene.Scene()
        self.assertTrue((Path(violet.__file__).parent.parent / "assets" / "biomes"
                         / "violet" / "trio_chase_tree.png").is_file())
        self.assertTrue((Path(violet.__file__).parent.parent / "assets" / "biomes"
                         / "violet" / "trio_hide_bush.png").is_file())
        with patch.object(trio_scene, "hide_bush", wraps=trio_scene.hide_bush) as bush:
            scene._forest(11.0)  # bush is still far beyond the tree
            bush.assert_not_called()
            scene._forest(17.8)  # it approaches with the camera AFTER the loop
            bush.assert_called_once()
            bush.reset_mock()
            scene._forest(19.5)
            bush.assert_called_once()
        self.assertGreater(trio_scene.HIDE_BUSH_WORLD_X - trio_scene.CHASE_TREE_WORLD_X, 550)
        self.assertLessEqual(trio_scene.ORBIT_END, 14.6)
        with (
            patch.object(trio_scene, "rose", wraps=trio_scene.rose) as runner,
            patch.object(violet, "draw_slime", wraps=violet.draw_slime) as slimes,
        ):
            scene._forest(21.0)
            self.assertEqual(runner.call_args.args[5], "reach")
            self.assertEqual(slimes.call_count, 0)  # truly behind the bush
            runner.reset_mock()
            slimes.reset_mock()
            scene._forest(22.9)
            self.assertEqual(runner.call_args.args[5], "brace")
            self.assertEqual(slimes.call_count, 3)  # discovered, hopping out
            runner.reset_mock()
            slimes.reset_mock()
            scene._forest(23.8)
            self.assertEqual(runner.call_args.args[5], "run")
            self.assertEqual(slimes.call_count, 3)
        # No teleportation on shot boundaries: 12s, 18s and 24s.
        for boundary in (12,18,24):
            with patch.object(trio_scene,"rose") as runner:
                scene._forest(boundary-0.0001)
                before = runner.call_args.args[1]
                scene._forest(boundary)
                after = runner.call_args.args[1]
            self.assertLess(abs(after-before), 1.0)

    def test_key_is_stolen_from_rose_hand_not_offered(self):
        """Rose stays upright, holds the seal steady, and the orange takes it."""
        scene = trio_scene.Scene()
        with (
            patch.object(trio_scene, "rose", wraps=trio_scene.rose) as hero_draw,
            patch.object(violet, "key", wraps=violet.key) as key_draw,
            patch.object(violet, "draw_slime", wraps=violet.draw_slime) as slimes,
        ):
            scene._forest(3.15)
            self.assertEqual(hero_draw.call_args.args[5], "idle")
            self.assertEqual(key_draw.call_count, 1)
            hand_x, hand_y = key_draw.call_args.args[1:3]
            orange = next(c for c in slimes.call_args_list if c.args[1] == 0)
            self.assertLess(abs(hand_x - (orange.args[2] - 14)), 15)
            self.assertFalse(orange.kwargs["carries"])
            key_draw.reset_mock()
            hero_draw.reset_mock()
            slimes.reset_mock()
            scene._forest(3.35)
            key_draw.assert_called_once()  # only orange renders the same key
            orange = next(c for c in slimes.call_args_list if c.args[1] == 0)
            self.assertTrue(orange.kwargs["carries"])
            self.assertLess(abs(key_draw.call_args.args[1] - hand_x), 15)
            self.assertNotEqual(hero_draw.call_args.args[5], "reach")

    def test_portal_has_no_popping_tree_and_rose_remains_behind_stack(self):
        scene = trio_scene.Scene()
        with (
            patch.object(trio_scene, "forest"),
            patch.object(violet, "image", wraps=violet.image) as picture,
        ):
            scene._forest(29.6)
            self.assertNotIn("tree_2", [c.args[0] for c in picture.call_args_list])
        for t in (51, 52, 53, 54.5, 55.5, 56.3, 56.48, 56.9):
            with (
                patch.object(trio_scene, "rose", wraps=trio_scene.rose) as hero_draw,
                patch.object(violet, "draw_slime", wraps=violet.draw_slime) as slimes,
            ):
                scene._forest(t)
                rose_x = hero_draw.call_args.args[1]
                slime_xs = [c.args[2] for c in slimes.call_args_list]
                self.assertEqual(len(slime_xs), 3)
                self.assertLess(rose_x + 45, min(slime_xs), f"Rose ahead at {t}s")

    def test_dimension_is_a_delayed_chase_not_a_group_run(self):
        """Doors carry each runner through a real threshold; Rose trails them."""
        scene = trio_scene.Scene()
        # When fleeing right, the entire trio stays ahead of Rose.
        for t in (33.5, 35.5, 36.9, 45.9, 46.8, 47.8, 48.6):
            tracks = [scene._hall_actor(t, i) for i in range(4)]
            self.assertTrue(all(track is not None for track in tracks), t)
            self.assertLess(tracks[0][0] + 24,
                            min(track[0] for track in tracks[1:]), t)
            self.assertTrue(all(track[2] == 1 for track in tracks), t)
        # The impossible second leg goes LEFT; chasing from the right is behind.
        for t in (41.0, 41.5, 42.2):
            tracks = [scene._hall_actor(t, i) for i in range(4)]
            self.assertTrue(all(track is not None for track in tracks), t)
            self.assertGreater(tracks[0][0] - 35,
                               max(track[0] for track in tracks[1:]), t)
            self.assertTrue(all(track[2] == -1 for track in tracks), t)
        # A doorway is never an unexplained visible coordinate jump.
        for i in range(4):
            visible = [(t/100, scene._hall_actor(t/100, i))
                       for t in range(3200, 4956)]
            for (prev_t, a), (t, b) in zip(visible, visible[1:]):
                if a is not None and b is not None:
                    self.assertLess(abs(b[0]-a[0]), 4.0, (i, prev_t, t))
        # Rose is planted, not sliding, during her surprise at the looping hall.
        self.assertEqual(scene._hall_actor(45.24, 0)[0], 323)
        self.assertEqual(scene._hall_actor(45.60, 0)[0], 323)
        self.assertEqual(scene._hall_actor(45.60, 0)[3], "brace")

    def test_grounded_key_and_portal_exit_pursuit(self):
        """No in-place jump; no backward running after branch; Rose emerges last."""
        scene = trio_scene.Scene()
        with patch.object(trio_scene, "rose") as actor:
            scene._forest(2.5)
            self.assertEqual(actor.call_args.args[5], "idle")
            actor.reset_mock()
            scene._forest(3.55)
            self.assertEqual(actor.call_args.args[5], "brace")
            self.assertEqual(actor.call_args.args[2], trio_scene.GROUND)
            actor.reset_mock()
            scene._forest(57.4)
            self.assertEqual(actor.call_args.args[4], 1)
            self.assertEqual(actor.call_args.args[5], "brace")
        with (patch.object(trio_scene, "rose") as actor,
              patch.object(violet, "draw_slime") as slimes):
            scene._doors(50.23)
            actor.assert_not_called()  # Rose has not crossed the portal yet.
            self.assertEqual(slimes.call_count, 3)
            actor.reset_mock()
            slimes.reset_mock()
            scene._doors(50.85)
            self.assertEqual(actor.call_count, 1)
            self.assertEqual(slimes.call_count, 3)
            self.assertLess(actor.call_args.args[1] + 60,
                            min(c.args[2] for c in slimes.call_args_list))
        # The castle no longer has its old +32 px air gap beneath its base.
        from src import level as level_module
        from inspect import getsource
        self.assertIn("floor - skyline.get_height() + 12",
                      getsource(level_module.Level.draw))

    def test_causeway_checkpoint_and_old_battle_save(self):
        g = self.g
        g.inventory.violet_stage = violet.WITH_KEY
        g.inventory.violet_star = 1
        g.enter_level(violet.CAUSEWAY)
        self.assertEqual(g.inventory.violet_star, -1)
        star = g.level.stars[1]
        g.player.rect.midbottom = star.rect.midbottom
        g.update()
        g.continue_game()
        self.assertEqual(g.level_index, violet.CAUSEWAY)
        self.assertEqual(g.player.rect.topleft, star.spawn_for(*g.player.rect.size))
        g.inventory.violet_stage = violet.DUEL
        save.save(violet.LEVEL, g.inventory)
        g.continue_game()
        self.assertEqual(g.level_index, violet.GATEHOUSE)
        self.assertFalse(g.level.door_unlocked)
        g.update()
        self.assertEqual(g.state, main.BATTLE)

    def test_boss_sprites_and_key_use_black_and_white(self):
        g = self.g
        b = trio_battle.TrioBattle(g.inventory)
        for t in (0, 35, 86):
            b.time = t
            g.canvas.fill((0, 0, 0))
            b._draw_boss(g.canvas)
            band = g.canvas.subsurface((0, 110, g.canvas.get_width(), 140))
            raw = pygame.image.tostring(band, "RGB")
            self.assertEqual(raw[0::3], raw[1::3])
            self.assertEqual(raw[1::3], raw[2::3])
            self.assertGreater(raw[::3].count(255), 200)

    def test_chase_audio_is_57_seconds_of_pcm(self):
        import wave

        with wave.open(str(violet.MUSIC / "Bonetrousle.wav"), "rb") as song:
            self.assertEqual(song.getcomptype(), "NONE")
            self.assertEqual(song.getnframes(), 57 * song.getframerate())
            self.assertEqual(song.getnchannels(), 2)

    def test_mixer_error_at_clearing_keeps_chase_playable(self):
        g = self.g
        g.inventory.violet_stage = violet.WITH_KEY
        g.enter_level(violet.GATEHOUSE)
        g.player.rect.midbottom = g.level.trio_spot
        with patch.object(
            pygame.mixer.music, "load", side_effect=pygame.error("decoder unavailable")
        ):
            g.update()
            self.assertEqual(g.state, main.TRIO_SCENE)
            g.update()
            g.draw()
            self.skip()
            self.assertEqual(g.state, main.BATTLE)
            g.update()
            g.draw()

    def test_skip_checkpoint_and_retry(self):
        g = self.g
        g.inventory.violet_stage = violet.WITH_KEY
        g.enter_level(violet.GATEHOUSE)
        star = g.level.stars[0]
        g.player.rect.midbottom = star.rect.midbottom
        g.update()
        self.assertEqual(g.inventory.violet_star, 0)
        g.continue_game()
        self.assertEqual(g.player.rect.topleft, star.spawn_for(*g.player.rect.size))
        g.player.rect.x += 130
        g.player.respawn()
        self.assertEqual(g.player.rect.topleft, star.spawn_for(*g.player.rect.size))
        self.walk_until(lambda: g.state == main.TRIO_SCENE)
        self.skip()
        self.assertEqual(g.state, main.BATTLE)
        self.assertFalse(g.level.has_key)
        b = g.battle
        b._start_enemy_turn()
        b._start_dodge()
        while b.frame != b.box:
            g.update()
        b.bullets = [trio_battle.Drop(*b.soul.center, 0, 0, "roll")]
        g.inventory.hp = 1
        g.update()
        self.assertEqual(b.state, battle.LOST)
        while g.state == main.BATTLE:
            b.handle_event(press("confirm"))
            g.update()
        self.assertEqual(g.state, main.GAME_OVER)
        for _ in range(main.GAME_OVER_LOCK):
            g.update()
        g._prompt_event(press("confirm"))
        g.update()
        self.assertEqual(g.state, main.BATTLE)
        self.assertEqual(g.inventory.hp, g.inventory.max_hp)
        self.assertFalse(g.level.has_key)
        g._end_battle("spared")
        self.skip()
        self.assertTrue(g.level.has_key)
        self.assertEqual(save.load()["inventory"]["violet_stage"], violet.COMPLETE)


if __name__ == "__main__":
    unittest.main()

"""EverHollow - platform-puzzle hra.

Spusteni:  python main.py

Ovladani se nastavuje ve hre (menu -> Ovladani, nebo O v pauze) a da se cele
prebindovat; vychozi klavesy jsou v src/keybinds.py. Hra se nikde nepta na
konkretni klavesu, vzdy jen na akci ("jump", "attack", ...).
"""

import math
import os
import sys

if __name__ == "__main__":
    from _startup import ensure_dependencies

    ensure_dependencies()

import pygame

from src import field_ui as ui

from src import backpack as backpack_module
from src import assets
from src import battle as battle_module
from src import controls as controls_module
from src import dialogue as dialogue_module
from src import encounters
from src import fonts
from src import intro as intro_module
from src import journal as journal_module
from src import keybinds
from src import level as level_module
from src import options as options_module
from src import rescue
from src import save, sfx, stats, violet, trio_battle, trio_scene, bell_pass, outfits
from src.art import COIN_ICON, HEART_FULL, load as load_sprite
from src.art import grounded_height as grounded_sprite, plant as plant_sprite
from src.config import CONFIG
from src.market import Inventory, Shop
from src.menu import MainMenu
from src.player import Player
from src.settings import FPS, TITLE, color
from src.view import VIEW

from android import touch_controls, platform as android_platform

# Herni stavy
MENU = "menu"
OPTIONS = "options"
CONTROLS = "controls"    # obrazovka ovladani (da se prebindovat)
INTRO = "intro"          # uvodni video pri nove hre (src/intro.py)
ARRIVAL = "arrival"      # po intru: svet s nazvem, pak kamera sjede na Rose
TRIO_SCENE = "trio_scene"
PASS_VISION = "pass_vision"
PLAYING = "playing"
TALK = "talk"            # otevreny dialog s NPC nebo hlaska
SHOP = "shop"            # okno obchodu
BACKPACK = "backpack"    # otevreny batoh (predmety a staty)
JOURNAL = "journal"      # denik s prectenymi kamennymi deskami (src/journal.py)
WARDROBE = "wardrobe"  # kosmeticke outfity, vyber u checkpoint hvezdy
BATTLE = "battle"        # souboj s bossem
ENCOUNTER = "encounter"  # prechod do souboje: "!" nad hlavou a zablesk srdce
PAUSED = "paused"
LEVEL_CLEAR = "level_clear"
GAME_OVER = "game_over"
VICTORY = "victory"

LAST_LEVEL = 21          # tri akty po sedmi levelech
BOSS_TRIGGER = 120       # jak blizko k bossovi spusti souboj

# Prechod do souboje jako v Undertale: nad hlavou vyskoci "!", obraz zcerna,
# srdce trikrat blikne a odleti do ramecku souboje.
ALERT_FRAMES = 32        # jak dlouho visi "!" nad hlavou (u bosse se preskakuje)
FLASH_FRAMES = 24        # cernobily zablesk: cb, cerna, inverze, cerna
BLINK_FRAMES = 30        # tri bliknuti srdce na cerne
FLY_FRAMES = 18          # let srdce do ramecku
HEART_SIZE = 18
RESCUE_ENDING = 0.8      # kolik tvorecku staci pustit na zvlastni konec
GAME_OVER_TEXT = 160     # kdy se zacne psat "Nesmis to ted vzdat..."
GAME_OVER_LOCK = 70      # do rozsypani srdce se konec neda odkliknout

# Az kamera po intru sjede na Rose (src/intro.Arrival), Rose promluvi.
FIRST_WORDS = ["Cože!! Kde to jsem?", "Jdeme to zjistit."]


class _NoKeys:
    """Jako pygame.key.get_pressed(), kdyz nic neni drzene - pri prichodu po intru."""

    def __getitem__(self, key) -> bool:
        return False


NO_KEYS = _NoKeys()


def scale_pixels(source: pygame.Surface, target: pygame.Surface) -> None:
    """Preserve the source texels at camera zoom and at the final window size."""
    if source.get_size() == target.get_size():
        target.blit(source, (0, 0))
    else:
        if target.get_masks()[3] and not source.get_masks()[3]:
            source = source.convert_alpha()
        pygame.transform.scale(source, target.get_size(), target)


PAUSE_CHOICES = ("Pokračovat", "Batoh", "Deník", "Nastavení", "Ovládání", "Návrat na checkpoint", "Hlavní menu")


class Game:
    def __init__(self):
        if sys.platform == "win32":
            os.environ.setdefault("SDL_WINDOWS_DPI_AWARENESS", "permonitorv2")
        pygame.init()
        try:
            pygame.mixer.init()
        except pygame.error:
            # bez zvukove karty se hra da hrat dal
            pass

        # Hra se kresli do canvasu o pevne vysce 640 px; sirka se dopocita
        # podle pomeru stran okna, aby fullscreen vyplnil celou obrazovku.
        # Svet ma vlastni mrizku a zvetsi se primo do okna celociselne.
        self.canvas = None
        self.world = None
        self.screen = None
        self.menu = None
        self.options = None
        self._frame = None
        self._hud_key = None
        self._hud_cards = []
        self._world_visible = False
        self.apply_video()

        # Dotykove ovladani (jen na Androidu, nebo na PC s EVERHOLLOW_TOUCH=1).
        # install() napatchuje pygame.key.get_pressed; resize() se znovu vola
        # v _fit_view pri kazde zmene velikosti okna.
        touch_controls.install()
        touch_controls.resize(self.screen.get_size())

        self.clock = pygame.time.Clock()
        self.fonts = {
            "big": fonts.get(48),
            "mid": fonts.get(24),
            "small": fonts.get(18),
        }

        self.state = MENU
        self.menu = MainMenu(self._menu_labels())
        self.options = options_module.OptionsScreen()
        self.controls = controls_module.ControlsScreen()
        self.pause_index = 0
        self.overlay_return = PLAYING
        self.options_return = MENU
        self.controls_return = MENU      # kam se vratit z obrazovky ovladani
        self.inventory = Inventory()
        self.level_index = 1
        self.level = None
        self.player = None
        self.boss_spawn = None
        self.boss_defeated = False
        self.battle = None
        self.transition = 0          # snimky prechodu do souboje (stav ENCOUNTER)
        self.alert = False           # ma prechod zacit vykricnikem nad hlavou?
        self.trio_scene = None
        self.flash_mono = None       # snimek sveta cernobile (zablesk pred soubojem)
        self.flash_inverted = None   # a jeho inverze
        self.heart_from = (0, 0)     # kde na obrazovce bylo srdce (hrac), nez odletelo
        self.game_over_timer = 0
        self.encounter = None        # klic nepritele, kdyz jde o nahodne setkani
        self.practice = None         # cvicny zapas: (socha, stav batohu pred nim)
        self.training_cleared: set[int] = set()   # ktere bosse uz hrac cvicne zvladl
        self.walked = 0.0            # ujito po zemi od posledniho souboje
        self.encounter_cooldown = 0
        self.encounter_at = 0.0      # po kolika pixelech chuze prijde setkani
        self.encounters_planned = 0     # kolik setkani se v levelu ma stat (0-2)
        self.encounters_taken = 0       # kolik uz jich bylo
        self.shop = None
        self.backpack = None
        self.journal = None
        self.wardrobe_index = 0
        self.dialog = None
        self.intro = None
        self.arrival = None
        self.banner = ""
        self.banner_timer = 0
        self.running = True
        self._play_menu_music()

    # --- Video ---
    def apply_video(self) -> None:
        """Prepne okno podle nastaveni a prizpusobi mu velikost pohledu.

        Zamerne se nepouziva pygame.SCALED - pri prepnuti rezimu za behu
        selze na 'failed to create renderer'.
        """
        if CONFIG.fullscreen:
            size = (0, 0)
            flags = pygame.FULLSCREEN
        else:
            size = CONFIG.resolution
            flags = 0

        attempts = []
        if CONFIG.vsync:
            attempts.append({"flags": flags, "vsync": 1})
        attempts.append({"flags": flags, "vsync": 0})
        attempts.append({"flags": 0, "vsync": 0})

        for attempt in attempts:
            try:
                self.screen = pygame.display.set_mode(
                    size, attempt["flags"], vsync=attempt["vsync"]
                )
                break
            except pygame.error:
                continue
        else:
            CONFIG.fullscreen = False
            self.screen = pygame.display.set_mode((VIEW.width, VIEW.height))

        self._frame = None
        pygame.display.set_caption(TITLE)
        self._fit_view()

    def _fit_view(self) -> None:
        """Sirka pohledu jde za pomerem stran okna, at fullscreen vyplni obrazovku."""
        VIEW.fit(self.screen.get_size())
        self._output = pygame.Rect((0, 0), VIEW.output_size)
        self._output.center = self.screen.get_rect().center
        self.canvas = pygame.Surface(VIEW.size, pygame.SRCALPHA)
        self.world = pygame.Surface(VIEW.world_size).convert()
        self._world_visible = False
        if self.menu is not None:
            self.menu.resize()
        if self.options is not None:
            self.options.resize()
        if getattr(self, "controls", None) is not None:
            self.controls.resize()
        # dotykova tlacitka se prepocitaji podle nove velikosti obrazovky
        touch_controls.resize(self.screen.get_size())

    # --- Prubeh hry ---
    def start_new_game(self) -> None:
        """Nova hra zacina uvodnim videem; prvni level se nacte az po nem."""
        save.clear()
        self.inventory = Inventory()
        self.level_index = 1
        self.intro = intro_module.make_intro()
        self.state = INTRO

    def _arrive(self) -> None:
        """Konec videa: nacte se prvni level a kamera z nej sjede na Rose."""
        self.intro = None
        self.enter_level(1)
        if self.state != PLAYING:
            return
        self.arrival = intro_module.Arrival()
        self.banner_timer = 0          # nazev levelu by se pral s nazvem hry
        self.state = ARRIVAL
        self._arrival_camera()

    def _arrival_camera(self) -> None:
        """Kamera stoji u horniho okraje mapy a pak sjede k Rose."""
        camera = self.level.camera
        view_w, view_h = VIEW.world_size
        goal_x = self.player.rect.centerx - view_w / 2
        goal_y = self.player.rect.centery - view_h / 2 + 24
        camera.x = max(0.0, min(goal_x, max(0, self.level.pixel_width - view_w)))
        goal_y = max(0.0, min(goal_y, max(0, self.level.pixel_height - view_h)))
        camera.y = goal_y * self.arrival.pan

    def _first_words(self) -> None:
        """Konec prichodu: Rose se rozhlidne. Po rozhovoru se ukaze, kde je."""
        self.arrival = None
        self.state = PLAYING
        words = dialogue_module.Dialogue(FIRST_WORDS, speaker="Rose", portrait=self.player.portrait())
        words.banner_after = self.level.name
        self.open_talk(words)

    def continue_game(self) -> None:
        data = save.load()
        if data is None:
            self.start_new_game()
            return
        self.inventory = Inventory()
        self.inventory.load_dict(data.get("inventory", {}))
        self.enter_level(int(data.get("level", 1)))

    def enter_level(self, index: int) -> None:
        """Nacte level; market je bezny level s obchodnikem, boss level ma souboj."""
        if index == violet.LEVEL and self.inventory.violet_stage in (violet.DUEL, violet.RECONCILE):
            # Old saves placed the Slime Trio battle inside the entrance map.
            index = violet.GATEHOUSE
            self.inventory.violet_star_level = index
            self.inventory.violet_star = violet.CLEARING
        elif index == violet.LEVEL and self.inventory.violet_stage == violet.COMPLETE:
            # Previously completed saves should get the expanded route to the castle.
            index = violet.CAUSEWAY
        elif (index == violet.GATEHOUSE and self.inventory.violet_stage == violet.COMPLETE
              and not self.inventory.bell_pass_scene_seen):
            # Old saves already at the gatehouse can discover the inserted pass.
            index = violet.BELL_PASS
        self.level_index = index
        loaded = level_module.load_level(index)
        if loaded is None or (index > LAST_LEVEL and index not in violet.MAPS):
            self.state = VICTORY
            save.clear()
            return

        self.level = loaded
        # kdo uz je z klece venku, ten se do ni nevraci; na trhu navic
        # zachraneni tvorecci stoji jako postavy (src/rescue.py)
        self.level.apply_rescued(self.inventory)
        # a desky, ktere uz hrac cetl, prestanou sviti (src/lore.py)
        self.level.apply_lore(self.inventory)
        self.player = Player(*self.level.player_spawn, inventory=self.inventory)
        self.boss_spawn = self.level.boss_spawn
        self.boss_defeated = False
        self.battle = None
        self.encounter = None
        # Kolik setkani v levelu bude a po kolika krocich prijdou, se losuje
        # tady (src/encounters.py) - casto zadne. U vchodu necekas nikdo.
        self.walked = 0.0
        self.encounter_cooldown = encounters.ENTRY_GRACE
        self.encounter_at = encounters.schedule_first()
        self.encounters_planned = encounters.plan_count()
        self.encounters_taken = 0
        self.shop = None
        self.backpack = None
        self.journal = None
        self.wardrobe_index = 0
        self.dialog = None

        act = self.level.act
        if self.boss_spawn is not None:
            self.show_banner(f"Akt {act}: {self.level.name}")
        elif self.level.is_market:
            self.show_banner("Trh. Někdo tu prodává.")
        else:
            self.show_banner(self.level.name)

        self.trio_scene = None
        self.pass_vision = None
        if index in violet.MAPS:
            self._restore_violet()
        save.save(index, self.inventory)
        self.state = PLAYING
        self._play_level_music()

    def _restore_violet(self):
        inv, level, player = self.inventory, self.level, self.player
        level.has_key = inv.violet_stage in (violet.WITH_KEY, violet.COMPLETE)
        level.castle_unlocked = inv.violet_stage == violet.COMPLETE
        if level.index == violet.BELL_PASS:
            for bell in level.bells:
                if bell.group in inv.bell_pass_rung:
                    bell.rung = True
                    level.trigger(bell.group)
        if level.index == violet.LEVEL:
            level.npcs[0].visits = int(inv.violet_stage != violet.INTRO)
        if inv.violet_star_level != level.index:
            inv.violet_star_level = level.index
            inv.violet_star = -1
        prefix = "" if level.index == violet.LEVEL else f"{level.index}:"
        for i, coin in enumerate(level.trail):
            coin.collected = f"{prefix}coin{i}" in inv.violet_loot
        for i, chest in enumerate(level.chests):
            chest.opened = f"{prefix}chest{i}" in inv.violet_loot
        if 0 <= inv.violet_star < len(level.stars):
            star = level.stars[inv.violet_star]
            star.lit = True
            player.spawn = star.spawn_for(*player.rect.size)
        if level.trio_spot and (inv.violet_stage in (violet.DUEL, violet.RECONCILE) or inv.violet_star == violet.CLEARING):
            x, floor = level.trio_spot
            player.spawn = (x-player.rect.w//2, floor-player.rect.h)
        player.respawn()
        level.camera.update(player.rect, snap=True)

    def _save_violet_stage(self, stage):
        self.inventory.violet_stage = stage
        save.save(self.level_index, self.inventory)

    def _violet_field(self):
        inv, level = self.inventory, self.level
        prefix = "" if level.index == violet.LEVEL else f"{level.index}:"
        for i, coin in enumerate(level.trail):
            if coin.collected:
                inv.violet_loot.add(f"{prefix}coin{i}")
        for i, chest in enumerate(level.chests):
            if chest.opened:
                inv.violet_loot.add(f"{prefix}chest{i}")
        for i, star in enumerate(level.stars):
            if star.near(self.player) and inv.violet_star != i:
                inv.violet_star = i
                save.save(self.level_index, inv)
                break
        x = self.player.rect.centerx
        if level.index == violet.LEVEL and inv.violet_stage == violet.INTRO and x >= level.npcs[0].rect.centerx - 65:
            keeper = level.npcs[0]
            level.has_key = True
            self.open_talk(keeper.talk())
            self.dialog.keeper_gift = True
            self.dialog.banner_after = f"Získán klíč: {violet.KEY_NAME}."
            sfx.play("item_get")
            self._save_violet_stage(violet.WITH_KEY)
            return True
        if level.index != violet.GATEHOUSE:
            return False
        if inv.violet_stage == violet.WITH_KEY and x >= level.trio_spot[0]-96:
            self._start_trio_scene(False)
            return True
        if inv.violet_stage == violet.DUEL:
            self._start_trio_battle()
            return True
        if inv.violet_stage == violet.RECONCILE:
            self._start_trio_scene(True)
            return True
        return False

    def _start_trio_scene(self, outro):
        assets.stop_music(0)
        self.trio_scene = trio_scene.Scene(outro, outfit=self.inventory.outfit_equipped)
        self.state = TRIO_SCENE

    def _start_trio_battle(self):
        self.trio_scene = None
        self.level.has_key = False
        self.battle = trio_battle.TrioBattle(self.inventory)
        violet.play_theme("ThreeSmallShadows.ogg", fade_in_ms=150, loops=-1)
        self.state = BATTLE

    def _finish_trio_scene(self):
        outro = self.trio_scene.outro
        self.trio_scene = None
        if not outro:
            self._save_violet_stage(violet.DUEL)
            self._start_trio_battle()
            return
        self.level.has_key = True
        self.inventory.violet_star = violet.CLEARING
        self._save_violet_stage(violet.COMPLETE)
        self._restore_violet()
        self.state = PLAYING
        self._play_level_music()
        self.show_banner("Astrální pečeť je zpátky. Dolní brána Černotrnu je otevřená.")

    def enter_training(self) -> None:
        """Oblouk nalevo od startu vede na cviciste (src/training.py).

        Cviciste neni level v poradi: nic se na nem neuklada, nikdo tu
        neprepada a `level_index` zustava na levelu, ze ktereho hrac prisel.
        """
        self.level = level_module.load_training()
        for statue in self.level.statues:
            statue.cleared = statue.act in self.training_cleared
        self.player = Player(*self.level.player_spawn, inventory=self.inventory)
        self.player.facing = -1
        self.boss_spawn = None
        self.boss_defeated = False
        self.battle = None
        self.encounter = None
        self.practice = None
        self.dialog = None
        self.show_banner("Cvičiště. Kdo chceš, ten tě vyzkouší.")
        self.state = PLAYING

    def leave_training(self) -> None:
        """Zpatky do prvniho levelu, hned vedle oblouku na cviciste."""
        self.enter_level(self.level_index)
        passage = self.level.passage
        if passage is not None:
            x, bottom = passage.exit_point(self.player.rect.width)
            self.player.rect.x = x
            self.player.rect.bottom = bottom
            self.player.spawn = (float(self.player.rect.x), float(self.player.rect.y))
            self.player.facing = 1
            self.level.camera.update(self.player.rect)

    def start_practice(self, statue) -> None:
        """Cvicny zapas se sochou. Zivoty i batoh se po nem vrati."""
        self.practice = (statue, self.inventory.to_dict())
        self.battle = battle_module.boss_battle(statue.act, self.inventory, practice=True)
        self.state = BATTLE

    def show_banner(self, text: str) -> None:
        self.banner = text
        self.banner_timer = 150

    def open_talk(self, dialog) -> None:
        self.dialog = dialog
        self.state = TALK

    def open_backpack(self) -> None:
        self.overlay_return = PAUSED if self.state == PAUSED else PLAYING
        self.backpack = backpack_module.Backpack(self.inventory)
        self.state = BACKPACK

    def open_journal(self) -> None:
        self.overlay_return = PAUSED if self.state == PAUSED else PLAYING
        self.journal = journal_module.Journal(self.inventory)
        self.state = JOURNAL

    # --- Smycka ---
    def run(self) -> None:
        while self.running:
            self.handle_events()
            self.update()
            self.draw()
            self.clock.tick(FPS)
        pygame.quit()
        sys.exit()

    def handle_events(self) -> None:
        for event in pygame.event.get():
            # overlay dotyku dostane event jako prvni - muze postnout
            # synteticke KEYDOWN/KEYUP, ktere zpracuji handlery nize
            touch_controls.handle_event(event)
            if event.type == pygame.QUIT:
                self.running = False
                return

            if self.state == MENU:
                self._menu_event(event)
            elif self.state == OPTIONS:
                self._options_event(event)
            elif self.state == CONTROLS:
                if self.controls.handle_event(event) == controls_module.BACK:
                    self.state = self.controls_return
            elif self.state == TRIO_SCENE:
                if event.type == pygame.KEYDOWN and keybinds.matches(event.key, "cancel"):
                    self._finish_trio_scene()
            elif self.state == PASS_VISION:
                if event.type == pygame.KEYDOWN and keybinds.matches(event.key, "cancel"):
                    self.pass_vision = None
                    self.state = PLAYING
            elif self.state == INTRO:
                self.intro.handle_event(event)
            elif self.state == PLAYING:
                self._playing_event(event)
            elif self.state == TALK:
                self._talk_event(event)
            elif self.state == SHOP:
                self.shop.handle_event(event)
            elif self.state == BACKPACK:
                self.backpack.handle_event(event)
            elif self.state == JOURNAL:
                self.journal.handle_event(event)
            elif self.state == WARDROBE:
                self._wardrobe_event(event)
            elif self.state == BATTLE:
                self.battle.handle_event(event)
            elif self.state == PAUSED:
                self._paused_event(event)
            elif self.state in (LEVEL_CLEAR, GAME_OVER, VICTORY):
                self._prompt_event(event)

    def _play_menu_music(self) -> None:
        if pygame.mixer.get_init():
            assets.play_music(assets.resolve_menu_music(), fade_in_ms=3000)

    def _play_level_music(self) -> None:
        if pygame.mixer.get_init() and self.level is not None:
            assets.play_music(assets.resolve_level_music(self.level_index), fade_in_ms=3000)

    def _stop_music_for_battle(self) -> None:
        if pygame.mixer.get_init():
            assets.stop_music(3000)

    def open_menu(self) -> None:
        self.state = MENU
        self.menu.set_options(self._menu_labels())
        self.menu.index = 0
        self._play_menu_music()

    def _menu_event(self, event) -> None:
        if event.type == pygame.KEYDOWN and keybinds.matches(event.key, "cancel"):
            self.running = False
            return
        choice = self.menu.handle_event(event)
        if choice is None:
            return
        if choice == "Pokračovat":
            self.continue_game()
        elif choice == "Nová hra":
            self.start_new_game()
        elif choice == "Nastavení":
            self._open_options(MENU)
        elif choice == "Ovládání":
            self.open_controls(MENU)
        else:
            self.running = False

    def _open_options(self, back_to: str) -> None:
        self.options_return = back_to
        self.options.set_back_label("Zpět do pauzy" if back_to == PAUSED else "Zpět do menu")
        self.state = OPTIONS

    def _options_event(self, event) -> None:
        result = self.options.handle_event(event)
        if result == options_module.VIDEO_CHANGED:
            self.apply_video()
        elif result == options_module.CONTROLS:
            self.open_controls(OPTIONS)
        elif result == options_module.BACK:
            if self.options_return == MENU:
                self.open_menu()
            else:
                self.state = self.options_return
        elif result == options_module.QUIT:
            self.running = False

    def open_controls(self, back_to: str) -> None:
        """Otevre obrazovku ovladani; `back_to` je stav, do ktereho se vrati."""
        self.controls_return = back_to
        self.controls.index = 0
        self.controls.capturing = False
        self.controls.message = ""
        self.state = CONTROLS

    def _menu_labels(self) -> list[str]:
        labels = []
        if save.load() is not None:
            labels.append("Pokračovat")
        labels.extend(["Nová hra", "Nastavení", "Ovládání", "Konec"])
        return labels

    def _playing_event(self, event) -> None:
        if event.type == pygame.KEYDOWN:
            if keybinds.matches(event.key, "jump"):
                self.player.press_jump()
            elif keybinds.matches(event.key, "attack"):
                # se sipkou dolu ve vzduchu sekne pod sebe (pogo)
                held = pygame.key.get_pressed()
                self.player.press_attack(down=keybinds.pressed(held, "down"))
            elif keybinds.matches(event.key, "dash"):
                self.player.press_dash()
            elif keybinds.matches(event.key, "interact"):
                self._interact()
            elif keybinds.matches(event.key, "cancel"):
                sfx.play("pause")
                self.pause_index = 0
                self.state = PAUSED
            elif keybinds.matches(event.key, "item"):
                # batoh jako v Undertale - vybrat vec a pak co s ni
                self.open_backpack()
            elif keybinds.matches(event.key, "journal"):
                self.open_journal()
        elif event.type == pygame.KEYUP:
            if keybinds.matches(event.key, "jump"):
                self.player.release_jump()

    def _interact(self) -> None:
        """E u NPC: mluveni, u obchodnika pak obchod. E u paky: prehozeni.
        E u hvezdy: ulozeni. E u cehokoliv jineho: prohlednuti (Undertale)."""
        for statue in self.level.statues:
            if statue.near(self.player):
                self.start_practice(statue)
                return
        for person in self.level.npcs:
            if person.near(self.player):
                dialog = person.talk()
                if person.is_merchant:
                    dialog.after_shop = True
                    # obchodnik sam rekne, co mu tvorecci prinesli
                    dialog.add_pages(
                        rescue.merchant_pages(self.inventory.rescued_count, stats.ITEMS)
                    )
                self.open_talk(dialog)
                return
        for small in self.level.freed:
            if small.near(self.player):
                self.open_talk(dialogue_module.Dialogue(small.talk()))
                return
        if self.level.interact(self.player):
            if self.level.last_bell is not None:
                group = self.level.last_bell
                self.inventory.bell_pass_rung.add(group)
                save.save(self.level_index, self.inventory)
                sfx.play(f"bell_{group + 1}")
                messages = (
                    "První zvon. Nad propastí se skládá most.",
                    "Druhý zvon. Staré řetězy rozhýbaly výtah.",
                    "Třetí zvon. Mříž u hradu povolila.",
                )
                self.show_banner(messages[group])
            else:
                sfx.play("lever")
                self.show_banner("Něco se pohnulo.")
            return
        star = self.level.star_near(self.player)
        if star is not None:
            self._save_at(star)
            return
        slab = self.level.slab_near(self.player)
        if slab is not None:
            self._read_slab(slab)
            return
        lines = self.level.inspect(self.player)
        if lines:
            self.open_talk(dialogue_module.Dialogue(lines))

    def _read_slab(self, slab) -> None:
        """Kamenna deska: text z src/lore.py a zapis do Deniku.

        Prectena deska se da precist znovu kdykoliv - jak tady, tak v Deniku
        (akce `journal`). HUD o neprectenych deskach mlci, hrac je ma najit.
        """
        tablet = slab.tablet
        if tablet is None:
            return
        slab.read = True
        first = self.inventory.read_lore(tablet.key)
        if first:
            sfx.play("checkpoint")
        self.open_talk(dialogue_module.Dialogue(tablet.lines, speaker="Kamenná deska"))

    def _save_at(self, star) -> None:
        """Ukladaci hvezda: doplni zivoty a ulozi hru, jako SAVE v Undertale."""
        if self.level.index in violet.MAPS:
            self.inventory.violet_star = self.level.stars.index(star)
        lines = star.talk(self.inventory)
        sfx.play("save")
        self.inventory.hp = self.inventory.max_hp
        self.player.heal_full()
        save.save(self.level_index, self.inventory)
        if len(outfits.unlocked(self.inventory)) > 1:
            self.wardrobe_index = outfits.unlocked(self.inventory).index(self.inventory.outfit_equipped)
            self.state = WARDROBE
            self.show_banner("Uloženo. Vyber si outfit u hvězdy.")
        else:
            self.open_talk(dialogue_module.Dialogue(lines))

    def _wardrobe_event(self, event):
        if event.type != pygame.KEYDOWN:
            return
        keys = outfits.unlocked(self.inventory)
        if keybinds.matches(event.key, "cancel"):
            self.state = PLAYING
        elif keybinds.matches(event.key, "up"):
            self.wardrobe_index = (self.wardrobe_index - 1) % len(keys)
            sfx.play("menu_move")
        elif keybinds.matches(event.key, "down"):
            self.wardrobe_index = (self.wardrobe_index + 1) % len(keys)
            sfx.play("menu_move")
        elif keybinds.matches(event.key, "confirm", "interact"):
            self.inventory.outfit_equipped = keys[self.wardrobe_index]
            save.save(self.level_index, self.inventory)
            sfx.play("item_get")
            self.state = PLAYING
            self.show_banner("Outfit: " + outfits.COSTUMES[self.inventory.outfit_equipped][0])

    def _draw_wardrobe(self):
        rect = ui.window(self.canvas, "ROSE / ŠATNÍK", 590, 470)
        keys = outfits.unlocked(self.inventory)
        x, top = rect.x + 30, rect.y + 92
        for i, key in enumerate(keys):
            name = outfits.COSTUMES[key][0]
            tone = ui.MINT if i == self.wardrobe_index else ui.PAPER
            prefix = "> " if i == self.wardrobe_index else "  "
            ui.text(self.canvas, prefix + name, x, top + i*24, 18, tone)
        selected = keys[self.wardrobe_index]
        center_x = rect.right - 105
        from src import hero
        seq = outfits.frames("idle", hero.RIGHT, selected)
        if seq:
            img, _anchor = seq[0]
            preview = pygame.transform.scale(img, (img.get_width()*2,img.get_height()*2))
            self.canvas.blit(preview, preview.get_rect(midbottom=(center_x,rect.y+310)))
        ui.paragraph(self.canvas, outfits.COSTUMES[selected][5], rect.x+31, rect.bottom-76, rect.width-62)
        ui.text(self.canvas, "↑ ↓ VÝBĚR    ENTER OBLÉCT    ESC ZPĚT", rect.x+31, rect.bottom-31, 16, ui.MUTED)

    def _talk_event(self, event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        if keybinds.matches(event.key, "confirm", "interact", "jump", "attack"):
            self.dialog.confirm()

    def _paused_event(self, event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        if keybinds.matches(event.key, "up", "down"):
            delta = -1 if keybinds.matches(event.key, "up") else 1
            self.pause_index = (self.pause_index + delta) % len(PAUSE_CHOICES)
            sfx.play("menu_move")
            return
        if keybinds.matches(event.key, "cancel"):
            choice = "Pokračovat"
        elif keybinds.matches(event.key, "confirm"):
            choice = PAUSE_CHOICES[self.pause_index]
        elif keybinds.matches(event.key, "item"):
            choice = "Batoh"
        elif keybinds.matches(event.key, "journal"):
            choice = "Deník"
        else:
            choice = {pygame.K_o: "Ovládání", pygame.K_m: "Hlavní menu",
                      pygame.K_F5: "Návrat na checkpoint"}.get(event.key)
        if choice == "Pokračovat":
            sfx.play("unpause")
            self.state = PLAYING
        elif choice == "Batoh":
            self.open_backpack()
        elif choice == "Deník":
            self.open_journal()
        elif choice == "Nastavení":
            self._open_options(PAUSED)
        elif choice == "Ovládání":
            self.open_controls(PAUSED)
        elif choice == "Hlavní menu":
            self.open_menu()
        elif choice == "Návrat na checkpoint":
            self.player.respawn()
            sfx.play("unpause")
            self.state = PLAYING
            self.show_banner("Návrat na kontrolní bod.")

    def _prompt_event(self, event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        if self.state == LEVEL_CLEAR:
            self.enter_level(violet.next_level(self.level_index))
        elif self.state == GAME_OVER:
            if self.game_over_timer < GAME_OVER_LOCK:
                return
            if keybinds.matches(event.key, "confirm", "jump"):
                self.inventory.hp = self.inventory.max_hp
                self.enter_level(self.level_index)
            elif keybinds.matches(event.key, "cancel"):
                self.open_menu()
        else:
            self.open_menu()

    # --- Update ---
    def update(self) -> None:
        # rozlozeni dotykovych tlacitek: ve hre D-pad + akce, jinde menu
        touch_controls.set_mode("play" if self.state == PLAYING else "menu")

        if self.banner_timer > 0:
            self.banner_timer -= 1

        if self.state == MENU:
            self.menu.update()
            return
        if self.state == OPTIONS:
            self.options.update()
            return
        if self.state == CONTROLS:
            self.controls.update()
            return
        if self.state == TALK:
            self.dialog.update()
            if self.dialog.done:
                if getattr(self.dialog, "after_shop", False):
                    self.shop = Shop(self.inventory, self.level.act)
                    self.state = SHOP
                else:
                    self.state = PLAYING
                if getattr(self.dialog, "banner_after", ""):
                    self.show_banner(self.dialog.banner_after)
                self.dialog = None
            return
        if self.state == PASS_VISION:
            if self.pass_vision.advance():
                self.pass_vision = None
                self.state = PLAYING
            return
        if self.state == TRIO_SCENE:
            scene = self.trio_scene
            finished = scene.advance()
            if scene.outro:
                self.level.has_key = scene.time >= trio_scene.RETURN_KEY
            else:
                self.level.has_key = scene.time < 3.3
            if finished:
                self._finish_trio_scene()
            return
        if self.state == INTRO:
            self.intro.update()
            if self.intro.finished:
                self._arrive()
            return
        if self.state == ARRIVAL:
            # svet zije (Rose dopadne na zem, dycha), jen kameru vede prichod
            self.arrival.update()
            self.player.handle_input(NO_KEYS)
            self.player.update(self.level)
            self.level.update(self.player)
            self._arrival_camera()
            if self.arrival.finished:
                self._first_words()
            return
        if self.state == SHOP:
            self.shop.update()
            if self.shop.finished:
                self.shop = None
                self.state = PLAYING
            return
        if self.state == BACKPACK:
            self.backpack.update()
            if self.backpack.finished:
                self.backpack = None
                self.state = self.overlay_return
            return
        if self.state == JOURNAL:
            self.journal.update()
            if self.journal.finished:
                self.journal = None
                self.state = self.overlay_return
            return
        if self.state == BATTLE:
            self.battle.update()
            if self.battle.result is not None:
                self._end_battle(self.battle.result)
            return
        if self.state == ENCOUNTER:
            self.transition += 1
            if self.alert and self.transition == ALERT_FRAMES:
                sfx.play("flash")
            if self.transition >= self._transition_length():
                self.state = BATTLE
            return
        if self.state == GAME_OVER:
            self.game_over_timer += 1
            if self.game_over_timer == 24:
                sfx.play("heart_break")
            elif self.game_over_timer == 70:
                sfx.play("heart_shatter")
            return
        if self.state != PLAYING:
            return

        keys = pygame.key.get_pressed()
        self.player.handle_input(keys)
        self.player.update(self.level)

        events = self.level.update(self.player)
        self.inventory.coins += events["coins"]
        if events["cage"] is not None:
            self._rescued(events["cage"])

        # Klec do teto rady nepatri: hlasku rika sama v bublinè nad sebou a
        # jeden sek muze trefit klec i truhlu zaroven - kdyby se tu klec
        # chytla driv, hrac by o predmet z truhly prisel.
        if events["chest"]:
            self._chest_loot()
        elif events["checkpoint"]:
            sfx.play("checkpoint")
            self.show_banner("Hvězda se rozzářila.")
        elif events["wall"]:
            self.show_banner("Zeď povolila...")
        elif events["gate"]:
            sfx.play("gate")
            self.show_banner("Někde se něco pohnulo.")
        elif events["portal"]:
            sfx.play("portal")
            self.show_banner("Brána tě vyplivla jinde.")

        if self.inventory.hp <= 0:
            self._game_over()
            return

        if self.level.index in violet.MAPS and self.state == PLAYING and self._violet_field():
            return
        if (self.level.index == violet.BELL_PASS
                and not self.inventory.bell_pass_scene_seen
                and len(self.inventory.bell_pass_rung) == 3
                and self.player.rect.centerx >= 181 * 32):
            self.inventory.bell_pass_scene_seen = True
            save.save(self.level_index, self.inventory)
            sfx.play("bell_ominous")
            self.pass_vision = bell_pass.GateVision()
            self.state = PASS_VISION
            return

        if self.boss_spawn is not None and not self.boss_defeated:
            bx = self.boss_spawn[0]
            if abs(self.player.rect.centerx - bx) < BOSS_TRIGGER:
                self.encounter = None
                # boss se ohlasi sam - vykricnik by tu byl navic
                self._begin_battle(battle_module.boss_battle(self.level.act, self.inventory),
                                   alert=False)
                return

        if events["passage"]:
            sfx.play("portal")
            if self.level.is_training:
                self.leave_training()
            else:
                self.enter_training()
            return

        if events["door"]:
            sfx.play("level_clear")
            if self.level_index == violet.BELL_PASS:
                save.save(self.level_index, self.inventory)
                self.state = VICTORY
                return
            save.save(violet.next_level(self.level_index), self.inventory)
            self.state = LEVEL_CLEAR
            return

        # az uplne nakonec - kdo uz stoji ve dverich, toho nikdo nezastavi
        self._check_encounter()

    def _encounters_allowed(self) -> bool:
        """Trh, arena (boss) a cviciste zustavaji bez setkani."""
        if self.level.index in violet.MAPS or self.level.is_market or self.boss_spawn is not None or self.level.is_training:
            return False
        return bool(encounters.for_act(self.level.act))

    def _start_encounter(self) -> bool:
        key = encounters.pick(self.level.act)
        if key is None:
            return False
        self.encounter = key
        self.encounters_taken += 1
        self._begin_battle(battle_module.encounter_battle(key, self.inventory), alert=True)
        return True

    def _check_encounter(self) -> bool:
        """Nahodne setkani jako v Undertale. True = souboj prave zacal.

        Kolik setkani v levelu bude, urcuje `encounters.plan_count` - casto
        zadne, nejcasteji jedno, zridka dve. Nejde o pevne misto: losuje se,
        po kolika ujitych pixelech prijde. Zivoty se nehlidaji - lektvary
        maji smysl.

        Ve vzduchu se nehazi - kdo je nad propasti, ten by se po souboji vratil
        do padu a to neni fer.
        """
        if not self._encounters_allowed():
            return False
        if self.encounters_taken >= self.encounters_planned:
            return False
        if self.encounter_cooldown > 0:
            self.encounter_cooldown -= 1
            return False
        if not self.player.on_ground:
            return False

        self.walked += abs(self.player.vx)
        if self.walked < self.encounter_at:
            return False
        return self._start_encounter()

    def _begin_battle(self, battle, alert: bool) -> None:
        """Souboj nezacne hned: nejdriv "!" nad hlavou, pak zablesk srdce."""
        self.battle = battle
        self.alert = alert
        self.transition = 0
        self._stop_music_for_battle()
        rect = self.level.camera.apply(self.player.rect)
        self.heart_from = (round(rect.centerx * VIEW.width / VIEW.world_width),
                           round((rect.y + 18) * VIEW.height / VIEW.world_height))
        self.state = ENCOUNTER
        self._snapshot_world()
        sfx.play("alert" if alert else "flash")

    def _transition_length(self) -> int:
        return (ALERT_FRAMES if self.alert else 0) + FLASH_FRAMES + BLINK_FRAMES + FLY_FRAMES

    def _snapshot_world(self) -> None:
        """Svet bez HUD jako cernobily a invertovany snimek pro zablesk."""
        self._draw_world()
        snapshot = pygame.transform.scale(self.world, VIEW.size)
        grayscale = getattr(pygame.transform, "grayscale", None)   # pygame >= 2.1.4
        if grayscale is not None:
            mono = grayscale(snapshot)
        else:
            mono = snapshot.copy()
            mono.fill((255, 255, 255), special_flags=pygame.BLEND_RGB_MULT)
        inverted = pygame.Surface(mono.get_size())
        inverted.fill((255, 255, 255))
        inverted.blit(mono, (0, 0), special_flags=pygame.BLEND_RGB_SUB)
        self.flash_mono, self.flash_inverted = mono, inverted

    def _game_over(self) -> None:
        self.game_over_timer = 0
        assets.stop_music(2000)
        self.state = GAME_OVER

    def _rescued(self, cage) -> None:
        """Tvorecek je venku: zapise se do inventare, at tam zustane.

        Hlasku rika sam v bublinè nad klecí (src/rescue.py), takze se tu
        nic neotvírá - jen pri kazdem milniku se ozve, ze to uz neco
        znamena pro obchod.
        """
        if not self.inventory.rescue(cage.name):
            return
        count = self.inventory.rescued_count
        for need, cut, _item in rescue.MILESTONES:
            if count == need:
                sfx.play("item_get")
                self.show_banner(f"Tvorečků: {count}. Na trhu to poznají ({cut} % dolů).")
                break

    def _chest_loot(self) -> None:
        """Truhla dala coiny a k tomu predmet - jako v Undertale."""
        chest = self.level.last_opened_chest
        lines = []
        if chest is not None:
            costume = outfits.chest_costume(self.level, chest)
            if costume and costume not in self.inventory.outfits_unlocked:
                self.inventory.outfits_unlocked.add(costume)
                sfx.play("item_get")
                lines.append("* Odemčen nový outfit: " + outfits.COSTUMES[costume][0] + "!")
                lines.append("* Převlékání je dostupné u každé ukládací hvězdy.")
                save.save(self.level_index, self.inventory)
            item_key = chest.loot(chest.rect.x * 31 + self.level_index)
            item = stats.ITEMS[item_key]
            if self.inventory.add_item(item_key):
                sfx.play("item_get")
                if self.inventory.is_equipped(item_key):
                    stat = "ÚTOK" if item.kind == "weapon" else "OBRANA"
                    value = self.inventory.atk if item.kind == "weapon" else self.inventory.defense
                    lines.append(
                        f"* Našel jsi {item.name} a rovnou sis to nasadil. "
                        f"{stat} {value}. (+{chest.reward} coinů)"
                    )
                else:
                    lines.append(f"* Našel jsi {item.name}. (+{chest.reward} coinů)")
                lines.append(f"* {item.flavor}")
            else:
                lines.append(f"* Byl tam {item.name}, ale batoh je plný. (+{chest.reward} coinů)")
        self.open_talk(dialogue_module.Dialogue(lines or ["* Truhla je prázdná."]))

    def _end_battle(self, result: str) -> None:
        name = self.battle.boss_name if self.battle is not None else ""
        self.battle = None

        if self.practice is not None:
            # cvicny zapas: vse se vrati, jak bylo, jen socha si vyhru pamatuje
            statue, before = self.practice
            self.practice = None
            self.inventory.load_dict(before)
            if result in ("win", "spared"):
                statue.cleared = True
                self.training_cleared.add(statue.act)
            self.show_banner({
                "win": f"{name} padl. Cvičně.",
                "spared": f"{name} se ti uklonil.",
                "fled": "Odešel jsi ze zápasu.",
                "lost": "Prohra. Zkus to znovu.",
            }.get(result, "Konec zápasu."))
            if result in ("win", "spared", "fled"):
                self._play_level_music()
            self.state = PLAYING
            return

        if result == "lost":
            self._game_over()
            return

        if self.level.index == violet.GATEHOUSE and self.inventory.violet_stage == violet.DUEL:
            self._save_violet_stage(violet.RECONCILE)
            self._start_trio_scene(True)
            return

        if self.encounter is not None:
            # nahodne setkani neodemyka dveře - hrac pokracuje tam, kde stal
            self.encounter = None
            self.walked = 0.0
            self.encounter_cooldown = encounters.COOLDOWN
            self.encounter_at = encounters.schedule_next()
            self.show_banner({
                "win": f"{name} je pryč.",
                "spared": f"{name} tě nechal jít.",
                "fled": "Utekl jsi. Nikdo tě nehonil.",
            }.get(result, "Je po všem."))
            self._play_level_music()
            save.save(self.level_index, self.inventory)
            self.state = PLAYING
            return

        self.boss_defeated = True
        self.level.has_key = True
        self.show_banner("Dveře jsou otevřené." if result == "win" else "Dveře se otevřely samy.")
        self._play_level_music()
        self.state = PLAYING
        # schopnost se odemkne jeste pred ulozenim, at zustane i po nacteni
        self._reward_ability()
        save.save(self.level_index, self.inventory)

    def _reward_ability(self) -> None:
        """Po bossovi aktu nechava hrac neco noveho umet.

        Akt 1 dava dash. Nerozhoduje, jestli boss padl nebo byl usetreny -
        schopnost je odmena za to, ze ho hrac zvladl.
        """
        if self.level.act != 1:
            return
        if not self.inventory.unlock_ability(stats.DASH):
            return
        sfx.play("item_get")
        self.open_talk(dialogue_module.Dialogue([
            "* Naučil ses DASH. Zkus akci Dash.",
            "* Vzduch za tebou se ještě chvíli chvěje.",
        ]))

    # --- Vykresleni ---
    def draw(self) -> None:
        self._world_visible = False
        self.canvas.fill((0, 0, 0, 255))
        if self.state == OPTIONS:
            self.options.draw(self.canvas)
        elif self.state == CONTROLS:
            self.controls.draw(self.canvas)
        elif self.state == INTRO:
            self.intro.draw(self.canvas)
        elif self.state == TRIO_SCENE:
            self.trio_scene.draw(self.canvas)
        elif self.state == ARRIVAL:
            self._draw_world()
            self.arrival.draw(self.canvas)
        elif self.state == MENU or self.level is None:
            self.menu.draw(self.canvas)
        elif self.state == BATTLE:
            self.battle.draw(self.canvas)
        elif self.state == ENCOUNTER:
            self._draw_transition()
        elif self.state == GAME_OVER:
            self._draw_game_over()
        else:
            self._draw_world()

            if self.state == TALK and self.dialog is not None:
                self.dialog.draw(self.canvas)
            elif self.state == SHOP and self.shop is not None:
                self.shop.draw(self.canvas)
            elif self.state == BACKPACK and self.backpack is not None:
                self.backpack.draw(self.canvas)
            elif self.state == JOURNAL and self.journal is not None:
                self.journal.draw(self.canvas)
            elif self.state == WARDROBE:
                self._draw_wardrobe()
            elif self.state == PAUSED:
                self._draw_pause()
            elif self.state == LEVEL_CLEAR:
                self._draw_overlay("LEVEL SPLNĚN", "libovolná klávesa = další level")
            elif self.state == PASS_VISION:
                self.pass_vision.draw(self.canvas)
            elif self.state == VICTORY and self.level_index == violet.BELL_PASS:
                self._draw_overlay("PODHRADÍ ČERNOTRNU", "libovolná klávesa = menu",
                                   ["Tady končí současná hratelná část.",
                                    "Hrad a závěrečná kapitola teprve přijdou."])
            elif self.state == VICTORY:
                self._draw_overlay("DOKONČENO", "libovolná klávesa = menu", self._ending())

        self._present()

    def _draw_world(self) -> None:
        """Nakresli svet v nativnim meritku a priprav pruhlednou vrstvu HUD."""
        # pri rozhovoru nebo v obchode se bublina "E" nad NPC nekresli
        prompts_for = self.player if self.state == PLAYING else None
        self.level.draw(self.world, prompts_for)
        if self.level.index in violet.MAPS:
            if self.state == TALK and getattr(self.dialog, "keeper_gift", False):
                hand = self.level.camera.apply(self.player.rect)
                violet.key(self.world, hand.centerx + 17, hand.bottom - 33)
            if self.level.trio_spot and self.inventory.violet_stage in (violet.WITH_KEY, violet.COMPLETE):
                x, y = self.level.trio_spot
                x -= int(self.level.camera.x)
                y -= int(self.level.camera.y)
                stage = self.inventory.violet_stage
                for i, gap in enumerate((40, 74, 104)):
                    violet.draw_slime(self.world, i, x+gap, y, self.level.clock/60,
                                      direction=-1, mood="laugh" if stage == violet.COMPLETE else "idle")
        self._draw_boss_idle(self.world)
        self.player.draw(self.world, self.level.camera)
        # predni stebla travy pres paty vseho, co stoji na zemi
        self.level.draw_front(self.world)
        self.level.draw_lighting(self.world, self.player)
        # hlaska osvobozeneho tvorecka patri nad svetlo i nad travu
        self.level.draw_bubbles(self.world)
        self._world_visible = True
        self.canvas.fill((0, 0, 0, 0))

    def _draw_boss_idle(self, surface: pygame.Surface) -> None:
        """Boss stoji v arene, dokud k nemu hrac nedojde."""
        if self.boss_spawn is None or self.boss_defeated:
            return
        from src.art import BOSSES

        frames, _name = BOSSES[self.level.act]
        # vycisteny sprite (bez prusvitneho smeti pod nohama), jinak boss
        # stoji o par pixelu nad zemi
        image = grounded_sprite(frames[(self.level.clock // 16) % len(frames)], 96)
        if image is None:
            return
        ground = self.level.camera.apply(
            pygame.Rect(self.boss_spawn[0] + 16, self.boss_spawn[1] + 32, 1, 1)
        )
        plant_sprite(surface, image, ground.x, ground.y)

    def _present(self) -> None:
        # The world goes straight to the display. Text and panels use their own
        # coordinates, so changing UI size cannot stretch a column of world pixels.
        if self._output.size != self.screen.get_size():
            self.screen.fill(color("cave_deep"))
        target = self.screen.subsurface(self._output)
        if self._world_visible:
            scale_pixels(self.world, target)
            if self.level is not None and self.state in (PLAYING, TALK):
                self._draw_hud(target)
        ui = self.canvas
        if ui.get_size() != target.get_size():
            if self._frame is None or self._frame.get_size() != target.get_size():
                self._frame = pygame.Surface(target.get_size(), pygame.SRCALPHA)
            scale_pixels(ui, self._frame)
            ui = self._frame
        target.blit(ui, (0, 0))
        self._world_visible = False
        # dotykova tlacitka az uplne nahore, pres cely obraz vcetne letterboxu
        touch_controls.draw(self.screen)
        pygame.display.flip()

    def _draw_hud(self, target: pygame.Surface) -> None:
        """Place small cached cards directly on display pixels, before the dialogue layer."""
        inv, level = self.inventory, self.level
        title = level.name if level.is_training else f"Akt {level.act} / {level.name}"
        if level.is_training:
            details = f"Trénink {sum(s.cleared for s in level.statues)}/{len(level.statues)}"
        else:
            key_label = violet.KEY_NAME if level.index in violet.MAPS and inv.violet_stage != violet.INTRO else "Klíč"
            details = f"{key_label} {'ano' if level.has_key else 'ne'}   Truhly {level.opened_chests}/{level.total_chests}"
        counts = []
        if level.trail:
            counts.append(f"Mince {level.trail_found}/{len(level.trail)}")
        if level.cages:
            counts.append(f"Tvorečci {level.freed_cages}/{level.total_cages}")
        lines = [title, details] + (["   ".join(counts)] if counts else [])
        money = f"Úr. {inv.level}   Mince {inv.coins}"
        hp = f"{inv.hp}/{inv.max_hp}"
        controls = f"{ui.key('item')} Batoh    {ui.key('journal')} Deník" if self.state == PLAYING else ""
        banner = self.banner if self.banner_timer > 0 else ""
        zoom = max(1, round(target.get_height() / 350))
        key = (zoom, target.get_size(), tuple(lines), money, hp, controls, banner)
        if key != self._hud_key:
            font = fonts.get(8)
            line_h = font.size("Úř")[1]
            cards = []
            pad = 5 * zoom

            def card(width, height):
                image = pygame.Surface((width, height), pygame.SRCALPHA)
                ui.box(image, image.get_rect(), cut=2)
                return image

            def place(image, anchor, point):
                if zoom > 1:
                    image = pygame.transform.scale_by(image, zoom)
                cards.append((image, image.get_rect(**{anchor: point})))

            left_w = max(73, font.size(money)[0] + 8, font.size(hp)[0] + 49)
            left = card(left_w, 2 * line_h + 6)
            ui.text(left, "HP", 4, 2, 8, ui.ROSE)
            ui.meter(left, pygame.Rect(18, 2 + line_h // 2, 25, 3),
                     inv.hp, inv.max_hp, ui.ROSE)
            ui.text(left, hp, left_w - 4, 2, 8, ui.PAPER, "topright")
            ui.text(left, money, 4, line_h + 4, 8, ui.MUTED)
            place(left, "topleft", (pad, pad))

            width = max(font.size(line)[0] for line in lines) + 8
            right = card(width, len(lines) * (line_h + 1) + 4)
            for i, line in enumerate(lines):
                ui.text(right, line, width - 4, 2 + i * (line_h + 1), 8,
                        ui.MINT if i == 0 else ui.PAPER, "topright")
            place(right, "topright", (target.get_width() - pad, pad))
            if controls:
                keys = card(font.size(controls)[0] + 8, line_h + 5)
                ui.text(keys, controls, 4, 2, 8, ui.MUTED)
                place(keys, "bottomleft", (pad, target.get_height() - pad))
            if banner:
                notice = card(font.size(banner)[0] + 10, line_h + 6)
                ui.text(notice, banner, 5, 3, 8)
                place(notice, "midbottom", (target.get_width() // 2,
                                             target.get_height() - pad - (line_h + 8) * zoom))
            self._hud_key, self._hud_cards = key, cards
        target.blits(self._hud_cards)

    def _draw_pause(self) -> None:
        panel = ui.window(self.canvas, "Pauza", 880, 470)
        x, y = panel.x+26, panel.y
        split = x+296
        self.canvas.fill(ui.EDGE, (split, y+78, 1, 304))
        for i, choice in enumerate(PAUSE_CHOICES):
            rect = pygame.Rect(x, y+78+i*43, 277, 37)
            tint = ui.focus(self.canvas, rect, i == self.pause_index)
            ui.text(self.canvas, choice, x+10, rect.centery, 16, tint, "midleft")
        rows = (("left","Doleva"), ("right","Doprava"), ("jump","Skok / plachtění"),
                ("attack","Útok"), ("dash","Dash"), ("interact","Interakce"),
                ("item","Batoh"), ("journal","Deník"))
        sx, right = split+22, panel.right-26
        ui.text(self.canvas, "HERNÍ KLÁVESY", sx, y+78, 16, ui.MINT)
        for i, (action, label) in enumerate(rows):
            row_y = y+115+i*32
            ui.text(self.canvas, label, sx, row_y)
            ui.text(self.canvas, keybinds.describe(action), right, row_y, 16, ui.MUTED, "topright")
        self.canvas.fill(ui.EDGE, (x,y+393,panel.width-52,1))
        ui.hints(self.canvas, [(ui.key("confirm"), "Vybrat"), (ui.key("cancel"), "Zpět do hry")], x, y+415)

    def _draw_overlay(self, title: str, hint: str, lines: list[str] = ()) -> None:
        panel = ui.window(self.canvas, title, 850, 200+len(lines)*35)
        x, y = panel.x+26, panel.y+85
        for line in lines:
            y = ui.paragraph(self.canvas, line, x, y, panel.width-52) + 9
        ui.text(self.canvas, hint, x, panel.bottom-47, 16, ui.MINT)

    def _ending(self) -> list[str]:
        """Konec podle toho, jak hrac bojoval - jako v Undertale.

        Kdo nikoho nezabil, odchazi jinak nez ten, za kym zustala cesta
        padlych. Pocitaji se bossove i nahodna setkani (Inventory.kills /
        spared).
        """
        kills, spared = self.inventory.kills, self.inventory.spared
        if kills == 0:
            return ["Brána nahoru se otevřela.",
                    "Cestou nikdo nepadl. Nebe tě poznalo hned."] + self._ending_creatures()
        if spared == 0:
            return ["Brána nahoru se otevřela.",
                    "Nebe se zeptalo, kdo to přichází.",
                    "Nikdo neodpověděl."] + self._ending_creatures()
        return ["Brána nahoru se otevřela.",
                f"Za tebou zůstalo {spared}x milost a {kills}x ticho.",
                "Nebe chvíli váhalo. Pak tě pustilo dál."] + self._ending_creatures()

    def _ending_creatures(self) -> list[str]:
        """Radek o tvoreccích z klecí - kdo je pustil, neodchazi sam.

        Pri genocide (nikdo neusetren) nepřijdou, i kdyz je hrac pustil:
        vedí, kudy sel, a to je dost. Kdo nikoho nezabil a pustil skoro
        vsechny, toho doprovodí.
        """
        count = self.inventory.rescued_count
        total = rescue.total_in_game()
        share = count / total if total else 0.0

        if self.inventory.kills and self.inventory.spared == 0:
            if count:
                return [f"Pustil jsi {count} tvorečků. Žádný z nich nepřišel."]
            return ["Klece zůstaly zavřené. Nikdo se za tebou nedíval."]
        if self.inventory.kills == 0 and share >= RESCUE_ENDING:
            return [f"Šlo s tebou {count} tvorečků z klecí.",
                    "Doprovodili tě až k bráně a dívali se, jak jdeš dál."]
        if count:
            return [f"{count} tvorečků ví, kudy jsi šel. Ostatní jsou pořád v klecích."]
        return ["Klece jsi minul. Pořád v nich někdo je."]

    def _heart(self, size: int) -> pygame.Surface | None:
        image = load_sprite(HEART_FULL)
        return pygame.transform.scale(image, (size, size)) if image is not None else None

    def _draw_transition(self) -> None:
        """Vykricnik nad hlavou, pak cerna, tri bliknuti srdce a let do ramecku."""
        alert = ALERT_FRAMES if self.alert else 0
        t = self.transition
        if t < alert:
            self._draw_world()
            x, y = self.heart_from
            pop = min(1.0, t / 6)            # vykricnik vyskoci, neobjevi se
            bubble = pygame.Rect(0, 0, int(30 * pop) + 2, int(38 * pop) + 2)
            bubble.midbottom = (x, y - 40)
            pygame.draw.rect(self.canvas, color("cave_deep"), bubble.inflate(6, 6), border_radius=8)
            pygame.draw.rect(self.canvas, color("parchment"), bubble, border_radius=6)
            if pop >= 1.0:
                mark = self.fonts["mid"].render("!", color("spike"), outline=color("cave_deep"))
                self.canvas.blit(mark, mark.get_rect(center=bubble.center))
            return

        heart = self._heart(HEART_SIZE)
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
        if k < BLINK_FRAMES:
            if (k // 5) % 2 == 0:
                self.canvas.blit(heart, heart.get_rect(center=self.heart_from))
            return
        f = min(1.0, (k - BLINK_FRAMES) / FLY_FRAMES)
        goal = self.battle.button_heart_pos()
        x = self.heart_from[0] + (goal[0] - self.heart_from[0]) * f
        y = self.heart_from[1] + (goal[1] - self.heart_from[1]) * f
        self.canvas.blit(heart, heart.get_rect(center=(int(x), int(y))))

    def _draw_game_over(self) -> None:
        """Konec jako v Undertale: srdce praskne, rozsype se a pak slova."""
        self.canvas.fill((0, 0, 0))
        t = self.game_over_timer
        center = (VIEW.center_x, VIEW.height // 2 - 60)
        size = 44
        heart = self._heart(size)
        if heart is not None and t < 70:
            if t < 24:
                self.canvas.blit(heart, heart.get_rect(center=center))
            else:
                # pulene: dve poloviny od sebe, chvili se chveji
                gap = 2 + (t - 24) // 12
                shake = ((t // 2) % 3 - 1) if t > 50 else 0
                left = heart.subsurface((0, 0, size // 2, size))
                right = heart.subsurface((size // 2, 0, size - size // 2, size))
                top = center[1] - size // 2
                self.canvas.blit(left, (center[0] - size // 2 - gap + shake, top))
                self.canvas.blit(right, (center[0] + gap + shake, top))
        elif heart is not None and t < 130:
            # strepy se rozletnou a padaji
            shard = pygame.transform.scale(heart, (8, 8))
            k = t - 70
            for i in range(6):
                angle = -2.6 + i * 0.95
                x = center[0] + math.cos(angle) * 3.2 * k
                y = center[1] + math.sin(angle) * 3.2 * k + 0.09 * k * k
                self.canvas.blit(shard, (int(x), int(y)))

        if t >= 110:
            title = self.fonts["big"].render("KONEC HRY", color("parchment"))
            title.set_alpha(min(255, (t - 110) * 6))
            self.canvas.blit(title, (VIEW.width // 2 - title.get_width() // 2, center[1] - 30))
        message = "Nesmíš to teď vzdát...  Drž se odhodlání!"
        if t >= GAME_OVER_TEXT:
            shown = message[: (t - GAME_OVER_TEXT) // 2]
            text = self.fonts["small"].render(shown, color("parchment"))
            self.canvas.blit(text, (VIEW.width // 2 - text.get_width() // 2, center[1] + 50))
        if t >= GAME_OVER_TEXT + 2 * len(message):
            hint = self.fonts["small"].render(
                f"{keybinds.describe('confirm')} = zkusit znovu    "
                f"{keybinds.describe('cancel')} = menu",
                color("gold"),
            )
            self.canvas.blit(hint, (VIEW.width // 2 - hint.get_width() // 2, VIEW.height - 90))


if __name__ == "__main__":
    Game().run()
 
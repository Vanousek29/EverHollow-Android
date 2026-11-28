# PROMPT — Port hry EverHollow na Android (APK přes GitHub, bez Android Studia)

Zkopíruj tenhle soubor jako první zprávu Claudovi v novém repu. Claude: tohle jsou
tvoje instrukce. Čti je celé, pak postupuj podle „Plán" krok za krokem. Mluv česky.

---

## Kontext

Tohle je repo s hrou **EverHollow** — 2D akční plošinovka/puzzle v **Pythonu + pygame**.
Cíl: udělat z ní **nativní Android aplikaci (.apk)**, kterou buildujeme **na GitHubu
přes GitHub Actions** (žádné Android Studio na počítači uživatele).

Hra se normálně spouští `python main.py`. Ovládá se klávesnicí. Struktura:

```
main.py                 # herní smyčka, event loop, stavy (MENU/PLAYING/...)
src/                    # moduly hry
  keybinds.py           # akce -> klávesy; API: pressed(held, "jump"), matches(key,"jump"), keys_for(action)
  controls.py           # obrazovka přebindování
  save.py               # SAVE_PATH = vedle main.py (savegame.json)
  config.py             # nastavení -> settings.json vedle main.py
  intro.py              # intro VIDEO přes PyAV (import av) z assets/intro/*.mp4
  player.py, level.py, ...
assets/                 # ~180 MB grafiky, zvuků a 2 videa (assets/intro/)
levels/
```

**Důležité o vstupu (ověřeno ve zdrojáku):**
- Držené klávesy: hra volá `pygame.key.get_pressed()` a pak `player.handle_input(keys)`
  a `keybinds.pressed(held, action)`. Výsledek se indexuje konstantou klávesy: `held[key]`.
- Diskrétní akce (skok, útok, pauza...): přes `pygame.event.get()` → `KEYDOWN`/`KEYUP`,
  vyhodnocuje se `keybinds.matches(event.key, "jump")`.
- Ovládání je abstrahované na **akce** (`"jump"`, `"attack"`, `"left"`, `"interact"`,
  `"cancel"`, `"confirm"`, `"item"`, `"journal"`, `"up"`, `"down"`, `"dash"`, `"right"`).
  Toho využijeme pro dotyk — nic nepřemapováváme natvrdo.

## Co je v tomhle balíčku připravené (drop-in)

```
PROMPT.md                         # tenhle soubor
buildozer.spec                    # konfigurace Android buildu (main.py v kořeni repa)
.github/workflows/android.yml     # GitHub Actions: vybuildí APK a dá do Artifacts
android/__init__.py
android/platform.py               # detekce Androidu + zapisovatelná složka (save/config/keybinds)
android/touch_controls.py         # dotykové ovládání (virtuální D-pad + tlačítka)
android/intro_player.py           # přehrání předrenderovaného intra na Androidu (bez PyAV)
tools/prerender_intro.py          # na PC převede assets/intro/*.mp4 -> frames + zvuk pro Android
```

## Zásadní rozhodnutí uživatele

- **Cíl:** nativní APK přes **Buildozer + python-for-android** (ne web/WASM). Doporučeno mnou.
- **Video (intro/cutscény):** uživatel chce **zachovat video**. PyAV (`import av`) se na
  Android **nezkompiluje**, takže:
  - **Primární, spolehlivá cesta:** video na PC **předrenderovat** na sekvenci snímků +
    zvuk (`tools/prerender_intro.py`), a na Androidu ho přehrát přes `android/intro_player.py`
    (čistě pygame, žádný PyAV). Vizuálně to zůstane „video". **Tohle udělej.**
  - *Volitelný upgrade později:* nativní `MediaPlayer` přes `pyjnius`. Rizikové (SDL vlastní
    okno), neřeš to teď — jen pokud základ pojede a uživatel to bude chtít.

---

## Plán (dělej v tomhle pořadí, po každém kroku si ověř, že hra na PC pořád běží)

### 0. Předpoklad: hra je v kořeni repa
`main.py` musí být v kořeni repa (vedle `src/`, `assets/`, `levels/`). Pokud je hra
ve složce (např. `source/`), buď ji přesuň do kořene, nebo v `buildozer.spec` uprav
`source.dir`. Ověř `ls`:  musí být vidět `main.py`, `src/`, `assets/`.

### 1. Zapisovatelné cesty (save / keybinds / settings)
Na Androidu nejde zapisovat vedle `main.py`. Použij `android/platform.py:storage_dir()`.
Uprav tři místa tak, aby psala do `storage_dir()`:

- `src/save.py` — nahraď `ROOT`/`SAVE_PATH`:
  ```python
  from android.platform import storage_dir
  SAVE_PATH = os.path.join(storage_dir(), "savegame.json")
  ```
- `src/keybinds.py` — `BINDINGS_PATH = os.path.join(storage_dir(), "keybinds.json")`
- `src/config.py` — `CONFIG_PATH = os.path.join(storage_dir(), "settings.json")`

Na PC `storage_dir()` vrací kořen repa → chování zůstane stejné. Ověř, že save/načtení
na PC pořád funguje.

### 2. Dotykové ovládání
Zapoj `android/touch_controls.py` do `main.py`. Modul je hotový; stačí ho navázat:

1. Nahoře v `main.py` (po `import pygame` a importu `keybinds`):
   ```python
   from android import touch_controls, platform as android_platform
   ```
2. Po vytvoření okna/`_fit_view` (tam, kde znáš velikost obrazovky) jednou zavolej:
   ```python
   touch_controls.install()            # zapne dotyk jen na Androidu / když je povolený
   touch_controls.resize(self.screen.get_size())
   ```
   a při každé změně velikosti (`_fit_view`) znovu `touch_controls.resize(self.screen.get_size())`.
3. V `handle_events()` **jako první věc v cyklu** předej event overlayi:
   ```python
   for event in pygame.event.get():
       touch_controls.handle_event(event)   # může postnout syntetické KEYDOWN/KEYUP
       ...
   ```
4. Podle stavu nastav rozložení tlačítek (hra vs. menu/dialog):
   ```python
   touch_controls.set_mode("play" if self.state == PLAYING else "menu")
   ```
   (klidně to volej v `update()` podle `self.state`).
5. Na konci `draw()` — po tom, co vykreslíš svět na `self.screen` a před `flip()` —
   přidej:
   ```python
   touch_controls.draw(self.screen)
   ```

Jak to funguje (abys tomu rozuměl): overlay sleduje dotyky prstů (`FINGERDOWN/UP/MOTION`,
na PC `MOUSEBUTTONDOWN/UP` pro test), a pro stisknuté virtuální tlačítko:
- přidá reprezentativní klávesu akce do „virtuálně držených" (přes monkeypatch
  `pygame.key.get_pressed()`) → funguje chůze/držení,
- postne `KEYDOWN`/`KEYUP` té klávesy → funguje skok/útok/pauza bez úpravy handlerů.

Takže existující logika hry zůstává nedotčená. Na PC je dotyk **vypnutý** (pokud si ho
nezapneš `EVERHOLLOW_TOUCH=1`), takže nic nerozbije běžné testování.

### 3. Intro video → předrender (zachovat video bez PyAV)
1. **Na PC** (kde PyAV funguje) spusť: `python tools/prerender_intro.py`.
   Vytvoří `assets/intro/prerender/` (JPEG snímky + `audio.ogg` + `meta.json`).
   Commitni to do repa (tím video „vezmeš s sebou" do APK).
2. V `src/intro.py` udělej na Androidu druhou větev: když běžíme na Androidu a existuje
   `assets/intro/prerender/`, použij `android/intro_player.py` (přehraje snímky+zvuk v
   pygame). Na PC nech původní PyAV cestu. Vzor je v hlavičce `android/intro_player.py`.
   - Nejjednodušší: v `Intro.__init__` detekuj `android_platform.is_android()` a deleguj
     metody (`update`, `draw`, `handle_event`, `finished`, `skip`) na `intro_player.FramesIntro`.
3. Ověř, že `import av` je na Androidu **líně** uvnitř funkce (už teď je — `intro.py`
   dělá `import av` lokálně), takže chybějící `av` v APK nic neshodí, dokud ho nezavoláš.
   Jistota: na Androidu PyAV cestu vůbec nevolej.

### 4. buildozer.spec
Je předvyplněný. Zkontroluj:
- `title`, `package.name`, `package.domain`,
- `source.dir = .` a `source.include_exts` pokrývá tvoje přípony (png/jpg/ttf/ogg/mp3/json/txt...),
- `requirements = python3,pygame` (PyAV tam **není** — schválně),
- `orientation = landscape`, `fullscreen = 1`,
- `android.archs = arm64-v8a,armeabi-v7a`.
Ikonu/presplash můžeš doplnit později (`icon.filename`, `presplash.filename`).

### 5. GitHub Actions build
`.github/workflows/android.yml` je hotový — na každý push (a ručně přes „Run workflow")
vybuildí **debug APK** a nahraje ho do **Artifacts**. Android Studio netřeba.

Po pushnutí: GitHub → záložka **Actions** → poslední běh → dole **Artifacts** →
stáhni `everhollow-apk` → rozbal → `*.apk` → přenes do telefonu a nainstaluj
(povolit „instalace z neznámých zdrojů").

**Očekávej, že první build bude chtít 1–3 iterace** (p4a recepty, velikost, přípony).
Čti log kroku „Build with Buildozer", chyby řeš cíleně. Časté věci:
- chybějící přípona v `source.include_exts` → assety se nezabalí,
- příliš velké APK kvůli 180 MB assetů → zatím OK, řeš až když build projde,
- `pygame` recept: p4a ho umí, ale ověř v logu, že se stáhl `pygame` ne `pygame_sdl2`.

### 6. Ověření na zařízení
- Spustí se, naběhne menu, jde ovládat dotykem (D-pad + tlačítka), uloží/načte hru,
  intro přehraje předrenderované video. Pak hlas uživateli, co funguje a co ne.

---

## Hlavní rizika (řekni je uživateli dopředu)
1. **První úspěšný build přes Actions bývá laděním** — není to na jeden zátah.
2. **Velikost APK** kvůli 180 MB assetům — možná bude potřeba později assety hubnout
   nebo dotáhnout zvlášť.
3. **Nativní MP4 přehrávání** jsme obešli předrenderem — je to spolehlivé, ale není to
   „pravý" video dekodér. Pokud uživatel trvá na nativním MediaPlayeru, je to extra práce
   (pyjnius) a řeší se až po funkčním základu.
4. **Výkon** na slabších telefonech — pygame/SDL2 renderuje na CPU; kdyby sekalo, řešit
   až po zprovoznění.

Pracuj v malých krocích, po každém ověř běh na PC (`python main.py`), commituj průběžně.

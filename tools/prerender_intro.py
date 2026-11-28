"""Predrender intro videa pro Android (spoustet NA PC, kde funguje PyAV).

Proc: na Androidu se PyAV (`import av`) nezkompiluje, takze MP4 tam neprehrajeme
primo. Tenhle skript video rozlozi na sekvenci JPEG snimku + zvuk (WAV), ktere
na telefonu prehraje cisty pygame (android/intro_player.py). Vizualne tim video
zustane zachovane.

Pouziti (z korene repa, ve venv s nainstalovanym `av` a `pygame`):
    python tools/prerender_intro.py

Vysledek:
    assets/intro/prerender/
        meta.json          # fps, rozmer, pocet snimku
        frames/000001.jpg  # snimky
        audio.wav          # zvukova stopa (kdyz video/slozka zvuk ma)

Vysledek commitni do repa - tim se video "vezme s sebou" do APK.
"""

import json
import os
import sys
import wave

# aby sly importovat herni moduly (src/intro.py) z korene repa
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402

# --- nastaveni ---
TARGET_FPS = 24          # kolik snimku za sekundu ulozit (plynule a ne obri)
TARGET_HEIGHT = 540      # vyska snimku v px (sirka dopocitana dle pomeru)
JPEG_QUALITY = 85        # kvalita JPEG (pygame.image.save bere 1-100 pro .jpg)

OUT_DIR = os.path.join(ROOT, "assets", "intro", "prerender")
FRAMES_DIR = os.path.join(OUT_DIR, "frames")


def main() -> int:
    pygame.init()
    pygame.display.set_mode((64, 64))      # kvuli convert/image operacim
    try:
        pygame.mixer.init()
    except pygame.error:
        pass

    from src import intro  # reuse tested decode helpers

    video_path = intro.find_video()
    if video_path is None:
        print("CHYBA: v assets/intro/ neni zadne .mp4 video.")
        return 1

    try:
        import av
    except ImportError:
        print("CHYBA: PyAV neni nainstalovane. Spust: pip install av")
        return 1

    os.makedirs(FRAMES_DIR, exist_ok=True)
    # smaz stare snimky, at nezbydou po kratsim videu
    for name in os.listdir(FRAMES_DIR):
        if name.lower().endswith(".jpg"):
            os.remove(os.path.join(FRAMES_DIR, name))

    print(f"Video:  {video_path}")
    container = av.open(video_path)
    stream = container.streams.video[0]
    stream.thread_type = "AUTO"

    src_w = stream.codec_context.width or 1920
    src_h = stream.codec_context.height or 1080
    out_h = TARGET_HEIGHT
    out_w = max(2, round(src_w * out_h / src_h))
    out_w -= out_w % 2

    frame_interval = 1.0 / TARGET_FPS
    next_time = 0.0
    saved = 0

    for frame in container.decode(stream):
        if frame.time is None:
            continue
        if frame.time + 1e-6 < next_time:
            continue
        surface = intro.to_surface(frame, (out_w, out_h))
        saved += 1
        pygame.image.save(surface, os.path.join(FRAMES_DIR, f"{saved:06d}.jpg"))
        next_time += frame_interval
        if saved % 24 == 0:
            print(f"  ...{saved} snimku")

    container.close()
    print(f"Ulozeno {saved} snimku ({out_w}x{out_h} @ {TARGET_FPS} FPS).")

    # --- zvuk ---
    has_audio = _export_audio(intro)

    meta = {
        "fps": TARGET_FPS,
        "width": out_w,
        "height": out_h,
        "frames": saved,
        "audio": "audio.wav" if has_audio else None,
    }
    with open(os.path.join(OUT_DIR, "meta.json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2)

    print(f"Hotovo -> {OUT_DIR}")
    print("Nezapomen tuto slozku commitnout do repa.")
    return 0


def _export_audio(intro) -> bool:
    init = pygame.mixer.get_init()
    if init is None:
        print("Zvuk: mixer se nespustil, zvuk preskocen.")
        return False
    rate, _size, channels = init

    audio_path = intro.find_audio() or intro.find_video()
    sound = intro.load_audio(audio_path)
    if sound is None:
        print("Zvuk: video/slozka zvuk nema (nebo ho neumime prevest).")
        return False

    raw = sound.get_raw()
    out = os.path.join(OUT_DIR, "audio.wav")
    with wave.open(out, "wb") as wf:
        wf.setnchannels(channels if channels in (1, 2) else 2)
        wf.setsampwidth(2)          # s16 = 2 bajty
        wf.setframerate(rate)
        wf.writeframes(raw)
    print(f"Zvuk: ulozen {out}")
    return True


if __name__ == "__main__":
    raise SystemExit(main())

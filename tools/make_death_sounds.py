"""Vyrobi zvuky ke smrti (src/death.py): prasknuti srdce, rozbiti a melodii.

Spusteni:  python tools/make_death_sounds.py

Zapise:
    assets/sounds/battle/soul_crack.wav       prasknuti (kratke, ostre)
    assets/sounds/battle/soul_shatter.wav     rozbiti na strepy (sklo + cinkani)
    assets/sounds/Game Over/death_melody.wav  kratka melodie po rozbiti

Vse se synteticky sklada v cistem Pythonu (bez numpy), takze skript jde
pustit kdekoliv, kde bezi hra. Vysledek je pokazde stejny - nahoda ma pevne
seminko - a soubory se proto commituji, hra je jen prehrava.

Melodie je vlastni, ne prevzata. Ma pripominat naladu smrti v Undertale:
pomala, smutna, a na konci se presto otoci k nadeji. Je v a moll a konci
pikardskou tercii - posledni akord je A dur, takze misto tecky zustane
"jeste neni konec". Nastroje: mekke chiptunove olovo s vibratem, hraci
skrinka (FM zvonek), tichy pad a bas, a k tomu dozvuk jako v jeskyni.
"""

import math
import os
import random
import wave
from array import array

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOUNDS = os.path.join(ROOT, "assets", "sounds")
CRACK_PATH = os.path.join(SOUNDS, "battle", "soul_crack.wav")
SHATTER_PATH = os.path.join(SOUNDS, "battle", "soul_shatter.wav")
MELODY_PATH = os.path.join(SOUNDS, "Game Over", "death_melody.wav")

SR = 44100
TAU = math.tau


def midi(note: float) -> float:
    """Frekvence noty podle MIDI cisla (69 = A4 = 440 Hz)."""
    return 440.0 * 2 ** ((note - 69) / 12)


def silence(seconds: float) -> array:
    return array("d", bytes(8 * int(seconds * SR)))


def normalize(samples: array, peak: float) -> None:
    top = max(abs(s) for s in samples) or 1.0
    k = peak / top
    for i in range(len(samples)):
        samples[i] *= k


def crush(samples: array, levels: int) -> None:
    """Zhrubne rozliseni amplitudy - 8bitove "zrno" jako ostatni efekty hry."""
    for i in range(len(samples)):
        samples[i] = round(samples[i] * levels) / levels


def write_wav(path: str, channels: list[array]) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    frames = array("h")
    for frame in zip(*channels):
        for s in frame:
            frames.append(int(max(-1.0, min(1.0, s)) * 32767))
    with wave.open(path, "wb") as handle:
        handle.setnchannels(len(channels))
        handle.setsampwidth(2)
        handle.setframerate(SR)
        handle.writeframes(frames.tobytes())
    seconds = len(channels[0]) / SR
    print(f"  {os.path.relpath(path, ROOT)}  ({seconds:.2f} s, {len(channels)} kanal)")


# --- efekty --------------------------------------------------------------
def soul_crack() -> array:
    """Prasknuti: cvak, klesajici ctvercovy prask, drceni a kratke telo.

    Puvodni heart_break.wav bylo spis dunknuti (200 -> 80 Hz). Tady je
    vepredu ostra hrana, aby prasknuti bylo slyset i pres tichou cernou.
    """
    rnd = random.Random(7)
    out = silence(0.24)
    phase = 0.0
    low = 0.0
    n = len(out)
    for i in range(n):
        t = i / SR
        click = rnd.uniform(-1.0, 1.0) * math.exp(-t / 0.003)
        freq = 190 + 950 * math.exp(-t / 0.022)
        phase += freq / SR
        snap = (1.0 if phase % 1.0 < 0.5 else -1.0) * math.exp(-t / 0.045)
        low += (rnd.uniform(-1.0, 1.0) - low) * 0.35
        grind = low * math.exp(-t / 0.03)
        body = math.sin(TAU * (150 - 120 * t) * t) * math.exp(-t / 0.07)
        out[i] = 0.7 * click + 0.45 * snap + 0.9 * grind + 0.45 * body
    crush(out, 24)
    normalize(out, 0.9)
    return out


def soul_shatter() -> array:
    """Rozbiti: tristeni skla, prask a dunknuti, pak cinkani padajicich strepu."""
    rnd = random.Random(11)
    out = silence(1.0)
    pings = []
    for k in range(11):
        share = k / 11
        start = 0.01 + share ** 1.5 * 0.55 + rnd.uniform(0.0, 0.03)
        freq = rnd.uniform(1700, 3900) * (1 - 0.3 * share)
        pings.append((start, freq, rnd.uniform(0.05, 0.11), rnd.uniform(0.2, 0.32) * (1 - 0.55 * share)))

    previous = 0.0
    phase = 0.0
    for i in range(len(out)):
        t = i / SR
        noise = rnd.uniform(-1.0, 1.0)
        glass = (noise - previous) * math.exp(-t / 0.07)      # rozdil vzorku = jen vysky
        previous = noise
        freq = 110 + 620 * math.exp(-t / 0.04)
        phase += freq / SR
        crack = (1.0 if phase % 1.0 < 0.5 else -1.0) * math.exp(-t / 0.08)
        thump = math.sin(TAU * 82 * t) * math.exp(-t / 0.11)
        s = 0.32 * glass + 0.3 * crack + 0.4 * thump
        for start, f, decay, amp in pings:
            if t >= start:
                tt = t - start
                saw = (f * tt) % 1.0
                s += (4 * abs(saw - 0.5) - 1) * math.exp(-tt / decay) * amp
        out[i] = s
    crush(out, 32)
    normalize(out, 0.9)
    return out


# --- melodie --------------------------------------------------------------
BPM = 84
BEAT = 60 / BPM
TAIL = 3.2                # dozvuk po posledni note
WET = 1.5                 # jak hlasity je dozvuk proti suchemu zvuku - jeskyne
# Kolik signalu vtece do kazdeho hrebene. Freeverb ma 0.015, jenze na osm
# hrebenu; se ctyrmi vracel dozvuk jen 7 % sucheho zvuku a nebyl slyset.
COMB_IN = 0.06

# (MIDI nota, delka v dobach). Takty jsou 4/4.
MELODY = [
    # 1: Am - vzdech shora dolu
    (76, 1.5), (74, 0.5), (72, 1.0), (71, 0.5), (72, 0.5),
    # 2: Fmaj7 - doleh na A a pomaly navrat
    (69, 2.5), (67, 0.5), (69, 0.5), (72, 0.5),
    # 3: Dm7 | G - vrchol na F a zase dolu
    (77, 1.5), (76, 0.5), (74, 1.0), (71, 1.0),
    # 4: Asus4 -> A dur - kvarta se rozvede do velke tercie, svetlo se vraci
    (74, 2.0), (73, 3.0),
]

# (zacatek v dobach, delka v dobach, bas, akord padu, tony hraci skrinky)
CHORDS = [
    (0, 4, 45, (57, 60, 64), (57, 64, 69, 72)),          # Am
    (4, 4, 41, (53, 57, 60, 64), (53, 60, 64, 69)),      # Fmaj7
    (8, 2, 38, (50, 53, 57, 60), (50, 57, 60, 65)),      # Dm7
    (10, 2, 43, (55, 59, 62), (55, 62, 67, 71)),         # G
    (12, 2, 45, (57, 62, 64), (57, 62, 64, 69)),         # Asus4
    (14, 3, 45, (57, 61, 64), (57, 61, 64, 69)),         # A dur
]
ARP_PATTERN = (0, 1, 2, 3, 2, 1, 2, 3)     # osminy nahoru a dolu
SPARKLE = ((16.0, 73), (16.5, 76), (17.0, 81))   # posledni stoupani k A5


class Mix:
    """Stereo stopa; noty se do ni pricitaji s panoramou."""

    def __init__(self, seconds: float):
        self.left = silence(seconds)
        self.right = silence(seconds)
        self.send = silence(seconds)     # kolik jde do dozvuku

    def add(self, start: float, voice: array, pan: float = 0.0, reverb: float = 0.5) -> None:
        # konstantni vykon: uprostred je kazdy kanal na 0.707
        angle = (pan + 1) * math.pi / 4
        gl, gr = math.cos(angle), math.sin(angle)
        offset = int(start * SR)
        left, right, send = self.left, self.right, self.send
        end = min(len(voice), len(left) - offset)
        for i in range(end):
            s = voice[i]
            j = offset + i
            left[j] += s * gl
            right[j] += s * gr
            send[j] += s * reverb


def lead(freq: float, seconds: float) -> array:
    """Mekke chiptunove olovo: liche harmonicke jako ctverec, ale ztlumene.

    Vibrato naskoci az po chvili, jako kdyz zpevak drzi tón.
    """
    release = 0.55
    out = silence(seconds + release)
    phase = 0.0
    n = len(out)
    held = 0.0
    for i in range(n):
        t = i / SR
        if t < 0.03:
            env = t / 0.03
        elif t < seconds:
            env = 0.72 + 0.28 * math.exp(-(t - 0.03) / 0.25)
        else:
            if held == 0.0:
                held = 0.72 + 0.28 * math.exp(-(seconds - 0.03) / 0.25)
            env = held * math.exp(-(t - seconds) / 0.16)
        depth = 0.006 * min(1.0, max(0.0, (t - 0.28) / 0.4))
        phase += TAU * freq * (1 + depth * math.sin(TAU * 5.2 * t)) / SR
        s = (math.sin(phase) + 0.08 * math.sin(2 * phase) + 0.28 * math.sin(3 * phase)
             + 0.12 * math.sin(5 * phase) + 0.05 * math.sin(7 * phase))
        out[i] = s * env
    return out


def bell(freq: float, ring: float = 1.5) -> array:
    """Hraci skrinka: FM zvonek, ktery rychle zjemni a dlouho dozniva."""
    out = silence(ring)
    w = TAU * freq / SR
    for i in range(len(out)):
        t = i / SR
        index = 1.6 * math.exp(-t / 0.1)
        env = math.exp(-t / 0.5) * min(1.0, t / 0.002)
        tine = 0.18 * math.sin(4.2 * w * i) * math.exp(-t / 0.04)
        out[i] = (math.sin(w * i + index * math.sin(2 * w * i)) + tine) * env
    return out


def pad(freq: float, seconds: float, detune: float) -> array:
    """Tichy podklad: skoro sinus s pomalym nastupem i dozvukem."""
    release = 1.2
    out = silence(seconds + release)
    w = TAU * freq * (1 + detune) / SR
    for i in range(len(out)):
        t = i / SR
        env = min(1.0, t / 0.7)
        if t > seconds:
            env *= math.exp(-(t - seconds) / 0.45)
        out[i] = (math.sin(w * i) + 0.11 * math.sin(3 * w * i)) * env
    return out


def bass(freq: float, seconds: float) -> array:
    release = 0.8
    out = silence(seconds + release)
    w = TAU * freq / SR
    for i in range(len(out)):
        t = i / SR
        env = min(1.0, t / 0.05) * (0.8 + 0.2 * math.exp(-t / 0.3))
        if t > seconds:
            env *= math.exp(-(t - seconds) / 0.3)
        out[i] = (math.sin(w * i) + 0.25 * math.sin(2 * w * i) + 0.08 * math.sin(3 * w * i)) * env
    return out


def scaled(voice: array, gain: float) -> array:
    for i in range(len(voice)):
        voice[i] *= gain
    return voice


def reverb(send: array, spread: int) -> array:
    """Dozvuk podle Freeverbu, osekany na 4 hrebeny a 2 allpassy.

    `spread` posune delky linek o par vzorku - levy a pravy kanal pak
    zni kazdy trochu jinak a prostor se rozevre do sirky.
    """
    combs = [d + spread for d in (1557, 1617, 1491, 1422)]
    passes = [d + spread for d in (556, 341)]
    feedback, damp = 0.88, 0.32
    n = len(send)
    wet = silence(n / SR)
    for delay in combs:
        buf = array("d", bytes(8 * delay))
        pos = 0
        store = 0.0
        for i in range(n):
            out = buf[pos]
            store = out * (1 - damp) + store * damp
            buf[pos] = send[i] * COMB_IN + store * feedback
            wet[i] += out
            pos += 1
            if pos == delay:
                pos = 0
    for delay in passes:
        buf = array("d", bytes(8 * delay))
        pos = 0
        for i in range(n):
            held = buf[pos]
            x = wet[i]
            wet[i] = held - x
            buf[pos] = x + held * 0.5
            pos += 1
            if pos == delay:
                pos = 0
    return wet


def death_melody() -> list[array]:
    end_beats = sum(beats for _note, beats in MELODY)
    mix = Mix(end_beats * BEAT + TAIL)

    beat = 0.0
    for note, beats in MELODY:
        mix.add(beat * BEAT, scaled(lead(midi(note), beats * BEAT * 0.97), 0.3), 0.0, 0.55)
        beat += beats

    for start, length, root, chord, tones in CHORDS:
        seconds = length * BEAT
        mix.add(start * BEAT, scaled(bass(midi(root), seconds), 0.2), 0.0, 0.15)
        for k, note in enumerate(chord):
            for side, detune in ((-0.6, -0.0024), (0.6, 0.0024)):
                mix.add(start * BEAT, scaled(pad(midi(note), seconds, detune), 0.03),
                        side * (0.4 + 0.15 * k), 0.9)
        steps = int(length * 2)
        if start == CHORDS[-1][0]:
            steps = 4                        # na posledni akord prijde stoupani
        for step in range(steps):
            note = tones[ARP_PATTERN[step % len(ARP_PATTERN)]]
            at = start + step * 0.5
            # prvni takt skrinka teprve nabira, at nepreslapne olovo
            gain = 0.12 * (0.65 + 0.35 * min(1.0, at / 4))
            mix.add(at * BEAT, scaled(bell(midi(note)), gain), 0.35 if step % 2 else -0.35, 0.8)

    for at, note in SPARKLE:
        mix.add(at * BEAT, scaled(bell(midi(note), 2.4), 0.11), 0.2, 1.0)

    print("  dozvuk...")
    left = mix.left
    right = mix.right
    wet_l = reverb(mix.send, 0)
    wet_r = reverb(mix.send, 41)
    n = len(left)
    fade_from = n - int(1.6 * SR)
    for i in range(n):
        tail = 1.0 if i < fade_from else (n - i) / (n - fade_from)   # cisty konec, zadne lupnuti
        left[i] = (left[i] + wet_l[i] * WET) * tail
        right[i] = (right[i] + wet_r[i] * WET) * tail

    top = max(max(abs(s) for s in left), max(abs(s) for s in right)) or 1.0
    for channel in (left, right):
        for i in range(n):
            channel[i] *= 0.82 / top
    return [left, right]


def main() -> None:
    print("Zvuky ke smrti:")
    write_wav(CRACK_PATH, [soul_crack()])
    write_wav(SHATTER_PATH, [soul_shatter()])
    print("  melodie...")
    write_wav(MELODY_PATH, death_melody())


if __name__ == "__main__":
    main()

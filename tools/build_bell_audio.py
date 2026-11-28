"""Synthesized original, non-musical bell SFX for the Bell Pass level."""
from pathlib import Path
import wave
import numpy as np

OUT=Path(__file__).resolve().parents[1]/'assets'/'sounds'/'world'
SR=22050


def bell(name, fundamental, duration=2.45, ghost=False):
    t=np.arange(int(SR*duration), dtype=np.float64)/SR
    signal=np.zeros_like(t)
    # Inharmonic bronze partials, heavier damping on high-frequency modes.
    partials=((0.50,1.00,2.9),(0.32,1.52,2.2),
              (0.22,2.02,1.7),(0.17,2.41,1.4),
              (0.12,2.92,1.05),(0.09,4.10,0.7))
    for amplitude, ratio, tail in partials:
        phase=2*np.pi*fundamental*ratio*t*(1+0.00015*t)
        signal += amplitude*np.sin(phase)*np.exp(-t*(1.6/tail))
    # A clang attacks sharply; reverb rings in increasingly quiet delayed taps.
    envelope=(1-np.exp(-t*145))*np.exp(-t*(0.40 if ghost else 0.60))
    signal*=envelope
    echo=signal.copy()
    for delay, atten in ((0.19,0.18),(0.37,0.13),(0.62,0.075)):
        offset=int(delay*SR)
        echo[offset:]+=signal[:-offset]*atten
    if ghost:
        echo*=np.exp(-t*.13)
    maximum=np.max(np.abs(echo))
    echo=np.clip(echo/(maximum or 1)*0.76,-1,1)
    pcm=(echo*32767).astype('<i2')
    path=OUT/(name+'.wav')
    with wave.open(str(path),'wb') as wav:
        wav.setnchannels(1); wav.setsampwidth(2); wav.setframerate(SR)
        wav.writeframes(pcm.tobytes())
    return path

if __name__=='__main__':
    for spec in (('bell_1',195),('bell_2',174),('bell_3',147),
                 ('bell_ominous',103)):
        path=bell(spec[0],spec[1],duration=3.4 if spec[0]=='bell_ominous' else 2.45,
                  ghost=spec[0]=='bell_ominous')
        print(path.name,path.stat().st_size,'bytes')

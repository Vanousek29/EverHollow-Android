"""Android-specificka vrstva pro EverHollow.

Obsahuje:
    platform.py       - detekce Androidu a zapisovatelna slozka pro save/config
    touch_controls.py - dotykove ovladani (virtualni D-pad + tlacitka)
    intro_player.py   - prehrani predrenderovaneho intra bez PyAV

Na PC je vsechno neutralni: dotyk se defaultne nezapina, storage_dir() vraci
koren repa, takze se chovani hry na pocitaci nemeni.
"""

[app]

# Jmeno aplikace (zobrazi se pod ikonou)
title = EverHollow

# Technicky nazev balicku (bez mezer, mala pismena)
package.name = everhollow
package.domain = org.everhollow

# Koren zdrojaku = koren repa. main.py musi byt tady.
source.dir = .

# Ktere pripony souboru se zabali do APK. Doplni se podle toho, co hra pouziva.
# mp4/webm zamerne NE: puvodni intro video (43 MB) je jen pro PC (PyAV). Na
# Androidu se prehrava predrender (assets/intro/prerender/ = jpg + wav + json),
# takze original do APK nepatri a jen by ho zbytecne nafoukl.
source.include_exts = py,png,jpg,jpeg,ttf,otf,ogg,wav,mp3,m4a,aac,flac,json,txt,opus

# Co z repa NEzabalovat (testy, cache, git, build artefakty)
source.exclude_dirs = tests,.git,.github,bin,.buildozer,__pycache__,.venv,.vscode

version = 0.1

# ZAVISLOSTI: zamerne BEZ "av" (PyAV) - na Android se nezkompiluje.
# Intro video resime predrenderem (tools/prerender_intro.py + android/intro_player.py).
requirements = python3,pygame

orientation = landscape
fullscreen = 1

# Ikona a uvodni obrazovka - doplnit az budou soubory:
# icon.filename = %(source.dir)s/android/icon.png
# presplash.filename = %(source.dir)s/android/presplash.png

[android]

# Architektury - 64bit je povinny pro Google Play, 32bit pro stare telefony.
android.archs = arm64-v8a,armeabi-v7a

android.allow_backup = True

# API urovne (vychozi hodnoty, ktere Buildozer/p4a zvladnou)
android.api = 34
android.minapi = 24

# Zadne specialni opravneni nepotrebujeme - save se uklada do app-private slozky.
# android.permissions =

# Pokud by pozdeji byl potreba nativni video prehravac pres pyjnius,
# pridej "pyjnius" do requirements vyse (p4a ho stejne bundluje).

[buildozer]
log_level = 2
warn_on_root = 1

EverHollow -> Android (APK pres GitHub, bez Android Studia)
===========================================================

Co je v tomhle ZIPu
-------------------
Scaffolding, ktery z EverHollow (pygame hra) udela Android APK buildovane
na GitHubu. Rozbal obsah do KORENE noveho repa (vedle main.py / src / assets).

  PROMPT.md                       <- HLAVNI VEC. Vloz Claudovi jako prvni zpravu
                                     v novem repu. Rekne mu presne, co udelat.
  buildozer.spec                  konfigurace Android buildu
  .github/workflows/android.yml   GitHub Actions: vybuildi APK do "Artifacts"
  android/                        dotyk, zapisovatelne cesty, intro prehravac
  tools/prerender_intro.py        na PC prevede intro video pro Android


Jak postupovat (ty, uzivatel)
-----------------------------
1. Zaloz novy repo na GitHubu a nahraj do nej hru EverHollow
   (main.py, src/, assets/, levels/ v korenu).  POZOR: main.py musi byt
   v korenu repa, ne ve slozce source/ - pokud je ve source/, presun ho do
   korene (nebo uprav source.dir v buildozer.spec).
2. Rozbal tento ZIP take do korene repa (slozky android/, .github/, tools/
   a soubory buildozer.spec, PROMPT.md).
3. Otevri v tom repu Claude Code a jako prvni zpravu mu vloz obsah PROMPT.md
   (nebo napis: "Postupuj podle PROMPT.md"). Claude vi, co ma delat.
4. Az to Claude zapoji a pushnes: GitHub -> zalozka Actions -> posledni beh ->
   dole "Artifacts" -> stahni everhollow-apk -> rozbal -> nainstaluj .apk
   do telefonu (povol instalaci z neznamych zdroju).

Pozn.: prvni uspesny build pres Actions obvykle chce 1-3 iterace lazeni.
To je normalni, ne chyba v tomhle balicku.

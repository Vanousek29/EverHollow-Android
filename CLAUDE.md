\# EverHollow



\## Stack

\- Python 3.10+, Pygame

\- Git pro verzování (repo: EverHollow-start, push i na učitelovo repo)



\## Koncept hry

Platform-puzzle hra kombinující mechaniky Raymana s pixel art stylem Undertale 

(vlastní barevná paleta, ne černobílá). Vlastní bossfighty.



\## Příběh

Hlavní postava je archanděl, kterého svrhli z nebe. Chce se probudovat zpátky

nahoru – proto ten heavenly styl (slunce, brána, útesy, liány).



\## Core mechaniky

\- Každý level obsahuje klíč, kterým se odemyká další level

\- Coiny se sbírají v levelech

\- Puzzle prvky: prasklé zdi (útok), tlačítko + mříž, odrazový můstek, houpací liána

\- Žádní běžní nepřátelé – nebezpečí jsou bodce, propasti a bossové

\- Každý 6. level = market level (za coiny nákup armor/zbraní)

\- Každý 7. level = boss fight (využívá nakoupené vybavení)



\## Stretch goaly

\- Vlastní postavy a textury (custom art)

\- \[TBD]



\## Tým

\- Štěpán – lead programmer, jediný kdo píše kód

\- \[jméno] – textury a art



\## Struktura projektu

EverHollow/

├── main.py

├── assets/

│   ├── textures/

│   ├── sounds/

├── src/

│   ├── player.py

│   ├── level.py

│   ├── market.py

│   ├── boss.py

├── levels/

├── CLAUDE.md

├── README.md

└── .gitignore



\## Konvence

\- Commituj po každé funkční feature, s popisnou zprávou

\- Anglicky v kódu (proměnné, funkce), komentáře klidně česky


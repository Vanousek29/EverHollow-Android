"""Nahodna setkani - nepratele, kteri na hrace vyskoci cestou levelem.

Jako v Undertale: hrac si jde po svem, chvili se nic nedeje a pak ho nekdo
zastavi a zacne souboj. Nepratele jsou kreslene postavy z assets/npc/ -
stejna davka jako pratelske postavy, jen tyhle nikde nestoji a potkas je,
jen kdyz chteji ony.

Od bosse se lisi trema vecmi:
  * jsou slabsi a da se pred nimi **utect** (boss stoji mezi tebou a dvermi,
    tenhle ne)
  * neotviraji dvere - po souboji hrac pokracuje tam, kde prestal
  * potkas je jen na zemi a jen v beznem levelu, nikdy na trhu ani v arene

Kdo se kdy objevi, urcuje `act_range`. Kolik setkani v levelu bude a po
kolika krocich prijdou, urcuji `plan_count`, `schedule_first` a
`schedule_next` nize. Nic neni jiste: level muze byt cely klidny.
"""

import random

# --- kolik setkani a kdy ----------------------------------------------------
# Pri vstupu do bezneho levelu (ne na trh, do areny ani na cviciste) se
# vylosuje, kolik setkani v nem bude: vetsinou jedno, casto zadne a jen
# vyjimecne dve. Nikde neni pevne misto - losuje se, po kolika ujitych
# pixelech po zemi nepritel vyskoci, a po souboji znovu pro ten dalsi.
#
# Driv mel kazdy level jiste aspon jedno setkani a kdo by doslel ke dverim
# bez souboje, tomu se spustil tesne pred nimi. To znamenalo Mirrena v
# kazdem levelu aktu 1, kde je v losovani sam - proto ta garance padla a
# klidne lokace jsou v poradku. Souboju je i tak dost: bossove, cviciste a
# rozestupy nize jsou delsi, nez byva level siroky, takze nekdy nevyskoci
# nikdo, i kdyz byl naplanovany.
#
# Zivoty se nehlidaji: kdo je na pokraji smrti, setkani stejne potka.
# Prave proto maji lektvary a hvezdy se ulozenim smysl.
QUIET_CHANCE = 0.4         # sance, ze v levelu nevyskoci vubec nikdo
SECOND_CHANCE = 0.12       # a sance na druhe setkani, kdyz uz prvni je
FIRST_MIN = 900            # prvni setkani nejdriv po takhle dlouhe chuzi (px)
FIRST_MAX = 2200           # a nejpozdeji po takhle dlouhe
NEXT_MIN = 1200            # druhe setkani po souboji: nejdriv po (px)
NEXT_MAX = 2600            # a nejpozdeji po (px)
COOLDOWN = 900             # snimku klidu po souboji (asi 15 s)
ENTRY_GRACE = 240          # snimku klidu po vstupu do levelu (asi 4 s)

# klic -> definice. Format je stejny jako u bosse v src/battle.py, aby mohly
# oba jit stejnym soubojem.
ENEMIES: dict[str, dict] = {
    "mirren": {
        "name": "Mirren",
        "folder": "corrupted_cat",
        "act_range": (1, 2),
        "hp": 26, "atk": 3, "exp": 14, "coins": 12, "mercy_after": 2,
        "pattern": "claws",
        "intro": ["Ze tmy se vyloupne kočka. Oči má přeškrtnuté.",
                  "\"Mirren,\" řekne. Pak zase nic. Čeká, až něco uděláš."],
        "acts": {
            "Prohlédnout": ["MIRREN. ÚTOK 3, OBRANA 1.",
                            "Kočka, která tu byla dřív než jeskyně. Nebo si to aspoň myslí."],
            "Pohladit": ["Natáhneš ruku. Mirren se nehne. Ruka projde skrz.",
                         "Obě strany předstírají, že se to nestalo."],
            "Zamňoukat": ["Zamňoukáš. Špatně. Mirren naklonila hlavu.",
                          "\"...Skoro. Zkus to míň zoufale.\""],
        },
        "taunts": ["\"Škrábu jenom to, co se hýbe. Ty se hýbeš pořád.\"",
                   "\"Někdo mi zavřel oči a zapomněl je otevřít.\"",
                   "\"Byla jsem něčí. Neptej se čí. Já se taky neptám.\""],
        "spare_line": "Mirren se posadí a přestane si tě všímat. To je od kočky milost.",
        "kill_line": "Mirren se rozpadne do tmy. Tma je pak o kousek hustší.",
    },
    "grimsby": {
        "name": "Grimsby",
        "folder": "shark",
        "act_range": (2, 3),
        "hp": 42, "atk": 5, "exp": 26, "coins": 22, "mercy_after": 3,
        "pattern": "teeth",
        "intro": ["Z vody se vytáhne žralok v plášti. Je o hlavu vyšší než ty.",
                  "\"Grimsby. Než se zeptáš: ano, mám všech dvě stě.\""],
        "acts": {
            "Prohlédnout": ["GRIMSBY. ÚTOK 5, OBRANA 3.",
                            "Mluví o zubech, protože o ničem jiném mluvit neumí."],
            "Pochválit zuby": ["\"Máš hezké zuby.\" Grimsby ztuhne. Nikdo mu to neřekl.",
                               "\"...Děkuju. Sestra říká, že jsou to jen zuby.\""],
            "Zadržet dech": ["Zadržíš dech jako on. Vydržíš čtyři vteřiny.",
                             "Grimsby počká. Pak řekne: \"Slabé. Ale počkal jsem.\""],
        },
        "taunts": ["\"Dvě stě zubů. Spočítej si je, až budeš mít čas.\"",
                   "\"Sestra říká, že to dělám špatně. Sestra tu není.\"",
                   "\"Tohle bývalo moře. Vzali ho a nechali mi dno.\""],
        "spare_line": "Grimsby ustoupí do vody. \"Řekni Nerisse, že jsem byl slušný.\"",
        "kill_line": "Grimsby klesne ke dnu. Voda se nad ním zavře a je zase tichá.",
    },
    "umbriel": {
        "name": "Umbriel",
        "folder": "void_watcher",
        "act_range": (3, 3),
        "hp": 58, "atk": 7, "exp": 45, "coins": 40, "mercy_after": 3,
        "pattern": "gaze",
        "intro": ["Něco se na tebe dívalo už dlouho. Teď to přestalo předstírat.",
                  "\"Umbriel.\" Neřekne to nahlas. Prostě to najednou víš."],
        "acts": {
            "Prohlédnout": ["UMBRIEL. ÚTOK 7, OBRANA 0.",
                            "Nehlídá bránu. Hlídá, jestli se na ni někdo dívá."],
            "Nedívat se": ["Zavřeš oči. Umbriel počká. Nespěchá to nikam.",
                           "Když je otevřeš, stojí o kus blíž. Nebo je to jinak."],
            "Zamávat": ["Zamáváš. Umbriel zamává zpátky. Je to horší, než kdyby ne.",
                        "Něco v tom gestu je naučené. Někdo ho to naučil."],
        },
        "taunts": ["\"Dívám se nahoru za tebe. Ty už se bojíš.\"",
                   "\"Brána je otevřená. Vždycky byla. To je ta past.\"",
                   "\"Neznám tvoje jméno. Znám, kolikrát jsi ho řekl nahlas.\""],
        "spare_line": "Umbriel se odvrátí. Poprvé se nedívá. Je to skoro úleva.",
        "kill_line": "Umbriel zhasne. Zůstane po něm místo, kam se nedá dívat.",
    },
}


def for_act(act: int) -> list[str]:
    """Klice nepratel, kteri se v danem aktu mohou objevit."""
    return [
        key for key, data in ENEMIES.items()
        if data["act_range"][0] <= act <= data["act_range"][1]
    ]


def schedule_first(rng: random.Random | None = None) -> float:
    """Po kolika pixelech chuze vyskoci prvni nepritel v tomhle levelu.

    Losuje se pri vstupu do levelu, takze kazdy pruchod je jinde. Kdyz je
    cislo vyssi nez to, co hrac v levelu nachodi, nevyskoci nikdo.
    """
    source = rng or random
    return source.uniform(FIRST_MIN, FIRST_MAX)


def pick(act: int, rng: random.Random | None = None) -> str | None:
    """Kdo v tomhle aktu vyskoci. None, kdyz pro akt nikdo neni."""
    pool = for_act(act)
    if not pool:
        return None
    return (rng or random).choice(pool)


def plan_count(rng: random.Random | None = None) -> int:
    """Kolik setkani bude v levelu: 0 (casto), 1 (nejcasteji) nebo 2 (zridka)."""
    source = rng or random
    if source.random() < QUIET_CHANCE:
        return 0
    return 2 if source.random() < SECOND_CHANCE else 1


def schedule_next(rng: random.Random | None = None) -> float:
    """Po kolika pixelech chuze (od posledniho souboje) prijde dalsi setkani."""
    return (rng or random).uniform(NEXT_MIN, NEXT_MAX)

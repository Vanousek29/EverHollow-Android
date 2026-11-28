"""Hand-built fourth Magical Forest chapter: Prusmyk zapomenutych zvonu.

Standalone from build_levels.py so rebuilding acts 1-3 cannot overwrite it.
Map markers 4/5/6 are the three bells (groups 0/1/2).
"""
from pathlib import Path
from tools.build_levels import Map

OUT = Path(__file__).resolve().parents[1] / 'levels' / 'level_105.txt'


def build() -> Map:
    m = Map(192, 28, 'Průsmyk zapomenutých zvonů')
    # Three distinct silhouettes: an old causeway, a wind-cut canyon, and
    # a terrace of ruined bells facing the castle gate.
    m.ground(21, 0, 34)
    m.pit(21, 34, 12, depth=4)
    m.bridge(21, 34, 12, group=0)
    m.ground(21, 46, 39)
    m.pit(21, 85, 19, depth=4)
    # A solid stone spur half-way across the gorge. Wind + glide to it,
    # then hop to the far bank; never a floating unsupported rectangle.
    m.shelf(19, 96, 5, support=98)
    # The basalt column continues through the spike bed down to solid rock.
    for col in (98, 99):
        m.put(col, 24, '#')
    m.ground(21, 104, 25)
    m.ground(25, 129, 7)
    m.spikes(24, 129, 7)
    m.ground(17, 136, 23)
    m.pit(18, 159, 7, depth=7)
    m.crumble(17, 159, 7)
    m.ground(21, 166, 26)
    # Castle gate blocks the whole rock face, except one three-tile passage.
    m.wall(177, 10, width=3)
    m.tunnel(18, 177, 3, height=3)
    m.gate(178, 18, height=3, group=2)

    # Master route. Bell #1 builds the bridge, #2 moves the chain lift,
    # #3 opens the barred route to the castle.
    for col, mark in ((3,'P'),(6,'S'),(18,'4'),(59,'S'),(113,'5'),
                      (120,'S'),(148,'6'),(168,'S'),(187,'D')):
        m.stand(col, mark)
    m.updraft(81, 10, 11)
    m.lift(131, 21, width=3, rise=4, group=1)

    # Breaks in the skyline and opt-in exploration; only three cages.
    m.oneway(18, 22, 7)
    m.cage(25, 17)
    m.oneway(17, 95, 7)
    m.cage(98, 16)
    m.oneway(14, 144, 5)
    m.cage(146, 13)
    m.stand(53, 'T')
    m.stand(121, 'Z')
    m.tablet(11, 20)
    m.tablet(171, 20)

    # Ruins are landmarks, not an incessant row of identical props.
    for col in (7, 57, 108, 140, 174):
        m.stand(col, 'U')
    for col in (13, 67, 117, 185):
        m.stand(col, 'L')

    m.coin_arc(28, 47, 21, 21, peak=4)
    m.coin_line(19, 61, 73, step=3)
    m.coin_column(81, 12, 18)
    m.coin_arc(81, 105, 15, 21, peak=3)
    m.coin_line(19, 108, 120, step=3)
    m.coin_line(14, 138, 155, step=2)
    m.coin_arc(159, 168, 17, 21, peak=2)
    m.coin_line(19, 183, 188, step=2)
    return m


def main() -> None:
    m = build()
    text = m.render()
    OUT.write_text(text, encoding='utf-8')
    print('Created', OUT, len(text.splitlines())-1, 'rows x', m.width, 'columns')
    for i, line in enumerate(text.splitlines()[1:]):
        if len(line) != m.width:
            raise AssertionError((i, len(line)))
    assert text.count('4') == 1 and text.count('5') == 1 and text.count('6') == 1
    assert sum(row.count('D') for row in text.splitlines()[1:]) == 1
    assert sum(row.count('P') for row in text.splitlines()[1:]) == 1


if __name__ == '__main__':
    main()

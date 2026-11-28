"""Pygame-free regression checks for the inserted Bell Pass chapter.

For an actual visual/physics playtest, run Vyzkouset-Prusmyk-zvonu.bat on a
Windows machine with pygame. This deliberately does not claim such a test.
"""
from pathlib import Path
from types import SimpleNamespace
from PIL import Image
import ast
import json
import sys

ROOT=Path(__file__).resolve().parents[1]
MAP=ROOT/'levels/level_105.txt'
BIOMES=ROOT/'assets/biomes'


def check(name, condition):
    if not condition:
        raise AssertionError(name)
    print('PASS',name)


def bell_class(name):
    # Isolate class-only logic. Does not need Pygame SDL or render methods.
    src=ROOT/'src/bell_pass.py'
    tree=ast.parse(src.read_text(encoding='utf-8'))
    cls=next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name==name)
    class Rect:
        def __init__(self,x,y,w,h):
            self.x,self.y,self.w,self.h=x,y,w,h
        @property
        def centerx(self):return self.x+self.w//2
        @property
        def bottom(self):return self.y+self.h
    fake=SimpleNamespace(Rect=Rect, Surface=object)
    ns={'pygame':fake, 'TILE_SIZE':32, '__name__':'offline'}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[cls],type_ignores=[])),str(src),'exec'),ns)
    return ns[name],Rect


def main():
    lines=MAP.read_text(encoding='utf-8').splitlines()
    rows=lines[1:]
    check('map dimensions',len(rows)==28 and all(len(row)==192 for row in rows))
    pos={c: [(x,y) for y,row in enumerate(rows) for x,k in enumerate(row) if k==c] for c in 'PDS456-ifiow^'}
    check('unique spawn and door',len(pos['P'])==len(pos['D'])==1)
    check('three bells',all(len(pos[c])==1 for c in '456'))
    check('bell 1 stands before bridge',pos['4'][0][0]<min(x for x,y in pos['-']))
    check('bell 2 stands before lift',pos['5'][0][0]<min(x for x,y in pos['f']))
    check('bell 3 stands before gate',pos['6'][0][0]<min(x for x,y in pos['i']))
    check('door is beyond gate',pos['D'][0][0]>max(x for x,y in pos['i']))
    check('gorge, a supported island and a rising wind column',
          len(pos['w'])>=9 and rows[19][98]=='#' and rows[24][98]=='#'
          and rows[21][90]=='.' and rows[24][90]=='^')
    check('main platforms and hazards', len(pos['o'])>=6 and len(pos['-'])==12
          and len(pos['i'])==3 and len(pos['f'])==3)
    check('deliberate pacing',sum('S' in line for line in rows)>=1
          and sum(line.count('S') for line in rows)==4
          and sum(line.count('t') for line in rows)==3
          and sum(line.count('N') for line in rows)==0)
    check('lore markers',sum(row.count('d') for row in rows)==2)
    root_biomes={}
    for f in BIOMES.glob('*/biome.json'):
        data=json.loads(f.read_text(encoding='utf-8'))
        for level in data['levels']:
            check(f'biome not duplicated for level {level}',level not in root_biomes)
            root_biomes[level]=f.parent.name
    check('new dedicated biome',root_biomes[105]=='bell_pass')
    check('previous violet biome unchanged', all(root_biomes[i]=='violet' for i in (102,103,104)))
    for f in (BIOMES/'bell_pass').rglob('*.png'):
        with Image.open(f) as im:
            im.verify()
    check('all new sprite images readable', all((BIOMES/'bell_pass'/a).exists()
          for a in ('bell_frame.png','bell_body.png','castle.png','ruined_arch.png','spire.png')))

    Bell, Rect=bell_class('Bell')
    bell=Bell(18*32,20*32,0)
    person=SimpleNamespace(rect=Rect(18*32,20*32,24,32))
    check('bell distance interaction',bell.near(person))
    check('bell one-shot activation',bell.ring() and not bell.ring() and bell.rung)
    for _ in range(86):bell.update()
    check('bell animation drains',bell.pulse==0)
    Vision,_=bell_class('GateVision')
    v=Vision()
    check('cinematic is not instant',all(not v.advance() for _ in range(v.DURATION-1)))
    check('cinematic eventually finishes',v.advance())

    src=ROOT/'src/violet.py'
    tree=ast.parse(src.read_text(encoding='utf-8'))
    fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='next_level')
    ns={'LEVEL':102,'CAUSEWAY':103,'BELL_PASS':105,'GATEHOUSE':104}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[fn],type_ignores=[])),str(src),'exec'),ns)
    check('level progression inserted', [ns['next_level'](i) for i in (21,102,103,104)]==[102,103,104,105])
    print('All offline tests passed. Pygame runtime/visual testing not performed.')


if __name__=='__main__':
    main()

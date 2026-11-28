"""Original, native-resolution pixel art for Průsmyk zapomenutých zvonů.

No borrowed sprite or filter; all shapes drawn with hard-edged palette pixels.
"""
from pathlib import Path
from PIL import Image, ImageDraw

OUT=Path(__file__).resolve().parents[1]/'assets'/'biomes'/'bell_pass'
OUT.mkdir(parents=True,exist_ok=True)
DEEP=(37, 26, 49, 255)
ST0=(55,40,64,255)
STONE=(70,52,82,255)
EDGE=(109,77,114,255)
LIGHT=(143,105,146,255)
GLOW=(221,173,195,255)


def save(im,name):
    im.save(OUT/name)

def arch():
    im=Image.new('RGBA',(186,178))
    d=ImageDraw.Draw(im)
    # Broken bearing stones, a one-sided arch and ivy descending from it.
    d.polygon([(12,176),(12,62),(23,48),(43,47),(53,65),(55,104),(62,114),(70,113),(77,92),(78,61),(92,42),(106,40),(121,57),(127,80),(137,86),(155,81),(166,75),(175,81),(172,95),(148,105),(132,104),(115,92),(105,71),(93,67),(90,116),(73,147),(67,176)],fill=ST0)
    d.polygon([(18,176),(19,63),(30,56),(42,59),(48,79),(46,127),(53,132),(52,176)],fill=STONE)
    d.line([(21,63),(29,55),(43,60),(48,79)], fill=EDGE,width=3)
    d.line([(81,96),(84,62),(99,48),(110,47),(121,62),(129,85)],fill=EDGE,width=3)
    for x,y in ((25,95),(35,125),(82,112),(98,54),(121,85),(148,94),(34,152),(58,140)):
        d.line([(x,y),(x+7,y-5),(x+9,y+4)],fill=DEEP,width=2)
    for x,y in ((44,80),(131,91),(89,83),(75,128)):
        d.line([(x,y),(x+5,y+11),(x-2,y+24)],fill=(66,87,85,255),width=2)
        d.polygon([(x+5,y+11),(x+11,y+9),(x+9,y+15)],fill=(95,114,98,255))
    # uneven foundation silhouette, flush to ground
    d.polygon([(0,177),(11,169),(24,169),(34,173),(50,171),(61,174),(87,172),(105,173),(126,169),(138,171),(164,173),(185,177)], fill=DEEP)
    save(im,'ruined_arch.png')


def spire():
    im=Image.new('RGBA',(116,204))
    d=ImageDraw.Draw(im)
    d.polygon([(19,204),(22,87),(32,69),(36,45),(49,25),(55,8),(60,28),(69,51),(82,80),(87,204)],fill=ST0)
    d.polygon([(28,204),(30,88),(37,76),(48,66),(69,70),(77,85),(77,204)],fill=STONE)
    d.polygon([(35,79),(55,13),(75,79)],fill=(37,28,51,255))
    d.line([(38,79),(55,17),(73,79)],fill=EDGE,width=2)
    d.rectangle((51,97,62,125),fill=(25,20,38,255))
    d.rectangle((53,100,60,116),fill=(171,129,154,255))
    d.line([(52,94),(52,124)],fill=EDGE,width=2)
    for xx,yy in ((37,151),(62,169),(68,183)):
        d.line([(xx,yy),(xx+9,yy+3),(xx+2,yy+14)],fill=DEEP,width=2)
    d.polygon([(4,203),(18,197),(35,198),(57,195),(78,200),(96,196),(113,203)],fill=DEEP)
    save(im,'spire.png')


def castle():
    im=Image.new('RGBA',(705,276))
    d=ImageDraw.Draw(im)
    # Basalt mountain with its mass running all the way to ground.
    d.polygon([(0,275),(0,254),(44,247),(90,234),(126,236),(170,209),(233,216),(291,198),(354,196),(414,211),(479,206),(540,225),(609,222),(663,246),(704,260),(704,275)],fill=(37,27,48,255))
    d.polygon([(0,274),(60,262),(129,256),(218,239),(303,244),(353,231),(453,239),(512,249),(589,255),(704,266),(704,275)],fill=(48,34,61,255))
    # Main castle walls and curtain battlements
    d.polygon([(146,230),(146,139),(174,130),(207,140),(207,117),(243,115),(243,145),(280,129),(320,134),(320,92),(349,92),(349,139),(401,124),(433,138),(433,109),(461,109),(461,142),(507,131),(507,228)],fill=ST0)
    d.rectangle((163,143,490,233),fill=STONE)
    for x in range(162,491,16):
        d.rectangle((x,133,x+9,149),fill=STONE)
    # towers, silhouettes and pointed roofs
    for x,top,width,height in ((174,75,50,168),(250,48,60,182),(334,19,65,225),(431,56,58,175),(501,103,40,131)):
        d.rectangle((x,top+27,x+width,236),fill=(69,51,80,255))
        d.polygon([(x-5,top+28),(x+width//2,top-12),(x+width+5,top+28)],fill=DEEP)
        d.line([(x-5,top+28),(x+width//2,top-12),(x+width+5,top+28)],fill=EDGE,width=2)
        d.line([(x+7,top+32),(x+7,225)],fill=(85,62,91,255),width=2)
        for win_x in (x+width//2-9,x+width//2+5):
            d.rectangle((win_x,top+69,win_x+4,top+84),fill=(151,108,142,255))
            d.rectangle((win_x,top+69,win_x+2,top+83),fill=GLOW)
        d.line([(x+width//2,top-12),(x+width//2,top-29)],fill=EDGE,width=2)
        d.polygon([(x+width//2,top-29),(x+width//2+18,top-25),(x+width//2,top-20)],fill=(105,77,117,255))
    # A dark sealed portcullis and cracks in the stone
    d.rectangle((326,181,367,234),fill=(19,16,33,255))
    for x in range(330,368,9):
        d.line((x,186,x,232),fill=(88,62,94,255),width=2)
    for x,y in ((190,196),(252,155),(395,164),(462,191)):
        d.line((x,y,x+11,y+8),fill=(45,33,59,255),width=2)
    d.polygon([(0,275),(88,254),(129,259),(183,249),(260,257),(352,243),(412,251),(502,245),(604,260),(705,254),(705,275)],fill=(51,36,63,255))
    # Cold ground fog, low enough to avoid a disconnected cut-out.
    for j in range(6):
        yy=250+j*4
        d.line((20+j*18,yy,690-j*13,yy),fill=(91,68,105,65-j*7),width=1)
    save(im,'castle.png')


def bell():
    im=Image.new('RGBA',(92,126))
    d=ImageDraw.Draw(im)
    # A freestanding tower over the actual floor; roots at the base.
    d.polygon([(19,124),(16,40),(25,19),(40,10),(62,10),(77,25),(78,125)],fill=DEEP)
    d.polygon([(24,122),(24,39),(33,27),(44,21),(61,23),(71,36),(70,123)],fill=STONE)
    d.rectangle((33,37,63,101),fill=(22,17,39,0))
    d.polygon([(34,45),(48,25),(62,45),(62,106),(34,106)],fill=(21,18,37,255))
    d.line([(34,44),(48,24),(63,44)], fill=LIGHT,width=3)
    d.line([(48,31),(48,58)], fill=(147,123,136,255),width=3)
    d.rectangle((11,109,80,120),fill=ST0)
    d.line((14,110,79,110),fill=EDGE,width=3)
    d.polygon([(0,125),(18,119),(39,124),(63,120),(87,124),(92,125)],fill=DEEP)
    for x,y in ((25,51),(65,73),(31,110),(76,115)):
        d.line((x,y,x+4,y+5), fill=(42,31,57,255),width=2)
    save(im,'bell_frame.png')
    im=Image.new('RGBA',(36,35))
    d=ImageDraw.Draw(im)
    d.rectangle((15,2,21,7),fill=(107,95,111,255))
    d.polygon([(10,6),(25,6),(30,17),(31,25),(5,25),(6,17)],fill=(166,130,112,255))
    d.polygon([(13,8),(22,8),(25,21),(10,21)],fill=(196,158,130,255))
    d.line((5,25,31,25),fill=(226,187,142,255),width=4)
    d.rectangle((15,28,21,33),fill=(111,87,90,255))
    d.line((11,9,8,21),fill=(232,201,154,255),width=2)
    save(im,'bell_body.png')

if __name__=='__main__':
    arch();spire();castle();bell()
    print([x.name for x in OUT.iterdir()])

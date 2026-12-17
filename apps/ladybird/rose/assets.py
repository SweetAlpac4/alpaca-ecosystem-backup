"""Compile the local Pinfetch pixel art once, outside the browser."""
from pathlib import Path
import math
import struct
import sys
import zlib

root = Path(__file__).resolve().parent
sys.path[:0] = [str(Path.home()/'.config/pinfetch'), str(Path.home()/'.local/share/kitty-pinfetch')]
from pinfetch import calico
import city


def png(name, rows):
    def block(kind, body):
        return struct.pack('>I',len(body)) + kind + body + struct.pack('>I',zlib.crc32(kind+body))
    header = struct.pack('>IIBBBBB', len(rows[0]),len(rows),8,6,0,0,0)
    pixels = b''.join(b'\0'+b''.join(row) for row in rows)
    data = block(b'IHDR',header) + block(b'IDAT',zlib.compress(pixels,9)) + block(b'IEND',b'')
    (root/(name+'.png')).write_bytes(b'\x89PNG\r\n\x1a\n'+data)


def rgba(rgb, alpha=255):
    return rgb.to_bytes(3,'big') + bytes([alpha])


def waves(x, y):
    # Ghostty's seigaiha.glsl repeats over a 140 by 70 tile.
    row = y // 35
    dx = abs((x - row*70 + 70) % 140 - 70)
    dy = y % 35
    distance = math.hypot(dx,dy)
    near = math.hypot(70-dx,dy+35)
    radius = math.hypot(70,35)
    if near < radius:
        distance = near
    inset = radius-distance
    stroke = abs((inset+4)%8-4)
    return max(0,min(1,1.35-stroke)) * max(0,min(1,(35-inset)/3))


def contour(x,y):
    a,b = x*math.pi/128,y*math.pi/128
    field = math.sin(a+0.6*math.cos(b*2))+0.8*math.sin(b+math.cos(a*2))+0.2*math.cos(a*3+b*2)
    return max(0,1-abs((field*5+0.5)%1-0.5)*11)


for name, size, pattern in [('seigaiha',(140,70),waves),('kontur',(256,256),contour)]:
    w,h = size
    for theme,ink,alpha in [('moon',0xc4a7e7,17),('mist',0x4c318b,23)]:
        png(name+'-'+theme,[[rgba(ink,round(alpha*pattern(x,y))) for x in range(w)] for y in range(h)])

for name,minute in [('moon',21*60+25),('mist',7*60)]:
    bay=city.Bay(380,86,minute,seed=24,timestamp=1798000000,mode='malam' if name=='moon' else 'pagi')
    pixels=bay.frame(19)
    png('bay-'+name, [[rgba(color, round(255*min(1,y/24)**1.5)) for color in row]
                      for y,row in enumerate(pixels)])
for name,pose in [('rest',1),('walk',4)]:
    png(name,[[bytes.fromhex(calico.COLORS[c]) for c in row] for row in calico._pose(pose)])

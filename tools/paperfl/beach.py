"""Local paper props. The umbrella, towel, surf and tree artwork is illustrative.
The reference line and first 357 tree points come from streets.py.
"""
import json
import math
from pathlib import Path
from random import Random
from math import cos, sin, tau, pi

root = Path('Saved/PaperFL')
rng = Random(3729)
tiles = {}
step = 22400


def sheet(x,y,kind):
    i,j = math.floor(x/step), math.floor(y/step)
    return tiles.setdefault((kind,i,j),dict(kind=kind,x=i*step+step//2,y=j*step+step//2,
                                            verts=[], tris=[], colors=[]))


def poly(t, points, tint):
    k = len(t['verts'])
    for x,y,z in points:
        t['verts'].append([round(x-t['x'],1),round(y-t['y'],1),round(z,1)])
    for j in range(1,len(points)-1):
        t['tris'].append([k,k+j+1,k+j])
        t['colors'].append(tint)


def palm(x,y):
    t = sheet(x,y,'palms')
    angle = rng.random()*tau
    lean = rng.uniform(30,135)
    h = rng.uniform(445,1100)
    crown = rng.uniform(208,335)
    def ring(f,r,j):
        a = j*tau/6+angle
        return (x+lean*cos(angle)*(2*f-f*f)+cos(a)*r, y+lean*sin(angle)*(2*f-f*f)+sin(a)*r, h*f)
    for i in range(7):
        for j in range(6):
            f = i/7
            rad = 20-7*f
            poly(t,[ring(f,rad,j),ring(f,rad,j+1),ring(f+1/7,rad-3,j+1),ring(f+1/7,rad-3,j)],
                 ['905A3F','B7794A','84523A','A56844'][i%4])
    u,v = x+lean*cos(angle),y+lean*sin(angle)
    greens = rng.choice([('155B49','188259','46A649','95C840'),('165347','218461','4DA55B','95C85B'),
                         ('256441','378539','79AF35','B9D94B')])
    for i in range(13):
        a = angle + (i%8)*tau/8 + (0.29 if i>7 else 0) + rng.uniform(-0.23,0.23)
        if i>7:
            a = angle+(i-8)*tau/5+.38
        length = crown*rng.uniform(.8,1.24)*(1 if i<8 else .65)
        tip = rng.uniform(-210,-55) if i<8 else rng.uniform(35,116)
        width = rng.uniform(33,53)
        bow = rng.uniform(69,120)
        def leaf(f,w):
            d = length*f
            return (u+cos(a)*d-w*width*sin(a), v+sin(a)*d+w*width*cos(a),
                    h+tip*f+bow*4*f*(1-f)-abs(w)*19)
        c = 0 if i<8 else 2
        for sign in [-1,1]:
            for p,q in [(0,.34),(.34,.62),(.62,.82),(.82,1)]:
                l = (p+q)/2
                side = sign*sin(pi*l)**.58
                color = greens[c+(1 if sign>0 else 0)]
                poly(t,[leaf(p,0),leaf(q,0),leaf(q+.045 if q<1 else q,side*.88),leaf(p+.035,side)],color)
    for k in range(3):
        a = angle+k*tau/3
        x1,y1=u+cos(a)*20,v+sin(a)*20
        for dx,dy in [(1,0),(0,1)]:
            poly(t, [(x1+dx*17*cos(j*tau/7),y1+dy*17*cos(j*tau/7),h-17+sin(j*tau/7)*22) for j in range(7)],
                 ['B46C38','CA8833','DCAC44'][k])


def umbrella(x,y):
    t = sheet(x,y,'shade')
    shade = rng.choice(['FF634D','1498B2','F65E8B','FBAB28','5DA7DB','05B79A'])
    r = rng.uniform(103,141)
    h = rng.uniform(165,194)
    a = rng.random()*tau
    for i in range(4):
        p,q=i*pi/2+a,i*pi/2+a+pi/2
        poly(t,[(x+cos(k)*3,y+sin(k)*3,z) for k,z in [(p,3),(q,3),(q,h+38),(p,h+38)]],'CAA782')
    for j in range(10):
        p,q=j*tau/10+a,(j+1)*tau/10+a
        col = shade if j%2 else 'FFF8E3'
        e1,e2 = (x+cos(p)*r,y+sin(p)*r,h),(x+cos(q)*r,y+sin(q)*r,h)
        poly(t,[(x,y,h+43),e1,e2],col)
        poly(t,[e1,e2,(x+cos((p+q)/2)*r*.95,y+sin((p+q)/2)*r*.95,h-15)],col)
    for dy in [-58,58]:
        def point(i,j):
            return x+i*cos(a)-(dy+j)*sin(a),y+i*sin(a)+(dy+j)*cos(a),5
        for i,j,col in [(-86,-64,'FFF8E3'),(-64,64,shade),(64,86,'FFF8E3')]:
            poly(t,[point(i,-39),point(i,39),point(j,39),point(j,-39)],col)


def surf(path):
    # Northward coastal path. All offsets into the Atlantic are eastward.
    if path[0][1]<path[-1][1]:
        path = path[::-1]
    for (x,y),(xx,yy) in zip(path,path[1:]):
        count = max(1,math.ceil(math.hypot(xx-x,yy-y)/690))
        for i in range(count):
            f,g = i/count,(i+1)/count
            p,q=x+(xx-x)*f,y+(yy-y)*f
            a,b=x+(xx-x)*g,y+(yy-y)*g
            t = sheet(p,q,'foam')
            for l,r,z,col in [(0,179,-92,'E8FFF3'),(179,963,-98,'74E0CF'),(963,3720,-106,'42D5CD'),(3720,8510,-113,'23C4C8')]:
                poly(t,[(p+l,q,z),(a+l,b,z),(a+r,b,z),(p+r,q,z)],col)
            for _ in range(6):
                d = rng.uniform(110,14700)
                size = rng.uniform(45,315)
                color=rng.choice(['C3FAF1','82EBE0','F8FFFE','56DBD7'])
                poly(t,[(p+d,q-size,-85),(p+d+24,q-.15*size,-85),
                        (p+d+17,q+size,-85),(p+d-8,q+.14*size,-85)],color)
            if rng.random()<.39:
                umbrella(p-rng.uniform(1050,2910),q)


if __name__=='__main__':
    for pt in json.loads((root/'streets/trees.json').read_text()):
        palm(*pt)
    line = root/'streets/shore.json'
    if line.exists():
        surf(json.loads(line.read_text()))
    assert tiles and all(t['tris'] and len(t['tris'])==len(t['colors']) for t in tiles.values())
    print(len(tiles),sum(len(t['tris']) for t in tiles.values()),'triangles, shore ready',line.exists())
    (root/'detail.json').write_text(json.dumps(list(tiles.values()),separators=(',',':')))

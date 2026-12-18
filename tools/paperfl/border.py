"""Northern map limit. Run after coast.py with the routes.py dependencies.

The line is the Census shared administrative boundary. The backdrop, paper tree
shapes, collision height and highway closure signs are gameplay scenery.
"""
import json
import math
import random

import numpy as np
import shapely as shp

from coast import ROOT, ORIGIN, projection
from routes import lines

CELL = 3200000
PALETTE = ['417553', '325F4B', '5F8D51', '527F5B', '4A8153']
BUSH = ['80AB60', '6EA153', '568C4F', '74A74A', '92B363']
LETTERS = dict(R='75765', O='75557', A='25755', D='65556', C='74447',
               L='44447', S='74717', E='74647')


def picture(mesh, base, right, color, path):
    # A convex vertical paper cutout with coordinates in horizontal and vertical cm.
    start = len(mesh['verts'])
    x0, y0 = base[0]-mesh['x'], base[1]-mesh['y']
    for x, z in path:
        mesh['verts'].append([round(x0+right[0]*x), round(y0+right[1]*x), round(z)])
    for i in range(1, len(path)-1):
        mesh['tris'].append((start, start+i, start+i+1))
        mesh['colors'].append(color)


def road_closures(get, border):
    db, xy = projection()
    center = xy(*ORIGIN)
    roads, primary = lines(db)
    db.close()
    utm = shp.LineString(np.asarray(border.coords)/[100,-100]+center)
    seen = []
    for i in np.flatnonzero(shp.dwithin(roads, utm, 27)):
        for road in shp.get_parts(roads[i]):
            if road.length < 80:
                continue
            for endpoint, side in ((0,1), (road.length,-1)):
                end = road.interpolate(endpoint)
                if end.distance(utm) > 27:
                    continue
                # Place on the mapped approach far enough back to allow for
                # border simplification in river bends, even on divided roads.
                p = road.interpolate(endpoint+side*50)
                if p.distance(utm) < 10 or any(p.distance(t) < 9 for t in seen):
                    continue
                seen.append(p)
                base = (np.array(p.coords[0])-center)*[100,-100]
                direction = (np.array(end.coords[0])-p.coords[0])*[100,-100]
                direction /= np.linalg.norm(direction)
                right = np.array([-direction[1], direction[0]])
                mesh = get('treeline', base)
                width = 595 if primary[i] else 495
                def rect(x, z, w, h, shade, back=0):
                    picture(mesh, base+direction*back, right, shade,
                            [(x,z),(x+w,z),(x+w,z+h),(x,z+h)])
                for x in (-width+45, -154, 140, width-59):
                    rect(x, 0, 14, 144, '5C514C', 4)
                for z in [44, 102]:
                    rect(-width, z, width*2, 30, 'FFF4DA')
                    for x in range(-width+4, width-54, 70):
                        picture(mesh, base-direction*2, right, 'E96732',
                                [(x,z),(x+30,z),(x+51,z+30),(x+21,z+30)])
                rect(-185, 132, 370, 70, '293747', -4)
                rect(-181, 136, 362, 62, 'FFF9EE', -6)
                for k, letter in enumerate('ROAD CLOSED'):
                    for row, value in enumerate(LETTERS.get(letter, '')):
                        for col in range(3):
                            if int(value) & (4 >> col):
                                rect((k*4+col)*8-172, 179-row*8, 8, 8, '293747', -8)
    return len(seen)


def wet_ends(border):
    # Check the two tidal ends against the actual rendered ground. Do not plant
    # a forest out into the ocean at the endpoints of the legal border.
    areas = [shp.Point(border.coords[0]).buffer(2100000),
             shp.Point(border.coords[-1]).buffer(3600000)]
    triangles = []
    for tile in json.loads((ROOT/'coast.json').read_bytes()):
        x, y = tile['x'], tile['y']
        if any(a.intersects(shp.box(x-2000000, y-2000000, x+2000000, y+2000000))
               for a in areas):
            triangles.extend(shp.polygons(np.asarray(tile['verts'])[tile['tris']]+[x,y]))
    return shp.STRtree(triangles)


def build():
    border = shp.LineString(json.loads((ROOT/'border.json').read_text())[0])
    assert 90000000 < border.length < 95000000
    water = wet_ends(border)
    batches = {}
    rng = random.Random(13082)

    def get(kind, p):
        x, y = (math.floor(q/CELL)*CELL+CELL//2 for q in p)
        key = kind, x, y
        if key not in batches:
            batches[key] = dict(x=x,y=y,kind=kind,verts=[],tris=[],colors=[])
        return batches[key]

    km = 0
    ntrees = 0
    for a,b in zip(border.coords,list(border.coords)[1:]):
        a = np.asarray(a)
        d = np.subtract(b,a)
        length = np.linalg.norm(d)
        d /= length
        outside = np.array([-d[1], d[0]])
        # Opposite windings on distinct faces avoid same-position triangle
        # removal by mesh construction. Overlap the ends at river bends.
        pieces = math.ceil(length/1200000)
        for j in range(pieces):
            half = length/(2*pieces)
            m = a+d*((2*j+1)*half)
            mesh = get('border',m)
            for sign in [1,-1]:
                h = half+100
                picture(mesh,m+outside*(sign*15),d*sign,'385934',
                        [(-h,-50000),(h,-50000),(h,100000),(-h,100000)])
                picture(mesh,m+d*(h*sign),outside*sign,'385934',
                        [(-15,-50000),(15,-50000),(15,100000),(-15,100000)])
        count = math.ceil(length/2700)
        for i in range(count):
            dist = (i+.5)*length/count
            m = a+d*dist
            if km+dist < 2000000 or km+dist > border.length-3500000:
                if not water.query(shp.Point(m+outside*260),predicate='intersects').size:
                    continue
            mesh = get('treeline',m)
            w = length/count*rng.uniform(.71,.94)
            h = rng.uniform(1030,2280)
            # Stagger the layers and offsets so neighboring cards cannot z-fight.
            back = m+outside*(340+170*(i%3)+rng.uniform(0,42))
            picture(mesh,back,d,rng.choice(PALETTE),
                    [(-w,-45),(w,-45),(w,.53*h),(.43*w,.94*h),
                     (-.33*w,h),(-w,.62*h)])
            front = m+d*length/count*.29+outside*(45+70*(i%3)+rng.uniform(0,20))
            f = rng.uniform(225,650)
            picture(mesh,front,d,rng.choice(BUSH),
                    [(-w,-45),(w,-45),(.84*w,.64*f),(-.27*w,f),(-w,.42*f)])
            if i%4==1:
                picture(mesh,m+outside*975,d,'32574D',
                        [(-730,0),(730,0),(rng.uniform(-180,180),h+860)])
            ntrees += 1
        km += length
    signs = road_closures(get,border)
    output = list(batches.values())
    total = 0
    for mesh in output:
        vs = np.asarray(mesh['verts'],dtype=np.int64)
        p,q,r = vs[mesh['tris']].transpose(1,0,2)
        assert np.all(np.any(np.cross(q-p,r-p),axis=1))
        assert len(mesh['tris']) == len(mesh['colors'])
        total += len(mesh['tris'])
    print('Trees',ntrees,'signs',signs,'triangles',total,'meshes',len(output))
    assert 0 < signs < 100 and total < 300000
    (ROOT/'edge.json').write_text(json.dumps(output,separators=(',',':')))


if __name__ == '__main__':
    build()

"""Ocean Drive paper street fixtures. Run after streets.py, from project root.
© OpenStreetMap contributors, ODbL https://www.openstreetmap.org/copyright
OSM point features guide placement. Prop shapes, curb offsets, facing, colors
and the street-name blades at node 99135642 are art direction, not surveyed.
"""
import json
import math
from collections import Counter
from xml.etree import ElementTree as ET

import duckdb
import numpy as np
import shapely as shp
from streets import ROOT, Tile, District, WALK, projected, tags

INK, CREAM, SEA, LAGOON, CORAL = '254455','FFF3D6','197875','3BBFAD','F26051'
FONT = dict(A='25755', B='65656', C='74447', D='65556', E='74647',H='55755',
            N='57775', O='75557', P='75744', R='75765', S='74717',T='72222',
            U='55557')
FONT.update({'1':'26227','0':'75557'})


class Prop:
    def __init__(self,tile,p,front):
        self.tile, self.p = tile,p
        self.f = front/np.linalg.norm(front)
        self.r = np.array([self.f[1],-self.f[0]])

    def pt(self,x,y,z):
        return (*(self.p+(self.r*x+self.f*y)*.01),z*.01)

    def panel(self,color,y,points):
        self.tile.face(color, *(self.pt(x,y,z) for x,z in points))

    def rect(self,x,y,z,w,h,color):
        self.panel(color,y,[(x,z),(x+w,z),(x+w,z+h),(x,z+h)])

    def box(self,x,y,z,w,d,h,color,edge=INK):
        x0,x1 = x-w/2,x+w/2
        y0,y1 = y-d/2,y+d/2
        for yp in [y0,y1]:
            self.rect(x0,yp,z,w,h,color)
        for xp in [x0,x1]:
            self.tile.face(edge,self.pt(xp,y0,z),self.pt(xp,y1,z),
                           self.pt(xp,y1,z+h),self.pt(xp,y0,z+h))
        self.tile.face(color,self.pt(x0,y0,z+h),self.pt(x0,y1,z+h),
                       self.pt(x1,y1,z+h),self.pt(x1,y0,z+h))

    def text(self,word,y,z,size):
        left = -(len(word)*4-1)*size/2
        for k,c in enumerate(word):
            for row,v in enumerate(FONT.get(c,'')):
                for i in range(3):
                    if int(v) & (4>>i):
                        self.rect(left+(4*k+i)*size,y,z+(4-row)*size,size,size,'FFFDF3')

    def blade(self,name,z):
        self.box(0,0,z,190,14,44,CREAM)
        for sign in [1,-1]:
            face = Prop(self.tile,self.p,self.f*sign)
            face.rect(-92,9,z+3,184,38,'007961')
            face.text(name,11,z+7,5.6)

    def furnish(self,kind):
        box = self.box
        if kind == 'bench':
            for x in (-73,73):
                box(x,0,0,8,46,44,SEA)
                box(x,-23,28,7,7,65,INK)
            for i,color in enumerate(['F19C57','FDB366','F19C57']):
                box(0,-16+16*i,44,177,14,6,color)
                box(0,-18,56+i*13,177,6,11,color)
        elif kind == 'waste_basket':
            box(0,0,0,48,47,78,SEA)
            box(0,0,78,54,52,12,INK)
            box(0,0,90,52,49,5,LAGOON)
            self.rect(-16,25,52,32,16,INK)
            for x in range(-17,18,8):
                self.rect(x,25,12,4,30,LAGOON)
        elif kind in ('bicycle_parking','bicycle_rental'):
            for x in [-54,0,54]:
                for y in [-28,28]:
                    box(x,y,0,6,6,85,SEA)
                box(x,0,85,6,62,7,LAGOON)
            if kind == 'bicycle_rental':
                box(0,0,92,32,10,33,'18A3BF')
        elif kind == 'fire_hydrant':
            box(0,0,0,32,32,22,INK)
            box(0,0,22,24,24,63,CORAL)
            box(0,0,58,44,16,16,CORAL)
            box(0,13,52,15,7,16,'FFBE47')
            box(0,0,85,29,29,9,'FFBE47')
            box(0,0,94,16,16,7,CORAL)
        elif kind == 'stop':
            box(0,-5,0,7,7,236,INK)
            for size,color,y in [(42,CREAM,0),(37,'D52C39',2)]:
                self.panel(color,y,[(size*math.sin((i+.5)*math.pi/4),
                                     239+size*math.cos((i+.5)*math.pi/4)) for i in range(8)])
            self.text('STOP',4,229,4)
        elif kind == 'bus_stop':
            box(0,0,0,8,8,253,INK)
            box(0,0,193,49,14,67,CREAM)
            self.rect(-22,9,216,44,40,'036E99')
            self.text('BUS',11,228,3.5)
            self.rect(-22,10,197,44,15,CORAL)
        else:
            raise ValueError(kind)


def build():
    district = District()
    nodes = ET.parse(ROOT/'osm.xml').findall('node')
    db = duckdb.connect()
    db.execute('LOAD spatial')
    pts = projected(db, [(float(n.get('lon')),float(n.get('lat'))) for n in nodes])
    db.close()
    # Test against the exact rendered pavement, including bicycle lanes and zebras.
    blocked = [b[-1] for b in district.blocks]
    ref = district.cm(0,0)
    for mesh in json.loads((ROOT/'scene.json').read_bytes()):
        if mesh['kind'] != 'roads':
            continue
        mask = np.isin(mesh['colors'],['535569','3AAB97','FFFBDF'])
        p = np.asarray(mesh['verts'])[:,:2]+np.array([mesh['x'],mesh['y']])-ref
        blocked.extend(shp.polygons(.01*p[np.asarray(mesh['tris'])[mask]]))
    obstacles = shp.STRtree(blocked)
    roads = shp.STRtree([line for tag,line in district.roads
                         if tag['highway'] not in WALK | {'cycleway','service'} and line.length>2])
    tiles,counts,placed = {},Counter(),[]
    def free(p,r):
        point = shp.Point(p)
        return (district.bounds.contains(point) and
                not len(obstacles.query(point,predicate='dwithin',distance=r)) and
                all(np.linalg.norm(p-q)>r+s for q,s in placed))

    def prop(p,r,f):
        assert free(p,r)
        placed.append((p,r))
        i,j = np.rint(p/250).astype(int)
        x,y = int(i*250),int(j*250)
        if (x,y) not in tiles:
            tiles[x,y] = Tile('furniture',x,y,district.cm(x,y))
        return Prop(tiles[x,y],p,f)

    # The northwest sidewalk node adjoins the north crosswalk. Offset onto
    # the sidewalk so neither the post nor its base consumes road space.
    corner = next(p for p in map(np.asarray,[(-4.9,-9.1),(-5.4,-9.6),(-6,-10)])
                  if free(p,.18))
    ocean = next(line for tag,line in district.roads if tag.get('name')=='Ocean Drive'
                 and line.distance(shp.Point(0,0))<.01)
    d = np.subtract(ocean.coords[-1],ocean.coords[0])
    sign = prop(corner,.18,np.array([d[1],-d[0]]))
    sign.box(0,0,0,10,10,345,INK)
    sign.blade('OCEAN DR',238)
    Prop(sign.tile,corner,d).blade('10TH ST',291)
    counts['intersection'] += 1

    sizes = dict(bus_stop=.32,stop=.1,bicycle_parking=.74,bicycle_rental=.74,
                 bench=.96,waste_basket=.40,fire_hydrant=.26)
    for node, point in zip(nodes,pts):
        t = tags(node)
        kind = next((t[k] for k in ('highway','amenity','emergency')
                     if t.get(k) in sizes),None)
        if kind is None:
            continue
        p = np.array(district.local(shp.Point(point)).coords[0])
        if not district.bounds.contains(shp.Point(p)):
            continue
        road = roads.geometries[roads.nearest(shp.Point(p))]
        s = road.project(shp.Point(p))
        heading = np.subtract(road.interpolate(min(s+1,road.length)).coords[0],
                              road.interpolate(max(s-1,0)).coords[0])
        if np.linalg.norm(heading)<.01:
            continue
        heading /= np.linalg.norm(heading)
        front = np.subtract(road.interpolate(s).coords[0],p)
        radius = sizes[kind]
        if kind == 'stop':
            # A highway=stop point describes where vehicles stop. Move its
            # pole right of the travel direction to the first unoccupied curb.
            if t.get('direction')=='backward':
                heading *= -1
            side = np.array([-heading[1],heading[0]])
            front = -heading
            p = next((p+side*m for m in np.arange(2.75,9,.25) if free(p+side*m,.25)),None)
        if p is None or not free(p,radius) or np.linalg.norm(front)<.01:
            counts['skipped'] += 1
            continue
        prop(p,radius,front).furnish(kind)
        counts[kind] += 1
    out = [tile.out for tile in tiles.values()]
    assert len(placed)>50
    for mesh in out:
        assert len(mesh['colors']) == len(mesh['tris'])
        a,b,c = np.asarray(mesh['verts'],dtype=np.int64)[mesh['tris']].transpose(1,0,2)
        assert np.all(np.any(np.cross(b-a,c-a),axis=1))
    print('NW sign',district.cm(*corner),counts,len(out),'tiles',sum(len(m['tris']) for m in out),'tris')
    (ROOT.parent/'furniture.json').write_text(json.dumps(out,separators=(',',':')))


if __name__ == '__main__':
    build()

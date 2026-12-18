"""Seven 1.5 km city neighborhoods, in the same cm grid as streets.py.

Run from the project root after coast.py. Sources accessed 2026-12-17.
© OpenStreetMap contributors, Overture Maps Foundation. Open Database License.
https://www.openstreetmap.org/copyright and https://docs.overturemaps.org/attribution/
Street centerlines and building footprints come from Overture 2026-12-16.0.
Width by road class, absent heights by floor count or type, stylized facades.
"""
import json
import math
import random
from collections import Counter
from pathlib import Path

import duckdb
import numpy as np
import shapely as shp
from shapely.affinity import affine_transform

from streets import ORIGIN, TILE, Tile, projected, polygon_parts

ROOT = Path('Saved/PaperFL')
CACHE = ROOT / 'city_data'
S3 = 's3://overturemaps-us-west-2/release/2026-12-16.0'
# Query centers only. Geometry is positioned directly by source coordinates.
CENTERS = {
    'Tampa': (-82.4577, 27.9489),
    'Miami': (-80.1924, 25.7744),
    'Key West': (-81.802, 24.556),
    'Orlando': (-81.378, 28.541),
    'Jacksonville': (-81.6557, 30.3285),
    'Tallahassee': (-84.2807, 30.4403),
    'Pensacola': (-87.2169, 30.4122),
}
RADIUS = TILE*2.5


def sources(db):
    CACHE.mkdir(exist_ok=True, parents=True)
    db.execute("LOAD httpfs; SET threads=6; SET s3_region='us-west-2'")
    where = ' OR '.join(
        f'(bbox.xmax>{lon-.010} AND bbox.xmin<{lon+.010} AND bbox.ymax>{lat-.009} AND bbox.ymin<{lat+.009})'
        for lon, lat in CENTERS.values())
    for key, theme, fields, restriction in [
        ('building', 'buildings', 'height, num_floors, subtype, class', 'true'),
        ('segment', 'transportation', 'class, subclass', "subtype='road'"),
        ('water', 'base', 'subtype', 'true'),
    ]:
        dest = CACHE / f'fl_{key}.parquet'
        if not dest.exists() or not dest.stat().st_size:
            src = f'{S3}/theme={theme}/type={key}/*.parquet'
            db.execute(f"""COPY (SELECT id, {fields},
                           ST_AsWKB(ST_Transform(geometry, 'EPSG:4326', 'EPSG:32617', always_xy:=true)) AS shape
                           FROM read_parquet('{src}')
                           WHERE bbox.xmin < -80.18 AND bbox.xmax > -87.23
                             AND bbox.ymin < 30.46 AND bbox.ymax > 24.54
                             AND ({where}) AND {restriction})
                           TO '{dest}'""")
        print(key, db.execute(f"SELECT count(*) FROM '{dest}'").fetchone(), flush=True)


def load_features(db, key):
    rows = db.execute(f"SELECT * FROM '{CACHE / ('fl_' + key + '.parquet')}' ORDER BY id").fetchall()
    return shp.STRtree(shp.from_wkb([row[-1] for row in rows])), [row[:-1] for row in rows]


def land_at(coast, center):
    """Clip the actual collision triangles to the neighborhood, preserving inland holes."""
    pieces = []
    for tile in coast:
        offset = np.array([tile['x'],tile['y']]) - center
        if tile['kind'] != 'land' or max(abs(offset)) > 2100000:
            continue
        tri = (np.array(tile['verts'])[np.array(tile['tris'])] + offset)/100
        keep = np.all((tri.min(axis=1) < RADIUS+300) & (tri.max(axis=1) > -RADIUS-300), axis=1)
        pieces.extend(shp.polygons(tri[keep]))
    assert pieces
    return shp.union_all(pieces)


class Neighborhood:
    def __init__(self, name, origin, ref, coastline, datasets):
        self.name = name
        self.stats = Counter()
        self.center = np.rint([(ref[0]-origin[0])*100, (origin[1]-ref[1])*100]).astype(int)
        assert min(math.dist(self.center, e) for e in [(0,0), (23796315,24378121)]) > 400000
        self.affine = [1,0,0,-1, -ref[0],ref[1]]
        self.bounds = shp.box(-RADIUS,-RADIUS,RADIUS,RADIUS)
        self.tiles = {}
        self.decks = []
        query = shp.box(ref[0]-RADIUS-150, ref[1]-RADIUS-150,ref[0]+RADIUS+150,ref[1]+RADIUS+150)
        self.features = {}
        for key, (index, fields) in datasets.items():
            self.features[key] = []
            for i in sorted(index.query(query)):
                source = index.geometries[i]
                if key == 'water':
                    source = shp.clip_by_rect(source, *query.bounds)
                geom = affine_transform(source, self.affine)
                if not geom.is_valid:
                    geom = shp.make_valid(geom)
                if not geom.is_empty:
                    self.features[key].append((*fields[i], geom))
        water = [poly for _, _, geom in self.features['water'] for poly in polygon_parts(geom)]
        self.land = land_at(coastline, self.center).difference(shp.union_all(water))
        self.safe = self.land.intersection(self.bounds).buffer(-.05)
        self.stats['land_m2'] = round(self.safe.area)
        assert self.safe.area > 500000, self.name

    def tile(self, i, j):
        if (i,j) not in self.tiles:
            delta = np.array([i,j])*TILE*100
            self.tiles[i,j] = Tile('town', i*TILE, j*TILE, (self.center + delta).tolist())
        return self.tiles[i,j]

    def surface(self, region, color, z):
        if region.is_empty:
            return
        # Clip to the same dry region as the buildings. Street marks are
        # deliberately omitted over water, including on elevated bridges.
        region = region.intersection(self.safe)
        for i in range(-2,3):
            for j in range(-2,3):
                box = shp.box((i-.5)*TILE, (j-.5)*TILE, (i+.5)*TILE, (j+.5)*TILE)
                for piece in polygon_parts(region.intersection(box)):
                    if piece.area > .04:
                        self.tile(i,j).top(piece, color, z)

    def transport(self):
        roads, walks, cycle, cross, stripe = [], [], [], [], []
        entrances = []
        occupied = shp.STRtree([b[-1] for b in self.features['building']])
        sizes = {'motorway': 10, 'trunk': 10, 'primary': 9, 'secondary': 8,
                 'tertiary': 7.6, 'residential': 6.4, 'living_street': 5, 'service': 4}
        for _, kind, subtype, route in self.features['segment']:
            if not route.intersects(self.safe):
                continue
            path = route.simplify(.12)
            if subtype == 'sidewalk' or kind in ('living_street','residential','tertiary','pedestrian'):
                point = path.interpolate(.5, normalized=True)
                if self.safe.contains(point) and not len(occupied.query(point,predicate='dwithin',distance=3)):
                    rank = math.hypot(point.x,point.y) + (0 if subtype=='sidewalk' else 100)
                    entrances.append((rank,point.x,point.y))
            if subtype == 'crosswalk':
                self.stats['crosswalks'] += 1
                cross.append(path.buffer(.9, cap_style='flat'))
            elif kind == 'cycleway':
                self.stats['cycleways'] += 1
                cycle.append(path.buffer(1.15, quad_segs=2))
            elif kind in ('pedestrian', 'footway', 'path', 'steps', 'bridleway'):
                self.stats['sidewalks' if subtype == 'sidewalk' else 'paths'] += 1
                walks.append(path.buffer(1.8 if kind == 'pedestrian' else 1.04, quad_segs=2))
            else:
                self.stats['roads'] += 1
                width = sizes.get(kind, 6)
                if subtype == 'link':
                    width = 4
                roads.append(path.buffer(width/2, quad_segs=2))
                if kind in ('primary','secondary','tertiary','residential','living_street') and subtype!='link':
                    walks.append(path.buffer(width/2+1.8, quad_segs=2))
                if width >= 7.5 and kind not in ('motorway','trunk'):
                    stripe.append(path.buffer(.10, cap_style='flat'))
        def merge(items):
            return shp.union_all(items, grid_size=.02).simplify(.07)
        asphalt = merge(roads)
        self.surface(merge(self.decks), 'DFCEB6', .02)
        self.surface(asphalt, '595A68', .08)
        self.surface(merge(stripe), 'F8CA56', .10)
        self.surface(merge(walks).difference(asphalt), 'FBE6CE', .12)
        self.surface(merge(cycle), '5FB19A', .14)
        self.surface(merge(cross), 'FFF6E2', .17)
        _, x, y = min(entrances)
        self.start = (self.center + np.rint([100*x,100*y]).astype(int)).tolist()

    def buildings(self):
        for uid, height, floors, subtype, kind, outline in self.features['building']:
            for part in polygon_parts(outline):
                center = part.centroid
                if part.area < 6 or not self.safe.contains(center):
                    continue
                if not self.land.contains(part):
                    self.stats['water_conflicts_skipped'] += 1
                    continue
                # Keep the original footprint intact when a roof overlaps a cell edge.
                p = shp.orient_polygons(part.simplify(.10), exterior_cw=True)
                if not self.land.contains(p):
                    p = shp.orient_polygons(part, exterior_cw=True)
                self.stats['buildings'] += 1
                if height is not None and height > .5:
                    h = height
                    self.stats['known_heights'] += 1
                elif floors and floors > 0:
                    h = floors*3.35
                    self.stats['floor_heights'] += 1
                else:
                    self.stats['type_heights'] += 1
                    h = 3.5 if p.area < 85 or kind in ('shed','roof','garage') else (
                        10.5 if (kind or subtype) in ('apartments','hotel','office') else 6.7)
                rng = random.Random(uid)
                tile = self.tile(round(center.x/TILE), round(center.y/TILE))
                base = rng.choice(['F9E3C1','FFE3D8','FFBE9A','F8EAD5','D3E0D1','FABFAF'])
                roof = rng.choice(['EDCDA4','F8E9D3','C1ADB0'])
                trim = rng.choice(['259089','BC5455','EC904D','57799E'])
                if self.name == 'Key West':
                    base = rng.choice(['F4FFDF','FFD585','B0EBD3','F6C5DE','A1D6DC'])
                    roof = rng.choice(['E45450','F9EBDB','9FC7C4'])
                if h >= 30:
                    base = rng.choice(['CEE4EA','A7D8DF','C1D0EB','FFF6D9'])
                tile.top(p, roof, h)
                tile.edging(p, base, -.05, h)
                if p.area > 55:
                    self.decks.append(p.buffer(2, join_style='mitre'))
                if h < 2.8 or p.area < 24 or kind == 'roof':
                    continue
                levels = min(32, max(1, floors or round(h/3.5)))
                points = list(p.exterior.coords)
                for a,b in zip(points, points[1:]):
                    width = math.dist(a,b)
                    if width < 3.1:
                        continue
                    wall(tile, a,b,width,h,levels,trim)

    def output(self):
        self.buildings()
        self.transport()
        result = []
        for tile in self.tiles.values():
            obj = tile.out
            if not obj['tris']:
                continue
            vertices = np.array(obj['verts'])
            points = vertices[obj['tris']]
            normals = np.cross(points[:,1]-points[:,0],points[:,2]-points[:,0])
            assert not np.any(np.all(normals == 0,axis=1))
            assert not np.any(np.all(normals[:,:2] == 0,axis=1) & (normals[:,2] >= 0))
            assert len(obj['colors']) == len(obj['tris'])
            self.stats['triangles'] += len(obj['tris'])
            result.append(obj)
        self.stats['tiles'] = len(result)
        assert self.stats['buildings'] and self.stats['roads']
        print(self.name, self.center.tolist(), self.stats, flush=True)
        return result


def wall(tile, a, b, width, height, levels, accent):
    dx,dy = (b[0]-a[0])/width, (b[1]-a[1])/width
    def face(color, x1, x2, z1, z2, offset=.08):
        p = (a[0]+x1*dx-offset*dy,a[1]+x1*dy+offset*dx)
        q = (a[0]+x2*dx-offset*dy,a[1]+x2*dy+offset*dx)
        tile.face(color,(*p,z1),(*q,z1),(*q,z2),(*p,z2))
    face(accent,0,width,height-.40,height-.08)
    step = height/levels
    for i in range(levels):
        z = step*i
        if i > 0:
            face('48708A',width*.09,width*.91,z+.21*step,z+.74*step)
        else:
            face('22495E',width*.43,width*.57,.10,.72*step)
            for u,v in ((.09,.36),(.64,.91)):
                face('3A7C93',width*u,width*v,.23*step,.72*step)
            if width>8:
                face(accent,.12,width-.12,.77*step,.85*step,.25)


def build():
    db = duckdb.connect()
    db.execute('LOAD spatial')
    sources(db)
    origin, *refs = projected(db, [ORIGIN, *CENTERS.values()])
    datasets = {key: load_features(db,key) for key in ('building','segment','water')}
    db.close()
    coast = json.loads((ROOT/'coast.json').read_text())
    scene, stats = [], {}
    for name,ref in zip(CENTERS,refs):
        district = Neighborhood(name,origin,ref,coast,datasets)
        scene.extend(district.output())
        stats[name] = dict(center_cm=district.center.tolist(), walk_cm=district.start, **district.stats)
    count = sum(len(t['tris']) for t in scene)
    print(len(scene), 'tiles', count, 'triangles', flush=True)
    assert 100 <= len(scene) <= 200 and count < 1200000
    (ROOT/'cities.json').write_text(json.dumps(scene, separators=(',',':'),allow_nan=False))
    (ROOT/'city_stats.json').write_text(json.dumps(stats, indent=2))


if __name__ == '__main__':
    build()

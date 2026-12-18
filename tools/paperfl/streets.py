"""Build the Ocean Drive district from OpenStreetMap and Overture Maps.

Run from project root with Python 3.12, DuckDB (spatial + httpfs) and
Shapely >= 2.1. Run coast.py first for the FWC shoreline. Centimetre
positions are EPSG:32617 relative to the project's GeoReferencing origin.

© OpenStreetMap contributors (ODbL), https://www.openstreetmap.org/copyright
Overture Maps, buildings 2026-12-16.0, https://docs.overturemaps.org/attribution/
Visual reference: Miami-Dade 2025 ortho, City of Miami Beach Lummus Park guide.
"""
import json
import math
import random
import xml.etree.ElementTree as etree
from collections import Counter, defaultdict
from pathlib import Path
from urllib.request import Request, urlopen

import duckdb
import shapely as shp
from shapely.affinity import affine_transform
from shapely.ops import substring

ROOT = Path('Saved/PaperFL/streets')
BBOX = -80.136, 25.771, -80.126, 25.789
OSM = 'https://api.openstreetmap.org/api/0.6/map?bbox=' + ','.join(map(str, BBOX))
BUILDINGS = 's3://overturemaps-us-west-2/release/2026-12-16.0/theme=buildings/type=building/*.parquet'
ORIGIN = (-82.533248, 27.975469)
REFERENCE = (-80.1306469, 25.7803806)  # OSM node 99135642 at 10th St and Ocean Dr
TILE = 300
WALK = {'footway', 'pedestrian', 'path', 'steps'}


def polygon_parts(geom):
    if not geom.is_empty:
        if isinstance(geom, shp.Polygon):
            yield geom
        elif hasattr(geom, 'geoms'):
            for sub in geom.geoms:
                yield from polygon_parts(sub)


class Tile:
    """A local mesh with shared vertices, clockwise top faces and per-face ink."""
    def __init__(self, kind, x, y, center):
        self.x, self.y = x, y
        self.index = {}
        self.out = dict(kind=kind, x=center[0], y=center[1], verts=[], tris=[], colors=[])

    def face(self, color, *points):
        indices = []
        for x, y, z in points:
            pt = (round((x-self.x)*100), round((y-self.y)*100), round(z*100))
            if pt not in self.index:
                self.index[pt] = len(self.index)
                self.out['verts'].append(pt)
            indices.append(self.index[pt])
        for i in range(1, len(points)-1):
            a, b, c = indices[0], indices[i], indices[i+1]
            if a == b or b == c or a == c:
                continue
            x, y, z = self.out['verts'][a]
            u, v, w = self.out['verts'][b]
            r, s, t = self.out['verts'][c]
            if z == w == t:
                # Quantization to centimetres can collapse narrow sidewalk slivers.
                area = (u-x)*(s-y) - (v-y)*(r-x)
                if area == 0:
                    continue
                if area > 0:
                    b, c = c, b
            self.out['tris'].append([a, b, c])
            self.out['colors'].append(color)

    def top(self, polygon, color, z):
        for tri in shp.constrained_delaunay_triangles(polygon).geoms:
            a, b, c, _ = tri.exterior.coords
            if tri.exterior.is_ccw:
                b, c = c, b
            self.face(color, (*a, z), (*b, z), (*c, z))

    def edging(self, polygon, color, z0, z1):
        for ring in [polygon.exterior, *polygon.interiors]:
            for a, b in zip(ring.coords, ring.coords[1:]):
                self.face(color, (*a, z0), (*b, z0), (*b, z1), (*a, z1))


def projected(db, pairs):
    return db.execute("""
        SELECT ST_X(p), ST_Y(p) FROM (
        SELECT ST_Transform(ST_Point(unnest(?), unnest(?)),
        'EPSG:4326', 'EPSG:32617', always_xy:=true) p)
    """, list(zip(*pairs))).fetchall()


def tags(item):
    return {tag.get('k'): tag.get('v') for tag in item.findall('tag')}


class District:
    def __init__(self):
        ROOT.mkdir(exist_ok=True, parents=True)
        db = duckdb.connect()
        db.execute("LOAD spatial; SET threads=6")
        source = ROOT / 'osm.xml'
        if not source.exists():
            with urlopen(Request(OSM, headers={'User-Agent': 'ViceVersa/1 GIS map reference'}), timeout=45) as r:
                raw = r.read()
            assert etree.fromstring(raw).tag == 'osm'
            source.write_bytes(raw)
        xml = etree.parse(source).getroot()
        assert tuple(float(xml.find('bounds').get(k)) for k in
                     ('minlon', 'minlat', 'maxlon', 'maxlat')) == BBOX
        nodes = xml.findall('node')
        coords = [(float(n.get('lon')), float(n.get('lat'))) for n in nodes]
        origin, ref, *xy = projected(db, [ORIGIN, REFERENCE] + coords)
        self.x0, self.y0 = ref[0] - origin[0], origin[1] - ref[1]
        self.transform = [1, 0, 0, -1, -ref[0], ref[1]]
        self.bounds = self.local(shp.Polygon(projected(db, shp.box(*BBOX).exterior.coords)))
        self.tiles = {}
        self.stats = Counter()
        points = {n.get('id'): (x-ref[0], ref[1]-y) for n, (x, y) in zip(nodes, xy)}
        assert math.hypot(*points['99135642']) < 0.01
        self.trees = [points[n.get('id')] for n in nodes if tags(n).get('natural') == 'tree']
        self.ways = []
        for way in xml.findall('way'):
            path = [points[n.get('ref')] for n in way.findall('nd')]
            if len(path) >= 2:
                self.ways.append((tags(way), shp.LineString(path)))
        self.parks = shp.union_all([shp.Polygon(line) for t, line in self.ways
                                    if t.get('leisure') == 'park' and line.is_ring])
        self.roads = [(t, line.intersection(self.bounds)) for t, line in self.ways
                      if 'highway' in t and t.get('area') != 'yes' and not t.get('tunnel')]
        data = ROOT / 'bld.parquet'
        if not data.exists():
            db.execute("LOAD httpfs; SET s3_region='us-west-2'")
            db.execute(f"""COPY (SELECT id, names.primary AS name, height, num_floors, subtype, class,
                       ST_AsWKB(geometry) AS wkb FROM read_parquet('{BUILDINGS}')
                       WHERE bbox.xmax>-80.154 AND bbox.xmin<-80.120 AND bbox.ymin<25.810 AND bbox.ymax>25.760)
                       TO '{data}'""")
        records = db.execute(f"""
            SELECT id, height, num_floors, subtype, class,
                   ST_AsWKB(ST_Transform(ST_GeomFromWKB(wkb), 'EPSG:4326', 'EPSG:32617', always_xy:=true))
            FROM read_parquet('{data}') ORDER BY id
        """).fetchall()
        db.close()
        self.blocks = []
        for key, height, levels, subtype, kind, wkb in records:
            geom = shp.from_wkb(wkb)
            center = geom.centroid
            if not self.bounds.contains(shp.Point(center.x-ref[0], ref[1]-center.y)):
                continue
            for polygon in shp.get_parts(shp.make_valid(self.local(geom))):
                if isinstance(polygon, shp.Polygon) and polygon.area >= 2:
                    self.blocks.append((key, height, levels, kind or subtype, polygon))
        assert self.blocks and self.roads and not self.parks.is_empty

    def local(self, geom):
        return affine_transform(geom, self.transform)

    def cm(self, x, y):
        return [round((self.x0 + x)*100), round((self.y0 + y)*100)]

    def tile(self, kind, i, j):
        k = kind, i, j
        if k not in self.tiles:
            x, y = i*TILE, j*TILE
            self.tiles[k] = Tile(kind, x, y, self.cm(x, y))
        return self.tiles[k]

    def paint(self, pieces, color, z, curb=False):
        if not pieces:
            return
        union = shp.union_all(pieces, grid_size=.02)
        for polygon in polygon_parts(union.intersection(self.bounds)):
            xmin, ymin, xmax, ymax = polygon.bounds
            for i in range(round(xmin/TILE), round(xmax/TILE)+1):
                for j in range(round(ymin/TILE), round(ymax/TILE)+1):
                    box = shp.box((i-.5)*TILE, (j-.5)*TILE, (i+.5)*TILE, (j+.5)*TILE)
                    for piece in polygon_parts(polygon.intersection(box)):
                        if piece.area > .015:
                            tile = self.tile('roads', i, j)
                            tile.top(piece, color, z)
                            if curb:
                                tile.edging(shp.orient_polygons(piece, exterior_cw=True), 'C4AE95', .01, z)

    def routes(self):
        spawn = shp.Point(0, 0)
        routes = []
        walls = shp.STRtree([r[-1] for r in self.blocks])
        for tags_, way in self.roads:
            if tags_.get('footway') == 'sidewalk' and way.length > 40 and way.distance(spawn) < 20:
                start = shp.line_locate_point(way, spawn)
                path = substring(way, max(3, start-75), min(way.length-3, start+75))
                if not len(walls.query(path, predicate='dwithin', distance=.52)):
                    coords = [self.cm(*pt) for pt in path.coords]
                    routes.append(coords)
        ocean = next(p for t, p in self.roads if t.get('name') == 'Ocean Drive'
                     and t.get('oneway') == 'yes' and math.hypot(*p.coords[0]) < .05)
        a, b = ocean.interpolate(12), ocean.interpolate(13)
        yaw = math.atan2(b.y-a.y, b.x-a.x)
        # Shift to the right of the surveyed line to clear the east-side cycleway.
        car = self.cm(a.x-.85*math.sin(yaw), a.y+.85*math.cos(yaw)) + [round(math.degrees(yaw), 2)]
        assert len(routes) >= 3
        (ROOT / 'walks.json').write_text(json.dumps(dict(routes=routes, car=car)))

    def streets(self):
        land = self.local(shp.from_geojson((ROOT.parent / 'miamibeach.geojson').read_text()))
        green, sand, scrub, lot, pools = [self.parks], [], [], [], []
        for tag, line in self.ways:
            if not line.is_ring:
                continue
            polygon = shp.Polygon(line)
            if tag.get('natural') == 'beach':
                # The local OSM beach extends farther east than FWC in this district.
                # The older polygon alone puts five mapped towers in open water.
                sand.append(polygon)
                shore = max(shp.get_parts(line.intersection(self.bounds)), key=lambda path: path.centroid.x)
                assert shore.length > 1900
                (ROOT / 'shore.json').write_text(json.dumps([self.cm(*pt) for pt in shore.coords]))
                for a, b in zip(shore.coords, list(shore.coords)[1:]):
                    tile = self.tile('roads', round(a[0]/TILE), round(a[1]/TILE))
                    tile.face('F4CA82', (*a, .03), (*b, .03), (*b, -2), (*a, -2))
            elif tag.get('natural') == 'sand':
                sand.append(polygon.intersection(land))
            elif tag.get('natural') in ('scrub', 'heath'):
                scrub.append(polygon)
            elif tag.get('landuse') == 'grass':
                green.append(polygon)
            elif tag.get('amenity') == 'parking' and tag.get('parking') != 'multi-storey':
                lot.append(polygon)
            elif tag.get('leisure') == 'swimming_pool':
                pools.append(polygon)
        self.paint(green, '82BF67', .02)
        self.paint(sand, 'FFE39D', .03)
        self.paint(scrub, '569856', .04)
        self.paint(lot, '9B99A4', .035)
        self.paint(pools, '36CBC6', .05)

        paving, walks, cycle, roads, stripes = [], [], [], [], []
        crossings, markings, footpaths = [], [], []
        for t, path in self.roads:
            if path.is_empty:
                continue
            kind = t['highway']
            service = kind == 'service'
            width = t.get('width', '').replace(' m', '')
            width = float(width) if width.replace('.', '', 1).isdigit() else None
            if t.get('footway') == 'crossing':
                crossings.append(path)
                continue
            if kind in WALK:
                radius = {'pedestrian': 2.35, 'path': .96, 'footway': 1.27}.get(kind, 1.1)
                footpaths.append(path.buffer(width/2 if width else radius, quad_segs=3))
                self.stats['mapped_sidewalk_ways'] += int(t.get('footway') == 'sidewalk')
                continue
            if kind == 'cycleway':
                cycle.append(path.buffer(width/2 if width else 1.53, quad_segs=3))
                stripes.append(path.buffer(.06, quad_segs=1))
                continue
            self.stats['road_ways'] += 1
            one_way = t.get('oneway') == 'yes'
            lanes = t.get('lanes', '')
            lanes = int(lanes) if lanes.isdigit() else (1 if one_way or service else 2)
            if width is None:
                self.stats['inferred_road_widths'] += 1
                width = 4.0 if service else 3.15*lanes + 1.55
            street = path.buffer(width/2, quad_segs=4)
            roads.append(street)
            if not service:
                if t.get('sidewalk') != 'no':
                    walks.append(path.buffer(width/2 + 2, quad_segs=4))
                if lanes >= 2 and not one_way:
                    markings.append(path.buffer(.095, quad_segs=1))
                if t.get('name') == 'Ocean Drive':
                    paving.append(path.buffer(12, quad_segs=4))
        asphalt = shp.union_all(roads, grid_size=.02)
        self.paint(paving, 'E3C39D', .045)
        self.paint([asphalt], '535569', .06)
        self.paint(markings, 'F3B944', .08)
        sidewalk = shp.union_all(walks + footpaths, grid_size=.02).difference(asphalt)
        self.paint([sidewalk], 'FFE2BF', .13, curb=True)
        self.paint(cycle, '3AAB97', .15)
        self.paint(stripes, 'FBF1D3', .17)
        # Stripe the actual OSM crossing lines at a regular painted interval.
        zebra = []
        for crossing in crossings:
            count = max(1, round(crossing.length/.89))
            for j in range(count):
                p = crossing.interpolate((j+.23)/count, normalized=True)
                q = crossing.interpolate((j+.77)/count, normalized=True)
                zebra.append(shp.LineString([p, q]).buffer(1.25, cap_style='flat'))
        self.paint(zebra, 'FFFBDF', .19)
        self.stats['mapped_crossing_ways'] = len(crossings)

    def foliage(self):
        mapped = [p for p in self.trees if self.bounds.contains(shp.Point(p))]
        self.stats['tree_points_osm'] = len(mapped)
        building = shp.STRtree([b[-1] for b in self.blocks])
        paths = shp.STRtree([path for _, path in self.roads])
        # OSM has patchy tree coverage. Infill the lawn only, outside paths
        # and structures, with a fixed seed so regenerating is reproducible.
        rng = random.Random(99135642)
        trees = mapped.copy()
        left, low, right, high = self.parks.bounds
        for _ in range(2500):
            x, y = rng.uniform(left, right), rng.uniform(low, high)
            p = shp.Point(x, y)
            if (self.bounds.contains(p) and self.parks.contains(p)
                    and not len(building.query(p, predicate='dwithin', distance=3))
                    and not len(paths.query(p, predicate='dwithin', distance=4.5))
                    and all((x-a)**2 + (y-b)**2 > 10**2 for a, b in trees)):
                trees.append((x, y))
        self.stats['tree_points_inferred'] = len(trees) - len(mapped)
        (ROOT / 'trees.json').write_text(json.dumps([self.cm(*p) for p in trees]))

    def architecture(self):
        towers = shp.STRtree([line.centroid for t, line in self.ways if t.get('building') == 'lifeguard_tower'])
        avenues = shp.STRtree([line for t, line in self.roads if t['highway'] not in WALK | {'cycleway', 'service'}])
        decks = []
        for key, height, levels, kind, outline in self.blocks:
            p = shp.orient_polygons(outline, exterior_cw=True)
            center = p.centroid
            tile = self.tile('buildings', round(center.x/TILE), round(center.y/TILE))
            self.stats['footprints'] += 1
            rng = random.Random(key)
            if len(towers.query(center, predicate='dwithin', distance=.2)):
                self.stats['lifeguard_towers'] += 1
                lifeguard(tile, p, rng)
                continue
            if height and height > 0:
                self.stats['height_from_overture'] += 1
            else:
                if levels:
                    self.stats['height_from_floors'] += 1
                else:
                    self.stats['height_from_defaults'] += 1
                    levels = 1 if p.area < 85 or kind == 'roof' else (
                        3 if kind in {'apartments', 'hotel', 'residential'} else 2)
                height = 3.4*levels
            levels = max(1, levels or round(height / 3.6))
            if p.area > 65:
                decks.append(p.buffer(2.8, join_style='mitre'))
            base, trim = rng.choice([
                ('F7C4B9', 'DA5364'), ('F6E5CD', '2DAB9C'), ('FFD073', 'E86959'),
                ('9BDCCF', '138F98'), ('F4F0D9', 'DB5878'), ('B1DAEA', '3E85B0'),
                ('FFE1AC', 'EE884C'), ('ECB6CE', 'A96198'), ('FFF2EC', '449DB4')])
            if abs(center.x+.19*center.y) < 60 and abs(center.y)<315:
                base, trim = rng.choice([
                    ('FFF1E4', 'E8487B'), ('FFFCE6', '10ADA7'), ('FFAABE', '208C99'),
                    ('85DDD5', 'ED527A'), ('FFF6FC', '00A4B2')])
            tile.top(p, 'FFF0D4', height)
            tile.edging(p, base, -.05, height)
            if kind == 'roof' or height < 2.5 or p.area < 14:
                continue
            near = math.hypot(center.x, center.y) <= 315
            points = list(p.exterior.coords)
            for a, b in zip(points, points[1:]):
                length = math.dist(a, b)
                if length < 2.1:
                    continue
                dx, dy = (b[0]-a[0])/length, (b[1]-a[1])/length
                outward = shp.LineString([((a[0]+b[0])*.5, (a[1]+b[1])*.5),
                                         ((a[0]+b[0])*.5-dy*28, (a[1]+b[1])*.5+dx*28)])
                front = len(avenues.query(outward, predicate='intersects')) > 0
                if front or near or length > 8:
                    facade(tile, a, dx, dy, length, height, levels, trim, front, near)
        self.paint(decks, 'D8BFA9', .01)

    def save(self):
        scene = []
        for key, tile in sorted(self.tiles.items()):
            obj = tile.out
            if not obj['tris']:
                continue
            assert len(obj['colors']) == len(obj['tris'])
            assert all(len(c) == 6 and int(c, 16) >= 0 for c in set(obj['colors']))
            assert max(max(t) for t in obj['tris']) < len(obj['verts'])
            self.stats[obj['kind'] + '_tiles'] += 1
            self.stats[obj['kind'] + '_triangles'] += len(obj['tris'])
            scene.append(obj)
        assert self.stats['height_from_overture'] + self.stats['height_from_floors'] + \
            self.stats['height_from_defaults'] + self.stats['lifeguard_towers'] == len(self.blocks)
        assert self.stats['mapped_crossing_ways'] and self.stats['mapped_sidewalk_ways']
        (ROOT / 'scene.json').write_text(json.dumps(scene, separators=(',', ':'), allow_nan=False))
        (ROOT / 'stats.json').write_text(json.dumps(self.stats, indent=2))
        print(json.dumps(self.stats, indent=2))


def lifeguard(tile, p, rng):
    # OSM provides tower positions and footprints. Decks, colors and pilings are stylized.
    ink = rng.choice(['FF6658', '36BDB6', 'E6558C', 'FFB031'])
    for x, y in p.exterior.coords[:-1]:
        post = shp.orient_polygons(shp.box(x-.11, y-.11, x+.11, y+.11), exterior_cw=True)
        tile.edging(post, '9D6447', -.65, 1.75)
    for radius, low, high, color in [(.82, 1.62, 1.75, 'FFF1D7'), (0, 1.75, 2.7, ink),
                                     (0, 2.7, 3.66, '245266'), (.52, 3.66, 3.89, ink)]:
        slab = shp.orient_polygons(p.buffer(radius, join_style='mitre'), exterior_cw=True)
        tile.top(slab, color, high)
        tile.edging(slab, color, low, high)


def facade(tile, a, dx, dy, length, height, levels, trim, front, near):
    """Shallow strips on top of the measured wall, with greater detail on the street."""
    def pos(u, z, depth):
        return a[0] + dx*u - dy*depth, a[1] + dy*u + dx*depth, z

    def strip(color, u, v, low, high, depth=.05):
        tile.face(color, pos(u, low, depth), pos(v, low, depth), pos(v, high, depth), pos(u, high, depth))

    detailed = front and near
    strip(trim, 0, length, height-.39, height-.08)
    if detailed:
        strip('FFFADE', 0, length, height-.72, height-.56)
        strip(trim, 0, length, .17, .63)
        if length > 7.5 and height > 5:
            # Original stepped cornices and corner fins evoke the local Art Deco
            # vocabulary. These are illustrative, not a surveyed facade inventory.
            contrast = 'EB497E' if trim in ('10ADA7', '208C99', '00A4B2') else '009FAD'
            for i in range(3):
                z = height-.89-i*.17
                strip(contrast, 0, length, z-.078, z, .24)
                edge = .16+i*.34
                strip('FFF7DF' if i == 1 else trim, edge, edge+.26, 2.8,
                      height+.58-i*.26, .28)
            center = length*.5
            for i in range(3):
                width = 1.65-.33*i
                strip((trim, 'FFF9E3', contrast)[i], center-width, center+width,
                      height-.75+.45*i, height-.30+.45*i, .32)
    story = height/levels
    bays = min(14, max(1, round(length/3.5)))
    pitch = length/bays
    for floor in range(levels):
        low = story*(floor+.24)
        high = story*(floor+.76)
        if not (near or front):
            strip('456880', length*.12, length*.88, low, high)
            continue
        if detailed and floor > 0:
            strip('FFF5DA', 0, length, low-.29, low-.11, .12)
        for bay in range(bays):
            door = floor == 0 and front and bay == bays//2
            bottom = .10 if door else low
            left = pitch*(bay+.17)
            right = pitch*(bay+.83)
            if detailed:
                strip('FFFDF1', left-.14, right+.14, max(.10, bottom-.12), high+.14, .08)
            strip('254557' if door else '33627A', left, right, bottom, high, .12)
            if detailed:
                strip('73C9D4', left+.10, right-.10, bottom+.13, high-.12, .145)
                strip('EAF2D5', left+.10, right-.10, high-.43, high-.36, .17)
                if right-left > 1.25 and high-bottom > 1.05:
                    tile.face('B4E8EA', pos(left+.14, bottom+.18, .155),
                              pos(left+.42, bottom+.18, .155), pos(left+1.01, high-.17, .155),
                              pos(left+.73, high-.17, .155))
                if door:
                    strip('FDF5D9', (left+right)*.5-.045, (left+right)*.5+.045, bottom, high, .17)
    if detailed and length > 5 and height > 3.6:
        # Alternating folded-paper awnings, with a short contrasting valance.
        count = max(3, round(length/.65))
        for n in range(count):
            u, v = .2+(length-.4)*n/count, .2+(length-.4)*(n+1)/count
            color = trim if n % 2 == 0 else 'FFF7D8'
            tile.face(color, pos(u, 3.31, 0), pos(u, 2.93, 1.48),
                      pos(v, 2.93, 1.48), pos(v, 3.31, 0))
            strip(color, u, v, 2.66, 2.93, 1.48)


if __name__ == '__main__':
    district = District()
    district.routes()
    district.foliage()
    district.streets()
    district.architecture()
    district.save()

"""Build the real 1:1 Tampa Bay paper-map data from Overture Maps.

Outputs (not packaged):
  Saved/TampaBay/out/meshes/*.json       ground and water mesh buffers
  Saved/TampaBay/out/instances/*.json    HISM instance batches
  Saved/TampaBay/out/manifest.json       editor build manifest
  Saved/TampaBay/out/qa_map.png          2D check image
  Saved/TampaBay/out/qa_metrics.json     counts and coverage

Coordinate frame is the airport frame:
  local x = (lon + 82.5332475) * 98382.5 + 144
  local y = (lat - 27.9754694) * 110818.6 - 505
  world cm = (240138 + (x+y)*70.710678, -267080 + (x-y)*70.710678, z*100)
"""
import duckdb, numpy as np, json, math, os, time, hashlib, shutil
from pathlib import Path
from PIL import Image, ImageDraw
from shapely import wkb
from shapely.geometry import Polygon, MultiPolygon, LineString, MultiLineString, GeometryCollection
from locks import filter_layers

T0 = time.time()
REL = '2026-11-18.0'
BASE = f's3://overturemaps-us-west-2/release/{REL}'
LAT0, LON0 = 27.9754694, -82.5332475
KX, KY = 98382.5, 110818.6
CELL = 100.0
X0, X1 = -34200.0, 40900.0
Y0, Y1 = -32200.0, 31100.0
NX = int(round((X1 - X0) / CELL))
NY = int(round((Y1 - Y0) / CELL))
INV = 0.7071067811865476
WX0, WY0 = 2401.38, -2670.80
# Airport boundary + 25 m, in local metres.
AP = (-1124.5 - 25, -2230.6 - 25, 2490.6 + 25, 1778.1 + 25)
# KeyLento island + reef/lagoon + VV beach town, in world metres, plus 25 m.
LEG = (-1804.2 - 25, -1127.2 - 25, 813.6 + 25, 547.7 + 25)
ROOT = Path('Saved/TampaBay/out')
MESH = ROOT / 'meshes'
INST = ROOT / 'instances'
for p in (ROOT, MESH, INST, Path('Content/ViceVersa/TampaBay/Data')):
    p.mkdir(parents=True, exist_ok=True)

def log(*a):
    print(f'[{time.time()-T0:6.1f}s]', *a, flush=True)

def ll(lon, lat):
    return (lon - LON0) * KX + 144.0, (lat - LAT0) * KY - 505.0

def world(x, y):
    return WX0 + (x + y) * INV, WY0 + (x - y) * INV

def in_ap(x, y):
    return AP[0] <= x <= AP[2] and AP[1] <= y <= AP[3]

def in_leg_world(wx, wy):
    return LEG[0] <= wx <= LEG[2] and LEG[1] <= wy <= LEG[3]

def in_leg(x, y):
    return in_leg_world(*world(x, y))

def hash01(a, b):
    n = (int(abs(a) * 100000) * 73856093) ^ (int(abs(b) * 100000) * 19349663) ^ 0x5bd1e995
    n = (n ^ (n >> 13)) * 1274126177
    return ((n ^ (n >> 16)) & 0xffffffff) / 4294967295.0

def polys(g):
    if g.is_empty:
        return
    if isinstance(g, Polygon):
        yield g
    elif isinstance(g, (MultiPolygon, GeometryCollection)):
        for q in g.geoms:
            yield from polys(q)

def lines(g):
    if g.is_empty:
        return
    if isinstance(g, LineString):
        yield g
    elif isinstance(g, (MultiLineString, GeometryCollection)):
        for q in g.geoms:
            yield from lines(q)

def draw_poly(img, draw, g, val):
    for p in polys(g):
        ext = np.asarray(p.exterior.coords, dtype=float)
        if len(ext) < 3:
            continue
        px = ((ext[:, 0] - LON0) * KX + 144.0 - X0) / CELL - 0.5
        py = ((ext[:, 1] - LAT0) * KY - 505.0 - Y0) / CELL - 0.5
        draw.polygon(list(zip(px.tolist(), py.tolist())), fill=val)
        for ring in p.interiors:
            h = np.asarray(ring.coords, dtype=float)
            if len(h) < 3:
                continue
            hx = ((h[:, 0] - LON0) * KX + 144.0 - X0) / CELL - 0.5
            hy = ((h[:, 1] - LAT0) * KY - 505.0 - Y0) / CELL - 0.5
            draw.polygon(list(zip(hx.tolist(), hy.tolist())), fill=0)

def grow(a, n=1):
    for _ in range(n):
        p = np.pad(a, 1, mode='constant')
        a = p[1:-1, 1:-1] | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]
    return a

log('connect Overture', REL)
con = duckdb.connect()
con.execute("INSTALL httpfs; LOAD httpfs; INSTALL spatial; LOAD spatial; SET geometry_always_xy=true; SET s3_region='us-west-2';")
BBOX = "bbox.xmin < -82.12 AND bbox.xmax > -82.88 AND bbox.ymin < 28.26 AND bbox.ymax > 27.69"

# 1. Water polygons -> water mask.
log('water query')
water_img = Image.new('L', (NX, NY), 0)
water_draw = ImageDraw.Draw(water_img)
cur = con.execute(f"""SELECT ST_AsWKB(geometry) FROM read_parquet('{BASE}/theme=base/type=water/*.parquet')
    WHERE {BBOX} AND ST_Area(geometry) >= 4e-7""")
nwater = 0
while True:
    rows = cur.fetchmany(4000)
    if not rows:
        break
    for (b,) in rows:
        try:
            draw_poly(water_img, water_draw, wkb.loads(bytes(b)), 1)
            nwater += 1
        except Exception:
            pass
water = np.asarray(water_img, dtype=bool)
log('water polygons', nwater, 'water cells', int(water.sum()), 'land cells', int((~water).sum()))

# 2. Land cover zones.
log('land cover query')
lc_img = Image.new('L', (NX, NY), 0)
lc_draw = ImageDraw.Draw(lc_img)
codes = {'grass': 7, 'shrub': 5, 'forest': 4, 'crop': 3, 'wetland': 2, 'mangrove': 2, 'urban': 1, 'barren': 6}
buckets = {v: [] for v in set(codes.values())}
cur = con.execute(f"""SELECT subtype, ST_AsWKB(geometry) FROM read_parquet('{BASE}/theme=base/type=land_cover/*.parquet') WHERE {BBOX}""")
nlc = 0
while True:
    rows = cur.fetchmany(3000)
    if not rows:
        break
    for subtype, b in rows:
        c = codes.get((subtype or '').lower())
        if not c:
            continue
        try:
            buckets[c].append(wkb.loads(bytes(b)))
            nlc += 1
        except Exception:
            pass
for c in (7, 5, 4, 3, 2, 1, 6):
    for g in buckets[c]:
        draw_poly(lc_img, lc_draw, g, c)
lc = np.asarray(lc_img, dtype=np.uint8)
log('land cover polygons', nlc)

# 3. Buildings.
log('buildings query')
towns = [
    ('TAMPA', 27.9506, -82.4572), ('WESTSHORE', 27.9480, -82.5250), ('DREW PARK', 27.9660, -82.5080),
    ('SOUTH TAMPA', 27.9200, -82.5000), ('HYDE PARK', 27.9450, -82.4800), ('YBOR CITY', 27.9600, -82.4400),
    ("TOWN 'N' COUNTRY", 27.9970, -82.5820), ('EGYPT LAKE-LETO', 27.9910, -82.5020),
    ('CARROLLWOOD', 28.0300, -82.5100), ('CITRUS PARK', 28.0400, -82.5800), ('WESTCHASE', 28.0550, -82.6100),
    ('LUTZ', 28.1510, -82.4610), ('TEMPLE TERRACE', 28.0353, -82.3893), ('BRANDON', 27.9378, -82.2859),
    ('VALRICO', 27.9460, -82.2380), ('SEFFNER', 27.9836, -82.2757), ('MANGO', 27.9797, -82.3065),
    ('PLANT CITY', 28.0186, -82.1370), ('RIVERVIEW', 27.8660, -82.3260), ('GIBSONTON', 27.8536, -82.3826),
    ('APOLLO BEACH', 27.7731, -82.4076), ('RUSKIN', 27.7209, -82.4332), ('CLEARWATER', 27.9659, -82.8001),
    ('CLEARWATER BEACH', 27.9770, -82.8280), ('ST. PETERSBURG', 27.7676, -82.6403),
    ('ST. PETE BEACH', 27.7253, -82.7410), ('LARGO', 27.9098, -82.7873), ('PINELLAS PARK', 27.8428, -82.6995),
    ('SEMINOLE', 27.8397, -82.7912), ('DUNEDIN', 28.0197, -82.7718), ('PALM HARBOR', 28.0781, -82.7637),
    ('TARPON SPRINGS', 28.1461, -82.7568), ('OLDSMAR', 28.0342, -82.6651), ('SAFETY HARBOR', 27.9906, -82.6932),
    ('GULFPORT', 27.7484, -82.7034), ('SOUTH PASADENA', 27.7553, -82.7373), ('TREASURE ISLAND', 27.7692, -82.7685),
    ('MADEIRA BEACH', 27.7958,-82.7948), ('INDIAN ROCKS BEACH', 27.8914,-82.8451),
    ('NEW PORT RICHEY', 28.2442,-82.7193), ('PORT RICHEY', 28.2717,-82.7195),
    ("LAND O' LAKES", 28.2189,-82.4576), ('WESLEY CHAPEL', 28.2397,-82.3275),
    ('ZEPHYRHILLS', 28.2336,-82.1812), ('TRINITY', 28.1808,-82.6818), ('ODESSA', 28.1940,-82.5900),
    ('MACDILL AFB', 27.8493,-82.5211),
]
town_xy = [(n, *ll(lon, lat)) for n, lat, lon in towns]
valid_kl = {p.stem for p in Path('Content/ViceVersa/KeyLento').glob('MI_KL_*.uasset')}
valid_fl = {p.stem for p in Path('Content/ViceVersa/Florida').glob('MI_FL_*.uasset')}
def mat_path(name):
    if name in valid_kl:
        return '/Game/ViceVersa/KeyLento/' + name
    if name in valid_fl:
        return '/Game/ViceVersa/Florida/' + name
    return '/Game/ViceVersa/KeyLento/MI_KL_chalk'

small_mats = ['MI_KL_peach', 'MI_KL_cloud', 'MI_KL_mint', 'MI_KL_shell', 'MI_KL_yellow',
              'MI_KL_lilac', 'MI_KL_sky', 'MI_KL_sand2', 'MI_KL_rose', 'MI_KL_grass', 'MI_KL_light']
mid_mats = ['MI_KL_chalk', 'MI_KL_cloud', 'MI_KL_clay', 'MI_KL_sand2', 'MI_KL_mint', 'MI_KL_sky',
            'MI_FL_concrete', 'MI_FL_slate', 'MI_KL_glass']
tower_mats = ['MI_KL_glass', 'MI_FL_tealglass', 'MI_FL_highrise', 'MI_KL_chalk', 'MI_KL_mint',
              'MI_KL_sky', 'MI_KL_marine', 'MI_KL_cloud']
ind_mats = ['MI_KL_tin', 'MI_KL_clay', 'MI_FL_slate', 'MI_FL_concrete', 'MI_KL_marine', 'MI_KL_cloud']
roof_mats = ['MI_KL_roof', 'MI_KL_roof', 'MI_KL_roof', 'MI_FL_slate', 'MI_KL_chalk', 'MI_KL_sand2']
priority_classes = {'commercial', 'retail', 'industrial', 'office', 'school', 'hospital', 'apartments',
                    'civic', 'religious', 'medical', 'parking', 'transportation', 'hotel'}
buildings = []
cur = con.execute(f"""SELECT bbox.xmin, bbox.xmax, bbox.ymin, bbox.ymax, height, num_floors, class, subtype
    FROM read_parquet('{BASE}/theme=buildings/type=building/*.parquet') WHERE {BBOX}""")
nraw = 0
while True:
    rows = cur.fetchmany(50000)
    if not rows:
        break
    for x0, x1, y0, y1, hgt, floors, cls, sub in rows:
        nraw += 1
        lon = (x0 + x1) * 0.5
        lat = (y0 + y1) * 0.5
        x, y = ll(lon, lat)
        if not (X0 <= x <= X1 and Y0 <= y <= Y1):
            continue
        if in_ap(x, y) or in_leg(x, y):
            continue
        i = int((x - X0) // CELL); j = int((y - Y0) // CELL)
        if i < 0 or j < 0 or i >= NX or j >= NY or water[j, i]:
            continue
        w = (x1 - x0) * KX
        d = (y1 - y0) * KY
        area = w * d
        if area < 45 or w < 2 or d < 2:
            continue
        cls = (cls or '').lower()
        sub = (sub or '').lower()
        if hgt is not None and 2.5 <= hgt <= 250:
            h = float(hgt)
        elif floors is not None and floors > 0:
            h = min(250.0, float(floors) * 3.2)
        elif area >= 2500:
            h = 10.0
        elif area >= 900:
            h = 7.5
        elif area >= 400:
            h = 6.0
        else:
            h = 4.5
        dist = math.hypot(x, y)
        if dist <= 5000:
            factor = 0.90
        elif dist <= 15000:
            factor = 0.55
        elif dist <= 30000:
            factor = 0.32
        else:
            factor = 0.24
        for _, tx, ty in town_xy:
            if (x - tx) ** 2 + (y - ty) ** 2 < 1400 ** 2:
                factor = min(1.0, factor * 1.8)
                break
        prio = (area >= 320 or h >= 14 or cls in priority_classes)
        r = hash01(x0, y0)
        if not prio and r >= factor:
            continue
        if h >= 22 or cls in ('apartments', 'office'):
            body = tower_mats[int(r * 997) % len(tower_mats)]
        elif cls == 'industrial':
            body = ind_mats[int(r * 991) % len(ind_mats)]
        elif area >= 300 or h >= 10:
            body = mid_mats[int(r * 983) % len(mid_mats)]
        else:
            body = small_mats[int(r * 977) % len(small_mats)]
        roof = roof_mats[int(r * 971) % len(roof_mats)]
        buildings.append((x, y, w, d, h, body, roof, prio, r))
log('buildings raw', nraw, 'selected', len(buildings))
# Keep the tallest/largest and a deterministic sample of the rest under the cap.
CAP = 360000
if len(buildings) > CAP:
    pri = [b for b in buildings if b[7]]
    rest = [b for b in buildings if not b[7]]
    rest.sort(key=lambda b: b[8])
    buildings = pri + rest[:max(0, CAP - len(pri))]
    log('buildings capped', len(buildings))
# Density grid for the city ground zone.
density = np.zeros((NY, NX), dtype=np.uint16)
for x, y, w, d, h, body, roof, prio, r in buildings:
    i = int((x - X0) // CELL); j = int((y - Y0) // CELL)
    if 0 <= i < NX and 0 <= j < NY:
        density[j, i] += 1
city_mask = grow(density >= 3, 1) | ((lc == 1) & (density >= 1))

# 4. Ground zones.
log('zones')
zone = np.full((NY, NX), 'grass', dtype='<U8')
yy, xx = np.indices((NY, NX))
xl = X0 + (xx + 0.5) * CELL
yl = Y0 + (yy + 0.5) * CELL
near1 = grow(water, 1) & (~water)
# Keep dark forest only in the rural north and east; suburbs stay green grass.
rural_land = (yl > 8000) | (xl > 18000)
zone[(lc == 4) & rural_land] = 'forest'
zone[(lc == 4) & (~rural_land)] = 'meadow'
zone[lc == 5] = 'meadow'
zone[lc == 3] = 'straw'
zone[lc == 2] = 'marsh'
zone[(lc == 6) & near1] = 'sand'
# Rural texture in the north and east.
rural = (~water) & (yl > 9000) & (np.mod(xx * 37 + yy * 17, 11) < 3)
zone[rural & (zone == 'grass')] = 'fern'
rural2 = (~water) & (xl > 16000) & (np.mod(xx * 29 + yy * 41, 13) < 3)
zone[rural2 & (zone == 'grass')] = 'upland'
# Pinellas Gulf beaches.
beach = near1 & (xl < -12000)
zone[beach & ((zone == 'grass') | (zone == 'meadow'))] = 'sand'
zone[beach & city_mask] = 'sand2'
# Urban tint, but keep water, marsh, crop and beach.
zone[city_mask & (~water) & (~np.isin(zone, ['marsh', 'straw', 'sand', 'sand2']))] = 'city'
zone[(zone == 'sand') & city_mask] = 'sand2'
# Water layers.
shoal = water & grow(~water, 1)
banks = water & grow(~water, 2) & (~shoal)
straits = water & grow(~water, 4) & (~shoal) & (~banks)
deep = water & (~shoal) & (~banks) & (~straits)
# Legacy hole: skip every new cell whose centre is in the KeyLento/beach-town world box.
wxg = WX0 + (xl + yl) * INV
wyg = WY0 + (xl - yl) * INV
legacy = (wxg >= LEG[0]) & (wxg <= LEG[2]) & (wyg >= LEG[1]) & (wyg <= LEG[3])
airport = (xl >= AP[0]) & (xl <= AP[2]) & (yl >= AP[1]) & (yl <= AP[3])
log('zones done; water', int(water.sum()), 'legacy cells', int(legacy.sum()), 'airport cells', int(airport.sum()))

# 5. Instance layers.
layers = {}
def add(group, mat, shape, x, y, z, theta, sx, sy, sz):
    wx, wy = world(x, y)
    key = (group, mat, shape)
    layers.setdefault(key, []).append([round(wx * 100, 1), round(wy * 100, 1), round(z * 100, 1),
                                       round(45.0 - theta, 2), round(sx, 3), round(sy, 3), round(sz, 3)])

# Buildings.
for x, y, w, d, h, body, roof, prio, r in buildings:
    add('Building', body, 'Cube', x, y, -0.06 + h * 0.5, 0.0, w, d, h)
    add('Building', roof, 'Cube', x, y, -0.06 + h + 0.175, 0.0, w + 0.8, d + 0.8, 0.35)
log('building instances', sum(len(v) for k, v in layers.items() if k[0] == 'Building'))

# 6. Roads and rail.
log('roads query')
road_classes = ('motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'residential',
                'unclassified', 'living_street')
widths = {'motorway': 24.0, 'trunk': 19.0, 'primary': 16.0, 'secondary': 13.0, 'tertiary': 11.0,
          'residential': 8.0, 'unclassified': 8.0, 'living_street': 6.5}
major = {'motorway', 'trunk', 'primary', 'secondary', 'tertiary'}
cur = con.execute(f"""SELECT class, subtype, ST_AsWKB(geometry) FROM read_parquet('{BASE}/theme=transportation/type=segment/*.parquet')
    WHERE {BBOX} AND ((subtype='road' AND class IN {road_classes}) OR (subtype='rail' AND class IN ('standard_gauge','tram')))""")
nroad = nchunk = 0
while True:
    rows = cur.fetchmany(4000)
    if not rows:
        break
    for cls, subtype, b in rows:
        nroad += 1
        try:
            g = wkb.loads(bytes(b))
        except Exception:
            continue
        is_rail = subtype == 'rail'
        w = 2.4 if is_rail else widths.get(cls, 8.0)
        mat = 'MI_FL_charcoal' if is_rail else 'MI_FL_road'
        for line in lines(g):
            # The source coordinates are degrees. Simplify only after projection to metres.
            projected = LineString([ll(lo, la) for lo, la, *_ in line.coords])
            pts = list(projected.simplify(0.36, preserve_topology=False).coords)
            for (ax, ay), (bx, by) in zip(pts, pts[1:]):
                dx, dy = bx - ax, by - ay
                L = math.hypot(dx, dy)
                if L < 1.0:
                    continue
                theta = math.degrees(math.atan2(dy, dx))
                n = max(1, int(math.ceil(L / 240.0)))
                for k in range(n):
                    t0, t1 = k / n, (k + 1) / n
                    x0, y0 = ax + dx * t0, ay + dy * t0
                    x1, y1 = ax + dx * t1, ay + dy * t1
                    mx, my = (x0 + x1) * 0.5, (y0 + y1) * 0.5
                    if in_ap(mx, my) or in_leg(mx, my):
                        continue
                    seg = math.hypot(x1 - x0, y1 - y0)
                    i = int((mx - X0) // CELL); j = int((my - Y0) // CELL)
                    wet = 0 <= i < NX and 0 <= j < NY and water[j, i]
                    top = 0.92 if wet else 0.16
                    add('Road', mat, 'Cube', mx, my, top - 0.11, theta, seg + 0.15, w, 0.22)
                    nchunk += 1
                    if not is_rail and cls in major:
                        offs = [-w * 0.22, w * 0.22] if cls in ('motorway', 'trunk') else [0.0]
                        nd = max(1, int(seg // 16))
                        for off in offs:
                            ox = -math.sin(math.radians(theta)) * off
                            oy = math.cos(math.radians(theta)) * off
                            for q in range(nd):
                                along = (q + 0.5) * (seg / nd)
                                ux, uy = x0 + (x1 - x0) * (along / seg), y0 + (y1 - y0) * (along / seg)
                                add('Road', 'MI_FL_lane', 'Cube', ux + ox, uy + oy, top + 0.015, theta, 3.2, 0.26, 0.03)
                        if cls in ('primary', 'secondary', 'tertiary') and math.hypot(mx, my) < 22000 and not wet:
                            for sign in (-1, 1):
                                ox = -math.sin(math.radians(theta)) * sign * (w * 0.5 + 1.3)
                                oy = math.cos(math.radians(theta)) * sign * (w * 0.5 + 1.3)
                                add('Road', 'MI_FL_sidewalk', 'Cube', mx + ox, my + oy, 0.15, theta, seg + 0.1, 1.8, 0.1)
                    if wet and not is_rail and cls in ('motorway', 'trunk', 'primary') and seg > 25:
                        npier = min(8, max(1, int(seg // 55)))
                        for q in range(npier):
                            along = (q + 0.5) * (seg / npier)
                            ux, uy = x0 + (x1 - x0) * (along / seg), y0 + (y1 - y0) * (along / seg)
                            add('Road', 'MI_FL_concrete', 'Cube', ux, uy, -0.15, theta, 2.4, 2.4, 1.8)
log('roads', nroad, 'chunks', nchunk, 'instances', sum(len(v) for k, v in layers.items() if k[0] == 'Road'))

# 7. Trees and fields.
log('trees')
tree_mats = {'marsh': ['MI_KL_swamp', 'MI_KL_pine', 'MI_KL_green'], 'forest': ['MI_KL_pine', 'MI_KL_swamp', 'MI_KL_green'],
             'fern': ['MI_KL_pine', 'MI_KL_leaf', 'MI_KL_green'], 'upland': ['MI_KL_pine', 'MI_KL_leaf', 'MI_KL_green'],
             'grass': ['MI_KL_leaf', 'MI_KL_green', 'MI_KL_lime'], 'meadow': ['MI_KL_green', 'MI_KL_leaf'],
             'city': ['MI_KL_green', 'MI_KL_leaf'], 'sand': ['MI_KL_green'], 'sand2': ['MI_KL_green'], 'straw': ['MI_KL_green']}
probs = {'marsh': 0.20, 'forest': 0.34, 'fern': 0.28, 'upland': 0.24, 'grass': 0.09, 'meadow': 0.10,
         'city': 0.025, 'sand': 0.035, 'sand2': 0.025, 'straw': 0.02}
ntree = 0
for j in range(NY):
    for i in range(NX):
        if water[j, i] or legacy[j, i]:
            continue
        z = zone[j, i]
        if z not in probs:
            continue
        r = hash01(i * 3.17 + 11, j * 7.31 + 5)
        if r >= probs[z]:
            continue
        x = X0 + (i + 0.15 + 0.7 * hash01(i + 1, j + 2)) * CELL
        y = Y0 + (j + 0.15 + 0.7 * hash01(i + 3, j + 4)) * CELL
        if in_ap(x, y) or in_leg(x, y):
            continue
        h = 7.0 + 6.0 * hash01(i + 5, j + 6)
        w = 4.0 + 3.0 * hash01(i + 7, j + 8)
        mat = tree_mats[z][int(hash01(i + 9, j + 10) * len(tree_mats[z])) % len(tree_mats[z])]
        add('Tree', mat, 'Cone', x, y, -0.06 + h * 0.5, 0.0, w, w, h)
        ntree += 1
        if z in ('forest', 'fern') and hash01(i + 11, j + 12) < 0.35:
            add('Tree', mat, 'Cone', x + 3.0, y - 2.0, -0.06 + h * 0.42, 0.0, w * 0.7, w * 0.7, h * 0.75)
            ntree += 1
log('trees', ntree)
field_mats = ['MI_FL_straw', 'MI_FL_cane', 'MI_FL_meadow', 'MI_KL_yard']
nfield = 0
for j in range(NY):
    for i in range(NX):
        if zone[j, i] != 'straw' or legacy[j, i]:
            continue
        if (i + j) % 2 or hash01(i + 13, j + 14) > 0.55:
            continue
        x = X0 + (i + 0.5) * CELL; y = Y0 + (j + 0.5) * CELL
        if in_ap(x, y) or in_leg(x, y):
            continue
        add('Field', field_mats[(i * 7 + j * 3) % len(field_mats)], 'Cube', x, y, -0.02, 0.0, 86, 86, 0.08)
        nfield += 1
log('fields', nfield)

# 8. Landmarks.
log('landmarks')
def anchor(lat, lon):
    return ll(lon, lat)
def lm_box(lat, lon, dx, dy, w, d, h, mat, theta=0.0, zbase=-0.06, shape='Cube'):
    ax, ay = anchor(lat, lon)
    a = math.radians(theta)
    x = ax + dx * math.cos(a) - dy * math.sin(a)
    y = ay + dx * math.sin(a) + dy * math.cos(a)
    add('Landmark', mat, shape, x, y, zbase + h * 0.5, theta, w, d, h)
def lm_runway(lat, lon, heading, length, width, mat='MI_FL_concrete'):
    theta = 90.0 - heading
    lm_box(lat, lon, 0, 0, length, width, 0.18, mat, theta, -0.02)
    n = max(1, int(length // 70))
    for k in range(n):
        along = (k + 0.5) * (length / n) - length * 0.5
        lm_box(lat, lon, along, 0, 3.5, 0.55, 0.03, 'MI_FL_lane', theta, 0.16)
# Raymond James Stadium.
lm_box(27.9759, -82.50335, 0, 0, 160, 120, 0.12, 'MI_KL_grass')
for dx, dy, w, d in [(0, 95, 230, 18), (0, -95, 230, 18), (115, 0, 18, 190), (-115, 0, 18, 190)]:
    lm_box(27.9759, -82.50335, dx, dy, w, d, 26, 'MI_KL_red')
for dx, dy in [(-105, 85), (105, 85), (-105, -85), (105, -85)]:
    lm_box(27.9759, -82.50335, dx, dy, 8, 8, 42, 'MI_KL_chalk', shape='Cylinder')
lm_box(27.9759, -82.50335, -135, 0, 3.5, 3.5, 34, 'MI_KL_chalk', shape='Cylinder')
lm_box(27.9759, -82.50335, -135, 0, 12, 0.4, 6, 'MI_KL_red')
# Steinbrenner Field.
lm_box(27.9800, -82.5068, 0, 0, 120, 100, 0.12, 'MI_KL_grass')
lm_box(27.9800, -82.5068, 0, 55, 120, 16, 12, 'MI_KL_chalk')
# Downtown Tampa towers.
for lat, lon, w, d, h, mat in [
    (27.9475, -82.4586, 45, 45, 176, 'MI_KL_glass'), (27.9468, -82.4607, 42, 42, 123, 'MI_KL_chalk'),
    (27.9486, -82.4579, 44, 44, 163, 'MI_KL_glass'), (27.9503, -82.4608, 40, 40, 141, 'MI_KL_sky'),
    (27.9460, -82.4626, 38, 38, 122, 'MI_FL_tealglass'), (27.9427, -82.4563, 55, 35, 110, 'MI_KL_cloud'),
    (27.9452, -82.4615, 35, 35, 130, 'MI_FL_highrise')]:
    lm_box(lat, lon, 0, 0, w, d, h, mat)
# Amalie Arena, Convention Center, Aquarium.
lm_box(27.9427, -82.4517, 0, 0, 170, 140, 32, 'MI_KL_chalk')
lm_box(27.9408, -82.4568, 0, 0, 260, 80, 18, 'MI_KL_cloud')
lm_box(27.9418, -82.4513, 0, 0, 80, 60, 14, 'MI_KL_glass')
# University of Tampa Plant Hall and minarets.
lm_box(27.9465, -82.4643, 0, 0, 120, 40, 16, 'MI_KL_clay')
for dx in (-45, -15, 15, 45):
    lm_box(27.9465, -82.4643, dx, 0, 6, 6, 34, 'MI_KL_chalk', shape='Cylinder')
    lm_box(27.9465, -82.4643, dx, 0, 7, 7, 7, 'MI_KL_red', shape='Cone')
# Port Tampa Bay cranes and containers.
for k in range(6):
    lm_box(27.9345, -82.4449, k * 45 - 112, 0, 3, 3, 45, 'MI_KL_orange')
    lm_box(27.9345, -82.4449, k * 45 - 112, 0, 42, 2, 3, 'MI_KL_orange')
for k in range(18):
    lm_box(27.9375, -82.4415, (k % 6) * 14 - 35, (k // 6) * 8 - 8, 12, 3, 3,
           ['MI_KL_red', 'MI_KL_blue', 'MI_KL_teal', 'MI_KL_yellow', 'MI_KL_marine'][k % 5])
# Ybor City.
for k in range(6):
    lm_box(27.9602, -82.4428, k * 28 - 70, 0, 24, 20, 10, ['MI_KL_red', 'MI_KL_clay'][k % 2])
# Peter O. Knight Airport on Davis Islands.
lm_runway(27.9155, -82.4490, 40, 1600, 30)
# Tropicana Field.
lm_box(27.7683, -82.6533, 0, 0, 150, 150, 18, 'MI_KL_cloud', shape='Cylinder')
lm_box(27.7683, -82.6533, 0, 0, 150, 150, 28, 'MI_KL_glass', shape='Cone')
# St. Pete Pier and Dali Museum.
lm_box(27.7735, -82.6318, 170, 0, 340, 14, 1.2, 'MI_KL_wood')
lm_box(27.7735, -82.6318, 330, 0, 30, 24, 12, 'MI_KL_chalk')
lm_box(27.7657, -82.6317, 0, 0, 70, 50, 14, 'MI_KL_glass')
lm_box(27.7657, -82.6317, 0, 0, 30, 30, 20, 'MI_KL_cloud', shape='Cylinder')
# Clearwater Pier 60 and aquarium.
lm_box(27.9785, -82.8310, -110, 0, 220, 12, 1.2, 'MI_KL_wood')
lm_box(27.9785, -82.8310, -210, 0, 24, 20, 10, 'MI_KL_chalk')
lm_box(27.9774, -82.8184, 0, 0, 70, 50, 12, 'MI_KL_cloud')
# Tarpon Springs sponge docks.
lm_box(28.1465, -82.7575, 0, 0, 140, 20, 1.0, 'MI_KL_wood')
for k in range(5):
    lm_box(28.1465, -82.7575, k * 22 - 44, 18, 12, 5, 2.5, 'MI_KL_chalk')
# Plant City station.
lm_box(28.0188, -82.1285, 0, 0, 45, 20, 10, 'MI_KL_red')
lm_box(28.0188, -82.1285, 0, 0, 50, 24, 2, 'MI_KL_chalk')
# Big Bend power station.
for k in range(3):
    lm_box(27.7943, -82.4020, k * 35 - 35, 0, 8, 8, 130, 'MI_KL_chalk', shape='Cylinder')
for k in range(2):
    lm_box(27.7943, -82.4020, k * 100 - 50, 90, 60, 60, 50, 'MI_FL_concrete', shape='Cylinder')
    lm_box(27.7943, -82.4020, k * 100 - 50, 90, 60, 60, 15, 'MI_KL_cloud', shape='Cone')
# MacDill AFB runways and hangars.
lm_runway(27.8493, -82.5211, 40, 3500, 45)
lm_runway(27.8493, -82.5211, 130, 2200, 40)
for k in range(5):
    lm_box(27.8493, -82.5211, k * 55 - 110, -250, 40, 30, 14, 'MI_KL_tin')
# PIE runways and terminal.
lm_runway(27.9102, -82.6874, 180, 2900, 45)
lm_runway(27.9102, -82.6874, 60, 1800, 35)
lm_runway(27.9102, -82.6874, 130, 1800, 35)
lm_box(27.9102, -82.6874, 0, 0, 120, 40, 14, 'MI_KL_cloud')
# USF, Busch Gardens, Fairgrounds, ZooTampa.
for k in range(8):
    lm_box(28.0587, -82.4130, (k % 4) * 90 - 135, (k // 4) * 80 - 40, 55, 45, 18, 'MI_KL_chalk')
for k in range(12):
    a = math.radians(k * 30)
    lm_box(28.0373, -82.4193, 60 * math.cos(a), 35 * math.sin(a), 2.5, 2.5, 10 + 12 * (k % 3), 'MI_KL_orange')
for k in range(3):
    lm_box(28.0355, -82.4165, k * 18 - 18, 0, 8, 8, 22, ['MI_KL_blue', 'MI_KL_yellow', 'MI_KL_red'][k], shape='Cylinder')
for k in range(3):
    lm_box(27.9840, -82.3540, k * 90 - 90, 0, 80, 50, 16, ['MI_KL_chalk', 'MI_KL_tin', 'MI_KL_cloud'][k])
lm_box(28.0128, -82.4660, 0, 0, 500, 350, 0.1, 'MI_KL_grass')
for k in range(10):
    lm_box(28.0128, -82.4660, (k % 5) * 80 - 160, (k // 5) * 100 - 50, 5, 5, 12, 'MI_KL_green', shape='Cone')
log('landmark instances', sum(len(v) for k, v in layers.items() if k[0] == 'Landmark'))

# 9. Ground/water meshes.
log('meshes')
zone_mats = {'city': 'MI_FL_city', 'grass': 'MI_KL_grass', 'sand': 'MI_KL_sand', 'sand2': 'MI_KL_sand2',
             'marsh': 'MI_FL_marsh', 'straw': 'MI_FL_straw', 'upland': 'MI_FL_upland',
             'forest': 'MI_FL_forest', 'fern': 'MI_FL_fern', 'meadow': 'MI_FL_meadow'}
water_mats = {'shoal': ('MI_FL_shoal', -0.30), 'banks': ('MI_FL_banks', -0.48),
              'straits': ('MI_FL_straits', -0.68), 'deep': ('MI_FL_ocean', -1.00)}
mesh_defs = []
def write_mesh(name, material, cells, z):
    verts = []; tris = []
    for i, j in cells:
        xa = X0 + i * CELL; xb = xa + CELL
        ya = Y0 + j * CELL; yb = ya + CELL
        base = len(verts)
        for x, y in ((xa, ya), (xb, ya), (xb, yb), (xa, yb)):
            wx, wy = world(x, y)
            verts.append([round(wx * 100), round(wy * 100), round(z * 100)])
        # World mapping reflects the local frame, so reverse the winding.
        tris.append([base, base + 2, base + 1]); tris.append([base, base + 3, base + 2])
    obj = {'name': name, 'material': mat_path(material), 'verts': verts, 'tris': tris}
    fp = MESH / (name + '.json')
    fp.write_text(json.dumps(obj, separators=(',', ':')), encoding='utf-8')
    mesh_defs.append({'name': name, 'material': mat_path(material), 'file': str(fp.relative_to(ROOT)).replace('\\', '/'),
                      'verts': len(verts), 'tris': len(tris)})
    log('mesh', name, len(verts), len(tris))
for zname, mat in zone_mats.items():
    cells = [(i, j) for j in range(NY) for i in range(NX) if (not water[j, i]) and (not legacy[j, i]) and (not airport[j, i]) and zone[j, i] == zname]
    if cells:
        write_mesh('SM_TB_Ground_' + zname, mat, cells, -0.06)
for wname, (mat, z) in water_mats.items():
    mask = {'shoal': shoal, 'banks': banks, 'straits': straits, 'deep': deep}[wname]
    cells = [(i, j) for j in range(NY) for i in range(NX) if mask[j, i] and (not legacy[j, i]) and (not airport[j, i])]
    if cells:
        write_mesh('SM_TB_Water_' + wname, mat, cells, z)

# 10. QA image and metrics.
log('qa image')
palette = {'city': (185, 180, 150), 'grass': (124, 160, 79), 'marsh': (91, 134, 113), 'sand': (232, 207, 154),
           'sand2': (242, 213, 150), 'straw': (201, 176, 96), 'forest': (55, 116, 78), 'fern': (86, 139, 86),
           'upland': (126, 150, 82), 'meadow': (150, 166, 92)}
water_palette = {'shoal': (109, 213, 207), 'banks': (72, 196, 201), 'straits': (47, 180, 196), 'deep': (30, 159, 181)}
img = Image.new('RGB', (NX, NY), (30, 159, 181))
px = img.load()
for j in range(NY):
    for i in range(NX):
        if legacy[j, i]:
            c = (40, 80, 90)
        elif water[j, i]:
            c = water_palette['shoal' if shoal[j, i] else 'banks' if banks[j, i] else 'straits' if straits[j, i] else 'deep']
        else:
            c = palette.get(zone[j, i], (124, 160, 79))
        px[i, j] = c
# Building dots.
for x, y, w, d, h, body, roof, prio, r in buildings:
    i = int((x - X0) // CELL); j = int((y - Y0) // CELL)
    if 0 <= i < NX and 0 <= j < NY:
        px[i, j] = (70, 62, 52)
img = img.resize((NX * 2, NY * 2), Image.Resampling.NEAREST).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
img.save(ROOT / 'qa_map.png')
# Metrics.
counts = {}
for (group, mat, shape), arr in layers.items():
    counts[f'{group}/{mat}/{shape}'] = len(arr)
total_instances = sum(counts.values())
metrics = {'region': {'lat': [27.69, 28.26], 'lon': [-82.88, -82.12], 'local_x': [X0, X1], 'local_y': [Y0, Y1],
                      'cell_m': CELL, 'nx': NX, 'ny': NY},
           'water_polygons': nwater, 'land_cover_polygons': nlc, 'buildings_raw': nraw,
           'buildings_selected': len(buildings), 'road_segments': nroad, 'road_chunks': nchunk,
           'trees': ntree, 'fields': nfield, 'instances': total_instances, 'layer_counts': counts,
           'mesh_tris': sum(m['tris'] for m in mesh_defs), 'mesh_verts': sum(m['verts'] for m in mesh_defs),
           'airport_reserve_local': AP, 'legacy_world_aabb': LEG}
(ROOT / 'qa_metrics.json').write_text(json.dumps(metrics, indent=1), encoding='utf-8')

# 11. Instance files and manifest.
removed, by_group = filter_layers(layers, AP, LEG)
log('locked filter removed', removed, by_group)
log('write instances')
layer_defs = []
for idx, ((group, mat, shape), arr) in enumerate(sorted(layers.items())):
    short = mat.replace('MI_KL_', '').replace('MI_FL_', '')
    label = f'TB_{group}_{short}_{shape}'
    fp = INST / (label + '.json')
    fp.write_text(json.dumps(arr, separators=(',', ':')), encoding='utf-8')
    layer_defs.append({'label': label, 'group': group, 'mesh': shape, 'material': mat_path(mat),
                       'file': str(fp.relative_to(ROOT)).replace('\\', '/'), 'count': len(arr)})
manifest = {'version': 1, 'generated_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
            'release': REL, 'transform': {'lat0': LAT0, 'lon0': LON0, 'kx': KX, 'ky': KY,
            'local_offset': [144, -505], 'world_cm': [240138, -267080, 70.710678]},
            'region': metrics['region'], 'airport_reserve_local': AP, 'legacy_world_aabb': LEG,
            'meshes': mesh_defs, 'layers': layer_defs,
            'labels': [{'name': n, 'lat': lat, 'lon': lon} for n, lat, lon in towns],
            'counts': {'buildings': len(buildings), 'instances': total_instances, 'trees': ntree,
                       'roads': nroad, 'meshes': len(mesh_defs)}}
(ROOT / 'manifest.json').write_text(json.dumps(manifest, indent=1), encoding='utf-8')
# Compact processed data for the project.
data = Path('Content/ViceVersa/TampaBay/Data')
(data / 'tampa_meta.json').write_text(json.dumps({k: manifest[k] for k in ('version', 'generated_utc', 'release', 'transform', 'region', 'airport_reserve_local', 'legacy_world_aabb', 'counts')}, indent=1), encoding='utf-8')
(data / 'towns.json').write_text(json.dumps(manifest['labels'], indent=1), encoding='utf-8')
(data / 'ATTRIBUTION.md').write_text(
    '# Tampa Bay map data\n\n'
    'Real-world geometry from Overture Maps release ' + REL + ' (CDLA-Permissive-2.0), derived from OpenStreetMap and other sources.\n'
    'OpenStreetMap data is © OpenStreetMap contributors, ODbL: https://www.openstreetmap.org/copyright\n'
    'The existing Tampa International Airport model also uses OpenStreetMap data under ODbL.\n'
    'This map is a stylized paper-craft game map. It is not survey data.\n', encoding='utf-8')
log('DONE', json.dumps({'buildings': len(buildings), 'instances': total_instances, 'trees': ntree,
                        'fields': nfield, 'meshes': len(mesh_defs), 'mesh_tris': metrics['mesh_tris']}))

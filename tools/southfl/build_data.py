"""Build the real 1:1 South Florida paper-map data from Overture Maps.

Region: lat 25.10..27.69, lon -82.90..-79.90.
The 15 x 15 chunk grid is 20 km per chunk. The top edge is local y = -32200,
the south edge of the existing Tampa Bay map.

Outputs (not packaged):
  Saved/SouthFL/out/meshes/*.json       per-chunk ground/water/collision meshes
  Saved/SouthFL/out/instances/*.json    per-chunk HISM instance batches
  Saved/SouthFL/out/chunks/*.json       per-chunk manifest
  Saved/SouthFL/out/manifest.json       global manifest
  Saved/SouthFL/out/qa_map.png          2D check image
  Saved/SouthFL/out/qa_metrics.json     counts and coverage
"""
import duckdb, numpy as np, json, math, os, time, hashlib, shutil
from pathlib import Path
from PIL import Image, ImageDraw
from shapely import wkb
from shapely.geometry import Polygon, MultiPolygon, LineString, MultiLineString, GeometryCollection

T0 = time.time()
REL = '2026-11-18.0'
BASE = f's3://overturemaps-us-west-2/release/{REL}'
LAT0, LON0 = 27.9754694, -82.5332475
KX, KY = 98382.5, 110818.6
CELL = 100.0
SF_X0, SF_Y0 = -40000.0, -332200.0
CHUNK = 20000.0
NCHUNK = 15
X0, Y0 = SF_X0, SF_Y0
X1, Y1 = X0 + NCHUNK * CHUNK, Y0 + NCHUNK * CHUNK
NX = int(round((X1 - X0) / CELL))
NY = int(round((Y1 - Y0) / CELL))
INV = 0.7071067811865476
WX0, WY0 = 2401.38, -2670.80
ROOT = Path('Saved/SouthFL/out')
MESH = ROOT / 'meshes'
INST = ROOT / 'instances'
CHUNKS = ROOT / 'chunks'
for p in (ROOT, MESH, INST, CHUNKS, Path('Content/ViceVersa/SouthFL/Data')):
    p.mkdir(parents=True, exist_ok=True)

def log(*a):
    print(f'[{time.time()-T0:6.1f}s]', *a, flush=True)

def ll(lon, lat):
    return (lon - LON0) * KX + 144.0, (lat - LAT0) * KY - 505.0

def world(x, y):
    return WX0 + (x + y) * INV, WY0 + (x - y) * INV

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

# City centres: name, lat, lon, radius km, label size.
CITIES = [
    ('BRADENTON', 27.4989, -82.5748, 9, 420), ('SARASOTA', 27.3364, -82.5307, 11, 520),
    ('VENICE', 27.0998, -82.4543, 8, 420), ('NORTH PORT', 27.0442, -82.2359, 9, 420),
    ('PORT CHARLOTTE', 26.9762, -82.0906, 9, 420), ('PUNTA GORDA', 26.9298, -82.0454, 6, 380),
    ('CAPE CORAL', 26.5629, -81.9495, 11, 480), ('FORT MYERS', 26.6406, -81.8723, 13, 560),
    ('LEHIGH ACRES', 26.6254, -81.6248, 8, 380), ('BONITA SPRINGS', 26.3398, -81.7787, 8, 400),
    ('ESTERO', 26.4381, -81.8068, 6, 360), ('NAPLES', 26.1423, -81.7948, 11, 520),
    ('MARCO ISLAND', 25.9406, -81.7284, 6, 380), ('IMMOKALEE', 26.4187, -81.4173, 5, 340),
    ('CLEWISTON', 26.7542, -80.9337, 5, 340), ('BELLE GLADE', 26.6845, -80.6676, 5, 340),
    ('PAHOKEE', 26.8203, -80.6653, 4, 320), ('OKEECHOBEE', 27.2439, -80.8298, 6, 380),
    ('ARCADIA', 27.2159, -81.8584, 5, 340), ('SEBRING', 27.4956, -81.4409, 6, 380),
    ('LAKE PLACID', 27.2931, -81.3628, 4, 320), ('MOORE HAVEN', 26.8331, -81.0931, 3, 300),
    ('LABELLE', 26.7617, -81.4384, 4, 320), ('WAUCHULA', 27.5473, -81.8115, 4, 300),
    ('AVON PARK', 27.5959, -81.5062, 4, 300), ('BOWLING GREEN', 27.6380, -81.8240, 3, 280),
    ('ZOLFO SPRINGS', 27.4930, -81.7960, 3, 280), ('SOUTH BAY', 26.6630, -80.7160, 3, 280),
    ('ROYAL PALM BEACH', 26.7080, -80.2300, 6, 360), ('WELLINGTON', 26.6600, -80.2700, 6, 360),
    ('WEST PALM BEACH', 26.7153, -80.0534, 11, 560), ('PALM BEACH', 26.7056, -80.0364, 4, 340),
    ('LAKE WORTH', 26.6159, -80.0564, 6, 380), ('BOYNTON BEACH', 26.5253, -80.0664, 6, 380),
    ('DELRAY BEACH', 26.4615, -80.0728, 6, 400), ('BOCA RATON', 26.3587, -80.0831, 8, 460),
    ('DEERFIELD BEACH', 26.3184, -80.0998, 5, 340), ('POMPANO BEACH', 26.2379, -80.1248, 7, 400),
    ('CORAL SPRINGS', 26.2712, -80.2706, 7, 380), ('FORT LAUDERDALE', 26.1224, -80.1373, 11, 580),
    ('HOLLYWOOD', 26.0112, -80.1495, 8, 460), ('PEMBROKE PINES', 26.0031, -80.2239, 8, 420),
    ('MIRAMAR', 25.9873, -80.2323, 7, 380), ('DAVIE', 26.0765, -80.2521, 6, 360),
    ('PLANTATION', 26.1276, -80.2331, 6, 360), ('SUNRISE', 26.1577, -80.2861, 6, 360),
    ('MIAMI GARDENS', 25.9420, -80.2456, 7, 400), ('NORTH MIAMI', 25.8901, -80.1867, 6, 380),
    ('MIAMI', 25.7617, -80.1918, 13, 700), ('MIAMI BEACH', 25.7907, -80.1300, 6, 480),
    ('HIALEAH', 25.8576, -80.2781, 7, 420), ('CORAL GABLES', 25.7215, -80.2684, 6, 400),
    ('KENDALL', 25.6793, -80.3173, 7, 400), ('DORAL', 25.8195, -80.3553, 6, 380),
    ('HOMESTEAD', 25.4687, -80.4776, 6, 380), ('FLORIDA CITY', 25.4479, -80.4792, 4, 320),
    ('KEY BISCAYNE', 25.6937, -80.1628, 3, 340), ('CUTLER BAY', 25.5783, -80.3377, 5, 340),
    ('PALMETTO BAY', 25.6218, -80.3248, 4, 320), ('PINECREST', 25.6670, -80.3081, 4, 320),
    ('SOUTH MIAMI', 25.7076, -80.2934, 3, 320), ('AVENTURA', 25.9565, -80.1392, 4, 340),
    ('SUNNY ISLES BEACH', 25.9500, -80.1220, 3, 320), ('BAL HARBOUR', 25.8890, -80.1260, 2, 280),
    ('SURFSIDE', 25.8780, -80.1250, 2, 280), ('MIAMI SHORES', 25.8630, -80.1920, 3, 300),
    ('SWEETWATER', 25.7630, -80.3730, 3, 300), ('WESTCHESTER', 25.7470, -80.3350, 3, 300),
    ('RICHMOND WEST', 25.6100, -80.4300, 4, 300), ('PRINCETON', 25.5400, -80.4100, 3, 280),
    ('NARANJA', 25.5200, -80.4200, 3, 280), ('LEISURE CITY', 25.4900, -80.4400, 3, 280),
    ('EVERGLADES CITY', 25.8570, -81.3850, 2, 280), ('CHOKOLOSKEE', 25.8130, -81.3620, 2, 260),
    ('OCHOPEE', 25.9000, -81.3000, 2, 260), ('ANNA MARIA', 27.5310, -82.7330, 3, 300),
    ('LONGBOAT KEY', 27.4120, -82.6590, 3, 300), ('SIESTA KEY', 27.2670, -82.5500, 3, 300),
    ('BOCA GRANDE', 26.7500, -82.2620, 3, 280), ('SANIBEL', 26.4489, -82.0223, 4, 340),
    ('CAPTIVA', 26.5270, -82.1900, 3, 280), ('PINE ISLAND', 26.6000, -82.1200, 4, 300),
    ('MATLACHA', 26.6300, -82.0700, 2, 260), ('FORT MYERS BEACH', 26.4500, -81.9500, 4, 320),
    ('MARCO SHORES', 25.9700, -81.7400, 2, 260), ('TEN THOUSAND ISLANDS', 25.8500, -81.5000, 4, 300),
    ('LAKE OKEECHOBEE', 26.9500, -80.9200, 3, 360), ('EVERGLADES', 25.8500, -80.9500, 4, 360),
    ('BIG CYPRESS', 25.9500, -81.1500, 4, 320), ('TAMIAMI TRAIL', 25.8500, -80.8500, 3, 300),
    ('ALLIGATOR ALLEY', 26.1500, -80.9000, 3, 300),
]
town_xy = [(n, *ll(lon, lat)) for n, lat, lon, r, s in CITIES]

# Landmark labels: name, lat, lon, size.
LANDMARK_LABELS = [
    ('MIAMI INTERNATIONAL (MIA)', 25.7932, -80.2906, 520),
    ('PORTMIAMI', 25.7750, -80.1700, 420),
    ('PORT EVERGLADES', 26.0920, -80.1220, 420),
    ('HARD ROCK STADIUM', 25.9580, -80.2389, 420),
    ('SOUTH BEACH', 25.7830, -80.1340, 460),
    ('DOWNTOWN MIAMI', 25.7720, -80.1920, 460),
    ('BRICKELL', 25.7590, -80.1930, 420),
    ('LITTLE HAVANA', 25.7650, -80.2200, 360),
    ('CORAL GABLES', 25.7215, -80.2684, 360),
    ('KEY BISCAYNE', 25.6937, -80.1628, 380),
    ('HOMESTEAD', 25.4687, -80.4776, 360),
    ('NAPLES PIER', 26.1310, -81.8060, 360),
    ('SANIBEL CAUSEWAY', 26.4650, -82.0000, 340),
    ('LAKE OKEECHOBEE DIKE', 26.9500, -80.9200, 420),
    ('EVERGLADES NATIONAL PARK', 25.3200, -80.8000, 420),
    ('BIG CYPRESS NATIONAL PRESERVE', 25.9500, -81.1500, 380),
    ('TAMIAMI TRAIL', 25.8500, -80.8500, 360),
    ('ALLIGATOR ALLEY', 26.1500, -80.9000, 360),
    ('SHARK VALLEY', 25.7570, -80.7670, 320),
    ('SANIBEL LIGHTHOUSE', 26.4530, -82.0150, 300),
    ('BOCA GRANDE LIGHTHOUSE', 26.7200, -82.2620, 300),
    ('TEN THOUSAND ISLANDS', 25.8500, -81.5000, 340),
    ('BISCAYNE BAY', 25.6500, -80.1800, 360),
    ('ATLANTIC OCEAN', 26.2000, -79.9800, 360),
    ('GULF OF MEXICO', 26.2000, -82.8500, 360),
]

log('connect Overture', REL)
con = duckdb.connect()
con.execute("INSTALL httpfs; LOAD httpfs; INSTALL spatial; LOAD spatial; SET geometry_always_xy=true; SET s3_region='us-west-2';")
BBOX = "bbox.xmin < -79.90 AND bbox.xmax > -82.90 AND bbox.ymin < 27.69 AND bbox.ymax > 25.10"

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

# Grid coordinates and region mask.
yy, xx = np.indices((NY, NX))
xl = X0 + (xx + 0.5) * CELL
yl = Y0 + (yy + 0.5) * CELL
lon_g = (xl - 144.0) / KX + LON0
lat_g = (yl + 505.0) / KY + LAT0
in_region = (lon_g >= -82.90) & (lon_g <= -79.90) & (lat_g >= 25.10) & (lat_g <= 27.69)
water[~in_region] = True
# The Florida Keys beyond Miami are out of scope for this pass. Remove only
# the islands that are not connected to the mainland, so the southern
# mainland coast keeps its natural shape.
keys_region = (lat_g < 25.40) & (lon_g > -80.65)
sx, sy = ll(-80.4776, 25.4687)
si = int((sx - X0) // CELL); sj = int((sy - Y0) // CELL)
if water[sj, si]:
    found = False
    for r in range(1, 25):
        for dj in range(-r, r + 1):
            for di in range(-r, r + 1):
                jj, ii = sj + dj, si + di
                if 0 <= jj < NY and 0 <= ii < NX and not water[jj, ii]:
                    sj, si = jj, ii; found = True; break
            if found: break
        if found: break
visited = np.zeros((NY, NX), dtype=bool)
stack = [(sj, si)]
visited[sj, si] = True
while stack:
    j, i = stack.pop()
    for dj, di in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        jj, ii = j + dj, i + di
        if 0 <= jj < NY and 0 <= ii < NX and not visited[jj, ii] and not water[jj, ii]:
            visited[jj, ii] = True
            stack.append((jj, ii))
keys_land = keys_region & (~water) & (~visited)
water[keys_land] = True
log('keys islands removed cells', int(keys_land.sum()))

# City mask and city factor.
city_mask = np.zeros((NY, NX), dtype=bool)
for name, lat, lon, rkm, _ in CITIES:
    cx, cy = ll(lon, lat)
    r = rkm * 1000.0
    i0 = max(0, int((cx - r - X0) // CELL)); i1 = min(NX, int((cx + r - X0) // CELL) + 1)
    j0 = max(0, int((cy - r - Y0) // CELL)); j1 = min(NY, int((cy + r - Y0) // CELL) + 1)
    if i0 >= i1 or j0 >= j1:
        continue
    sx = X0 + (np.arange(i0, i1) + 0.5) * CELL
    sy = Y0 + (np.arange(j0, j1) + 0.5) * CELL
    dx = sx[None, :] - cx
    dy = sy[:, None] - cy
    city_mask[j0:j1, i0:i1] |= (dx * dx + dy * dy) <= r * r

# 3. Buildings.
log('buildings query')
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

# SQL city boxes to cut the 3M building rows before Python.
city_boxes = []
for name, lat, lon, rkm, _ in CITIES:
    dlat = rkm / 111.0
    dlon = rkm / (111.0 * max(0.2, math.cos(math.radians(lat))))
    city_boxes.append(f"(bbox.xmin < {lon + dlon:.5f} AND bbox.xmax > {lon - dlon:.5f} AND bbox.ymin < {lat + dlat:.5f} AND bbox.ymax > {lat - dlat:.5f})")
city_sql = ' OR '.join(city_boxes)
bld_sql = f"""SELECT bbox.xmin, bbox.xmax, bbox.ymin, bbox.ymax, height, num_floors, class, subtype
    FROM read_parquet('{BASE}/theme=buildings/type=building/*.parquet')
    WHERE {BBOX} AND (({city_sql}) OR height > 20 OR (bbox.xmax-bbox.xmin)*(bbox.ymax-bbox.ymin) > 4e-7)"""
buildings = []
cur = con.execute(bld_sql)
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
        in_city = bool(city_mask[j, i])
        urban = (lc[j, i] == 1)
        if not (in_city or urban or h >= 20 or area >= 2500):
            continue
        if in_city:
            factor = 0.80
        elif urban:
            factor = 0.55
        elif h >= 20 or area >= 2500:
            factor = 0.75
        else:
            factor = 0.10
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
CAP = 420000
if len(buildings) > CAP:
    pri = [b for b in buildings if b[7]]
    rest = [b for b in buildings if not b[7]]
    if len(pri) >= CAP:
        pri.sort(key=lambda b: b[8])
        buildings = pri[:CAP]
    else:
        rest.sort(key=lambda b: b[8])
        buildings = pri + rest[:max(0, CAP - len(pri))]
    log('buildings capped', len(buildings))

# Building density defines the urban ground tint, so rural towns do not get
# artificial circular city patches.
density = np.zeros((NY, NX), dtype=np.uint16)
for x, y, w, d, h, body, roof, prio, r in buildings:
    i = int((x - X0) // CELL); j = int((y - Y0) // CELL)
    if 0 <= i < NX and 0 <= j < NY:
        density[j, i] += 1
city_ground = grow(density >= 3, 1) | ((lc == 1) & (density >= 1))

# 4. Ground zones.
log('zones')
zone = np.full((NY, NX), 'grass', dtype='<U8')
near1 = grow(water, 1) & (~water)
near2 = grow(water, 2) & (~water)
zone[lc == 4] = 'forest'
zone[lc == 5] = 'meadow'
zone[lc == 3] = 'straw'
zone[lc == 2] = 'marsh'
zone[(lc == 6) & near1] = 'sand'
# Sugar cane fields south of Lake Okeechobee.
cane_x0, cane_y0 = ll(-80.95, 26.30)
cane_x1, cane_y1 = ll(-80.35, 26.90)
cane_box = (xl >= cane_x0) & (xl <= cane_x1) & (yl >= cane_y0) & (yl <= cane_y1)
zone[cane_box & (lc == 3)] = 'cane'
# Rural texture in the north and east.
rural = (~water) & (zone == 'grass') & (np.mod(xx * 37 + yy * 17, 11) < 3)
zone[rural] = 'fern'
rural2 = (~water) & (zone == 'grass') & (np.mod(xx * 29 + yy * 41, 13) < 3)
zone[rural2] = 'upland'
# Beaches.
beach = near1 & ((xl < 20000) | (xl > 200000))
zone[beach & ((zone == 'grass') | (zone == 'meadow'))] = 'sand'
zone[beach & city_ground] = 'sand2'
# Urban tint, but keep water, marsh, crop and beach.
zone[city_ground & (~water) & (~np.isin(zone, ['marsh', 'straw', 'cane', 'sand', 'sand2']))] = 'city'
zone[(zone == 'sand') & city_ground] = 'sand2'
# Water layers.
shoal = water & grow(~water, 1)
banks = water & grow(~water, 2) & (~shoal)
straits = water & grow(~water, 4) & (~shoal) & (~banks)
deep = water & (~shoal) & (~banks) & (~straits)
log('zones done; water', int(water.sum()), 'city cells', int(city_mask.sum()))

# 5. Instance layers, tiled by chunk.
chunk_layers = {}
def chunk_of(x, y):
    ix = int((x - SF_X0) // CHUNK)
    iy = int((y - SF_Y0) // CHUNK)
    if 0 <= ix < NCHUNK and 0 <= iy < NCHUNK:
        return ix, iy
    return None

def add(group, mat, shape, x, y, z, theta, sx, sy, sz):
    ck = chunk_of(x, y)
    if ck is None:
        return
    wx, wy = world(x, y)
    key = (group, mat, shape)
    chunk_layers.setdefault(ck, {}).setdefault(key, []).append(
        [round(wx * 100, 1), round(wy * 100, 1), round(z * 100, 1),
         round(45.0 - theta, 2), round(sx, 3), round(sy, 3), round(sz, 3)])

# Buildings.
for x, y, w, d, h, body, roof, prio, r in buildings:
    add('Building', body, 'Cube', x, y, -0.06 + h * 0.5, 0.0, w, d, h)
    add('Building', roof, 'Cube', x, y, -0.06 + h + 0.175, 0.0, w + 0.8, d + 0.8, 0.35)
log('building instances', sum(len(v) for d in chunk_layers.values() for k, v in d.items() if k[0] == 'Building'))

# 6. Roads and rail.
log('roads query')
road_classes = ('motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'residential',
                'unclassified', 'living_street')
major_classes = ('motorway', 'trunk', 'primary', 'secondary', 'tertiary')
minor_classes = ('residential', 'unclassified', 'living_street')
widths = {'motorway': 24.0, 'trunk': 19.0, 'primary': 16.0, 'secondary': 13.0, 'tertiary': 11.0,
          'residential': 8.0, 'unclassified': 8.0, 'living_street': 6.5}
major = set(major_classes)
# Major roads everywhere; minor roads only inside the city boxes.
road_sql = f"""SELECT class, subtype, ST_AsWKB(geometry) FROM read_parquet('{BASE}/theme=transportation/type=segment/*.parquet')
    WHERE {BBOX} AND ((subtype='road' AND class IN {major_classes}) OR (subtype='road' AND class IN {minor_classes} AND ({city_sql})))"""
cur = con.execute(road_sql)
nroad = nchunk = 0
bridge_quads = {}
road_lines = []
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
        w = widths.get(cls, 8.0)
        mat = 'MI_FL_road'
        for line in lines(g):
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
                    if not (X0 <= mx < X1 and Y0 <= my < Y1):
                        continue
                    i = int((mx - X0) // CELL); j = int((my - Y0) // CELL)
                    wet = water[j, i]
                    if cls in minor_classes:
                        if not city_mask[j, i]:
                            continue
                        if hash01(mx, my) > 0.38:
                            continue
                    seg = math.hypot(x1 - x0, y1 - y0)
                    top = 0.92 if wet else 0.16
                    add('Road', mat, 'Cube', mx, my, top - 0.11, theta, seg + 0.15, w, 0.22)
                    nchunk += 1
                    if cls in major_classes:
                        road_lines.append((x0, y0, x1, y1, cls))
                    if not wet and cls in ('motorway', 'trunk', 'primary'):
                        offs = [-w * 0.22, w * 0.22] if cls in ('motorway', 'trunk') else [0.0]
                        nd = max(1, int(seg // 24))
                        for off in offs:
                            ox = -math.sin(math.radians(theta)) * off
                            oy = math.cos(math.radians(theta)) * off
                            for q in range(nd):
                                along = (q + 0.5) * (seg / nd)
                                ux, uy = x0 + (x1 - x0) * (along / seg), y0 + (y1 - y0) * (along / seg)
                                add('Road', 'MI_FL_lane', 'Cube', ux + ox, uy + oy, top + 0.015, theta, 3.2, 0.26, 0.03)
                    if not wet and cls in ('primary', 'secondary') and city_mask[j, i] and hash01(mx + 3, my + 7) < 0.35:
                        for sign in (-1, 1):
                            ox = -math.sin(math.radians(theta)) * sign * (w * 0.5 + 1.3)
                            oy = math.cos(math.radians(theta)) * sign * (w * 0.5 + 1.3)
                            add('Road', 'MI_FL_sidewalk', 'Cube', mx + ox, my + oy, 0.15, theta, seg + 0.1, 1.8, 0.1)
                    if wet and cls in ('motorway', 'trunk', 'primary', 'secondary', 'tertiary') and seg > 25:
                        npier = min(8, max(1, int(seg // 55)))
                        for q in range(npier):
                            along = (q + 0.5) * (seg / npier)
                            ux, uy = x0 + (x1 - x0) * (along / seg), y0 + (y1 - y0) * (along / seg)
                            add('Road', 'MI_FL_concrete', 'Cube', ux, uy, -0.15, theta, 2.4, 2.4, 1.8)
                    if wet:
                        ck = chunk_of(mx, my)
                        if ck is not None:
                            bridge_quads.setdefault(ck, []).append((x0, y0, x1, y1, w + 1.5))
log('roads', nroad, 'chunks', nchunk, 'instances', sum(len(v) for d in chunk_layers.values() for k, v in d.items() if k[0] == 'Road'))

# 7. Trees, palms and fields.
log('trees')
tree_mats = {'marsh': ['MI_FL_swamp', 'MI_KL_pine', 'MI_KL_green'], 'forest': ['MI_KL_pine', 'MI_FL_swamp', 'MI_KL_green'],
             'fern': ['MI_KL_pine', 'MI_KL_leaf', 'MI_KL_green'], 'upland': ['MI_KL_pine', 'MI_KL_leaf', 'MI_KL_green'],
             'grass': ['MI_KL_leaf', 'MI_KL_green', 'MI_KL_lime'], 'meadow': ['MI_KL_green', 'MI_KL_leaf'],
             'city': ['MI_KL_green', 'MI_KL_leaf'], 'sand': ['MI_KL_green'], 'sand2': ['MI_KL_green'],
             'straw': ['MI_KL_green'], 'cane': ['MI_KL_green']}
probs = {'marsh': 0.055, 'forest': 0.16, 'fern': 0.12, 'upland': 0.10, 'grass': 0.04, 'meadow': 0.05,
         'city': 0.015, 'sand': 0.02, 'sand2': 0.015, 'straw': 0.01, 'cane': 0.01}
ntree = 0
for j in range(NY):
    for i in range(NX):
        if water[j, i]:
            continue
        z = zone[j, i]
        if z not in probs:
            continue
        r = hash01(i * 3.17 + 11, j * 7.31 + 5)
        if r >= probs[z]:
            continue
        x = X0 + (i + 0.15 + 0.7 * hash01(i + 1, j + 2)) * CELL
        y = Y0 + (j + 0.15 + 0.7 * hash01(i + 3, j + 4)) * CELL
        h = 7.0 + 6.0 * hash01(i + 5, j + 6)
        w = 4.0 + 3.0 * hash01(i + 7, j + 8)
        mat = tree_mats[z][int(hash01(i + 9, j + 10) * len(tree_mats[z])) % len(tree_mats[z])]
        add('Tree', mat, 'Cone', x, y, -0.06 + h * 0.5, 0.0, w, w, h)
        ntree += 1
        if z in ('forest', 'fern') and hash01(i + 11, j + 12) < 0.35:
            add('Tree', mat, 'Cone', x + 3.0, y - 2.0, -0.06 + h * 0.42, 0.0, w * 0.7, w * 0.7, h * 0.75)
            ntree += 1
log('trees', ntree)

# Paper palms on the coast.
npalm = 0
palm_mats = ['MI_KL_green', 'MI_KL_leaf', 'MI_KL_lime']
for j in range(NY):
    for i in range(NX):
        if water[j, i] or not near2[j, i]:
            continue
        z = zone[j, i]
        if z not in ('city', 'sand', 'sand2', 'grass', 'meadow'):
            continue
        if hash01(i * 5.3 + 17, j * 9.1 + 23) > 0.055:
            continue
        x = X0 + (i + 0.2 + 0.6 * hash01(i + 21, j + 22)) * CELL
        y = Y0 + (j + 0.2 + 0.6 * hash01(i + 23, j + 24)) * CELL
        h = 8.0 + 5.0 * hash01(i + 25, j + 26)
        add('Tree', 'MI_KL_bark', 'Cylinder', x, y, -0.06 + h * 0.5, 0.0, 0.55, 0.55, h)
        for k in range(2):
            yaw = 360.0 * hash01(i + 27 + k, j + 28 + k)
            mat = palm_mats[int(hash01(i + 29 + k, j + 30 + k) * len(palm_mats)) % len(palm_mats)]
            add('Tree', mat, 'Fan', x, y, -0.06 + h + 0.15, yaw, 7.0, 7.0, 7.0)
        npalm += 1
log('palms', npalm)

field_mats = ['MI_FL_straw', 'MI_FL_cane', 'MI_FL_meadow', 'MI_KL_yard']
nfield = 0
for j in range(NY):
    for i in range(NX):
        z = zone[j, i]
        if z not in ('straw', 'cane'):
            continue
        if z == 'straw' and hash01(i + 13, j + 14) > 0.25:
            continue
        if z == 'cane' and hash01(i + 13, j + 14) > 0.45:
            continue
        x = X0 + (i + 0.5) * CELL; y = Y0 + (j + 0.5) * CELL
        if z == 'cane':
            mat = 'MI_FL_cane'
        else:
            mat = field_mats[(i * 7 + j * 3) % len(field_mats)]
        add('Field', mat, 'Cube', x, y, -0.02, 0.0, 86, 86, 0.08)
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
def lm_line(lat0, lon0, lat1, lon1, w, h, mat, zbase=-0.06, step=120.0):
    x0, y0 = ll(lon0, lat0); x1, y1 = ll(lon1, lat1)
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy)
    if L < 1:
        return
    theta = math.degrees(math.atan2(dy, dx))
    n = max(1, int(math.ceil(L / step)))
    for k in range(n):
        t = (k + 0.5) / n
        mx, my = x0 + dx * t, y0 + dy * t
        add('Landmark', mat, 'Cube', mx, my, zbase + h * 0.5, theta, L / n + 0.5, w, h)

# MIA airport apron, four runways, U-shaped terminal, concourses D-J, jets.
lm_box(25.7932, -80.2906, 0, 0, 4700, 3600, 0.06, 'MI_FL_concrete', 0.0, -0.06)
# Runways: 8L/26R, 8R/26L, 9/27, 13/31 (current FAA 12/30).
lm_runway(25.80344, -80.28849, 87.0, 2621.0, 46.0)
lm_runway(25.80136, -80.28548, 87.0, 3202.0, 61.0)
lm_runway(25.78690, -80.29505, 87.0, 3967.0, 46.0)
lm_runway(25.79295, -80.28990, 119.0, 2851.0, 46.0)
# U-shaped terminal: north arm (D), south arm (H/J), east base (E/F/G).
lm_box(25.8000, -80.2760, 0, 0, 1700, 26, 20, 'MI_KL_cloud')
lm_box(25.7860, -80.2760, 0, 0, 1700, 26, 20, 'MI_KL_cloud')
lm_box(25.7930, -80.2670, 0, 0, 30, 1550, 24, 'MI_KL_chalk')
# Concourse fingers.
for lat in (25.7900, 25.7930, 25.7960):
    lm_box(lat, -80.2695, 0, 0, 500, 14, 15, 'MI_KL_cloud')
for lat in (25.7870, 25.7890):
    lm_box(lat, -80.2695, 0, 0, 500, 14, 15, 'MI_KL_cloud')
# Terminal roofs and hotel.
lm_box(25.7930, -80.2670, 0, 0, 42, 220, 34, 'MI_KL_glass')
lm_box(25.7930, -80.2670, 0, 0, 24, 120, 46, 'MI_KL_chalk')
# Jets around the concourses.
for k in range(14):
    lat = 25.7845 + (k % 7) * 0.0030
    lon = -80.2850 - (k // 7) * 0.0080
    lm_box(lat, lon, 0, 0, 32, 3.2, 3.2, 'MI_KL_cloud', 0.0, 0.9, 'Cube')
    lm_box(lat, lon, 0, 0, 30, 26, 0.8, 'MI_KL_chalk', 0.0, 2.0)
    lm_box(lat, lon, 0, 0, 8, 8, 5.0, 'MI_KL_red', 0.0, 2.4, 'Cone')
# MIA ground access roads and parking garages.
lm_box(25.7930, -80.2600, 0, 0, 140, 520, 22, 'MI_FL_concrete')
lm_box(25.7930, -80.2600, 0, 0, 110, 480, 26, 'MI_KL_cloud')

# Hard Rock Stadium.
lm_box(25.9580, -80.2389, 0, 0, 220, 170, 0.12, 'MI_KL_grass')
for dx, dy, w, d in [(0, 105, 260, 22), (0, -105, 260, 22), (125, 0, 22, 210), (-125, 0, 22, 210)]:
    lm_box(25.9580, -80.2389, dx, dy, w, d, 28, 'MI_KL_cloud')
for dx, dy in [(-115, 95), (115, 95), (-115, -95), (115, -95)]:
    lm_box(25.9580, -80.2389, dx, dy, 10, 10, 46, 'MI_KL_chalk', shape='Cylinder')
lm_box(25.9580, -80.2389, 0, 0, 240, 190, 4, 'MI_KL_glass', zbase=28)

# PortMiami: cranes, containers, cruise terminals and ships.
for k in range(8):
    lm_box(25.7750, -80.1720, k * 55 - 190, 0, 4, 4, 52, 'MI_KL_orange')
    lm_box(25.7750, -80.1720, k * 55 - 190, 0, 48, 3, 4, 'MI_KL_orange')
for k in range(36):
    lm_box(25.7790, -80.1680, (k % 9) * 16 - 64, (k // 9) * 9 - 14, 14, 4, 4,
           ['MI_KL_red', 'MI_KL_blue', 'MI_KL_teal', 'MI_KL_yellow', 'MI_KL_marine'][k % 5])
lm_box(25.7720, -80.1700, 0, 0, 420, 40, 18, 'MI_KL_cloud')
lm_box(25.7680, -80.1700, 0, 0, 360, 34, 16, 'MI_KL_chalk')
for k in range(2):
    lm_box(25.7660 - k * 0.006, -80.1600, 0, 0, 260, 34, 26, 'MI_KL_cloud')
    lm_box(25.7660 - k * 0.006, -80.1600, 0, 0, 30, 24, 14, 'MI_KL_red', zbase=26)
# Port Everglades.
for k in range(6):
    lm_box(26.0920, -80.1220, k * 55 - 140, 0, 4, 4, 48, 'MI_KL_orange')
    lm_box(26.0920, -80.1220, k * 55 - 140, 0, 44, 3, 4, 'MI_KL_orange')
for k in range(24):
    lm_box(26.0960, -80.1180, (k % 8) * 16 - 56, (k // 8) * 9 - 10, 14, 4, 4,
           ['MI_KL_red', 'MI_KL_blue', 'MI_KL_teal', 'MI_KL_yellow', 'MI_KL_marine'][k % 5])
lm_box(26.0880, -80.1200, 0, 0, 360, 36, 18, 'MI_KL_cloud')
lm_box(26.0840, -80.1200, 0, 0, 280, 32, 22, 'MI_KL_chalk')

# Downtown Miami / Brickell skyline.
miami_towers = [
    (25.7720, -80.1910, 48, 48, 210, 'MI_KL_glass'), (25.7700, -80.1930, 44, 44, 180, 'MI_FL_tealglass'),
    (25.7680, -80.1900, 42, 42, 160, 'MI_KL_chalk'), (25.7660, -80.1920, 40, 40, 150, 'MI_KL_sky'),
    (25.7640, -80.1940, 38, 38, 140, 'MI_FL_highrise'), (25.7620, -80.1960, 36, 36, 130, 'MI_KL_glass'),
    (25.7600, -80.1940, 34, 34, 120, 'MI_KL_cloud'), (25.7580, -80.1920, 34, 34, 110, 'MI_FL_tealglass'),
    (25.7740, -80.1880, 40, 40, 170, 'MI_KL_marine'), (25.7760, -80.1860, 38, 38, 150, 'MI_KL_mint'),
    (25.7780, -80.1840, 36, 36, 130, 'MI_KL_glass'), (25.7800, -80.1820, 34, 34, 120, 'MI_KL_chalk'),
    (25.7560, -80.1900, 32, 32, 100, 'MI_KL_sky'), (25.7540, -80.1880, 32, 32, 95, 'MI_FL_highrise'),
    (25.7520, -80.1860, 30, 30, 90, 'MI_KL_glass'), (25.7500, -80.1840, 30, 30, 85, 'MI_KL_cloud'),
]
for lat, lon, w, d, h, mat in miami_towers:
    lm_box(lat, lon, 0, 0, w, d, h, mat)
# South Beach art deco strip along Ocean Drive.
deco_mats = ['MI_KL_peach', 'MI_KL_mint', 'MI_KL_sky', 'MI_KL_rose', 'MI_KL_yellow', 'MI_KL_lilac', 'MI_KL_cloud']
for k in range(18):
    lat = 25.7800 + k * 0.00055
    lon = -80.1300 - k * 0.00008
    lm_box(lat, lon, 0, 0, 26, 18, 9 + (k % 4) * 2.5, deco_mats[k % len(deco_mats)])
    lm_box(lat, lon, 0, 0, 28, 20, 1.2, 'MI_KL_chalk', zbase=9 + (k % 4) * 2.5)
# South Beach pier.
lm_box(25.7900, -80.1300, -180, 0, 360, 12, 1.2, 'MI_KL_wood')
lm_box(25.7900, -80.1300, -340, 0, 26, 22, 10, 'MI_KL_chalk')
# Key Biscayne lighthouse and park.
lm_box(25.6937, -80.1628, 0, 0, 10, 10, 38, 'MI_KL_chalk', shape='Cylinder')
lm_box(25.6937, -80.1628, 0, 0, 12, 12, 8, 'MI_KL_red', zbase=38, shape='Cone')
lm_box(25.6937, -80.1628, 0, 0, 180, 120, 0.1, 'MI_KL_grass')
# Naples Pier.
lm_box(26.1310, -81.8060, -170, 0, 340, 12, 1.2, 'MI_KL_wood')
lm_box(26.1310, -81.8060, -330, 0, 26, 22, 10, 'MI_KL_chalk')
# Sanibel lighthouse.
lm_box(26.4530, -82.0150, 0, 0, 10, 10, 36, 'MI_KL_chalk', shape='Cylinder')
lm_box(26.4530, -82.0150, 0, 0, 12, 12, 8, 'MI_KL_red', zbase=36, shape='Cone')
# Boca Grande lighthouse.
lm_box(26.7200, -82.2620, 0, 0, 10, 10, 34, 'MI_KL_chalk', shape='Cylinder')
lm_box(26.7200, -82.2620, 0, 0, 12, 12, 8, 'MI_KL_red', zbase=34, shape='Cone')
# Sanibel Causeway bridge and piers.
lm_line(26.4750, -81.9950, 26.4530, -82.0250, 14, 1.0, 'MI_FL_concrete', zbase=0.4, step=90.0)
for k in range(10):
    t = (k + 0.5) / 10
    lat = 26.4750 + (26.4530 - 26.4750) * t
    lon = -81.9950 + (-82.0250 + 81.9950) * t
    lm_box(lat, lon, 0, 0, 3.0, 3.0, 2.4, 'MI_FL_concrete', shape='Cylinder')
# Lake Okeechobee dike ring.
lake_lat, lake_lon = 26.9500, -80.9200
ring_rx = 0.275 * KX
ring_ry = 0.245 * KY
ring_len = 2 * math.pi * math.sqrt((ring_rx * ring_rx + ring_ry * ring_ry) * 0.5) / 120 * 1.08
for k in range(120):
    a = 2 * math.pi * k / 120
    lat = lake_lat + 0.245 * math.sin(a)
    lon = lake_lon + 0.275 * math.cos(a)
    x, y = ll(lon, lat)
    theta = math.degrees(math.atan2(ring_ry * math.cos(a), -ring_rx * math.sin(a)))
    add('Landmark', 'MI_FL_concrete', 'Cube', x, y, -0.06 + 1.1, theta, ring_len, 8, 2.2)
# Shark Valley observation tower and boardwalk.
lm_box(25.7570, -80.7670, 0, 0, 16, 16, 26, 'MI_KL_chalk', shape='Cylinder')
lm_box(25.7570, -80.7670, 0, 0, 20, 20, 6, 'MI_KL_cloud', zbase=26)
lm_box(25.7570, -80.7670, 0, 0, 180, 8, 1.0, 'MI_KL_wood')
# Gulf Coast downtown towers.
for lat, lon, w, d, h, mat in [
    (27.3364, -82.5400, 36, 36, 110, 'MI_KL_glass'), (27.3350, -82.5420, 32, 32, 90, 'MI_KL_chalk'),
    (27.3340, -82.5380, 30, 30, 80, 'MI_FL_tealglass'), (27.3375, -82.5360, 30, 30, 75, 'MI_KL_cloud'),
    (26.6420, -81.8720, 34, 34, 95, 'MI_KL_glass'), (26.6400, -81.8750, 30, 30, 80, 'MI_KL_chalk'),
    (26.6380, -81.8700, 28, 28, 70, 'MI_FL_tealglass'), (26.1450, -81.7950, 30, 30, 85, 'MI_KL_glass'),
    (26.1430, -81.7970, 28, 28, 70, 'MI_KL_chalk'), (27.4980, -82.5750, 30, 30, 80, 'MI_KL_glass'),
    (27.1000, -82.4550, 26, 26, 60, 'MI_KL_chalk'), (26.9760, -82.0900, 26, 26, 60, 'MI_KL_glass'),
    (25.9406, -81.7284, 34, 34, 95, 'MI_KL_cloud'), (25.9420, -81.7300, 32, 32, 85, 'MI_KL_glass'),
    (25.9435, -81.7260, 30, 30, 75, 'MI_KL_chalk'),
]:
    lm_box(lat, lon, 0, 0, w, d, h, mat)
# Sarasota Van Wezel and Ringling.
lm_box(27.3350, -82.5480, 0, 0, 70, 50, 16, 'MI_KL_cloud', shape='Cylinder')
lm_box(27.3350, -82.5480, 0, 0, 60, 40, 10, 'MI_KL_rose', zbase=16, shape='Cone')
lm_box(27.3830, -82.5580, 0, 0, 90, 50, 14, 'MI_KL_peach')
# Edison/Ford winter estates in Fort Myers.
lm_box(26.6340, -81.8780, 0, 0, 50, 30, 10, 'MI_KL_cloud')
lm_box(26.6320, -81.8760, 0, 0, 40, 26, 9, 'MI_KL_mint')
# Venice pier.
lm_box(27.0998, -82.4600, -160, 0, 320, 10, 1.0, 'MI_KL_wood')
# Causeway bridge piers (Rickenbacker, MacArthur, Venetian, Julia Tuttle).
for lat0, lon0, lat1, lon1 in [
    (25.7350, -80.1800, 25.6937, -80.1628), (25.7900, -80.1850, 25.7900, -80.1320),
    (25.8050, -80.1800, 25.8000, -80.1400), (25.8150, -80.1850, 25.8100, -80.1400),
]:
    lm_line(lat0, lon0, lat1, lon1, 12, 0.9, 'MI_FL_concrete', zbase=0.35, step=110.0)
    x0, y0 = ll(lon0, lat0); x1, y1 = ll(lon1, lat1)
    L = math.hypot(x1 - x0, y1 - y0)
    n = max(1, int(L // 90))
    for k in range(n):
        t = (k + 0.5) / n
        lat = lat0 + (lat1 - lat0) * t
        lon = lon0 + (lon1 - lon0) * t
        lm_box(lat, lon, 0, 0, 3.0, 3.0, 2.2, 'MI_FL_concrete', shape='Cylinder')
log('landmark instances', sum(len(v) for d in chunk_layers.values() for k, v in d.items() if k[0] == 'Landmark'))

# 9. Per-chunk ground/water/collision meshes.
log('meshes')
zone_mats = {'city': 'MI_FL_city', 'grass': 'MI_KL_grass', 'sand': 'MI_KL_sand', 'sand2': 'MI_KL_sand2',
             'marsh': 'MI_FL_marsh', 'straw': 'MI_FL_straw', 'cane': 'MI_FL_cane', 'upland': 'MI_FL_upland',
             'forest': 'MI_FL_forest', 'fern': 'MI_FL_fern', 'meadow': 'MI_FL_meadow'}
water_mats = {'shoal': ('MI_FL_shoal', -0.30), 'banks': ('MI_FL_banks', -0.48),
              'straits': ('MI_FL_straits', -0.68), 'deep': ('MI_FL_ocean', -1.00)}
chunk_meshes = {}
mesh_count = 0
mesh_tris_total = 0
mesh_verts_total = 0

def write_mesh(ck, suffix, material, cells, z, collision='NoCollision'):
    global mesh_count, mesh_tris_total, mesh_verts_total
    ix, iy = ck
    name = f'SM_SF_{ix:02d}_{iy:02d}_{suffix}'
    verts = []; tris = []
    for i, j in cells:
        xa = X0 + i * CELL; xb = xa + CELL
        ya = Y0 + j * CELL; yb = ya + CELL
        base = len(verts)
        for x, y in ((xa, ya), (xb, ya), (xb, yb), (xa, yb)):
            wx, wy = world(x, y)
            verts.append([round(wx * 100), round(wy * 100), round(z * 100)])
        # Unreal complex collision is one-sided: wind terrain triangles upward (counter-clockwise
        # seen from above) so a character falling from above hits the ground, not the underside.
        tris.append([base, base + 1, base + 2]); tris.append([base, base + 2, base + 3])
    obj = {'name': name, 'material': mat_path(material), 'verts': verts, 'tris': tris}
    fp = MESH / (name + '.json')
    fp.write_text(json.dumps(obj, separators=(',', ':')), encoding='utf-8')
    chunk_meshes.setdefault(ck, []).append({'name': name, 'material': mat_path(material),
        'file': str(fp.relative_to(ROOT)).replace('\\', '/'), 'verts': len(verts), 'tris': len(tris),
        'collision': collision})
    mesh_count += 1; mesh_tris_total += len(tris); mesh_verts_total += len(verts)

def write_collision_mesh(ck, quads):
    global mesh_count, mesh_tris_total, mesh_verts_total
    ix, iy = ck
    name = f'SM_SF_{ix:02d}_{iy:02d}_collision'
    verts = []; tris = []
    for x0, y0, x1, y1, w in quads:
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy)
        if L < 0.5:
            continue
        nx, ny = -dy / L * w * 0.5, dx / L * w * 0.5
        base = len(verts)
        for x, y in ((x0 + nx, y0 + ny), (x1 + nx, y1 + ny), (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)):
            wx, wy = world(x, y)
            verts.append([round(wx * 100), round(wy * 100), round(0.92 * 100)])
        tris.append([base, base + 2, base + 1]); tris.append([base, base + 3, base + 2])
    if not tris:
        return
    obj = {'name': name, 'material': mat_path('MI_FL_concrete'), 'verts': verts, 'tris': tris}
    fp = MESH / (name + '.json')
    fp.write_text(json.dumps(obj, separators=(',', ':')), encoding='utf-8')
    chunk_meshes.setdefault(ck, []).append({'name': name, 'material': mat_path('MI_FL_concrete'),
        'file': str(fp.relative_to(ROOT)).replace('\\', '/'), 'verts': len(verts), 'tris': len(tris),
        'collision': 'BlockAll'})
    mesh_count += 1; mesh_tris_total += len(tris); mesh_verts_total += len(verts)

for iy in range(NCHUNK):
    for ix in range(NCHUNK):
        ck = (ix, iy)
        i0 = ix * 200; i1 = i0 + 200
        j0 = iy * 200; j1 = j0 + 200
        wsub = water[j0:j1, i0:i1]
        zsub = zone[j0:j1, i0:i1]
        for zname, mat in zone_mats.items():
            mask = (~wsub) & (zsub == zname)
            if not mask.any():
                continue
            jj, ii = np.nonzero(mask)
            cells = [(i0 + int(i), j0 + int(j)) for i, j in zip(ii, jj)]
            write_mesh(ck, 'ground_' + zname, mat, cells, -0.06, 'BlockAll')
        for wname, (mat, z) in water_mats.items():
            mask = {'shoal': shoal, 'banks': banks, 'straits': straits, 'deep': deep}[wname][j0:j1, i0:i1]
            if not mask.any():
                continue
            jj, ii = np.nonzero(mask)
            cells = [(i0 + int(i), j0 + int(j)) for i, j in zip(ii, jj)]
            write_mesh(ck, 'water_' + wname, mat, cells, z, 'NoCollision')
        if ck in bridge_quads:
            write_collision_mesh(ck, bridge_quads[ck])
log('meshes', mesh_count, 'tris', mesh_tris_total, 'verts', mesh_verts_total)

# 10. Labels per chunk.
chunk_labels = {}
seen_labels = set()
def add_label(name, lat, lon, size):
    if name in seen_labels:
        return
    seen_labels.add(name)
    x, y = ll(lon, lat)
    ck = chunk_of(x, y)
    if ck is None:
        return
    chunk_labels.setdefault(ck, []).append({'name': name, 'lat': lat, 'lon': lon, 'size': size})
for name, lat, lon, r, size in CITIES:
    add_label(name, lat, lon, size)
for name, lat, lon, size in LANDMARK_LABELS:
    add_label(name, lat, lon, size)

# 11. Write per-chunk manifests and instance files.
log('write chunks')
chunk_defs = []
total_instances = 0
for iy in range(NCHUNK):
    for ix in range(NCHUNK):
        ck = (ix, iy)
        layers = chunk_layers.get(ck, {})
        layer_defs = []
        for (group, mat, shape), arr in sorted(layers.items()):
            short = mat.replace('MI_KL_', '').replace('MI_FL_', '')
            label = f'SF_{ix:02d}_{iy:02d}_{group}_{short}_{shape}'
            fp = INST / (label + '.json')
            fp.write_text(json.dumps(arr, separators=(',', ':')), encoding='utf-8')
            layer_defs.append({'label': label, 'group': group, 'mesh': shape, 'material': mat_path(mat),
                               'file': str(fp.relative_to(ROOT)).replace('\\', '/'), 'count': len(arr)})
            total_instances += len(arr)
        cdef = {'name': f'SF_{ix:02d}_{iy:02d}', 'ix': ix, 'iy': iy,
                'bounds_local': [SF_X0 + ix * CHUNK, SF_Y0 + iy * CHUNK, SF_X0 + (ix + 1) * CHUNK, SF_Y0 + (iy + 1) * CHUNK],
                'meshes': chunk_meshes.get(ck, []), 'layers': layer_defs,
                'labels': chunk_labels.get(ck, [])}
        (CHUNKS / (cdef['name'] + '.json')).write_text(json.dumps(cdef, separators=(',', ':')), encoding='utf-8')
        chunk_defs.append({'name': cdef['name'], 'ix': ix, 'iy': iy,
                           'meshes': len(cdef['meshes']), 'layers': len(layer_defs),
                           'instances': sum(l['count'] for l in layer_defs),
                           'labels': len(cdef['labels'])})
log('chunks written', len(chunk_defs), 'instances', total_instances)

# 12. QA image and metrics.
log('qa image')
palette = {'city': (185, 180, 150), 'grass': (124, 160, 79), 'marsh': (91, 134, 113), 'sand': (232, 207, 154),
           'sand2': (242, 213, 150), 'straw': (201, 176, 96), 'cane': (196, 184, 92), 'forest': (55, 116, 78),
           'fern': (86, 139, 86), 'upland': (126, 150, 82), 'meadow': (150, 166, 92)}
water_palette = {'shoal': (109, 213, 207), 'banks': (72, 196, 201), 'straits': (47, 180, 196), 'deep': (30, 159, 181)}
img = Image.new('RGB', (NX, NY), (30, 159, 181))
px = img.load()
for j in range(NY):
    for i in range(NX):
        if water[j, i]:
            c = water_palette['shoal' if shoal[j, i] else 'banks' if banks[j, i] else 'straits' if straits[j, i] else 'deep']
        else:
            c = palette.get(zone[j, i], (124, 160, 79))
        px[i, j] = c
# Major road lines.
qa_draw = ImageDraw.Draw(img)
for x0, y0, x1, y1, cls in road_lines:
    p0 = ((x0 - X0) / CELL, (y0 - Y0) / CELL)
    p1 = ((x1 - X0) / CELL, (y1 - Y0) / CELL)
    qa_draw.line([p0, p1], fill=(90, 84, 72), width=1)
# Building dots.
for x, y, w, d, h, body, roof, prio, r in buildings:
    i = int((x - X0) // CELL); j = int((y - Y0) // CELL)
    if 0 <= i < NX and 0 <= j < NY:
        px[i, j] = (70, 62, 52)
img = img.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
img.save(ROOT / 'qa_map.png')
# Metrics.
counts = {}
for d in chunk_layers.values():
    for (group, mat, shape), arr in d.items():
        k = f'{group}/{mat}/{shape}'
        counts[k] = counts.get(k, 0) + len(arr)
metrics = {'region': {'lat': [25.10, 27.69], 'lon': [-82.90, -79.90], 'local_x': [X0, X1], 'local_y': [Y0, Y1],
                      'cell_m': CELL, 'nx': NX, 'ny': NY, 'chunk_m': CHUNK, 'chunks': [NCHUNK, NCHUNK]},
           'water_polygons': nwater, 'land_cover_polygons': nlc, 'buildings_raw': nraw,
           'buildings_selected': len(buildings), 'road_segments': nroad, 'road_chunks': nchunk,
           'trees': ntree, 'palms': npalm, 'fields': nfield,
           'landmarks': sum(len(v) for d in chunk_layers.values() for k, v in d.items() if k[0] == 'Landmark'),
           'instances': total_instances, 'layer_counts': counts,
           'mesh_count': mesh_count, 'mesh_tris': mesh_tris_total, 'mesh_verts': mesh_verts_total,
           'chunks_with_content': sum(1 for c in chunk_defs if c['instances'] or c['meshes'])}
(ROOT / 'qa_metrics.json').write_text(json.dumps(metrics, indent=1), encoding='utf-8')

# 13. Global manifest and attribution.
manifest = {'version': 1, 'generated_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
            'release': REL, 'transform': {'lat0': LAT0, 'lon0': LON0, 'kx': KX, 'ky': KY,
            'local_offset': [144, -505], 'world_cm': [240138, -267080, 70.710678]},
            'region': metrics['region'], 'chunks': chunk_defs,
            'labels': [{'name': n, 'lat': lat, 'lon': lon, 'size': s} for n, lat, lon, r, s in CITIES] +
                      [{'name': n, 'lat': lat, 'lon': lon, 'size': s} for n, lat, lon, s in LANDMARK_LABELS],
            'counts': {'buildings': len(buildings), 'instances': total_instances, 'trees': ntree,
                       'palms': npalm, 'fields': nfield, 'roads': nroad, 'meshes': mesh_count,
                       'chunks': len(chunk_defs)}}
(ROOT / 'manifest.json').write_text(json.dumps(manifest, indent=1), encoding='utf-8')
data = Path('Content/ViceVersa/SouthFL/Data')
data.mkdir(parents=True, exist_ok=True)
# Keep JSON out of Content/ so the editor does not auto-import it as a DataTable.
(ROOT / 'southfl_meta.json').write_text(json.dumps({k: manifest[k] for k in ('version', 'generated_utc', 'release', 'transform', 'region', 'counts')}, indent=1), encoding='utf-8')
(ROOT / 'towns.json').write_text(json.dumps(manifest['labels'], indent=1), encoding='utf-8')
(data / 'ATTRIBUTION.md').write_text(
    '# South Florida map data\n\n'
    'Real-world geometry from Overture Maps release ' + REL + ' (CDLA-Permissive-2.0), derived from OpenStreetMap and other sources.\n'
    'OpenStreetMap data is © OpenStreetMap contributors, ODbL: https://www.openstreetmap.org/copyright\n'
    'Runway and terminal layout references: FAA/airnav KMIA data and public MIA terminal maps.\n'
    'This map is a stylized paper-craft game map. It is not survey data.\n', encoding='utf-8')
log('DONE', json.dumps({'buildings': len(buildings), 'instances': total_instances, 'trees': ntree,
                        'palms': npalm, 'fields': nfield, 'meshes': mesh_count, 'mesh_tris': mesh_tris_total}))

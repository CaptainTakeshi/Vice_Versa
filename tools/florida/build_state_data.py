"""Build the real 1:1 Florida state map data from Overture Maps (rest of the state).

Same 100 m cell / 20 km chunk lattice and style as the South Florida grid, extended to the
whole state: local x -520000..260000, y -412200..347800 = 39 x 38 chunks
(lat 24.26..31.12, lon -87.82..-79.89).  The South Florida grid is state chunks
ix 24..38, iy 4..18; the hand-built Tampa Bay map (airport) sits in local
x -36000..37000, y -32200..20000.  Both are excluded so nothing is built twice.
Exception: the South Florida chunks SF_11_00..SF_14_01 (state ix 35..38, iy 4..5) were
water only after the South Florida build removed the Keys; they are rebuilt here with
their real island and mainland shape and keep their SF_ names.

Outputs (not packaged):
  Saved/FloridaState/out/meshes/*.json      per-chunk ground/water/collision meshes
  Saved/FloridaState/out/instances/*.json   per-chunk HISM instance batches
  Saved/FloridaState/out/chunks/*.json      per-chunk manifest
  Saved/FloridaState/out/manifest.json      global manifest
  Saved/FloridaState/out/qa_map.png         2D check image
  Saved/FloridaState/out/qa_metrics.json    counts and coverage
"""
import duckdb, numpy as np, json, math, os, time, sys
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
CHUNK = 20000.0
X0, Y0 = -520000.0, -412200.0
NCX, NCY = 39, 38
X1, Y1 = X0 + NCX * CHUNK, Y0 + NCY * CHUNK
NX = int(round((X1 - X0) / CELL))
NY = int(round((Y1 - Y0) / CELL))
INV = 0.7071067811865476
WX0, WY0 = 2401.38, -2670.80
ROOT = Path('Saved/FloridaState/out')
MESH = ROOT / 'meshes'
INST = ROOT / 'instances'
CHUNKS = ROOT / 'chunks'
for p in (ROOT, MESH, INST, CHUNKS, Path('Content/ViceVersa/FloridaState/Data')):
    p.mkdir(parents=True, exist_ok=True)

# Cells already built elsewhere (local metres).
SF_RECT = (-40000.0, -332200.0, 260000.0, -32200.0)       # South Florida grid
SF_PATCH = (180000.0, -332200.0, 260000.0, -292200.0)     # SF_11_00..SF_14_01, rebuilt with the Keys
TAMPA_RECT = (-36000.0, -32200.0, 37000.0, 20000.0)       # hand-built Tampa Bay map + airport
CAP = 2000000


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
    ('PENSACOLA', 30.4213, -87.2169, 12, 560), ('MILTON', 30.6324, -87.0397, 7, 400),
    ('PACE', 30.5994, -87.1611, 5, 300), ('GULF BREEZE', 30.3571, -87.1639, 5, 320),
    ('NAVARRE', 30.4016, -86.8636, 6, 340), ('FORT WALTON BEACH', 30.4058, -86.6180, 9, 440),
    ('DESTIN', 30.3935, -86.4958, 6, 360), ('NICEVILLE', 30.5169, -86.4822, 6, 340),
    ('CRESTVIEW', 30.7621, -86.5705, 7, 380), ('DE FUNIAK SPRINGS', 30.7210, -86.1152, 5, 320),
    ('BONIFAY', 30.7910, -85.6797, 4, 300), ('CHIPLEY', 30.7819, -85.5385, 4, 300),
    ('MARIANNA', 30.7744, -85.2269, 6, 360), ('CHATTAHOOCHEE', 30.7055, -84.8430, 3, 280),
    ('QUINCY', 30.5871, -84.5832, 5, 320), ('TALLAHASSEE', 30.4383, -84.2807, 13, 600),
    ('CRAWFORDVILLE', 30.1760, -84.3752, 4, 300), ('CARRABELLE', 29.8533, -84.6644, 3, 260),
    ('APALACHICOLA', 29.7258, -84.9832, 4, 300), ('PORT ST. JOE', 29.8119, -85.3029, 4, 300),
    ('WEWAHITCHKA', 30.1127, -85.2005, 3, 260), ('BLOUNTSTOWN', 30.4435, -85.0452, 3, 260),
    ('BRISTOL', 30.4321, -84.9758, 3, 260), ('PANAMA CITY', 30.1588, -85.6602, 10, 500),
    ('LYNN HAVEN', 30.2455, -85.6483, 6, 340), ('PANAMA CITY BEACH', 30.1766, -85.8055, 8, 420),
    ('SPRINGFIELD', 30.1533, -85.6113, 4, 300), ('CALLAWAY', 30.1527, -85.5713, 5, 320),
    ('MEXICO BEACH', 29.9483, -85.4155, 3, 260), ('PERRY', 30.1174, -83.5818, 5, 320),
    ('MAYO', 30.0530, -83.1746, 3, 260), ('MADISON', 30.4694, -83.4129, 5, 320),
    ('LIVE OAK', 30.2949, -82.9840, 5, 340), ('JASPER', 30.5183, -82.9485, 3, 260),
    ('LAKE CITY', 30.1897, -82.6393, 7, 400), ('MACCLENNY', 30.2822, -82.1215, 4, 300),
    ('GLEN ST. MARY', 30.4788, -82.1623, 3, 260), ('STARKE', 29.9441, -82.1098, 4, 300),
    ('GAINESVILLE', 29.6516, -82.3248, 13, 560), ('ALACHUA', 29.7516, -82.4248, 4, 300),
    ('HIGH SPRINGS', 29.8269, -82.5968, 3, 260), ('NEWBERRY', 29.6464, -82.6065, 3, 260),
    ('ARCHER', 29.5300, -82.5190, 3, 260), ('TRENTON', 29.6133, -82.8176, 3, 260),
    ('CHIEFLAND', 29.4747, -82.8590, 3, 260), ('CROSS CITY', 29.6341, -83.1251, 3, 260),
    ('OLD TOWN', 29.6013, -82.9818, 3, 260), ('BRONSON', 29.4477, -82.6423, 3, 260),
    ('WILLISTON', 29.3875, -82.4468, 4, 280), ('OCALA', 29.1872, -82.1401, 11, 500),
    ('BELLEVIEW', 29.0553, -82.0468, 5, 320), ('SILVER SPRINGS', 29.2166, -82.0576, 4, 300),
    ('DUNNELLON', 29.0491, -82.4609, 5, 320), ('CITRUS SPRINGS', 29.0044, -82.4604, 4, 280),
    ('CRYSTAL RIVER', 28.9025, -82.5926, 5, 320), ('INVERNESS', 28.8358, -82.3304, 5, 320),
    ('BUSHNELL', 28.6650, -82.1129, 3, 260), ('BROOKSVILLE', 28.5553, -82.3879, 7, 380),
    ('SPRING HILL', 28.4769, -82.5254, 9, 440), ('DADE CITY', 28.3647, -82.1959, 6, 340),
    ('ZEPHYRHILLS', 28.2336, -82.1812, 6, 340), ('NEW PORT RICHEY', 28.2442, -82.7193, 8, 420),
    ('HUDSON', 28.3644, -82.6934, 6, 340), ('TARPON SPRINGS', 28.1461, -82.7568, 6, 360),
    ('PALM HARBOR', 28.0781, -82.7637, 6, 340), ('DUNEDIN', 28.0197, -82.7718, 5, 320),
    ('CLEARWATER', 27.9659, -82.8001, 9, 440), ('LARGO', 27.9095, -82.7873, 6, 360),
    ('PINELLAS PARK', 27.8428, -82.6998, 6, 340), ('ST. PETERSBURG', 27.7676, -82.6403, 10, 480),
    ('GULFPORT', 27.7484, -82.7034, 4, 300), ('RUSKIN', 27.7209, -82.4332, 5, 320),
    ('SUN CITY CENTER', 27.7181, -82.3518, 5, 300), ('PLANT CITY', 28.0186, -82.1129, 6, 360),
    ('LAKELAND', 28.0395, -81.9498, 10, 500), ('WINTER HAVEN', 28.0222, -81.7329, 7, 400),
    ('HAINES CITY', 28.1142, -81.6179, 5, 320), ('BARTOW', 27.8964, -81.8431, 5, 320),
    ('LAKE WALES', 27.9014, -81.5859, 5, 320), ('FROSTPROOF', 27.7459, -81.5306, 4, 280),
    ('CLERMONT', 28.5494, -81.7729, 7, 380), ('MINNEOLA', 28.5744, -81.7462, 4, 280),
    ('LEESBURG', 28.8108, -81.8779, 6, 380), ('TAVARES', 28.8042, -81.7256, 5, 320),
    ('EUSTIS', 28.8528, -81.6854, 5, 320), ('MOUNT DORA', 28.8025, -81.6445, 5, 320),
    ('GROVELAND', 28.5581, -81.8512, 4, 280), ('SANFORD', 28.8005, -81.2731, 7, 400),
    ('LAKE MARY', 28.7589, -81.3179, 5, 320), ('ALTAMONTE SPRINGS', 28.6611, -81.3656, 6, 360),
    ('APOPKA', 28.6764, -81.5119, 7, 380), ('WINTER PARK', 28.5997, -81.3392, 5, 340),
    ('ORLANDO', 28.5383, -81.3792, 14, 640), ('WINTER GARDEN', 28.5653, -81.5862, 5, 320),
    ('OCOEE', 28.5692, -81.5440, 5, 320), ('KISSIMMEE', 28.2920, -81.4076, 9, 460),
    ('ST. CLOUD', 28.2489, -81.2812, 6, 340), ('POINCIANA', 28.1403, -81.4584, 6, 320),
    ('DELTONA', 28.9005, -81.2637, 7, 380), ('ORANGE CITY', 28.9489, -81.2987, 5, 300),
    ('DE LAND', 29.0283, -81.3031, 6, 380), ('DAYTONA BEACH', 29.2108, -81.0228, 9, 460),
    ('ORMOND BEACH', 29.2858, -81.0559, 6, 360), ('PORT ORANGE', 29.1383, -81.0056, 6, 340),
    ('NEW SMYRNA BEACH', 29.0258, -80.9270, 5, 340), ('EDGEWATER', 28.9889, -80.9023, 4, 300),
    ('TITUSVILLE', 28.6122, -80.8076, 7, 380), ('COCOA', 28.3861, -80.7420, 5, 340),
    ('ROCKLEDGE', 28.3161, -80.7253, 5, 320), ('CAPE CANAVERAL', 28.4058, -80.6048, 4, 300),
    ('COCOA BEACH', 28.3200, -80.6076, 4, 300), ('MERRITT ISLAND', 28.3611, -80.6970, 6, 340),
    ('MELBOURNE', 28.0836, -80.6081, 8, 440), ('PALM BAY', 28.0345, -80.5887, 8, 420),
    ('VIERA', 28.2420, -80.7280, 4, 300), ('SEBASTIAN', 27.8164, -80.4706, 5, 320),
    ('FERNANDINA BEACH', 30.6697, -81.4626, 5, 320), ('YULEE', 30.6316, -81.6065, 4, 280),
    ('CALLAHAN', 30.5625, -81.8307, 3, 260), ('HILLIARD', 30.6885, -81.9179, 3, 260),
    ('JACKSONVILLE', 30.3322, -81.6557, 16, 640), ('JACKSONVILLE BEACH', 30.2947, -81.3931, 6, 360),
    ('ATLANTIC BEACH', 30.3344, -81.3987, 5, 320), ('PONTE VEDRA BEACH', 30.2397, -81.3856, 5, 320),
    ('BALDWIN', 30.3027, -81.9754, 3, 260), ('ORANGE PARK', 30.1661, -81.7065, 6, 340),
    ('FLEMING ISLAND', 30.0933, -81.7187, 5, 300), ('GREEN COVE SPRINGS', 29.9919, -81.6781, 4, 300),
    ('ST. AUGUSTINE', 29.9012, -81.3124, 8, 440), ('PALM COAST', 29.5845, -81.2072, 7, 380),
    ('BUNNELL', 29.4661, -81.2578, 3, 260), ('PALATKA', 29.6486, -81.6376, 5, 340),
    ('CRESCENT CITY', 29.4303, -81.5106, 3, 260), ('INTERLACHEN', 29.6241, -81.8923, 3, 260),
    ('HAWTHORNE', 29.5919, -82.0876, 3, 260), ('LAKE BUTLER', 30.0227, -82.3396, 3, 260),
    ('MIDDLEBURG', 30.0686, -81.8604, 4, 280),
]
LANDMARK_LABELS = [
    ('KENNEDY SPACE CENTER', 28.5729, -80.6490, 380),
    ('OCALA NATIONAL FOREST', 29.2000, -81.7500, 400),
    ('APALACHICOLA NATIONAL FOREST', 30.2500, -84.7500, 400),
    ('GULF OF MEXICO', 29.2000, -85.6000, 440),
    ('ATLANTIC OCEAN', 29.6000, -80.2000, 440),
    ('FLORIDA KEYS', 24.7200, -81.3000, 380),
]

log('connect Overture', REL)
con = duckdb.connect()
con.execute("INSTALL httpfs; LOAD httpfs; INSTALL spatial; LOAD spatial; SET geometry_always_xy=true; SET s3_region='us-west-2';")
BBOX = "bbox.xmin < -79.89 AND bbox.xmax > -87.82 AND bbox.ymin < 31.12 AND bbox.ymax > 24.26"

# 0. Which 100 m cells are built here.
xx = np.arange(NX, dtype=np.int32)[None, :]
yy = np.arange(NY, dtype=np.int32)[:, None]
xl = X0 + (xx + 0.5) * CELL
yl = Y0 + (yy + 0.5) * CELL
excluded = np.zeros((NY, NX), dtype=bool)
excluded |= (xl >= SF_RECT[0]) & (xl < SF_RECT[2]) & (yl >= SF_RECT[1]) & (yl < SF_RECT[3])
excluded &= ~((xl >= SF_PATCH[0]) & (xl < SF_PATCH[2]) & (yl >= SF_PATCH[1]) & (yl < SF_PATCH[3]))
excluded |= (xl >= TAMPA_RECT[0]) & (xl < TAMPA_RECT[2]) & (yl >= TAMPA_RECT[1]) & (yl < TAMPA_RECT[3])
built = ~excluded
lat_g = ((yl + 505.0) / KY + LAT0).astype(np.float32)
log('cells', NX, NY, 'built', int(built.sum()), 'excluded', int(excluded.sum()))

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
log('water polygons', nwater, 'water cells', int(water.sum()), 'land cells', int((~water & built).sum()))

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
del buckets
log('land cover polygons', nlc)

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
        if i < 0 or j < 0 or i >= NX or j >= NY or water[j, i] or not built[j, i]:
            continue
        w = (x1 - x0) * KX
        d = (y1 - y0) * KY
        area = w * d
        if area < 45 or w < 2 or d < 2:
            continue
        cls = (cls or '').lower()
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

density = np.zeros((NY, NX), dtype=np.uint16)
for x, y, w, d, h, body, roof, prio, r in buildings:
    i = int((x - X0) // CELL); j = int((y - Y0) // CELL)
    if 0 <= i < NX and 0 <= j < NY:
        density[j, i] += 1
city_ground = grow(density >= 3, 1) | ((lc == 1) & (density >= 1))
del density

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
rural = (~water) & (zone == 'grass') & (np.mod(xx * 37 + yy * 17, 11) < 3)
zone[rural] = 'fern'
rural2 = (~water) & (zone == 'grass') & (np.mod(xx * 29 + yy * 41, 13) < 3)
zone[rural2] = 'upland'
beach = near1 & (lat_g < 30.75)
zone[beach & ((zone == 'grass') | (zone == 'meadow'))] = 'sand'
zone[beach & city_ground] = 'sand2'
zone[city_ground & (~water) & (~np.isin(zone, ['marsh', 'straw', 'sand', 'sand2']))] = 'city'
zone[(zone == 'sand') & city_ground] = 'sand2'
zone[water] = 'water'
zone[excluded] = 'skip'
del lc
shoal = water & grow(~water, 1)
banks = water & grow(~water, 2) & (~shoal)
straits = water & grow(~water, 4) & (~shoal) & (~banks)
deep = water & (~shoal) & (~banks) & (~straits)
log('zones done; water', int(water.sum()), 'city cells', int(city_mask.sum()))

# 5. Instance layers, tiled by chunk.
chunk_layers = {}
PATCH_CELLS = {(35, 4), (36, 4), (37, 4), (38, 4), (35, 5), (36, 5), (37, 5), (38, 5)}


def chunk_of(x, y):
    ix = int((x - X0) // CHUNK)
    iy = int((y - Y0) // CHUNK)
    if not (0 <= ix < NCX and 0 <= iy < NCY):
        return None
    i = int((x - X0) // CELL); j = int((y - Y0) // CELL)
    if i < 0 or j < 0 or i >= NX or j >= NY or not built[j, i]:
        return None
    return ix, iy


def names_for(ck):
    ix, iy = ck
    if ck in PATCH_CELLS:
        return f'SF_{ix - 24:02d}_{iy - 4:02d}', f'SM_SF_{ix - 24:02d}_{iy - 4:02d}_', f'SF_{ix - 24:02d}_{iy - 4:02d}_'
    return f'FL_{ix:02d}_{iy:02d}', f'SM_FL_{ix:02d}_{iy:02d}_', f'FL_{ix:02d}_{iy:02d}_'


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
                    if not built[j, i]:
                        continue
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
del road_lines

# 7. Trees, palms and fields.
log('trees')
tree_mats = {'marsh': ['MI_FL_swamp', 'MI_KL_pine', 'MI_KL_green'], 'forest': ['MI_KL_pine', 'MI_FL_swamp', 'MI_KL_green'],
             'fern': ['MI_KL_pine', 'MI_KL_leaf', 'MI_KL_green'], 'upland': ['MI_KL_pine', 'MI_KL_leaf', 'MI_KL_green'],
             'grass': ['MI_KL_leaf', 'MI_KL_green', 'MI_KL_lime'], 'meadow': ['MI_KL_green', 'MI_KL_leaf'],
             'city': ['MI_KL_green', 'MI_KL_leaf'], 'sand': ['MI_KL_green'], 'sand2': ['MI_KL_green'],
             'straw': ['MI_KL_green'], 'cane': ['MI_KL_green'], 'water': ['MI_KL_green'], 'skip': ['MI_KL_green']}
probs = {'marsh': 0.055, 'forest': 0.16, 'fern': 0.12, 'upland': 0.10, 'grass': 0.04, 'meadow': 0.05,
         'city': 0.015, 'sand': 0.02, 'sand2': 0.015, 'straw': 0.01, 'cane': 0.01}
ntree = 0
for j in range(NY):
    for i in range(NX):
        z = zone[j, i]
        pr = probs.get(z)
        if pr is None:
            continue
        r = hash01(i * 3.17 + 11, j * 7.31 + 5)
        if r >= pr:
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
        if not near2[j, i]:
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
        mat = 'MI_FL_cane' if z == 'cane' else field_mats[(i * 7 + j * 3) % len(field_mats)]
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
# Walt Disney World: Cinderella Castle, Space Mountain, Epcot ball.
for dx, dy in [(-18, 0), (18, 0), (0, 18), (0, -18)]:
    lm_box(28.4195, -81.5812, dx, dy, 9, 9, 22, 'MI_KL_chalk', shape='Cylinder')
    lm_box(28.4195, -81.5812, dx, dy, 8, 8, 9, 'MI_KL_blue', zbase=22, shape='Cone')
lm_box(28.4195, -81.5812, 0, 0, 26, 26, 16, 'MI_KL_cloud')
lm_box(28.4195, -81.5812, 0, 0, 22, 22, 30, 'MI_KL_rose', zbase=16, shape='Cone')
lm_box(28.4195, -81.5812, 0, 0, 2, 2, 14, 'MI_KL_yellow', zbase=46, shape='Cylinder')
lm_box(28.4174, -81.5770, 0, 0, 26, 26, 24, 'MI_KL_cloud', shape='Cone')
lm_box(28.4195, -81.5800, 60, 0, 18, 18, 64, 'MI_KL_chalk', shape='Cone')
lm_box(28.4195, -81.5820, 70, 40, 20, 20, 12, 'MI_KL_mint', shape='Cylinder')
# Kennedy Space Center: VAB and pad 39A.
lm_box(28.5860, -80.6510, 0, 0, 160, 160, 160, 'MI_KL_chalk', zbase=0.0)
lm_box(28.5860, -80.6510, 0, 0, 175, 175, 12, 'MI_KL_cloud', zbase=160)
lm_box(28.6082, -80.6041, 0, 0, 90, 60, 14, 'MI_FL_concrete', zbase=0.0)
lm_box(28.6082, -80.6041, 0, 0, 14, 14, 96, 'MI_KL_cloud', zbase=14)
lm_box(28.6082, -80.6041, 0, 0, 8, 8, 38, 'MI_KL_rose', zbase=110, shape='Cone')
lm_box(28.6082, -80.6041, -40, 0, 12, 12, 70, 'MI_KL_orange', zbase=14, shape='Cylinder')
# Daytona International Speedway.
for dx, dy, w, d in [(0, 300, 520, 60), (0, -300, 520, 60), (260, 0, 60, 660), (-260, 0, 60, 660)]:
    lm_box(29.1852, -81.0703, dx, dy, w, d, 14, 'MI_KL_cloud')
lm_box(29.1852, -81.0703, 0, 0, 460, 230, 0.1, 'MI_FL_concrete')
# Stadiums.
for lat, lon, mat in [(29.6500, -82.3486, 'MI_KL_orange'), (30.4380, -84.3046, 'MI_KL_rose'),
                      (30.3239, -81.6373, 'MI_KL_marine'), (28.5380, -81.4027, 'MI_KL_sky')]:
    for dx, dy, w, d in [(0, 120, 240, 26), (0, -120, 240, 26), (120, 0, 26, 240), (-120, 0, 26, 240)]:
        lm_box(lat, lon, dx, dy, w, d, 30, 'MI_KL_cloud')
    lm_box(lat, lon, 0, 0, 200, 190, 0.12, 'MI_KL_grass')
# Florida Capitol (Tallahassee) and St. Augustine lighthouse.
lm_box(30.4383, -84.2814, 0, 0, 46, 46, 22, 'MI_KL_chalk')
lm_box(30.4383, -84.2814, 0, 0, 26, 26, 84, 'MI_KL_cloud')
lm_box(30.4383, -84.2814, 0, 0, 12, 12, 14, 'MI_KL_chalk', zbase=84, shape='Cylinder')
lm_box(29.8855, -81.3113, 0, 0, 7, 7, 34, 'MI_KL_chalk', shape='Cylinder')
lm_box(29.8855, -81.3113, 0, 0, 9, 9, 7, 'MI_KL_red', zbase=34, shape='Cone')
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
    name = names_for(ck)[1] + suffix
    verts = []; tris = []
    for i, j in cells:
        xa = X0 + i * CELL; xb = xa + CELL
        ya = Y0 + j * CELL; yb = ya + CELL
        base = len(verts)
        for x, y in ((xa, ya), (xb, ya), (xb, yb), (xa, yb)):
            wx, wy = world(x, y)
            verts.append([round(wx * 100), round(wy * 100), round(z * 100)])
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
    name = names_for(ck)[1] + 'collision'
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


chunk_has = {}
for iy in range(NCY):
    for ix in range(NCX):
        ck = (ix, iy)
        i0 = ix * 200; i1 = i0 + 200
        j0 = iy * 200; j1 = j0 + 200
        bsub = built[j0:j1, i0:i1]
        if not bsub.any():
            continue
        chunk_has[ck] = True
log('chunks to write', len(chunk_has))
for iy in range(NCY):
    for ix in range(NCX):
        ck = (ix, iy)
        if ck not in chunk_has:
            continue
        i0 = ix * 200; i1 = i0 + 200
        j0 = iy * 200; j1 = j0 + 200
        wsub = water[j0:j1, i0:i1]
        zsub = zone[j0:j1, i0:i1]
        for zname, mat in zone_mats.items():
            mask = (zsub == zname)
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
    if ck is None or ck not in chunk_has:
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
for iy in range(NCY):
    for ix in range(NCX):
        ck = (ix, iy)
        if ck not in chunk_has:
            continue
        cname, _, lpref = names_for(ck)
        layers = chunk_layers.get(ck, {})
        layer_defs = []
        for (group, mat, shape), arr in sorted(layers.items()):
            short = mat.replace('MI_KL_', '').replace('MI_FL_', '')
            label = f'{lpref}{group}_{short}_{shape}'
            fp = INST / (label + '.json')
            fp.write_text(json.dumps(arr, separators=(',', ':')), encoding='utf-8')
            layer_defs.append({'label': label, 'group': group, 'mesh': shape, 'material': mat_path(mat),
                               'file': str(fp.relative_to(ROOT)).replace('\\', '/'), 'count': len(arr)})
            total_instances += len(arr)
        cdef = {'name': cname, 'ix': ix, 'iy': iy, 'patch': ck in PATCH_CELLS,
                'bounds_local': [X0 + ix * CHUNK, Y0 + iy * CHUNK, X0 + (ix + 1) * CHUNK, Y0 + (iy + 1) * CHUNK],
                'meshes': chunk_meshes.get(ck, []), 'layers': layer_defs,
                'labels': chunk_labels.get(ck, [])}
        (CHUNKS / (cname + '.json')).write_text(json.dumps(cdef, separators=(',', ':')), encoding='utf-8')
        chunk_defs.append({'name': cname, 'ix': ix, 'iy': iy, 'patch': ck in PATCH_CELLS,
                           'meshes': len(cdef['meshes']), 'layers': len(layer_defs),
                           'instances': sum(l['count'] for l in layer_defs),
                           'labels': len(cdef['labels'])})
log('chunks written', len(chunk_defs), 'instances', total_instances)

# 12. QA image and metrics.
log('qa image')
palette = {'city': (185, 180, 150), 'grass': (124, 160, 79), 'marsh': (91, 134, 113), 'sand': (232, 207, 154),
           'sand2': (242, 213, 150), 'straw': (201, 176, 96), 'cane': (196, 184, 92), 'forest': (55, 116, 78),
           'fern': (86, 139, 86), 'upland': (126, 150, 82), 'meadow': (150, 166, 92), 'skip': (20, 20, 20),
           'water': (30, 159, 181)}
img = Image.new('RGB', (NX, NY), (30, 159, 181))
px = img.load()
for j in range(NY):
    for i in range(NX):
        if water[j, i] and built[j, i]:
            c = (109, 213, 207) if shoal[j, i] else (72, 196, 201) if banks[j, i] else (47, 180, 196) if straits[j, i] else (30, 159, 181)
        else:
            c = palette.get(zone[j, i], (124, 160, 79))
        px[i, j] = c
for x, y, w, d, h, body, roof, prio, r in buildings:
    i = int((x - X0) // CELL); j = int((y - Y0) // CELL)
    if 0 <= i < NX and 0 <= j < NY:
        px[i, j] = (70, 62, 52)
img = img.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
img.thumbnail((2600, 2600))
img.save(ROOT / 'qa_map.png')
counts = {}
for d in chunk_layers.values():
    for (group, mat, shape), arr in d.items():
        k = f'{group}/{mat}/{shape}'
        counts[k] = counts.get(k, 0) + len(arr)
metrics = {'region': {'lat': [round((Y0 + 505.0) / KY + LAT0, 3), round((Y1 + 505.0) / KY + LAT0, 3)],
                      'lon': [round((X0 - 144.0) / KX + LON0, 3), round((X1 - 144.0) / KX + LON0, 3)],
                      'local_x': [X0, X1], 'local_y': [Y0, Y1], 'cell_m': CELL, 'nx': NX, 'ny': NY,
                      'chunk_m': CHUNK, 'chunks': [NCX, NCY]},
           'water_polygons': nwater, 'land_cover_polygons': nlc, 'buildings_raw': nraw,
           'buildings_selected': len(buildings), 'road_segments': nroad, 'road_chunks': nchunk,
           'trees': ntree, 'palms': npalm, 'fields': nfield,
           'landmarks': sum(len(v) for d in chunk_layers.values() for k, v in d.items() if k[0] == 'Landmark'),
           'instances': total_instances, 'layer_counts': counts,
           'mesh_count': mesh_count, 'mesh_tris': mesh_tris_total, 'mesh_verts': mesh_verts_total,
           'chunks': len(chunk_defs), 'patch_chunks': sum(1 for c in chunk_defs if c['patch'])}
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
Path('Content/ViceVersa/FloridaState/Data/ATTRIBUTION.md').write_text(
    '# Florida state map data\n\n'
    'Real-world geometry from Overture Maps release ' + REL + ' (CDLA-Permissive-2.0), derived from OpenStreetMap and other sources.\n'
    'OpenStreetMap data is © OpenStreetMap contributors, ODbL: https://www.openstreetmap.org/copyright\n'
    'This map is a stylized paper-craft game map. It is not survey data.\n', encoding='utf-8')
log('DONE', json.dumps({'buildings': len(buildings), 'instances': total_instances, 'trees': ntree,
                        'palms': npalm, 'fields': nfield, 'meshes': mesh_count, 'mesh_tris': mesh_tris_total,
                        'chunks': len(chunk_defs)}))

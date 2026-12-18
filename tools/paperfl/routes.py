"""Florida road ribbons at map scale. Run from the project root with Python 3.12.

U.S. Census Bureau TIGER/Line 2025. Includes S1100, US highways, the MacArthur
Causeway and its 5th St connection to the more detailed OSM district. The
West Palm Beach link of US 1 is S1400 in Palm Beach County's All Roads layer.
https://catalog.data.gov/dataset/tiger-line-shapefile-2025-state-florida-primary-and-secondary-roads
The data supplies alignments. Widths, paint, flat crossings and flat bridge
decks are rendering defaults. No ramps, lane survey, supports or traffic graph.
"""
import json
from urllib.request import urlopen
from zipfile import ZipFile

import numpy as np
import shapely as shp

from coast import ORIGIN, ROOT, projection, triangle_mesh
from streets import BBOX

TIGER = 'https://www2.census.gov/geo/tiger/TIGER2025/'
CELL = 27_000


def table(layer, name):
    path = ROOT / (name + '.zip')
    if not path.exists():
        with urlopen(TIGER + layer + '/' + path.name, timeout=60) as r:
            body = r.read()
        assert body.startswith(b'PK\x03\x04')
        path.write_bytes(body)
    with ZipFile(path) as z:
        assert name + '.shp' in z.namelist() and z.testzip() is None
    return f"ST_Read('/vsizip/{path.resolve().as_posix()}/{name}.shp')"


def lines(db):
    state = table('PRISECROADS', 'tl_2025_12_prisecroads')
    county = table('ROADS', 'tl_2025_12099_roads')
    rows = db.execute(f"""
        SELECT MTFCC='S1100', FULLNAME, ST_AsWKB(ST_Transform(geom,'EPSG:4269','EPSG:32617'))
        FROM (
            SELECT * FROM {state} WHERE MTFCC='S1100' OR RTTYP='U'
            OR (FULLNAME IN ('Mac Arthur Cswy', '5th St')
                AND ST_Intersects(geom,ST_MakeEnvelope(-80.19,25.77,-80.132,25.79)))
            UNION ALL
            SELECT * FROM {county} WHERE FULLNAME='US Hwy 1' AND MTFCC='S1400'
            AND ST_Intersects(geom,ST_MakeEnvelope(-80.057,26.7345,-80.0528,26.7351))
        ) ORDER BY LINEARID
    """).fetchall()
    primary, names, wkbs = zip(*rows)
    roads = shp.from_wkb([bytes(b) for b in wkbs])
    us1 = roads[np.isin(names, ['US Hwy 1', 'N US Hwy 1', 'S US Hwy 1'])]
    assert len(shp.get_parts(shp.union_all(shp.buffer(us1, 5.5, quad_segs=1)))) == 1
    print('Connected US 1 alignments:', len(us1), 'source records', flush=True)
    return roads, np.asarray(primary)


def surfaces(roads, primary, district):
    decks = []
    marks = []
    length = 0
    for selection, radius in [(primary, 6.5), (~primary, 5.5)]:
        # TIGER repeats the same line under several names on shared routes.
        merged = shp.get_parts(shp.line_merge(shp.union_all(roads[selection])))
        length += shp.length(merged).sum()
        # Keep the Keys bridges and approaches closer to their source alignment.
        tol = np.where(shp.bounds(merged)[:,1] < 2_820_000, .65, 2.8)
        simplified = shp.simplify(merged, tol)
        decks.extend(shp.buffer(simplified, radius, quad_segs=1, join_style='mitre'))
        marks.extend(shp.buffer(simplified, .11, quad_segs=1, join_style='mitre'))
    print('Mapped carriageway km:', round(length/1000, 1), flush=True)
    # Shared polygon boundaries mean a single collision height and no paint flicker.
    deck = shp.union_all(decks, grid_size=.01).difference(district, grid_size=.01)
    paint = shp.union_all(marks, grid_size=.01).intersection(deck, grid_size=.01)
    assert deck.intersection(district, grid_size=.01).area < .01
    return deck, paint


def tiles(deck, paint, origin):
    polygons = shp.get_parts(deck)
    lines = shp.get_parts(paint)
    tree, ink = shp.STRtree(polygons), shp.STRtree(lines)
    lo, hi = shp.bounds(deck).reshape(2, 2)
    start = np.floor((lo-origin)/CELL).astype(int)
    stop = np.ceil((hi-origin)/CELL).astype(int)
    meshes = []
    for i in range(start[0], stop[0]):
        for j in range(start[1], stop[1]):
            low = np.array([i,j])*CELL
            center = low + CELL/2
            cell = shp.box(*(low+origin), *(low+origin+CELL))
            roads = shp.intersection(polygons[tree.query(cell)], cell, grid_size=.01)
            if not shp.area(roads).sum():
                continue
            markings = shp.intersection(lines[ink.query(cell)], cell, grid_size=.01)
            stripe = shp.union_all(markings, grid_size=.01)
            base = shp.difference(shp.union_all(roads), stripe, grid_size=.01)
            mesh = dict(x=round(center[0]*100), y=round(-center[1]*100),
                        z=3.5, kind='routes', verts=[], tris=[], colors=[])
            for part, color in [(base, '535569'), (stripe, 'F3D68D')]:
                if not part.area:
                    continue
                piece = triangle_mesh(part, center+origin, 'routes')
                offset = len(mesh['verts'])
                mesh['verts'].extend([x, y, 0] for x,y in piece['verts'])
                mesh['tris'].extend((a+offset,b+offset,c+offset) for a,b,c in piece['tris'])
                mesh['colors'].extend([color]*len(piece['tris']))
            assert mesh['tris'] and len(mesh['tris']) == len(mesh['colors'])
            meshes.append(mesh)
    return meshes


def build():
    ROOT.mkdir(parents=True, exist_ok=True)
    db, xy = projection()
    origin = np.rint(xy(*ORIGIN)*100)/100
    district = shp.Polygon([xy(x,y) for x,y in shp.box(*BBOX).exterior.coords])
    roads, primary = lines(db)
    db.close()
    deck, paint = surfaces(roads, primary, district)
    output = tiles(deck, paint, origin)
    total = sum(len(t['tris']) for t in output)
    print('Tiles', len(output), 'triangles', total, 'max', max(len(t['tris']) for t in output))
    assert len(output) <= 240 and total <= 300000
    (ROOT / 'routes.json').write_text(json.dumps(output, separators=(',', ':')))


if __name__ == '__main__':
    build()

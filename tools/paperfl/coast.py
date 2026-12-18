"""Triangulate FWC Florida Shoreline 1:12,000 into local-centimeter Unreal tiles.

Run from project root with Python 3.12, Shapely >= 2.1, DuckDB spatial and numpy.
Copyright for shoreline data: Florida Fish and Wildlife Conservation Commission.
Public service details and metadata: see SOURCE. Cache each valid page for replay.
"""
import gzip
import json
import math
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import duckdb
import numpy as np
import shapely as shp

ROOT = Path('Saved/PaperFL')
CACHE = ROOT / 'fwc'
SOURCE = 'https://gis.myfwc.com/hosting/rest/services/Open_Data/Florida_Shoreline_1to12000_Scale_Polygon/MapServer/2'
ORIGIN = (-82.533248, 27.975469)
TILE = 40_000  # metres


def query(**params):
    url = SOURCE + '/query?' + urlencode(params)
    with urlopen(Request(url, headers={'Accept-Encoding': 'gzip'}), timeout=120) as response:
        body = response.read()
        if response.headers.get('Content-Encoding') == 'gzip':
            body = gzip.decompress(body)
    return body


def page(ids):
    target = CACHE / f'{ids[0]}_{ids[-1]}.geojson'
    if not target.exists():
        raw = query(where=f'OBJECTID BETWEEN {ids[0]} AND {ids[-1]}',
                    outFields='OBJECTID', outSR=32617, geometryPrecision=2, f='geojson')
        data = json.loads(raw)
        if 'error' in data:
            raise ValueError(data['error'])
        received = sorted(f['properties']['OBJECTID'] for f in data['features'])
        if received != ids:
            raise ValueError(f'Partial response {target}: {len(received)} of {len(ids)}')
        target.write_bytes(raw)
        print('Cached', target, len(raw), flush=True)
    return target


def fetch():
    CACHE.mkdir(parents=True, exist_ok=True)
    listing = CACHE / 'ids.json'
    if not listing.exists():
        data = json.loads(query(where='1=1', returnIdsOnly='true', f='json'))
        listing.write_text(json.dumps(sorted(data['objectIds'])))
    ids = json.loads(listing.read_text())
    with ThreadPoolExecutor(3) as pool:
        return list(pool.map(page, [ids[n:n+1000] for n in range(0, len(ids), 1000)]))

def projection():
    con = duckdb.connect()
    con.execute("LOAD spatial; SET geometry_always_xy=true")
    def xy(lon, lat):
        return np.asarray(con.execute(
            "SELECT ST_X(g), ST_Y(g) FROM (SELECT ST_Transform(ST_Point(?, ?), "
            "'EPSG:4326','EPSG:32617') AS g)", [lon, lat]).fetchone())
    return con, xy


def load_land():
    polys = np.concatenate([shp.get_parts(shp.from_geojson(path.read_bytes())) for path in fetch()])
    invalid = ~shp.is_valid(polys)
    polys[invalid] = shp.buffer(polys[invalid], 0)
    return shp.get_parts(polys)


def cm(coords, origin):
    return np.rint((np.asarray(coords) - origin) * [100, -100]).astype(np.int64)

def miami_beach(poly, xy, origin):
    beach = poly[shp.contains_xy(poly, *xy(-80.1306469, 25.7803806))][0].simplify(1)
    assert not beach.contains(shp.Point(xy(-80.128233333, 25.7689)))
    (ROOT / 'miamibeach.geojson').write_text(shp.to_geojson(beach))
    view = shp.Polygon([xy(x, y) for x, y in
                        [(-80.131, 25.762), (-80.12, 25.762), (-80.12, 25.80), (-80.131, 25.80)]])
    coast = max(shp.get_parts(beach.exterior.intersection(view)), key=shp.length)
    points = cm(coast.coords, origin)
    if points[0, 1] < points[-1, 1]:
        points = points[::-1]
    assert coast.length > 3900
    (ROOT / 'beach.json').write_text(json.dumps(points.tolist()))
    print('Miami coastline (m)', coast.length, len(points), points[0], points[-1])


TIGER = 'https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/State_County/MapServer/0'
CARTO = 'https://www2.census.gov/geo/tiger/GENZ2025/shp/cb_2025_us_state_500k.zip'


def boundary(con, origin):
    """TIGER legal border for collision, cartographic AL/GA land behind it."""
    path = CACHE / 'states.geojson'
    if not path.exists():
        args = dict(where="STATE in ('01','12','13')", f='geojson', outSR='32617',
                    outFields='STUSAB', geometryPrecision=2)
        with urlopen(TIGER + '/query?' + urlencode(args), timeout=60) as response:
            raw = response.read()
        assert len(json.loads(raw)['features']) == 3
        path.write_bytes(raw)
    states = {f['properties']['STUSAB']: shp.from_geojson(json.dumps(f['geometry']))
              for f in json.loads(path.read_bytes())['features']}
    other = shp.union_all([states['AL'].boundary, states['GA'].boundary])
    border = shp.line_merge(states['FL'].boundary.intersection(other))
    assert border.geom_type == 'LineString' and 900000 < border.length < 950000
    line = border.simplify(25)
    (ROOT / 'border.json').write_text(json.dumps([cm(line.coords, origin).tolist()]))
    path = CACHE / 'states.zip'
    if not path.exists():
        with urlopen(CARTO, timeout=60) as response:
            raw = response.read()
        assert raw.startswith(b'PK')
        path.write_bytes(raw)
    rows = con.execute("""SELECT ST_AsWKB(ST_Transform(geom, 'EPSG:4269', 'EPSG:32617'))
                          FROM ST_Read(?) WHERE stusps IN ('AL','GA')""",
                       ['/vsizip/' + path.absolute().as_posix()]).fetchall()
    assert len(rows) == 2
    adjoining = shp.union_all([shp.from_wkb(wkb) for (wkb,) in rows])
    # Extend a short distance inside the boundary to absorb differences in the
    # generalized cartographic line, keeping both tidal estuaries open.
    from shapely.ops import substring
    inland = substring(line, 20000, line.length - 35000)
    band = adjoining.intersection(line.simplify(60).buffer(12000, quad_segs=3))
    band = band.union(inland.buffer(750, quad_segs=3))
    print('Border segments', len(line.coords)-1, 'buffer km2', band.area/1e6, flush=True)
    return band, inland


def tile_land(polys, footprint):
    clipped = shp.clip_by_rect(polys, *footprint.bounds)
    clipped = clipped[~shp.is_empty(clipped)]
    if not len(clipped):
        return shp.Polygon()
    invalid = ~shp.is_valid(clipped)
    clipped[invalid] = shp.buffer(clipped[invalid], 0)
    return shp.disjoint_subset_union_all(shp.set_precision(clipped, 0.01))


def triangle_mesh(geom, center, kind, origin=None):
    """Return indexed collision-ready triangles in tile-local engine XY centimeters."""
    polygons = shp.get_parts(geom)
    polygons = polygons[shp.get_type_id(polygons) == 3]
    triangles = shp.get_parts(shp.constrained_delaunay_triangles(polygons))
    coords = shp.get_coordinates(triangles).reshape(-1, 4, 2)[:, :3]
    exact = cm(coords, center)
    a, b, c = exact.transpose(1, 0, 2)
    cross = ((b[:, 0]-a[:, 0]) * (c[:, 1]-a[:, 1]) -
             (b[:, 1]-a[:, 1]) * (c[:, 0]-a[:, 0]))
    # Front face in Unreal is clockwise in engine XY.
    exact[cross > 0] = exact[cross > 0, ::-1]
    assert np.all(cross != 0)
    area = np.abs(cross).sum() / 20000.0
    assert math.isclose(area, geom.area, abs_tol=.02), (area, geom.area)
    verts, indices = np.unique(exact.reshape(-1, 2), return_inverse=True, axis=0)
    assert np.abs(verts).max() <= TILE*50+1
    if origin is not None:
        center = center - origin
    return dict(x=round(center[0]*100), y=round(-center[1]*100), kind=kind,
                verts=verts.tolist(), tris=indices.reshape(-1, 3).tolist())


def verify(tiles, xy, origin):
    # An internal seam's two opposing directed edges must cancel, even if
    # one tile has extra collinear vertices.
    ends = Counter()
    samples = [
        (ORIGIN, 'land'), ((-80.1306469, 25.7803806), 'land'),
        ((-81.802, 24.556), 'land'), ((-82.873, 24.628), 'land'),
        ((-87.2169, 30.4213), 'land'), ((-81.6557, 30.3322), 'land'),
        ((-81.378, 28.538), 'land'), ((-84.2807, 30.4383), 'land'),
        ((-85.5, 31.04), 'buffer'), ((-80.803, 26.979), 'water'),
        ((-80.128233333, 25.7689), 'water'), ((-85, 26), 'water')]
    probes = [cm(xy(*point), origin) for point, _ in samples]
    found = ['water'] * len(probes)
    for tile in tiles:
        center = np.array([tile['x'], tile['y']])
        p = np.array(tile['verts'], dtype=np.int64)[tile['tris']] + center
        q = np.roll(p, -1, axis=1)
        a, b = p.reshape(-1, 2), q.reshape(-1, 2)
        for dim in [0, 1]:
            seam = (a[:, dim] == b[:, dim]) & (a[:, dim] % (TILE*100) == 0)
            ends.update(map(tuple, a[seam]))
            ends.subtract(map(tuple, b[seam]))
        for i, probe in enumerate(probes):
            if np.abs(probe-center).max() > TILE*50:
                continue
            u, v = p-probe, q-probe
            if np.all(u[:, :, 0]*v[:, :, 1] <= u[:, :, 1]*v[:, :, 0], axis=1).any():
                found[i] = tile['kind']
    assert not any(ends.values()), 'Unmatched tile edge'
    assert found == [kind for _, kind in samples], found


def build():
    con, xy = projection()
    origin = xy(*ORIGIN)
    # Integer cm aligns source, adjacent tiles and all clipped intersections.
    origin = np.rint(origin*100)/100
    assert abs(np.linalg.norm(xy(-82.542355,27.963294)-xy(-82.541328,27.993539))-3352.86) < .01
    land = load_land()
    print('Source features', len(land), 'vertices', shp.get_num_coordinates(land).sum(), flush=True)
    miami_beach(land, xy, origin)
    band, inland = boundary(con, origin)
    bounds = shp.bounds(land)
    # Islands of the Keys, then Miami Beach. Keep even the smallest polygon.
    tol = np.where(bounds[:, 3] < xy(-81, 25.34)[1], 2., 5.)
    south_beach = shp.contains_xy(land, *xy(-80.1306469, 25.7803806))
    tol[south_beach] = 1.
    assert south_beach.sum() == 1
    simplified = shp.simplify(land, tol, preserve_topology=True)
    assert not shp.is_empty(simplified).any()
    print('Simplified', shp.get_num_coordinates(simplified).sum(), flush=True)
    index = shp.STRtree(simplified)
    lo, hi = shp.total_bounds([*simplified, band]).reshape(2, 2)
    start = np.floor((lo-origin)/TILE).astype(int)
    stop = np.ceil((hi-origin)/TILE).astype(int)
    result = []
    areas = {'land':0, 'buffer':0}
    border_gaps = 0
    for i in range(start[0], stop[0]):
        for j in range(start[1], stop[1]):
            low = np.array([i,j])*TILE
            center = low + TILE/2
            cell = shp.box(*(low+origin), *(low+origin+TILE))
            ground = tile_land(simplified[index.query(cell)], cell)
            neighbor = shp.Polygon()
            if band.intersects(cell):
                neighbor = shp.set_precision(cell.intersection(band), .01).difference(ground)
                border_gaps += inland.intersection(cell).difference(
                    ground.union(neighbor).buffer(.1)).length
            for kind, geom in [('land',ground), ('buffer',neighbor)]:
                if geom.area:
                    result.append(triangle_mesh(geom, center+origin, kind, origin))
                    areas[kind] += geom.area/1e6
        print('Tiles',len(result),'through column',i,flush=True)
    assert border_gaps < 1, border_gaps
    assert abs(areas['land'] - shp.area(land).sum()/1e6) < 25
    verify(result, xy, origin)
    stats = dict(source=SOURCE, border=TIGER, buffer=CARTO, origin=ORIGIN,
                 epsg=32617, tiles=len(result), area_km2=areas, gap_m=border_gaps,
                 triangles=sum(len(tile['tris']) for tile in result),
                 max_triangles=max(len(tile['tris']) for tile in result))
    (ROOT / 'coast.json').write_text(json.dumps(result, separators=(',',':')))
    (ROOT / 'coast_stats.json').write_text(json.dumps(stats, indent=2))
    print(stats)


if __name__ == '__main__':
    build()

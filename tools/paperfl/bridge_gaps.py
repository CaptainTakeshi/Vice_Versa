"""Recover mapped bridge decks removed by cities.py's dry-land clipping.

Run after cities.py, routes.py and state_streets.py. Uses cached Overture
2026-12-16.0 road flags and widths (© OpenStreetMap contributors, ODbL).
The 3.6 cm road layer connects existing flat approaches, not survey clearance.
"""
import json

import duckdb
import numpy as np
import shapely as shp

from cities import CENTERS, RADIUS, TILE
from state_streets import ROOT, SOURCE, spans, style
from streets import ORIGIN, Tile, polygon_parts, projected


def pavement(name, colors):
    for t in json.loads((ROOT / name).read_bytes()):
        faces = np.asarray(t['tris'])[np.isin(t['colors'], colors)]
        if len(faces):
            xy = np.asarray(t['verts'])[:, :2] + [t['x'], t['y']]
            yield xy[faces]


def bridges(db, origin):
    rows = db.execute(f"""
        SELECT class,subclass,subclass_rules,road_flags,width_rules,level_rules,shape
        FROM '{SOURCE}'
        WHERE len(list_filter(road_flags, lambda f: list_contains(f.values,'is_bridge'))) > 0
        ORDER BY key_id""").fetchall()
    paths = shp.from_wkb([bytes(r[-1]) for r in rows])
    shp.set_coordinates(paths, (shp.get_coordinates(paths)-origin)*[100,-100])
    return rows, paths


def gaps(region, rows, paths, existing):
    """Return strips only where a flagged bridge's centerline lacks a deck."""
    strips, missing = [], []
    covered = existing.buffer(80)
    for i in np.flatnonzero(shp.intersects(paths, region)):
        cls, sub, *rules, _ = rows[i]
        for points, pos in spans(list(paths[i].coords), rules):
            mode = style(cls, sub, rules, pos)
            if not mode or mode[1] not in (0, 4) or not mode[2] & 1:
                continue
            width = mode[0]
            line = shp.LineString(points).intersection(region)
            # Ignore seams narrower than the 80 cm cap used by PaperRoad.inl.
            if line.length == 0 or line.difference(covered).is_empty:
                continue
            gap = line.difference(existing)
            missing.append(gap)
            strips.append(gap.buffer(width/2, quad_segs=4))
    if not strips:
        return None, []
    decks = shp.union_all(strips, grid_size=1).intersection(region, grid_size=1)
    return decks.difference(existing, grid_size=1), missing


def mesh_tiles(city, center, decks):
    """Reuse the authored district tile grid and clockwise triangulation."""
    size = TILE*100
    for j in range(-2, 3):
        for i in range(-2, 3):
            x, y = np.rint(center + [i*size, j*size]).astype(int).tolist()
            rect = shp.box(x-size/2, y-size/2, x+size/2, y+size/2)
            tile = Tile('bridge', x/100, y/100, [x, y])
            tile.out.update(city=city, z=3.6)
            for part in polygon_parts(decks.intersection(rect, grid_size=1)):
                tile.top(shp.transform(part, lambda p: p/100), '535569', 0)
            if tile.out['tris']:
                yield tile.out


def validate(tiles, existing, missing):
    pieces = []
    for t in tiles:
        assert len(t['tris']) == len(t['colors'])
        xy = np.asarray(t['verts'])[:, :2] + [t['x'], t['y']]
        faces = xy[t['tris']]
        ab, ac = faces[:, 1]-faces[:, 0], faces[:, 2]-faces[:, 0]
        assert np.all(ab[:, 0]*ac[:, 1] < ab[:, 1]*ac[:, 0])
        pieces.extend(shp.polygons(faces))
    surface = shp.union_all(pieces)
    assert surface.is_valid and abs(surface.area-sum(p.area for p in pieces)) < 1
    # The generated city mesh is snapped to cm. Test the entire line including endpoints.
    joined = surface.union(existing).buffer(2)
    assert all(joined.covers(line) for line in missing)
    return surface.area / 10000


def build():
    db = duckdb.connect()
    db.execute("LOAD spatial; SET threads=3")
    origin, *refs = projected(db, [ORIGIN, *CENTERS.values()])
    rows, paths = bridges(db, origin)
    db.close()
    tris = np.concatenate([*pavement('cities.json', ['595A68']),
                           *pavement('routes.json', ['535569', 'F3D68D'])])
    index = shp.STRtree(shp.polygons(tris))
    output = []
    for city, ref in zip(CENTERS, refs):
        center = (np.array(ref)-origin)*[100, -100]
        region = shp.box(*(center-RADIUS*100), *(center+RADIUS*100))
        hits = index.query(region.buffer(100), predicate='intersects')
        existing = shp.union_all(index.geometries[hits], grid_size=1)
        decks, missing = gaps(region, rows, paths, existing)
        if missing:
            tiles = list(mesh_tiles(city, center, decks))
            area = validate(tiles, existing, missing)
            print(city, len(missing), 'bridge ranges,', round(area, 1), 'new square metres')
            output.extend(tiles)
    assert output
    (ROOT / 'bridge_gaps.json').write_text(json.dumps(output, separators=(',', ':')))
    print(len(output), 'tiles,', sum(len(t['tris']) for t in output), 'triangles')


if __name__ == '__main__':
    build()

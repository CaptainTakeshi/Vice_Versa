"""Statewide land-cover overlay in centimetres. Run after coast.py, from project root.

Derived from ESA WorldCover 2021 (CC BY 4.0) via Overture Maps 2026-12-16.0.
https://esa-worldcover.org/en/data-access  https://docs.overturemaps.org/attribution/
https://creativecommons.org/licenses/by/4.0/
Selected larger patches are simplified, clipped, recolored and triangulated.
Unclassified areas keep the underlying green ground. This is a regional layer.
"""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json

import numpy as np
import shapely as shp

from coast import ORIGIN, ROOT, TILE, projection, triangle_mesh
from streets import BBOX

SOURCE = 's3://overturemaps-us-west-2/release/2026-12-16.0/theme=base/type=land_cover/*.parquet'
PALETTE = {'urban':'BDB7A2', 'mangrove':'508F72', 'wetland':'6FA78B',
           'crop':'B8C666', 'forest':'6DA359'}


def patches(db):
    db.execute("LOAD httpfs; SET s3_region='us-west-2'; SET threads=5; SET memory_limit='1600MB'")
    rows = db.execute(f"""
        SELECT subtype, ST_AsWKB(ST_Transform(ST_Simplify(geometry,.00185),
                                           'EPSG:4326','EPSG:32617'))
        FROM read_parquet('{SOURCE}')
        WHERE bbox.xmax>-87.67 AND bbox.xmin<-79.93 AND bbox.ymax>24.39 AND bbox.ymin<31.08
          AND subtype IN ('forest','crop','urban','wetland','mangrove')
          AND cartography.min_zoom=8 AND ST_Area(geometry)>.000075
        ORDER BY id
    """).fetchall()
    print('Source patches', Counter(name for name,_ in rows), flush=True)
    result = {}
    for name in PALETTE:
        parts = shp.get_parts(shp.from_wkb([bytes(wkb) for kind,wkb in rows if kind==name]))
        invalid = ~shp.is_valid(parts)
        parts[invalid] = shp.buffer(parts[invalid],0)
        result[name] = shp.STRtree(parts)
    return result


def polygons(geom):
    # Clipping a shared edge can return a mixed collection of areas and lines.
    # Only the 2D parts are renderable. A zero-width buffer drops the rest.
    return geom if geom.geom_type in ('Polygon','MultiPolygon') else geom.buffer(0)


def landmask(tile, center):
    xy = np.array(tile['verts']) * [.01,-.01] + center
    exact = shp.coverage_union_all(shp.polygons(xy[tile['tris']]))
    assert exact.is_valid
    # Reserve a green strip along real water edges, but never along the grid.
    rough = shp.simplify(exact, 110, preserve_topology=False)
    frame = shp.box(*(center - TILE/2), *(center + TILE/2))
    real_edges = rough.boundary.difference(frame.boundary.buffer(.02))
    kept = rough.difference(real_edges.buffer(150, quad_segs=1))
    kept = shp.simplify(kept, 80, preserve_topology=False)
    return polygons(shp.intersection(exact, kept, grid_size=.01))


def build():
    db, xy = projection()
    origin = np.rint(xy(*ORIGIN)*100)/100
    avoid = shp.Polygon([xy(x,y) for x,y in shp.box(*BBOX).exterior.coords]).buffer(20)
    data = patches(db)
    db.close()
    land = [t for t in json.loads((ROOT / 'coast.json').read_bytes()) if t['kind']=='land']

    def color(tile):
        center = np.array([tile['x'],tile['y']])*[.01,-.01]+origin
        mask = landmask(tile, center)
        if mask.is_empty:
            return None
        if mask.intersects(avoid):
            mask = shp.difference(mask, avoid, grid_size=.01)
        mesh = dict(x=tile['x'],y=tile['y'],z=1.5,kind='cover',verts=[],tris=[],colors=[])
        areas = Counter()
        free = mask
        for name, tree in data.items():
            if free.is_empty:
                break
            subset = tree.geometries[tree.query(free)]
            if not len(subset):
                continue
            cropped = shp.clip_by_rect(subset, *free.bounds)
            invalid = ~shp.is_valid(cropped)
            cropped[invalid] = shp.buffer(cropped[invalid],0)
            group = polygons(shp.disjoint_subset_union_all(shp.set_precision(cropped,.01)))
            patch = shp.get_parts(shp.intersection(free, group, grid_size=.01))
            pieces = patch[shp.area(patch)>90000]
            if not len(pieces):
                continue
            region = shp.union_all(pieces, grid_size=.01)
            areas[name] = region.area / 1e6
            piece = triangle_mesh(region, center, 'cover')
            offset = len(mesh['verts'])
            mesh['verts'].extend([x,y,0] for x,y in piece['verts'])
            mesh['tris'].extend((a+offset,b+offset,c+offset) for a,b,c in piece['tris'])
            mesh['colors'].extend([PALETTE[name]]*len(piece['tris']))
            free = shp.difference(free, region, grid_size=.01)
        assert sum(areas.values()) <= mask.area/1e6 + .001
        return (mesh, areas) if mesh['tris'] else None

    output, totals = [], Counter()
    with ThreadPoolExecutor(4) as pool:
        for i, entry in enumerate(pool.map(color, land)):
            if entry:
                mesh, areas = entry
                output.append(mesh)
                totals.update(areas)
            if i%25==0:
                print(i, 'land tiles, triangles',sum(len(t['tris']) for t in output),flush=True)
    count = sum(len(t['tris']) for t in output)
    print(len(output), 'tiles', count, 'triangles, km2', totals)
    assert len(output)<=180 and count<=600000 and all(totals[k]>100 for k in PALETTE)
    (ROOT / 'cover.json').write_text(json.dumps(output,separators=(',',':')))


if __name__=='__main__':
    build()

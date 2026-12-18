"""Distant mainland for the editor overview. Run after coast.py from project root.

2025 Census cartographic state boundaries, 1:500,000 (coast.CARTO).
The existing playable map ends at the TIGER state line. Keep this layer
non-spatial and non-colliding, below the adjoining ground and above the sea.
"""
import json

import numpy as np
import shapely as shp

from coast import CACHE, ORIGIN, ROOT, cm, projection


def mesh(geom, origin):
    # Keep the original actor pivot when expanding the overview extent.
    center = origin + [-244878.11, 555098.86]
    faces = shp.get_parts(shp.constrained_delaunay_triangles(geom))
    pts = cm(shp.get_coordinates(faces).reshape(-1, 4, 2)[:, :3], center)
    a, b, c = pts.transpose(1, 0, 2)
    area = (b[:,0]-a[:,0])*(c[:,1]-a[:,1])-(b[:,1]-a[:,1])*(c[:,0]-a[:,0])
    assert (area != 0).all() and abs(abs(area).sum()/20000 - geom.area) < .1
    pts[area > 0] = pts[area > 0, ::-1]
    vertices, indices = np.unique(pts.reshape(-1,2), axis=0, return_inverse=True)
    x, y = cm(center, origin).tolist()
    return dict(kind='backdrop', x=x, y=y, z=-15, verts=vertices.tolist(),
                tris=indices.reshape(-1,3).tolist())


def build():
    db, xy = projection()
    origin = np.round(xy(*ORIGIN), 2)
    archive = '/vsizip/' + (CACHE/'states.zip').resolve().as_posix()
    rows = db.execute("""SELECT ST_AsWKB(ST_Transform(geom, 'EPSG:4269','EPSG:32617'))
                         FROM ST_Read(?) WHERE stusps IN
                         ('AL','GA','MS','SC','NC','LA','AR','OK','TN','TX')""",
                      [archive]).fetchall()
    assert len(rows) == 10
    region = shp.union_all([shp.from_wkb(wkb) for wkb, in rows])
    # Include the Texas Gulf coast and extend past all four overview corners.
    frame = shp.segmentize(shp.box(-98.85,21.5,-73,35.7),1)
    view = shp.Polygon([xy(x,y) for x,y in frame.exterior.coords])
    assert view.contains(shp.box(*(origin+[-1070000,-545000]), *(origin+[830000,525000])))
    line = np.array(json.loads((ROOT/'border.json').read_text())[0])
    border = shp.LineString(line * [.01,-.01] + origin).simplify(60)
    # Match coast.boundary()'s 12 km strip, tucking 200 m underneath.
    region = region.intersection(view).difference(border.buffer(11800,quad_segs=3))
    region = shp.union_all([p for p in shp.get_parts(region) if p.area > 500000])
    region = shp.set_precision(region.simplify(90), .01)
    assert region.is_valid and region.disjoint(border)
    for pt in [(-85.5,31.20),(-82.4,31.4),(-88.15,31.1),(-81.1,32.1),
               (-84.39,33.75),(-93.85,32.05),(-96.0,30.2),(-97.7,26.2),(-80.84,35.22)]:
        assert shp.contains_xy(region, *xy(*pt)), pt
    for pt in [ORIGIN,(-85.5,31.04),(-85.5,30.9),(-87.1,30.),(-80.1,31.)]:
        assert not shp.contains_xy(region, *xy(*pt)), pt
    db.close()
    result = [mesh(region,origin)]
    print('km2',round(region.area/1e6), 'triangles',len(result[0]['tris']))
    (ROOT/'backdrop.json').write_text(json.dumps(result,separators=(',',':')))


if __name__ == '__main__':
    build()

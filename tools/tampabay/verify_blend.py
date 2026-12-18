"""Check that no TB terrain/apron triangle enters the airport or legacy locks."""
import json, sys, time
from pathlib import Path
from shapely.geometry import Polygon, box
from shapely.ops import unary_union
sys.path.insert(0, 'tools/tampabay')
from blend_edges import poly_local

ROOT = Path('Saved/TampaBay/out')
AREA_EPS = 1e-9
T0 = time.time()
m = json.loads((ROOT / 'manifest.json').read_text())
AP = m['airport_reserve_local']; LEG = m['legacy_world_aabb']
apw = poly_local(AP)
legw = box(*LEG)
abl = apw.bounds; lbl = legw.bounds
out = {'by_mesh': {}, 'mesh_lock_overlaps': 0, 'apron_area_m2': 0.0,
       'apron_tris': 0, 'terrain_tris': 0}
apron_geoms = []
for d in m['meshes']:
    obj = json.loads((ROOT / d['file']).read_text())
    v = obj['verts']; tris = obj['tris']
    n = 0
    if d.get('apron'):
        out['apron_tris'] += len(tris)
        for t in tris:
            p = [v[i] for i in t]
            apr = Polygon([(q[0] * 0.01, q[1] * 0.01) for q in p])
            if not apr.is_valid:
                apr = apr.buffer(0)
            apron_geoms.append(apr)
    else:
        out['terrain_tris'] += len(tris)
    for t in tris:
        p = [v[i] for i in t]
        xs = [q[0] * 0.01 for q in p]; ys = [q[1] * 0.01 for q in p]
        if max(xs) > abl[0] and min(xs) < abl[2] and max(ys) > abl[1] and min(ys) < abl[3]:
            if Polygon(list(zip(xs, ys))).intersection(apw).area > AREA_EPS:
                n += 1
        if max(xs) > lbl[0] and min(xs) < lbl[2] and max(ys) > lbl[1] and min(ys) < lbl[3]:
            if Polygon(list(zip(xs, ys))).intersection(legw).area > AREA_EPS:
                n += 1
    if n:
        out['by_mesh'][d['name']] = n
        out['mesh_lock_overlaps'] += n
if apron_geoms:
    u = unary_union(apron_geoms)
    out['apron_area_m2'] = round(u.area, 1)
    out['apron_bounds'] = [round(x, 1) for x in u.bounds]
    out['apron_intersects_ap_m2'] = round(u.intersection(apw).area, 6)
    out['apron_intersects_leg_m2'] = round(u.intersection(legw).area, 6)
out['elapsed_s'] = round(time.time() - T0, 1)
(ROOT / 'verify_blend.json').write_text(json.dumps(out, indent=1), encoding='utf-8')
print(json.dumps(out, indent=1))
assert out['mesh_lock_overlaps'] == 0
assert out.get('apron_intersects_ap_m2', 0.0) == 0.0
assert out.get('apron_intersects_leg_m2', 0.0) == 0.0

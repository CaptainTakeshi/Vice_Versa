"""Remove terrain/water mesh cells that fall inside the airport reserve."""
import json
from pathlib import Path

ROOT = Path('Saved/TampaBay/out')
WX0, WY0, INV = 2401.38, -2670.80, 0.7071067811865476
manifest = json.loads((ROOT / 'manifest.json').read_text(encoding='utf-8'))
ap = manifest['airport_reserve_local']


def local(wx_cm, wy_cm):
    cx, cy = wx_cm * 0.01, wy_cm * 0.01
    s, t = (cx - WX0) / INV, (cy - WY0) / INV
    return (s + t) * 0.5, (s - t) * 0.5


def inside_ap(verts):
    x, y = local(sum(v[0] for v in verts) / 4.0, sum(v[1] for v in verts) / 4.0)
    return ap[0] <= x <= ap[2] and ap[1] <= y <= ap[3]


removed = 0
for d in manifest['meshes']:
    path = ROOT / d['file']
    obj = json.loads(path.read_text(encoding='utf-8'))
    verts, tris = obj['verts'], obj['tris']
    nv, nt = [], []
    for k in range(0, len(verts), 4):
        cell = verts[k:k + 4]
        if len(cell) < 4 or inside_ap(cell):
            removed += 1
            continue
        base = len(nv)
        nv.extend(cell)
        nt.append([base, base + 2, base + 1])
        nt.append([base, base + 3, base + 2])
    obj['verts'], obj['tris'] = nv, nt
    path.write_text(json.dumps(obj, separators=(',', ':')), encoding='utf-8')
    d['verts'], d['tris'] = len(nv), len(nt)

(ROOT / 'manifest.json').write_text(json.dumps(manifest, indent=1), encoding='utf-8')
print('CLIP_MESHES removed_cells', removed, 'meshes', len(manifest['meshes']))

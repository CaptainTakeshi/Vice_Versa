"""Blend the airport-reserve and legacy-town edges with outside-only aprons.

Run offline before the editor mesh/HISM rebuild:
  python tools/tampabay/blend_edges.py

What it does:
  1. Clips existing TB ground/water mesh cells to outside the two apron outlines.
  2. Removes TB HISM instances whose footprints touch the apron rings.
  3. Builds graded apron meshes outside both locks:
     - Airport: +10 m at the AP boundary down to the surrounding ground/water.
     - Legacy: old ocean level (-1.2 m) up to the surrounding water/land.
No triangle or instance footprint is written inside AP or LEG.
"""
import json, math, os, shutil, time
from collections import Counter
from pathlib import Path
from shapely.geometry import Polygon, box
from shapely.geometry import MultiPolygon, GeometryCollection
from shapely.ops import triangulate

ROOT = Path('Saved/TampaBay/out')
WX0, WY0, INV = 2401.38, -2670.80, 0.7071067811865476
X0, Y0, CELL = -34200.0, -32200.0, 100.0
W_AP = 60.0
W_LEG = 80.0
Z_AP = 10.0
Z_OLD_OCEAN = -1.20
STEP = 10.0
LOCK_GAP = 0.03  # keep apron vertices just outside the locks after cm rounding
T0 = time.time()

MATS = {
    'grass': '/Game/ViceVersa/KeyLento/MI_KL_grass',
    'sand': '/Game/ViceVersa/KeyLento/MI_KL_sand2',
    'ocean': '/Game/ViceVersa/Florida/MI_FL_ocean',
    'straits': '/Game/ViceVersa/Florida/MI_FL_straits',
    'banks': '/Game/ViceVersa/Florida/MI_FL_banks',
    'shoal': '/Game/ViceVersa/Florida/MI_FL_shoal',
}


def log(*a):
    print(f'[{time.time()-T0:5.1f}s]', *a, flush=True)


def w2(x, y):
    return WX0 + (x + y) * INV, WY0 + (x - y) * INV


def l2(wx, wy):
    s, t = (wx - WX0) / INV, (wy - WY0) / INV
    return (s + t) * 0.5, (s - t) * 0.5


def poly_local(b):
    return Polygon([w2(b[0], b[1]), w2(b[2], b[1]), w2(b[2], b[3]), w2(b[0], b[3])])


def polys(g):
    if g.is_empty:
        return
    if isinstance(g, Polygon):
        yield g
    elif isinstance(g, (MultiPolygon, GeometryCollection)):
        for q in g.geoms:
            yield from polys(q)


def tri_up(a, b, c):
    nz = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    if nz < 0:
        return a, c, b
    return a, b, c


def inside_tris(poly):
    """Triangulate a 2D polygon and keep only triangles covered by it."""
    if poly.is_empty or poly.area < 1e-5:
        return []
    tol = 1e-6
    padded = poly.buffer(tol)
    out = []
    for t in triangulate(poly):
        if t.area < 1e-5:
            continue
        if padded.covers(t):
            out.append(t)
    return out


def bary_z(p, tri):
    (ax, ay, az), (bx, by, bz), (cx, cy, cz) = tri
    d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
    if abs(d) < 1e-12:
        return az
    w0 = ((by - cy) * (p[0] - cx) + (cx - bx) * (p[1] - cy)) / d
    w1 = ((cy - ay) * (p[0] - cx) + (ax - cx) * (p[1] - cy)) / d
    w2 = 1.0 - w0 - w1
    return w0 * az + w1 * bz + w2 * cz


def clip_tri(tri, allow):
    """Clip a 3D triangle by a 2D allowed polygon, keeping its z plane."""
    p = Polygon([(v[0], v[1]) for v in tri])
    if allow.covers(p):
        return [tri]
    inter = p.intersection(allow)
    res = []
    for piece in polys(inter):
        if piece.area < 1e-4:
            continue
        for t in inside_tris(piece):
            pts = list(t.exterior.coords)[:3]
            out = []
            for x, y in pts:
                out.append((x, y, bary_z((x, y), tri)))
            res.append(out)
    return res


def foot_poly(inst):
    wx, wy, _, yaw, sx, sy, _ = inst
    cx, cy = wx * 0.01, wy * 0.01
    a = math.radians(yaw)
    ux, uy = math.cos(a) * sx * 0.5, math.sin(a) * sx * 0.5
    vx, vy = -math.sin(a) * sy * 0.5, math.cos(a) * sy * 0.5
    return Polygon([(cx - ux - vx, cy - uy - vy), (cx + ux - vx, cy + uy - vy),
                    (cx + ux + vx, cy + uy + vy), (cx - ux + vx, cy - uy + vy)])


def smooth_class(name):
    if name and name.startswith('SM_TB_Water_'):
        k = name.split('SM_TB_Water_')[1]
        if k in ('deep', 'straits', 'banks', 'shoal'):
            return k
    return 'land'


def main():
    manifest = json.loads((ROOT / 'manifest.json').read_text(encoding='utf-8'))
    if manifest.get('edge_blend', {}).get('removed_instances') and not os.environ.get('TB_BLEND_FORCE'):
        raise SystemExit('Manifest already blended; restore Saved/TampaBay/backup/before_blend before rerunning.')
    ap = manifest['airport_reserve_local']
    leg = manifest['legacy_world_aabb']
    ap_box = (ap[0] - W_AP, ap[1] - W_AP, ap[2] + W_AP, ap[3] + W_AP)
    leg_box = (leg[0] - W_LEG, leg[1] - W_LEG, leg[2] + W_LEG, leg[3] + W_LEG)
    apw = poly_local(ap)
    ap_outw = poly_local(ap_box)
    legw = box(*leg)
    leg_outw = box(*leg_box)
    blockers = ap_outw.union(leg_outw)
    ring_union = blockers.difference(apw.union(legw))
    # Lock gap keeps cm-rounded apron vertices strictly outside AP and LEG.
    ap_allow = ap_outw.difference(apw.buffer(LOCK_GAP).union(legw.buffer(LOCK_GAP)))
    leg_allow = leg_outw.difference(legw.buffer(LOCK_GAP).union(apw.buffer(LOCK_GAP)).union(ap_outw))
    log('overlap', 'ap_allow', round(ap_allow.area), 'leg_allow', round(leg_allow.area),
        'ring', round(ring_union.area))

    # 1. Original terrain lookup for outer heights and materials.
    grid = {}
    original_names = set()
    for d in manifest['meshes']:
        original_names.add(d['name'])
        obj = json.loads((ROOT / d['file']).read_text(encoding='utf-8'))
        v = obj['verts']
        for k in range(0, len(v), 4):
            pts = v[k:k + 4]
            if len(pts) < 4:
                continue
            lx, ly = l2(pts[0][0] * 0.01, pts[0][1] * 0.01)
            i = round((lx - X0) / CELL)
            j = round((ly - Y0) / CELL)
            grid[(i, j)] = (d['name'], pts[0][2] * 0.01)
    log('grid', len(grid))

    def surface(wx, wy):
        lx, ly = l2(wx, wy)
        return grid.get((math.floor((lx - X0) / CELL), math.floor((ly - Y0) / CELL)))

    def outer_info(qx, qy, nx, ny):
        for dist in (2.0, 5.0, 10.0, 20.0, 35.0):
            rec = surface(qx + nx * dist, qy + ny * dist)
            if rec:
                return rec
        return ('SM_TB_Ground_city', -0.06)

    # 2. Clip existing cells to outside the apron outlines.
    keep_orig = set(original_names)
    clip_name = {'SM_TB_Apron_AP_grass': 'grass', 'SM_TB_Apron_AP_sand': 'sand',
                 'SM_TB_Apron_LEG_ocean': 'ocean', 'SM_TB_Apron_LEG_straits': 'straits',
                 'SM_TB_Apron_LEG_banks': 'banks', 'SM_TB_Apron_LEG_shoal': 'shoal',
                 'SM_TB_Apron_LEG_sand': 'sand'}
    old_defs = [d for d in manifest['meshes'] if d['name'] not in clip_name]
    new_defs = []
    bx0, by0, bx1, by1 = blockers.bounds
    removed_cells = cut_cells = 0
    for d in old_defs:
        obj = json.loads((ROOT / d['file']).read_text(encoding='utf-8'))
        v = obj['verts']; tris = obj['tris']
        nv = []; nt = []
        for k in range(0, len(v), 4):
            pts = v[k:k + 4]
            if len(pts) < 4:
                continue
            xs = [p[0] * 0.01 for p in pts]; ys = [p[1] * 0.01 for p in pts]
            if max(xs) <= bx0 or min(xs) >= bx1 or max(ys) <= by0 or min(ys) >= by1:
                base = len(nv)
                nv.extend(pts)
                nt.append([base, base + 2, base + 1]); nt.append([base, base + 3, base + 2])
                continue
            cell = Polygon(list(zip(xs, ys)))
            if not cell.intersects(blockers):
                base = len(nv)
                nv.extend(pts)
                nt.append([base, base + 2, base + 1]); nt.append([base, base + 3, base + 2])
                continue
            rem = cell.difference(blockers)
            if rem.is_empty or rem.area < 1e-4:
                removed_cells += 1
                continue
            cut_cells += 1
            zcm = pts[0][2]
            for piece in polys(rem):
                if piece.area < 1e-4:
                    continue
                for t in inside_tris(piece):
                    coords = list(t.exterior.coords)[:3]
                    tri = [(x, y, zcm) for x, y in coords]
                    tri = tri_up(*tri)
                    base = len(nv)
                    nv.extend([[int(round(x * 100)), int(round(y * 100)), int(round(zcm))] for x, y, z in tri])
                    nt.append([base, base + 1, base + 2])
        obj['verts'], obj['tris'] = nv, nt
        (ROOT / d['file']).write_text(json.dumps(obj, separators=(',', ':')), encoding='utf-8')
        d['verts'], d['tris'] = len(nv), len(nt)
        new_defs.append(d)
    log('cells clipped', cut_cells, 'removed', removed_cells)

    # 3. Remove HISM instances that touch the apron rings.
    rem_by_group = Counter()
    changed_layers = []
    total_removed = 0
    rx0, ry0, rx1, ry1 = ring_union.bounds
    for d in manifest['layers']:
        arr = json.loads((ROOT / d['file']).read_text(encoding='utf-8'))
        keep = []
        removed = 0
        for inst in arr:
            wx, wy = inst[0] * 0.01, inst[1] * 0.01
            if not (wx < rx0 - 150 or wx > rx1 + 150 or wy < ry0 - 150 or wy > ry1 + 150):
                f = foot_poly(inst)
                if f.intersects(ring_union) and f.intersection(ring_union).area > 1e-4:
                    removed += 1
                    continue
            keep.append(inst)
        if removed:
            total_removed += removed
            rem_by_group[d['group']] += removed
            changed_layers.append(d['label'])
            (ROOT / d['file']).write_text(json.dumps(keep, separators=(',', ':')), encoding='utf-8')
        d['count'] = len(keep)
    log('instances removed', total_removed, dict(rem_by_group), 'layers', len(changed_layers))

    # 4. Apron triangle builders.
    def build_ring(bounds, width, z_inner, side_bands, allow, to_world):
        x0, y0, x1, y1 = bounds
        outer = (x0 - width, x1 + width, y0 - width, y1 + width)
        sides = [
            ((x0, y0), (x1, y0), (outer[0], outer[2]), (outer[1], outer[2]), (0, -1)),  # bottom
            ((x1, y0), (x1, y1), (outer[1], outer[2]), (outer[1], outer[3]), (1, 0)),   # right
            ((x1, y1), (x0, y1), (outer[1], outer[3]), (outer[0], outer[3]), (0, 1)),   # top
            ((x0, y1), (x0, y0), (outer[0], outer[3]), (outer[0], outer[2]), (-1, 0)),  # left
        ]
        raw = []  # (mat, tri_world)
        for i0, i1, o0, o1, (nx, ny) in sides:
            dx, dy = i1[0] - i0[0], i1[1] - i0[1]
            segs = max(1, int(math.ceil(math.hypot(dx, dy) / STEP)))
            for s in range(segs):
                u0, u1 = s / segs, (s + 1) / segs
                um = (u0 + u1) * 0.5
                qx = o0[0] + (o1[0] - o0[0]) * um
                qy = o0[1] + (o1[1] - o0[1]) * um
                rec = outer_info(qx, qy, nx, ny)
                cls = smooth_class(rec[0])
                z_outer = rec[1]
                bands = side_bands(cls, z_outer)

                def pt(u, v):
                    ix = i0[0] + (i1[0] - i0[0]) * u
                    iy = i0[1] + (i1[1] - i0[1]) * u
                    ox = o0[0] + (o1[0] - o0[0]) * u
                    oy = o0[1] + (o1[1] - o0[1]) * u
                    x = ix + (ox - ix) * v
                    y = iy + (oy - iy) * v
                    z = z_inner + (z_outer - z_inner) * v
                    return to_world(x, y, z)

                for v0, v1, mat in bands:
                    if v1 - v0 <= 1e-6:
                        continue
                    a = pt(u0, v0); b = pt(u1, v0); c = pt(u1, v1); e = pt(u0, v1)
                    for tri in ((a, b, c), (a, c, e)):
                        raw.append((mat, tri_up(*tri)))
        # Clip to the allowed polygon (excludes both locks and the other apron).
        out = {}
        for mat, tri in raw:
            for piece in clip_tri(tri, allow):
                if abs((piece[1][0] - piece[0][0]) * (piece[2][1] - piece[0][1]) -
                       (piece[1][1] - piece[0][1]) * (piece[2][0] - piece[0][0])) < 1e-6:
                    continue
                out.setdefault(mat, []).append(tri_up(*piece))
        return out

    def ap_bands(cls, z_outer):
        if cls == 'land':
            return [(0.0, 1.0, 'grass')]
        return [(0.0, 0.82, 'grass'), (0.82, 1.0, 'sand')]

    def leg_bands(cls, z_outer):
        if cls == 'deep':
            return [(0.0, 1.0, 'ocean')]
        if cls == 'straits':
            return [(0.0, 0.35, 'ocean'), (0.35, 1.0, 'straits')]
        if cls == 'banks':
            return [(0.0, 0.25, 'ocean'), (0.25, 0.55, 'straits'), (0.55, 1.0, 'banks')]
        if cls == 'shoal':
            return [(0.0, 0.20, 'ocean'), (0.20, 0.45, 'straits'), (0.45, 0.70, 'banks'),
                    (0.70, 1.0, 'shoal')]
        return [(0.0, 0.30, 'ocean'), (0.30, 0.55, 'shoal'), (0.55, 1.0, 'sand')]

    def ap_world(x, y, z):
        wx, wy = w2(x, y)
        return (wx, wy, z)

    def leg_world(x, y, z):
        return (x, y, z)

    ap_tris = build_ring(ap, W_AP, Z_AP, ap_bands, ap_allow, ap_world)
    leg_tris = build_ring(leg, W_LEG, Z_OLD_OCEAN, leg_bands, leg_allow, leg_world)
    log('apron tris', {k: len(v) for k, v in ap_tris.items()},
        {k: len(v) for k, v in leg_tris.items()})

    # 5. Write apron mesh files and add defs.
    apron_plan = [
        ('SM_TB_Apron_AP_grass', 'grass', ap_tris.get('grass', []), 'BlockAll'),
        ('SM_TB_Apron_AP_sand', 'sand', ap_tris.get('sand', []), 'BlockAll'),
        ('SM_TB_Apron_LEG_ocean', 'ocean', leg_tris.get('ocean', []), 'NoCollision'),
        ('SM_TB_Apron_LEG_straits', 'straits', leg_tris.get('straits', []), 'NoCollision'),
        ('SM_TB_Apron_LEG_banks', 'banks', leg_tris.get('banks', []), 'NoCollision'),
        ('SM_TB_Apron_LEG_shoal', 'shoal', leg_tris.get('shoal', []), 'NoCollision'),
        ('SM_TB_Apron_LEG_sand', 'sand', leg_tris.get('sand', []), 'BlockAll'),
    ]
    apron_names = []
    apron_tris = 0
    for name, mat_key, tris, collision in apron_plan:
        if not tris:
            continue
        v = []; t = []; index = {}
        for tri in tris:
            ids = []
            for (x, y, z) in tri:
                key = (int(round(x * 100)), int(round(y * 100)), int(round(z * 100)))
                idx = index.get(key)
                if idx is None:
                    idx = len(v); index[key] = idx; v.append(list(key))
                ids.append(idx)
            t.append(ids)
        obj = {'name': name, 'material': MATS[mat_key], 'verts': v, 'tris': t}
        fp = ROOT / 'meshes' / (name + '.json')
        fp.write_text(json.dumps(obj, separators=(',', ':')), encoding='utf-8')
        new_defs.append({'name': name, 'material': MATS[mat_key],
                         'file': f'meshes/{name}.json', 'verts': len(v), 'tris': len(t),
                         'collision': collision, 'apron': True})
        apron_names.append(name)
        apron_tris += len(t)
    manifest['meshes'] = new_defs
    manifest['counts']['meshes'] = len(new_defs)
    manifest['counts']['instances'] = sum(d['count'] for d in manifest['layers'])
    manifest['edge_blend'] = {
        'ap_width_m': W_AP, 'leg_width_m': W_LEG, 'ap_edge_z_m': Z_AP,
        'leg_inner_z_m': Z_OLD_OCEAN, 'removed_instances': total_removed,
        'removed_by_group': dict(rem_by_group), 'changed_layers': changed_layers,
        'clipped_cells': cut_cells, 'removed_cells': removed_cells,
        'apron_meshes': apron_names, 'apron_tris': apron_tris,
    }
    (ROOT / 'manifest.json').write_text(json.dumps(manifest, indent=1), encoding='utf-8')
    meta_paths = [Path('Content/ViceVersa/TampaBay/Data/tampa_meta.json'),
                  ROOT / 'processed' / 'tampa_meta.json']
    for meta_path in meta_paths:
        if meta_path.exists():
            meta = json.loads(meta_path.read_text(encoding='utf-8'))
            meta['counts'] = manifest['counts']
            meta['edge_blend'] = manifest['edge_blend']
            meta_path.write_text(json.dumps(meta, indent=1), encoding='utf-8')
    log('APRON', apron_names, 'tris', apron_tris)
    log('DONE instances', manifest['counts']['instances'], 'meshes', len(new_defs),
        'changed_layers', len(changed_layers))


if __name__ == '__main__':
    main()

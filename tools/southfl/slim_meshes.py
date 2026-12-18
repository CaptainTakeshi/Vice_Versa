"""Merge the flat South Florida terrain quads into larger rectangles (offline).

Every ground_* and water_* mesh in Saved/SouthFL/out/meshes is a set of flat
100 m x 100 m quads at one height, one material per mesh. Neighbouring cells of
the same mesh are merged into greedy rectangles, so the surface, the material
and the world-space UVs (uv = world cm x 0.0001, same as editor_apply.py) stay the same while the vertex and
triangle counts drop by an order of magnitude.

Reads  Saved/SouthFL/out/meshes/SM_SF_*.json
Writes Saved/SouthFL/out/meshes_slim/SM_SF_*.json and summary.json
       (summary.json lists every rebuilt mesh with old/new vert and tri counts)
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path('Saved/SouthFL/out')
SRC = ROOT / 'meshes'
DST = ROOT / 'meshes_slim'

CELL = 100.0
SF_X0, SF_Y0 = -40000.0, -332200.0
INV = 0.7071067811865476
WX0, WY0 = 2401.38, -2670.80


def world(x, y):
    return WX0 + (x + y) * INV, WY0 + (x - y) * INV


def to_cell(wx_cm, wy_cm):
    wx = wx_cm / 100.0
    wy = wy_cm / 100.0
    s = (wx - WX0) / INV
    d = (wy - WY0) / INV
    x = (s + d) * 0.5
    y = (s - d) * 0.5
    return int(round((x - SF_X0) / CELL)), int(round((y - SF_Y0) / CELL))


def corner(i, j, z_cm):
    wx, wy = world(SF_X0 + i * CELL, SF_Y0 + j * CELL)
    return [int(round(wx * 100.0)), int(round(wy * 100.0)), z_cm]


def slim_mesh(name, data):
    verts = data['verts']
    tris = data['tris']
    nq = len(verts) // 4
    assert len(verts) == nq * 4 and len(tris) == nq * 2, (name, len(verts), len(tris))
    z_cm = verts[0][2]
    cells = set()
    for k in range(nq):
        b = 4 * k
        q = verts[b:b + 4]
        assert q[0][2] == z_cm and q[1][2] == z_cm and q[2][2] == z_cm and q[3][2] == z_cm, name
        assert tris[2 * k] == [b, b + 2, b + 1] and tris[2 * k + 1] == [b, b + 3, b + 2], (name, k, tris[2 * k:2 * k + 2])
        i, j = to_cell(q[0][0], q[0][1])
        exp = [corner(i, j, z_cm), corner(i + 1, j, z_cm), corner(i + 1, j + 1, z_cm), corner(i, j + 1, z_cm)]
        assert q == exp, (name, k, q, exp)
        assert (i, j) not in cells, (name, 'duplicate cell', i, j)
        cells.add((i, j))

    rows = {}
    for i, j in cells:
        rows.setdefault(j, []).append(i)
    for j in rows:
        rows[j].sort()

    visited = set()
    rects = []
    for j in sorted(rows):
        for i in rows[j]:
            if (i, j) in visited:
                continue
            w = 1
            while (i + w, j) in cells and (i + w, j) not in visited:
                w += 1
            h = 1
            while True:
                jj = j + h
                ok = True
                for x in range(w):
                    if (i + x, jj) not in cells or (i + x, jj) in visited:
                        ok = False
                        break
                if not ok:
                    break
                h += 1
            for dy in range(h):
                for dx in range(w):
                    visited.add((i + dx, j + dy))
            rects.append((i, j, w, h))
    assert len(visited) == len(cells), (name, len(visited), len(cells))

    out_v = []
    out_t = []
    for i, j, w, h in rects:
        b = len(out_v)
        out_v.append(corner(i, j, z_cm))
        out_v.append(corner(i + w, j, z_cm))
        out_v.append(corner(i + w, j + h, z_cm))
        out_v.append(corner(i, j + h, z_cm))
        out_t.append([b, b + 2, b + 1])
        out_t.append([b, b + 3, b + 2])
    return {'name': name, 'material': data['material'], 'verts': out_v, 'tris': out_t}, len(cells)


def main():
    DST.mkdir(parents=True, exist_ok=True)
    names = sorted(n[:-5] for n in os.listdir(SRC) if n.endswith('.json'))
    summary = []
    tot_old_v = tot_new_v = tot_old_t = tot_new_t = 0
    skipped = []
    for name in names:
        if name.endswith('_collision'):
            skipped.append(name)
            continue
        data = json.loads((SRC / (name + '.json')).read_text(encoding='utf-8'))
        slim, ncells = slim_mesh(name, data)
        (DST / (name + '.json')).write_text(json.dumps(slim, separators=(',', ':')), encoding='utf-8')
        ov, ot = len(data['verts']), len(data['tris'])
        nv, nt = len(slim['verts']), len(slim['tris'])
        tot_old_v += ov; tot_new_v += nv; tot_old_t += ot; tot_new_t += nt
        summary.append({'name': name, 'cells': ncells, 'rects': nv // 4, 'old_verts': ov, 'new_verts': nv,
                        'old_tris': ot, 'new_tris': nt})
    (DST / 'summary.json').write_text(json.dumps({'meshes': summary, 'skipped': skipped}, indent=0), encoding='utf-8')
    print('meshes slimmed', len(summary), 'skipped collision', len(skipped))
    print('verts', tot_old_v, '->', tot_new_v, 'ratio', round(tot_old_v / max(1, tot_new_v), 1))
    print('tris ', tot_old_t, '->', tot_new_t, 'ratio', round(tot_old_t / max(1, tot_new_t), 1))
    worst = sorted(summary, key=lambda s: -s['new_verts'])[:8]
    for s in worst:
        print('  big:', s['name'], 'cells', s['cells'], 'rects', s['rects'], 'verts', s['old_verts'], '->', s['new_verts'])
    # Estimated GPU vertex/index buffer saving: 28 B per vertex (pos 12, packed normal/tangent 8, UV 8), 12 B per triangle (3 x 4 B index).
    save_mb = ((tot_old_v - tot_new_v) * 28 + (tot_old_t - tot_new_t) * 12) / 1e6
    print('estimated vertex+index buffer saving MB', round(save_mb, 1))


if __name__ == '__main__':
    main()

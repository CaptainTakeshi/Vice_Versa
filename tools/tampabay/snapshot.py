import unreal as u, json, hashlib, math
from pathlib import Path

saved = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir()))
out = saved / 'TampaBay' / 'out'
out.mkdir(parents=True, exist_ok=True)
A = u.get_editor_subsystem(u.EditorActorSubsystem)
E = u.get_editor_subsystem(u.UnrealEditorSubsystem)
W = E.get_editor_world()
assert W.get_name() == 'L_ViceVersa', W.get_name()
actors = A.get_all_level_actors()

def rv(a):
    return [round(v, 2) for v in a.get_actor_location().to_tuple()]

def rr(a):
    r = a.get_actor_rotation()
    return [round(r.pitch, 2), round(r.yaw, 2), round(r.roll, 2)]

def rs(a):
    return [round(v, 4) for v in a.get_actor_scale3d().to_tuple()]

def comps(a):
    res = []
    for c in a.get_components_by_class(u.StaticMeshComponent):
        try:
            mats = [m.get_path_name().split('.')[0] if m else None for m in c.get_materials()]
        except Exception:
            mats = []
        d = {'cls': c.get_class().get_name(), 'mesh': c.static_mesh.get_path_name() if c.static_mesh else None, 'mats': mats}
        if isinstance(c, u.InstancedStaticMeshComponent):
            d['count'] = c.get_instance_count()
        res.append(d)
    return res

def rec(a):
    return {'label': a.get_actor_label(), 'class': a.get_class().get_name(), 'loc': rv(a), 'rot': rr(a), 'scale': rs(a), 'comps': comps(a)}

# Airport snapshot: all VVA_ actors and VV_Jet actors.
airport = [rec(a) for a in actors if a.get_actor_label().startswith(('VVA_', 'VV_Jet'))]
airport.sort(key=lambda x: x['label'])
apath = out / 'airport_before.json'
apath.write_text(json.dumps(airport, separators=(',', ':')), encoding='utf-8')
adig = hashlib.sha256(apath.read_bytes()).hexdigest()
(out / 'airport_before.sha256').write_text(adig + '  airport_before.json\n', encoding='utf-8')

# All actor labels by prefix.
from collections import Counter
pref = Counter(a.get_actor_label().split('_')[0] for a in actors)
# VV_ actors summary + union bounds near world origin.
vv = [a for a in actors if a.get_actor_label().startswith('VV_')]
near = []
for a in vv:
    x, y, z = a.get_actor_location().to_tuple()
    if abs(x) < 80000 and abs(y) < 80000:
        near.append(a)
def bounds_union(lst):
    if not lst:
        return None
    xs0 = ys0 = zs0 = 1e18
    xs1 = ys1 = zs1 = -1e18
    for a in lst:
        o, e = a.get_actor_bounds(False)
        xs0 = min(xs0, o.x - e.x); ys0 = min(ys0, o.y - e.y); zs0 = min(zs0, o.z - e.z)
        xs1 = max(xs1, o.x + e.x); ys1 = max(ys1, o.y + e.y); zs1 = max(zs1, o.z + e.z)
    return [[round(v / 100, 1) for v in (xs0, ys0, zs0)], [round(v / 100, 1) for v in (xs1, ys1, zs1)]]
vv_near_info = {'count': len(near), 'bounds_m': bounds_union(near), 'labels': sorted([a.get_actor_label() for a in near])[:80]}
vv_far_bounds = bounds_union([a for a in vv if a not in near])

# FL actors summary and candidate templates.
fl = [a for a in actors if a.get_actor_label().startswith('FL_')]
templates = {}
for a in fl:
    for c in a.get_components_by_class(u.StaticMeshComponent):
        if isinstance(c, u.InstancedStaticMeshComponent) and c.get_instance_count() > 0:
            t = c.get_instance_transform(0, True)
            key = (c.static_mesh.get_path_name() if c.static_mesh else None)
            templates.setdefault(a.get_actor_label(), {
                'label': a.get_actor_label(), 'class': a.get_class().get_name(), 'loc': rv(a), 'rot': rr(a),
                'comp_cls': c.get_class().get_name(), 'mesh': key,
                'mats': [m.get_path_name().split('.')[0] if m else None for m in c.get_materials()],
                'count': c.get_instance_count(),
                'inst0': {'loc': [round(v, 2) for v in t.translation.to_tuple()], 'scale': [round(v, 3) for v in t.scale3d.to_tuple()], 'rot': [round(t.rotation.rotator().pitch, 2), round(t.rotation.rotator().yaw, 2), round(t.rotation.rotator().roll, 2)]},
            })
# Pick useful templates: roads, blocks, skyline, freight, farms, canopy, palms, marinas, beacons, water/ground.
want_pref = ('FL_Streets_road_Cube', 'FL_Streets_road_Cylinder', 'FL_Streets_lane_', 'FL_Streets_sidewalk_', 'FL_Blocks_chalk_Cube_Near', 'FL_Blocks_peach_Cube_Solid', 'FL_Skyline_', 'FL_Freight_', 'FL_Farms_', 'FL_Canopy_green_Cone', 'FL_Canopy_green_Pebble', 'FL_Palms_bark', 'FL_Palms_shade', 'FL_Marinas_blue', 'FL_Beacons_red_Cylinder', 'FL_Beacons_chalk_Cylinder', 'FL_Ground_', 'FL_Water_', 'FL_Terminals_', 'FL_Airfield_', 'FL_Relocated')
for label in sorted(templates):
    if label.startswith(want_pref) and not any(k in label for k in ('_Skyl',)):
        templates[label] = templates[label]
# Flat ground actors.
ground = []
for a in fl:
    for c in a.get_components_by_class(u.StaticMeshComponent):
        if not isinstance(c, u.InstancedStaticMeshComponent) and c.static_mesh:
            ground.append({'label': a.get_actor_label(), 'cls': a.get_class().get_name(), 'mesh': c.static_mesh.get_path_name(), 'mats': [m.get_path_name().split('.')[0] if m else None for m in c.get_materials()], 'loc': rv(a), 'bounds': bounds_union([a])})
flat_labels = sorted(set(g['label'] for g in ground))
# Save a compact full FL component summary.
flsum = {}
for a in fl:
    for c in a.get_components_by_class(u.StaticMeshComponent):
        flsum[a.get_actor_label()] = {'n': c.get_instance_count() if isinstance(c, u.InstancedStaticMeshComponent) else 1, 'mesh': (c.static_mesh.get_path_name().split('.')[-1] if c.static_mesh else None), 'mat': ([m.get_path_name().split('.')[-1] if m else None for m in c.get_materials()][:1])}
(out / 'fl_summary.json').write_text(json.dumps(flsum, separators=(',', ':')), encoding='utf-8')

mi_fl = sorted([a.split('/')[-1].split('.')[0] for a in u.EditorAssetLibrary.list_assets('/Game/ViceVersa/Florida', recursive=False) if 'MI_FL_' in a])
basic = {}
for p in ['/Engine/BasicShapes/Cube.Cube', '/Engine/BasicShapes/Cylinder.Cylinder', '/Engine/BasicShapes/Cone.Cone', '/Engine/BasicShapes/Plane.Plane', '/Game/ViceVersa/KeyLento/SM_KL_Pebble.SM_KL_Pebble', '/Game/ViceVersa/KeyLento/SM_KL_Fan.SM_KL_Fan']:
    basic[p] = u.EditorAssetLibrary.does_asset_exist(p)
report = {
    'actor_count': len(actors), 'prefix': dict(pref),
    'airport_actor_count': len(airport), 'airport_digest': adig,
    'vv_near': vv_near_info, 'vv_far_bounds_m': vv_far_bounds,
    'fl_count': len(fl), 'flat_labels': flat_labels,
    'ground': ground[:16], 'mi_fl': mi_fl, 'basic': basic,
    'templates': {k: templates[k] for k in sorted(templates) if k.startswith(('FL_Streets_road_Cube', 'FL_Streets_road_Cylinder', 'FL_Streets_lane_', 'FL_Streets_sidewalk_', 'FL_Blocks_chalk_Cube_Near', 'FL_Blocks_peach', 'FL_Skyline_', 'FL_Freight_', 'FL_Farms_', 'FL_Canopy_green_', 'FL_Palms_bark', 'FL_Palms_shade', 'FL_Marinas_', 'FL_Beacons_'))},
}
(out / 'editor_before.json').write_text(json.dumps(report, indent=1), encoding='utf-8')
print('SNAP_OK actors', len(actors), 'VVA', len(airport), 'FL', len(fl), 'VV', len(vv), 'near', len(near))
print('VV_NEAR', vv_near_info['bounds_m'], vv_near_info['labels'][:25])
print('GROUND', [(g['label'], g['mesh'].split('.')[-1], g['mats']) for g in ground[:10]])
print('TPL', list(report['templates'])[:12])
print('MI_FL', len(mi_fl), mi_fl)
print('BASIC', basic)

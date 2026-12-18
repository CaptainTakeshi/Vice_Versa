"""Apply the Tampa Bay data to the live L_ViceVersa level.

Run inside the editor with MODE set:
  MODE='meshes'      create/update ground and water static meshes
  MODE='hism_road'   create road HISM actors
  MODE='hism_building'
  MODE='hism_other'  trees, fields, landmarks
  MODE='labels'      town name signs
  MODE='hide_old'    hide the old fictional FL_* backdrop
  MODE='verify'      airport/legacy checks and counts
  MODE='preview'     top-down screenshot
"""
import unreal as u, json, math, hashlib, time, sys
from pathlib import Path
PROJ = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJ / 'tools' / 'tampabay'))
from locks import inst_hits_locks

saved = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir()))
root = saved / 'TampaBay' / 'out'
manifest = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
A = u.get_editor_subsystem(u.EditorActorSubsystem)
E = u.get_editor_subsystem(u.UnrealEditorSubsystem)
L = u.EditorAssetLibrary
W = E.get_editor_world()
assert W.get_name() == 'L_ViceVersa', W.get_name()
assert not E.get_game_world(), 'Stop PIE before the build'
actors = {a.get_actor_label(): a for a in A.get_all_level_actors()}
ROOT = '/Game/ViceVersa/TampaBay/'
MODE = globals().get('MODE', 'verify')
GROUP = globals().get('GROUP', '')
START = int(globals().get('START', 0))
END = int(globals().get('END', 999999))
T0 = time.time()

def log(*a):
    print(f'[{time.time()-T0:6.1f}s]', *a, flush=True)

def load_mat(path):
    m = u.load_object(None, path)
    assert m is not None, path
    return m

def load_mesh(shape, d=None):
    if shape == 'Cube':
        flat = d and (d['group'] == 'Field' or 'lane' in d['label'] or
                      (d['group'] == 'Building' and 'roof' in d['label']) or
                      (d['group'] == 'Road' and 'road' in d['label']))
        shape = 'QuadTop' if flat else 'Box'
    elif shape == 'Cone':
        shape = 'Cone8'
    paths = {'Box': ROOT + 'Shapes/SM_TB_Box.SM_TB_Box',
             'QuadTop': ROOT + 'Shapes/SM_TB_QuadTop.SM_TB_QuadTop',
             'Cone8': ROOT + 'Shapes/SM_TB_Cone8.SM_TB_Cone8',
             'Cylinder': '/Engine/BasicShapes/Cylinder.Cylinder',
             'Pebble': '/Game/ViceVersa/KeyLento/SM_KL_Pebble.SM_KL_Pebble',
             'Fan': '/Game/ViceVersa/KeyLento/SM_KL_Fan.SM_KL_Fan'}
    m = u.load_object(None, paths[shape])
    assert m is not None, shape
    return m

def make_mesh(defn):
    name = defn['name']
    path = ROOT + name
    obj = L.load_asset(path) if L.does_asset_exist(path) else None
    data = json.loads((root / defn['file']).read_text(encoding='utf-8'))
    verts = data['verts']; tris = data['tris']
    # Static mesh tangents need a UV channel; use a planar map in metres.
    uvs = [(v[0] * 0.0001, v[1] * 0.0001) for v in verts]
    m = u.DynamicMesh(); buf = u.GeometryScriptSimpleMeshBuffers()
    buf.set_editor_properties(dict(vertices=[tuple(v) for v in verts], triangles=[tuple(t) for t in tris], uv0=uvs))
    u.GeometryScript_MeshEdits.append_buffers_to_mesh(m, buf)
    if not obj:
        opt = u.GeometryScriptCreateNewStaticMeshAssetOptions()
        opt.set_editor_properties(dict(enable_nanite=False, enable_recompute_normals=True,
                                       enable_recompute_tangents=False, enable_collision=False))
        obj, res = u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(m, path, opt)
        assert obj and res == u.GeometryScriptOutcomePins.SUCCESS, (name, res)
        log('CREATED', name, len(tris))
    else:
        opt = u.GeometryScriptCopyMeshToAssetOptions(enable_recompute_normals=True,
                                                     enable_recompute_tangents=False)
        _, res = u.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(m, obj, opt, u.GeometryScriptMeshWriteLOD())
        assert res == u.GeometryScriptOutcomePins.SUCCESS, (name, res)
        log('UPDATED', name, len(tris))
    obj.set_material(0, load_mat(defn['material']))
    assert L.save_loaded_asset(obj, False)
    return obj

def make_shape(name, verts, tris):
    path = ROOT + 'Shapes/' + name
    obj = L.load_asset(path) if L.does_asset_exist(path) else None
    m = u.DynamicMesh(); buf = u.GeometryScriptSimpleMeshBuffers()
    uvs = [(v[0] * 0.01, v[1] * 0.01) for v in verts]
    buf.set_editor_properties(dict(vertices=[tuple(v) for v in verts], triangles=[tuple(t) for t in tris], uv0=uvs))
    u.GeometryScript_MeshEdits.append_buffers_to_mesh(m, buf)
    if not obj:
        opt = u.GeometryScriptCreateNewStaticMeshAssetOptions()
        opt.set_editor_properties(dict(enable_nanite=False, enable_recompute_normals=True,
                                       enable_recompute_tangents=False, enable_collision=False))
        obj, res = u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(m, path, opt)
        assert obj and res == u.GeometryScriptOutcomePins.SUCCESS, (name, res)
        log('SHAPE_CREATED', name, len(tris))
    else:
        opt = u.GeometryScriptCopyMeshToAssetOptions(enable_recompute_normals=True,
                                                     enable_recompute_tangents=False)
        _, res = u.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(m, obj, opt, u.GeometryScriptMeshWriteLOD())
        assert res == u.GeometryScriptOutcomePins.SUCCESS, (name, res)
        log('SHAPE_UPDATED', name, len(tris))
    obj.set_material(0, load_mat('/Game/ViceVersa/KeyLento/MI_KL_chalk'))
    assert L.save_loaded_asset(obj, False)
    return obj

def terrain_actor(defn, mesh):
    label = 'TB_' + defn['name'].replace('SM_TB_', '')
    a = actors.get(label)
    if a is None:
        a = A.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 0), u.Rotator())
        a.set_actor_label(label)
        a.set_folder_path('TampaBay/Terrain')
        a.set_editor_property('tags', ['TampaBay', 'TB_Terrain'])
        actors[label] = a
    c = a.static_mesh_component
    c.set_static_mesh(mesh)
    c.set_material(0, load_mat(defn['material']))
    collision = defn.get('collision') or ('NoCollision' if defn['name'].startswith('SM_TB_Water') else 'BlockAll')
    c.set_collision_profile_name(collision)
    try:
        c.set_editor_property('cast_shadow', False)
    except Exception:
        pass
    return a

if MODE == 'shapes':
    box_v = [(-50, -50, -50), (50, -50, -50), (50, 50, -50), (-50, 50, -50),
             (-50, -50, 50), (50, -50, 50), (50, 50, 50), (-50, 50, 50)]
    box_t = [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
             (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)]
    quad_v = [(-50, -50, 50), (50, -50, 50), (50, 50, 50), (-50, 50, 50)]
    quad_t = [(0, 1, 2), (0, 2, 3)]
    cone_v = [(0, 0, 50)] + [(50 * math.cos(2 * math.pi * i / 8), 50 * math.sin(2 * math.pi * i / 8), -50) for i in range(8)] + [(0, 0, -50)]
    cone_t = []
    for i in range(8):
        cone_t.append((0, 1 + i, 1 + (i + 1) % 8))
        cone_t.append((9, 1 + (i + 1) % 8, 1 + i))
    make_shape('SM_TB_Box', box_v, box_t)
    make_shape('SM_TB_QuadTop', quad_v, quad_t)
    make_shape('SM_TB_Cone8', cone_v, cone_t)
    assert u.get_editor_subsystem(u.LevelEditorSubsystem).save_current_level()
    log('SHAPES_DONE')

elif MODE == 'meshes':
    for d in manifest['meshes'][START:END]:
        mesh = make_mesh(d)
        terrain_actor(d, mesh)
    assert u.get_editor_subsystem(u.LevelEditorSubsystem).save_current_level()
    log('MESHES_DONE', len(manifest['meshes'][START:END]))

elif MODE.startswith('hism'):
    cls = u.load_object(None, '/Game/ViceVersa/KeyLento/BP_KL_Layer.BP_KL_Layer_C')
    assert cls is not None
    group_filter = {'hism_road': 'Road', 'hism_building': 'Building', 'hism_other': ('Tree', 'Field', 'Landmark')}[MODE]
    defs = [d for d in manifest['layers'] if d['group'] in ((group_filter,) if isinstance(group_filter, str) else group_filter)]
    only = set(globals().get('ONLY', []))
    if only:
        defs = [d for d in defs if d['label'] in only]
    defs = defs[START:END]
    total = 0
    for d in defs:
        label = d['label']
        a = actors.get(label)
        if a is None:
            a = A.spawn_actor_from_class(cls, u.Vector(0, 0, 0), u.Rotator())
            a.set_actor_label(label)
            a.set_folder_path('TampaBay/' + d['group'])
            a.set_editor_property('tags', ['TampaBay', 'TB_Layer', d['group']])
            actors[label] = a
        c = a.get_component_by_class(u.InstancedStaticMeshComponent)
        assert c is not None, label
        c.clear_instances()
        c.set_static_mesh(load_mesh(d['mesh'], d))
        c.set_material(0, load_mat(d['material']))
        c.set_collision_profile_name('NoCollision')
        try:
            c.set_editor_property('cast_shadow', False)
        except Exception:
            pass
        arr = json.loads((root / d['file']).read_text(encoding='utf-8'))
        bad = sum(1 for v in arr if inst_hits_locks(v, manifest['airport_reserve_local'], manifest['legacy_world_aabb']))
        assert bad == 0, (label, bad)
        chunk = 8000
        for k in range(0, len(arr), chunk):
            ts = []
            for wx, wy, wz, yaw, sx, sy, sz in arr[k:k + chunk]:
                ts.append(u.Transform(u.Vector(wx, wy, wz), u.Rotator(pitch=0.0, yaw=yaw, roll=0.0),
                                     u.Vector(sx, sy, sz)))
            c.add_instances(ts, False)
        total += len(arr)
        log('LAYER', label, len(arr), c.get_instance_count())
    assert u.get_editor_subsystem(u.LevelEditorSubsystem).save_current_level()
    log('HISM_DONE', MODE, len(defs), total)

elif MODE == 'labels':
    for item in manifest['labels']:
        x, y = (item['lon'] - 82.5332475) * 98382.5 + 144.0, (item['lat'] - 27.9754694) * 110818.6 - 505.0
        wx = 240138.0 + (x + y) * 70.710678
        wy = -267080.0 + (x - y) * 70.710678
        label = 'TB_Label_' + ''.join(ch if ch.isalnum() else '_' for ch in item['name'])
        a = actors.get(label)
        if a is None:
            a = A.spawn_actor_from_class(u.TextRenderActor, u.Vector(wx, wy, 30.0), u.Rotator(pitch=90.0, yaw=135.0, roll=0.0))
            a.set_actor_label(label)
            a.set_folder_path('TampaBay/Labels')
            a.set_editor_property('tags', ['TampaBay', 'TB_Label'])
            actors[label] = a
        c = a.get_component_by_class(u.TextRenderComponent)
        c.set_text(item['name'])
        c.set_world_size(320.0)
        c.set_text_render_color(u.Color(48, 52, 56, 255))
        try:
            c.set_horizontal_alignment(u.HorizontalTextAligment.EHTA_CENTER)
        except Exception:
            pass
    assert u.get_editor_subsystem(u.LevelEditorSubsystem).save_current_level()
    log('LABELS_DONE', len(manifest['labels']))

elif MODE == 'hide_old':
    hidden = 0
    for label, a in list(actors.items()):
        if label.startswith('FL_') and not label.startswith(('FL_Terminals_', 'FL_Airfield_')):
            a.set_actor_hidden_in_game(True)
            try:
                a.set_is_temporarily_hidden_in_editor(True)
            except Exception:
                pass
            try:
                a.set_actor_enable_collision(False)
            except Exception:
                pass
            hidden += 1
    sky = actors.get('VV_Sky')
    if sky:
        sky.static_mesh_component.set_visibility(False)
    assert u.get_editor_subsystem(u.LevelEditorSubsystem).save_current_level()
    log('HIDDEN_OLD', hidden)

elif MODE == 'trim_instances':
    # Remove only the instances that fall in the new apron rings, by index.
    backup = saved / 'TampaBay' / 'backup' / 'before_blend' / 'instances'
    changed = set(manifest['edge_blend']['changed_layers'])
    total = 0
    for d in manifest['layers']:
        if d['label'] not in changed:
            continue
        old = json.loads((backup / Path(d['file']).name).read_text(encoding='utf-8'))
        new = json.loads((root / d['file']).read_text(encoding='utf-8'))
        a = actors.get(d['label'])
        assert a is not None, d['label']
        c = a.get_component_by_class(u.InstancedStaticMeshComponent)
        assert c.get_instance_count() == len(old), (d['label'], c.get_instance_count(), len(old))
        removed = []
        j = 0
        for i, inst in enumerate(old):
            if j < len(new) and inst == new[j]:
                j += 1
            else:
                removed.append(i)
        assert j == len(new), (d['label'], j, len(new))
        for idx in removed[:3] + removed[-3:]:
            t = c.get_instance_transform(idx, True).translation
            assert abs(t.x - old[idx][0]) < 1.0 and abs(t.y - old[idx][1]) < 1.0, (d['label'], idx)
        if removed:
            c.remove_instances(removed)
            assert c.get_instance_count() == len(new), (d['label'], c.get_instance_count(), len(new))
            total += len(removed)
            log('TRIMMED', d['label'], len(removed), c.get_instance_count())
    assert u.get_editor_subsystem(u.LevelEditorSubsystem).save_current_level()
    log('TRIM_INSTANCES_DONE', total)

elif MODE == 'verify_locks':
    ap = manifest['airport_reserve_local']; leg = manifest['legacy_world_aabb']
    total = bad = 0
    for a in A.get_all_level_actors():
        if not a.get_actor_label().startswith('TB_'):
            continue
        for c in a.get_components_by_class(u.InstancedStaticMeshComponent):
            for i in range(c.get_instance_count()):
                t = c.get_instance_transform(i, True)
                r = t.rotation.rotator()
                inst = [t.translation.x, t.translation.y, t.translation.z, r.yaw,
                        t.scale3d.x, t.scale3d.y, t.scale3d.z]
                total += 1
                if inst_hits_locks(inst, ap, leg):
                    bad += 1
    report = {'tb_instances': total, 'locked_overlaps': bad}
    (root / 'verify_locks.json').write_text(json.dumps(report, indent=1), encoding='utf-8')
    log('VERIFY_LOCKS', json.dumps(report))
    assert bad == 0, 'NEW GEOMETRY IN LOCKED AREA'

elif MODE == 'verify':
    # Airport actors must be identical to the before snapshot (same record format).
    def rr(a):
        r = a.get_actor_rotation()
        return [round(r.pitch, 2), round(r.yaw, 2), round(r.roll, 2)]
    def comps(a):
        res = []
        for c in a.get_components_by_class(u.StaticMeshComponent):
            mats = [m.get_path_name().split('.')[0] if m else None for m in c.get_materials()]
            d = {'cls': c.get_class().get_name(), 'mesh': c.static_mesh.get_path_name() if c.static_mesh else None, 'mats': mats}
            if isinstance(c, u.InstancedStaticMeshComponent):
                d['count'] = c.get_instance_count()
            res.append(d)
        return res
    def rec_airport(a):
        return {'label': a.get_actor_label(), 'class': a.get_class().get_name(),
                'loc': [round(v, 2) for v in a.get_actor_location().to_tuple()], 'rot': rr(a),
                'scale': [round(v, 4) for v in a.get_actor_scale3d().to_tuple()], 'comps': comps(a)}
    now = sorted([rec_airport(a) for a in A.get_all_level_actors() if a.get_actor_label().startswith(('VVA_', 'VV_Jet'))], key=lambda x: x['label'])
    before = json.loads((root / 'airport_before.json').read_text(encoding='utf-8'))
    before = sorted(before, key=lambda x: x['label'])
    airport_ok = now == before
    airport_diff = sum(1 for a, b in zip(now, before) if a != b) + abs(len(now) - len(before))
    # Legacy town keeps the compact list format used by its snapshot.
    def rec_legacy(a):
        cs = []
        for c in a.get_components_by_class(u.StaticMeshComponent):
            cs.append([c.get_class().get_name(), c.static_mesh.get_path_name() if c.static_mesh else None,
                       c.get_instance_count() if isinstance(c, u.InstancedStaticMeshComponent) else 1])
        return [a.get_actor_label(), a.get_class().get_name(),
                [round(v, 2) for v in a.get_actor_location().to_tuple()],
                [round(v, 2) for v in a.get_actor_rotation().to_tuple()],
                [round(v, 4) for v in a.get_actor_scale3d().to_tuple()], cs]
    legacy_now = sorted([rec_legacy(a) for a in A.get_all_level_actors() if a.get_actor_label().startswith(('VV_', 'KL_'))], key=lambda x: x[0])
    legacy_before = json.loads((root / 'legacy_before.json').read_text(encoding='utf-8'))
    legacy_ok = legacy_now == legacy_before
    tb = [a for a in A.get_all_level_actors() if a.get_actor_label().startswith('TB_')]
    inst = 0
    for a in tb:
        for c in a.get_components_by_class(u.InstancedStaticMeshComponent):
            inst += c.get_instance_count()
    report = {'airport_ok': airport_ok, 'airport_actors': len(now), 'airport_diff': airport_diff,
              'legacy_ok': legacy_ok, 'legacy_actors': len(legacy_now), 'tb_actors': len(tb),
              'tb_instances': inst, 'actor_total': len(A.get_all_level_actors())}
    (root / 'verify_after.json').write_text(json.dumps(report, indent=1), encoding='utf-8')
    log('VERIFY', json.dumps(report))
    assert airport_ok, 'AIRPORT CHANGED'
    assert legacy_ok, 'LEGACY TOWN CHANGED'

elif MODE == 'preview':
    # Top-down overview of the whole region, north up.
    cx, cy = 3300.0, -550.0
    eye = u.Vector(240138.0 + (cx + cy) * 70.710678, -267080.0 + (cx - cy) * 70.710678, 5200000.0)
    target = u.Vector(eye.x, eye.y, 0.0)
    rot = u.MathLibrary.make_rot_from_x(target - eye)
    res = u.ViewportService.capture_with_view(eye, rot, 1400, 900, 'TB_overview.png', 55.0, True, 12)
    log('PREVIEW', res.success, res.error_message)

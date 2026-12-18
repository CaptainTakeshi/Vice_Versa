"""Apply Florida state chunk data to a commandlet (bulk build of chunk maps).

Derived from tools/southfl/editor_apply.py.  Each call builds chunks[START:END] from
Saved/FloridaState/out/manifest.json.
  FL_<ix>_<iy>   -> /Game/ViceVersa/Maps/FloridaState/FL_<ix>_<iy>   (new state chunks)
  SF_<ix>_<iy>   -> /Game/ViceVersa/Maps/SouthFL/SF_<ix>_<iy>        (patch: real Keys shape)
"""
import unreal as u, json, math, time, os
from pathlib import Path

PROJ = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
saved = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir()))
root = saved / 'FloridaState' / 'out'
manifest = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
A = u.get_editor_subsystem(u.EditorActorSubsystem)
E = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LES = u.get_editor_subsystem(u.LevelEditorSubsystem)
L = u.EditorAssetLibrary
assert not E.get_game_world(), 'Stop PIE before the Florida state build'

START = int(globals().get('START', 0))
END = int(globals().get('END', 1))
CMDLET = bool(globals().get('CMDLET', False))
ROOT = '/Game/ViceVersa/FloridaState/'
SF_ROOT = '/Game/ViceVersa/SouthFL/'
MAP_FL = '/Game/ViceVersa/Maps/FloridaState/'
MAP_SF = '/Game/ViceVersa/Maps/SouthFL/'
T0 = time.time()


def log(*a):
    line = f'[{time.time()-T0:6.1f}s] ' + ' '.join(str(x) for x in a)
    print(line, flush=True)
    with open(saved / 'FloridaState' / 'apply_progress.txt', 'a', encoding='utf-8') as f:
        f.write(line + '\n')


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
    paths = {'Box': '/Game/ViceVersa/TampaBay/Shapes/SM_TB_Box.SM_TB_Box',
             'QuadTop': '/Game/ViceVersa/TampaBay/Shapes/SM_TB_QuadTop.SM_TB_QuadTop',
             'Cone8': '/Game/ViceVersa/TampaBay/Shapes/SM_TB_Cone8.SM_TB_Cone8',
             'Cylinder': '/Engine/BasicShapes/Cylinder.Cylinder',
             'Pebble': '/Game/ViceVersa/KeyLento/SM_KL_Pebble.SM_KL_Pebble',
             'Fan': '/Game/ViceVersa/KeyLento/SM_KL_Fan.SM_KL_Fan'}
    m = u.load_object(None, paths[shape])
    assert m is not None, shape
    return m


def mesh_asset_root(name):
    return SF_ROOT if name.startswith('SM_SF_') else ROOT


def make_mesh(defn):
    name = defn['name']
    path = mesh_asset_root(name) + name
    obj = L.load_asset(path) if L.does_asset_exist(path) else None
    data = json.loads((root / defn['file']).read_text(encoding='utf-8'))
    verts = data['verts']; tris = data['tris']
    uvs = [(v[0] * 0.0001, v[1] * 0.0001) for v in verts]
    m = u.DynamicMesh(); buf = u.GeometryScriptSimpleMeshBuffers()
    buf.set_editor_properties(dict(vertices=[tuple(v) for v in verts], triangles=[tuple(t) for t in tris], uv0=uvs))
    u.GeometryScript_MeshEdits.append_buffers_to_mesh(m, buf)
    collide = defn.get('collision') == 'BlockAll'
    if not obj:
        opt = u.GeometryScriptCreateNewStaticMeshAssetOptions()
        opt.set_editor_properties(dict(enable_nanite=False, enable_recompute_normals=True,
                                       enable_recompute_tangents=False, enable_collision=collide,
                                       collision_mode=u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE))
        obj, res = u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(m, path, opt)
        assert obj and res == u.GeometryScriptOutcomePins.SUCCESS, (name, res)
    else:
        opt = u.GeometryScriptCopyMeshToAssetOptions(enable_recompute_normals=True,
                                                     enable_recompute_tangents=False)
        _, res = u.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(m, obj, opt, u.GeometryScriptMeshWriteLOD())
        assert res == u.GeometryScriptOutcomePins.SUCCESS, (name, res)
    if collide:
        bs = obj.get_editor_property('body_setup')
        bs.modify()
        bs.set_editor_property('collision_trace_flag', u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    obj.set_material(0, load_mat(defn['material']))
    assert L.save_loaded_asset(obj, False)
    return obj


def ensure_actor(existing, label, cls, folder, tags):
    a = existing.pop(label, None)
    if a is not None and a.get_class() != cls:
        A.destroy_actor(a)
        a = None
    if a is None:
        a = A.spawn_actor_from_class(cls, u.Vector(0, 0, 0), u.Rotator())
        a.set_actor_label(label)
    a.set_folder_path(folder)
    a.set_editor_property('tags', tags)
    return a


def terrain_actor(defn, mesh, existing, patch):
    label = 'SF_' + defn['name'].replace('SM_SF_', '') if patch else defn['name'].replace('SM_', '')
    if patch:
        folder = 'SouthFL/Terrain'; tags = ['SouthFL', 'SF_Terrain']
    else:
        folder = 'FloridaState/Terrain'; tags = ['FloridaState', 'FL_Terrain']
    a = ensure_actor(existing, label, u.StaticMeshActor, folder, tags)
    c = a.static_mesh_component
    c.set_static_mesh(mesh)
    c.set_material(0, load_mat(defn['material']))
    collision = defn.get('collision') or ('NoCollision' if 'water_' in defn['name'] else 'BlockAll')
    c.set_collision_profile_name(collision)
    try:
        c.set_editor_property('cast_shadow', False)
    except Exception:
        pass
    return a


def build_chunk(cdef):
    name = cdef['name']
    patch = bool(cdef.get('patch'))
    cdef = json.loads((root / 'chunks' / (name + '.json')).read_text(encoding='utf-8'))
    map_root = MAP_SF if patch else MAP_FL
    map_dir = PROJ / 'Content' / 'ViceVersa' / 'Maps' / ('SouthFL' if patch else 'FloridaState')
    map_path = map_root + name
    world = None
    if CMDLET:
        map_file = map_dir / (name + '.umap')
        if map_file.exists():
            world = u.EditorLoadingAndSavingUtils.load_map(map_path)
            assert world, map_path
        else:
            world = u.EditorLoadingAndSavingUtils.new_blank_map(False)
            assert world, map_path
    else:
        if L.does_asset_exist(map_path):
            ok = LES.load_level(map_path)
            assert ok, map_path
        else:
            ok = LES.new_level(map_path)
            assert ok, map_path

    existing = {a.get_actor_label(): a for a in A.get_all_level_actors()}
    expected = set()

    for defn in cdef['meshes']:
        asset_path = mesh_asset_root(defn['name']) + defn['name']
        mesh = L.load_asset(asset_path) if L.does_asset_exist(asset_path) else None
        if mesh is None:
            mesh = make_mesh(defn)
        terrain_actor(defn, mesh, existing, patch)
        expected.add('SF_' + defn['name'].replace('SM_SF_', '') if patch else defn['name'].replace('SM_', ''))

    cls = u.load_object(None, '/Game/ViceVersa/KeyLento/BP_KL_Layer.BP_KL_Layer_C')
    assert cls is not None
    total_inst = 0
    for d in cdef['layers']:
        label = d['label']
        expected.add(label)
        if patch:
            folder = 'SouthFL/' + d['group']; tags = ['SouthFL', 'SF_Layer', d['group']]
        else:
            folder = 'FloridaState/' + d['group']; tags = ['FloridaState', 'FL_Layer', d['group']]
        a = ensure_actor(existing, label, cls, folder, tags)
        c = a.get_component_by_class(u.InstancedStaticMeshComponent)
        assert c is not None, label
        a.modify()
        c.modify()
        c.clear_instances()
        c.set_static_mesh(load_mesh(d['mesh'], d))
        c.set_material(0, load_mat(d['material']))
        c.set_collision_profile_name('NoCollision')
        try:
            c.set_editor_property('cast_shadow', False)
        except Exception:
            pass
        arr = json.loads((root / d['file']).read_text(encoding='utf-8'))
        chunk = 8000
        for k in range(0, len(arr), chunk):
            ts = []
            for wx, wy, wz, yaw, sx, sy, sz in arr[k:k + chunk]:
                ts.append(u.Transform(u.Vector(wx, wy, wz), u.Rotator(pitch=0.0, yaw=yaw, roll=0.0),
                                      u.Vector(sx, sy, sz)))
            c.add_instances(ts, False)
        total_inst += len(arr)

    for item in cdef['labels']:
        x = (item['lon'] - 82.5332475) * 98382.5 + 144.0
        y = (item['lat'] - 27.9754694) * 110818.6 - 505.0
        wx = 240138.0 + (x + y) * 70.710678
        wy = -267080.0 + (x - y) * 70.710678
        safe = ''.join(ch if ch.isalnum() else '_' for ch in item['name'])
        label = f'{name}_Label_{safe}'
        expected.add(label)
        if patch:
            folder = 'SouthFL/Labels'; tags = ['SouthFL', 'SF_Label']
        else:
            folder = 'FloridaState/Labels'; tags = ['FloridaState', 'FL_Label']
        a = ensure_actor(existing, label, u.TextRenderActor, folder, tags)
        a.set_actor_location_and_rotation(u.Vector(wx, wy, 30.0),
                                          u.Rotator(pitch=90.0, yaw=135.0, roll=0.0), False, False)
        c = a.get_component_by_class(u.TextRenderComponent)
        c.set_text(item['name'])
        c.set_world_size(float(item.get('size', 320.0)))
        c.set_text_render_color(u.Color(48, 52, 56, 255))
        try:
            c.set_horizontal_alignment(u.HorizontalTextAligment.EHTA_CENTER)
        except Exception:
            pass

    # Remove actors left over from an older layout of this chunk.
    pre = ('SF_', 'FL_')
    for label, a in list(existing.items()):
        if label.startswith(pre) or a.actor_has_tag('SouthFL') or a.actor_has_tag('FloridaState'):
            A.destroy_actor(a)

    if CMDLET:
        assert u.EditorLoadingAndSavingUtils.save_map(world, map_path), map_path
    else:
        assert LES.save_current_level(), map_path
    log('CHUNK', name, 'meshes', len(cdef['meshes']), 'layers', len(cdef['layers']),
        'instances', total_inst, 'labels', len(cdef['labels']))
    return {'name': name, 'meshes': len(cdef['meshes']), 'layers': len(cdef['layers']),
            'instances': total_inst, 'labels': len(cdef['labels'])}


SKIP_DONE = bool(globals().get('SKIP_DONE', False))
summary_path = root / 'editor_apply_summary.json'
summary = json.loads(summary_path.read_text(encoding='utf-8')) if summary_path.exists() else {'chunks': {}}


def update_summary(results, last_range=None):
    for r in results:
        summary['chunks'][r['name']] = r
    if last_range is not None:
        summary['last_range'] = list(last_range)
    summary['chunks_done'] = len(summary['chunks'])
    summary['instances_done'] = sum(c['instances'] for c in summary['chunks'].values())
    summary_path.write_text(json.dumps(summary, indent=1), encoding='utf-8')


chunks = manifest['chunks'][START:END]
ONLY = globals().get('ONLY', None)
if ONLY:
    only_set = set(ONLY)
    chunks = [c for c in chunks if c['name'] in only_set]
if SKIP_DONE:
    chunks = [c for c in chunks if c['name'] not in summary['chunks']]
log('START', START, END, 'chunks', len(chunks), 'skip_done', SKIP_DONE)
results = []
for cdef in chunks:
    results.append(build_chunk(cdef))
update_summary(results, [START, END])
log('BATCH_DONE', len(results), 'total_chunks_done', summary['chunks_done'])

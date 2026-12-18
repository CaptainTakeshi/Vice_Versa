"""Apply South Florida chunk data to the live editor or to a commandlet.

Editor (small batches only): run with globals START=0, END=5, RESTORE=False.
Bulk build: use tools/southfl/cmdlet_apply.py with UnrealEditor-Cmd.exe.
Each call builds chunks[START:END] from Saved/SouthFL/out/manifest.json.
Set RESTORE=True on the final editor batch to reopen L_ViceVersa.
"""
import unreal as u, json, math, time, sys
from pathlib import Path

PROJ = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
saved = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir()))
root = saved / 'SouthFL' / 'out'
manifest = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
A = u.get_editor_subsystem(u.EditorActorSubsystem)
E = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LES = u.get_editor_subsystem(u.LevelEditorSubsystem)
L = u.EditorAssetLibrary
assert not E.get_game_world(), 'Stop PIE before the South Florida build'

START = int(globals().get('START', 0))
END = int(globals().get('END', 1))
RESTORE = bool(globals().get('RESTORE', False))
CMDLET = bool(globals().get('CMDLET', False))
ROOT = '/Game/ViceVersa/SouthFL/'
MAP_ROOT = '/Game/ViceVersa/Maps/SouthFL/'
T0 = time.time()

def log(*a):
    line = f'[{time.time()-T0:6.1f}s] ' + ' '.join(str(x) for x in a)
    print(line, flush=True)
    with open(saved / 'SouthFL' / 'apply_progress.txt', 'a', encoding='utf-8') as f:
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

def make_mesh(defn):
    name = defn['name']
    path = ROOT + name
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
    """Reuse an actor with this label, or spawn a new one.

    Reusing the existing layer actor is what makes the HISM mesh and instances
    persist. Destroying and respawning a BP_KL_Layer actor loses its component
    overrides on save, which left all 225 commandlet-built chunks empty.
    """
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

def terrain_actor(defn, mesh, existing):
    label = 'SF_' + defn['name'].replace('SM_SF_', '')
    a = ensure_actor(existing, label, u.StaticMeshActor, 'SouthFL/Terrain',
                     ['SouthFL', 'SF_Terrain'])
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
    cdef = json.loads((root / 'chunks' / (name + '.json')).read_text(encoding='utf-8'))
    map_path = MAP_ROOT + name
    world = None
    if CMDLET:
        map_file = PROJ / 'Content' / 'ViceVersa' / 'Maps' / 'SouthFL' / (name + '.umap')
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

    # Terrain, water and collision meshes. The commandlet already built and saved
    # these mesh assets; rebuilding them creates a new DynamicMesh for every chunk
    # and exhausted memory in the live editor. Only create them when missing.
    for defn in cdef['meshes']:
        asset_path = ROOT + defn['name']
        mesh = L.load_asset(asset_path) if L.does_asset_exist(asset_path) else None
        if mesh is None:
            mesh = make_mesh(defn)
        terrain_actor(defn, mesh, existing)
        expected.add('SF_' + defn['name'].replace('SM_SF_', ''))

    # Instanced layers.
    cls = u.load_object(None, '/Game/ViceVersa/KeyLento/BP_KL_Layer.BP_KL_Layer_C')
    assert cls is not None
    total_inst = 0
    for d in cdef['layers']:
        label = d['label']
        expected.add(label)
        a = ensure_actor(existing, label, cls, 'SouthFL/' + d['group'],
                         ['SouthFL', 'SF_Layer', d['group']])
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

    # City and landmark labels.
    for item in cdef['labels']:
        x = (item['lon'] - 82.5332475) * 98382.5 + 144.0
        y = (item['lat'] - 27.9754694) * 110818.6 - 505.0
        wx = 240138.0 + (x + y) * 70.710678
        wy = -267080.0 + (x - y) * 70.710678
        safe = ''.join(ch if ch.isalnum() else '_' for ch in item['name'])
        label = f'SF_{cdef["ix"]:02d}_{cdef["iy"]:02d}_Label_{safe}'
        expected.add(label)
        a = ensure_actor(existing, label, u.TextRenderActor, 'SouthFL/Labels',
                         ['SouthFL', 'SF_Label'])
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

    # Remove actors left over from an older chunk layout (including the test actor).
    for label, a in list(existing.items()):
        if label.startswith('SF_') or a.actor_has_tag('SouthFL'):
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
log('START', START, END, 'chunks', len(chunks), 'restore', RESTORE, 'skip_done', SKIP_DONE)

# Bulk builds must use cmdlet_apply.py. Calling LevelEditorSubsystem.new_level from a
# Slate post-tick callback crashed the editor on 2026-12-16, so there is no async mode.
results = []
for cdef in chunks:
    results.append(build_chunk(cdef))
    if not CMDLET:
        # Free the previous map, temporary transform lists and mesh references.
        # Without this the editor grew about 0.7 GB per chunk and crashed at chunk 60.
        u.SystemLibrary.collect_garbage()
        log('GC_DONE', cdef['name'])
update_summary(results, [START, END])
log('BATCH_DONE', len(results), 'total_chunks_done', summary['chunks_done'])
if RESTORE and not CMDLET:
    ok = LES.load_level('/Game/ViceVersa/Maps/L_ViceVersa')
    log('RESTORE_L_VICEPERSA', ok)

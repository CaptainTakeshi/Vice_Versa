"""Fix South Florida terrain collision in the live editor.

Ground meshes were built with downward-wound triangles, so complex collision
only blocked from below. Rebuild each ground mesh asset from its JSON with the
triangle order reversed, and set every BlockAll terrain mesh (ground and bridge
collision) to use complex collision as simple.

Run inside the editor after stopping PIE, one batch per call:
    g = {'BATCH': 60}
    exec(compile(Path(...).read_text(), ..., 'exec'), g)
Progress is stored in Saved/SouthFL/out/collision_fix_done.txt.
"""
import unreal as u, json, time
from pathlib import Path

BATCH = int(globals().get('BATCH', 60))
PROJ = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
saved = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir()))
root = saved / 'SouthFL' / 'out'
manifest = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
E = u.get_editor_subsystem(u.UnrealEditorSubsystem)
assert not E.get_game_world(), 'Stop PIE before the collision fix'

done_path = root / 'collision_fix_done.txt'
done = set(done_path.read_text(encoding='utf-8').split()) if done_path.exists() else set()

defs = {}
for c in manifest['chunks']:
    cdef = json.loads((root / 'chunks' / (c['name'] + '.json')).read_text(encoding='utf-8'))
    for d in cdef['meshes']:
        if d.get('collision') == 'BlockAll':
            defs[d['name']] = d

todo = [d for name, d in sorted(defs.items()) if name not in done]
print('FIX_COLLISION remaining', len(todo), 'of', len(defs), flush=True)
t0 = time.time()
n = 0
for d in todo[:BATCH]:
    name = d['name']
    obj = None
    try:
        obj = u.load_object(None, '/Game/ViceVersa/SouthFL/' + name)
        assert obj is not None, 'missing asset'
        if '_ground_' in name:
            data = json.loads((root / d['file']).read_text(encoding='utf-8'))
            verts = data['verts']
            tris = [[t[0], t[2], t[1]] for t in data['tris']]
            uvs = [(v[0] * 0.0001, v[1] * 0.0001) for v in verts]
            m = u.DynamicMesh()
            buf = u.GeometryScriptSimpleMeshBuffers()
            buf.set_editor_properties(dict(vertices=[tuple(v) for v in verts],
                                           triangles=[tuple(t) for t in tris], uv0=uvs))
            u.GeometryScript_MeshEdits.append_buffers_to_mesh(m, buf)
            opt = u.GeometryScriptCopyMeshToAssetOptions(enable_recompute_normals=True,
                                                         enable_recompute_tangents=False)
            _, res = u.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(
                m, obj, opt, u.GeometryScriptMeshWriteLOD())
            assert res == u.GeometryScriptOutcomePins.SUCCESS, res
            mat = u.load_object(None, d['material'])
            assert mat is not None, d['material']
            obj.set_material(0, mat)
            del m, buf, opt, mat, data
        bs = obj.get_editor_property('body_setup')
        bs.modify()
        bs.set_editor_property('collision_trace_flag', u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        assert u.EditorAssetLibrary.save_loaded_asset(obj, False), 'save failed'
        with open(done_path, 'a', encoding='utf-8') as f:
            f.write(name + '\n')
        n += 1
    except Exception as e:
        print('FIX_ERR', name, str(e)[:180], flush=True)
        for v in ('m', 'buf', 'opt', 'mat', 'data', 'bs'):
            if v in globals():
                del globals()[v]
    finally:
        obj = None

print('FIX_BATCH done', n, 'of', BATCH, 'seconds', round(time.time() - t0, 1), flush=True)
remaining = sum(1 for name in defs if name not in done_path.read_text(encoding='utf-8').split())
print('FIX_REMAINING', remaining, flush=True)
u.SystemLibrary.collect_garbage()

"""Rebuild the South Florida terrain static mesh assets from the slim JSONs.

Run in UnrealEditor-Cmd with the editor CLOSED: an open editor keeps the
.uasset files locked, so the save retries "MoveFile was unable to move ...
(Error Code 32)" about every 0.5 s for ever.
  UnrealEditor-Cmd.exe <uproject> -run=pythonscript -script="<this file>" -unattended -nopause -nosplash -stdout -abslog=<log>
Reads Saved/SouthFL/out/meshes_slim/summary.json (or SF_SLIM_DIR), writes
Saved/SouthFL/out/mesh_slim_done.txt so a rerun resumes where it stopped.
Set SF_SLIM_DIR=meshes to rebuild the original (unslimmed) geometry; that run
keeps its own done list, mesh_slim_done_meshes.txt.
"""
import json
import os
import time
from pathlib import Path

import unreal as u

saved = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir()))
root = saved / 'SouthFL' / 'out'
dirname = os.environ.get('SF_SLIM_DIR', 'meshes_slim')
slim_dir = root / dirname
summary = json.loads((slim_dir / 'summary.json').read_text(encoding='utf-8'))
done_path = root / ('mesh_slim_done.txt' if dirname == 'meshes_slim' else 'mesh_slim_done_' + dirname + '.txt')
done = set(done_path.read_text(encoding='utf-8').split()) if done_path.exists() else set()
L = u.EditorAssetLibrary
todo = [m for m in summary['meshes'] if m['name'] not in done]
print('SLIM_REBUILD todo', len(todo), 'of', len(summary['meshes']), 'dir', slim_dir.name, flush=True)
t0 = time.time()
n = 0
fails = []
for m in todo:
    name = m['name']
    try:
        path = '/Game/ViceVersa/SouthFL/' + name
        obj = L.load_asset(path)
        assert obj is not None, 'missing ' + path
        data = json.loads((slim_dir / (name + '.json')).read_text(encoding='utf-8'))
        verts = data['verts']
        tris = data['tris']
        uvs = [(v[0] * 0.0001, v[1] * 0.0001) for v in verts]
        dm = u.DynamicMesh()
        buf = u.GeometryScriptSimpleMeshBuffers()
        buf.set_editor_properties(dict(vertices=[tuple(v) for v in verts], triangles=[tuple(t) for t in tris], uv0=uvs))
        u.GeometryScript_MeshEdits.append_buffers_to_mesh(dm, buf)
        opt = u.GeometryScriptCopyMeshToAssetOptions(enable_recompute_normals=True, enable_recompute_tangents=False)
        _, res = u.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(dm, obj, opt, u.GeometryScriptMeshWriteLOD())
        assert res == u.GeometryScriptOutcomePins.SUCCESS, res
        mat = u.load_object(None, data['material'])
        assert mat is not None, data['material']
        obj.set_material(0, mat)
        if '_ground_' in name:
            bs = obj.get_editor_property('body_setup')
            bs.modify()
            bs.set_editor_property('collision_trace_flag', u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        assert L.save_loaded_asset(obj, False), 'save failed'
        with open(done_path, 'a', encoding='utf-8') as f:
            f.write(name + '\n')
        n += 1
        del dm, buf, opt, mat, data, verts, tris, uvs, obj
        if n % 25 == 0:
            u.SystemLibrary.collect_garbage()
            print('SLIM_REBUILD', n, 'elapsed', round(time.time() - t0, 1), flush=True)
    except Exception as e:
        fails.append(name)
        print('SLIM_ERR', name, str(e)[:200], flush=True)
print('SLIM_REBUILD_DONE', n, 'fails', len(fails), 'seconds', round(time.time() - t0, 1), flush=True)
u.SystemLibrary.collect_garbage()
if fails:
    raise RuntimeError('SLIM_REBUILD failed for %d meshes: %s' % (len(fails), ', '.join(fails[:10])))

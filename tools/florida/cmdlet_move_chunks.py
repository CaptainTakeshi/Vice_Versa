"""Move and rotate every Florida state chunk map to the upright layout (commandlet).

Each chunk map holds root actors (ground StaticMeshActors, BP_KL_Layer_C instance layers,
TextRenderActors for labels) whose geometry is baked in world coordinates. The whole state
moves from the 45-degree layout to the upright layout with one rigid transform per root actor:
    new = R(-45 deg) * old + D,  new_yaw = old_yaw - 45
    state grid x m -> X = x*100 + 8134827 ; state grid y m -> Y = -y*100 - 4825420
So state grid (0, 0) old world (240138, -267080) cm goes to (8134827, -4825420) cm.
Resume safe: chunk names already in Saved/FloridaState/out/chunks_moved.json are skipped.
"""
import json
import time
from pathlib import Path
import unreal as u

ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / 'FloridaState' / 'out'
MANIFEST = json.loads((ROOT / 'manifest.json').read_text(encoding='utf-8'))
DONE_PATH = ROOT / 'chunks_moved.json'
MAP_FL = '/Game/ViceVersa/Maps/FloridaState/'
INV = 0.7071067811865476
DX = 8134827.0 - INV * (240138.0 - 267080.0)
DY = -4825420.0 - INV * (-240138.0 - 267080.0)
A = u.get_editor_subsystem(u.EditorActorSubsystem)
T0 = time.time()
done = json.loads(DONE_PATH.read_text(encoding='utf-8')) if DONE_PATH.exists() else {}
names = [c['name'] for c in MANIFEST['chunks']]
print('MOVE_CHUNKS start: %d total, %d already done, D=(%.3f, %.3f)' % (len(names), len(done), DX, DY), flush=True)

errors = 0
for idx, name in enumerate(names):
    if name in done:
        continue
    try:
        world = u.EditorLoadingAndSavingUtils.load_map(MAP_FL + name)
        assert world, 'load failed ' + name
        n = 0
        for a in A.get_all_level_actors():
            try:
                par = a.get_attach_parent_actor()
            except Exception:
                par = None
            if par is not None:
                continue
            l = a.get_actor_location()
            r = a.get_actor_rotation()
            nx = INV * (l.x + l.y) + DX
            ny = INV * (-l.x + l.y) + DY
            nyaw = r.yaw - 45.0
            while nyaw <= -180.0:
                nyaw += 360.0
            while nyaw > 180.0:
                nyaw -= 360.0
            a.set_actor_location_and_rotation(u.Vector(nx, ny, l.z),
                                              u.Rotator(pitch=r.pitch, yaw=nyaw, roll=r.roll), False, True)
            n += 1
        assert u.EditorLoadingAndSavingUtils.save_map(world, MAP_FL + name), 'save failed ' + name
        done[name] = {'actors': n}
    except Exception as exc:
        errors += 1
        print('MOVE_CHUNKS ERROR', name, repr(exc), flush=True)
        done.pop(name, None)
        continue
    if (len(done) % 25 == 0) or (idx == len(names) - 1):
        DONE_PATH.write_text(json.dumps(done), encoding='utf-8')
        print('[%6.1fs] MOVE_CHUNKS %d/%d last=%s actors=%d errors=%d' % (time.time() - T0, len(done), len(names), name, n, errors), flush=True)

DONE_PATH.write_text(json.dumps(done), encoding='utf-8')
print('MOVE_CHUNKS done=%d/%d errors=%d secs=%.1f' % (len(done), len(names), errors, time.time() - T0), flush=True)

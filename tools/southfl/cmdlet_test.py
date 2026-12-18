import unreal as u
import traceback
from pathlib import Path

out = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / 'SouthFL' / 'cmdlet_test_out.txt'
lines = []
def log(*a):
    lines.append(' '.join(str(x) for x in a))
    out.write_text('\n'.join(lines), encoding='utf-8')

log('CMDLET_TEST_START')
try:
    path = '/Game/ViceVersa/Maps/SouthFL/SF_Test'
    world = u.EditorLoadingAndSavingUtils.new_blank_map(False)
    log('new_blank_map world', world.get_name() if world else None)
    A = u.get_editor_subsystem(u.EditorActorSubsystem)
    log('actor subsystem', A)
    if A:
        a = A.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 0), u.Rotator())
        log('spawned', a.get_name() if a else None)
        log('actors', len(A.get_all_level_actors()))
    ok = u.EditorLoadingAndSavingUtils.save_map(world, path)
    log('save_map', ok)
    # Load it back and check.
    w2 = u.EditorLoadingAndSavingUtils.load_map(path)
    log('load_map world', w2.get_name() if w2 else None)
    A2 = u.get_editor_subsystem(u.EditorActorSubsystem)
    log('actors after load', len(A2.get_all_level_actors()) if A2 else None)
except Exception as e:
    log('ERROR', repr(e))
    log(traceback.format_exc())
log('CMDLET_TEST_END')

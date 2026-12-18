"""Merge South Florida chunk maps into the persistent L_ViceVersa level (editor only).

For one chunk map:
  1. add it to the open L_ViceVersa world as a sublevel (loads synchronously)
  2. duplicate each of its actors into the persistent L_ViceVersa level
     (duplicates keep ISM instance data, meshes, folders and tags)
  3. remove the sublevel again (unloads the chunk map)
The duplicated actors stay in L_ViceVersa.umap after saving. Safe to rerun:
chunks whose actor labels already exist in the persistent level are skipped.
"""
import unreal as u
import time

W = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
A = u.get_editor_subsystem(u.EditorActorSubsystem)
LES = u.get_editor_subsystem(u.LevelEditorSubsystem)
MAP_ROOT = '/Game/ViceVersa/Maps/SouthFL/'


def _world_of(a):
    lvl = a.get_outer()
    w = lvl.get_outer() if lvl else None
    return w.get_name() if w else None


def merged_chunks():
    names = set()
    for a in A.get_all_level_actors():
        if _world_of(a) != 'L_ViceVersa':
            continue
        lbl = a.get_actor_label()
        if len(lbl) >= 8 and lbl.startswith('SF_') and lbl[3:5].isdigit() and lbl[5] == '_':
            names.add(lbl[:8])
    return names


def merge_chunk(name):
    t0 = time.time()
    sl = u.EditorLevelUtils.add_level_to_world(W, MAP_ROOT + name, u.LevelStreamingDynamic)
    if not sl:
        return {'name': name, 'error': 'add_level_to_world returned None'}
    acts = [a for a in A.get_all_level_actors() if _world_of(a) == name]
    LES.set_current_level_by_name('L_ViceVersa')
    dup = 0
    fail = 0
    for a in acts:
        lbl = a.get_actor_label()
        try:
            d = A.duplicate_actor(a, W)
        except Exception:
            d = None
        if d:
            d.set_actor_label(lbl)
            dup += 1
        else:
            fail += 1
    removed = False
    for l in u.EditorLevelUtils.get_levels(W):
        outer = l.get_outer()
        if outer and outer.get_name() == name:
            try:
                removed = bool(u.EditorLevelUtils.remove_level_from_world(l))
            except Exception:
                removed = True   # the level is removed; the call raises afterwards
    A.clear_actor_selection_set()
    return {'name': name, 'src': len(acts), 'dup': dup, 'fail': fail,
            'removed': removed, 'sec': round(time.time() - t0, 2)}

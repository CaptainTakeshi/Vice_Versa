"""Verify South Florida chunk maps in the live editor.

Run with globals CHUNKS=[...] and RESTORE=True/False.
"""
import unreal as u
import json
from pathlib import Path

A = u.get_editor_subsystem(u.EditorActorSubsystem)
LES = u.get_editor_subsystem(u.LevelEditorSubsystem)
saved = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir()))
root = saved / 'SouthFL' / 'out'
CHUNKS = list(globals().get('CHUNKS', ['SF_02_14', 'SF_05_06']))
RESTORE = bool(globals().get('RESTORE', True))
QUIET = bool(globals().get('QUIET', False))
out_path = root / 'chunk_verify.json'
report = json.loads(out_path.read_text(encoding='utf-8')) if out_path.exists() else {}

for name in CHUNKS:
    map_path = '/Game/ViceVersa/Maps/SouthFL/' + name
    ok = LES.load_level(map_path)
    assert ok, map_path
    actors = list(A.get_all_level_actors())
    terrain = []
    layers = []
    labels = []
    other = 0
    total_inst = 0
    for a in actors:
        lbl = a.get_actor_label()
        if a.actor_has_tag('SF_Terrain'):
            c = a.static_mesh_component
            mesh = c.static_mesh
            mat = c.get_material(0)
            terrain.append({'label': lbl,
                            'mesh': mesh.get_name() if mesh else None,
                            'collision': str(c.get_collision_profile_name()),
                            'material': mat.get_name() if mat else None})
        elif a.actor_has_tag('SF_Layer'):
            c = a.get_component_by_class(u.InstancedStaticMeshComponent)
            n = c.get_instance_count() if c else 0
            total_inst += n
            layers.append({'label': lbl, 'count': n, 'missing': (not c or not c.static_mesh)})
        elif a.actor_has_tag('SF_Label'):
            c = a.get_component_by_class(u.TextRenderComponent)
            text = c.get_editor_property('text') if c else None
            size = c.get_editor_property('world_size') if c else None
            labels.append({'label': lbl, 'text': str(text) if text is not None else None,
                           'size': float(size) if size is not None else None})
        else:
            other += 1
    report[name] = {'actors': len(actors), 'terrain': terrain, 'layer_count': len(layers),
                    'layer_total_instances': total_inst, 'labels': labels, 'other': other,
                    'missing_layers': [l['label'] for l in layers if l['missing']]}
    out_path.write_text(json.dumps(report, indent=1), encoding='utf-8')
    print('CHUNK_VERIFY', name, 'actors', len(actors), 'terrain', len(terrain),
          'layers', len(layers), 'instances', total_inst, 'labels', len(labels), 'other', other)
    if not QUIET:
        print('TERRAIN', [(t['label'], t['collision'], t['material']) for t in terrain])
        print('LABELS', [l['text'] for l in labels])
    if report[name]['missing_layers']:
        print('MISSING_LAYERS', report[name]['missing_layers'])

if RESTORE:
    ok = LES.load_level('/Game/ViceVersa/Maps/L_ViceVersa')
    print('RESTORE_L_VICEPERSA', ok)

"""Add the Tampa (TPA) <-> Miami (MIA) fast-travel desks to L_ViceVersa.

Run inside the editor after the South Florida chunk build has restored
L_ViceVersa. Uses the existing VV_Travel stand tags.
"""
import unreal as u, math
from pathlib import Path

A = u.get_editor_subsystem(u.EditorActorSubsystem)
E = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LES = u.get_editor_subsystem(u.LevelEditorSubsystem)
L = u.EditorAssetLibrary
W = E.get_editor_world()
assert W.get_name() == 'L_ViceVersa', W.get_name()
assert not E.get_game_world(), 'Stop PIE before adding travel desks'

actors = {a.get_actor_label(): a for a in A.get_all_level_actors()}
box = u.load_object(None, '/Game/ViceVersa/TampaBay/Shapes/SM_TB_Box.SM_TB_Box')
mat = u.load_object(None, '/Game/ViceVersa/KeyLento/MI_KL_cloud.MI_KL_cloud')
assert box is not None and mat is not None

def ensure_desk(label, loc, yaw, tags, sign_text, sign_z):
    a = actors.get(label)
    if a is None:
        a = A.spawn_actor_from_class(u.StaticMeshActor, loc, u.Rotator(pitch=0.0, yaw=yaw, roll=0.0))
        a.set_actor_label(label)
        a.set_folder_path('SouthFL/Travel')
        actors[label] = a
    else:
        a.set_actor_location_and_rotation(loc, u.Rotator(pitch=0.0, yaw=yaw, roll=0.0), False, False)
    a.set_editor_property('tags', tags)
    c = a.static_mesh_component
    c.set_static_mesh(box)
    c.set_material(0, mat)
    c.set_collision_profile_name('NoCollision')
    try:
        c.set_editor_property('cast_shadow', False)
    except Exception:
        pass
    a.set_actor_scale3d(u.Vector(1.2, 0.6, 1.0))

    sign_label = label + '_Sign'
    s = actors.get(sign_label)
    sign_loc = u.Vector(loc.x, loc.y, sign_z)
    if s is None:
        s = A.spawn_actor_from_class(u.TextRenderActor, sign_loc, u.Rotator(pitch=90.0, yaw=135.0, roll=0.0))
        s.set_actor_label(sign_label)
        s.set_folder_path('SouthFL/Travel')
        actors[sign_label] = s
    else:
        s.set_actor_location(sign_loc, False, False)
    s.set_editor_property('tags', ['SouthFL', 'SF_TravelSign'])
    tc = s.get_component_by_class(u.TextRenderComponent)
    tc.set_text(sign_text)
    tc.set_world_size(170.0)
    tc.set_text_render_color(u.Color(48, 52, 56, 255))
    try:
        tc.set_horizontal_alignment(u.HorizontalTextAligment.EHTA_CENTER)
    except Exception:
        pass
    print('TRAVEL_DESK', label, 'loc', round(loc.x, 1), round(loc.y, 1), round(loc.z, 1), 'yaw', yaw, 'tags', tags)

# TPA desk sits 300 cm behind the existing MainBoard transfer desk.
mb = actors.get('VVA_MainBoard')
if mb is not None:
    mloc = mb.get_actor_location()
    mrot = mb.get_actor_rotation()
    yaw = mrot.yaw
    fwd = u.Vector(math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0.0)
    tpa_loc = u.Vector(mloc.x + fwd.x * 300.0, mloc.y + fwd.y * 300.0, mloc.z)
else:
    yaw = -135.0
    tpa_loc = u.Vector(241382.5, -267730.5, 1615.0)

tpa_tags = ['VV_Staff', 'Tampa (TPA)', 'VV_Staff', 'Bay Palm Air',
            'Miami (MIA)|Miami (MIA)', 'Airsides A and C|EastBoard', 'Airsides E and F|WestBoard',
            'VV_Travel', 'SF_Travel']
ensure_desk('SF_Travel_TPA', tpa_loc, yaw, tpa_tags, 'MIA FLIGHTS', tpa_loc.z + 170.0)

# MIA desk sits on the solid ground east of the airport lake, at the east access road.
mia_loc = u.Vector(-1059147.1, 32708967.8, 50.0)
mia_tags = ['VV_Staff', 'Miami (MIA)', 'VV_Staff', 'Bay Palm Air',
            'Tampa (TPA)|Tampa (TPA)', 'Tampa (TPA)|Tampa (TPA)', 'Tampa (TPA)|Tampa (TPA)',
            'VV_Travel', 'SF_Travel']
ensure_desk('SF_Travel_MIA', mia_loc, 180.0, mia_tags, 'TAMPA (TPA)', mia_loc.z + 170.0)

assert LES.save_current_level()
print('TRAVEL_DONE')

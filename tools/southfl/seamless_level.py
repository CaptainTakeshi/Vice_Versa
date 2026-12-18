"""Make the South Florida extension read as one seamless world in L_ViceVersa.

Run inside the editor on L_ViceVersa (no PIE). Safe to run more than once.

1. The visible sky dome is TB_Sky (75 km radius, M_PaperSky) built for the
   Tampa Bay map at world origin. AViceVersaDayNightCycle::UpdateSkyFollow
   attaches actors tagged ViceVersaSky to the day-night root, which follows the
   player, so TB_Sky gets that tag. The hidden legacy sphere VV_Sky loses it.
2. VV_OceanFar is a 500 km square paper ocean top at z = -110 (MI_FL_ocean,
   no collision, no shadow) centered on the South Florida grid. It sits below
   the South Florida water layers (shoal -30, banks -48, straits -68, deep
   -100), below the Tampa Bay lagoon/reef layers (-96/-106 tops) and above
   Tampa KL_Ocean (top -120, same material), so the sea reaches the horizon
   beyond the 3 x 3 streamed ring and outside the 300 km grid.
"""
import unreal as u

A = u.get_editor_subsystem(u.EditorActorSubsystem)
LES = u.get_editor_subsystem(u.LevelEditorSubsystem)
L = u.EditorAssetLibrary

SKY_TAG = 'ViceVersaSky'
OCEAN_LABEL = 'VV_OceanFar'
OCEAN_MAT = '/Game/ViceVersa/Florida/MI_FL_ocean'
OCEAN_Z = -111.0          # cube is 100 cm * 0.02 = 2 cm thick, top at -110
OCEAN_HALF_CM = 25000000.0  # 250 km half extent = 500 km square
# World centre of the South Florida grid (local 110000, -182200 m).
OCEAN_XY = (-4865173.0, 20394580.1)


def _v(v):
    return (round(v.x, 1), round(v.y, 1), round(v.z, 1))


acts = A.get_all_level_actors()
by_label = {a.get_actor_label(): a for a in acts}

for lab, want in (('TB_Sky', True), ('VV_Sky', False)):
    a = by_label.get(lab)
    if not a:
        print('MISSING', lab)
        continue
    tags = [str(t) for t in a.tags if str(t) != SKY_TAG]
    if want:
        tags.append(SKY_TAG)
    a.set_editor_property('tags', [u.Name(t) for t in tags])
    c = a.get_component_by_class(u.StaticMeshComponent)
    b = u.SystemLibrary.get_component_bounds(c) if c else None
    print(lab, 'tags', [str(t) for t in a.tags],
          'ext', _v(b[1]) if b else None,
          'mat', c.get_material(0).get_name() if c and c.get_material(0) else None)

mat = u.load_asset(OCEAN_MAT)
cube = u.load_asset('/Engine/BasicShapes/Cube')
if mat is None or cube is None:
    raise RuntimeError('missing ocean material or cube mesh')
far = by_label.get(OCEAN_LABEL)
if far is None:
    far = A.spawn_actor_from_class(u.StaticMeshActor, u.Vector(OCEAN_XY[0], OCEAN_XY[1], OCEAN_Z), u.Rotator())
    far.set_actor_label(OCEAN_LABEL)
far.set_folder_path('ViceVersa/Ocean')
far.set_actor_location(u.Vector(OCEAN_XY[0], OCEAN_XY[1], OCEAN_Z), False, False)
far.set_actor_scale3d(u.Vector(OCEAN_HALF_CM / 50.0, OCEAN_HALF_CM / 50.0, 0.02))
fc = far.static_mesh_component
fc.set_static_mesh(cube)
fc.set_material(0, mat)
fc.set_collision_profile_name('NoCollision')
fc.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
fc.set_editor_property('cast_shadow', False)
fc.set_mobility(u.ComponentMobility.STATIC)
b = u.SystemLibrary.get_component_bounds(fc)
print(OCEAN_LABEL, 'loc', _v(far.get_actor_location()), 'ext', _v(b[1]), 'mat', fc.get_material(0).get_name())

# Seamless: the visible sky dome and the far ocean are in place.
tb = by_label.get('TB_Sky')
print('TB_Sky tagged:', bool(tb and tb.actor_has_tag(SKY_TAG)))
print('save', LES.save_current_level())

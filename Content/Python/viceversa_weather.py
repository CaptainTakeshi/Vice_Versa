"""Vice Versa weather: paper rain and paper lightning in the flat paper style.

The scene is Florida, so the weather copy is Florida: a wet season afternoon
storm cell that comes off the sea, heavy rain for a short time, then a clear
evening. The clock for it lives in AViceVersaDayNightCycle, which writes two
scalars into MPC_ViceVersa:

  StormAmount   0 to 1, how hard the cell hits this afternoon
  RainAmount    0 to 1, the rain

This script builds, under /Game/ViceVersa/Materials:

  M_VV_Rain    unlit paper rain: MPC Tint plus the paper grain, an opacity that
               follows MPC RainAmount, and World Position Offset that falls and
               loops, so no actor tick and no header change
  M_VV_Bolt    unlit paper lightning: MPC Tint lifted toward white

Then it places thin paper rain strips over the beach, away from the house, and
three paper bolts high in the sky. Every part is tagged, and the cycle hides and
shows them, so this script only has to build them.

run()
"""

import json
import math
import os
import random

import unreal

ROOT = "/Game/ViceVersa"
MATS = ROOT + "/Materials"
LEVEL = ROOT + "/Maps/L_ViceVersa"
MAP_NAME = "L_Vice_Versa"

RAIN_TAG = "ViceVersaRain"
BOLT_TAG = "ViceVersaBolt"
MPC_PATH = MATS + "/MPC_ViceVersa"
CUBE = "/Engine/BasicShapes/Cube.Cube"

# A wet season afternoon over the sand. The drops cover a box the player stays
# inside, so they never have to follow the camera.
DROP_COUNT = 240
DROP_BOX = ((-2400.0, -2200.0, 150.0), (3200.0, 3000.0, 2900.0))
# The house is a hollow cutout: no drop there, or the rain falls through the roof
# and shows indoors. x0, x1, y0, y1 of the house footprint.
HOUSE_BOX = (150.0, 1250.0, -400.0, 1200.0)

BOLT_COUNT = 3
BOLT_SEGMENTS = 4
BOLT_HEIGHT = (2600.0, 3200.0)
BOLT_SIDE = (-2600.0, -600.0)
BOLT_DEPTH = (1800.0, 2600.0)
SEED = 23

MEL = unreal.MaterialEditingLibrary


def _content_dir():
    return unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir())


def _step3():
    """Reuse the material helpers of step 3 instead of copying them."""
    path = os.path.join(_content_dir(), "Python", "viceversa_step3.py")
    module = {"__name__": "viceversa_step3"}
    with open(path, "rb") as handle:
        exec(compile(handle.read(), path, "exec"), module)
    return module


def _mask_rgb(step, material, source, x, y):
    mask = step["_node"](material, unreal.MaterialExpressionComponentMask, x, y)
    mask.set_editor_property("r", True)
    mask.set_editor_property("g", True)
    mask.set_editor_property("b", True)
    mask.set_editor_property("a", False)
    step["_link"](material, source, mask, "")
    return mask


def _paper(step, material, x, y):
    """The paper grain, 1.0 plus or minus a small noise."""
    node = step["_node"]
    op = step["_op"]
    scalar = step["_scalar"]
    const = step["_const"]

    grain_amount = scalar(material, "GrainStrength", 0.04, x - 300, y)
    grain_scale = scalar(material, "GrainScale", 6.0, x - 300, y + 120)
    half = const(material, 0.5, x - 300, y + 240)
    one = const(material, 1.0, x + 200, y + 320)

    world = node(material, unreal.MaterialExpressionWorldPosition, x - 600, y)
    fine_position = op(material, unreal.MaterialExpressionMultiply, x - 450, y, world, grain_scale)
    fine = op(material, unreal.MaterialExpressionNoise, x - 250, y, fine_position, None, ("World Position",))
    return op(material, unreal.MaterialExpressionAdd, x + 100, y + 160,
              op(material, unreal.MaterialExpressionMultiply, x - 50, y,
                 op(material, unreal.MaterialExpressionSubtract, x - 150, y + 80, fine, half), grain_amount), one)


def weather_parameters():
    """Add the two weather scalars to the collection and keep the old ones."""
    collection = unreal.load_asset(MPC_PATH)
    if collection is None:
        raise RuntimeError("Missing " + MPC_PATH + ". Run viceversa_step3.py first.")

    scalars = list(collection.get_editor_property("scalar_parameters"))
    names = [str(parameter.get_editor_property("parameter_name")) for parameter in scalars]
    added = []
    for name in ("StormAmount", "RainAmount"):
        if name in names:
            continue
        parameter = unreal.CollectionScalarParameter()
        parameter.set_editor_property("parameter_name", name)
        parameter.set_editor_property("default_value", 0.0)
        scalars.append(parameter)
        added.append(name)
    if added:
        collection.set_editor_property("scalar_parameters", scalars)
        unreal.EditorAssetLibrary.save_asset(MPC_PATH, only_if_is_dirty=False)
    print("MPC scalars", added if added else "already there")
    return collection


def _rain_body(step, material, mpc):
    """Pale paper strip, faded by RainAmount, falling and looping on WPO."""
    node = step["_node"]
    op = step["_op"]
    link = step["_link"]
    const = step["_const"]

    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    material.set_editor_property("two_sided", True)

    fibre = _paper(step, material, -1900, 500)

    if mpc:
        tint = _mask_rgb(step, material,
                         step["_collection"](material, mpc, "Tint", -1900, 120), -1700, 120)
    else:
        tint = step["_color"](material, "RainColor", unreal.LinearColor(0.86, 0.90, 0.96, 1.0), -1700, 120)

    colour = op(material, unreal.MaterialExpressionMultiply, -1100, 200, tint, fibre)
    if not MEL.connect_material_property(colour, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Could not connect the rain colour to Emissive Color")

    # No rain, no drop. RainAmount is written by the cycle, so the whole shower
    # comes up and dies down with the storm and needs no per-actor code.
    if mpc:
        rain = step["_collection"](material, mpc, "RainAmount", -1900, -200)
    else:
        rain = step["_scalar"](material, "RainAmount", 1.0, -1900, -200)
    ceiling = const(material, 0.42, -1900, -80)
    opacity = op(material, unreal.MaterialExpressionMultiply, -1450, -140, rain, ceiling)
    if not MEL.connect_material_property(opacity, "", unreal.MaterialProperty.MP_OPACITY):
        raise RuntimeError("Could not connect the rain fade to Opacity")

    # The fall: one loop of 1600 cm, and the phase comes from the drop's own
    # world position, so no two drops jump on the same frame.
    world = node(material, unreal.MaterialExpressionWorldPosition, -2400, -520)
    phase_scale = step["_color"](material, "DropPhase",
                                 unreal.LinearColor(0.013, 0.017, 0.009, 0.0), -2400, -400)
    phase = op(material, unreal.MaterialExpressionDotProduct, -2150, -430, world, phase_scale, ("A", "B"))
    speed = const(material, 0.7, -2400, -300)
    time = node(material, unreal.MaterialExpressionTime, -2450, -220)
    tick = op(material, unreal.MaterialExpressionMultiply, -2200, -240, time, speed)
    lift = op(material, unreal.MaterialExpressionAdd, -2000, -330, tick, phase)
    loop = node(material, unreal.MaterialExpressionFrac, -1850, -350)
    link(material, lift, loop, "")
    fall = const(material, 1600.0, -1700, -220)
    drop = op(material, unreal.MaterialExpressionMultiply, -1550, -320, loop, fall)
    # A storm wind pushes the rain sideways, so the sheet of drops leans.
    wind = step["_color"](material, "WindDir", unreal.LinearColor(0.28, 0.0, -1.0, 0.0), -1700, -100)
    offset = op(material, unreal.MaterialExpressionMultiply, -1350, -260, wind, drop)
    if not MEL.connect_material_property(offset, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET):
        raise RuntimeError("Could not connect the rain fall to World Position Offset")


def _bolt_body(step, material, mpc):
    """Bright paper for the lightning, pale and flat."""
    op = step["_op"]
    const = step["_const"]

    fibre = _paper(step, material, -1900, 500)
    if mpc:
        tint = _mask_rgb(step, material,
                         step["_collection"](material, mpc, "Tint", -1900, 120), -1700, 120)
    else:
        tint = step["_color"](material, "BoltColor", unreal.LinearColor(1.0, 1.0, 1.0, 1.0), -1700, 120)

    bright = const(material, 1.35, -1500, 320)
    colour = op(material, unreal.MaterialExpressionMultiply, -1300, 200, tint, bright)
    colour = op(material, unreal.MaterialExpressionMultiply, -1100, 200, colour, fibre)
    if not MEL.connect_material_property(colour, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Could not connect the bolt colour to Emissive Color")


def materials(rebuild=False):
    step = _step3()
    mpc = weather_parameters()
    rain = step["_build"]("M_VV_Rain", lambda m: _rain_body(step, m, mpc), rebuild)
    bolt = step["_build"]("M_VV_Bolt", lambda m: _bolt_body(step, m, mpc), rebuild)
    return rain, bolt


def _world():
    return unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()


def _clear():
    editor = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    removed = 0
    for actor in editor.get_all_level_actors():
        label = actor.get_actor_label()
        tags = [str(tag) for tag in actor.get_editor_property("tags")]
        if label.startswith("VV_Rain_") or label.startswith("VV_Bolt_") or \
                RAIN_TAG in tags or BOLT_TAG in tags:
            editor.destroy_actor(actor)
            removed += 1
    return removed


def _inside_house(x, y, z):
    x0, x1, y0, y1 = HOUSE_BOX
    return x0 <= x <= x1 and y0 <= y <= y1 and z <= 700.0


def _place_rain(rain, editor, cube):
    made = 0
    random.seed(SEED)
    (x0, y0, z0), (x1, y1, z1) = DROP_BOX
    for index in range(DROP_COUNT):
        x = random.uniform(x0, x1)
        y = random.uniform(y0, y1)
        z = random.uniform(z0, z1)
        if _inside_house(x, y, z):
            continue
        length = random.uniform(40.0, 75.0)
        rotation = unreal.Rotator(pitch=0.0, yaw=random.uniform(0.0, 360.0), roll=0.0)
        actor = editor.spawn_actor_from_object(cube, unreal.Vector(x, y, z), rotation)
        if actor is None:
            continue
        actor.set_actor_label("VV_Rain_%03d" % index)
        actor.set_actor_scale3d(unreal.Vector(0.035, 0.025, length / 100.0))
        component = actor.static_mesh_component
        component.set_material(0, rain)
        component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        component.set_collision_profile_name("NoCollision")
        component.set_mobility(unreal.ComponentMobility.MOVABLE)
        # Starts hidden: the cycle shows the drops when the storm breaks.
        component.set_visibility(False)
        try:
            actor.set_editor_property("tags", [unreal.Name(RAIN_TAG)])
        except Exception:
            pass
        made += 1
    return made


def _place_bolts(bolt, editor, cube):
    made = 0
    random.seed(SEED + 1)
    for index in range(BOLT_COUNT):
        top = unreal.Vector(random.uniform(*BOLT_SIDE),
                            random.uniform(*BOLT_DEPTH),
                            random.uniform(*BOLT_HEIGHT))
        for segment in range(BOLT_SEGMENTS):
            # Each piece runs from the point above to the point below, so the
            # zigzag stays joined. A paper bolt also has to be bold: a thin line
            # vanishes at this distance.
            step_length = 560.0 - segment * 40.0
            side = random.choice((-1.0, 1.0)) * random.uniform(180.0, 320.0)
            bottom = unreal.Vector(top.x + side, top.y, top.z - step_length)
            delta = unreal.Vector(bottom.x - top.x, 0.0, bottom.z - top.z)
            span = math.sqrt(delta.x ** 2 + delta.z ** 2)
            direction = unreal.Vector(delta.x / span, 0.0, delta.z / span)
            location = unreal.Vector((top.x + bottom.x) * 0.5, top.y, (top.z + bottom.z) * 0.5)
            rotation = unreal.MathLibrary.make_rot_from_xz(unreal.Vector(0.0, 1.0, 0.0), direction)
            actor = editor.spawn_actor_from_object(cube, location, rotation)
            if actor is None:
                break
            actor.set_actor_label("VV_Bolt_%02d_%d" % (index, segment))
            actor.set_actor_scale3d(unreal.Vector(0.55, 0.08, span / 100.0))
            component = actor.static_mesh_component
            component.set_material(0, bolt)
            component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
            component.set_collision_profile_name("NoCollision")
            component.set_mobility(unreal.ComponentMobility.MOVABLE)
            component.set_visibility(False)
            try:
                actor.set_editor_property("tags", [unreal.Name(BOLT_TAG),
                                                   unreal.Name("BoltIndex%d" % index)])
            except Exception:
                pass
            made += 1
            top = bottom
    return made


def scene(rain, bolt):
    if _world() is None:
        raise RuntimeError("No editor world")
    if _world().get_package().get_name() != MAP_NAME:
        if not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level(LEVEL):
            raise RuntimeError("Could not load " + LEVEL)

    print("REMOVED", _clear(), "old weather actors")

    editor = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    cube = unreal.load_asset(CUBE)
    if cube is None:
        raise RuntimeError("Missing " + CUBE)

    drops = _place_rain(rain, editor, cube)
    bolts = _place_bolts(bolt, editor, cube)

    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    unreal.EditorAssetLibrary.save_directory(MATS, only_if_is_dirty=False, recursive=False)
    print("PLACED", drops, "drops and", bolts, "bolt segments")
    return drops, bolts


def run(rebuild_materials=False):
    rain, bolt = materials(rebuild=rebuild_materials)
    drops, bolts = scene(rain, bolt)
    report = {
        "rain_material": MATS + "/M_VV_Rain",
        "bolt_material": MATS + "/M_VV_Bolt",
        "drops": drops,
        "bolt_segments": bolts,
        "current_map": _world().get_package().get_name(),
    }
    print("REPORT", json.dumps(report, indent=1))
    return report


if __name__ == "__main__":
    run()

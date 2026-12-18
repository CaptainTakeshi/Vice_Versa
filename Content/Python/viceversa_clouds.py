"""Vice Versa clouds: flat paper clouds that drift and follow the day and night cycle.

Safe to run more than once. It builds, under /Game/ViceVersa/Materials:

  M_VV_Cloud        unlit paper cloud: MPC SkyBottomColor mixed with MPC SunColor,
                    two grain octaves, and a slow sway on World Position Offset
  MI_VV_Cloud_A/B/C the same material with a different drift phase, speed and size

Then it deletes every actor it placed before and places the puffs as flat
cylinders in the sky, each one facing the middle of the scene. Nothing else in
the level is touched.

The colour has no key of its own: the material mixes two colours the cycle
already writes, so a cloud is warm at sunset, cream at noon and dim at night
with no extra code.

run()
"""

import json
import math
import os

import unreal

ROOT = "/Game/ViceVersa"
MATS = ROOT + "/Materials"
LEVEL = ROOT + "/Maps/L_ViceVersa"
MAP_NAME = "L_ViceVersa"
TAG = "ViceVersaClouds"

MPC_PATH = MATS + "/MPC_ViceVersa"
CLOUD_PATH = MATS + "/M_VV_Cloud"

CYLINDER = "/Engine/BasicShapes/Cylinder.Cylinder"

MEL = unreal.MaterialEditingLibrary

# Material instance, drift phase in radians, drift speed, sway amount.
# World Position Offset is multiplied by the actor scale, so every puff of a
# cloud keeps the same size and the same amount: then the puffs sway together
# and the cloud holds its shape. The amount is small because the scale is big.
INSTANCES = (
    ("MI_VV_Cloud_A", 0.0, 0.11, 56.0),
    ("MI_VV_Cloud_B", 2.1, 0.09, 46.0),
    ("MI_VV_Cloud_C", 4.2, 0.13, 64.0),
)

# One puff set per cloud, in units of the cloud radius: (sideways, up).
PUFFS = (
    (0.00, -0.30),
    (-0.85, -0.10),
    (0.85, -0.10),
    (-0.45, 0.30),
    (0.45, 0.32),
    (0.00, -0.48),
)

# Bearing in degrees from +X, radius, height, cloud radius, material index.
CLOUDS = (
    (18.0, 5000.0, 1650.0, 430.0, 0),
    (52.0, 5250.0, 1250.0, 330.0, 1),
    (96.0, 4800.0, 2600.0, 470.0, 2),
    (140.0, 5100.0, 2100.0, 380.0, 0),
    (185.0, 4950.0, 2450.0, 430.0, 1),
    (222.0, 5200.0, 1400.0, 350.0, 2),
    (265.0, 4850.0, 2350.0, 450.0, 0),
    (305.0, 5150.0, 2000.0, 360.0, 1),
    (345.0, 5000.0, 2500.0, 420.0, 2),
)


def _content_dir():
    return unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir())


def _step3():
    """Reuse the material and palette helpers of step 3 instead of copying them."""
    path = os.path.join(_content_dir(), "Python", "viceversa_step3.py")
    module = {"__name__": "viceversa_step3"}
    with open(path, "rb") as handle:
        exec(compile(handle.read(), path, "exec"), module)
    return module


def _mask_rgb(step, material, source, x, y):
    # A collection parameter is a float4 and Multiply refuses float3 x float4.
    mask = step["_node"](material, unreal.MaterialExpressionComponentMask, x, y)
    mask.set_editor_property("r", True)
    mask.set_editor_property("g", True)
    mask.set_editor_property("b", True)
    mask.set_editor_property("a", False)
    step["_link"](material, source, mask, "")
    return mask


def _cloud_body(step, material, mpc):
    """Cloud colour from the cycle, paper grain, and a slow sway."""
    node = step["_node"]
    op = step["_op"]
    link = step["_link"]
    scalar = step["_scalar"]
    const = step["_const"]

    grain_amount = scalar(material, "GrainStrength", 0.05, -1900, 700)
    grain_scale = scalar(material, "GrainScale", 4.0, -1900, 820)
    mottle_amount = scalar(material, "MottleStrength", 0.07, -1900, 940)
    mottle_scale = scalar(material, "MottleScale", 0.05, -1900, 1060)
    half = const(material, 0.5, -1900, 1180)
    one = const(material, 1.0, -1400, 1260)

    world = node(material, unreal.MaterialExpressionWorldPosition, -2200, 700)
    fine_position = op(material, unreal.MaterialExpressionMultiply, -2050, 700, world, grain_scale)
    fine = op(material, unreal.MaterialExpressionNoise, -1850, 700, fine_position, None, ("World Position",))
    fine = op(material, unreal.MaterialExpressionMultiply, -1650, 700,
              op(material, unreal.MaterialExpressionSubtract, -1750, 780, fine, half), grain_amount)

    mottle_position = op(material, unreal.MaterialExpressionMultiply, -2050, 980, world, mottle_scale)
    mottle = op(material, unreal.MaterialExpressionNoise, -1850, 980, mottle_position, None, ("World Position",))
    mottle = op(material, unreal.MaterialExpressionMultiply, -1650, 980,
                op(material, unreal.MaterialExpressionSubtract, -1750, 1060, mottle, half), mottle_amount)

    fibre = op(material, unreal.MaterialExpressionAdd, -1450, 900,
               op(material, unreal.MaterialExpressionAdd, -1550, 860, fine, mottle), one)

    # SkyBottomColor at the horizon, SunColor on top: warm at sunset, cream at noon.
    if mpc:
        bottom = _mask_rgb(step, material, step["_collection"](material, mpc, "SkyBottomColor", -1900, 120), -1700, 120)
        sun = _mask_rgb(step, material, step["_collection"](material, mpc, "SunColor", -1900, 260), -1700, 260)
    else:
        bottom = step["_color"](material, "BottomColor", unreal.LinearColor(1.0, 0.31, 0.45, 1.0), -1700, 120)
        sun = step["_color"](material, "SunColor", unreal.LinearColor(1.0, 0.79, 0.24, 1.0), -1700, 260)

    mix = const(material, 0.30, -1450, 300)
    blend = node(material, unreal.MaterialExpressionLinearInterpolate, -1200, 180)
    link(material, bottom, blend, "A")
    link(material, sun, blend, "B")
    link(material, mix, blend, "Alpha")

    colour = op(material, unreal.MaterialExpressionMultiply, -1050, 300, blend, fibre)
    if not MEL.connect_material_property(colour, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Could not connect the cloud colour to Emissive Color")

    # Drift: sway on the World Position Offset, so a cloud moves with no code in the actor.
    phase = scalar(material, "DriftPhase", 0.0, -2200, -260)
    speed = scalar(material, "DriftSpeed", 0.11, -2200, -140)
    amount = scalar(material, "DriftAmplitude", 520.0, -2200, 20)
    # Local +Y is the sideways axis of a cloud after its rotation, so the sway
    # runs along the sky and each cloud moves along its own tangent.
    direction = step["_color"](material, "DriftDirection", unreal.LinearColor(0.0, 1.0, 0.0, 0.0), -2200, 140)

    time = node(material, unreal.MaterialExpressionTime, -2200, -460)
    turn = op(material, unreal.MaterialExpressionMultiply, -2000, -440, time, speed)
    shifted = op(material, unreal.MaterialExpressionAdd, -1850, -360, turn, phase)
    sway = node(material, unreal.MaterialExpressionSine, -1700, -380)
    link(material, shifted, sway, "")
    sway = op(material, unreal.MaterialExpressionMultiply, -1550, -300, sway, amount)
    offset = op(material, unreal.MaterialExpressionMultiply, -1400, -200, direction, sway)
    if not MEL.connect_material_property(offset, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET):
        raise RuntimeError("Could not connect the cloud drift to World Position Offset")


def materials(rebuild=False):
    step = _step3()
    mpc = unreal.load_asset(MPC_PATH)
    if mpc is None:
        raise RuntimeError("Missing " + MPC_PATH + ". Run viceversa_step3.py first.")

    cloud = step["_build"]("M_VV_Cloud", lambda m: _cloud_body(step, m, mpc), rebuild)

    made = []
    for name, phase, speed, amount in INSTANCES:
        path = MATS + "/" + name
        instance, created = step["_asset"](name, MATS, unreal.MaterialInstanceConstant,
                                           unreal.MaterialInstanceConstantFactoryNew())
        if instance is None:
            print("INSTANCE FAILED", name)
            continue
        instance.set_editor_property("parent", cloud)
        MEL.set_material_instance_vector_parameter_value(instance, "DriftDirection",
                                                          unreal.LinearColor(0.0, 1.0, 0.0, 0.0))
        MEL.set_material_instance_scalar_parameter_value(instance, "DriftPhase", phase)
        MEL.set_material_instance_scalar_parameter_value(instance, "DriftSpeed", speed)
        MEL.set_material_instance_scalar_parameter_value(instance, "DriftAmplitude", amount)
        MEL.update_material_instance(instance)
        unreal.EditorAssetLibrary.save_asset(path, only_if_is_dirty=False)
        print(("CREATED" if created else "UPDATED"), path)
        made.append(unreal.load_asset(path))
    return cloud, made


def _world():
    return unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()


def _clear_clouds():
    editor = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    removed = 0
    for actor in editor.get_all_level_actors():
        label = actor.get_actor_label()
        if label.startswith("VV_Cloud_") or TAG in [str(tag) for tag in actor.get_editor_property("tags")]:
            editor.destroy_actor(actor)
            removed += 1
    return removed


def scene(instances):
    if _world() is None:
        raise RuntimeError("No editor world")
    if _world().get_package().get_name() != MAP_NAME:
        if not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level(LEVEL):
            raise RuntimeError("Could not load " + LEVEL)

    mesh = unreal.load_asset(CYLINDER)
    if mesh is None:
        raise RuntimeError("Missing " + CYLINDER)
    if not instances:
        raise RuntimeError("No cloud material instance")

    print("REMOVED", _clear_clouds(), "old cloud actors")

    editor = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    made = 0
    for index, (bearing, radius, height, size, which) in enumerate(CLOUDS):
        radians = math.radians(bearing)
        radial = (math.cos(radians), math.sin(radians))
        sideways = (-math.sin(radians), math.cos(radians))
        rotation = unreal.Rotator(pitch=-90.0, yaw=bearing + 180.0, roll=0.0)
        material = instances[which % len(instances)]
        mirror = -1.0 if index % 2 else 1.0

        for puff, (along, up) in enumerate(PUFFS):
            if (index + puff * 3) % 7 == 0:
                continue
            reach = radius + puff * 7.0
            location = unreal.Vector(
                radial[0] * reach + sideways[0] * along * mirror * size,
                radial[1] * reach + sideways[1] * along * mirror * size,
                height + up * size,
            )
            actor = editor.spawn_actor_from_object(mesh, location, rotation)
            if actor is None:
                print("PUFF FAILED", index, puff)
                continue
            actor.set_actor_label("VV_Cloud_%02d_%d" % (index, puff))
            quarter = size / 50.0
            actor.set_actor_scale3d(unreal.Vector(quarter, quarter, 0.04))
            actor.set_actor_rotation(rotation, False)
            actor.set_actor_location(location, False, False)
            component = actor.static_mesh_component
            component.set_material(0, material)
            component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
            component.set_collision_profile_name("NoCollision")
            try:
                actor.set_editor_property("tags", [unreal.Name(TAG)])
            except Exception:
                pass
            made += 1

    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    unreal.EditorAssetLibrary.save_directory(MATS, only_if_is_dirty=False, recursive=False)
    print("PLACED", made, "puffs in", len(CLOUDS), "clouds")
    return made


def run(rebuild_materials=False):
    cloud, instances = materials(rebuild=rebuild_materials)
    placed = scene(instances)
    report = {
        "material": CLOUD_PATH,
        "instances": [str(instance) for instance in instances],
        "clouds": len(CLOUDS),
        "puffs": placed,
        "current_map": _world().get_package().get_name(),
    }
    print("REPORT", json.dumps(report, indent=1))
    return report


if __name__ == "__main__":
    run()

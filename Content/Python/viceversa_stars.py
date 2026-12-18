"""Vice Versa stars: flat paper stars that fade in when the sun goes down.

Safe to run more than once. It builds, under /Game/ViceVersa/Materials:

  M_VV_Star       unlit paper star: MPC SunColor times paper grain, and an
                  opacity that fades with MPC NightAmount and twinkles
  MI_VV_Star_A/B/C the same material on three brightness settings

It also adds the scalar NightAmount to MPC_ViceVersa. The C++ cycle writes it
once per refresh, 1 at night and 0 by day, so no star code runs per star.

Then it deletes every star it placed before and places flat paper discs on a
dome high above the scene, each one facing the middle of the beach.

The twinkle phase comes from the star's own world position, so no two stars
blink together and no material instance is needed per star.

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
MAP_NAME = "L_ViceVersa"
TAG = "ViceVersaStars"

MPC_PATH = MATS + "/MPC_ViceVersa"
STAR_PATH = MATS + "/M_VV_Star"
CYLINDER = "/Engine/BasicShapes/Cylinder.Cylinder"

SEED = 11
COUNT = 190
DOME = 5400.0
LOW_ELEVATION = 13.0
HIGH_ELEVATION = 79.0

MEL = unreal.MaterialEditingLibrary

# Material instance, brightness. Dim stars give the sky some depth.
INSTANCES = (
    ("MI_VV_Star_A", 1.0),
    ("MI_VV_Star_B", 0.72),
    ("MI_VV_Star_C", 0.48),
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


def night_parameter():
    """Add the NightAmount scalar to the collection, and keep the old ones."""
    collection = unreal.load_asset(MPC_PATH)
    if collection is None:
        raise RuntimeError("Missing " + MPC_PATH + ". Run viceversa_step3.py first.")

    scalars = list(collection.get_editor_property("scalar_parameters"))
    names = [str(parameter.get_editor_property("parameter_name")) for parameter in scalars]
    if "NightAmount" not in names:
        parameter = unreal.CollectionScalarParameter()
        parameter.set_editor_property("parameter_name", "NightAmount")
        parameter.set_editor_property("default_value", 0.0)
        scalars.append(parameter)
        collection.set_editor_property("scalar_parameters", scalars)
        unreal.EditorAssetLibrary.save_asset(MPC_PATH, only_if_is_dirty=False)
        print("MPC scalar ADDED NightAmount")
    return collection


def _star_body(step, material, mpc):
    """Paper star colour, a night fade and a per-star twinkle."""
    node = step["_node"]
    op = step["_op"]
    link = step["_link"]
    scalar = step["_scalar"]
    const = step["_const"]

    # Stars are thin discs on a huge dome: they must not write depth over the
    # sky, and they fade out, so translucency is what makes the fade possible.
    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    material.set_editor_property("two_sided", True)

    grain_amount = scalar(material, "GrainStrength", 0.07, -1900, 700)
    grain_scale = scalar(material, "GrainScale", 3.0, -1900, 820)
    half = const(material, 0.5, -1900, 940)
    one = const(material, 1.0, -1500, 1020)
    world = node(material, unreal.MaterialExpressionWorldPosition, -2200, 700)
    fine_position = op(material, unreal.MaterialExpressionMultiply, -2050, 700, world, grain_scale)
    fine = op(material, unreal.MaterialExpressionNoise, -1850, 700, fine_position, None, ("World Position",))
    fine = op(material, unreal.MaterialExpressionSubtract, -1700, 780, fine, half)
    grain = op(material, unreal.MaterialExpressionMultiply, -1550, 760, fine, grain_amount)
    fibre = op(material, unreal.MaterialExpressionAdd, -1400, 900, grain, one)

    if mpc:
        sun = _mask_rgb(step, material,
                        step["_collection"](material, mpc, "SunColor", -1900, 200), -1700, 200)
    else:
        sun = step["_color"](material, "StarColor", unreal.LinearColor(0.88, 0.87, 0.95, 1.0), -1700, 200)

    boost = scalar(material, "StarBoost", 1.15, -1450, 500)
    lit = op(material, unreal.MaterialExpressionMultiply, -1350, 320, sun, boost)
    colour = op(material, unreal.MaterialExpressionMultiply, -1150, 300, lit, fibre)
    if not MEL.connect_material_property(colour, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Could not connect the star colour to Emissive Color")

    # NightAmount is written by AViceVersaDayNightCycle, so the whole field
    # comes up and goes out with the palette and needs no per-actor code.
    if mpc:
        night = step["_collection"](material, mpc, "NightAmount", -2200, -200)
    else:
        night = scalar(material, "NightAmount", 1.0, -2200, -200)

    strength = scalar(material, "StarOpacity", 1.0, -2200, -80)

    # Twinkle: the phase is the star's own world position, so two stars never
    # blink together. It is a small drift, 0.72 to 1.0 of the star brightness.
    speed = scalar(material, "TwinkleSpeed", 1.8, -2200, 40)
    wobble = step["_color"](material, "TwinkleScale",
                            unreal.LinearColor(0.013, 0.017, 0.011, 0.0), -2200, 160)
    time = node(material, unreal.MaterialExpressionTime, -2350, 320)
    tick = op(material, unreal.MaterialExpressionMultiply, -2150, 340, time, speed)
    phase = op(material, unreal.MaterialExpressionDotProduct, -1950, 160, world, wobble, ("A", "B"))
    angle = op(material, unreal.MaterialExpressionAdd, -1800, 260, tick, phase)
    wave = node(material, unreal.MaterialExpressionSine, -1650, 260)
    link(material, angle, wave, "")
    wave = op(material, unreal.MaterialExpressionMultiply, -1500, 280, wave,
              const(material, 0.14, -1650, 400))
    wave = op(material, unreal.MaterialExpressionAdd, -1350, 320, wave,
              const(material, 0.86, -1500, 440))

    fade = op(material, unreal.MaterialExpressionMultiply, -1150, 60, night, strength)
    opacity = op(material, unreal.MaterialExpressionMultiply, -1000, 140, fade, wave)
    if not MEL.connect_material_property(opacity, "", unreal.MaterialProperty.MP_OPACITY):
        raise RuntimeError("Could not connect the star fade to Opacity")


def materials(rebuild=False):
    step = _step3()
    mpc = night_parameter()
    star = step["_build"]("M_VV_Star", lambda m: _star_body(step, m, mpc), rebuild)

    made = []
    for name, brightness in INSTANCES:
        path = MATS + "/" + name
        instance, created = step["_asset"](name, MATS, unreal.MaterialInstanceConstant,
                                           unreal.MaterialInstanceConstantFactoryNew())
        if instance is None:
            print("INSTANCE FAILED", name)
            continue
        instance.set_editor_property("parent", star)
        MEL.set_material_instance_scalar_parameter_value(instance, "StarOpacity", brightness)
        MEL.update_material_instance(instance)
        unreal.EditorAssetLibrary.save_asset(path, only_if_is_dirty=False)
        print(("CREATED" if created else "UPDATED"), path)
        made.append(unreal.load_asset(path))
    return star, made


def _world():
    return unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()


def _clear_stars():
    editor = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    removed = 0
    for actor in editor.get_all_level_actors():
        label = actor.get_actor_label()
        if label.startswith("VV_Star_") or TAG in [str(tag) for tag in actor.get_editor_property("tags")]:
            editor.destroy_actor(actor)
            removed += 1
    return removed


def _size(rng, index):
    """Most stars are specks, a few are big paper cut outs."""
    if index % 17 == 0:
        return 122.0 + rng.random() * 34.0
    return 40.0 + 62.0 * rng.random() ** 1.7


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
        raise RuntimeError("No star material instance")

    print("REMOVED", _clear_stars(), "old star actors")

    editor = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    rng = random.Random(SEED)
    made = 0
    for index in range(COUNT):
        # Spread the bearings evenly, then jitter, so no part of the sky is bare.
        bearing = 360.0 * (index + rng.random() * 0.85) / COUNT
        elevation = LOW_ELEVATION + (HIGH_ELEVATION - LOW_ELEVATION) * rng.random() ** 0.85
        radians = math.radians(bearing)
        rise = math.radians(elevation)
        reach = DOME * math.cos(rise)
        location = unreal.Vector(
            reach * math.cos(radians),
            reach * math.sin(radians),
            DOME * math.sin(rise),
        )
        # Pitch 90 plus the elevation lays the disc normal on the line to the
        # middle of the beach, so every star faces the camera.
        rotation = unreal.Rotator(pitch=90.0 + elevation, yaw=bearing, roll=0.0)
        size = _size(rng, index)

        actor = editor.spawn_actor_from_object(mesh, location, rotation)
        if actor is None:
            print("STAR FAILED", index)
            continue
        actor.set_actor_label("VV_Star_%03d" % index)
        quarter = size / 50.0
        actor.set_actor_scale3d(unreal.Vector(quarter, quarter, 0.04))
        actor.set_actor_rotation(rotation, False)
        actor.set_actor_location(location, False, False)
        component = actor.static_mesh_component
        component.set_material(0, instances[index % len(instances)])
        component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        component.set_collision_profile_name("NoCollision")
        try:
            actor.set_editor_property("tags", [unreal.Name(TAG)])
        except Exception:
            pass
        made += 1

    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    unreal.EditorAssetLibrary.save_directory(MATS, only_if_is_dirty=False, recursive=False)
    print("PLACED", made, "stars")
    return made


def run(rebuild_materials=False):
    star, instances = materials(rebuild=rebuild_materials)
    placed = scene(instances)
    report = {
        "material": STAR_PATH,
        "instances": [str(instance) for instance in instances],
        "stars": placed,
        "current_map": _world().get_package().get_name(),
    }
    print("REPORT", json.dumps(report, indent=1))
    return report


if __name__ == "__main__":
    run()

"""Vice Versa sun rays: flat paper spikes in the sun's own stripe colour.

Safe to run more than once. It builds, under /Game/ViceVersa/Materials:

  M_VV_SunGlow    unlit paper glow, used by the lens flare ghosts
  M_VV_SunRay     unlit paper ray: MPC SunBandColor plus the paper grain

Then it places flat rays around the sun and attaches them to the sun pivot of
AViceVersaDayNightCycle, so they rise, cross and set with the disc. The old
wide halo disc is gone: one disc, one set of rays, one colour family. Every
part is a flat paper cutout: no real light, no transparency on the disc, no
actor code.

run()
"""

import json
import math
import os

import unreal

ROOT = "/Game/ViceVersa"
MATS = ROOT + "/Materials"
LEVEL = ROOT + "/Maps/L_ViceVersa"
MAP_NAME = "L_Vice_Versa"
TAG = "ViceVersaSunRay"

MPC_PATH = MATS + "/MPC_ViceVersa"
GLOW_PATH = MATS + "/M_VV_SunGlow"
RAY_PATH = MATS + "/M_VV_SunRay"
CYLINDER = "/Engine/BasicShapes/Cylinder.Cylinder"
CUBE = "/Engine/BasicShapes/Cube.Cube"
CYCLE_CLASS = "ViceVersaDayNightCycle"

# The rays sit just past the disc edge (SunDiscRadius in the cycle is 1150).
RAY_COUNT = 12
RAY_INNER = 1230.0
RAY_OUTER = 1980.0
RAY_WIDTH = 52.0
BACK = 60.0  # cm behind the disc, so the cutouts never fight with it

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
    # A collection parameter is a float4 and Multiply refuses float3 x float4.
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
    grain_scale = scalar(material, "GrainScale", 4.0, x - 300, y + 120)
    half = const(material, 0.5, x - 300, y + 240)
    one = const(material, 1.0, x + 200, y + 320)

    world = node(material, unreal.MaterialExpressionWorldPosition, x - 600, y)
    fine_position = op(material, unreal.MaterialExpressionMultiply, x - 450, y, world, grain_scale)
    fine = op(material, unreal.MaterialExpressionNoise, x - 250, y, fine_position, None, ("World Position",))
    return op(material, unreal.MaterialExpressionAdd, x + 100, y + 160,
              op(material, unreal.MaterialExpressionMultiply, x - 50, y,
                 op(material, unreal.MaterialExpressionSubtract, x - 150, y + 80, fine, half), grain_amount), one)


def _glow_body(step, material, mpc):
    """Warm paper glow for the flare ghosts, breathing on the Time node."""
    node = step["_node"]
    op = step["_op"]
    link = step["_link"]
    scalar = step["_scalar"]
    const = step["_const"]

    fibre = _paper(step, material, -1900, 700)

    if mpc:
        band = _mask_rgb(step, material, step["_collection"](material, mpc, "SunBandColor", -1900, 120), -1700, 120)
        sun = _mask_rgb(step, material, step["_collection"](material, mpc, "SunColor", -1900, 260), -1700, 260)
    else:
        band = step["_color"](material, "BandColor", unreal.LinearColor(0.97, 0.57, 0.16, 1.0), -1700, 120)
        sun = step["_color"](material, "SunColor", unreal.LinearColor(1.0, 0.79, 0.24, 1.0), -1700, 260)

    mix = const(material, 0.55, -1450, 300)
    blend = node(material, unreal.MaterialExpressionLinearInterpolate, -1200, 180)
    link(material, band, blend, "A")
    link(material, sun, blend, "B")
    link(material, mix, blend, "Alpha")

    # Lift the mix toward white: a glow is paler than the sun disc it sits behind.
    lift = scalar(material, "GlowLift", 0.35, -1450, 440)
    pale = step["_color"](material, "GlowTint", unreal.LinearColor(1.0, 1.0, 1.0, 1.0), -1450, 560)
    glow = node(material, unreal.MaterialExpressionLinearInterpolate, -1050, 320)
    link(material, blend, glow, "A")
    link(material, pale, glow, "B")
    link(material, lift, glow, "Alpha")

    # The swell: 0.94 + 0.06 * sin(Time * 0.9). A colour change needs no object
    # scale, so it is safe next to the flat paper parts.
    speed = const(material, 0.9, -2200, -300)
    depth = const(material, 0.06, -1700, -180)
    floor = const(material, 0.94, -1550, -60)
    time = node(material, unreal.MaterialExpressionTime, -2200, -420)
    turn = op(material, unreal.MaterialExpressionMultiply, -2000, -400, time, speed)
    wave = node(material, unreal.MaterialExpressionSine, -1850, -380)
    link(material, turn, wave, "")
    swell = op(material, unreal.MaterialExpressionAdd, -1400, -160,
               op(material, unreal.MaterialExpressionMultiply, -1550, -260, wave, depth), floor)

    colour = op(material, unreal.MaterialExpressionMultiply, -900, 300, glow, fibre)
    colour = op(material, unreal.MaterialExpressionMultiply, -750, 200, colour, swell)
    if not MEL.connect_material_property(colour, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Could not connect the glow colour to Emissive Color")


def _ray_body(step, material, mpc):
    """A plain paper ray in the sun stripe colour."""
    op = step["_op"]

    fibre = _paper(step, material, -1900, 500)

    if mpc:
        band = _mask_rgb(step, material,
                         step["_collection"](material, mpc, "SunBandColor", -1900, 120), -1700, 120)
    else:
        band = step["_color"](material, "BandColor", unreal.LinearColor(0.97, 0.57, 0.16, 1.0), -1700, 120)

    colour = op(material, unreal.MaterialExpressionMultiply, -1100, 200, band, fibre)
    if not MEL.connect_material_property(colour, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Could not connect the ray colour to Emissive Color")


def materials(rebuild=False):
    step = _step3()
    mpc = unreal.load_asset(MPC_PATH)
    if mpc is None:
        raise RuntimeError("Missing " + MPC_PATH + ". Run viceversa_step3.py first.")
    glow = step["_build"]("M_VV_SunGlow", lambda m: _glow_body(step, m, mpc), rebuild)
    # The ray material is always rebuilt: it lost its night fade, and the
    # translucent version left faint lines on the moon disc.
    ray = step["_build"]("M_VV_SunRay", lambda m: _ray_body(step, m, mpc), True)
    return glow, ray


def _world():
    return unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()


def _cycle():
    for actor in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
        if actor.get_class().get_name() == CYCLE_CLASS:
            return actor
    return None


def _pivot(cycle):
    for component in cycle.get_components_by_class(unreal.SceneComponent):
        if component.get_name().startswith("SunPivot"):
            return component
    return None


def _clear():
    editor = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    removed = 0
    for actor in editor.get_all_level_actors():
        label = actor.get_actor_label()
        if label.startswith("VV_Glow_") or label.startswith("VV_SunRay_") or \
                TAG in [str(tag) for tag in actor.get_editor_property("tags")]:
            editor.destroy_actor(actor)
            removed += 1
    return removed


def _offset(base, direction, distance):
    return unreal.Vector(base.x + direction.x * distance,
                         base.y + direction.y * distance,
                         base.z + direction.z * distance)


def scene(ray):
    if _world() is None:
        raise RuntimeError("No editor world")
    if _world().get_package().get_name() != MAP_NAME:
        if not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level(LEVEL):
            raise RuntimeError("Could not load " + LEVEL)

    cycle = _cycle()
    if cycle is None:
        raise RuntimeError("No " + CYCLE_CLASS + " in the level. Run viceversa_step3.py first.")
    pivot = _pivot(cycle)
    if pivot is None:
        raise RuntimeError("The cycle actor has no SunPivot component")

    print("REMOVED", _clear(), "old glow and ray actors")

    base = cycle.get_actor_location()
    rel = pivot.get_editor_property("relative_location")
    sun = unreal.Vector(base.x + rel.x, base.y + rel.y, base.z + rel.z)
    bearing = math.degrees(math.atan2(sun.y, sun.x))
    outward = unreal.Vector(math.cos(math.radians(bearing)), math.sin(math.radians(bearing)), 0.0)

    editor = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    cube = unreal.load_asset(CUBE)
    if cube is None:
        raise RuntimeError("Missing " + CUBE)

    # Rays lie in the disc plane: sideways on one axis, up on the other. A rotator
    # built from X and Z keeps the thin axis on the sun normal, so a ray shows its
    # flat face instead of turning edge on.
    sideways = unreal.Vector(-math.sin(math.radians(bearing)), math.cos(math.radians(bearing)), 0.0)
    upward = unreal.Vector(0.0, 0.0, 1.0)

    made = 0
    for index in range(RAY_COUNT):
        angle = math.radians(360.0 * index / RAY_COUNT)
        direction = unreal.Vector(sideways.x * math.cos(angle) + upward.x * math.sin(angle),
                                  sideways.y * math.cos(angle) + upward.y * math.sin(angle),
                                  sideways.z * math.cos(angle) + upward.z * math.sin(angle))
        rotation = unreal.MathLibrary.make_rot_from_xz(direction, outward)
        middle = _offset(sun, direction, (RAY_INNER + RAY_OUTER) * 0.5)
        placed = _offset(middle, outward, BACK)
        actor = editor.spawn_actor_from_object(cube, placed, rotation)
        if actor is None:
            print("FAILED", index)
            continue
        actor.set_actor_label("VV_SunRay_%02d" % index)
        actor.set_actor_scale3d(unreal.Vector((RAY_OUTER - RAY_INNER) / 100.0, RAY_WIDTH / 100.0, 0.04))
        actor.set_actor_location(placed, False, False)
        actor.set_actor_rotation(rotation, False)
        component = actor.static_mesh_component
        component.set_material(0, ray)
        component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        component.set_collision_profile_name("NoCollision")
        component.set_mobility(unreal.ComponentMobility.MOVABLE)
        if not component.attach_to_component(pivot, "", unreal.AttachmentRule.KEEP_WORLD,
                                             unreal.AttachmentRule.KEEP_WORLD,
                                             unreal.AttachmentRule.KEEP_WORLD, False):
            print("ATTACH FAILED", index)
        try:
            actor.set_editor_property("tags", [unreal.Name(TAG)])
        except Exception:
            pass
        made += 1

    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    unreal.EditorAssetLibrary.save_directory(MATS, only_if_is_dirty=False, recursive=False)
    print("PLACED", made, "rays at the sun", round(sun.x), round(sun.y), round(sun.z))
    return made


def run(rebuild_materials=False):
    glow, ray = materials(rebuild=rebuild_materials)
    placed = scene(ray)
    report = {
        "glow_material": GLOW_PATH,
        "ray_material": RAY_PATH,
        "rays": placed,
        "ray_inner": RAY_INNER,
        "ray_outer": RAY_OUTER,
        "current_map": _world().get_package().get_name(),
    }
    print("REPORT", json.dumps(report, indent=1))
    return report


if __name__ == "__main__":
    run()

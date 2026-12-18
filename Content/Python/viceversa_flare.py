"""Vice Versa lens flare: flat paper ghosts that tag along the sun line.

Safe to run more than once. It builds, under /Game/ViceVersa/Materials:

  MI_VV_Flare   an instance of M_VV_SunGlow lifted 60 percent toward white, so
                the flare pieces are paler than the sun and the halo

Then it places six flat paper pieces on the line from the sun to the beach and
attaches them to the sun pivot of AViceVersaDayNightCycle. They rise, cross and
set with the sun, they take their colour from the cycle, and they sit in front
of the sky, the clouds and the sun. Nothing is transparent: each piece is a
cutout.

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
TAG = "ViceVersaFlare"

MPC_PATH = MATS + "/MPC_ViceVersa"
GLOW_PATH = MATS + "/M_VV_SunGlow"
FLARE_PATH = MATS + "/MI_VV_Flare"
CYLINDER = "/Engine/BasicShapes/Cylinder.Cylinder"
CUBE = "/Engine/BasicShapes/Cube.Cube"
CYCLE_CLASS = "ViceVersaDayNightCycle"

# Where the flare line ends: the beach in front of the house.
CENTRE = (0.0, 0.0, 300.0)

# How far along the line from the sun to CENTRE (the editor pose), the radius
# in cm at the 1400 cm ghost depth the loop uses, and the shape.
PIECES = (
    (0.62, 34.0, "disc"),
    (0.52, 15.0, "diamond"),
    (0.42, 52.0, "disc"),
    (0.32, 21.0, "diamond"),
    (0.20, 9.0, "disc"),
    (0.10, 27.0, "disc"),
)

MEL = unreal.MaterialEditingLibrary


def _instance():
    if unreal.EditorAssetLibrary.does_asset_exist(FLARE_PATH):
        instance = unreal.load_asset(FLARE_PATH)
    else:
        factory = unreal.MaterialInstanceConstantFactoryNew()
        instance = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            "MI_VV_Flare", MATS, unreal.MaterialInstanceConstant, factory)
        print("CREATED", FLARE_PATH)

    parent = unreal.load_asset(GLOW_PATH)
    if parent is None:
        raise RuntimeError("Missing " + GLOW_PATH + ". Run viceversa_light.py first.")
    if instance.get_editor_property("parent") is not parent:
        instance.set_editor_property("parent", parent)
    MEL.set_material_instance_scalar_parameter_value(instance, "GlowLift", 0.75)
    MEL.update_material_instance(instance)
    unreal.EditorAssetLibrary.save_asset(FLARE_PATH, only_if_is_dirty=False)
    print("FLARE MATERIAL", FLARE_PATH)
    return instance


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
        if actor.get_actor_label().startswith("VV_Flare_") or \
                TAG in [str(tag) for tag in actor.get_editor_property("tags")]:
            editor.destroy_actor(actor)
            removed += 1
    return removed


def scene(flare):
    if _world() is None:
        raise RuntimeError("No editor world")
    if _world().get_package().get_name() != MAP_NAME:
        if not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level(LEVEL):
            raise RuntimeError("Could not load " + LEVEL)

    cycle = _cycle()
    if cycle is None:
        raise RuntimeError("No " + CYCLE_CLASS + " in the level")
    pivot = _pivot(cycle)
    if pivot is None:
        raise RuntimeError("The cycle actor has no SunPivot component")

    print("REMOVED", _clear(), "old flare pieces")

    base = cycle.get_actor_location()
    rel = pivot.get_editor_property("relative_location")
    sun = unreal.Vector(base.x + rel.x, base.y + rel.y, base.z + rel.z)
    towards = unreal.Vector(CENTRE[0] - sun.x, CENTRE[1] - sun.y, CENTRE[2] - sun.z)
    length = math.sqrt(towards.x ** 2 + towards.y ** 2 + towards.z ** 2)
    towards = unreal.Vector(towards.x / length, towards.y / length, towards.z / length)

    # The pieces face the beach, like the sun disc does.
    bearing = math.degrees(math.atan2(sun.y, sun.x))
    outward = unreal.Vector(math.cos(math.radians(bearing)), math.sin(math.radians(bearing)), 0.0)
    disc_rotation = unreal.Rotator(pitch=-90.0, yaw=bearing + 180.0, roll=0.0)
    sideways = unreal.Vector(-math.sin(math.radians(bearing)), math.cos(math.radians(bearing)), 0.0)
    upward = unreal.Vector(0.0, 0.0, 1.0)

    editor = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    cylinder = unreal.load_asset(CYLINDER)
    cube = unreal.load_asset(CUBE)
    if cylinder is None or cube is None:
        raise RuntimeError("Missing a basic shape mesh")

    made = 0
    for index, (along, radius, shape) in enumerate(PIECES):
        reach = length * along
        location = unreal.Vector(sun.x + towards.x * reach,
                                 sun.y + towards.y * reach,
                                 sun.z + towards.z * reach)
        size = radius
        if shape == "diamond":
            # A cube turned 45 degrees in its own plane reads as a paper rhombus.
            direction = unreal.Vector(sideways.x + upward.x, sideways.y + upward.y,
                                      sideways.z + upward.z)
            rotation = unreal.MathLibrary.make_rot_from_xz(direction, outward)
            mesh = cube
            scale = unreal.Vector(size / 100.0, size / 100.0, 0.04)
        else:
            rotation = disc_rotation
            mesh = cylinder
            scale = unreal.Vector(size / 50.0, size / 50.0, 0.04)

        actor = editor.spawn_actor_from_object(mesh, location, rotation)
        if actor is None:
            print("FAILED", index)
            continue
        actor.set_actor_label("VV_Flare_%02d" % index)
        actor.set_actor_scale3d(scale)
        actor.set_actor_location(location, False, False)
        actor.set_actor_rotation(rotation, False)
        component = actor.static_mesh_component
        component.set_material(0, flare)
        component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        component.set_collision_profile_name("NoCollision")
        component.set_mobility(unreal.ComponentMobility.MOVABLE)
        # No attachment: AViceVersaDayNightCycle::PlaceFlare puts each piece in
        # camera space every refresh, which is what a lens flare needs. The tag
        # carries the slot, which sets how far the ghost sits from the sun line.
        try:
            actor.set_editor_property("tags", [unreal.Name(TAG), unreal.Name("FlareSlot%d" % index)])
        except Exception:
            pass
        made += 1

    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    unreal.EditorAssetLibrary.save_directory(MATS, only_if_is_dirty=False, recursive=False)
    print("PLACED", made, "flare pieces from the sun", round(sun.x), round(sun.y), round(sun.z))
    return made


def run():
    flare = _instance()
    placed = scene(flare)
    report = {
        "material": FLARE_PATH,
        "pieces": placed,
        "current_map": _world().get_package().get_name(),
    }
    print("REPORT", json.dumps(report, indent=1))
    return report


if __name__ == "__main__":
    run()

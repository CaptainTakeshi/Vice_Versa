"""Vice Versa doors: three leaves, shut until the player walks into them.

Safe to run more than once. It works on the placed house actor in the level:

  DoorPanel, BackDoor, SideDoor
               each leaf keeps its shut pose in a component tag, DoorHome =
               x,y,z of the pose, its yaw, the swing in degrees and the end of
               the leaf that holds the hinge (+1 or -1). AViceVersaPlayerCharacter
               reads that tag. A leaf is solid (`BlockAllDynamic`), so a shut door
               stops the player and only opens while the player pushes into it.
               It falls shut again once the player is 200 cm away, so no door
               state is saved anywhere and a saved level always reads shut.

               The knob and the panes of a leaf are attached to it here, so they
               travel with the leaf when it swings. They are separate parts of
               the house in the C++ build, and the level keeps the attachment.

AViceVersaBeachHouse writes the front door tag in its constructor. This script is
the level-side copy for all three doors: Live Coding patches a constructor but
does not rebuild the class default object, so a rebuilt house still carries the
old door until the editor restarts. Run this after step 2 in that case, and after
any re-spawn of the house.

The door knob of the front door is not set here: AViceVersaBeachHouse::OnConstruction
makes it on the door leaf, so after a change to that code the house must be deleted
and spawned again (spawn_actor_from_class at 800, 600, 0) and this script run next.

run()
"""

import json

import unreal

HOUSE = "VV_BeachHouse"
TAG = "DoorHome=%.1f,%.1f,%.1f,%.1f,%.1f,%.1f"

# Panel, swing in degrees, hinge end along the leaf's wide axis, parts that must
# travel with the leaf. The back door opens into the hall, the side door into the
# room, so their swings are negative.
DOORS = (
    ("DoorPanel", 95.0, 1.0, ()),
    ("BackDoor", -95.0, -1.0,
     ("BackDoorWindow", "BackDoorMullionV", "BackDoorMullionH", "BackDoorKnob")),
    ("SideDoor", -95.0, -1.0, ("SideDoorKnob",)),
)


def _world():
    return unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()


def _house():
    for actor in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
        if actor.get_actor_label() == HOUSE:
            return actor
    return None


def _parts(house):
    found = {}
    for component in house.get_components_by_class(unreal.StaticMeshComponent):
        found[component.get_name()] = component
    return found


def run():
    if _world() is None:
        raise RuntimeError("No editor world")

    house = _house()
    if house is None:
        raise RuntimeError("No " + HOUSE + " in the level. Run viceversa_step2.py first.")

    parts = _parts(house)
    report = []
    for panel_name, swing, hinge_end, travellers in DOORS:
        panel = parts.get(panel_name)
        if panel is None:
            raise RuntimeError("The house has no " + panel_name + " component.")

        for part_name in travellers:
            part = parts.get(part_name)
            if part is None:
                raise RuntimeError("The house has no " + part_name + " component.")
            part.attach_to_component(panel, "",
                                     unreal.AttachmentRule.KEEP_WORLD,
                                     unreal.AttachmentRule.KEEP_WORLD,
                                     unreal.AttachmentRule.KEEP_WORLD,
                                     False)

        # A shut leaf is solid, so the player has to push it to get through.
        panel.set_collision_profile_name("BlockAllDynamic")

        location = panel.get_editor_property("relative_location")
        yaw = panel.get_editor_property("relative_rotation").yaw
        panel.set_editor_property("component_tags",
                                  [unreal.Name(TAG % (location.x, location.y, location.z,
                                                      yaw, swing, hinge_end))])
        report.append({
            "panel": panel_name,
            "parts": list(travellers),
            "world": str(panel.get_world_location()),
            "tag": str(panel.get_editor_property("component_tags")),
        })

    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    print("DOORS", json.dumps(report, indent=1))
    return report


if __name__ == "__main__":
    run()

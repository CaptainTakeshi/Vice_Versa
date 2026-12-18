"""Vice Versa play rig. Run this on its own, never inside another script.

Sets the level's GameMode override to the C++ AViceVersaGameMode, which spawns
AViceVersaPlayerCharacter at VV_PlayerStart. Assigning a class property and then
creating actors in the same Python call trips a UE assertion, so keep this file
to the assignment only. Save the level in a separate call afterwards.
"""

import unreal


def run():
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    settings = world.get_world_settings()
    game_mode = unreal.load_class(None, "/Script/Vice_Versa.ViceVersaGameMode")
    if game_mode is None:
        print("C++ class ViceVersaGameMode is not loaded (build first)")
        return None
    settings.set_editor_property("default_game_mode", game_mode)
    current = settings.get_editor_property("default_game_mode")
    print("GAME MODE", current)
    return str(current)

"""Give the paper shadow slabs their run in cm, once.

AViceVersaDayNightCycle::UpdateShadows swings every component whose name ends
in "Shadow" away from the sun and makes it longer as the sun drops. The length
to start from is read from the component tag "ShadowRun=<cm>", so the tag is
the only thing to change here when a slab is resized. Run this again after a
slab is added or resized.
"""

import unreal

# Component name -> its authored length in cm, along the slab's own X.
RUNS = {
    "HouseShadow": 1100.0,
    "BoxShadow": 240.0,
    "PalmShadow": 220.0,
}


def run():
    subsystem = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    changed = 0
    for actor in subsystem.get_all_level_actors():
        for component in actor.get_components_by_class(unreal.SceneComponent):
            name = component.get_name()
            if not name.endswith("Shadow"):
                continue

            base = RUNS.get(name)
            if base is None:
                scale = component.get_editor_property("relative_scale3d")
                base = round(scale.x * 100.0)
                print("NO ENTRY for %s, using its scale: %d cm" % (name, base))

            tags = [str(tag) for tag in component.get_editor_property("component_tags")]
            tags = [tag for tag in tags if not tag.startswith("ShadowRun=")]
            tags.append("ShadowRun=%d" % base)
            component.set_editor_property("component_tags", [unreal.Name(tag) for tag in tags])
            changed += 1
            print("TAGGED %s on %s: %d cm" % (name, actor.get_actor_label(), base))

    print("REPORT {0}".format({"shadow_slabs": changed}))


if __name__ == "__main__":
    run()

"""Vice Versa, Step 2 beach house blockout. Safe to run more than once.

Runs the Step 1 script first (materials, level, sky, sand, post process, box and
palm), then places the C++ actor AViceVersaBeachHouse at (800, 600).
The house is one actor; re-running replaces it.
"""

import json

import unreal

ROOT = "/Game/ViceVersa"
LEVEL = ROOT + "/Maps/L_ViceVersa"
LABEL = "VV_BeachHouse"
TAG = "ViceVersaStep2"


def _step1():
    path = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()) + "Python/viceversa_step1.py"
    module = {"__name__": "viceversa_step1"}
    with open(path, "rb") as handle:
        exec(compile(handle.read(), path, "exec"), module)
    return module


def run():
    step1 = _step1()
    step1["run"](look_test_location=(-500.0, 50.0), show_box=False)

    house_class = getattr(unreal, "ViceVersaBeachHouse", None)
    if house_class is None:
        print("C++ class ViceVersaBeachHouse is not loaded yet (build and relaunch)")
        return None

    editor_actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    old = step1["_find"](LABEL)
    if old is not None:
        editor_actors.destroy_actor(old)
        print("REPLACED", LABEL)

    house = step1["_place"](house_class, LABEL, unreal.Vector(800.0, 600.0, 0.0))
    house.set_editor_property("tags", [unreal.Name(TAG)])

    # Spawn on the sand in front of the porch, facing it.
    step1["_place"](unreal.PlayerStart, "VV_PlayerStart",
                     unreal.Vector(700.0, -380.0, 120.0),
                     unreal.Rotator(pitch=0.0, yaw=90.0, roll=0.0))
    print("PLAYER START", step1["_find"]("VV_PlayerStart").get_actor_location())

    components = 0
    try:
        components = len(house.get_components_by_class(unreal.StaticMeshComponent))
    except Exception as error:
        print("COMPONENT COUNT:", error)

    bounds = None
    try:
        origin, extent = house.get_actor_bounds(False)
        bounds = [[round(value, 1) for value in (origin.x, origin.y, origin.z)],
                  [round(value, 1) for value in (extent.x, extent.y, extent.z)]]
    except Exception as error:
        print("BOUNDS:", error)

    step1["_levels"]().save_current_level()
    unreal.EditorAssetLibrary.save_directory(ROOT, only_if_is_dirty=False, recursive=True)

    report = {
        "level": LEVEL,
        "house": LABEL,
        "static_mesh_components": components,
        "bounds_origin_extent": bounds,
        "materials": sorted(str(asset) for asset in
                            unreal.EditorAssetLibrary.list_assets(ROOT + "/Materials", recursive=False)),
    }
    print("REPORT", json.dumps(report, indent=1))
    return report

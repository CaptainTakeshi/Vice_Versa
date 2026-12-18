"""Vice Versa cars: place the paper cars for the steal-a-car slice.

Run inside the editor after the ViceVersaCar class is built:
    import viceversa_cars; viceversa_cars.run()

Safe to run more than once: it deletes only the actors it placed (label
VV_Car_* or tag ViceVersaCar). One car sits on the sand near VV_PlayerStart,
two sit at the curb of the nearest asphalt street in the beach town.
"""

import math

import unreal

TAG = "ViceVersaCar"
MATS = "/Game/ViceVersa/Materials"
START_CAR = ("VV_Car_Start", 450.0, -380.0, 90.0, MATS + "/MI_VV_Sun")
# Fallback road point by the beach town streets, in world cm (map pixel 512, 253).
DOWNTOWN_TARGET = (4258.0, 2576.0)
DOWNTOWN_FALLBACK_YAW = -43.0


def _actors():
    return unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()


def _clear():
    removed = 0
    for actor in _actors():
        if actor.get_actor_label().startswith("VV_Car_"):
            unreal.get_editor_subsystem(unreal.EditorActorSubsystem).destroy_actor(actor)
            removed += 1
    return removed


def _player_start():
    """The level's PlayerStart, so the starter car always sits by the spawn."""
    for actor in _actors():
        if isinstance(actor, unreal.PlayerStart):
            location = actor.get_actor_location()
            return location.x, location.y, actor.get_actor_rotation().yaw
    return None


def _road_anchor(target):
    """Find the nearest asphalt slab to target, with a road fallback.

    The town places the streets as instanced paper slabs. Each slab is long on
    its own X axis, so its instance yaw is the road direction. Chalk slabs are
    paint marks and pave slabs are sidewalks, so asphalt wins.
    """
    best = None
    best_priority = 2
    best_distance = 1.0e12
    for actor in _actors():
        label = actor.get_actor_label().lower()
        if "asphalt" in label:
            priority = 0
        elif "road" in label or "street" in label:
            priority = 1
        else:
            continue
        for component in actor.get_components_by_class(unreal.InstancedStaticMeshComponent):
            try:
                count = component.get_instance_count()
            except Exception:
                continue
            step = max(1, count // 4000)
            for index in range(0, count, step):
                try:
                    transform = component.get_instance_transform(index, True)
                except Exception:
                    continue
                location = transform.translation
                distance = (location.x - target[0]) ** 2 + (location.y - target[1]) ** 2
                if priority < best_priority or (priority == best_priority and distance < best_distance):
                    best_priority = priority
                    best_distance = distance
                    best = (location.x, location.y, transform.rotation.rotator().yaw)
    if best is None:
        return None
    return best, math.sqrt(best_distance)


def _spawn(car_class, label, x, y, yaw, material):
    car = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).spawn_actor_from_class(
        car_class,
        unreal.Vector(x, y, 20.0),
        unreal.Rotator(pitch=0.0, yaw=yaw, roll=0.0))
    car.set_actor_label(label)
    try:
        car.set_editor_property("tags", [unreal.Name(TAG)])
    except Exception as error:
        print("TAG FAILED", label, error)
    for component in car.get_components_by_class(unreal.StaticMeshComponent):
        if component.get_name() == "Body":
            asset = unreal.load_asset(material)
            if asset is not None:
                component.set_material(0, asset)
    return car


def run():
    car_class = getattr(unreal, "ViceVersaCar", None)
    if car_class is None:
        print("ViceVersaCar is not loaded; build and relaunch the editor first")
        return None

    removed = _clear()

    placed = []
    spawn = _player_start()
    if spawn is None:
        start_x, start_y, start_yaw = START_CAR[1], START_CAR[2], START_CAR[3]
        print("NO PLAYERSTART, starter car on the fallback point")
    else:
        # 250 cm to the right of the spawn: close enough for E, clear of the capsule.
        right = (-math.sin(math.radians(spawn[2])), math.cos(math.radians(spawn[2])))
        start_x = spawn[0] + right[0] * 250.0
        start_y = spawn[1] + right[1] * 250.0
        start_yaw = spawn[2]
    placed.append(_spawn(car_class, START_CAR[0], start_x, start_y, start_yaw, START_CAR[4]))

    anchor = _road_anchor((start_x, start_y))
    if anchor is None:
        print("NO ROAD ANCHOR, downtown cars on the fallback point")
        anchor = ((DOWNTOWN_TARGET[0], DOWNTOWN_TARGET[1], DOWNTOWN_FALLBACK_YAW), -1.0)
    (road_x, road_y, road_yaw), distance = anchor
    forward = (math.cos(math.radians(road_yaw)), math.sin(math.radians(road_yaw)))
    right = (-math.sin(math.radians(road_yaw)), math.cos(math.radians(road_yaw)))
    # Park 220 cm off the centreline, toward the south curb.
    park_x = road_x - right[0] * 220.0
    park_y = road_y - right[1] * 220.0
    for index, offset in enumerate((-350.0, 350.0)):
        x = park_x + forward[0] * offset
        y = park_y + forward[1] * offset
        placed.append(_spawn(car_class, "VV_Car_Downtown_%d" % (index + 1), x, y, road_yaw,
                             MATS + "/MI_VV_Fabric" if index == 0 else MATS + "/MI_VV_Leaf"))

    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()

    report = {
        "removed": removed,
        "spawn": None if spawn is None else [round(spawn[0], 1), round(spawn[1], 1), round(spawn[2], 1)],
        "anchor": [round(road_x, 1), round(road_y, 1), round(road_yaw, 1)],
        "anchor_distance": round(distance, 1),
        "cars": [[car.get_actor_label(),
                  [round(car.get_actor_location().x, 1), round(car.get_actor_location().y, 1)]] for car in placed],
    }
    print("REPORT", report)
    return report

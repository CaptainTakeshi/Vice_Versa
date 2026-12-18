"""Vice Versa life: paper pedestrians and town traffic on fixed routes.

Run inside the editor after the ViceVersaPedestrian class is built and the car
route code is live:
    import viceversa_life; viceversa_life.run()

Safe to run more than once: it deletes only the actors it placed (label prefix
VV_Ped_ or VV_Traffic_). Four people walk the beach path and the town
sidewalks. Two cars drive one way east along the north lane of the beach-town
street, then wrap from the east end back to the west.
"""

import math

import unreal

TAG = "ViceVersaLife"
MATS = "/Game/ViceVersa/Materials"

# The main beach-town street: one asphalt slab, 78 m long, 16 degrees.
ROAD_X = -994.0
ROAD_Y = 2136.0
ROAD_YAW = 16.0
HALF_LENGTH = 3300.0

# People and cars that share the same street frame.
SIDE_NORTH = 405.0
SIDE_SOUTH = -405.0
LANE_NORTH = 150.0
ROAD_END = 3400.0


def _actors():
    return unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()


def _clear():
    removed = 0
    subsystem = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for actor in _actors():
        label = actor.get_actor_label()
        if label.startswith("VV_Ped_") or label.startswith("VV_Traffic_"):
            subsystem.destroy_actor(actor)
            removed += 1
    return removed


def _frame():
    angle = math.radians(ROAD_YAW)
    forward = (math.cos(angle), math.sin(angle))
    side = (-math.sin(angle), math.cos(angle))
    return forward, side


def _point(along, side_offset, height):
    forward, side = _frame()
    return unreal.Vector(
        ROAD_X + forward[0] * along + side[0] * side_offset,
        ROAD_Y + forward[1] * along + side[1] * side_offset,
        height)


def _label(actor, label):
    actor.set_actor_label(label)
    actor.set_editor_property("tags", [unreal.Name(TAG)])


def _paint(actor, parts):
    """Set the material of each named static mesh component."""
    for component in actor.get_components_by_class(unreal.StaticMeshComponent):
        path = parts.get(component.get_name())
        if path:
            asset = unreal.load_asset(path)
            if asset is not None:
                component.set_material(0, asset)


def _pedestrian(class_type, label, route, shirt, pants, skin):
    first = route[0]
    actor = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).spawn_actor_from_class(
        class_type,
        first,
        unreal.Rotator(pitch=0.0, yaw=0.0, roll=0.0))
    _label(actor, label)
    actor.set_route(route, True)
    _paint(actor, {
        "Torso": shirt,
        "ArmLeft": shirt,
        "ArmRight": shirt,
        "LegLeft": pants,
        "LegRight": pants,
        "Head": skin,
    })
    return actor


def _traffic(class_type, label, route, start_index, body, spawn=None):
    point = route[start_index] if spawn is None else spawn
    target = route[start_index]
    if math.hypot(target.x - point.x, target.y - point.y) < 1.0:
        target = route[(start_index + 1) % len(route)]
    yaw = math.degrees(math.atan2(target.y - point.y, target.x - point.x))
    actor = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).spawn_actor_from_class(
        class_type,
        unreal.Vector(point.x, point.y, 20.0),
        unreal.Rotator(pitch=0.0, yaw=yaw, roll=0.0))
    _label(actor, label)
    actor.set_route(route, start_index)
    _paint(actor, {"Body": body})
    return actor


def _traffic_route():
    """One-way along the street: the car wraps from the east end to the west."""
    return [
        _point(-ROAD_END, LANE_NORTH, 4.0),
        _point(ROAD_END, LANE_NORTH, 4.0),
    ]


def run():
    ped_class = getattr(unreal, "ViceVersaPedestrian", None)
    car_class = getattr(unreal, "ViceVersaCar", None)
    if ped_class is None or car_class is None:
        print("Life classes are not loaded; build and relaunch the editor first")
        return None

    removed = _clear()

    people = []
    people.append(_pedestrian(
        ped_class, "VV_Ped_Path_1",
        [
            unreal.Vector(590.0, -2550.0, 6.0),
            unreal.Vector(590.0, -2050.0, 6.0),
        ],
        MATS + "/MI_VV_Sun", MATS + "/MI_VV_Line", MATS + "/MI_VV_Trim"))
    people.append(_pedestrian(
        ped_class, "VV_Ped_Walk_1",
        [_point(-1200.0, SIDE_NORTH, 2.0), _point(900.0, SIDE_NORTH, 2.0)],
        MATS + "/MI_VV_Couch", MATS + "/MI_VV_Roof", MATS + "/MI_VV_Trim"))
    people.append(_pedestrian(
        ped_class, "VV_Ped_Walk_2",
        [_point(600.0, SIDE_NORTH, 2.0), _point(2400.0, SIDE_NORTH, 2.0)],
        MATS + "/MI_VV_Leaf", MATS + "/MI_VV_Bamboo", MATS + "/MI_VV_Sand"))
    people.append(_pedestrian(
        ped_class, "VV_Ped_Walk_3",
        [_point(-1800.0, SIDE_SOUTH, 2.0), _point(1800.0, SIDE_SOUTH, 2.0)],
        MATS + "/MI_VV_Fabric", MATS + "/MI_VV_Roof", MATS + "/MI_VV_Trim"))

    route = _traffic_route()
    traffic = [
        _traffic(car_class, "VV_Traffic_1", route, 0, MATS + "/MI_VV_Couch"),
        _traffic(car_class, "VV_Traffic_2", route, 1, MATS + "/MI_VV_Bamboo",
                 spawn=_point(0.0, LANE_NORTH, 20.0)),
    ]

    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()

    report = {
        "removed": removed,
        "people": [[actor.get_actor_label(),
                    [round(actor.get_actor_location().x, 1),
                     round(actor.get_actor_location().y, 1)]] for actor in people],
        "traffic": [[actor.get_actor_label(),
                     [round(actor.get_actor_location().x, 1),
                      round(actor.get_actor_location().y, 1)]] for actor in traffic],
        "route": [[round(point.x, 1), round(point.y, 1)] for point in route],
    }
    print("REPORT", report)
    return report

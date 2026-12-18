"""Vice Versa, Step 3: paper flat look and the day and night cycle.

Safe to run more than once. It builds, under /Game/ViceVersa/Materials:

  MPC_ViceVersa     the five colours the loop writes: Tint, SkyTopColor,
                    SkyBottomColor, SunColor, SunBandColor
  M_VV_PaperFibre   unlit paper: Color x two grain octaves x MPC Tint
  M_VV_SkyGradient  unlit sky: MPC SkyBottomColor to SkyTopColor by height
  M_VV_SunDisc      unlit flat disc, colour from MPC SunColor
  M_VV_SunBand      unlit flat stripe, colour from MPC SunBandColor

Then it points every MI_VV_* paper instance at M_VV_PaperFibre (their Color
override stays), puts the gradient on VV_Sky, and places VV_DayNightCycle.

Every colour is display referred and is sent unchanged, because
M_VV_NeutralTone replaces the tonemapper.

run(materials=True, scene=True, rebuild=False)
"""

import json
import os

import unreal

ROOT = "/Game/ViceVersa"
MATS = ROOT + "/Materials"
LEVEL = ROOT + "/Maps/L_ViceVersa"
MAP_NAME = "L_ViceVersa"
TAG = "ViceVersaStep3"

MPC_PATH = MATS + "/MPC_ViceVersa"
FIBRE_PATH = MATS + "/M_VV_PaperFibre"
SKY_PATH = MATS + "/M_VV_SkyGradient"
SUN_PATH = MATS + "/M_VV_SunDisc"
BAND_PATH = MATS + "/M_VV_SunBand"

CYCLE_CLASS_PATH = "/Script/Vice_Versa.ViceVersaDayNightCycle"

PAPER_PARENTS = ("M_VV_Paper", "M_VV_PaperFibre")

MEL = unreal.MaterialEditingLibrary

# MI name, palette key. Colour source for the paper instances.
INSTANCES = [
    ("MI_VV_Sky", "sky"),
    ("MI_VV_Sand", "sand"),
    ("MI_VV_House", "house"),
    ("MI_VV_Trim", "trim"),
    ("MI_VV_Roof", "roof"),
    ("MI_VV_Siding", "siding"),
    ("MI_VV_Sun", "sun"),
    ("MI_VV_Leaf", "leaves"),
    ("MI_VV_Wood", "wood"),
    ("MI_VV_Floor", "floor"),
    ("MI_VV_Metal", "metal"),
    ("MI_VV_Fabric", "fabric"),
    ("MI_VV_Couch", "couch"),
    ("MI_VV_Bamboo", "bamboo"),
    ("MI_VV_Line", "line"),
]

MPC_VECTORS = ("Tint", "SkyTopColor", "SkyBottomColor", "SunColor", "SunBandColor")

# NightAmount: 1 at night, 0 by day. The cycle writes it and M_VV_Star reads
# it, so the stars fade in and out with the palette.
MPC_SCALARS = ("NightAmount",)


def _content_dir():
    return unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir())


def _palette():
    path = os.path.join(_content_dir(), "ViceVersa", "Data", "palette.json")
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def _linear(hex_text):
    text = hex_text.lstrip("#")
    raw = [int(text[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return unreal.LinearColor(raw[0], raw[1], raw[2], 1.0)


def _ensure_dir(path):
    if not unreal.EditorAssetLibrary.does_directory_exist(path):
        unreal.EditorAssetLibrary.make_directory(path)


def _asset(name, folder, cls, factory, path=None):
    full = path or (folder + "/" + name)
    if unreal.EditorAssetLibrary.does_asset_exist(full):
        return unreal.load_asset(full), False
    created = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, cls, factory)
    return created, True


def _clear(material):
    """Delete the old nodes, but never one the editor still roots.

    delete_material_expression marks the node as garbage, and MarkAsGarbage
    asserts !IsRooted() (UObjectBaseUtility.h:209) when the node is rooted.
    That assert corrupts the in-process Python interpreter: every later call
    fails with "unknown opcode" and then the editor crashes with 0xC0000005,
    so Python stays dead until a restart. A collection parameter is rooted
    while MPC_ViceVersa is loaded, so it stays; _collection reuses it.
    """
    for expression in list(MEL.get_material_expressions(material)):
        if isinstance(expression, unreal.MaterialExpressionCollectionParameter):
            continue
        MEL.delete_material_expression(material, expression)
    return len(MEL.get_material_expressions(material))


def _node(material, cls, x, y):
    expression = MEL.create_material_expression(material, cls, x, y)
    if expression is None:
        raise RuntimeError("Could not create material node " + cls.__name__)
    return expression


def _const(material, value, x, y):
    node = _node(material, unreal.MaterialExpressionConstant, x, y)
    node.set_editor_property("r", float(value))
    return node


def _scalar(material, name, value, x, y):
    node = _node(material, unreal.MaterialExpressionScalarParameter, x, y)
    node.set_editor_property("parameter_name", name)
    node.set_editor_property("default_value", float(value))
    return node


def _color(material, name, value, x, y):
    node = _node(material, unreal.MaterialExpressionVectorParameter, x, y)
    node.set_editor_property("parameter_name", name)
    node.set_editor_property("default_value", value)
    return node


def _collection(material, mpc, name, x, y):
    # Reuse the node that is already there. It must not be deleted and made
    # again, because it is rooted while MPC_ViceVersa is loaded (see _clear).
    for expression in MEL.get_material_expressions(material):
        if isinstance(expression, unreal.MaterialExpressionCollectionParameter) \
                and str(expression.get_editor_property("parameter_name")) == name:
            if expression.get_editor_property("collection") is None:
                expression.set_editor_property("collection", mpc)
            return expression
    node = _node(material, unreal.MaterialExpressionCollectionParameter, x, y)
    node.set_editor_property("collection", mpc)
    node.set_editor_property("parameter_name", name)
    return node


def _link(material, source, target, target_input):
    if not MEL.connect_material_expressions(source, "", target, target_input):
        raise RuntimeError("Link failed: " + source.get_name() + " -> " + target.get_name() + " " + target_input)


def _op(material, cls, x, y, a, b, inputs=("A", "B")):
    node = _node(material, cls, x, y)
    _link(material, a, node, inputs[0])
    if b is not None:
        _link(material, b, node, inputs[1])
    return node


def _unlit(material, two_sided=True):
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    material.set_editor_property("two_sided", two_sided)
    try:
        material.set_editor_property("used_with_static_lighting", False)
    except Exception:
        pass


def _build(name, builder, rebuild):
    material, created = _asset(name, MATS, unreal.Material, unreal.MaterialFactoryNew())
    if not created and not rebuild and len(MEL.get_material_expressions(material)) > 0:
        print("KEPT", MATS + "/" + name)
        return material
    _clear(material)
    _unlit(material)
    builder(material)
    MEL.layout_material_expressions(material)
    MEL.recompile_material(material)
    unreal.EditorAssetLibrary.save_asset(MATS + "/" + name, only_if_is_dirty=False)
    print(("CREATED" if created else "UPDATED"), MATS + "/" + name)
    return material


# ---------------------------------------------------------------------------
# Material parameter collection
# ---------------------------------------------------------------------------

def _mpc(palette, rebuild=False):
    collection, created = _asset("MPC_ViceVersa", MATS, unreal.MaterialParameterCollection,
                                 None, path=MPC_PATH)
    if collection is None:
        print("MPC: create failed, the paper tint stays white")
        return None

    values = {
        "Tint": _linear(palette["sunset"]["tint"]),
        "SkyTopColor": _linear(palette["sunset"]["sky_top"]),
        "SkyBottomColor": _linear(palette["sunset"]["sky_bottom"]),
        "SunColor": _linear(palette["sunset"]["sun"]),
        "SunBandColor": _linear(palette["sunset"]["sun_band"]),
    }

    existing = {}
    for parameter in collection.get_editor_property("vector_parameters"):
        existing[str(parameter.get_editor_property("parameter_name"))] = parameter

    ordered = []
    for name in MPC_VECTORS:
        value = values[name]
        if name in existing and not rebuild:
            parameter = existing[name]
        else:
            parameter = unreal.CollectionVectorParameter()
            parameter.set_editor_property("parameter_name", name)
        parameter.set_editor_property("default_value", value)
        ordered.append(parameter)

    existing_scalars = {}
    for parameter in collection.get_editor_property("scalar_parameters"):
        existing_scalars[str(parameter.get_editor_property("parameter_name"))] = parameter

    scalars = []
    for name in MPC_SCALARS:
        if name in existing_scalars and not rebuild:
            parameter = existing_scalars[name]
        else:
            parameter = unreal.CollectionScalarParameter()
            parameter.set_editor_property("parameter_name", name)
        parameter.set_editor_property("default_value", 0.0)
        scalars.append(parameter)

    collection.set_editor_property("vector_parameters", ordered)
    collection.set_editor_property("scalar_parameters", scalars)
    unreal.EditorAssetLibrary.save_asset(MPC_PATH, only_if_is_dirty=False)
    print(("CREATED" if created else "UPDATED"), MPC_PATH, len(ordered), "vector parameters",
          len(scalars), "scalar parameters")
    return collection


# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------

def _paper(material, mpc):
    """Color x (1 + grain + mottle) x Tint. This is the paper of the whole set."""
    color = _color(material, "Color", unreal.LinearColor(0.8, 0.8, 0.8, 1.0), -1500, -260)
    grain_amount = _scalar(material, "GrainStrength", 0.05, -1700, 60)
    grain_scale = _scalar(material, "GrainScale", 5.0, -1700, 180)
    mottle_amount = _scalar(material, "MottleStrength", 0.06, -1700, 300)
    mottle_scale = _scalar(material, "MottleScale", 0.06, -1700, 420)
    half = _const(material, 0.5, -1700, 540)
    one = _const(material, 1.0, -1200, 640)

    world = _node(material, unreal.MaterialExpressionWorldPosition, -2000, 120)

    fine_position = _op(material, unreal.MaterialExpressionMultiply, -1850, 120, world, grain_scale)
    fine = _op(material, unreal.MaterialExpressionNoise, -1650, 120, fine_position, None, ("World Position",))
    fine_centered = _op(material, unreal.MaterialExpressionSubtract, -1450, 120, fine, half)
    fine = _op(material, unreal.MaterialExpressionMultiply, -1250, 120, fine_centered, grain_amount)

    mottle_position = _op(material, unreal.MaterialExpressionMultiply, -1850, 360, world, mottle_scale)
    mottle = _op(material, unreal.MaterialExpressionNoise, -1650, 360, mottle_position, None, ("World Position",))
    mottle_centered = _op(material, unreal.MaterialExpressionSubtract, -1450, 360, mottle, half)
    mottle = _op(material, unreal.MaterialExpressionMultiply, -1250, 360, mottle_centered, mottle_amount)

    fibre_sum = _op(material, unreal.MaterialExpressionAdd, -1050, 240, fine, mottle)
    fibre = _op(material, unreal.MaterialExpressionAdd, -900, 340, fibre_sum, one)
    tinted = _op(material, unreal.MaterialExpressionMultiply, -750, 60, color, fibre)

    if mpc:
        # A collection parameter is a float4, and Multiply refuses float3 x float4,
        # so the tint is masked to RGB first.
        tint = _collection(material, mpc, "Tint", -900, -180)
        tint_rgb = _node(material, unreal.MaterialExpressionComponentMask, -700, -180)
        tint_rgb.set_editor_property("r", True)
        tint_rgb.set_editor_property("g", True)
        tint_rgb.set_editor_property("b", True)
        tint_rgb.set_editor_property("a", False)
        _link(material, tint, tint_rgb, "")
        tinted = _op(material, unreal.MaterialExpressionMultiply, -550, 60, tinted, tint_rgb)

    if not MEL.connect_material_property(tinted, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Could not connect the paper colour to Emissive Color")


def _sky(material, mpc):
    """BottomColor at the horizon, TopColor at the zenith, on the sphere normal."""
    falloff = _scalar(material, "Falloff", 0.8, -1600, 320)
    # The camera only sees the sky a few degrees above the horizon, so the ramp
    # is stretched: the top colour arrives about a third of the way up.
    span = _scalar(material, "SkySpan", 2.4, -1600, 440)
    normal = _node(material, unreal.MaterialExpressionVertexNormalWS, -1800, -120)
    mask = _node(material, unreal.MaterialExpressionComponentMask, -1600, -120)
    mask.set_editor_property("r", False)
    mask.set_editor_property("g", False)
    mask.set_editor_property("b", True)
    mask.set_editor_property("a", False)
    _link(material, normal, mask, "")

    stretched = _op(material, unreal.MaterialExpressionMultiply, -1450, -120, mask, span)
    saturate = _node(material, unreal.MaterialExpressionSaturate, -1300, -120)
    _link(material, stretched, saturate, "")
    ramp = _op(material, unreal.MaterialExpressionPower, -1200, -120, saturate, falloff, ("Base", "Exp"))

    bottom = _collection(material, mpc, "SkyBottomColor", -1200, 200) if mpc else \
        _color(material, "BottomColor", unreal.LinearColor(1.0, 0.31, 0.45, 1.0), -1200, 200)
    top = _collection(material, mpc, "SkyTopColor", -1200, 320) if mpc else \
        _color(material, "TopColor", unreal.LinearColor(0.66, 0.06, 0.55, 1.0), -1200, 320)

    blend = _node(material, unreal.MaterialExpressionLinearInterpolate, -800, 120)
    _link(material, bottom, blend, "A")
    _link(material, top, blend, "B")
    _link(material, ramp, blend, "Alpha")

    if not MEL.connect_material_property(blend, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Could not connect the sky gradient")


def _constant2(material, x_value, y_value, x, y):
    node = _node(material, unreal.MaterialExpressionConstant2Vector, x, y)
    node.set_editor_property("r", float(x_value))
    node.set_editor_property("g", float(y_value))
    return node


def _constant3(material, value, x, y):
    node = _node(material, unreal.MaterialExpressionConstant3Vector, x, y)
    node.set_editor_property("constant", value)
    return node


def _moon_spots(material, mpc):
    """Craters on the disc, only while the paper tint is dark, so at night.

    Night is read from the collection Tint: 0.55 luminance or more is day, and
    the night key sits at 0.31, so craters fade in after the sunset key.
    """
    tint = _collection(material, mpc, "Tint", -2000, 760)
    tint_rgb = _node(material, unreal.MaterialExpressionComponentMask, -1800, 760)
    tint_rgb.set_editor_property("r", True)
    tint_rgb.set_editor_property("g", True)
    tint_rgb.set_editor_property("b", True)
    tint_rgb.set_editor_property("a", False)
    _link(material, tint, tint_rgb, "")

    weights = _constant3(material, unreal.LinearColor(0.30, 0.59, 0.11, 1.0), -1800, 900)
    luma = _op(material, unreal.MaterialExpressionDotProduct, -1600, 800, tint_rgb, weights)
    gap = _op(material, unreal.MaterialExpressionSubtract, -1400, 760,
              _const(material, 0.55, -1600, 1000), luma)
    stretched = _op(material, unreal.MaterialExpressionMultiply, -1250, 820,
                    gap, _const(material, 3.33, -1400, 1000))
    night = _node(material, unreal.MaterialExpressionSaturate, -1100, 820)
    _link(material, stretched, night, "")

    uv = _node(material, unreal.MaterialExpressionTextureCoordinate, -2000, 1180)
    spots = None
    for index, (u, v, radius) in enumerate(((0.38, 0.60, 0.100), (0.60, 0.44, 0.070),
                                            (0.47, 0.32, 0.058), (0.31, 0.42, 0.045))):
        centre = _constant2(material, u, v, -1800, 1140 + index * 40)
        distance = _op(material, unreal.MaterialExpressionDistance, -1650, 1160, uv, centre)
        ratio = _op(material, unreal.MaterialExpressionDivide, -1500, 1160,
                    distance, _const(material, radius, -1650, 1320))
        edge = _op(material, unreal.MaterialExpressionSubtract, -1350, 1160,
                   _const(material, 1.0, -1500, 1320), ratio)
        hard = _op(material, unreal.MaterialExpressionMultiply, -1200, 1160,
                   edge, _const(material, 18.0, -1350, 1320))
        spot = _node(material, unreal.MaterialExpressionSaturate, -1050, 1160)
        _link(material, hard, spot, "")
        spots = spot if spots is None else _op(material, unreal.MaterialExpressionAdd,
                                              -900, 1160, spots, spot)

    return _op(material, unreal.MaterialExpressionMultiply, -600, 1000, spots, night)


def _body(material, mpc, parameter, hint, craters=False, base=None):
    """Flat colour plus the paper grain. Craters make the night moon face.

    Pass an existing collection node as base to grow the graph in place. Never
    delete the old nodes: deleting a material expression that Python has read
    trips the !IsRooted assert and crashes the interpreter.
    """
    if base is None:
        base = _collection(material, mpc, parameter, -1500, 0) if mpc else \
            _color(material, "Color", unreal.LinearColor(1.0, 1.0, 1.0, 1.0), -1500, 0)
    if mpc:
        # A collection parameter is a float4 and Multiply refuses float3 x float4.
        flat = _node(material, unreal.MaterialExpressionComponentMask, -1300, 0)
        flat.set_editor_property("r", True)
        flat.set_editor_property("g", True)
        flat.set_editor_property("b", True)
        flat.set_editor_property("a", False)
        _link(material, base, flat, "")
    else:
        flat = base

    grain_amount = _scalar(material, "GrainStrength", 0.035, -1900, 260)
    grain_scale = _scalar(material, "GrainScale", 5.0, -1900, 380)
    half = _const(material, 0.5, -1900, 500)
    one = _const(material, 1.0, -1100, 560)
    world = _node(material, unreal.MaterialExpressionWorldPosition, -2100, 260)
    fine_position = _op(material, unreal.MaterialExpressionMultiply, -1950, 260, world, grain_scale)
    fine = _op(material, unreal.MaterialExpressionNoise, -1780, 260, fine_position, None, ("World Position",))
    fibre = _op(material, unreal.MaterialExpressionAdd, -950, 300,
                _op(material, unreal.MaterialExpressionMultiply, -1150, 380,
                    _op(material, unreal.MaterialExpressionSubtract, -1300, 460, fine, half),
                    grain_amount), one)
    colour = _op(material, unreal.MaterialExpressionMultiply, -800, 120, flat, fibre)

    if craters and mpc:
        spots = _moon_spots(material, mpc)
        dip = _op(material, unreal.MaterialExpressionMultiply, -450, 420,
                  spots, _const(material, 0.20, -600, 520))
        colour = _op(material, unreal.MaterialExpressionMultiply, -300, 160, colour,
                     _op(material, unreal.MaterialExpressionSubtract, -150, 420, one, dip))

    if not MEL.connect_material_property(colour, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Could not connect " + hint)


# ---------------------------------------------------------------------------
# Scene
# ---------------------------------------------------------------------------

def _world():
    return unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()


def _levels():
    return unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)


def _actors():
    return unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()


def _find(label):
    for actor in _actors():
        if actor.get_actor_label() == label:
            return actor
    return None


def _ensure_level():
    _ensure_dir(ROOT)
    _ensure_dir(MATS)
    if unreal.EditorAssetLibrary.does_asset_exist(LEVEL):
        if _world().get_package().get_name() != MAP_NAME:
            if not _levels().load_level(LEVEL):
                raise RuntimeError("Could not load " + LEVEL)
            print("LEVEL loaded", LEVEL)
    else:
        raise RuntimeError("Level missing: " + LEVEL + ". Run viceversa_step1.py first.")


def _cycle_class():
    cls = getattr(unreal, "ViceVersaDayNightCycle", None)
    if cls is None:
        cls = unreal.load_class(None, CYCLE_CLASS_PATH)
    return cls


def _replace(class_name, label, fallback):
    """Destroy the placed C++ actor and place a new one, so constructor parts apply."""
    cls = getattr(unreal, class_name, None)
    if cls is None:
        print("CLASS NOT LOADED", class_name)
        return None

    editor_actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    old = _find(label)
    location = old.get_actor_location() if old is not None else unreal.Vector(*fallback)
    rotation = old.get_actor_rotation() if old is not None else unreal.Rotator(0.0, 0.0, 0.0)
    if old is not None:
        editor_actors.destroy_actor(old)
        print("REPLACED", label)

    actor = editor_actors.spawn_actor_from_class(cls, location, rotation)
    actor.set_actor_label(label)
    try:
        actor.set_editor_property("tags", [unreal.Name(TAG)])
    except Exception:
        pass
    return actor


def run(materials=True, scene=True, rebuild=False):
    data = _palette()
    palette = data["palette"]

    _ensure_dir(MATS)
    collection = _mpc(data, rebuild=rebuild) if materials else unreal.load_asset(MPC_PATH)

    if materials:
        _build("M_VV_PaperFibre", lambda m: _paper(m, collection), rebuild)
        _build("M_VV_SkyGradient", lambda m: _sky(m, collection), rebuild)
        _build("M_VV_SunDisc", lambda m: _body(m, collection, "SunColor", "the sun disc", True), rebuild)
        _build("M_VV_SunBand", lambda m: _body(m, collection, "SunBandColor", "the sun stripe"), rebuild)

        fibre = unreal.load_asset(FIBRE_PATH)
        for name, key in INSTANCES:
            instance = unreal.load_asset(MATS + "/" + name)
            if instance is None:
                print("MISSING INSTANCE", name)
                continue
            parent = instance.get_editor_property("parent")
            parent_name = parent.get_name() if parent else ""
            if parent_name in PAPER_PARENTS:
                instance.set_editor_property("parent", fibre)
            MEL.set_material_instance_vector_parameter_value(instance, "Color", _linear(palette[key]))
            MEL.update_material_instance(instance)
            unreal.EditorAssetLibrary.save_asset(MATS + "/" + name, only_if_is_dirty=False)
            print("INSTANCE", name, "<-", parent_name, "->", instance.get_editor_property("parent").get_name())

        shadow = unreal.load_asset(MATS + "/MI_VV_Shadow")
        if shadow is not None:
            shadow_parent = shadow.get_editor_property("parent")
            if shadow_parent and shadow_parent.get_name() in PAPER_PARENTS:
                shadow.set_editor_property("parent", fibre)
            MEL.set_material_instance_vector_parameter_value(shadow, "Color", _linear(data["style"]["shadow"]))
            MEL.update_material_instance(shadow)
            unreal.EditorAssetLibrary.save_asset(MATS + "/MI_VV_Shadow", only_if_is_dirty=False)

    report = {"materials": roles()}
    if scene:
        _ensure_level()

        gradient = unreal.load_asset(SKY_PATH)
        sky = _find("VV_Sky")
        if sky is not None and gradient is not None:
            sky.static_mesh_component.set_material(0, gradient)
            print("SKY", sky.get_actor_label(), "<-", SKY_PATH)

        # The house and the look test are C++ actors: re-place them so the new
        # parts list (no outline hulls) is the one in the level.
        house = _replace("ViceVersaBeachHouse", "VV_BeachHouse", (800.0, 600.0, 0.0))
        look = _replace("ViceVersaLookTest", "VV_LookTest", (-500.0, 50.0, 0.0))
        cycle = _replace("ViceVersaDayNightCycle", "VV_DayNightCycle", (0.0, 0.0, 0.0))

        if cycle is not None:
            try:
                cycle.set_editor_property("time_of_day", 18.6)
            except Exception as error:
                print("CYCLE PROPERTY:", error)

        def count(actor):
            if actor is None:
                return -1
            return len(actor.get_components_by_class(unreal.StaticMeshComponent))

        report["house_components"] = count(house)
        report["look_test_components"] = count(look)
        report["cycle"] = str(cycle.get_actor_location()) if cycle is not None else "missing"

        _levels().save_current_level()
        unreal.EditorAssetLibrary.save_directory(MATS, only_if_is_dirty=False, recursive=False)
        report["level"] = LEVEL
        report["current_map"] = _world().get_package().get_name()

    print("REPORT", json.dumps(report, indent=1))
    return report


def roles():
    return [str(asset) for asset in unreal.EditorAssetLibrary.list_assets(MATS, recursive=False)]

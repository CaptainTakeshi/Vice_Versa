"""Vice Versa, Step 1 look test. Safe to run more than once.

Builds, under /Game/ViceVersa:
  Materials/M_VV_Paper      unlit two-sided palette master with paper grain
  Materials/M_VV_Outline    unlit masked outline hull (back faces only)
  Materials/MI_VV_*         one instance per palette or style colour
  Maps/L_ViceVersa          look-test level with post-process, sky, sand,
                            one box and one palm from the C++ class
                            AViceVersaLookTest, plus a PlayerStart.

Colours are read from Content/ViceVersa/Data/palette.json.
"""

import json
import os

import unreal

ROOT = "/Game/ViceVersa"
MATS = ROOT + "/Materials"
MAPS = ROOT + "/Maps"
LEVEL = MAPS + "/L_ViceVersa"
MAP_NAME = "L_ViceVersa"
TAG = "ViceVersaStep1"

PAPER_PATH = MATS + "/M_VV_Paper"
OUTLINE_PATH = MATS + "/M_VV_Outline"

MEL = unreal.MaterialEditingLibrary


def _content_dir():
    return unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir())


def _palette():
    path = os.path.join(_content_dir(), "ViceVersa", "Data", "palette.json")
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def _linear(hex_text):
    # M_VV_NeutralTone replaces the tonemapper and writes the scene colour straight
    # to the back buffer, so the material colour must be display-referred: send the
    # sRGB value unchanged, otherwise the screen shows the darker linear value.
    text = hex_text.lstrip("#")
    raw = [int(text[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return unreal.LinearColor(raw[0], raw[1], raw[2], 1.0)


def _ensure_dir(path):
    if not unreal.EditorAssetLibrary.does_directory_exist(path):
        unreal.EditorAssetLibrary.make_directory(path)


def _asset(name, folder, cls, factory):
    full = folder + "/" + name
    if unreal.EditorAssetLibrary.does_asset_exist(full):
        return unreal.load_asset(full), False
    created = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, cls, factory)
    return created, True


def _clear(material):
    for expression in list(MEL.get_material_expressions(material)):
        MEL.delete_material_expression(material, expression)
    left = len(MEL.get_material_expressions(material))
    if left:
        print("WARNING: material still has", left, "node(s)")
    return left


def _node(material, cls, x, y):
    expression = MEL.create_material_expression(material, cls, x, y)
    if expression is None:
        raise RuntimeError("Could not create material node " + cls.__name__)
    return expression


def _const(material, value, x, y):
    node = _node(material, unreal.MaterialExpressionConstant, x, y)
    node.set_editor_property("r", float(value))
    return node


def _link(material, source, target, target_input):
    if not MEL.connect_material_expressions(source, "", target, target_input):
        print("LINK FAILED:", source.get_name(), "->", target.get_name(), target_input)


def _set_color(material, name, color):
    parameter = _node(material, unreal.MaterialExpressionVectorParameter, -1000, 0)
    parameter.set_editor_property("parameter_name", name)
    parameter.set_editor_property("default_value", color)
    return parameter


def _make_paper(strength, frequency, rebuild=False):
    material, created = _asset("M_VV_Paper", MATS, unreal.Material, unreal.MaterialFactoryNew())
    if not created and not rebuild:
        print("PAPER", PAPER_PATH, "kept")
        return material
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    material.set_editor_property("two_sided", True)
    try:
        material.set_editor_property("used_with_static_lighting", False)
    except Exception:
        pass

    _clear(material)

    color = _set_color(material, "Color", unreal.LinearColor(0.8, 0.8, 0.8, 1.0))
    world = _node(material, unreal.MaterialExpressionWorldPosition, -2200, 340)
    freq = _const(material, frequency, -2000, 440)
    scaled_position = _node(material, unreal.MaterialExpressionMultiply, -1800, 340)
    _link(material, world, scaled_position, "A")
    _link(material, freq, scaled_position, "B")

    noise = _node(material, unreal.MaterialExpressionNoise, -1600, 340)
    _link(material, scaled_position, noise, "World Position")

    half = _const(material, 0.5, -1600, 560)
    centered = _node(material, unreal.MaterialExpressionSubtract, -1400, 400)
    _link(material, noise, centered, "A")
    _link(material, half, centered, "B")

    amount = _const(material, strength, -1400, 520)
    modulated = _node(material, unreal.MaterialExpressionMultiply, -1200, 400)
    _link(material, centered, modulated, "A")
    _link(material, amount, modulated, "B")

    one = _const(material, 1.0, -1200, 520)
    grain = _node(material, unreal.MaterialExpressionAdd, -1000, 400)
    _link(material, modulated, grain, "A")
    _link(material, one, grain, "B")

    tinted = _node(material, unreal.MaterialExpressionMultiply, -800, 120)
    _link(material, color, tinted, "A")
    _link(material, grain, tinted, "B")

    if not MEL.connect_material_property(tinted, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Could not connect the paper colour to Emissive Color")

    MEL.layout_material_expressions(material)
    MEL.recompile_material(material)
    print("PAPER", PAPER_PATH, "created" if created else "updated")
    return material


def _make_outline(color, rebuild=False):
    material, created = _asset("M_VV_Outline", MATS, unreal.Material, unreal.MaterialFactoryNew())
    if not created and not rebuild:
        print("OUTLINE", OUTLINE_PATH, "kept")
        return material
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    material.set_editor_property("two_sided", True)
    try:
        material.set_editor_property("used_with_static_lighting", False)
    except Exception:
        pass

    _clear(material)

    tint = _set_color(material, "Color", color)
    sign = _node(material, unreal.MaterialExpressionTwoSidedSign, -1200, 300)
    minus_one = _const(material, -1.0, -1200, 460)
    flipped = _node(material, unreal.MaterialExpressionMultiply, -1000, 300)
    _link(material, sign, flipped, "A")
    _link(material, minus_one, flipped, "B")

    one = _const(material, 1.0, -1000, 460)
    back_only = _node(material, unreal.MaterialExpressionAdd, -800, 300)
    _link(material, flipped, back_only, "A")
    _link(material, one, back_only, "B")

    half = _const(material, 0.5, -800, 460)
    mask = _node(material, unreal.MaterialExpressionMultiply, -600, 300)
    _link(material, back_only, mask, "A")
    _link(material, half, mask, "B")

    if not MEL.connect_material_property(mask, "", unreal.MaterialProperty.MP_OPACITY_MASK):
        raise RuntimeError("Could not connect the outline mask")
    if not MEL.connect_material_property(tint, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Could not connect the outline colour")

    MEL.layout_material_expressions(material)
    MEL.recompile_material(material)
    print("OUTLINE", OUTLINE_PATH, "created" if created else "updated")
    return material


def _make_neutral(rebuild=False):
    material, created = _asset("M_VV_NeutralTone", MATS, unreal.Material, unreal.MaterialFactoryNew())
    if not created and not rebuild:
        print("NEUTRAL TONE", MATS + "/M_VV_NeutralTone", "kept")
        return material
    material.set_editor_property("material_domain", unreal.MaterialDomain.MD_POST_PROCESS)
    material.set_editor_property("blendable_location",
                                 unreal.BlendableLocation.BL_REPLACING_TONEMAPPER)
    _clear(material)

    scene = _node(material, unreal.MaterialExpressionSceneTexture, -400, 0)
    scene.set_editor_property("scene_texture_id", unreal.SceneTextureId.PPI_POST_PROCESS_INPUT0)
    if not MEL.connect_material_property(scene, "Color", unreal.MaterialProperty.MP_EMISSIVE_COLOR):
        if not MEL.connect_material_property(scene, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR):
            raise RuntimeError("Could not connect the neutral tonemapper")

    MEL.recompile_material(material)
    print("NEUTRAL TONE", MATS + "/M_VV_NeutralTone", "created" if created else "updated")
    return material


def _attach_tonemapper(volume, material):
    settings = volume.get_editor_property("settings")
    wrapper = settings.get_editor_property("weighted_blendables")
    kept = []
    for blendable in wrapper.get_editor_property("array"):
        target = blendable.get_editor_property("object")
        if target is not None and target.get_name() == "M_VV_NeutralTone":
            continue
        kept.append(blendable)
    kept.append(unreal.WeightedBlendable(weight=1.0, object=material))
    wrapper.set_editor_property("array", kept)
    settings.set_editor_property("weighted_blendables", wrapper)
    volume.set_editor_property("settings", settings)
    print("NEUTRAL TONE attached to VV_PostProcess")


def _instance(name, parent, color):
    instance, created = _asset(name, MATS, unreal.MaterialInstanceConstant,
                               unreal.MaterialInstanceConstantFactoryNew())
    instance.set_editor_property("parent", parent)
    MEL.set_material_instance_vector_parameter_value(instance, "Color", color)
    MEL.update_material_instance(instance)
    print("INSTANCE", MATS + "/" + name, "created" if created else "updated")
    return instance


def _world():
    return unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()


def _levels():
    return unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)


def _ensure_level():
    _ensure_dir(ROOT)
    _ensure_dir(MATS)
    _ensure_dir(MAPS)
    if unreal.EditorAssetLibrary.does_asset_exist(LEVEL):
        if _world().get_package().get_name() != MAP_NAME:
            if not _levels().load_level(LEVEL):
                raise RuntimeError("Could not load " + LEVEL)
            print("LEVEL loaded", LEVEL)
    else:
        if not _levels().new_level(LEVEL):
            raise RuntimeError("Could not create " + LEVEL)
        print("LEVEL created", LEVEL)


def _actors():
    return unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()


def _find(label):
    for actor in _actors():
        if actor.get_actor_label() == label:
            return actor
    return None


def _place(cls, label, location, rotation=None):
    actor = _find(label)
    if actor is None:
        actor = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).spawn_actor_from_class(
            cls, location, rotation if rotation is not None else unreal.Rotator(0.0, 0.0, 0.0))
        actor.set_actor_label(label)
        print("SPAWNED", label)
    else:
        actor.set_actor_location(location, False, False)
        if rotation is not None:
            actor.set_actor_rotation(rotation, False)
    try:
        actor.set_editor_property("tags", [unreal.Name(TAG)])
    except Exception:
        pass
    return actor


def _mesh_actor(label, mesh_path, material, location, scale, collision, rotation=None):
    actor = _place(unreal.StaticMeshActor, label, location, rotation)
    component = actor.static_mesh_component
    component.set_static_mesh(unreal.load_asset(mesh_path))
    component.set_material(0, material)
    component.set_collision_enabled(collision)
    if collision == unreal.CollisionEnabled.NO_COLLISION:
        # The enabled flag alone left the sky sphere on BlockAll, and its solid
        # interior ejected the player to the edge of the world. Clear the profile.
        component.set_collision_profile_name("NoCollision")
    component.set_cast_shadow(False)
    actor.set_actor_scale3d(scale)
    return actor


def _post_process():
    actor = _place(unreal.PostProcessVolume, "VV_PostProcess", unreal.Vector(0.0, 0.0, 0.0))
    actor.set_editor_property("unbound", True)
    actor.set_editor_property("priority", 1.0)
    settings = actor.get_editor_property("settings")
    missed = []

    def over(name, value):
        try:
            settings.set_editor_property("override_" + name, True)
            settings.set_editor_property(name, value)
        except Exception as error:
            missed.append(name + ": " + str(error))

    over("bloom_intensity", 0.0)
    over("motion_blur_amount", 0.0)
    over("ambient_occlusion_intensity", 0.0)
    over("lumen_ambient_occlusion_intensity", 0.0)
    over("auto_exposure_min_brightness", 1.0)
    over("auto_exposure_max_brightness", 1.0)
    over("auto_exposure_bias", 0.0)
    over("tone_curve_amount", 0.0)
    over("color_grading_intensity", 0.0)
    over("vignette_intensity", 0.0)
    over("film_grain_intensity", 0.0)
    over("scene_fringe_intensity", 0.0)
    over("dynamic_global_illumination_method", unreal.DynamicGlobalIlluminationMethod.NONE)
    over("reflection_method", unreal.ReflectionMethod.NONE)

    tonemap = getattr(unreal, "TonemappingMethod", None)
    if tonemap is not None:
        for name in ("NONE", "TM_NONE"):
            if hasattr(tonemap, name):
                over("tonemapping_method", getattr(tonemap, name))
                break

    actor.set_editor_property("settings", settings)
    if missed:
        print("PP SETTINGS MISSED:", missed)
    print("POST PROCESS set, missed", len(missed))
    return actor


def run(look_test_location=None, show_box=True, rebuild_materials=False):
    data = _palette()
    palette = data["palette"]
    style = data["style"]

    _ensure_level()

    # Rebuilding a material deletes its expressions; an editor-held node is rooted
    # and that delete asserts, so existing graphs are kept unless asked for.
    paper = _make_paper(float(style["grain_strength"]), float(style["grain_frequency"]),
                        rebuild=rebuild_materials)
    outline = _make_outline(_linear(style["outline"]), rebuild=rebuild_materials)
    neutral = _make_neutral(rebuild=rebuild_materials)

    sky = _instance("MI_VV_Sky", paper, _linear(palette["sky"]))
    sand = _instance("MI_VV_Sand", paper, _linear(palette["sand"]))
    _instance("MI_VV_House", paper, _linear(palette["house"]))
    _instance("MI_VV_Trim", paper, _linear(palette["trim"]))
    _instance("MI_VV_Roof", paper, _linear(palette["roof"]))
    _instance("MI_VV_Siding", paper, _linear(palette["siding"]))
    _instance("MI_VV_Sun", paper, _linear(palette["sun"]))
    _instance("MI_VV_Leaf", paper, _linear(palette["leaves"]))
    _instance("MI_VV_Wood", paper, _linear(palette["wood"]))
    _instance("MI_VV_Floor", paper, _linear(palette["floor"]))
    _instance("MI_VV_Metal", paper, _linear(palette["metal"]))
    _instance("MI_VV_Fabric", paper, _linear(palette["fabric"]))
    _instance("MI_VV_Couch", paper, _linear(palette["couch"]))
    _instance("MI_VV_Bamboo", paper, _linear(palette["bamboo"]))
    _instance("MI_VV_Line", paper, _linear(palette["line"]))
    _instance("MI_VV_Shadow", paper, _linear(style["shadow"]))
    _instance("MI_VV_Outline", outline, _linear(style["outline"]))

    _mesh_actor("VV_Sky", "/Engine/BasicShapes/Sphere.Sphere", sky,
                unreal.Vector(0.0, 0.0, 0.0), unreal.Vector(120.0, 120.0, 120.0),
                unreal.CollisionEnabled.NO_COLLISION)
    _mesh_actor("VV_Ground", "/Engine/BasicShapes/Cube.Cube", sand,
                unreal.Vector(0.0, 0.0, -100.0), unreal.Vector(40.0, 40.0, 2.0),
                unreal.CollisionEnabled.QUERY_AND_PHYSICS)
    ground = _find("VV_Ground").static_mesh_component
    ground.set_collision_profile_name("BlockAll")
    print("GROUND", ground.static_mesh.get_name(), ground.get_collision_profile_name())

    volume = _post_process()
    _attach_tonemapper(volume, neutral)
    # Only add the start when missing: step 2 owns its place in front of the porch.
    if _find("VV_PlayerStart") is None:
        _place(unreal.PlayerStart, "VV_PlayerStart",
               unreal.Vector(-950.0, -700.0, 120.0),
               unreal.Rotator(pitch=0.0, yaw=40.0, roll=0.0))

    cpp_class = getattr(unreal, "ViceVersaLookTest", None)
    if cpp_class is not None:
        existing = _find("VV_LookTest")
        if existing is not None:
            unreal.get_editor_subsystem(unreal.EditorActorSubsystem).destroy_actor(existing)
        spot = look_test_location or (0.0, 0.0)
        look_test = _place(cpp_class, "VV_LookTest",
                           unreal.Vector(float(spot[0]), float(spot[1]), 0.0))
        if not show_box:
            for component in look_test.get_components_by_class(unreal.StaticMeshComponent):
                if component.get_name().startswith("Box"):
                    component.set_visibility(False)
    else:
        print("C++ class ViceVersaLookTest is not loaded yet (build and relaunch)")

    # The look-test camera is retired: Play uses the player character. Disable its
    # auto-possess rather than destroy it; destroying actors here crashed the editor.
    stale_camera = _find("VV_LookCamera")
    if stale_camera is not None:
        try:
            stale_camera.set_editor_property("auto_possess_player", unreal.AutoReceiveInput.DISABLED)
            print("LOOK CAMERA disabled", stale_camera.get_actor_location())
        except Exception as error:
            print("LOOK CAMERA DISABLE FAILED:", error)

    # The GameMode override lives in viceversa_play_rig.py: assigning a class
    # property and then spawning actors in the same call crashes the editor.

    _levels().save_current_level()
    unreal.EditorAssetLibrary.save_directory(ROOT, only_if_is_dirty=False, recursive=True)

    tagged = [actor.get_actor_label() for actor in _actors()
              if TAG in [str(tag) for tag in actor.get_editor_property("tags")]]
    report = {
        "level": LEVEL,
        "current_map": _world().get_package().get_name(),
        "materials": [str(asset) for asset in
                      unreal.EditorAssetLibrary.list_assets(MATS, recursive=False)],
        "actors": tagged,
        "cpp_class": cpp_class is not None,
    }
    print("REPORT", json.dumps(report, indent=1))
    return report

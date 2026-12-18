"""Build M_VV_PauseBlur: a post-process material that softens the paused scene.

Run inside the editor:  import viceversa_blur; viceversa_blur.build()

The material is a 17 tap blur of the scene colour. It is added to the follow
camera as a post-process blendable while the pause menu is open and removed when
the menu closes, so the game keeps its sharp look at all other times.

The taps call SceneTextureLookup on the scene colour. A SceneTexture node cannot
feed a Custom node as a texture (its output is already a colour), so the helper is
the way in. Editor preview permutations still log "Internal Error" and the
"Default Material will be used in game" warning when the asset is saved; the
after-tonemapping permutation the camera uses compiles and blurs, which is what
PIE shows.
"""

import unreal

MATS = "/Game/ViceVersa/Materials"
NAME = "M_VV_PauseBlur"
PATH = MATS + "/" + NAME

MEL = unreal.MaterialEditingLibrary

CODE = """
float2 r = float2(0.012, 0.0213);
float3 sum = SceneTextureLookup(UV, 14, false).rgb * 0.20;
float2 o[8] = {
    float2(1, 0), float2(-1, 0), float2(0, 1), float2(0, -1),
    float2(0.7071, 0.7071), float2(-0.7071, 0.7071),
    float2(0.7071, -0.7071), float2(-0.7071, -0.7071)
};
[unroll]
for (int i = 0; i < 8; i++)
{
    sum += SceneTextureLookup(UV + o[i] * r, 14, false).rgb * 0.07;
    sum += SceneTextureLookup(UV + o[i] * r * 2.0, 14, false).rgb * 0.03;
}
return sum;
"""


def _clear(material):
    for expression in list(MEL.get_material_expressions(material)):
        MEL.delete_material_expression(material, expression)


def build():
    # load_asset first: EditorAssetLibrary.does_asset_exist answers false in this
    # editor session, and a blind create then fails on the duplicate name.
    material = unreal.load_asset(PATH)
    if material is None:
        material = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            NAME, MATS, unreal.Material, unreal.MaterialFactoryNew())
        print("BLUR created", PATH)
    else:
        print("BLUR kept", PATH)
    if material is None:
        print("BLUR FAIL create")
        return

    material.set_editor_property("material_domain", unreal.MaterialDomain.MD_POST_PROCESS)
    material.set_editor_property("blendable_location",
                                 unreal.BlendableLocation.BL_SCENE_COLOR_AFTER_TONEMAPPING)
    _clear(material)

    # In a post-process material TexCoord[0] is the viewport UV, 0..1 over the screen.
    uv = MEL.create_material_expression(material, unreal.MaterialExpressionTextureCoordinate,
                                        -700, 160)
    uv.set_editor_property("coordinate_index", 0)

    custom = MEL.create_material_expression(material, unreal.MaterialExpressionCustom, -400, 0)
    custom.set_editor_property("description", "PauseBlur")
    custom.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("code", CODE)
    entry = unreal.CustomInput()
    entry.set_editor_property("input_name", "UV")
    custom.set_editor_property("inputs", [entry])

    uv_link = MEL.connect_material_expressions(uv, "", custom, "UV")
    fed = MEL.connect_material_property(custom, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    print("BLUR links", uv_link, fed)

    MEL.layout_material_expressions(material)
    MEL.recompile_material(material)
    unreal.EditorAssetLibrary.save_loaded_asset(material, False)
    unreal.EditorLoadingAndSavingUtils.save_packages([material.get_package()], False)
    print("BLUR saved", PATH)


if __name__ == "__main__":
    build()

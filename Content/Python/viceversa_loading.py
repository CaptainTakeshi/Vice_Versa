"""Build WBP_LoadingScreen and import the four paper art plates.

Run inside the editor:  import viceversa_loading; viceversa_loading.build()

The screen is a hand-cut paper card: full-bleed collage art, a torn cream
footer, a coral progress strip and a paper hint card. The motion and timing
live in UViceVersaLoadingScreen (C++), so there is no animation asset to keep
in step with the layout.
"""

import json
import math
import os
import shutil
import struct
import zlib

import unreal

BP = "/Game/ViceVersa/UI/WBP_LoadingScreen"
FOLDER = "/Game/ViceVersa/UI"
TEX = "/Game/ViceVersa/UI/Textures/T_PaperGrain"
LOAD = "/Game/ViceVersa/UI/Textures/Load"
ART = os.path.join(unreal.Paths.project_saved_dir(), "ArtExport", "Load")

PLATES = [
    ("plate_1_town.png", "T_Load_Town"),
    ("plate_2_house.png", "T_Load_House"),
    ("plate_3_storm.png", "T_Load_Storm"),
    ("plate_4_night.png", "T_Load_Night"),
]

INK = "#2B2320"
CREAM = "#F7F2E4"
CORAL = "#FA3D26"
PLUM = "#262234"
TRACK = "#E4D9C3"

TEXTS = [
    ("HeaderText", 22, INK, 0, "Bold", 300),
    ("ChapterLabel", 18, CORAL, 0, "Bold", 240),
    ("TitleLabel", 58, INK, 0, "Bold", 10),
    ("PercentLabel", 38, INK, 0, "Bold", 0),
    ("HintTitle", 15, CORAL, 0, "Bold", 200),
    ("HintBody", 21, CREAM, 0, "Regular", 0),
]


# ---------------------------------------------------------------- layout slots
def canvas(x, y, w, h, z=0):
    return {
        "Anchor Min X": 0, "Anchor Min Y": 0,
        "Anchor Max X": 0, "Anchor Max Y": 0,
        "Position X": x, "Position Y": y,
        "Size X": w, "Size Y": h, "ZOrder": z,
    }


def full(z=0):
    return {
        "Anchor Min X": 0, "Anchor Min Y": 0,
        "Anchor Max X": 1, "Anchor Max Y": 1,
        "Position X": 0, "Position Y": 0,
        "Size X": 0, "Size Y": 0, "ZOrder": z,
    }


def bottom_span(h, z=0):
    """A strip from the left edge to the right edge, on the bottom edge."""
    return {
        "Anchor Min X": 0, "Anchor Min Y": 1,
        "Anchor Max X": 1, "Anchor Max Y": 1,
        "Position X": 0, "Position Y": -h,
        "Size X": 0, "Size Y": h, "ZOrder": z,
    }


def bar_slot(top, inset, h, z):
    """A strip across the width with the same inset on both sides."""
    return {
        "Anchor Min X": 0, "Anchor Min Y": 1,
        "Anchor Max X": 1, "Anchor Max Y": 1,
        "Position X": inset, "Position Y": top,
        "Size X": -inset, "Size Y": h, "ZOrder": z,
    }


def torn_top_slot(h, z):
    return {
        "Anchor Min X": 0, "Anchor Min Y": 1,
        "Anchor Max X": 1, "Anchor Max Y": 1,
        "Position X": 0, "Position Y": -(180 + h),
        "Size X": 0, "Size Y": h, "ZOrder": z,
    }


def corner(w, h, right, bottom, z):
    return {
        "Anchor Min X": 1, "Anchor Min Y": 1,
        "Anchor Max X": 1, "Anchor Max Y": 1,
        "Position X": -(w + right), "Position Y": -(h + bottom),
        "Size X": w, "Size Y": h, "ZOrder": z,
    }


def text(name, value, size=24):
    return {"type": "TextBlock", "name": name,
            "properties": {"Text": value, "Font.Size": size}}


# ------------------------------------------------------------------ the layout
def layout_json():
    footer_children = [
        {"type": "TextBlock", "name": "ChapterLabel", "slot": canvas(60, 18, 700, 26),
         "properties": {"Text": "EPISODE 1"}},
        {"type": "TextBlock", "name": "TitleLabel", "slot": canvas(60, 40, 1200, 82),
         "properties": {"Text": "GONE FISHING"}},
        {"type": "TextBlock", "name": "PercentLabel",
         "slot": {"Anchor Min X": 1, "Anchor Min Y": 0, "Anchor Max X": 1, "Anchor Max Y": 0,
                  "Position X": -300, "Position Y": 40, "Size X": 240, "Size Y": 60, "ZOrder": 3},
         "properties": {"Text": "0%"}},
        {"type": "Border", "name": "BarTrack", "slot": bar_slot(-46, 60, 16, 1)},
        {"type": "ProgressBar", "name": "LoadBar", "slot": bar_slot(-46, 60, 16, 2),
         "properties": {"Percent": 0.0}},
    ]

    hint_children = [
        {"type": "TextBlock", "name": "HintTitle", "slot": canvas(26, 20, 300, 24),
         "properties": {"Text": "TRAFFIC"}},
        {"type": "TextBlock", "name": "HintBody", "slot": canvas(26, 48, 468, 84),
         "properties": {"Text": "Traffic does not brake. Stay off the north lane."}},
    ]

    plates = []
    for index, (_, name) in enumerate(PLATES, start=1):
        plates.append({
            "type": "Image", "name": "Plate%d" % index,
            "slot": canvas(-4000, -4000, 8, 8),
            "properties": {"Visibility": "Collapsed"},
        })

    return {"root": {
        "type": "CanvasPanel", "name": "Screen", "is_variable": False,
        "children": [
            {"type": "CanvasPanel", "name": "ArtLayer", "slot": full(0), "children": [
                {"type": "Image", "name": "SlideA", "slot": full(0)},
                {"type": "Image", "name": "SlideB", "slot": full(1)},
                {"type": "Image", "name": "Wipe",
                 "slot": {"Anchor Min X": 0, "Anchor Min Y": 0, "Anchor Max X": 0, "Anchor Max Y": 1,
                          "Position X": -420, "Position Y": 0, "Size X": 220, "Size Y": 0, "ZOrder": 2}},
                {"type": "Image", "name": "Grain", "slot": full(3)},
            ]},
            {"type": "Border", "name": "HeaderCard", "slot": canvas(54, 46, 360, 92, 5),
             "children": [{"type": "Overlay", "name": "HeaderOverlay", "children": [
                 {"type": "TextBlock", "name": "HeaderText",
                  "slot": {"Horizontal Alignment": "Center", "Vertical Alignment": "Center"},
                  "properties": {"Text": "VICE VERSA"}},
                 {"type": "Image", "name": "HeaderTack",
                  "slot": {"Horizontal Alignment": "Left", "Vertical Alignment": "Top",
                           "Padding": "(Left=12,Top=8)"}},
             ]}]},
            {"type": "Image", "name": "TornTop", "slot": torn_top_slot(44, 7)},
            {"type": "Border", "name": "Footer", "slot": bottom_span(180, 6),
             "children": [{"type": "CanvasPanel", "name": "FooterCanvas",
                           "children": footer_children}]},
            {"type": "Border", "name": "HintCard", "slot": corner(520, 150, 56, 208, 8),
             "children": [{"type": "CanvasPanel", "name": "HintCanvas",
                           "children": hint_children}]},
            {"type": "Image", "name": "GrainAll", "slot": full(10)},
        ] + plates,
    }}


# ------------------------------------------------------------------ small pngs
def write_png(path, w, h, rows):
    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    raw = b"".join(b"\x00" + r for r in rows)
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw, 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as handle:
        handle.write(png)


def edge_height(t, h):
    value = (0.50
             + 0.24 * math.sin(t * 38.0)
             + 0.14 * math.sin(t * 93.0 + 1.3)
             + 0.09 * math.sin(t * 211.0 + 3.7))
    return int(max(0.12, min(0.88, value)) * h)


def torn_top(w=1024, h=96):
    rows = []
    for y in range(h):
        row = bytearray()
        for x in range(w):
            top = edge_height(x / (w - 1), h)
            row.extend((255, 255, 255, 255) if y >= top else (255, 255, 255, 0))
        rows.append(bytes(row))
    return rows


def torn_side(w=96, h=1024):
    rows = []
    for y in range(h):
        left = edge_height(y / (h - 1), w)
        row = bytearray()
        for x in range(w):
            row.extend((255, 255, 255, 255) if x >= left else (255, 255, 255, 0))
        rows.append(bytes(row))
    return rows


def tack(w=32, h=32):
    rows = []
    for y in range(h):
        row = bytearray()
        for x in range(w):
            color = (0, 0, 0, 0)
            if (x - 18) ** 2 + (y - 18) ** 2 <= 49:
                color = (20, 15, 20, 110)
            if (x - 15) ** 2 + (y - 15) ** 2 <= 49:
                shade = 236 - int((x - 15 + y - 15) * 2.2)
                color = (max(150, shade), max(148, shade - 8), max(150, shade - 22), 255)
            if (x - 12) ** 2 + (y - 12) ** 2 <= 5:
                color = (255, 255, 255, 255)
            row.extend(color)
        rows.append(bytes(row))
    return rows


# --------------------------------------------------------------------- assets
def import_texture(filename, folder, name, icon=False):
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", filename)
    task.set_editor_property("destination_path", folder)
    task.set_editor_property("destination_name", name)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", True)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    tex = unreal.load_object(None, "%s/%s.%s" % (folder, name, name))
    if tex is None:
        print("IMPORT FAIL", name)
        return None
    tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
    tex.set_editor_property("filter", unreal.TextureFilter.TF_BILINEAR)
    if icon:
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)
    else:
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT)
    unreal.EditorAssetLibrary.save_loaded_asset(tex, False)
    print("IMPORTED", name)
    return tex


def widget_factory():
    try:
        return unreal.WidgetBlueprintFactory()
    except Exception as exc:
        print("TYPED FACTORY FAILED:", exc)
    cls = unreal.load_class(None, "/Script/UMGEditor.WidgetBlueprintFactory")
    return unreal.new_object(cls)


def load_or_create_wbp():
    bp = unreal.load_object(None, BP + ".WBP_LoadingScreen")
    if bp is not None:
        print("WBP EXISTS")
        return bp
    factory = widget_factory()
    factory.set_editor_property("parent_class", unreal.ViceVersaLoadingScreen)
    bp = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        "WBP_LoadingScreen", FOLDER, unreal.WidgetBlueprint, factory)
    print("WBP CREATED", bp)
    return bp


# ----------------------------------------------------------------------- build
def build():
    unreal.EditorAssetLibrary.make_directory(LOAD)
    os.makedirs(ART, exist_ok=True)

    write_png(os.path.join(ART, "T_Load_TornTop.png"), 1024, 96, torn_top())
    write_png(os.path.join(ART, "T_Load_TornSide.png"), 96, 1024, torn_side())
    write_png(os.path.join(ART, "T_Load_Tack.png"), 32, 32, tack())
    import_texture(os.path.join(ART, "T_Load_TornTop.png"), LOAD, "T_Load_TornTop", icon=True)
    import_texture(os.path.join(ART, "T_Load_TornSide.png"), LOAD, "T_Load_TornSide", icon=True)
    import_texture(os.path.join(ART, "T_Load_Tack.png"), LOAD, "T_Load_Tack", icon=True)

    for filename, name in PLATES:
        path = os.path.join(ART, filename)
        if not os.path.exists(path):
            print("MISSING ART", path)
            continue
        import_texture(path, LOAD, name)

    bp = load_or_create_wbp()
    if bp is None:
        print("NO WBP")
        return

    result = unreal.WidgetService.build_layout(BP, json.dumps(layout_json()), "replace")
    print("BUILD", result.success, "created", len(result.created_widgets),
          "failed", result.properties_failed, list(result.errors))
    if not result.success:
        return

    service = unreal.WidgetService

    def widget(name):
        return unreal.load_object(None, BP + ".WBP_LoadingScreen:WidgetTree." + name)

    def load_texture(path):
        return unreal.load_object(None, path + "." + path.rsplit("/", 1)[-1])

    def slate_brush(tex=None, tint=(1.0, 1.0, 1.0, 1.0), size=None):
        brush = unreal.SlateBrush()
        if tex is not None:
            brush.set_editor_property("resource_object", tex)
            brush.set_editor_property("draw_as", unreal.SlateBrushDrawType.IMAGE)
        else:
            brush.set_editor_property("draw_as", unreal.SlateBrushDrawType.NO_DRAW_TYPE)
        if size:
            brush.import_text("(ImageSize=(X=%d,Y=%d))" % (size[0], size[1]))
        brush.set_editor_property("tint_color",
                                  unreal.SlateColor(specified_color=unreal.LinearColor(*tint)))
        return brush

    def set_image(name, tex=None, tint=(1.0, 1.0, 1.0, 1.0), size=None):
        w = widget(name)
        if w is None:
            print("WIDGET MISSING", name)
            return
        w.set_editor_property("brush", slate_brush(tex, tint, size))

    def colour(name, prop, value):
        r = service.set_color(BP, name, prop, value)
        if not r.success:
            print("COLOUR FAIL", name, prop, r.message)

    def font(name, size, hexc, outline, typeface, spacing):
        info = unreal.WidgetFontInfo()
        info.set_editor_property("size", size)
        info.set_editor_property("typeface", typeface)
        info.set_editor_property("outline_size", outline)
        info.set_editor_property("color", "(R=1,G=1,B=1,A=1)")
        if not service.set_font(BP, name, info):
            print("FONT FAIL", name)
        colour(name, "ColorAndOpacity", hexc)
        w = widget(name)
        if w is not None and spacing:
            f = w.get_editor_property("font")
            f.set_editor_property("letter_spacing", spacing)
            w.set_editor_property("font", f)

    town = load_texture(LOAD + "/T_Load_Town")
    house = load_texture(LOAD + "/T_Load_House")
    storm = load_texture(LOAD + "/T_Load_Storm")
    night = load_texture(LOAD + "/T_Load_Night")
    torn_top_tex = load_texture(LOAD + "/T_Load_TornTop")
    torn_side_tex = load_texture(LOAD + "/T_Load_TornSide")
    tack_tex = load_texture(LOAD + "/T_Load_Tack")
    grain = load_texture(TEX)

    set_image("SlideA", town)
    set_image("SlideB", town)
    set_image("Wipe", torn_side_tex)
    set_image("TornTop", torn_top_tex)
    set_image("Grain", grain)
    set_image("GrainAll", grain)
    set_image("Plate1", town)
    set_image("Plate2", house)
    set_image("Plate3", storm)
    set_image("Plate4", night)
    set_image("HeaderTack", tack_tex, size=(26, 26))

    colour("Grain", "ColorAndOpacity", "rgba(255,255,255,0.06)")
    colour("GrainAll", "ColorAndOpacity", "rgba(255,255,255,0.05)")
    colour("Wipe", "ColorAndOpacity", "rgba(247,242,228,0.92)")
    colour("TornTop", "ColorAndOpacity", CREAM)
    colour("HeaderCard", "BrushColor", CREAM)
    colour("Footer", "BrushColor", CREAM)
    colour("HintCard", "BrushColor", PLUM)
    colour("BarTrack", "BrushColor", TRACK)

    for name, size, hexc, outline, typeface, spacing in TEXTS:
        font(name, size, hexc, outline, typeface, spacing)
    service.set_property(BP, "PercentLabel", "Justification", "Right")
    service.set_property(BP, "HeaderText", "Justification", "Center")
    service.set_property(BP, "HintBody", "AutoWrapText", "True")

    bar = widget("LoadBar")
    if bar is not None:
        style = bar.get_editor_property("widget_style")
        style.set_editor_property("background_image", slate_brush(None))
        style.set_editor_property("fill_image", slate_brush(grain))
        bar.set_editor_property("widget_style", style)
        bar.set_editor_property("fill_color_and_opacity", unreal.LinearColor(0.956, 0.047, 0.019, 1.0))

    # A slight turn on the two paper cards, to match the runtime jitter.
    for name, angle in (("HeaderCard", -1.0), ("HintCard", 1.1)):
        w = widget(name)
        if w is not None:
            transform = unreal.WidgetTransform()
            transform.set_editor_property("angle", angle)
            w.set_editor_property("render_transform", transform)
            try:
                w.set_editor_property("render_transform_pivot", unreal.Vector2D(0.5, 0.5))
            except Exception as exc:
                print("PIVOT SKIPPED", name, exc)

    compiled = unreal.BlueprintService.compile_blueprint(BP)
    print("COMPILE", compiled.success, compiled.num_errors, list(compiled.errors))
    unreal.EditorLoadingAndSavingUtils.save_packages([bp.get_package()], False)

    previews = os.path.join(unreal.Paths.project_saved_dir(), "WidgetPreviews")
    for width, height in ((1920, 1080), (2560, 1080)):
        preview = service.capture_preview(BP, width, height)
        if preview.success:
            copy = os.path.join(previews, "WBP_LoadingScreen_%d.png" % width)
            shutil.copyfile(preview.output_path, copy)
            print("PREVIEW", width, preview.success, copy)
        else:
            print("PREVIEW FAIL", width, preview.error_message)


if __name__ == "__main__":
    build()

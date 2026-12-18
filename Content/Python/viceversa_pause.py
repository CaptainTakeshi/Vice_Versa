"""Build WBP_PauseMenu: the flat side menu from the reference, over the game.

Run inside the editor:  import viceversa_pause; viceversa_pause.build()

The left panel is one flat plum sheet with the outlined VV mark, six rows of a
small line icon and a label, and a light silver bar behind the selected row. The
bottom hint bar starts at the panel's right edge, so it never covers the menu.
The chapter block and the two mission lines sit on the right, tied to the right
edge. A faint paper grain keeps the cut-paper feel of the rest of the game.
"""

import json
import unreal

BP = "/Game/ViceVersa/UI/WBP_PauseMenu"
TEX = "/Game/ViceVersa/UI/Textures/T_PaperGrain"
ICONS = "/Game/ViceVersa/UI/Textures/Icons"
GRADIENT = "/Game/ViceVersa/UI/Textures/T_RowGradient"
WASH = "/Game/ViceVersa/UI/Textures/T_PauseWash"

# sRGB colours, converted for us by WidgetService.set_color.
BLACK = "#0B0810"
PANEL = "#262234"
LABEL = "#C9C6D2"
LABEL_DARK = "#2A2433"
PINK = "#D98BA8"
WHITE = "#EDEBF2"

PANEL_W = 540
# The chapter and mission block: 420 wide, 60 in from the right edge. 420, not 560,
# because a wider block reached into the side panel at a narrow 4:3 size.
BLOCK_W = 420
BLOCK_MARGIN = 60

# key, label, icon texture name
ROWS = [
    ("RowMap", "Map", "T_Icon_Map"),
    ("RowGame", "Game", "T_Icon_Game"),
    ("RowStore", "Store", "T_Icon_Store"),
    ("RowHelp", "Help", "T_Icon_Help"),
    ("RowPhoto", "Photo Studio", "T_Icon_Camera"),
    ("RowSettings", "Settings", "T_Icon_Settings"),
]

# name -> (size, colour, outline, typeface) for every text in the menu.
TEXTS = [
    ("Logo", 80, PINK, 3, "Bold"),
    ("RowMapLabel", 26, LABEL, 0, "Regular"),
    ("RowGameLabel", 26, LABEL, 0, "Regular"),
    ("RowStoreLabel", 26, LABEL, 0, "Regular"),
    ("RowHelpLabel", 26, LABEL, 0, "Regular"),
    ("RowPhotoLabel", 26, LABEL_DARK, 0, "Regular"),
    ("RowSettingsLabel", 26, LABEL, 0, "Regular"),
    ("ChapterLabel", 20, WHITE, 0, "Regular"),
    ("ChapterName", 36, PINK, 0, "Bold"),
    ("RetryText", 30, WHITE, 0, "Regular"),
    ("RestartText", 30, WHITE, 0, "Regular"),
    ("Hint", 14, WHITE, 0, "Bold"),
]


def canvas(x, y, w, h, z=0):
    return {
        "Anchor Min X": 0, "Anchor Min Y": 0,
        "Anchor Max X": 0, "Anchor Max Y": 0,
        "Position X": x, "Position Y": y,
        "Size X": w, "Size Y": h, "ZOrder": z,
    }


def left_column(w, z=0):
    """A panel that starts at the left edge and runs the full height."""
    return {
        "Anchor Min X": 0, "Anchor Min Y": 0,
        "Anchor Max X": 0, "Anchor Max Y": 1,
        "Position X": 0, "Position Y": 0,
        "Size X": w, "Size Y": 0, "ZOrder": z,
    }


def bottom_span(x=0, h=80, z=0):
    """A strip from x to the right edge, keeping its height on the bottom edge."""
    return {
        "Anchor Min X": 0, "Anchor Min Y": 1,
        "Anchor Max X": 1, "Anchor Max Y": 1,
        "Position X": x, "Position Y": -h,
        "Size X": 0, "Size Y": h, "ZOrder": z,
    }


def right_edge(w, y, h, z=0, margin=60):
    """A box that keeps its distance to the right edge, like the mission block."""
    return {
        "Anchor Min X": 1, "Anchor Min Y": 0,
        "Anchor Max X": 1, "Anchor Max Y": 0,
        "Position X": -(w + margin), "Position Y": y,
        "Size X": w, "Size Y": h, "ZOrder": z,
    }


def full(z=0):
    return {
        "Anchor Min X": 0, "Anchor Min Y": 0,
        "Anchor Max X": 1, "Anchor Max Y": 1,
        "Position X": 0, "Position Y": 0,
        "Size X": 0, "Size Y": 0, "ZOrder": z,
    }


def text(name, value, size=26):
    return {"type": "TextBlock", "name": name,
            "properties": {"Text": value, "Font.Size": size}}


def mission_label(name, value, size=30):
    """A mission label that starts at its button's left edge, over the rule."""
    node = text(name, value, size)
    node["slot"] = {"Horizontal Alignment": "Left", "Vertical Alignment": "Center"}
    return node


def row(key, label, icon):
    # No card and no chip: a small line icon, then the label, on the flat panel.
    return {
        "type": "Button", "name": key,
        "children": [{
            "type": "HorizontalBox", "name": key + "Box",
            "slot": {"Padding": "(Left=24,Top=8,Right=18,Bottom=8)",
                     "Horizontal Alignment": "Fill",
                     "Vertical Alignment": "Center"},
            "children": [
                {"type": "Image", "name": key + "Icon",
                 "slot": {"Vertical Alignment": "Center", "Padding": "(Right=18)"}},
                text(key + "Label", label),
            ],
        }],
    }


def build():
    menu_children = []
    for key, label, icon in ROWS:
        node = row(key, label, icon)
        # The selected bar is inset from the left, like the reference.
        node["slot"] = {"Padding": "(Left=20,Bottom=6)" if key == "RowPhoto" else "(Bottom=6)"}
        menu_children.append(node)

    layout = {"root": {
        "type": "CanvasPanel", "name": "Screen", "is_variable": False,
        "children": [
            # Soft gradient wash over the game, then the flat panel to the bottom.
            {"type": "Image", "name": "Dim", "slot": full(0)},
            {"type": "Border", "name": "LeftCard", "slot": left_column(PANEL_W, 2),
             "children": [{"type": "Overlay", "name": "LeftOverlay",
                           "children": [{"type": "Image", "name": "LeftGrain",
                                         "slot": {"Horizontal Alignment": "Fill",
                                                  "Vertical Alignment": "Fill"}}]}]},
            text("Logo", "VV", 96),
            {"type": "VerticalBox", "name": "Menu",
             "slot": canvas(0, 250, PANEL_W, 700, 4),
             "children": menu_children},
            # Chapter and mission actions sit on the right, over the game.
            text("ChapterLabel", "CHAPTER 1", 22),
            text("ChapterName", "GONE FISHING", 40),
            {"type": "Border", "name": "RetryLine",
             "slot": right_edge(BLOCK_W, 316, 1, 4, BLOCK_MARGIN)},
            {"type": "Button", "name": "RetryButton",
             "slot": right_edge(BLOCK_W, 268, 46, 4, BLOCK_MARGIN),
             "children": [mission_label("RetryText", "Retry Checkpoint")]},
            {"type": "Border", "name": "RestartLine",
             "slot": right_edge(BLOCK_W, 394, 1, 4, BLOCK_MARGIN)},
            {"type": "Button", "name": "RestartButton",
             "slot": right_edge(BLOCK_W, 346, 46, 4, BLOCK_MARGIN),
             "children": [mission_label("RestartText", "Restart Mission")]},
            # The hint bar starts where the panel ends and keeps a 60 px right
            # margin. Only the keys that really work: Escape and P both toggle the
            # menu, and every row or mission line closes it on a click. Two short
            # lines keep the hint readable beside the panel instead of shrinking it.
            {"type": "Border", "name": "BottomBar", "slot": bottom_span(PANEL_W, 80, 6),
             "children": [dict(
                 text("Hint", "ESC / P  RESUME\nCLICK A ROW  CLOSE", 14),
                 slot={"Padding": "(Left=0,Top=6,Right=60,Bottom=10)",
                       "Horizontal Alignment": "Fill",
                       "Vertical Alignment": "Bottom"})]},
        ]}}

    # Position the loose text blocks on the canvas.
    by_name = {c["name"]: c for c in layout["root"]["children"]}
    by_name["Logo"]["slot"] = canvas(36, 36, 300, 110, 4)
    # The chapter title keeps the same 60 px gap from the right edge as the lines below it.
    by_name["ChapterLabel"]["slot"] = right_edge(BLOCK_W, 150, 28, 4, BLOCK_MARGIN)
    by_name["ChapterName"]["slot"] = right_edge(BLOCK_W, 178, 46, 4, BLOCK_MARGIN)

    result = unreal.WidgetService.build_layout(BP, json.dumps(layout), "replace")
    print("BUILD", result.success, "created", len(result.created_widgets),
          "failed", result.properties_failed, list(result.errors))
    if not result.success:
        return

    service = unreal.WidgetService

    def colour(name, prop, value):
        r = service.set_color(BP, name, prop, value)
        if not r.success:
            print("COLOUR FAIL", name, prop, r.message)

    def font(name, size, colour_hex, outline, typeface):
        info = unreal.WidgetFontInfo()
        info.set_editor_property("size", size)
        info.set_editor_property("typeface", typeface)
        info.set_editor_property("outline_size", outline)
        # set_font wants a linear colour; give it white and set the tint with
        # set_color below.
        info.set_editor_property("color", "(R=1,G=1,B=1,A=1)")
        if not service.set_font(BP, name, info):
            print("FONT FAIL", name)
        colour(name, "ColorAndOpacity", colour_hex)

    # Textures are set straight on the widgets: EditorAssetLibrary.load_asset is
    # unreliable in this editor session, and set_brush goes through it.
    def widget(name):
        return unreal.load_object(None, BP + ".WBP_PauseMenu:WidgetTree." + name)

    def load_texture(path):
        return unreal.load_object(None, path + "." + path.rsplit("/", 1)[-1])

    def slate_brush(tex=None, tint=(1.0, 1.0, 1.0, 1.0), size=None):
        b = unreal.SlateBrush()
        if tex is not None:
            b.set_editor_property("resource_object", tex)
            b.set_editor_property("draw_as", unreal.SlateBrushDrawType.IMAGE)
        else:
            b.set_editor_property("draw_as", unreal.SlateBrushDrawType.NO_DRAW_TYPE)
        if size:
            # ImageSize is the deprecated Slate vector, which Python cannot build;
            # import_text is the one route that sets it.
            b.import_text("(ImageSize=(X=%d,Y=%d))" % (size[0], size[1]))
        b.set_editor_property("tint_color",
                              unreal.SlateColor(specified_color=unreal.LinearColor(*tint)))
        return b

    def set_image(name, tex=None, tint=(1.0, 1.0, 1.0, 1.0), size=None):
        w = widget(name)
        if w is None:
            print("WIDGET MISSING", name)
            return
        w.set_editor_property("brush", slate_brush(tex, tint, size))

    def set_button(name, normal, hovered, pressed):
        w = widget(name)
        if w is None:
            print("WIDGET MISSING", name)
            return
        style = unreal.ButtonStyle()
        style.set_editor_property("normal", normal)
        style.set_editor_property("hovered", hovered)
        style.set_editor_property("pressed", pressed)
        w.set_editor_property("widget_style", style)

    def icon(name, tex_name, tint):
        set_image(name, load_texture(ICONS + "/" + tex_name), tint, (24, 24))

    # The paused game shows through a soft gradient, not a flat dim.
    set_image("Dim", load_texture(WASH))
    colour("LeftCard", "BrushColor", PANEL)
    colour("BottomBar", "BrushColor", BLACK)
    colour("RetryLine", "BrushColor", "rgba(230,228,240,0.55)")
    colour("RestartLine", "BrushColor", "rgba(230,228,240,0.55)")
    set_image("LeftGrain", load_texture(TEX), (1.0, 1.0, 1.0, 0.01))

    # Rows: plain until hovered, and the selected one gets the silver bar.
    for key, label, texture in ROWS:
        selected = key == "RowPhoto"
        bar = load_texture(GRADIENT)
        if selected:
            set_button(key,
                       slate_brush(bar),
                       slate_brush(bar, (1.0, 1.0, 1.0, 1.0)),
                       slate_brush(bar, (0.86, 0.86, 0.90, 1.0)))
            icon(key + "Icon", texture, (0.16, 0.14, 0.20, 1.0))
        else:
            # Hover and press reuse the silver bar, tinted dark, so the row answers
            # the mouse without leaving the flat look.
            set_button(key,
                       slate_brush(None, (0.0, 0.0, 0.0, 0.0)),
                       slate_brush(bar, (0.24, 0.21, 0.30, 0.55)),
                       slate_brush(bar, (0.30, 0.26, 0.37, 0.85)))
            icon(key + "Icon", texture, (0.79, 0.78, 0.82, 1.0))

    # Mission buttons sit on the dark wash: white text, paper hover only.
    paper = load_texture(TEX)
    for key in ("RetryButton", "RestartButton"):
        set_button(key,
                   slate_brush(None, (0.0, 0.0, 0.0, 0.0)),
                   slate_brush(paper, (0.20, 0.15, 0.25, 0.9)),
                   slate_brush(paper, (0.60, 0.20, 0.30, 1.0)))

    for name, size, hexc, outline, typeface in TEXTS:
        if name == "Logo":
            continue  # the outline mark is styled below, in one place
        font(name, size, hexc, outline, typeface)

    # The mark is an outline only, like the reference: no fill, pink edge. The font
    # struct is set straight on the widget, because set_font drops the colour.
    logo = widget("Logo")
    if logo:
        f = logo.get_editor_property("font")
        outline = f.get_editor_property("outline_settings")
        outline.set_editor_property("outline_size", 3)
        # Pink edge, and the outline keeps its own alpha while the fill goes clear.
        outline.set_editor_property("outline_color", unreal.LinearColor(0.70, 0.26, 0.40, 1.0))
        outline.set_editor_property("separate_fill_alpha", True)
        f.set_editor_property("outline_settings", outline)
        f.set_editor_property("size", 80.0)
        f.set_editor_property("typeface_font_name", "Bold")
        logo.set_editor_property("font", f)
        logo.set_editor_property("color_and_opacity",
                                 unreal.SlateColor(specified_color=unreal.LinearColor(1.0, 1.0, 1.0, 0.0)))

    # Tracked caps on the chapter block, like the reference.
    for name, spacing in (("ChapterLabel", 120), ("ChapterName", 40)):
        w = widget(name)
        if w:
            f = w.get_editor_property("font")
            f.set_editor_property("letter_spacing", spacing)
            w.set_editor_property("font", f)

    # Right aligned labels over the game.
    for name in ("ChapterLabel", "ChapterName"):
        service.set_property(BP, name, "Justification", "Right")
    service.set_property(BP, "Hint", "Justification", "Left")
    # The bar's right padding is the room the hint gets. Set it on the slot as
    # well, because the layout padding string does not apply the bottom value.
    service.set_property(BP, "Hint", "AutoWrapText", "True")
    hint = widget("Hint")
    if hint and hint.slot:
        try:
            hint.slot.set_padding(unreal.Margin(left=0.0, top=6.0, right=60.0, bottom=10.0))
        except Exception:
            hint.slot.set_editor_property("padding", unreal.Margin(0.0, 6.0, 60.0, 10.0))
        print("HINT PAD", hint.slot.get_editor_property("padding"))
    service.set_property(BP, "RetryText", "Justification", "Left")
    service.set_property(BP, "RestartText", "Justification", "Left")

    bp = unreal.load_asset(BP)
    print("SAVED", unreal.EditorLoadingAndSavingUtils.save_packages([bp.get_package()], False))

    preview = service.capture_preview(BP, 1920, 1080)
    print("PREVIEW", preview.success, preview.output_path, preview.error_message)


if __name__ == "__main__":
    build()

"""Draw the pause menu icons and the selected row gradient, then import them.

Run inside the editor:  import viceversa_icons; viceversa_icons.build()

The icons are simple white line drawings on a transparent background, 64 px
square, so they stay crisp at the 24 px the menu shows them. The gradient is the
light silver bar behind the selected row. Everything is drawn here with plain
Python and written as PNG, so the project needs no outside image files.
"""

import math
import os
import struct
import zlib

import unreal

ICON_DIR = "/Game/ViceVersa/UI/Textures/Icons"
GRADIENT_DIR = "/Game/ViceVersa/UI/Textures"
OUT_DIR = os.path.join(unreal.Paths.project_saved_dir(), "IconExport")

SIZE = 64
STROKE = 4.5


class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = [[(0, 0, 0, 0)] * w for _ in range(h)]

    def set(self, x, y, a=255):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.px[int(y)][int(x)] = (255, 255, 255, a)

    def dot(self, cx, cy, r):
        for y in range(int(cy - r - 1), int(cy + r + 2)):
            for x in range(int(cx - r - 1), int(cx + r + 2)):
                if (x - cx) ** 2 + (y - cy) ** 2 <= r * r:
                    self.set(x, y)

    def line(self, x0, y0, x1, y1, t=STROKE):
        steps = int(max(abs(x1 - x0), abs(y1 - y0)) * 2) + 1
        for i in range(steps + 1):
            f = i / steps
            self.dot(x0 + (x1 - x0) * f, y0 + (y1 - y0) * f, t / 2.0)

    def rect(self, x, y, w, h, t=STROKE):
        self.line(x, y, x + w, y, t)
        self.line(x + w, y, x + w, y + h, t)
        self.line(x + w, y + h, x, y + h, t)
        self.line(x, y + h, x, y, t)

    def arc(self, cx, cy, r, a0, a1, t=STROKE):
        steps = max(8, int(abs(a1 - a0) * r / 2))
        prev = None
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            p = (cx + r * math.cos(a), cy + r * math.sin(a))
            if prev:
                self.line(prev[0], prev[1], p[0], p[1], t)
            prev = p

    def rows(self):
        out = []
        for y in range(self.h):
            row = bytearray()
            for x in range(self.w):
                row.extend(self.px[y][x])
            out.append(bytes(row))
        return out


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


def icon_map():
    c = Canvas(SIZE, SIZE)
    c.rect(10, 16, 44, 32)
    c.line(25, 16, 25, 48)
    c.line(39, 16, 39, 48)
    return c


def icon_game():
    c = Canvas(SIZE, SIZE)
    c.rect(8, 22, 48, 24)
    c.line(16, 34, 24, 34)
    c.line(20, 30, 20, 38)
    c.dot(42, 32, 2.6)
    c.dot(48, 37, 2.6)
    return c


def icon_store():
    c = Canvas(SIZE, SIZE)
    c.line(32, 8, 56, 32)
    c.line(56, 32, 32, 56)
    c.line(32, 56, 8, 32)
    c.line(8, 32, 32, 8)
    c.dot(32, 26, 3.0)
    return c


def icon_help():
    c = Canvas(SIZE, SIZE)
    c.arc(32, 25, 11, 180, 360)
    c.line(43, 25, 32, 37)
    c.dot(32, 47, 2.8)
    return c


def icon_camera():
    c = Canvas(SIZE, SIZE)
    c.rect(8, 22, 48, 28)
    c.rect(22, 14, 18, 8)
    c.arc(32, 36, 9, 0, 360)
    return c


def icon_settings():
    c = Canvas(SIZE, SIZE)
    for x in (18, 32, 46):
        c.line(x, 12, x, 52)
    c.dot(18, 24, 3.4)
    c.dot(32, 40, 3.4)
    c.dot(46, 30, 3.4)
    return c


ICONS = {
    "T_Icon_Map": icon_map,
    "T_Icon_Game": icon_game,
    "T_Icon_Store": icon_store,
    "T_Icon_Help": icon_help,
    "T_Icon_Camera": icon_camera,
    "T_Icon_Settings": icon_settings,
}


def gradient():
    """White on the left to cool silver on the right, like the selected row."""
    w, h = 128, 8
    c = Canvas(w, h)
    for x in range(w):
        f = x / (w - 1)
        r = int(255 - 79 * f)
        g = int(255 - 79 * f)
        b = int(255 - 67 * f)
        for y in range(h):
            c.px[y][x] = (r, g, b, 255)
    return c


def wash(w=320, h=180):
    """The pause overlay: dark plum, strongest at the left edge and lighter towards
    the top right, so the chapter text sits on the light end of the gradient."""
    c = Canvas(w, h)
    r, g, b = 20, 16, 30
    for y in range(h):
        for x in range(w):
            u = x / (w - 1)          # 0 left, 1 right
            v = y / (h - 1)          # 0 top, 1 bottom
            a = 0.58 + 0.30 * (1 - u) + 0.08 * v
            edge = max(abs(u - 0.5), abs(v - 0.5)) * 2
            a += 0.04 * edge * edge
            a = max(0.32, min(0.92, a))
            c.px[y][x] = (r, g, b, int(a * 255))
    return c


def import_png(path, folder, name):
    if not unreal.EditorAssetLibrary.does_directory_exist(folder):
        unreal.EditorAssetLibrary.make_directory(folder)
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", path)
    task.set_editor_property("destination_path", folder)
    task.set_editor_property("destination_name", name)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", True)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    asset_path = folder + "/" + name
    tex = unreal.load_object(None, asset_path + "." + name)
    if tex is None:
        print("IMPORT FAIL", name)
        return None
    unreal.EditorAssetLibrary.save_loaded_asset(tex, False)
    try:
        tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)
        tex.set_editor_property("filter", unreal.TextureFilter.TF_BILINEAR)
        unreal.EditorAssetLibrary.save_loaded_asset(tex, False)
    except Exception as exc:
        print("TEXTURE SETTING SKIPPED", name, exc)
    print("IMPORTED", asset_path)
    return tex


def build():
    os.makedirs(OUT_DIR, exist_ok=True)
    for name, draw in ICONS.items():
        canvas = draw()
        path = os.path.join(OUT_DIR, name + ".png")
        write_png(path, canvas.w, canvas.h, canvas.rows())
        import_png(path, ICON_DIR, name)

    canvas = gradient()
    path = os.path.join(OUT_DIR, "T_RowGradient.png")
    write_png(path, canvas.w, canvas.h, canvas.rows())
    import_png(path, GRADIENT_DIR, "T_RowGradient")

    canvas = wash()
    path = os.path.join(OUT_DIR, "T_PauseWash.png")
    write_png(path, canvas.w, canvas.h, canvas.rows())
    import_png(path, GRADIENT_DIR, "T_PauseWash")

    # The import writes the packages; this makes the asset registry see them now.
    unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous(
        [ICON_DIR, GRADIENT_DIR], True, True)
    print("ICONS DONE", len(unreal.EditorAssetLibrary.list_assets(ICON_DIR, True, False)))


if __name__ == "__main__":
    build()

"""Build the whole-state overview map texture from the state chunk mesh data.

Rasterizes every state chunk's ground cells (100 m) into one RGBA image of the state
grid (7800 x 7600 px at 100 m per pixel), then box-downsamples 2 x 2 to 3900 x 3800 px
at 200 m per pixel (the 7800 x 7600 texture failed to build: Vulkan device memory on the
8 GB card). Land cells get the colour of the ground material instance they use in game (the MI's
Color value, display referred: the game's neutral tonemapper shows it unchanged), so
the overview matches the streamed state chunks and the SouthFL detail exactly. Water and
the regions built elsewhere (SouthFL grid, hand-built Tampa Bay map) stay transparent, so
the editor plane only adds the state chunks' land.
The texture is imported with sRGB off: the material multiplies the raw value by the
paper fibre and the MPC Tint exactly like M_VV_PaperFibre does.
World orientation: image column 0 = local x -520000, row 0 = local y 347800 (north up).

Output: Saved/FloridaState/out/overview/T_FL_StateOverview.png  (RGBA, 3900 x 3800)
        Saved/FloridaState/out/overview/overview_preview.jpg    (RGB preview on ocean blue)
"""
import json
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path('Saved/FloridaState/out')
OUT = ROOT / 'overview'
X0, Y0 = -520000.0, -412200.0
CELL = 100.0
NX, NY = 7800, 7600
INV = 0.7071067811865476
WX0, WY0 = 2401.38, -2670.80
WATER = (30, 159, 181)

# Ground material of each kind (chunk JSON 'meshes' material field) and its MI Color value:
# byte = round(255 * Color), the value the unlit paper material shows on screen.
GROUND_MI = {
    'city': ('MI_FL_city', (0.8, 0.7765, 0.7059)), 'concrete': ('MI_FL_concrete', (0.702, 0.675, 0.624)),
    'grass': ('MI_KL_grass', (0.5412, 0.7216, 0.3804)), 'marsh': ('MI_FL_marsh', (0.3451, 0.6, 0.4392)),
    'sand': ('MI_KL_sand', (0.9255, 0.7961, 0.5451)), 'sand2': ('MI_KL_sand2', (0.9765, 0.8745, 0.6275)),
    'straw': ('MI_FL_straw', (0.8627, 0.8078, 0.4706)), 'cane': ('MI_FL_cane', (0.463, 0.6, 0.267)),
    'forest': ('MI_FL_forest', (0.3882, 0.5569, 0.2824)), 'fern': ('MI_FL_fern', (0.2941, 0.502, 0.3137)),
    'upland': ('MI_FL_upland', (0.5686, 0.7255, 0.4039)), 'meadow': ('MI_FL_meadow', (0.6314, 0.7882, 0.3922)),
}
PALETTE = {k: tuple(int(round(255.0 * c)) for c in v[1]) for k, v in GROUND_MI.items()}
DEFAULT = PALETTE['grass']
SUFFIXES = list(PALETTE.keys())
COLORS = [PALETTE[s] for s in SUFFIXES]


def ground_kind(name):
    """'SM_FL_31_23_ground_city' -> 'city'; None for water or other meshes."""
    if '_ground_' not in name:
        return None
    return name.rsplit('_ground_', 1)[1]


def raster_chunk(name):
    """Return (ix, iy, kinds) for one chunk: kinds is a 200 x 200 uint8 array, 255 = empty."""
    cdef = json.loads((ROOT / 'chunks' / (name + '.json')).read_text(encoding='utf-8'))
    ix, iy = cdef['ix'], cdef['iy']
    kinds = np.full((200, 200), 255, dtype=np.uint8)
    for m in cdef['meshes']:
        kind = ground_kind(m['name'])
        if kind is None:
            continue
        k = SUFFIXES.index(kind) if kind in PALETTE else SUFFIXES.index('grass')
        mesh = json.loads((ROOT / m['file']).read_text(encoding='utf-8'))
        v = np.asarray(mesh['verts'], dtype=np.float64)
        if v.shape[0] % 4 != 0:
            raise ValueError(f'{m["file"]}: {v.shape[0]} verts is not a multiple of 4')
        # Each cell is 4 quad verts; use the centroid so boundary float error cannot matter.
        c = v.reshape(-1, 4, 3).mean(axis=1)
        u = (c[:, 0] * 0.01 - WX0) / INV
        w = (c[:, 1] * 0.01 - WY0) / INV
        lx = (u + w) * 0.5
        ly = (u - w) * 0.5
        # Column/row relative to the chunk's top-left corner (float noise cannot leak into a neighbour).
        col = np.floor((lx - (X0 + ix * 20000.0)) / CELL + 1e-6).astype(np.int32)
        local_row = np.floor(((Y0 + (iy + 1) * 20000.0) - ly) / CELL + 1e-6).astype(np.int32)
        ok = (col >= 0) & (col < 200) & (local_row >= 0) & (local_row < 200)
        kinds[local_row[ok], col[ok]] = k
    return ix, iy, kinds


def main():
    t0 = time.time()
    manifest = json.loads((ROOT / 'manifest.json').read_text(encoding='utf-8'))
    names = [c['name'] for c in manifest['chunks']]
    OUT.mkdir(parents=True, exist_ok=True)
    rgb = np.zeros((NY, NX, 3), dtype=np.uint8)
    rgb[:, :] = WATER
    alpha = np.zeros((NY, NX), dtype=np.uint8)
    chips = np.zeros(len(COLORS), dtype=np.int64)
    done = 0
    with Pool(min(12, max(1, (len(names) // 100) or 1))) as pool:
        for ix, iy, kinds in pool.imap_unordered(raster_chunk, names, chunksize=8):
            row0 = NY - (iy + 1) * 200
            col0 = ix * 200
            mask = kinds != 255
            sub_rgb = rgb[row0:row0 + 200, col0:col0 + 200]
            sub_a = alpha[row0:row0 + 200, col0:col0 + 200]
            kk = kinds[mask]
            sub_rgb[mask] = np.asarray(COLORS, dtype=np.uint8)[kk]
            sub_a[mask] = 255
            chips += np.bincount(kk, minlength=len(COLORS))
            done += 1
            if done % 200 == 0 or done == len(names):
                print(f'[{time.time()-t0:6.1f}s] {done}/{len(names)} chunks', flush=True)
    print('land cells', int(alpha.astype(bool).sum()), 'of', NX * NY)
    # 2 x 2 box downsample to 3900 x 3800 (200 m per pixel): a 7800 x 7600 texture needs about
    # 1 GB of transient GPU memory for its build, which failed on this 8 GB card with the editor
    # open (LogVulkanRHI: Failed to allocate Device Memory), so the overview uses the half size.
    hw, hh = NX // 2, NY // 2
    land = (alpha > 0).astype(np.float32).reshape(hh, 2, hw, 2)
    frac = land.mean(axis=(1, 3))
    colsum = (rgb.astype(np.float32).reshape(hh, 2, hw, 2, 3) * land[..., None]).sum(axis=(1, 3))
    cnt = land.sum(axis=(1, 3))
    rgb2 = np.where(cnt[..., None] > 0, colsum / np.maximum(cnt[..., None], 1), np.asarray(WATER, dtype=np.float32)).astype(np.uint8)
    a2 = np.where(frac >= 0.5, 255, 0).astype(np.uint8)
    rgba = np.dstack([rgb2, a2])
    img = Image.fromarray(rgba, 'RGBA')
    img.save(OUT / 'T_FL_StateOverview.png', compress_level=9)
    Image.fromarray(rgb2, 'RGB').resize((1300, int(1300 * hh / hw)), Image.LANCZOS).save(
        OUT / 'overview_preview.jpg', quality=85)
    print('texture size', img.size, 'land px', int(a2.astype(bool).sum()))
    print('by kind', {SUFFIXES[i]: int(chips[i]) for i in range(len(SUFFIXES)) if chips[i]})
    print('png bytes', (OUT / 'T_FL_StateOverview.png').stat().st_size, 'secs', round(time.time() - t0, 1))


if __name__ == '__main__':
    sys.exit(main())

"""Fit the flat streets.py and cities.py layers below the car's 5 cm clearance."""

# The car traces under its center but sweeps a box extending 190 cm ahead.
# Keep all paint above the asphalt and below even the box riding on bare land.
# Reserve 1.5 cm for cover.py and 3.5 cm for routes.py. Different colors that
# share a height here are equivalent surfaces in non-overlapping districts.
HEIGHT_CM = {
    'D8BFA9': 1.75, 'DFCEB6': 1.75,  # aprons
    '82BF67': 2, 'FFE39D': 2.25, 'F4CA82': 2.25,  # grass, sand, shore rim
    '569856': 2.5, '9B99A4': 2.75, '36CBC6': 3, 'E3C39D': 3.25,
    '535569': 3.65, '595A68': 3.65,  # asphalt
    'F3B944': 3.8, 'F8CA56': 3.8,   # painted center lines
    'FFE2BF': 4, 'C4AE95': 4, 'FBE6CE': 4,  # sidewalk and curb rim
    '3AAB97': 4.15, '5FB19A': 4.15, 'FBF1D3': 4.3,  # cycle lane and stripe
    'FFFBDF': 4.5, 'FFF6E2': 4.5,   # crossings
}


def transform(tile):
    """Return a corrected road or town mesh. Preserve buildings and wall bases."""
    if tile['kind'] not in ('roads', 'town'):
        return tile
    points = tile['verts'].copy()
    for tri, color in zip(tile['tris'], tile['colors'], strict=True):
        height = HEIGHT_CM.get(color)
        if height is None:
            continue
        for i in tri:
            x, y, z = points[i]
            if z < 0 or (color == 'C4AE95' and z == 1):
                continue
            points[i] = [x, y, height]
    return dict(tile, verts=points)


if __name__ == '__main__':
    import json
    from pathlib import Path

    assert 3.5 < HEIGHT_CM['535569'] < max(HEIGHT_CM.values()) < 60 - 55
    for name in ('streets/scene', 'cities'):
        tiles = json.loads(Path('Saved/PaperFL', name + '.json').read_text())
        changed = 0
        for tile in tiles:
            fixed = transform(tile)
            assert transform(fixed) == fixed
            before, after = tile['verts'], fixed['verts']
            changed += before != after
            assert all(a[:2] == b[:2] for a, b in zip(before, after, strict=True))
            for face, color in zip(tile['tris'], tile['colors'], strict=True):
                if color not in HEIGHT_CM or tile['kind'] == 'buildings':
                    assert all(before[i] == after[i] for i in face)
                    continue
                z = {after[i][2] for i in face}
                assert max(z) == HEIGHT_CM[color]
                if color in ('C4AE95', 'F4CA82'):
                    assert len(z) == 2 and min(z) in (1, -200)
        assert changed
        print(name, changed, 'tiles corrected')

"""Thin the farthest tree instances to stay under the 1.5M instance budget."""
import json
import math
from pathlib import Path

ROOT = Path('Saved/TampaBay/out')
WX0, WY0, INV = 2401.38, -2670.80, 0.7071067811865476
TARGET_REMOVE = 1274

manifest = json.loads((ROOT / 'manifest.json').read_text(encoding='utf-8'))
tree_defs = [d for d in manifest['layers'] if d['group'] == 'Tree']
items = []
for d in tree_defs:
    arr = json.loads((ROOT / d['file']).read_text(encoding='utf-8'))
    for i, v in enumerate(arr):
        cx, cy = v[0] * 0.01, v[1] * 0.01
        s, t = (cx - WX0) / INV, (cy - WY0) / INV
        x, y = (s + t) * 0.5, (s - t) * 0.5
        items.append((math.hypot(x, y), d['label'], i))
items.sort(reverse=True)
remove = {}
for _, label, i in items[:TARGET_REMOVE]:
    remove.setdefault(label, set()).add(i)

removed = 0
for d in tree_defs:
    arr = json.loads((ROOT / d['file']).read_text(encoding='utf-8'))
    drop = remove.get(d['label'], set())
    if drop:
        arr = [v for i, v in enumerate(arr) if i not in drop]
        (ROOT / d['file']).write_text(json.dumps(arr, separators=(',', ':')), encoding='utf-8')
        removed += len(drop)
    d['count'] = len(arr)

total = sum(d['count'] for d in manifest['layers'])
manifest['counts']['instances'] = total
manifest['outer_thin'] = {'removed': removed, 'remaining': total}
(ROOT / 'manifest.json').write_text(json.dumps(manifest, indent=1), encoding='utf-8')

meta_path = Path('Content/ViceVersa/TampaBay/Data/tampa_meta.json')
if meta_path.exists():
    meta = json.loads(meta_path.read_text(encoding='utf-8'))
    meta['counts']['instances'] = total
    meta_path.write_text(json.dumps(meta, indent=1), encoding='utf-8')

print('OUTER_THIN removed', removed, 'remaining', total)

"""Rename the Keys patch chunks SF_11_00..SF_14_01 to state chunks FL_35_04..FL_38_05.

The state data builder wrote the eight rebuilt South Florida chunks under the SF chunk
names they replace.  They are ordinary state chunks: the streamer loads them and the old
water-only SF chunk actors are removed from L_ViceVersa.  This rewrites the mesh,
instance and chunk files and the manifest so nothing uses SM_SF_ / SF_ layer names.
Run once after tools/florida/build_state_data.py.
"""
import json
from pathlib import Path

ROOT = Path('Saved/FloridaState/out')
CHUNKS = ROOT / 'chunks'
MESH = ROOT / 'meshes'
INST = ROOT / 'instances'

renames = {}
for iy in (4, 5):
    for ix in range(35, 39):
        renames[f'SF_{ix - 24:02d}_{iy - 4:02d}'] = f'FL_{ix:02d}_{iy:02d}'
pairs = []
for old, new in renames.items():
    pairs.append((f'SM_{old}_', f'SM_{new}_'))
    pairs.append((f'{old}_', f'{new}_'))


def conv(s):
    for a, b in pairs:
        s = s.replace(a, b)
    return s


manifest = json.loads((ROOT / 'manifest.json').read_text(encoding='utf-8'))
renamed = 0
for old, new in renames.items():
    cp = CHUNKS / (old + '.json')
    if not cp.exists():
        print('missing chunk', old)
        continue
    cdef = json.loads(cp.read_text(encoding='utf-8'))
    cdef['name'] = new
    cdef['patch'] = False
    for m in cdef['meshes']:
        old_file = ROOT / m['file']
        data = json.loads(old_file.read_text(encoding='utf-8'))
        data['name'] = conv(data['name'])
        new_file = old_file.with_name(conv(old_file.name))
        new_file.write_text(json.dumps(data, separators=(',', ':')), encoding='utf-8')
        old_file.unlink()
        m['name'] = conv(m['name'])
        m['file'] = conv(m['file'])
    for l in cdef['layers']:
        old_file = ROOT / l['file']
        new_file = old_file.with_name(conv(old_file.name))
        old_file.rename(new_file)
        l['label'] = conv(l['label'])
        l['file'] = conv(l['file'])
    (CHUNKS / (new + '.json')).write_text(json.dumps(cdef, separators=(',', ':')), encoding='utf-8')
    cp.unlink()
    renamed += 1

for c in manifest['chunks']:
    if c['name'] in renames:
        c['name'] = renames[c['name']]
        c['patch'] = False
(ROOT / 'manifest.json').write_text(json.dumps(manifest, indent=1), encoding='utf-8')

# Verify: no old SF keys names left in any chunk JSON.
left = 0
for c in manifest['chunks']:
    text = (CHUNKS / (c['name'] + '.json')).read_text(encoding='utf-8')
    for old in renames:
        left += text.count(old)
print('RENAMED', renamed, 'remaining_old_refs', left, 'chunks', len(manifest['chunks']))

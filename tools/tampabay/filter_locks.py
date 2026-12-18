"""Filter existing Tampa Bay instance files against the airport and legacy locks."""
import json
from pathlib import Path

from locks import filter_layers

ROOT = Path('Saved/TampaBay/out')
manifest = json.loads((ROOT / 'manifest.json').read_text(encoding='utf-8'))
layers = {}
for d in manifest['layers']:
    layers[d['label']] = json.loads((ROOT / d['file']).read_text(encoding='utf-8'))

removed, by_group = filter_layers(layers, manifest['airport_reserve_local'], manifest['legacy_world_aabb'])
for d in manifest['layers']:
    arr = layers[d['label']]
    (ROOT / d['file']).write_text(json.dumps(arr, separators=(',', ':')), encoding='utf-8')
    d['count'] = len(arr)

total = sum(d['count'] for d in manifest['layers'])
manifest['counts']['instances'] = total
manifest['locked_filter'] = {'removed': removed, 'by_group': by_group}
(ROOT / 'manifest.json').write_text(json.dumps(manifest, indent=1), encoding='utf-8')

meta_path = Path('Content/ViceVersa/TampaBay/Data/tampa_meta.json')
if meta_path.exists():
    meta = json.loads(meta_path.read_text(encoding='utf-8'))
    meta['counts']['instances'] = total
    meta_path.write_text(json.dumps(meta, indent=1), encoding='utf-8')

print('LOCK_FILTER removed', removed, by_group, 'remaining', total)

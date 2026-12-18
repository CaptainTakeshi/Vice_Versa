import os
import unreal as u
from pathlib import Path

p = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())) / 'tools' / 'florida' / 'editor_apply_state.py'
only = os.environ.get('FS_ONLY', '')
g = {
    'START': int(os.environ.get('FS_START', '0')),
    'END': int(os.environ.get('FS_END', '1')),
    'CMDLET': True,
    'SKIP_DONE': os.environ.get('FS_SKIP_DONE', '0') == '1',
    'ONLY': [n for n in only.split(',') if n] or None,
}
exec(compile(p.read_text(encoding='utf-8'), str(p), 'exec'), g)

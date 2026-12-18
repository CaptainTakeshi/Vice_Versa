import os
import unreal as u
from pathlib import Path

p = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())) / 'tools' / 'southfl' / 'editor_apply.py'
g = {
    'START': int(os.environ.get('SF_START', '0')),
    'END': int(os.environ.get('SF_END', '1')),
    'RESTORE': False,
    'CMDLET': True,
    'SKIP_DONE': os.environ.get('SF_SKIP_DONE', '0') == '1',
    'ASYNC': False,
}
exec(compile(p.read_text(encoding='utf-8'), str(p), 'exec'), g)

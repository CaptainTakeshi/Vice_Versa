"""Build the Florida state chunk maps in batches through UnrealEditor-Cmd.

Runs tools/florida/cmdlet_apply_state.py for BATCH chunks per engine process, starts at
the first chunk missing from Saved/FloridaState/out/editor_apply_summary.json, and stops
when every chunk in manifest.json is done.
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path('Saved/FloridaState/out')
LOGS = ROOT / 'cmdlet_logs'
LOGS.mkdir(exist_ok=True)
ENGINE = Path.home() / 'Epic Games' / 'UE_5.8' / 'Engine' / 'Binaries' / 'Win64' / 'UnrealEditor-Cmd.exe'
UPROJ = Path('Vice_Versa.uproject').resolve()
SCRIPT = Path('tools/florida/cmdlet_apply_state.py').resolve()
BATCH = int(os.environ.get('FL_BATCH', '120'))
manifest = json.loads((ROOT / 'manifest.json').read_text(encoding='utf-8'))
names = [c['name'] for c in manifest['chunks']]


def done_names():
    p = ROOT / 'editor_apply_summary.json'
    if not p.exists():
        return set()
    return set(json.loads(p.read_text(encoding='utf-8'))['chunks'].keys())


def main():
    fails = {}
    while True:
        done = done_names()
        todo = [i for i, n in enumerate(names) if n not in done]
        if not todo:
            print('ALL_CHUNKS_DONE', len(names), flush=True)
            return 0
        start = todo[0]
        end = start + BATCH
        log = LOGS / ('batch_' + time.strftime('%H%M%S') + '.log')
        env = dict(os.environ, FS_START=str(start), FS_END=str(end), FS_SKIP_DONE='1')
        # Forward slashes: Unreal's command line parser turns \t in a backslash path into a tab.
        cmd = [str(ENGINE), UPROJ.as_posix(), '-run=pythonscript', f'-script={SCRIPT.as_posix()}', '-unattended',
               '-nopause', '-nosplash', '-stdout', f'-abslog={log.as_posix()}']
        print(f'[{time.strftime("%H:%M:%S")}] batch start={start} end={end} remaining={len(todo)} log={log.name}', flush=True)
        t0 = time.time()
        rc = subprocess.run(cmd, env=env).returncode
        now_done = done_names()
        print(f'[{time.strftime("%H:%M:%S")}] rc={rc} secs={round(time.time() - t0, 1)} done={len(now_done)}/{len(names)}', flush=True)
        if len(now_done) == len(done):
            fails[start] = fails.get(start, 0) + 1
            lines = []
            try:
                for line in log.read_text(encoding='utf-8', errors='replace').splitlines():
                    if 'LogPython' in line or 'Error' in line:
                        lines.append(line)
            except Exception as exc:
                lines = [repr(exc)]
            print('NO_PROGRESS', start, 'tail:', ' | '.join(lines[-8:])[:1800], flush=True)
            if fails[start] >= 2:
                print('STOPPED at chunk', names[start], flush=True)
                return 1


if __name__ == '__main__':
    sys.exit(main())

"""Drive the SouthFL -> L_ViceVersa merge through the local Unreal MCP endpoint.

Each tools/call runs a Python batch in the editor that merges chunks from
Saved/SouthFL/out/merge_lib.py for up to BUDGET seconds and saves L_ViceVersa.
Loops until all 225 chunks are merged, then runs a final verification call.
"""
import json
import os
import sys
import time
import urllib.request

URI = 'http://127.0.0.1:8000/mcp'
LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'merge_lib.py').replace('\\', '/')

MERGE_CODE = r'''
import unreal as u, time
LIB = r'@@LIB@@'
ns = {}
exec(compile(open(LIB, encoding='utf-8').read(), LIB, 'exec'), ns)
names = [f'SF_{ix:02d}_{iy:02d}' for iy in range(14, -1, -1) for ix in range(15)]
done = ns['merged_chunks']()
todo = [n for n in names if n not in done]
t0 = time.time(); res = []; errs = []
for name in todo:
    if time.time() - t0 > BUDGET:
        break
    try:
        r = ns['merge_chunk'](name)
        if r.get('error') or r.get('fail'):
            errs.append((name, r))
        else:
            res.append((r['name'][3:], r['sec']))
    except Exception as e:
        errs.append((name, str(e)[:120]))
ok = ns['LES'].save_current_level()
d2 = ns['merged_chunks']()
print(f"BATCH n={len(res)} first={res[0][0] if res else '-'} last={res[-1][0] if res else '-'} "
      f"secs={round(time.time()-t0,1)} save={ok} merged={len(d2)}/225 errs={errs}")
'''

STATUS_CODE = r'''
import unreal as u
LIB = r'@@LIB@@'
ns = {}
exec(compile(open(LIB, encoding='utf-8').read(), LIB, 'exec'), ns)
d = ns['merged_chunks']()
names = [f'SF_{ix:02d}_{iy:02d}' for iy in range(14, -1, -1) for ix in range(15)]
A = ns['A']
acts = list(A.get_all_level_actors())
inst = 0; bad = 0; sf = 0
for a in acts:
    lbl = a.get_actor_label()
    if lbl.startswith('SF_') and lbl[3:5].isdigit() and lbl[5] == '_':
        sf += 1
        if a.actor_has_tag('SF_Layer'):
            c = a.get_component_by_class(u.InstancedStaticMeshComponent)
            if c and c.static_mesh and c.get_instance_count() > 0:
                inst += c.get_instance_count()
            else:
                bad += 1
print(f"STATUS merged={len(d)}/225 missing={[n for n in names if n not in d][:8]} actors={len(acts)} sf_actors={sf} sf_instances={inst} bad_layers={bad} levels={[l.get_outer().get_name() for l in u.EditorLevelUtils.get_levels(ns['W'])]}")
'''

_state = {'id': 0, 'sid': None}


def post(payload, timeout):
    data = json.dumps(payload).encode('utf-8')
    headers = {'Accept': 'application/json, text/event-stream', 'Content-Type': 'application/json'}
    if _state['sid']:
        headers['Mcp-Session-Id'] = _state['sid']
    req = urllib.request.Request(URI, data=data, headers=headers, method='POST')
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        sid = resp.headers.get('Mcp-Session-Id') or resp.headers.get('mcp-session-id')
        if sid:
            _state['sid'] = sid
        body = resp.read().decode('utf-8', errors='replace')
    lines = [l[6:] for l in body.splitlines() if l.startswith('data: ')]
    return json.loads('\n'.join(lines)) if lines else (json.loads(body) if body.strip() else None)


def rpc(method, params, timeout):
    _state['id'] += 1
    return post({'jsonrpc': '2.0', 'id': _state['id'], 'method': method, 'params': params}, timeout)


def call_tool(name, args, timeout=180):
    r = rpc('tools/call', {'name': name, 'arguments': args}, timeout)
    if r is None:
        return ''
    if 'error' in r:
        return 'RPC_ERROR ' + json.dumps(r['error'])[:300]
    out = []
    for c in r.get('result', {}).get('content', []):
        if c.get('type') == 'text':
            out.append(c.get('text', ''))
    return '\n'.join(out)


def parse_output(text):
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            return json.dumps(obj.get('output', text) if 'output' in obj else obj)
    except Exception:
        pass
    return text


def main():
    init = post({'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {
        'protocolVersion': '2025-06-18', 'capabilities': {},
        'clientInfo': {'name': 'southfl-merge-runner', 'version': '1.0'}}}, 30)
    print('init session', _state['sid'], flush=True)
    post({'jsonrpc': '2.0', 'method': 'notifications/initialized'}, 10)
    budget = float(sys.argv[1]) if len(sys.argv) > 1 else 15.0
    for step in range(60):
        try:
            text = call_tool('execute_python_code', {'code': MERGE_CODE.replace('@@LIB@@', LIB).replace('BUDGET', str(budget)), 'auto_save': False}, 240)
        except Exception as exc:
            print(f'[{time.strftime("%H:%M:%S")}] call error {exc!r}; retry in 8s', flush=True)
            time.sleep(8)
            continue
        parsed = parse_output(text)
        print(f'[{time.strftime("%H:%M:%S")}] {parsed[:600]}', flush=True)
        if 'merged=225/225' in parsed:
            print('ALL_MERGED', flush=True)
            break
    try:
        text = call_tool('execute_python_code', {'code': STATUS_CODE.replace('@@LIB@@', LIB), 'auto_save': False}, 120)
        print('FINAL', parse_output(text)[:900], flush=True)
    except Exception as exc:
        print('status error', repr(exc), flush=True)


if __name__ == '__main__':
    main()

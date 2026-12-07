"""E80 isolated launch planning / externally observed two-launch acceptance. Never launches Desktop."""
import argparse
import json
from pathlib import Path
import re
import time
from uuid import UUID

from physical import MARKER, read_physical
from stage_fixture import expected_paths, need
from verify import plan



def identity(value):
    need(isinstance(value, dict) and set(value) == {'pid', 'start_ticks'}
         and all(type(n) is int and n > 0 for n in value.values()), 'missing native kernel identity')
    return value['pid'], value['start_ticks']


FLAG = '--internal-synthetic-paired-startup'
HELPER = '--internal-owned-paired-supervisor'
INITIAL = ['spawn','listener_ready','resume_request','resume_ack','conversation_request','conversation_ack','mounted']
WRITE = ['ui_submit','send_request','send_ack','resume_request','resume_ack','conversation_request',
         'conversation_ack','mounted']
FINAL = ['close','shutdown_request','shutdown_ack','tree_reaped','process_exit']


def target(root, manifest, staged):
    rel = Path(staged['selected']['dir']).relative_to(root)
    sid = staged['selected']['uuid']
    need(UUID(sid).int != 0 and str(UUID(sid)) == sid
         and rel.parts[:3] == (manifest['backend'], 'config', 'sessions') and len(rel.parts) > 3
         and '..' not in rel.parts and manifest['write_target'] == {'alias_relative': str(rel), 'session_id': sid}
         and staged['e80']['marker'] == MARKER,
         'not the fixed staged target with its exact UUID')
    return str(root / rel), sid


def bound(req, rep, origin, method, path):
    need(req['origin'] == rep['origin'] == origin and req['method'] == method and req['path'] == path
         and req['authorized'] is True and type(rep['status']) is int and rep['status'] == 200,
         'route was not an authenticated round-trip to the selected Core')


def command_result(rep, rid):
    answer = rep['reply']
    need(answer['type'] == 'response' and answer.get('id') == rid and answer['ok'] is True
         and answer.get('error') is None, 'missing, ambiguous or unrelated command ACK')
    return answer.get('output')


def capture(chunks, origin, alias, sid, workspace, *, revision, rows=None):
    resume, resumed, query, view, mounted = chunks
    bound(resume, resumed, origin, 'POST', '/resume')
    rid = resume['body']['id']
    need(isinstance(rid, str) and bool(rid)
         and resume['body'] == {'id': rid, 'session_dir': alias, 'expected_session_id': sid},
         'resume omitted or altered the exact UUID/path')
    opened = command_result(resumed, rid)
    need(opened['session_dir'] == alias and opened['workspace_path'] == workspace,
         'resume ACK selected another target')
    bound(query, view, origin, 'GET', '/conversation')
    need(query['query'] == [['session_dir', alias]], 'duplicate/foreign conversation query')
    dto = view['body']
    actual = dto['conversation']['messages']
    need(dto['projection'] == 'conversation' and type(dto['schema_version']) is int and dto['schema_version'] == 1
         and dto['source']['harness'] == 'proteus' and dto['source']['session_id'] == mounted['actual_uuid'] == sid
         and dto['source']['revision'] == dto['conversation']['revision'] == mounted['actual_revision'] == revision
         and actual == mounted['actual_history'] and (rows is None or rows == actual),
         'mounted rows or typed projection did not match exact UUID/revision/history')
    return rid, actual


def text(row, role):
    need(row['role'] == role and row['parts'], 'wrong role or no parts for submitted turn')
    for p in row['parts']:
        need(p['scope'] == 'conversation' and set(p['payload']) == {'Text'}, 'nontext or hidden part')
    return ''.join(p['payload']['Text']['text'] for p in row['parts'])


def expected_send(req, rep, origin, alias):
    bound(req, rep, origin, 'POST', '/send')
    body = req['body']
    need(set(body) <= {'id','session_dir','text','images','options'}
         and isinstance(body.get('id'), str) and body['id']
         and body['session_dir'] == alias and body['text'] == MARKER
         and body.get('images') == [] and body.get('options') == {'intent': None, 'permission_mode': None},
         'not the one bounded literal selected POST')
    result = command_result(rep, body['id'])
    need(isinstance(result, dict) and isinstance(result.get('text'), str) and bool(result['text'].strip()),
         'missing typed text ACK')
    return body['id'], result['text']


def complete(root, desktop, staged, manifest, trace):
    alias, sid = target(root, manifest, staged)
    core, _, profile, workspace = expected_paths(root, manifest['backend'], manifest['release_stamp'])
    warm, cold = trace['runs']
    need(cold['after_previous_reaped'] is True, 'cold owner started before verified prior exit')
    rows = staged['selected_history']
    initial = staged['revision']
    prior_time, seen, result = -1, set(), None
    boot_id = warm['boot_id']
    need(UUID(boot_id).int and str(UUID(boot_id)) == boot_id == cold['boot_id'],
         'ordered monotonic observations must come from the same kernel boot')
    for armed, run in ((True, warm), (False, cold)):
        events = run['ordered']
        pattern = INITIAL + (WRITE if armed else []) + FINAL
        need([x['kind'] for x in events] == pattern, 'missing, repeated, or out-of-order operation')
        for e in events:
            t = e['monotonic_ns']
            need(type(t) is int and t > prior_time, 'monotonic evidence missing or reordered')
            prior_time = t
        sp, ready, *_ = events
        gui, helper, owner = [identity(sp[k]) for k in ('desktop','helper','core')]
        need(len({p[0] for p in (gui,helper,owner)}) == 3 and not seen.intersection({gui,helper,owner}),
             'not a fresh Desktop, helper, and Core in each run')
        seen.update({gui,helper,owner})
        tail = [FLAG, str(root)] + (['--write-once'] if armed else [])
        args = [str(core),'--config',str(profile),'--cwd',str(workspace),'--workspace-only','--workspace-confirmed-reads']
        if armed:
            args += ['--workspace-confirmed-text-once',alias,'--workspace-confirmed-text-uuid',sid]
        args += ['server','http','--host','127.0.0.1','--port','0','--token','<redacted>','--ready-stdout']
        need(sp['desktop_argv_tail'] == tail and sp['helper_argv_tail'] == [HELPER]+tail
             and sp['desktop_physical_exe'] == sp['helper_physical_exe'] == str(desktop)
             and sp['core_physical_exe'] == str(core) and sp['core_argv_redacted'] == args
             and sp['core_sha256'] == staged['core_sha256'] and sp['worker_sha256'] == staged['worker_sha256']
             and run['fixture_manifest_sha256'] == staged['manifest_sha256']
             and sp['inherited_preferred_session'] is False, 'wrong paired program, pass, pins or argv')
        origin = ready['origin']
        need(ready['core'] == sp['core'] and re.fullmatch(r'http://127\.0\.0\.1:[1-9][0-9]{0,4}', origin)
             and int(origin.rsplit(':',1)[1]) <= 65535, 'not paired loopback readiness')
        rid, _ = capture(events[2:7], origin, alias, sid, str(workspace),
                         revision=initial + (not armed), rows=rows if armed else result)
        routes = ['/resume','/conversation']
        if armed:
            ui, submit, reply = events[7:10]
            need(ui['desktop'] == sp['desktop'] and ui['actual_uuid'] == sid and ui['text'] == MARKER,
                 'no visible one-shot submit for the exact selection')
            sendid, answer = expected_send(submit, reply, origin, alias)
            another, result = capture(events[10:15], origin, alias, sid, str(workspace), revision=initial+1)
            need(len({rid, sendid, another}) == 3 and len(result) == len(rows)+2 and result[:-2] == rows
                 and text(result[-2], 'User') == MARKER and text(result[-1], 'Assistant') == answer
                 and answer.startswith('Fake final answer.'), 'visible committed suffix did not match the selected turn')
            routes += ['/send','/resume','/conversation']
        need(run['desktop_routes'] == routes and run['supervisor_routes'] == ['/shutdown'],
             'unexpected alternate call, retry or fallback')
        close, stop, stopped, reap, exit_ = events[-5:]
        bound(stop, stopped, origin, 'POST', '/shutdown')
        command_result(stopped, None)
        scope = sp['scope']
        need(close['desktop'] == exit_['desktop'] == sp['desktop'] and exit_['status'] == 0
             and reap['helper'] == sp['helper'] and reap['core'] == sp['core']
             and scope['kind'] == 'dedicated-subreaper' and scope['owned_before_spawn'] is True
             and scope['no_unrelated_children'] is True and reap['scope_id'] == scope['id']
             and reap['wait_echild'] is True and reap['last_helper_frame'] == 'C'
             and reap['helper_exit_status'] == reap['core_exit_status'] == 0
             and reap['supervisor_waited_original_child'] is True and reap['normal_stop_without_signal'] is True
             and reap['pilot_lock_reacquired_after_reap'] is True and reap['no_live_descendants'] is True,
             'drained failure or ACK without normal scoped close does not qualify')
    return result


def receipt_check(trace, baseline, physical):
    warm, cold = trace['runs']
    prior, middling, settled = [trace[k] for k in ('before_disk','after_warm_disk','after_cold_disk')]
    need(all(row['boot_id'] == warm['boot_id'] and type(row['monotonic_ns']) is int
             for row in (prior,middling,settled))
         and prior['monotonic_ns'] < warm['ordered'][0]['monotonic_ns']
         and warm['ordered'][-1]['monotonic_ns'] < middling['monotonic_ns'] < cold['ordered'][0]['monotonic_ns']
         and cold['ordered'][-1]['monotonic_ns'] < settled['monotonic_ns'],
         'independent physical snapshots were not taken between the actual native owners')
    need(middling['data'] == settled['data'] == physical,
         'warm and cold snapshots did not witness the same physical commit')
    before = prior['data']
    need(before['receiver'] == baseline['receiver']['fingerprint']
         and before['model'] == baseline['e80']['tap_prefix_sha256']
         and before['terminal'] == baseline['e80']['terminal']
         and before['rows'] == baseline['selected_history']
         and before['model_calls'] == baseline['model_seed_count'],
         'wrong staged preflight snapshot')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for path in ('root','desktop','desktop-receipt'):
        p.add_argument('--'+path, type=Path, required=True)
    p.add_argument('--source-tree', required=True)
    p.add_argument('--wayland-socket', required=True)
    action = p.add_mutually_exclusive_group()
    action.add_argument('--observed', type=Path)
    action.add_argument('--snapshot', choices=('before','settled'))
    a = p.parse_args()
    read = lambda path: json.loads(path.read_text())
    launch = plan(a.root, a.desktop, read(a.desktop_receipt), a.source_tree, wayland_socket=a.wayland_socket)
    staged, manifest = [read(a.root / name) for name in ('stage-observations.json','manifest.json')]
    target(a.root, manifest, staged)
    if a.snapshot:
        data = read_physical(a.root, staged, manifest, advance=int(a.snapshot=='settled'))
        boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
        print(json.dumps({'boot_id': boot, 'monotonic_ns': time.monotonic_ns(), 'data': data}))
    elif a.observed:
        trace = read(a.observed)
        recovered = complete(a.root, a.desktop, staged, manifest, trace)
        physical = read_physical(a.root, staged, manifest, advance=1, next_rows=recovered)
        receipt_check(trace, staged, physical)
        print(json.dumps({'observation_checked': True, 'cold_confirm_only': True, 'selected_terminal_delta': 1,
                          'physical_model_frame_delta': 1, 'same_package': True, 'default_behavior_proven': False}))
    else:
        # These are plans, not shell scripts and never implicitly executed.
        a_ = launch['argv']
        print(json.dumps({'warm': {**launch,'argv':a_+['--write-once'],'use_confirm_only_twice':False},
                          'cold': {**launch,'use_confirm_only_twice':False}, 'fixed_ui_text': MARKER}))


if __name__ == '__main__':
    main()

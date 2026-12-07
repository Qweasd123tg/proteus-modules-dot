"""P4 mixed HTTP native gate. Never runs against a user profile or an existing listener."""
import argparse
import hashlib
import http.client
import importlib.util
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import tempfile
import time
from urllib.parse import urlencode

from witness import NoWrites, install_relay, model_rows, need, stock_records

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / 'pr11e2e74-build'
BASE = ROOT / 'pr11e2e66-build'
E67 = ROOT / 'pr11e2e67-acceptance/continue-confirmed.py'
E67_SHA = 'bbfb76face01bbae6380116e4ffa13565bc10c60cbc16682b510da2aafcd9f24'
WR_SHA = '2e1c5854a3771c0ca9d9147f93f27a3675908c4f3afed03598293ae504dfd79b'
WA_SHA = '49a7cd8a2ed4bf13610a7307ea174359e26268da3d0144f7c516f78fbad0de10'
WORKER_TREE = 'd4208992d4efcbee7f935faac3b03af29bff5df8'
HEAP_ALLOWANCE = 32 << 20  # logs/temporary journal data; separate from exact ELF lengths


def pinned_helpers():
    with E67.open('rb') as src:
        need(hashlib.file_digest(src, 'sha256').hexdigest() == E67_SHA, 'seed oracle changed')
    spec = importlib.util.spec_from_file_location('e67', E67)
    e67 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(e67)
    return e67, *e67.load()


def request(port, token, path, data=None):
    conn = http.client.HTTPConnection('127.0.0.1', port, timeout=15)
    headers = {'Content-Type': 'application/json'}
    if token is not None:
        headers['Authorization'] = 'Bearer ' + token
    try:
        conn.request('GET' if data is None else 'POST', path,
                     None if data is None else json.dumps(data), headers)
        reply = conn.getresponse()
        body = reply.read((2 << 20) + 1)
        need(len(body) <= 2 << 20, 'oversize synthetic HTTP response')
        try:
            payload = json.loads(body)
        except (ValueError, UnicodeError):
            payload = None    # plain HTTP not-found is checked only at explicit route guards
        return reply.status, payload
    finally:
        conn.close()


def address(route, path):
    return f'{route}?{urlencode({"session_dir": str(path)})}'


def text(message):
    return ''.join(p.get('payload', {}).get('Text', {}).get('text', '') for p in message['parts'])


def snapshot_inventory(cfg):
    return frozenset(p.parent for p in (cfg.parent / 'sessions').rglob('session.json'))


def exact_ack(code, data, req_id, *, accepted):
    need(code == 200 and isinstance(data, dict) and data.get('type') == 'response'
         and data.get('id') == req_id and data.get('ok') is accepted,
         'HTTP/command result did not acknowledge this request')
    if accepted:
        need(data.get('error') is None and isinstance(data.get('output'), dict),
             'accepted command missing successful payload')
        return data['output']
    need(data.get('output') is None and isinstance(data.get('error'), str) and data['error'],
         'rejected command did not expose an explicit refusal')
    return data['error']


def denied(code, data):
    return isinstance(data, dict) and ((code in {400, 403, 409} and isinstance(data.get('error'), str))
                                      or (code == 200 and data.get('ok') is False
                                          and data.get('output') is None))


def read_exact(call, path, sid, *, must_be=None, revision=None):
    view = call(address('/conversation', path), expected=200)
    rows = view['conversation']['messages']
    need(view['source']['session_id'] == sid and len(rows) >= 2, 'wrong live chat identity/history')
    if must_be is not None:
        need(rows == must_be, 'complete canonical conversation differs from independent expected history')
    if revision is not None:
        need(view['source']['revision'] == revision, 'confirmed read revision is not the durable receiver head')
    seen = call(address('/history', path), expected=200)
    need(len(seen) == len(rows), 'human-readable transcript omitted/duplicated rows')
    for row, can in zip(seen, rows, strict=True):
        need(row['message_id'] == can['id'] and row['role'] == can['role'].lower()
             and row['text'] == text(can) and row['streaming'] is False,
             'human-readable transcript is not the same settled canonical message')
    return rows


def exercise(e67, e65, e63, up, release, lane, tap, ordinary_first, prior_rows):
    work, cfg, env, selected, selected_id = lane['group']
    ordinary, ordinary_id, _ = lane['neighbor']
    expected_catalog = {(str(ordinary), ordinary_id)}
    order = ((ordinary, ordinary_id), (selected, selected_id))
    if not ordinary_first:
        order = order[::-1]
    backend = lane['backend']
    token = secrets.token_hex(32)
    command = [str(release / 'proteus'), '--config', str(cfg), '--cwd', str(work),
               '--workspace-only', '--workspace-confirmed-reads', 'server', 'http',
               '--host', '127.0.0.1', '--port', '0', '--token', token, '--ready-stdout']
    clean = {k: v for k, v in env.items() if not k.startswith('PROTEUS_')}
    clean['PATH'] = f'{release}/bin:/usr/bin:/bin'
    before_model = model_rows(tap)
    base_stock, _ = stock_records(ordinary, backend, ordinary_id)
    base_files = e67.snapshot_neighbor(up, ordinary, backend)
    inventory = snapshot_inventory(cfg)
    need(inventory == {selected, ordinary}, 'seed contains more than these exact synthetic chats')
    revision = lane['snapshot'][0]['current']['history_revision']

    def donor_frozen():
        e65.unchanged(e63, up, lane)
        need(up.sha(lane['publication']) == lane['publication_sha']
             and snapshot_inventory(cfg) == inventory,
             'selected custody or on-disk inventory changed')

    with tempfile.TemporaryFile(dir=work) as out, tempfile.TemporaryFile(dir=work) as err:
        child = subprocess.Popen(command, cwd=work, env=clean, stdin=subprocess.DEVNULL,
                                 stdout=out, stderr=err, start_new_session=True)
        workers = set()
        try:
            until = time.monotonic() + 20
            while (port := up.s['ready_port'](up.s['capture'](out))) is None:
                need(child.poll() is None and time.monotonic() < until,
                     'mixed listener not ready: ' + up.s['capture'](err)[-2000:].replace(token, '<token>'))
                time.sleep(.02)

            def call(path, data=None, *, expected=None, authorized=True):
                need(child.poll() is None and (Path('/proc') / str(child.pid) / 'exe').resolve(strict=True)
                     == release / 'proteus', 'one pinned Core no longer owns this listener')
                status, reply = request(port, token if authorized else None, path, data)
                if expected is not None:
                    need(status == expected, f'{path.split("?")[0]} returned {status}, expected {expected}')
                    return reply
                return status, reply

            def resume(label, path, sid, accepted):
                message = {'id': label, 'session_dir': str(path)}
                if sid is not None:
                    message['expected_session_id'] = sid
                code, data = call('/resume', message)
                if not accepted and code != 200:
                    need(denied(code, data), 'stale/unmarked resume did not explicitly refuse')
                    return
                result = exact_ack(code, data, label, accepted=accepted)
                if accepted:
                    need((result.get('session_dir'), result.get('workspace_path')) == (str(path), str(work)),
                         'accepted exact resume normalized or substituted path/workspace')

            def neutral():
                need(call('/bootstrap', expected=200) == {'session_dir': None, 'cwd': str(work)},
                     'bootstrap selected a fallback/draft or the wrong workspace')
                rows = call('/sessions', expected=200)
                ids = [(row['session_dir'], row['session_id']) for row in rows]
                need(len(ids) == len(expected_catalog) and set(ids) == expected_catalog,
                     'stock catalog duplicated, dropped, leaked or fabricated rows')

            call('/bootstrap', expected=401, authorized=False)
            neutral()
            donor_frozen()
            # A published donor cannot be consumed by a cold legacy read before proof.
            for route in ('/conversation', '/history'):
                need(denied(*call(address(route, selected))), 'selected was read before its exact attach')
            nil = '00000000-0000-0000-0000-000000000000'
            resume('selected-as-stock-id', selected, ordinary_id, False)
            resume('stock-as-selected-id', ordinary, selected_id, False)
            resume('no-saved-uuid', selected, None, False)
            resume('nil-saved-uuid', selected, nil, False)
            resume('wrong-raw-alias', f'{selected.parent}/./{selected.name}', selected_id, False)
            donor_frozen()
            need(model_rows(tap) == before_model and e67.snapshot_neighbor(up, ordinary, backend) == base_files,
                 'negative admission changed model journal or ordinary sibling')

            observed_ordinary = None
            for index, (path, sid) in enumerate(order):
                resume(f'attach-{index}', path, sid, True)
                if sid == selected_id:
                    read_exact(call, selected, sid, must_be=lane['visible'], revision=revision)
                else:
                    observed_ordinary = read_exact(call, ordinary, sid, must_be=prior_rows)
                    need(text(observed_ordinary[0]) == f'{backend}-ordinary-neighbor',
                         'ordinary view was silently replaced by the donor')
            need(observed_ordinary is not None, 'ordinary case never observed')
            neutral()
            # Scope watcher only to the donor journal and receiver durable files;
            # lock sidecars/reader diagnostics are not claimed to be zero I/O.
            journal = selected / ('journal.jsonl' if backend == 'jsonl' else 'journal.sqlite')
            with NoWrites((journal, lane['control'], lane['db'],
                           lane['db'].with_name(lane['db'].name + '-wal'))) as watch:
                resume('already-selected-wrong-id', selected, ordinary_id, False)
                resume('selected-alias-wrong-spelling', f'{selected.parent}/./{selected.name}', selected_id, False)
                label = f'e74-refused-{backend}-{int(ordinary_first)}'
                refusal = {'id': label, 'session_dir': str(selected), 'text': label}
                for suffix, path in (('exact', selected), ('old-journal', journal),
                                     ('dot-alias', f'{selected.parent}/./{selected.name}')):
                    candidate = dict(refusal, id=f'{label}-{suffix}', session_dir=str(path))
                    code, reply = call('/send', candidate)
                    why = reply.get('error', '').lower() if isinstance(reply, dict) else ''
                    need(denied(code, reply) and ('read-only' in why or 'read only' in why),
                         'selected Send did not hit the explicit read-only pre-dispatch gate')
                    if code == 200:
                        exact_ack(code, reply, candidate['id'], accepted=False)
                call('/send', refusal, expected=401, authorized=False)
                call('/send-async', refusal, expected=404)
                call('/new-session', {'id': 'no-fallback'}, expected=404)
                call('/resume/stream', {'id': 'no-preview', 'session_dir': str(selected),
                                         'expected_session_id': selected_id}, expected=404)
                for route in ('/events', '/history/page', '/config/local'):
                    call(address(route, selected), expected=404)
                need(watch.untouched(), 'selected refusal wrote a watched donor/receiver file')
            read_exact(call, selected, selected_id, must_be=lane['visible'], revision=revision)
            read_exact(call, ordinary, ordinary_id, must_be=observed_ordinary)
            donor_frozen()
            need(model_rows(tap) == before_model and e67.snapshot_neighbor(up, ordinary, backend) == base_files,
                 'selected refusal reached the model or touched the ordinary journal')

            positive = f'e74-ordinary-{backend}-{int(ordinary_first)}'
            req = {'id': positive, 'session_dir': str(ordinary), 'text': positive}
            send_status, send_reply = call('/send', req)
            # Normal stock StdioOutput::Response permits empty successful output.
            need(send_status == 200 and isinstance(send_reply, dict) and send_reply.get('type') == 'response'
                 and send_reply.get('id') == positive and send_reply.get('ok') is True,
                 'ordinary sibling no longer takes the stock Send path')
            after = read_exact(call, ordinary, ordinary_id)
            up.prior.canned_append(observed_ordinary, after, positive)
            after_model = model_rows(tap)
            model_delta = after_model[len(before_model):]
            need(after_model[:len(before_model)] == before_model and model_delta
                 and any(positive in labels for labels in model_delta)
                 and not any(label.startswith('e74-refused-') for labels in model_delta for label in labels),
                 'IPC tap did not observe genuine stock model call, or observed a selected refused request')
            final_stock, final_kinds = stock_records(ordinary, backend, ordinary_id)
            need(final_stock[:len(base_stock)] == base_stock
                 and {'turn_opened', 'model_request_recorded', 'turn_settled'} <= set(final_kinds[len(base_stock):]),
                 'normal stock journal did not append a genuine turn to its prior literal records')
            control = next(p for p in base_files if p.name.endswith('.storage-control.json'))
            need(not control.exists() or json.loads(control.read_text()).get('ownership') is None,
                 'stock sibling was enlisted into a selected ownership lane')
            donor_frozen()
            neutral()
            workers = up.h.pair(child, release)
            need(workers, 'stock writer is not the hash-pinned physical worker child')
            shutdown_ack = False
            try:
                status, payload = call('/shutdown', {'id': 'finish-this-listener'})
                need(status == 200 and isinstance(payload, dict) and payload.get('type') == 'response'
                     and payload.get('id') is None and payload.get('ok') is True, 'bad shutdown acknowledgement')
                shutdown_ack = True
            except (http.client.RemoteDisconnected, ConnectionResetError):
                pass  # graceful loop shutdown can win the transport race; not an ACK
            need(child.wait(timeout=15) == 0, 'mixed listener failed to exit normally')
            up.d.reap_descendants()
            up.r.reaped(child.pid, *workers)
            donor_frozen()
            need(model_rows(tap) == after_model, 'late forbidden model invocation after response')
            return ({'backend': backend, 'order': 'ordinary-first' if ordinary_first else 'selected-first',
                     'core_pid': child.pid, 'storage_worker_pids': sorted(workers),
                     'selected_confirmed_revision': revision, 'selected_rows': len(lane['visible']),
                     'ordinary_rows': len(after), 'ordinary_model_ipc_calls': len(model_delta),
                     'selected_model_ipc_calls': 0, 'selected_watched_writes': 0,
                     'ordinary_stock_legacy_prefix_unchanged': True,
                     'selected_donor_control_receiver_unchanged': True,
                     'no_signal_shutdown': True, 'shutdown_http_ack': shutdown_ack}, after)
        finally:
            if child.poll() is None:
                up.s['reap_on_error'](child)     # failure-only cleanup, never supplies a pass
                up.d.reap_descendants()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument('--check-inputs', action='store_true')
    choice.add_argument('--disposable-mixed-native', action='store_true')
    parser.add_argument('--core-receipt', type=Path, required=True)
    parser.add_argument('--core-tree', required=True)
    parser.add_argument('--core-archive', type=Path, required=True)
    parser.add_argument('--worker-pin', type=Path, default=BUILD / 'controlled-bench-approved-worker.json')
    parser.add_argument('--descriptor', type=Path, default=BUILD / 'controlled-bench-approved-descriptor.json')
    a = parser.parse_args()
    e67, e66, e65, e63, up = pinned_helpers()
    core = e66.read_receipt(a.core_receipt, a.core_tree, 'proteus',
                            e66.CORE_FEATURES | {'private-neutral-workspace'})
    wr, wa = BASE / 'modules.json', BASE / 'modules.elf.zst'
    need(e66.sha(wr) == WR_SHA and e66.sha(wa) == WA_SHA, 'pinned E66 worker changed')
    worker = e66.read_receipt(wr, WORKER_TREE, e63.WORKER, e66.WORKER_FEATURES)
    need(a.core_archive.is_file() and core['manufacturing_inputs']['worker_input_sha256'] == e66.sha(a.worker_pin)
         and core['manufacturing_inputs']['descriptor_input_sha256'] == e66.sha(a.descriptor)
         and json.loads(a.worker_pin.read_text()) == {'role': e63.WORKER, 'sha256': worker['sha256'],
                                                     'bytes': worker['bytes']}, 'binary and manufacturing input mismatch')
    descriptor = json.loads(a.descriptor.read_text())
    need(set(descriptor) == {'component_id', 'component'} and descriptor['component_id'] == 'e2d56-storage',
         'not the existing approved seed storage component')
    seed, seed_archives = [], []
    for label, binary, tree, digest in e66.SEED_BUILDS:
        note = e66.SEED / (label + '.json')
        need(e66.sha(note) == digest, 'E65 seed receipt changed')
        seed.append(e63.build(up, note, binary, tree))
        seed_archives.append(e66.SEED / (label + '.elf.zst'))
    reference = up.h.pinned(ROOT, *up.h.REFERENCE)
    if a.check_inputs:
        print(json.dumps({'input_metadata_checked': True, 'core': core['sha256'],
                          'worker': worker['sha256'], 'native_run': False}))
        return

    need(os.path.samefile('/proc/self/fd/9', ROOT / 'native.lock'), 'missing exclusive shared stand lock')
    def floor(extra):
        need(shutil.disk_usage(ROOT).free > e63.FLOOR
             and shutil.disk_usage('/tmp').free > e63.FLOOR + HEAP_ALLOWANCE + extra, '2 GiB stand floor')
    floor(max(sum(x['bytes'] for x in seed), core['bytes'] + worker['bytes']))
    results = []
    old_umask = os.umask(0o077)
    try:
        up.d.own_descendants()
        with e66.isolated_root() as root:
            home = root / 'runtime'
            (home / 'state/session-cutover-v1').mkdir(parents=True)
            relay, tap = install_relay(root, reference, up.h.REFERENCE[1])
            old = e66.install_pair(e63, up, home, '20261207T120000Z-1', seed, seed_archives)
            lanes = [e65.prepare_history(e63, up, root, old, backend, relay) for backend in ('jsonl', 'sqlite')]
            for lane in lanes:
                lane['publication'] = lane['leaf'] / 'custody/prepared-selection-v1.json'
                lane['publication_sha'] = e66.sha(lane['publication'])
                e67.prepare_neighbor(e66, up, old, lane)
                actual = json.loads(lane['group'][1].read_text())
                need(actual['components'][descriptor['component_id']] == descriptor['component'],
                     'compiled worker descriptor is not the seeded stock storage component')
            need(model_rows(tap), 'no independent model IPC observation even in positive seed control')
            custody = {lane['leaf'].name for lane in lanes}
            need(len(custody) == 2, 'distinct donor custody not produced')
            up.d.reap_descendants()
            shutil.rmtree(old)  # only this run's expendable seed release
            floor(core['bytes'] + worker['bytes'])
            release = e66.install_pair(e63, up, home, '20261207T120100Z-2', [core, worker], [a.core_archive, wa])
            for lane in lanes:
                lane['custody_entries'] = custody
                ordinary_history = None
                for first in (True, False):
                    receipt, ordinary_history = exercise(e67, e65, e63, up, release, lane, tap, first, ordinary_history)
                    results.append(receipt)
                    print(json.dumps(receipt, sort_keys=True), flush=True)
    finally:
        os.umask(old_umask)
    need(len({r['core_pid'] for r in results}) == len(results) == 4, 'four fresh mixed listeners required')
    print(json.dumps({'finished': 4, 'core': core['sha256'], 'worker': worker['sha256'],
                      'cases': results, 'desktop_tested': False, 'installer_quiescent': True}, sort_keys=True))


if __name__ == '__main__':
    main()

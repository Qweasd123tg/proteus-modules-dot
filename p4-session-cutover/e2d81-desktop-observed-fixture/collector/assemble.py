"""Bridge E81 diagnostic frames and external observations into E80's strict verifier input."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'pr11e2e80-fixture'))
from accept import complete, receipt_check
from physical import dig, need, read_physical, synthetic_root

PREFIX = b'PROTEUS_E81_OBSERVATION '
LINE_LIMIT = 4096
TOTAL_LIMIT = 512 << 10
COUNT_LIMIT = 64
HOST_LIMIT = 8 << 20
APP_FIELDS = {
    'trace_started':'fixture_manifest_sha256 logical_window pass',
    'trace_finished':'',
    'spawn':'helper_pid',
    'listener_ready':'helper_pid origin',
    'resume_request':'origin method path authorized body',
    'resume_ack':'origin status reply',
    'conversation_request':'origin method path authorized query',
    'conversation_ack':'origin status schema_version projection harness session_id source_revision conversation_revision canonical_rows_sha256',
    'rendered_projection':'logical_window session_id revision rows canonical_rows_sha256',
    'ui_submit':'logical_window session_id revision text',
    'send_request':'origin method path authorized body',
    'send_ack':'origin status reply',
    'close':'logical_window',
    'shutdown_request':'helper_pid origin method path authorized body',
    'shutdown_ack':'helper_pid origin status reply',
    'tree_reaped':'helper_pid helper_exit_status last_helper_frame wait_echild shutdown_ack',
}
WRAP_FIELDS = set('version sequence monotonic_ns kind payload'.split())
APP_PRE = ['spawn','listener_ready','resume_request','resume_ack','conversation_request',
           'conversation_ack','rendered_projection']
APP_WRITE = ['ui_submit','send_request','send_ack',*APP_PRE[2:]]
APP_END = ['close','shutdown_request','shutdown_ack','tree_reaped']
SPAWN = '''desktop helper core desktop_physical_exe helper_physical_exe core_physical_exe
           desktop_argv_tail helper_argv_tail core_argv_redacted core_sha256 worker_sha256
           inherited_preferred_session scope monotonic_ns'''
REAP = '''helper core scope_id core_exit_status helper_exit_status wait_echild last_helper_frame
          supervisor_waited_original_child normal_stop_without_signal pilot_lock_reacquired_after_reap
          no_live_descendants monotonic_ns'''


def exact(obj, keys):
    need(isinstance(obj, dict) and set(obj) == set(keys.split()), 'unexpected fields or missing witness')
    return obj


def no_number(_):
    raise RuntimeError('non-integral or nonfinite diagnostic number')


def object_pairs(items):
    value = {}
    for k, v in items:
        need(k not in value, 'duplicate diagnostic field')
        value[k] = v
    return value


def strict_json(raw):
    try:
        doc = json.loads(raw.decode('utf-8', errors='strict'), object_pairs_hook=object_pairs,
                         parse_float=no_number, parse_constant=no_number)
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise RuntimeError('malformed bounded UTF-8 diagnostic JSON') from exc
    pending = [(doc, 0)]
    while pending:
        node, depth = pending.pop()
        need(depth <= 48, 'diagnostic payload nesting exceeds limit')
        if isinstance(node, dict):
            pending.extend((c, depth+1) for c in node.keys())
            pending.extend((c, depth+1) for c in node.values())
        elif isinstance(node, list):
            pending.extend((c, depth+1) for c in node)
        elif isinstance(node, str):
            need(not any(0xd800 <= ord(c) <= 0xdfff for c in node), 'invalid Unicode surrogate')
    return doc


def limited(path, limit):
    need(path.is_absolute() and path.resolve(strict=True) == path, 'trace must be an exact absolute non-symlink file')
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as src:
        meta = os.fstat(src.fileno())
        need(stat.S_ISREG(meta.st_mode) and meta.st_uid == os.geteuid() and meta.st_mode & 0o077 == 0,
             'trace must be a private owned regular file')
        raw = src.read(limit+1)
    need(len(raw) <= limit and bool(raw), 'trace is empty or exceeds cap')
    return raw


def parse_app(data):
    need(0 < len(data) <= TOTAL_LIMIT and data.endswith(b'\n'), 'oversized, empty, or truncated app capture')
    lines = data[:-1].split(b'\n')
    need(len(lines) <= COUNT_LIMIT, 'too many app frames')
    result = []
    before = 0
    for sequence, line in enumerate(lines, 1):
        need(line.startswith(PREFIX) and len(line)+1 <= LINE_LIMIT and b'\r' not in line,
             'bad E81 diagnostics framing')
        event = strict_json(line[len(PREFIX):])
        need(isinstance(event, dict) and set(event) == WRAP_FIELDS
             and type(event['version']) is int and event['version'] == 1
             and type(event['sequence']) is int and event['sequence'] == sequence
             and type(event['monotonic_ns']) is int and before < event['monotonic_ns'] <= (1 << 64) - 1,
             'missing, reordered, or invalid diagnostic frame')
        before = event['monotonic_ns']
        kind = event['kind']
        need(isinstance(kind, str) and kind in APP_FIELDS, 'unexpected/failed fixture event')
        payload = exact(event['payload'], APP_FIELDS[kind])
        if 'origin' in payload:
            origin = payload['origin']
            need(isinstance(origin, str) and re.fullmatch(r'http://127\.0\.0\.1:[1-9][0-9]{0,4}', origin)
                 and int(origin.rsplit(':',1)[1]) <= 65535, 'not canonical isolated loopback')
        result.append(event)
    return result


def read_app(path):
    return parse_app(limited(path, TOTAL_LIMIT))


def pin_text(s):
    value = s.encode('utf-8')
    return {'text_utf8_len':len(value), 'text_sha256':hashlib.sha256(value).hexdigest()}


def pin_rows(records):
    return hashlib.sha256(json.dumps(records, sort_keys=True, separators=(',',':'),
                                     ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def visible(records):
    need(isinstance(records, list) and 1 <= len(records) <= 16, 'not the bounded paired conversation')
    result = []
    for row in records:
        role = row['role']
        parts = row['parts']
        need(role in ('User','Assistant') and 1 <= len(parts) <= 16, 'unexpected synthetic row role/parts')
        payload = []
        ids = []
        for p in parts:
            need(p['scope'] == 'conversation' and set(p['payload']) == {'Text'}, 'not visible synthetic text')
            text = p['payload']['Text']['text']
            need(isinstance(text, str), 'typed text required')
            payload.append(text)
            ids.append(p['part_id'])
        result.append({'id':row['id'], 'role':role.lower(), 'part_ids':ids, **pin_text('\n'.join(payload))})
    return result


def routing(f):
    return {'kind':f['kind'], 'monotonic_ns':f['monotonic_ns'], **f['payload']}


def read_receipt(frame, fields):
    result = exact(frame['payload']['reply'], fields)
    need(result['type'] == 'response' and result['ok'] is True, 'missing exact normal ACK')
    return result


def synth_view(frame, rows, sid, rev):
    """Recover exact typed rows only after their complete canonical digest matches."""
    f = routing(frame)
    need(f['projection'] == 'conversation' and f['harness'] == 'proteus'
         and f['schema_version'] == 1 and f['session_id'] == sid
         and f['source_revision'] == f['conversation_revision'] == rev
         and f['canonical_rows_sha256'] == pin_rows(rows), 'actual typed HTTP snapshot was not witnessed')
    return {k:f[k] for k in ('kind','monotonic_ns','origin','status')} | {
        'body': {'schema_version':f['schema_version'],'projection':f['projection'],
                 'source':{'harness':f['harness'],'session_id':sid,'revision':rev},
                 'conversation':{'revision':rev,'messages':rows}}}


def rendered(frame, rows, window, sid, rev):
    f = frame['payload']
    need(f['logical_window'] == window and f['session_id'] == sid and f['revision'] == rev
         and f['rows'] == visible(rows) and f['canonical_rows_sha256'] == pin_rows(rows), 'GPUI render did not produce the independently confirmed rows')
    return {'kind':'mounted','monotonic_ns':frame['monotonic_ns'],
            'actual_history':rows,'actual_uuid':sid,'actual_revision':rev}


def joined(stream, host, manifest, staged, settled, *, armed):
    fields = 'boot_id fixture_manifest_sha256 after_previous_reaped spawn listener_origin reap process_exit'
    exact(host, fields)
    s, r, x = (exact(host[k], fields) for k, fields in [('spawn',SPAWN),('reap',REAP),
                                                         ('process_exit','desktop status monotonic_ns')])
    expected = ['trace_started'] + APP_PRE + (APP_WRITE if armed else []) + APP_END + ['trace_finished']
    need([f['kind'] for f in stream] == expected, 'incomplete/duplicated fixture path')
    start, ps, ready, *tail = stream[:-1]
    sid, window = staged['selected']['uuid'], manifest['logical_window']
    need(start['payload'] == {'fixture_manifest_sha256':staged['manifest_sha256'],'logical_window':window,
                              'pass':'write_once' if armed else 'confirm_only'}
         and host['fixture_manifest_sha256'] == staged['manifest_sha256']
         and stream[-1]['monotonic_ns'] < x['monotonic_ns'], 'not the same scoped trace lifetime')
    original, next_rows = staged['selected_history'], settled['data']['rows']
    rev = staged['revision']
    helper_pid = s['helper']['pid']
    need(ps['payload']['helper_pid'] == ready['payload']['helper_pid'] == helper_pid
         and ready['payload']['origin'] == host['listener_origin']
         and ps['monotonic_ns'] <= s['monotonic_ns'] < tail[-4]['monotonic_ns'],
         'listener or native identity was not independently witnessed before readiness')
    # Never recover command lines, waits, statuses, inodes or lock observations from plan.
    events = [{'kind':'spawn',**s,'monotonic_ns':ps['monotonic_ns']}, {'kind':'listener_ready','monotonic_ns':ready['monotonic_ns'],
                                    'core':s['core'],'origin':host['listener_origin']}]

    def mount(frames, rows, revision):
        req,replied,get,snapshot,draw = frames
        read_receipt(replied,'type id ok output error')
        exact(replied['payload']['reply']['output'],'session_dir workspace_path')
        return [routing(req),routing(replied),routing(get),
                synth_view(snapshot, rows, sid, revision),rendered(draw,rows,window,sid,revision)]

    events += mount(tail[:5],original if armed else next_rows,rev if armed else rev+1)
    if armed:
        click, send, returned = tail[5:8]
        v = click['payload']
        need(v['logical_window'] == window and v['session_id'] == sid and v['revision'] == rev,
             'submit did not belong to the fixed mounted selection')
        events.append({'kind':'ui_submit','monotonic_ns':click['monotonic_ns'],'desktop':s['desktop'],
                       'actual_uuid':sid,'text':v['text']})
        events.append(routing(send))
        reply = read_receipt(returned,'type id ok output error')
        # User and assistant turns are validated against physical storage by
        # E80. Here even the ACK text must match its independent exact digest.
        need(len(next_rows) == len(original)+2, 'missing physically confirmed appended rows')
        actual = ''.join(p['payload']['Text']['text'] for p in next_rows[-1]['parts'])
        need(reply['output'] == pin_text(actual), 'actual send ACK text digest differs')
        events.append({**routing(returned),'reply':{**reply,'output':{'text':actual}}})
        events += mount(tail[8:13],next_rows,rev+1)
    close, request, ack, drained = tail[-4:]
    need(close['payload']['logical_window'] == window, 'close was for another window')
    events.append({'kind':'close','desktop':s['desktop'],'monotonic_ns':close['monotonic_ns']})
    for f in (request, ack):
        p = routing(f)
        need(p.pop('helper_pid') == helper_pid, 'shutdown belonged to another paired owner')
        if f['kind'] == 'shutdown_request':
            need(p['body'] == {}, 'not the original closed shutdown command')
        events.append(p)
    acked = ack['payload']['reply']
    need(isinstance(acked,dict) and set(acked) <= {'type','id','ok','error'} and
         acked.get('type') == 'response' and acked.get('ok') is True
         and acked.get('id') is None and acked.get('error') is None, 'missing normal shutdown ACK')
    d = drained['payload']
    need(d['helper_pid'] == helper_pid and d['shutdown_ack'] is True
         and d['wait_echild'] is True and d['last_helper_frame'] == r['last_helper_frame'] == 'C'
         and d['helper_exit_status'] == r['helper_exit_status'] == 0
         and drained['monotonic_ns'] <= r['monotonic_ns'] < x['monotonic_ns'],
         'missing independent tree-reap/lock and subsequent Desktop exit')
    events += [{'kind':'tree_reaped',**r}, {'kind':'process_exit',**x}]
    return {'boot_id':host['boot_id'],'fixture_manifest_sha256':host['fixture_manifest_sha256'],
            'after_previous_reaped':host['after_previous_reaped'],'ordered':events,
            'desktop_routes':[e['path'] for e in events if e['kind'] in ('resume_request','conversation_request','send_request')],
            'supervisor_routes':[events[-4]['path']]}


def assemble(root, desktop, staged, manifest, captures, host, physical):
    exact(host,'runs before_disk after_warm_disk after_cold_disk')
    warm,cold = host['runs']
    built = {'runs':[joined(stream, run, manifest, staged, host['after_warm_disk'], armed=armed)
                    for stream, run, armed in zip(captures,(warm,cold),(True,False),strict=True)],
             **{k:host[k] for k in ('before_disk','after_warm_disk','after_cold_disk')}}
    complete(root,desktop,staged,manifest,built)
    receipt_check(built,staged,physical)
    return built


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('root','desktop','warm-app','cold-app','external'):
        parser.add_argument('--'+arg, required=True, type=Path)
    a = parser.parse_args()
    synthetic_root(a.root)
    manifest_path = a.root/'manifest.json'
    staged = strict_json(limited(a.root/'stage-observations.json',HOST_LIMIT))
    manifest = strict_json(limited(manifest_path,64<<10))
    need(dig(manifest_path) == staged['manifest_sha256'], 'fixture manifest no longer matches stage')
    need(a.desktop.is_file() and a.desktop.resolve(strict=True) == a.desktop,'wrong exact Desktop path')
    captures = [read_app(a.warm_app),read_app(a.cold_app)]
    host = strict_json(limited(a.external,HOST_LIMIT))
    # Receiver/body and receipts are independently rechecked now. Source app
    # frames never grant authority to write or populate absent kernel records.
    physical = read_physical(a.root,staged,manifest,advance=1)
    result = assemble(a.root,a.desktop,staged,manifest,captures,host,physical)
    print(json.dumps(result,separators=(',',':'),ensure_ascii=False))


if __name__ == '__main__':
    main()

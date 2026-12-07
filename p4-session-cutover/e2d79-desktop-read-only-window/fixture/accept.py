"""Strict read-only E79 launch plan / independent observation checker. Never launches any executable."""
import argparse
import json
import sys
from pathlib import Path
from uuid import UUID

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'pr11e2e78-desktop-oracle'))
from stage_fixture import expected_paths, need
from verify import check_disk, check_observations, plan


def pid_identity(value):
    need(isinstance(value, dict) and set(value) == {'pid', 'start_ticks'}
         and all(type(n) is int and n > 0 for n in value.values()), 'missing kernel process identity')
    return value['pid'], value['start_ticks']


def checked(root, desktop, staged, manifest, runs):
    core, _, profile, workspace = expected_paths(root, manifest['backend'], manifest['release_stamp'])
    need('write_target' not in manifest and len(runs) == 2, 'not the unarmed two-start fixture')
    alias, sid = staged['selected']['dir'], staged['selected']['uuid']
    projected, all_processes, last_ns, boot = [], set(), -1, None
    for run in runs:
        boot_id = UUID(run['boot_id'])
        need(boot_id.int and str(boot_id) == run['boot_id'] and (boot is None or boot == boot_id),
             'need one kernel boot for ordered process and monotonic evidence')
        boot = boot_id
        e = run['ordered']
        need([x['kind'] for x in e] == [
            'spawn','listener_ready','resume_request','resume_ack','conversation_request','conversation_ack',
            'mounted','close','shutdown_request','shutdown_ack','tree_reaped','process_exit'], 'wrong observed ordering')
        for event in e:
            ns = event['monotonic_ns']
            need(type(ns) is int and ns > last_ns, 'missing or unordered independent monotonic events')
            last_ns = ns
        s, ready, req, ack, get, view, mount, _, stop, stopped, reap, _ = e
        proc = [pid_identity(s[k]) for k in ('desktop','helper','core')]
        need(not all_processes.intersection(proc) and len({p for p,_ in proc}) == 3,
             'reused live or cold process identity')
        all_processes.update(proc)
        need(s['desktop_physical_exe'] == s['helper_physical_exe'] == str(desktop)
             and s['core_physical_exe'] == str(core), 'different installed executable')
        need(s['helper_argv_tail'] == ['--internal-owned-paired-supervisor',
                                      '--internal-synthetic-paired-startup', str(root)]
             and s['scope']['kind'] == 'dedicated-subreaper' and reap['helper'] == s['helper'],
             'wrong helper launch/scope')
        need(s['core_argv_redacted'][1:] == [
            '--config', str(profile), '--cwd', str(workspace), '--workspace-only',
            '--workspace-confirmed-reads', 'server', 'http', '--host', '127.0.0.1',
            '--port', '0', '--token', '<redacted>', '--ready-stdout'], 'wrong Core command')
        # One authenticated round trip to each endpoint, same origin. Query is
        # captured as a decoded ordered list so additional/repeated keys cannot hide.
        origin = ready['origin']
        need(run['desktop_routes'] == ['/resume','/conversation']
             and all(x['origin'] == origin for x in (req,ack,get,view))
             and get['method'] == 'GET' and get['path'] == '/conversation'
             and get['query'] == [['session_dir', alias]] and get['authorized'] is True
             and view['status'] == 200, 'missing/extra/cross-origin projection request')
        dto = view['body']
        need(dto['projection'] == 'conversation' and type(dto['schema_version']) is int and dto['schema_version'] == 1
             and dto['source']['harness'] == 'proteus' and dto['source']['session_id'] == sid
             and dto['source']['revision'] == dto['conversation']['revision'] == staged['revision']
             and dto['conversation']['messages'] == staged['selected_history'] == mount['actual_history'],
             'GET was not the originally staged conversation')
        # /shutdown is the supervisor's own authenticated route, not a third
        # history/view request. A drained failure is enough to release custody,
        # not enough to report normal close of this fixture.
        cmd = stopped['reply']
        need(run['supervisor_routes'] == ['/shutdown']
             and stop['method'] == 'POST' and stop['path'] == '/shutdown' and stop['authorized'] is True
             and stop['origin'] == stopped['origin'] == origin and stopped['status'] == 200
             and cmd['type'] == 'response' and cmd.get('id') is None and cmd['ok'] is True
             and cmd.get('error') is None and reap['last_helper_frame'] == 'C'
             and type(reap['helper_exit_status']) is int and reap['helper_exit_status'] == 0
             and type(reap['core_exit_status']) is int and reap['core_exit_status'] == 0,
             'no verified normal shutdown; drained or lost ack is not success')
        projected.append({**run, 'ordered': e[:4] + e[6:8] + e[10:]})
    return check_observations(staged, manifest, projected)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ('root','desktop','desktop-receipt'):
        p.add_argument('--' + arg, type=Path, required=True)
    p.add_argument('--source-tree', required=True)
    p.add_argument('--wayland-socket', required=True)
    p.add_argument('--observed', type=Path)
    a = p.parse_args()
    read = lambda path: json.loads(path.read_text())
    launch = plan(a.root, a.desktop, read(a.desktop_receipt), a.source_tree, wayland_socket=a.wayland_socket)
    manifest = read(a.root / 'manifest.json')
    need('write_target' not in manifest, 'use a newly staged confirm-only fixture')
    if a.observed is None:
        print(json.dumps(launch))
        return
    staged = read(a.root / 'stage-observations.json')
    summary = checked(a.root, a.desktop, staged, manifest, read(a.observed))
    check_disk(a.root, manifest, staged)
    print(json.dumps({**summary, 'protected_disk_verified': True, 'matched_projection_gets': 2}))


if __name__ == '__main__':
    main()

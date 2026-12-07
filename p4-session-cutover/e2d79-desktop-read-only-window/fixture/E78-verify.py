"""Produce isolated Desktop launch argv; verify independent two-start/close observations.

This neither launches Desktop nor invents native events. Observer JSON is
external kernel/HTTP/UI evidence, not a proposed production API.
"""
import argparse
import json
import os
from pathlib import Path
import re
import stat
import sys

from stage_fixture import (DATA_HOME, E77, RUNNER_SHA, APP, expected_paths, dig, fake_profile, need,
                           receiver_fingerprint, require_loopback_only, synthetic_root)

BASE = 'abde6bcbc3b0ddb5d4cf160bb256d88ccd18db10'
NO_FALLBACK = {'/resume/stream', '/history/cached-tail', '/new-session', '/request', '/send', '/send-async'}


def plan(root, desktop, receipt, tree, *, wayland_socket=None):
    synthetic_root(root)
    require_loopback_only()
    need(re.fullmatch(r'[0-9a-f]{40}', tree) and desktop.resolve(strict=True) == desktop
         and desktop.is_file() and os.access(desktop, os.X_OK), 'invalid exact Desktop candidate')
    manifest_path = root / 'manifest.json'
    artifact_pin = dig(manifest_path)
    need(receipt == {'base_commit': BASE, 'source_tree': tree, 'desktop_sha256': dig(desktop),
                     'fixture_manifest_sha256': artifact_pin}, 'Desktop build receipt is not bound to this fixture/tree/ELF')
    manifest = json.loads(manifest_path.read_text())
    core, worker, profile, _ = expected_paths(root, manifest['backend'], manifest['release_stamp'])
    need(all(p.resolve(strict=True) == p for p in (core, worker, profile, manifest_path)),
         'synthetic pins are not on their original canonical paths')
    fake_profile(profile, manifest['backend'], root / 'e76-probe-model')
    staged = json.loads((root / 'stage-observations.json').read_text())
    need(staged['manifest_sha256'] == artifact_pin and staged['core_sha256'] == manifest['core_sha256'] == dig(core)
         and staged['worker_sha256'] == dig(worker) and manifest['profile_sha256'] == dig(profile),
         'staged artifacts/profile/manifest changed')
    for label, name in DATA_HOME.items():
        p = root / name
        need(p.is_dir() and p.resolve(strict=True) == p and p.stat().st_uid == os.geteuid()
             and stat.S_IMODE(p.stat().st_mode) == 0o700, f'isolation directory {label} changed')
    # A separately owned disposable compositor may be started manually. Its
    # socket must be under this XDG_RUNTIME_DIR if using Wayland. Never import
    # a real host DISPLAY, D-Bus, SSH agent, proxy credential or PROTEUS_* env.
    env = {label: str(root / name) for label, name in DATA_HOME.items()}
    env.update(PATH=f'{core.parent}/bin:/usr/bin:/bin', LANG='C', PROTEUS_STARTUP_TRACE='1')
    if wayland_socket is not None:
        need(re.fullmatch(r'[A-Za-z0-9_.-]{1,63}', wayland_socket) and wayland_socket not in ('.', '..'),
             'expected private Wayland socket basename')
        path = root / 'xdg-runtime' / wayland_socket
        meta = path.lstat()
        need(path.resolve(strict=True) == path and stat.S_ISSOCK(meta.st_mode) and meta.st_uid == os.geteuid(),
             'Wayland socket is not native and local to this isolated fixture')
        env['WAYLAND_DISPLAY'] = wayland_socket
    return {'argv': [str(desktop), '--internal-synthetic-paired-startup', str(root)],
            'env_allowlist': env, 'fixture_manifest_sha256': artifact_pin,
            'use_confirm_only_twice': True, 'desktop_launched': False}


def verified_case(staged, manifest, run):
    path, sid = staged['selected']['dir'], staged['selected']['uuid']
    events = run['ordered']
    need([e['kind'] for e in events] == ['spawn', 'listener_ready', 'resume_request', 'resume_ack',
                                         'mounted', 'close', 'tree_reaped', 'process_exit'],
         'startup/ack/mount/close/reap were not observed in order')
    spawn, ready, request, ack, mount, close, reap, exit_ = events
    need(spawn['core_sha256'] == staged['core_sha256'] and spawn['worker_sha256'] == staged['worker_sha256']
         and run['fixture_manifest_sha256'] == staged['manifest_sha256'], 'wrong physical pair or restore manifest')
    argv = spawn['core_argv_redacted']
    need(argv.count('--workspace-only') == argv.count('--workspace-confirmed-reads') == 1
         and argv[argv.index('--config')+1] == staged['profile']
         and argv[argv.index('--cwd')+1] == staged['workspace']
         and argv[argv.index('--host')+1] == '127.0.0.1'
         and argv[argv.index('--port')+1] == '0'
         and argv[argv.index('--token')+1] == '<redacted>'
         and not set(argv).intersection({'--resume-session', '--new-session', '--workspace-confirmed-text-once',
                                         '--workspace-confirmed-text-uuid', '--origin'})
         and not spawn['inherited_preferred_session'], 'native confirm-only argv launched a fallback/unsafe lane')
    need(ready['core'] == spawn['core']
         and re.fullmatch(r'http://127\.0\.0\.1:[1-9][0-9]{0,4}', ready['origin'])
         and int(ready['origin'].rsplit(':', 1)[1]) <= 65535, 'bad authenticated local readiness witness')
    need(request['method'] == 'POST' and request['path'] == '/resume' and request['authorized'] is True
         and request['body'] == {'id': request['body'].get('id'), 'session_dir': path,
                                  'expected_session_id': sid}
         and isinstance(request['body']['id'], str) and request['body']['id'], 'not the one original exact Resume')
    need(ack['status'] == 200 and ack['reply']['type'] == 'response' and ack['reply']['ok'] is True
         and ack['reply']['id'] == request['body']['id'] and ack['reply'].get('error') is None
         and ack['reply']['output']['session_dir'] == path
         and ack['reply']['output']['workspace_path'] == staged['workspace'], 'not the same exact resolved ACK')
    need(mount['actual_uuid'] == sid and mount['actual_history'] == staged['selected_history']
         and mount['actual_revision'] == staged['revision'], 'mounted data differs from verified receiver')
    need(run['desktop_routes'].count('/resume') == 1 and not NO_FALLBACK.intersection(run['desktop_routes']),
         'Desktop retried/wrote/launched a legacy fallback in confirm-only mode')
    scope = spawn['scope']
    scoped = reap['scope_id'] == scope['id'] and scope['owned_before_spawn'] is True
    if scope['kind'] == 'cgroup-v2':
        scoped = scoped and reap['populated'] == 0
    elif scope['kind'] == 'dedicated-subreaper':
        scoped = scoped and scope['no_unrelated_children'] is True and reap['wait_echild'] is True
    else:
        scoped = False
    need(close['desktop'] == spawn['desktop'] and reap['core'] == spawn['core']
         and exit_['desktop'] == spawn['desktop'] and exit_['status'] == 0
         and reap['supervisor_waited_original_child'] and reap['normal_stop_without_signal']
         and scoped
         and reap['pilot_lock_reacquired_after_reap'] and reap['no_live_descendants'],
         'close did not prove actual scoped exit before pilot custody was available')
    need(run['model_calls_after'] == run['model_calls_before'] == staged['model_seed_count']
         and run['protected_durable_state_before'] == run['protected_durable_state_after']
         and run['prefs_unchanged'] and run['checkpoint_unchanged'],
         'confirm-only launched model or changed protected storage/preferences')
    return spawn['desktop'], spawn['core']


def check_observations(staged, manifest, runs):
    need(len(runs) == 2 and runs[1]['after_previous_reaped'] is True, 'require two sequential closed native runs')
    first, cold = [verified_case(staged, manifest, run) for run in runs]
    need(first[0] != cold[0] and first[1] != cold[1], 'cold start reused prior Desktop or Core process identity')
    # `gui_frame_observed` may be true only for a captured genuine compositor
    # frame; proof of a native branch and its own private render model is lower.
    return {'evidence_checked': 2, 'confirm_only': True, 'cold_exact_uuid': True,
            'gui_frames_in_both': all(run.get('gui_frame_observed') is True for run in runs),
            'write_once_claimed': False, 'authorizes_default_behavior': False}


def check_disk(root, manifest, staged):
    # Independently read after observed old process and its tree have exited;
    # this is not a new Core nor derived from HTTP output.
    need(dig(E77 / 'runner.py') == RUNNER_SHA, 'independent reader helper changed')
    sys.path.insert(0, str(E77))
    from runner import helpers, model_rows
    _, _, _, e63, up = helpers()
    for path, expected in staged['immutable_paths'].items():
        path = Path(path)
        need(path.is_absolute() and root in path.parents, 'protected path escapes the disposable bench')
        need((dig(path) if path.is_file() else None) == expected, 'protected donor/sibling/custody bytes changed')
    target = staged['receiver']
    control, receiver, tap = map(Path, (target['control'], target['root'], staged['model_tap']))
    need(all(root in path.parents and path.resolve(strict=True) == path for path in (control, receiver, tap)),
         'receiver/tap not the sealed fixture paths')
    now = e63.durable(up, control, receiver, staged['selected']['uuid'], target['seq'])
    need(receiver_fingerprint(now) == target['fingerprint'] and len(model_rows(tap)) == staged['model_seed_count'],
         'confirmed read changed receiver or invoked model')
    app = root / 'xdg-config' / APP
    ckpt = app / f'restore-pilot-{manifest["logical_window"]}/admitted-window-v3.json'
    need(dig(app / 'preferences.json') == staged['prefs_sha256'] and dig(ckpt) == staged['checkpoint_sha256'],
         'confirm-only changed prefs or ready checkpoint bytes')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--desktop', type=Path, required=True)
    parser.add_argument('--desktop-receipt', type=Path, required=True)
    parser.add_argument('--source-tree', required=True)
    parser.add_argument('--wayland-socket')
    parser.add_argument('--observed', type=Path)
    args = parser.parse_args()
    summary = plan(args.root, args.desktop, json.loads(args.desktop_receipt.read_text()), args.source_tree,
                   wayland_socket=args.wayland_socket)
    if args.observed:
        staged = json.loads((args.root / 'stage-observations.json').read_text())
        manifest = json.loads((args.root / 'manifest.json').read_text())
        summary = check_observations(staged, manifest, json.loads(args.observed.read_text()))
        check_disk(args.root, manifest, staged)
        summary['independently_verified_donor_receiver_and_sidecar_bytes'] = True
    print(json.dumps(summary, sort_keys=True))


if __name__ == '__main__':
    main()

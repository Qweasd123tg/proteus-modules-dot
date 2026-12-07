"""Prepare one authentic E65/E77 synthetic donor in place. No Desktop launch."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import socket
import stat
import sys
from uuid import UUID, uuid4

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
RECOVERY = HERE.parent
E77 = RECOVERY / 'pr11e2e77-runner'
RUNNER_SHA = '78e20a0dec9e57a6c60736fc25c87600c3dca342803a3620e00a2b404e6c52e3'
APP = 'dev.proteus.native'
BOOTSTRAP_RELEASE = '20261207T140000Z-1'
PAIRED_RELEASE = '20261207T140100Z-2'
DATA_HOME = dict(HOME='home', XDG_CONFIG_HOME='xdg-config', XDG_CACHE_HOME='xdg-cache',
                 XDG_STATE_HOME='xdg-state', XDG_DATA_HOME='xdg-data', XDG_RUNTIME_DIR='xdg-runtime',
                 TMPDIR='tmp')


def need(ok, why):
    if not ok:
        raise RuntimeError(why)


def uuid(value):
    parsed = UUID(value)
    need(parsed.int != 0 and str(parsed) == value, 'expected complete literal UUID')
    return value


def bytes_of(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':')).encode() + b'\n'


def dig(path):
    with Path(path).open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest()


def receiver_fingerprint(snapshot):
    # Literal immutable bytes, not app-visible history or an echoed hash.
    # E63 has independently checked the physical row/receipt digests first.
    def raw(value):
        if isinstance(value, bytes):
            return {'literal': value.hex()}
        raise TypeError(f'unexpected snapshot value {type(value).__name__}')
    data = json.dumps(snapshot, sort_keys=True, ensure_ascii=False, separators=(',', ':'), default=raw).encode()
    return hashlib.sha256(data).hexdigest()


def synthetic_root(path, *, empty=False):
    need(path.parent == Path('/tmp') and re.fullmatch(r'proteus-e2d56-[A-Za-z0-9]{8,32}', path.name)
         and path.resolve(strict=True) == path and path.is_dir(), 'not the original canonical E65 fixture root')
    meta = path.stat()
    need(meta.st_uid == os.geteuid() and stat.S_IMODE(meta.st_mode) == 0o700,
         'fixture must be owned by this operator and private')
    need(not empty or not any(path.iterdir()), 'staging requires a brand-new empty fixture root')


def require_loopback_only():
    # Verify a pre-existing isolated VM/namespace. Never change networking
    # from this tool or accept the user's real compositor/IPC namespace.
    need({name for _, name in socket.if_nameindex()} == {'lo'}, 'isolated namespace must have only loopback')
    with Path('/proc/net/route').open() as route:
        entries = route.read().splitlines()[1:]
    need(all(line.split()[0] == 'lo' for line in entries if line.strip()), 'non-loopback IPv4 route')


def expected_paths(root, backend, stamp):
    need(backend in ('jsonl', 'sqlite') and re.fullmatch(r'[0-9]{8}T[0-9]{6}Z-[1-9][0-9]{0,9}', stamp),
         'not the exact E65 storage backend/release shape')
    release = root / 'runtime/releases' / stamp
    return release / 'proteus', release / 'bin/proteus-session-storage-module', root / backend / 'config/profile.json', root / backend / 'workspace'


def build_manifest(root, backend, stamp, core_sha, profile_sha, window, *, write=None):
    expected_paths(root, backend, stamp)
    need(all(re.fullmatch(r'[0-9a-f]{64}', pin) for pin in (core_sha, profile_sha)), 'malformed digest')
    manifest = {'version': 1, 'backend': backend, 'release_stamp': stamp, 'logical_window': uuid(window),
                'core_sha256': core_sha, 'profile_sha256': profile_sha}
    if write is not None:
        path, sid = write
        prefix = root / backend / 'config/sessions'
        need(path.is_absolute() and prefix in path.parents and path == path.resolve(strict=True) and path.is_dir(),
             'synthetic write target is not a real canonical same-backend seed slot')
        manifest['write_target'] = {'alias_relative': str(path.relative_to(root)), 'session_id': uuid(sid)}
    return manifest


def seed_preferences(root, backend, stamp, alias, sid, window, epoch):
    """Construct the exact minimal single-tab fixtures, NOT evidence of a native gesture/publish."""
    _, _, profile, work = expected_paths(root, backend, stamp)
    tab = 'chat:' + str(alias)
    def pane(active):
        return {'root': {'pane': {'id': 0, 'tabs': [active] if active else [], 'pinned': 0, 'active': active}},
                'focused': 0, 'next_id': 1} | ({'last_chat': active} if active else {})
    layout = pane(tab)
    ns = {'workspace': str(work), 'profile': str(profile)}
    prefs = {'tabs_workspace': ns, 'tabs': {'active': tab, 'roots': {tab: layout}, 'loose': pane(None)}}
    app = root / 'xdg-config' / APP
    prefs_path = app / 'preferences.json'
    bound = {'version': 3, 'mode': {'prefs': str(prefs_path), 'xdg': str(root / 'xdg-config'), **ns,
                                    'window': uuid(window)},
             'checkpoint': {'state': 'ready', 'epoch': uuid(epoch), 'stamps': {
                 'version': 1, 'namespace': ns, 'owner': tab, 'layout': layout,
                 'marks': [{'pane': 0, 'tab': tab, 'selected': {'workspace': str(work),
                                                                 'session_dir': str(alias), 'session_id': uuid(sid)}}]}}}
    return prefs_path, prefs, app / f'restore-pilot-{window}/admitted-window-v3.json', bound


def fake_profile(profile, backend, relay):
    conf = json.loads(profile.read_text())
    need(conf['active_provider'] == 'fake' and conf['providers'] == {
        'fake': {'provider': 'fake', 'model': 'fake-tool-model', 'stream': True}}, 'not the isolated fake model')
    need(conf['modules']['session_storage'] == backend and conf['tools']['enabled'] == []
         and conf['agent_control'] == {'surface': 'none'}, 'fixture cannot use unrelated adapters/tools')
    expected = {'e2d56-storage': 'proteus-session-storage-module', 'e2d36-local-reference': str(relay)}
    need({key: comp['command'] for key, comp in conf['components'].items()} == expected,
         'unexpected component in synthetic profile')
    return conf


def create_json(path, value):
    with path.open('xb') as target:
        target.write(bytes_of(value))
        target.flush()
        os.fsync(target.fileno())


def run(args):
    need(dig(E77 / 'runner.py') == RUNNER_SHA, 'independently checked E77 helper changed')
    sys.path.insert(0, str(E77))
    from runner import (MARGIN, PRIVATE_WRITE, W66, W_ARCHIVE, W_RECEIPT, W_TREE, WORKSPACE_TEXT,
                        helpers, install_reference_tap, manufacturing, model_rows)
    e67, e66, e65, e63, up = helpers()
    core = e66.read_receipt(args.core_receipt, args.core_tree, 'proteus',
                            e66.CORE_FEATURES | {'private-neutral-workspace', PRIVATE_WRITE, WORKSPACE_TEXT})
    wr, wa = W66 / 'modules.json', W66 / 'modules.elf.zst'
    need(e66.sha(wr) == W_RECEIPT and e66.sha(wa) == W_ARCHIVE and args.core_archive.is_file(), 'missing exact E77 pair')
    worker = e66.read_receipt(wr, W_TREE, e63.WORKER, e66.WORKER_FEATURES)
    descriptors = manufacturing(e66, args, core, worker, e63.WORKER)
    seed, archives = [], []
    for label, binary, tree, expected in e66.SEED_BUILDS:
        record = e66.SEED / (label + '.json')
        need(e66.sha(record) == expected, 'E65 seed receipt changed')
        seed.append(e63.build(up, record, binary, tree))
        archives.append(e66.SEED / (label + '.elf.zst'))
    reference = up.h.pinned(RECOVERY, *up.h.REFERENCE)
    if args.check_inputs:
        print(json.dumps({'native': False, 'artifact_metadata_only': True, 'core_sha256': core['sha256'],
                          'worker_sha256': worker['sha256']}))
        return

    synthetic_root(args.root, empty=True)
    require_loopback_only()
    need(os.path.samefile('/proc/self/fd/9', RECOVERY / 'native.lock'), 'shared stand lease fd 9 is missing')
    def floor(required):
        need(shutil.disk_usage(RECOVERY).free > e63.FLOOR
             and shutil.disk_usage(args.root).free > e63.FLOOR + required + MARGIN, 'strict 2 GiB native floor')
    floor(max(sum(item['bytes'] for item in seed), core['bytes'] + worker['bytes']))
    old_mask = os.umask(0o077)
    try:
        up.d.own_descendants()
        home = args.root / 'runtime'
        (home / 'state/session-cutover-v1').mkdir(parents=True)
        relay, tap = install_reference_tap(args.root, reference, up.h.REFERENCE[1])
        old = e66.install_pair(e63, up, home, BOOTSTRAP_RELEASE, seed, archives)
        lane = e65.prepare_history(e63, up, args.root, old, args.backend, relay)
        _, cfg, _, selected, sid = lane['group']
        lane['publication'] = lane['leaf'] / 'custody/prepared-selection-v1.json'
        lane['publication_sha'] = e66.sha(lane['publication'])
        e67.prepare_neighbor(e66, up, old, lane)
        lane['custody_entries'] = {lane['leaf'].name}
        e67.check_stock(e65, up, lane)
        expected = fake_profile(cfg, args.backend, relay)
        need(all(expected['components'][x['component_id']] == x['component'] for x in descriptors),
             'reader/writer descriptor differs from the built and seeded component')
        need(model_rows(tap), 'fake seed model did not reach the independent tap')
        up.d.reap_descendants()
        shutil.rmtree(old)  # our own expendable copy after its children exited
        floor(core['bytes'] + worker['bytes'])
        e66.install_pair(e63, up, home, PAIRED_RELEASE, [core, worker], [args.core_archive, wa])
        core_path, worker_path, profile_path, work_path = expected_paths(args.root, args.backend, PAIRED_RELEASE)
        need((cfg, lane['group'][0]) == (profile_path, work_path) and dig(core_path) == core['sha256']
             and dig(worker_path) == worker['sha256'], 'physical staged startup/binary mismatch')
        window = str(uuid4())
        prefs_path, prefs, ckpt, bound = seed_preferences(args.root, args.backend, PAIRED_RELEASE,
                                                          selected, sid, window, str(uuid4()))
        for subdir in DATA_HOME.values():
            (args.root / subdir).mkdir(mode=0o700)
        ckpt.parent.mkdir(parents=True)
        create_json(prefs_path, prefs)
        create_json(ckpt, bound)
        manifest = build_manifest(args.root, args.backend, PAIRED_RELEASE, core['sha256'], dig(cfg), window,
                                  write=(selected, sid) if args.allow_fixture_write_once else None)
        meta = args.root / 'manifest.json'
        create_json(meta, manifest)
        ordinary, oid, hashes = lane['neighbor']
        watched = {str(path): digest for path, digest in lane['files'].items()}
        watched.update({str(path): digest for path, digest in hashes.items()})
        watched[str(lane['control'])] = dig(lane['control'])
        observed = {'manifest_sha256': dig(meta), 'core_sha256': core['sha256'], 'worker_sha256': worker['sha256'],
                    'core_tree': core['tree'], 'backend': args.backend, 'workspace': str(work_path),
                    'profile': str(profile_path), 'selected': {'dir': str(selected), 'uuid': sid},
                    'ordinary': {'dir': str(ordinary), 'uuid': oid}, 'selected_history': lane['visible'],
                    'revision': lane['snapshot'][0]['current']['history_revision'],
                    'receiver': {'database': str(lane['db']), 'control': str(lane['control']),
                                 'root': str(lane['receiver']), 'seq': lane['snapshot'][0]['current']['session_seq'],
                                 'fingerprint': receiver_fingerprint(lane['snapshot'])},
                    'immutable_paths': watched, 'prefs_sha256': dig(prefs_path), 'checkpoint_sha256': dig(ckpt),
                    'model_tap': str(tap), 'model_seed_count': len(model_rows(tap)), 'synthetic_not_native_desktop': True}
        create_json(args.root / 'stage-observations.json', observed)
        print(json.dumps({'root': str(args.root), 'manifest_sha256_for_compilation': dig(meta),
                          'fixture_changed_user_data': False, 'desktop_launched': False}))
    finally:
        os.umask(old_mask)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check-inputs', action='store_true')
    mode.add_argument('--stage-synthetic', action='store_true')
    p.add_argument('--root', type=Path)
    p.add_argument('--backend', choices=('jsonl', 'sqlite'), default='jsonl')
    p.add_argument('--core-tree', required=True)
    p.add_argument('--core-receipt', type=Path, required=True)
    p.add_argument('--core-archive', type=Path, required=True)
    p.add_argument('--worker-pin', type=Path, default=RECOVERY/'pr11e2e66-build/controlled-bench-approved-worker.json')
    p.add_argument('--reader-descriptor', type=Path, default=RECOVERY/'pr11e2e66-build/controlled-bench-approved-descriptor.json')
    p.add_argument('--writer-descriptor', type=Path, default=RECOVERY/'pr11e2e67-build/controlled-bench-approved-descriptor.json')
    p.add_argument('--allow-fixture-write-once', action='store_true')
    args = p.parse_args()
    need(args.check_inputs or args.root is not None, 'owner must allocate a fresh exact private fixture root')
    run(args)


if __name__ == '__main__':
    main()

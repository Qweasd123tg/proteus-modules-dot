"""E77 private mixed Text Once native runner; only on disposable E65 seeds."""
import argparse
from contextlib import contextmanager
from dataclasses import dataclass
import hashlib
import http.client
import importlib.util
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile
from threading import Event, Lock, Thread
import time

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
E76 = ROOT / 'pr11e2e76-write-oracle'
E76_HASHES = {
    'blackhole.py': '2078935652a1bf7a14bc170a32f6a0630a5159c1a5d44a7d2231432941383350',
    'driver.py': '0933fd28ac58be44650ae99a4305b7757e8120389777798018c94d1a4e8ae955',
    'native_fixture.py': 'f391c64b44c3b7aaa79628edd8bc3c7b95d4910b7d2e951e1d09882c9d65d524',
    'oracle.py': 'ad1da2e8a079f65a6d7f1c5ef4c96c3e4f8cdbbea0fa4d21ffd060de92961730',
}
# Caller must import from this exact verification packet, not an accidental
# same-named module on PYTHONPATH. No data from the user filesystem is imported.
for name, expected in E76_HASHES.items():
    if hashlib.sha256((E76 / name).read_bytes()).hexdigest() != expected:
        raise RuntimeError(f'E76 acceptance input changed: {name}')
sys.path.insert(0, str(E76))
from driver import call, exercise, read_exact
from native_fixture import install_reference_tap, model_rows, seed_adapter
from oracle import ExitProof, ProcessIdentity, Target, as_text, need

E67 = ROOT / 'pr11e2e67-acceptance/continue-confirmed.py'
E67_SHA = 'bbfb76face01bbae6380116e4ffa13565bc10c60cbc16682b510da2aafcd9f24'
W66 = ROOT / 'pr11e2e66-build'
W_TREE = 'd4208992d4efcbee7f935faac3b03af29bff5df8'
W_RECEIPT = '2e1c5854a3771c0ca9d9147f93f27a3675908c4f3afed03598293ae504dfd79b'
W_ARCHIVE = '49a7cd8a2ed4bf13610a7307ea174359e26268da3d0144f7c516f78fbad0de10'
PRIVATE_WRITE = 'private-pinned-installed-writer'
WORKSPACE_TEXT = 'private-workspace-confirmed-text-once'
MARGIN = 32 << 20
SHARED_SELECTED_MODE = b'package-selected-sqlite-v1'
WORKER_ENV = b'PROTEUS_INTERNAL_RECORD_STORE='


def helpers():
    with E67.open('rb') as src:
        need(hashlib.file_digest(src, 'sha256').hexdigest() == E67_SHA, 'E67 donor helper changed')
    spec = importlib.util.spec_from_file_location('e67_native', E67)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module, *module.load()


def exact_path(path, *, directory):
    path = Path(path)
    return (path.is_absolute() and path.resolve(strict=True) == path
            and (path.is_dir() if directory else path.is_file()))


def layout_ok(root, release, lane):
    work, cfg, _, selected, _ = lane['group']
    ordinary, _, _ = lane['neighbor']
    need(root.parent == Path('/tmp') and root.name.startswith('proteus-e2d56-')
         and exact_path(root, directory=True) and exact_path(release, directory=True)
         and release.parent == root / 'runtime/releases' and exact_path(work, directory=True)
         and all(root in p.parents for p in (work, cfg, selected, ordinary))
         and exact_path(cfg, directory=False) and exact_path(selected, directory=True)
         and exact_path(ordinary, directory=True) and selected.parent == ordinary.parent,
         'refusing non-disposable or noncanonical fixture paths')


def argv_for(release, lane, token, *, arm=None, stock_baseline=False):
    work, cfg, _, selected, sid = lane['group']
    if stock_baseline:
        need(arm is None, 'baseline cannot be armed')
        ordinary, nid, _ = lane['neighbor']
        flags = ['--resume-session', str(ordinary), '--expect-session-id', nid]
    else:
        flags = ['--workspace-only', '--workspace-confirmed-reads']
        if arm is not None:
            need(arm == Target(selected, sid), 'arm is not the exclusively seeded moved chat')
            flags += ['--workspace-confirmed-text-once', str(arm.path),
                      '--workspace-confirmed-text-uuid', arm.uuid]
    return [str(release / 'proteus'), '--config', str(cfg), '--cwd', str(work), *flags,
            'server', 'http', '--host', '127.0.0.1', '--port', '0', '--token', token, '--ready-stdout']


def manufacturing(e66, args, core, worker, worker_name):
    pins = core['manufacturing_inputs']
    for field, path in (('worker_input_sha256', args.worker_pin),
                        ('descriptor_input_sha256', args.reader_descriptor),
                        ('writer_descriptor_input_sha256', args.writer_descriptor)):
        need(pins.get(field) == e66.sha(path), f'compiled Core did not consume the exact {field}')
    need(json.loads(args.worker_pin.read_text()) == {'role': worker_name, 'bytes': worker['bytes'],
                                                      'sha256': worker['sha256']},
         'worker manufacturing metadata does not match physical E66 executable')
    result = tuple(json.loads(p.read_text()) for p in (args.reader_descriptor, args.writer_descriptor))
    need(all(set(x) == {'component_id', 'component'} and x['component_id'] == 'e2d56-storage' for x in result),
         'descriptors are not the exact seeded storage component')
    return result


class Sample:
    """Observe only our disposable session and physical same-release workers."""
    def __init__(self, core, expected_worker):
        self.core = core
        self.expected = expected_worker
        self.done = Event()
        self.lock = Lock()
        self.ordinary = set()
        self.selected_mode = set()
        self.other = set()
        self.error = None

    def scan(self):
        for path in Path('/proc').iterdir():
            if not path.name.isdecimal():
                continue
            pid = int(path.name)
            if pid == self.core.pid:
                continue
            try:
                if os.getsid(pid) != self.core.pid or (path / 'exe').resolve(strict=True) != self.expected:
                    continue
                identity = ProcessIdentity.read(pid)
                # Read only this known worker in the isolated, test-only
                # process session. Capture the single marker, never other env.
                with (path / 'environ').open('rb') as environ:
                    raw = environ.read((64 << 10) + 1)
                need(len(raw) <= 64 << 10, 'synthetic worker environment exceeded its bound')
                envs = raw.split(b'\0')
                mode = next((line[len(WORKER_ENV):] for line in envs if line.startswith(WORKER_ENV)), None)
                if ProcessIdentity.read(pid) != identity:
                    continue  # exit/PID reuse between reads, do not attribute
            except (ProcessLookupError, FileNotFoundError):
                continue
            except PermissionError as err:
                # /proc is shared; skip inaccessible unrelated pids, but do
                # not claim an exact worker we saw and couldn't classify.
                try:
                    if os.getsid(pid) == self.core.pid:
                        self.error = err
                except ProcessLookupError:
                    pass
                continue
            category = (self.selected_mode if mode == SHARED_SELECTED_MODE else
                        self.ordinary if mode is None else self.other)
            with self.lock:
                category.add(identity)

    def stock(self):
        with self.lock:
            return set(self.ordinary)

    def run(self):
        try:
            while not self.done.is_set():
                self.scan()
                self.done.wait(.004)
        except Exception as err:
            self.error = err


@dataclass
class Live:
    port: int
    token: str
    core: ProcessIdentity
    exit_proof: ExitProof | None = None
    shutdown_ack: bool = False
    retired_selected_mode_workers: int | None = None


def process_summary(ordinary, selected_mode, other, *, armed):
    """Count observed shared-mode subprocesses without attributing their role."""
    need(not armed or selected_mode, 'armed owner did not yield a selected-mode worker sample')
    need(all(worker.retired() for worker in ordinary | selected_mode | other),
         'old session storage process still exists after normal shutdown')
    return len(selected_mode)


@contextmanager
def listener(up, root, release, lane, *, arm=None, stock_baseline=False):
    layout_ok(root, release, lane)
    token = secrets.token_hex(32)
    command = argv_for(release, lane, token, arm=arm, stock_baseline=stock_baseline)
    work, _, environment, *_ = lane['group']
    env = {key: val for key, val in environment.items() if not key.startswith('PROTEUS_')}
    env['PATH'] = f'{release}/bin:/usr/bin:/bin'
    want_core = release / 'proteus'
    want_worker = release / 'bin/proteus-session-storage-module'
    with tempfile.TemporaryFile(dir=work) as out, tempfile.TemporaryFile(dir=work) as err:
        child = subprocess.Popen(command, cwd=work, env=env, stdin=subprocess.DEVNULL,
                                 stdout=out, stderr=err, start_new_session=True)
        sample, thread = None, None
        try:
            until = time.monotonic() + 20
            while (port := up.s['ready_port'](up.s['capture'](out))) is None:
                why = lambda: up.s['capture'](err)[-1700:].replace(token, '<token>')
                if child.poll() is not None or time.monotonic() >= until:
                    raise RuntimeError('exact listener was not ready: ' + why())
                time.sleep(.02)
            identity = ProcessIdentity.read(child.pid)
            need(identity.actual_binary == want_core and os.getsid(child.pid) == child.pid
                 and os.getpgid(child.pid) == child.pid, 'ready was not from its isolated physical Core')
            live = Live(port, token, identity)
            sample = Sample(identity, want_worker)
            thread = Thread(target=sample.run, daemon=True)
            thread.start()
            yield live
            # Confirm at least one retained, genuine ordinary worker while
            # Core is alive, not merely one earlier transient diagnostics task.
            sample.scan()
            ordinary = {worker for worker in sample.stock() if not worker.retired()}
            need(ordinary, 'no live ordinary worker was observed before shutdown')
            try:
                status, payload = call(live, '/shutdown', b'{}')
                need(status == 200 and isinstance(payload, dict) and payload.get('type') == 'response'
                     and payload.get('id') is None and payload.get('ok') is True, 'wrong shutdown command result')
                live.shutdown_ack = True
            except (http.client.RemoteDisconnected, ConnectionResetError):
                pass  # normal transport race; not a captured ACK
            status = child.wait(timeout=15)
            up.d.reap_descendants()
            sample.done.set()
            thread.join(1)
            need(not thread.is_alive() and sample.error is None, 'native process sampler incomplete')
            # Diagnosis, confirmed reader and actual writer all launch the
            # same installed mode/physical image. Sampling /proc cannot tell
            # their private prelude apart, and cold reads can use this mode.
            live.retired_selected_mode_workers = process_summary(sample.ordinary, sample.selected_mode,
                                                                 sample.other, armed=arm is not None)
            live.exit_proof = ExitProof(identity, tuple(sorted(ordinary, key=lambda p: p.pid)),
                                        (), status, no_signal=True)
            live.exit_proof.check()
        finally:
            if sample is not None:
                sample.done.set()
            if thread is not None:
                thread.join(1)
            if child.poll() is None:
                up.s['reap_on_error'](child)  # failed case cleanup only, never an exit receipt
                up.d.reap_descendants()


def seed_cases(e67, e66, e65, e63, up, root, old, model, descriptors):
    cases = [('jsonl', True), ('sqlite', False)]
    prepared = []
    for backend, first in cases:
        lane = e65.prepare_history(e63, up, root, old, backend, model)
        lane['publication'] = lane['leaf'] / 'custody/prepared-selection-v1.json'
        lane['publication_sha'] = e66.sha(lane['publication'])
        e67.prepare_neighbor(e66, up, old, lane)
        _, cfg, *_ = lane['group']
        conf = json.loads(cfg.read_text())
        for descriptor in descriptors:
            need(conf['components'][descriptor['component_id']] == descriptor['component'],
                 'compiled descriptor differs from exact seeded profile')
        prepared.append((lane, first))
    custody = {lane['leaf'].name for lane, _ in prepared}
    need(len(custody) == len(cases) == 2, 'seeded custody proof is not two independent donors')
    return prepared, custody


def native(args, e67, e66, e65, e63, up, core, worker, seed, reference, descriptors):
    need(os.path.samefile('/proc/self/fd/9', ROOT / 'native.lock'), 'expected shared stand lease on fd 9')
    seed_archives = [e66.SEED / (label + '.elf.zst') for label, *_ in e66.SEED_BUILDS]
    def floor(extra):
        need(shutil.disk_usage(ROOT).free > e63.FLOOR
             and shutil.disk_usage('/tmp').free > e63.FLOOR + extra + MARGIN, '2 GiB stand floor')
    floor(max(sum(item['bytes'] for item in seed), core['bytes'] + worker['bytes']))
    old_mask = os.umask(0o077)
    results = []
    try:
        up.d.own_descendants()
        for flip in ([False, True] if args.matrix else [False]):
            floor(max(sum(item['bytes'] for item in seed), core['bytes'] + worker['bytes']))
            with e66.isolated_root() as root:
                home = root / 'runtime'
                (home / 'state/session-cutover-v1').mkdir(parents=True)
                relay, tap = install_reference_tap(root, reference, up.h.REFERENCE[1])
                old = e66.install_pair(e63, up, home, '20261207T130000Z-1', seed, seed_archives)
                prepared, custody = seed_cases(e67, e66, e65, e63, up, root, old, relay, descriptors)
                need(bool(model_rows(tap)), 'known seed model calls were not visible in the E76 reference tap')
                lanes = []
                for lane, first in prepared:
                    lane['custody_entries'] = custody
                    storage = lane['neighbor']
                    own = Target(storage[0], storage[1])
                    e67.check_stock(e65, up, lane)
                    seed_tap = model_rows(tap)
                    with listener(up, root, old, lane, stock_baseline=True) as live:
                        rows = read_exact(live, own, None)
                        need(len(rows) == 2 and as_text(rows[0]) == f'{lane["backend"]}-ordinary-neighbor',
                             'independent ordinary seed did not yield the exact canary pair')
                    need(model_rows(tap) == seed_tap, 'independent stock read executed the reference model')
                    e67.check_stock(e65, up, lane)
                    lanes.append((lane, first != flip, seed_adapter(e67, e63, up, lane,
                                                                    baseline_ordinary=rows, tap=tap)))
                up.d.reap_descendants()
                shutil.rmtree(old)  # only this root's expendable seeding release
                floor(core['bytes'] + worker['bytes'])
                release = e66.install_pair(e63, up, home, '20261207T130100Z-2', [core, worker],
                                           [args.core_archive, W66 / 'modules.elf.zst'])
                for lane, first, fixture in lanes:
                    observations = []
                    @contextmanager
                    def start(arm):
                        with listener(up, root, release, lane, arm=arm) as live:
                            yield live
                        observations.append({'armed': arm is not None,
                                             'selected_mode_workers_observed_and_retired': live.retired_selected_mode_workers,
                                             'shutdown_ack': live.shutdown_ack})
                    result = exercise(fixture, start, ordinary_first=first)
                    # The E76 field only counts independently identified
                    # writer workers; this observer has no such distinction.
                    result.pop('observed_selected_workers_reaped')
                    need([which['armed'] for which in observations] == [True, False], 'missing armed/cold process proof')
                    result['process_samples'] = observations
                    results.append(result)
                    print(json.dumps(result, sort_keys=True), flush=True)
    finally:
        os.umask(old_mask)
    need(len(results) == (4 if args.matrix else 2), 'some independent donor scenarios did not complete')
    print(json.dumps({'cases': results, 'core': core['sha256'], 'worker': worker['sha256'],
                      'completed': len(results), 'native_e77': True, 'desktop': False,
                      'installer_quiescent': True, 'exactly_once': False}, sort_keys=True))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    choice = p.add_mutually_exclusive_group(required=True)
    choice.add_argument('--check-inputs', action='store_true')
    choice.add_argument('--disposable-native-e77', action='store_true')
    p.add_argument('--core-tree', required=True)
    p.add_argument('--core-receipt', type=Path, required=True)
    p.add_argument('--core-archive', type=Path, required=True)
    p.add_argument('--worker-pin', type=Path, default=W66 / 'controlled-bench-approved-worker.json')
    p.add_argument('--reader-descriptor', type=Path, default=W66 / 'controlled-bench-approved-descriptor.json')
    p.add_argument('--writer-descriptor', type=Path,
                   default=ROOT / 'pr11e2e67-build/controlled-bench-approved-descriptor.json')
    p.add_argument('--matrix', action='store_true', help='fresh pair for both orders per donor backend')
    args = p.parse_args()
    e67, e66, e65, e63, up = helpers()
    need(args.core_archive.is_file(), 'compiled candidate archive unavailable')
    core = e66.read_receipt(args.core_receipt, args.core_tree, 'proteus',
                            e66.CORE_FEATURES | {'private-neutral-workspace', PRIVATE_WRITE, WORKSPACE_TEXT})
    wr, wa = W66 / 'modules.json', W66 / 'modules.elf.zst'
    need(e66.sha(wr) == W_RECEIPT and e66.sha(wa) == W_ARCHIVE, 'exact installed worker inputs changed')
    worker = e66.read_receipt(wr, W_TREE, e63.WORKER, e66.WORKER_FEATURES)
    descriptors = manufacturing(e66, args, core, worker, e63.WORKER)
    seed = []
    for label, binary, tree, sha in e66.SEED_BUILDS:
        receipt = e66.SEED / (label + '.json')
        need(e66.sha(receipt) == sha, 'E65 seed receipt changed')
        seed.append(e63.build(up, receipt, binary, tree))
    reference = up.h.pinned(ROOT, *up.h.REFERENCE)
    if args.check_inputs:
        print(json.dumps({'core': core['sha256'], 'worker': worker['sha256'],
                          'manufacturing_metadata_verified': True, 'actual_exe_verified_on_install_only': True,
                          'native_run': False}, sort_keys=True))
        return
    native(args, e67, e66, e65, e63, up, core, worker, seed, reference, descriptors)


if __name__ == '__main__':
    main()

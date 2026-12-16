"""Offline A/B on synthetic receipts. Neither directory has a runner, sampler, GUI or model."""
import hashlib
import json
from pathlib import Path
import statistics
import subprocess
import sys
from tempfile import TemporaryDirectory

root = Path(__file__).resolve().parent
analyzers = [root / tag / 'peak_memory.py' for tag in ('before', 'after')]
assert all(p.is_file() and not p.with_name('run.py').exists() for p in analyzers)
dig = lambda label: hashlib.sha256(label.encode()).hexdigest()


def sample(i, phase, pss):
    return dict(type='sample', sequence=i, phase=phase, pss_kib=pss, private_kib=pss-5,
                pss_anon_kib=pss-4, pss_file_kib=4, pss_shmem_kib=0, swap_pss_kib=i % 2,
                phase_interval_eligible=(i > 1), memory_incomplete_pids=[],
                processes=[dict(argv=['must-not-appear'])],
                groups={'gui': dict(pss_kib=pss, process_count=1)})


def make(base, side, count, mode, omit, tracked=True):
    case = base / side / 'rows-50000-repeat-0' / mode
    case.mkdir(parents=True, exist_ok=True)
    manifest = dict(
        parameters=dict(text_repeats=4, append_chunk_rows=None, readiness='layout', settle=5, idle=5, interval=.2),
        os_cache='warm', scope='tree', binaries={k: dict(sha256=dig(k)) for k in ('seeder','native','core','storage','module')},
        harness_sources={str(base / side / k): dig(k) for k in ('run.py','proc_sampler.py','verify.py','journal.py')})
    (base / side / 'manifest.json').write_text(json.dumps(manifest))
    rows = [sample(0, 'startup', 500)]
    idle = [sample(j + 1, 'idle', 90 + ((j * 7 + 2) % 13)) for j in range(count)]
    if omit:
        del idle[0][omit]
    rows.extend(idle)
    median = {key: statistics.median(s[key] for s in idle) if key != omit else None
              for key in ('pss_kib','private_kib','pss_anon_kib','pss_file_kib','pss_shmem_kib','swap_pss_kib')}
    report = dict(status='passed', messages=50000, cache='first-app-cache' if mode=='first' else mode,
                  repeat=0, measured_peak_kib={'pss_kib': 500}, startup_peak_kib={'pss_kib': 500}, median=median)
    if tracked:
        report['counters'] = dict(samples=len(rows)+1)
        rows.extend([dict(type='phase',phase='teardown'),dict(type='summary',**report['counters'])])
    (case / 'report.json').write_text(json.dumps(report))
    (case / 'samples.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in rows))
    return case


def pair(*cases):
    return [subprocess.run([sys.executable, '-B', str(p), *cases], cwd=base,
                           text=True, capture_output=True, timeout=5) for p in analyzers]


with TemporaryDirectory() as temp:
    base = Path(temp)
    total = 0
    checked = hashlib.sha256()
    for n in (2, 3, 4, 9):
        for mode in ('first', 'restart'):
            for omit in (None,'pss_file_kib','pss_anon_kib','pss_shmem_kib'):
                cases = [make(base, side, n, mode, omit) for side in ('a','b')]
                a,b = pair(*cases)
                assert a.returncode == b.returncode == 0 and a.stdout == b.stdout, (a,b)
                assert not a.stderr and not b.stderr and 'must-not-appear' not in b.stdout
                assert json.loads(b.stdout)['idle_median_delta_kib']['pss_kib'] == 0
                checked.update(b.stdout.encode())
                total += 1
    print('legacy tracked paired CLI byte-for-byte:', total, 'sha256:', checked.hexdigest())
    for mode in ('first','restart'):
        cases = [make(base, side, 2, mode, None, tracked=False) for side in ('a','b')]
        a,b = pair(*cases)
        assert a.returncode == b.returncode == 0 and a.stdout == b.stdout and not a.stderr
        assert b.stderr.count('idle median not verified') == 2
    print('untracked warm/cold paired stdout unchanged, stderr warning per side: 2/2')
    for mode in ('first','restart'):
        cases = [make(base, side, 3, mode, None) for side in ('a','b')]
        path = cases[1] / 'report.json'
        good = json.loads(path.read_text())
        assert good['median']['pss_kib'] == 93
        good['median']['pss_kib'] = 43
        path.write_text(json.dumps(good))
        for args in ([cases[1]], cases):
            a,b = pair(*args)
            assert a.returncode == 0 and not a.stderr
            if len(args)==2:
                assert json.loads(a.stdout)['idle_median_delta_kib']['pss_kib'] == -50
            assert b.returncode == 2 and not b.stdout and 'idle median' in b.stderr and 'pss_kib' in b.stderr
    print('stale idle receipt with unchanged counters/peaks (500 KiB), 93->43 (-50 KiB): refused 4/4, stdout empty')

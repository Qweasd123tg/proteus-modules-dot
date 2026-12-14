#!/usr/bin/env python3
"""Offline replay in disposable Git indexes. No fetch, checkout, build or changes to source repos."""
import argparse, csv, hashlib, os, re, subprocess, tempfile
from pathlib import Path

# slug: (local clone name, exact commit, expected selected tree)
PINS = {
    'core': ('Proteus-core', '67be9d73c1344135ec857bf2859345179a103679', '5a829878eaef74aaae1414f4de7be414183f73cd'),
    'desktop': ('Proteus-desktop', '2416ee21fc87c5d56d3b4abbf97abfef099bef20', 'd4b30356b8fe0bec321cbbddc183d613b91814fd'),
    'extensions': ('Proteus-desktop-extensions', '2664fbd16f94a5598762f21eda6d19690dc65659', 'f36dfa0765a23f574de6b1b98ace0a617eb3307e'),
    'modules': ('Proteus-modules', '62165750859f43c98e03f29c62f084814589ee6b', '56b5dfb481fce809846ac7133ae6eea1589f3247'),
}
PRIOR = ('Proteus-desktop', '1a049e3a8f449ab8ec85f99806b25c1127e18e33', 'd23ae474b2055875ec2bc058cc2593d43d2ca91c')
LEDGER = "fc21bad16ec2ba540191c6db88d7ff07bec4a88914049c55b66c3785bfaff8e4"
ENV = dict(PATH=os.environ['PATH'], LC_ALL='C', GIT_CONFIG_GLOBAL=os.devnull,
           GIT_CONFIG_NOSYSTEM='1', GIT_ALLOW_PROTOCOL='', GIT_NO_LAZY_FETCH='1',
           GIT_OPTIONAL_LOCKS='0', GIT_NO_REPLACE_OBJECTS='1', GIT_TERMINAL_PROMPT='0')


def require(ok, label):
    if not ok:
        raise SystemExit('Mismatch: ' + str(label))


def git(repo, *args, raw=None, probe=False, env=ENV):
    c = subprocess.run(['git', '-C', repo, *args], input=raw, capture_output=True, env=env, timeout=30)
    if probe and c.returncode in (0, 1):
        return c.returncode == 0
    require(c.returncode == 0, (repo, args, c.stderr.decode()[:400]))
    return c.stdout.decode().strip()


def counts(lines):
    pair = [line.split('\t', 2)[:2] for line in lines.splitlines()]
    return tuple(sum(int(p[i]) for p in pair) for i in (0, 1))


def verify(src, pin, rows, data, tmp):
    name, sha, expected = pin
    obj = git(src / name, 'rev-parse', '--path-format=absolute', '--git-path', 'objects')
    require(os.pathsep not in obj, name)
    repo = tmp / name
    repo.mkdir()
    git(repo, 'init', '-q', '--template=', '--object-format=sha1')
    env = dict(ENV, GIT_ALTERNATE_OBJECT_DIRECTORIES=obj)

    def g(*args, **opts):
        return git(repo, *args, env=env, **opts)

    base = g('rev-parse', '--verify', sha + '^{tree}')
    g('read-tree', base)

    def apply(raw, reverse=False):
        paths = {}
        for hunk in re.split(r'(?m)(?=^diff --git )', raw.decode())[1:]:
            path = hunk.splitlines()[0].split(' b/', 1)[1]
            ids = re.search(r'(?m)^index ([0-9a-f]+)\.\.([0-9a-f]+)', hunk)
            paths[path] = ids.groups() if ids else None

        def images():
            files = g('ls-files', '--stage', '--', *paths)
            return {name: fields.split()[1] for fields, name in
                    (line.split('\t', 1) for line in files.splitlines())}

        old = images()
        g('apply', '--cached', *(['-R'] if reverse else []), '-', raw=raw)
        new = images()
        ends = (new, old) if reverse else (old, new)
        proof = {'exact'}
        for path, pair in paths.items():
            if not pair:
                proof.add('unindexed')
            elif not all(end.get(path, '0' * 40).startswith(prefix) for end, prefix in zip(ends, pair)):
                proof.add('drift')
            elif min(map(len, pair)) < 40:
                proof.add('prefix')
        return next(x for x in ('drift', 'unindexed', 'prefix', 'exact') if x in proof)

    history = []
    comparison = {}
    for r in rows:
        key = r['id']
        patch = data[key]
        require(counts(g('apply', '--numstat', '-', raw=patch)) ==
                (int(r['add']), int(r['del'])), key + ' numstat')
        prefixes = [[], r['witness'].split(',')] if r['witness'] else [[]]
        for prefix in prefixes:
            g('read-tree', base)
            for n in prefix:
                g('apply', '--cached', '-', raw=data[n])
            f = g('apply', '--cached', '--check', '-', raw=patch, probe=True)
            b = g('apply', '--cached', '--check', '-R', '-', raw=patch, probe=True)
            if prefix:
                require(f and not b, key + ' witness')
                require(apply(patch) in ('exact', 'unindexed'), key + ' witness images')
            else:
                require((f, b) == (r['solo'] not in ('blocked', 'reverse'), r['solo'] == 'reverse'), key + ' solo')
                if b:
                    require(apply(patch, reverse=True) == 'exact', key + ' upstream pair')
                    g('apply', '--cached', '-', raw=patch)
                    require(g('write-tree') == base, key + ' reverse')
                elif f:
                    require(apply(patch) == r['solo'], key + ' solo pair')
                    if key in ('0225', '0291'):
                        comparison[key] = g('write-tree')
    if name == 'Proteus-modules':
        diff = g('diff-tree', '-r', '-p', '--no-commit-id', comparison['0225'], comparison['0291'])
        edits = [x for x in diff.splitlines() if x.startswith(('+', '-')) and not x.startswith(('+++', '---'))]
        require(edits == ['-    // A failed read retires this handle, including visitor and decoder failures.',
                          '-    // An absent key is a successful read. Append has its own pre-write boundary.'],
                '0225 vs 0291')
        g('read-tree', base)
        for r in rows:
            if r['id'] == '0308' or (r['action'] == 'apply' and r['id'] != '0224'):
                g('apply', '--cached', '-', raw=data[r['id']])
        require(g('write-tree') == '74912c5610ab5dd10068f08dba1c388938adcba1', '0308 instead of 0224')
        require(not g('apply', '--cached', '--check', '-', raw=data['0224'], probe=True), '0308 followed by 0224')

    g('read-tree', base)
    for r in rows:
        key = r['id']
        raw = data[key]
        if r['action'] == 'upstream':
            continue
        ok = g('apply', '--cached', '--check', '-', raw=raw, probe=True)
        require(ok == (r['action'] == 'apply'), key + ' ordered')
        if ok:
            history.append((key, g('write-tree')))
            require(apply(raw) == r['ordered'], key + ' ordered pair')
    require(g('write-tree') == expected, name + ' composed tree')
    a, d = counts(g('diff-tree', '-r', '--numstat', '--no-commit-id', '--no-renames', base, expected))
    for key, old in reversed(history):
        g('apply', '--cached', '-R', '--check', '-', raw=data[key])
        g('apply', '--cached', '-R', '-', raw=data[key])
        require(g('write-tree') == old, key + ' rollback')
    require(g('write-tree') == base, name + ' restored')
    print(name, len(history), expected, f'+{a}/-{d} net {a-d:+d}')
    return a, d


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ready', type=Path, help='slim/ready directory of the Dot checkout')
    parser.add_argument('repos', type=Path, help='parent directory of the four local project clones')
    parser.add_argument('--prior', action='store_true', help='use the earlier pinned Desktop commit')
    args = parser.parse_args()
    payload = Path(__file__).with_name('ledger.tsv').read_bytes()
    require(hashlib.sha256(payload).hexdigest() == LEDGER, 'ledger SHA-256')
    entries = list(csv.DictReader(payload.decode().splitlines(), delimiter='\t'))
    data = {}
    for r in entries:
        raw = (args.ready / r['file']).read_bytes()
        require(hashlib.sha1(b'blob %d\0' % len(raw) + raw).hexdigest() == r['blob'], r['file'])
        data[r['id']] = raw
    unique = [r for r in entries if r['action'] != 'duplicate']
    print('raw files', len(data), 'excluding repeat', len(unique),
          'added/removed', sum(int(r['add']) for r in unique), sum(int(r['del']) for r in unique))
    pins = dict(PINS, desktop=PRIOR) if args.prior else PINS
    with tempfile.TemporaryDirectory() as td:
        results = [verify(args.repos, pin, [r for r in entries if r['repo'] == k], data, Path(td))
                   for k, pin in pins.items()]
    a, d = map(sum, zip(*results))
    print('selected:', len([r for r in entries if r['action'] == 'apply']), f'+{a}/-{d} net {a-d:+d}')


if __name__ == '__main__':
    main()

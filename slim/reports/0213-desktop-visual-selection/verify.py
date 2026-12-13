"""Check a Desktop visual settings selection patch in isolation. No native build without --native."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
META = json.loads((HERE / 'source.json').read_text())
ENV = {**os.environ, 'GIT_NO_LAZY_FETCH':'1', 'GIT_OPTIONAL_LOCKS':'0'}
for key in ('GIT_DIR','GIT_WORK_TREE','GIT_INDEX_FILE','GIT_OBJECT_DIRECTORY','GIT_ALTERNATE_OBJECT_DIRECTORIES'):
    ENV.pop(key, None)


def run(*args, cwd, data=None):
    return subprocess.run(args, cwd=cwd, env=ENV, input=data,
                          stdout=subprocess.PIPE, check=True).stdout


def span(data, a, b):
    i = data.index(a)
    return data[i:data.index(b, i)]


def sha(b):
    return hashlib.sha256(b).hexdigest()


def prepare(root, src):
    def put(name, text):
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
    put('oracle.rs', (HERE/'oracle.rs').read_text())
    for path, data in src.items():
        if path.startswith('src/visual_config/') or path in ('src/order.rs','src/declarative/badge_place.rs'):
            put(path[4:], data)
    # Use actual field declarations, defaults, validation, registry, ordering and badge logic.
    # Skip driver loading/dispatch and unrelated preferences. See oracle.rs for inert aliases.
    prefs = src['src/preferences.rs']
    put('preferences.rs', prefs[:prefs.index('impl TabWorkspace {')] +
        span(prefs, '/// Optional installed families;', "/// Directory of the client's files"))
    put('conversations.rs', span(src['src/conversations.rs'],'use serde::{Deserialize, Serialize};',
        'impl AgentKind {') + 'pub type CodexSelections = ();\n')


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('desktop', type=Path)
    args.add_argument('patch', type=Path)
    args.add_argument('--native', action='store_true')
    args.add_argument('--prior', type=Path, help='Verify on top of the exact Dot #0015 patch')
    args.add_argument('--rustc', default='rustc')
    args.add_argument('--dep', type=Path, action='append', default=[])
    deps = ('serde', 'serde_json', 'uuid', 'toml', 'anyhow')
    for arg in (*deps,'out'):
        args.add_argument('--'+arg.replace('_','-'), type=Path)
    opts = args.parse_args()
    if not __debug__:
        raise SystemExit("Assertions required; do not use -O")
    if opts.native and not all(getattr(opts,k) for k in deps):
        args.error('Supply all five matching --extern rlib paths and --dep folders.')
    patch = opts.patch.read_bytes()
    assert sha(patch) == META['candidate_sha256']
    pin = META['desktop']
    git = lambda *a: run('git',*a,cwd=opts.desktop)
    assert git('rev-parse',pin+'^{tree}').decode().strip() == META['base_tree']
    with tempfile.TemporaryDirectory(prefix='desktop-visual-selection-') as tmp:
        root = Path(tmp).resolve()
        ENV['TMPDIR'] = str(root)
        base = root / 'pinned'
        base.mkdir()
        run('git','init','--quiet',cwd=base)
        sources = {}
        v = 'src/visual_config/'
        for path in sorted(set(META['unchanged_sources']) | {v + f + '.rs' for f in
                ('mod','registry','selection','tests','storage')} |
                {'src/conversations.rs','src/order.rs','src/declarative/badge_place.rs'}):
            data = git('show',pin+':'+path)
            if path in META['unchanged_sources']:
                assert sha(data) == META['unchanged_sources'][path]
            sources[path] = data.decode()
            target = base / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        apply = ['git','apply','--whitespace=error-all']
        base_sources = dict(sources)
        if opts.prior:
            prior = opts.prior.read_bytes()
            assert sha(prior) == META['prior_sha256']
            run(*apply,'--check','-',cwd=base,data=prior)
            run(*apply,'-',cwd=base,data=prior)
            sources = {p:(base/p).read_text() for p in sources}
            assert {p for p in sources if sources[p] != base_sources[p]} == {v+'mod.rs','src/preferences.rs'}
        run(*apply,'--check','-',cwd=base,data=patch)
        run(*apply,'-',cwd=base,data=patch)
        new = {p:(base/p).read_text() for p in sources if (base/p).exists()}
        assert sources.keys()-new.keys() == {v+'selection.rs'}
        assert {p for p in new if new[p] != sources[p]} == {v+k+'.rs' for k in ('mod','registry','tests')}
        prev = sources[v+'selection.rs']
        reg = new[v+'registry.rs']
        assert span(prev,'#[derive(','impl WindowSelection {') in reg
        assert span(prev,'    /// Returns whether','\n    pub fn reset_to_auto(') in reg
        old_reg = sources[v+'registry.rs']
        clean = old_reg.replace(span(old_reg,'    pub fn unbind(', '    pub fn set_default('),'')
        assert reg.endswith(clean[clean.index('impl VisualConfigRegistry {'):])
        assert 'pub use registry::{SelectionOrigin, WindowSelection};' in new[v+'mod.rs']
        assert all(new[v+'tests.rs'].count('fn '+test+'()')==1 for test in META['test_names'])
        assert new[v+'tests.rs'].split('fn manual_selection_')[0] == sources[v+'tests.rs'].split('fn manual_selection_')[0]
        assert new[v+'tests.rs'].split('fn selecting_or_saving_')[1] == sources[v+'tests.rs'].split('fn selecting_or_saving_')[1]
        prepare(root/'before',sources)
        prepare(root/'after',new)
        run(*apply,'--reverse','--check','-',cwd=base,data=patch)
        run(*apply,'--reverse','-',cwd=base,data=patch)
        assert all((base/p).read_bytes()==text.encode() for p,text in sources.items())
        if opts.prior:
            run(*apply,'--reverse','--check','-',cwd=base,data=prior)
            run(*apply,'--reverse','-',cwd=base,data=prior)
            assert all((base/p).read_bytes()==text.encode() for p,text in base_sources.items())
        print('Pinned source, production bodies, 12 test identities and reverse application verified.')
        if not opts.native:
            print('Source-only. No Rust compilation, tests or GPUI.')
            return
        command = [opts.rustc,'--edition=2024','--test','--crate-name','visual_selection',
                   '-Cdebuginfo=0','-Cstrip=symbols','-Copt-level=0','-Ccodegen-units=2','-Dwarnings']
        for dep in opts.dep:
            command += ['-L','dependency='+str(dep.resolve())]
        for name in deps:
            command += ['--extern',name+'='+str(getattr(opts,name).resolve())]
        version = run(opts.rustc,'--version',cwd=root).decode().strip()
        print(version,flush=True)
        logs = [version, 'Prior patch: ' + ('#0015 ' + sha(prior) if opts.prior else 'none')]
        traces = []
        binary = root / 'checker'
        for side in ('before','after'):
            case = root / side
            ENV['CARGO_MANIFEST_DIR'] = str(case)
            run(*command,'oracle.rs','-o',str(binary),cwd=case)
            old_env = ENV.copy()
            ENV.update({'HOME':str(case), 'XDG_CONFIG_HOME':str(case / 'xdg')})
            try:
                log = run(str(binary),'--test-threads=1','--format=pretty',cwd=case).decode()
            finally:
                ENV.clear()
                ENV.update(old_env)
            binary.unlink()
            assert '16 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out' in log
            for test in META['test_names']:
                assert 'test visual_config::tests::'+test+' ... ok' in log
            assert 'test source_matrix ... ok' in log
            trace = (case/'trace.txt').read_bytes()
            assert len(trace.splitlines()) == 333
            traces.append(trace)
            logs += ['[{}]\n{}'.format(side,log)]
        assert traces[0] == traces[1]
        logs.append('Exact normalized output: 9 registry serializations, 324 state/error traces; SHA256 '+sha(traces[0]))
        report = '\n'.join(logs)+'\n'
        print(report, end='')
        if opts.out:
            opts.out.write_text(report)


if __name__=='__main__':
    main()


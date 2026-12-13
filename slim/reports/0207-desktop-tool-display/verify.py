"""Materialize exact before/after Desktop tool_display and unchanged diff.
Without --native this checks only sources, hashes, and patch reversibility.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
META = json.loads((HERE / 'source.json').read_text())
ENV = {**os.environ, 'GIT_NO_LAZY_FETCH':'1', 'GIT_OPTIONAL_LOCKS':'0'}
for key in ('GIT_DIR','GIT_WORK_TREE','GIT_INDEX_FILE','GIT_OBJECT_DIRECTORY','GIT_ALTERNATE_OBJECT_DIRECTORIES'):
    ENV.pop(key, None)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def run(*command, cwd, data=None):
    return subprocess.run(command, cwd=cwd, env=ENV, input=data,
                          stdout=subprocess.PIPE, check=True).stdout


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('desktop', type=Path, help='Read-only Desktop git checkout with the pinned commit')
    ap.add_argument('patch', type=Path, help='The exact candidate patch')
    ap.add_argument('--native', action='store_true', help='Also build and run the narrow Rust fixture')
    ap.add_argument('--rustc', default='rustc')
    ap.add_argument('--dep', type=Path, action='append', default=[])
    ap.add_argument('--serde', type=Path)
    ap.add_argument('--serde-json', type=Path)
    ap.add_argument('--out', type=Path, help='Optional path for the native test log')
    opts = ap.parse_args()
    if opts.native and not (opts.serde and opts.serde_json):
        ap.error('--native requires --serde/--serde-json rlibs with --dep dependency paths')
    if not __debug__:
        raise SystemExit("Assertions required; do not use -O")
    pin = META['desktop']
    patch = opts.patch.read_bytes()
    assert sha(patch) == META['candidate_sha256']
    def git(*args):
        return run('git', *args, cwd=opts.desktop)
    assert git('rev-parse',pin+'^{tree}').decode().strip() == META['base_tree']
    with tempfile.TemporaryDirectory(prefix='desktop-tool-ab-') as root:
        root = Path(root)
        ENV['TMPDIR'] = str(root)
        (root/'before').mkdir()
        (root/'after').mkdir()
        (root/'diff').mkdir()
        (root/'oracle.rs').write_bytes((HERE/'oracle.rs').read_bytes())
        base = root/'baseline'
        base.mkdir()
        run('git','init','--quiet',cwd=base)
        materialized = {}
        for src in ['README.md','src/tool_display/mod.rs','src/tool_display/tests.rs','src/tool_display/patch.rs',
                    'crates/diff/src/lib.rs','crates/diff/src/parse.rs','crates/diff/src/tests.rs']:
            data = git('show',pin+':'+src)
            if src in META['pinned_sources']:
                assert sha(data) == META['pinned_sources'][src]
            target = base/src
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(data)
            materialized[src] = data
            if src.startswith('src/tool_display/'):
                (root/'before'/target.name).write_bytes(data)
            if src.startswith('crates/diff/'):
                (root/'diff'/target.name).write_bytes(data)
        apply = ['git','apply','--whitespace=error-all']
        run(*apply,'--check','-',cwd=base,data=patch)
        run(*apply,'-',cwd=base,data=patch)
        assert not (base/'src/tool_display/patch.rs').exists()
        for name in ['mod.rs','tests.rs']:
            (root/'after'/name).write_bytes((base/'src/tool_display'/name).read_bytes())
        run(*apply,'--reverse','--check','-',cwd=base,data=patch)
        run(*apply,'--reverse','-',cwd=base,data=patch)
        assert all((base/src).read_bytes()==data for src,data in materialized.items())
        print('Pinned source materialized; patch applied and reversed with exact original bytes.', flush=True)
        if not opts.native:
            print('Source-only. No Rust code built or run.')
            return
        args = [opts.rustc,'--edition=2024','--test','--crate-name','desktop_tool_ab',
                '-Cdebuginfo=0','-Cstrip=symbols','-Copt-level=0','-Ccodegen-units=2','-Dwarnings']
        for path in opts.dep:
            args += ['-L','dependency='+str(path.resolve())]
        for name, path in [('serde',opts.serde),('serde_json',opts.serde_json)]:
            args += ['--extern',name+'='+str(path.resolve())]
        binary = root/'ab'
        print(run(opts.rustc,'--version',cwd=root).decode().strip(),flush=True)
        run(*args,'oracle.rs','-o',str(binary),cwd=root)
        log = run(str(binary),'--test-threads=1','--format=pretty',cwd=root)
        if opts.out:
            opts.out.write_bytes(log)
        names = {line[5:-7] for line in log.decode().splitlines() if line.startswith('test ') and line.endswith(' ... ok')}
        for module, test_names in [('before',META['same_order_test_map'].keys()),('after',META['same_order_test_map'].values())]:
            assert {module+'::tests::'+name for name in test_names} <= names
        assert len([name for name in names if name.startswith('diff::tests::')]) == 16
        assert {'ab_live_helpers','ab_patch_envelopes'} <= names
        assert len(names) == 46
        assert b'46 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out' in log
        print(log.decode(), end='')


if __name__ == '__main__':
    main()


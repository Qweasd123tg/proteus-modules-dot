"""Check a Desktop sidebar patch in isolation. No native build without --native."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import subprocess
import tempfile
from itertools import product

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


def truth_table():
    """Independent algebra check, not a Rust execution. Rows need not be unique."""
    cases = 0
    for n in range(11):
        for paths in product((False, True), repeat=n):
            for all_rows, opening, appearing in product((False, True), repeat=3):
                opening = all_rows and opening
                old = []
                hidden = 0
                for i, active in enumerate(paths):
                    # Only more_moving=false is ever supplied by the old panel.
                    if all_rows or i < 5 or active:
                        extra = opening and len(old) >= 5 and not active
                        old.append((i, appearing or extra))
                    else:
                        hidden += 1
                new = []
                skipped = 0
                for i, active in enumerate(paths):
                    extra = i >= 5 and not active
                    if all_rows or not extra:
                        new.append((i, appearing or (opening and extra)))
                    else:
                        skipped += 1
                assert (hidden, old) == (skipped, new)
                cases += 1
    assert cases == 16376
    print('Boolean model only: 16,376/16,376 calls agree (sizes 0..10, every active-path mask).')


def prepare(root, src, before, after):
    def put(name, text):
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
    put('oracle.rs', (HERE/'oracle.rs').read_text())
    for name in ('order', 'sessions'):
        put(name+'.rs', src['src/'+name+'.rs'])
    put('identity.rs', src['crates/tabs/src/identity.rs'])
    tabs = src['crates/tabs/src/lib.rs']
    put('keys.rs', span(tabs,'const CHAT_PREFIX:', '/// Tab id of an extension') +
        span(tabs,'pub fn chat(session_dir:', 'pub fn is_chat('))
    put('summary.rs', span(src['src/conversations.rs'],
        '#[derive(Clone, Debug, PartialEq, Eq)]\npub struct ConversationSummary {','/// Refresh metadata'))
    sl = src['src/ui/panels/session_list.rs']
    sr = src['src/ui/panels/session_row.rs']
    # Derives on the fixture-only item types allow direct equality on every field.
    put('look_order.rs', '#[derive(Debug, PartialEq, Eq)]\n'+
        span(sr,'#[derive(Clone, Copy)]\npub(super) struct Look {', 'impl Workspace {')+
        '#[derive(Debug)]\n'+span(sl,'#[derive(PartialEq, Eq)]\npub(super) enum OrderGroup {',
                                   '#[derive(PartialEq, Eq)]\npub(super) struct LayoutSlot {'))
    put('open.rs', 'impl List {\n'+span(sl,'    pub(super) fn project_open(', '    pub(super) fn toggle_project(').replace('pub(super) fn', 'fn')+'}\n')
    put('items.rs', '#[derive(Debug, PartialEq, Eq)]\n'+span(before,'enum Item {','impl ProjectCount {').replace(
        '#[derive(Clone, Copy)]','#[derive(Clone, Copy, Debug, PartialEq, Eq)]'))
    put('layout.rs',span(before,"struct SessionLayout<'a> {",'impl Workspace {'))
    put('motion_keys.rs',span(before,'fn fold_key(', 'fn heading('))
    put('before/project_rows.rs', src['src/ui/panels/sessions/project_rows.rs'])
    for side, panel in [('before',before), ('after',after)]:
        if side == 'before':
            helpers = span(panel, 'mod project_rows;', '/// How long after the list arrives')
            test = ''
        else:
            helpers = span(panel,'const PROJECT_ROWS:', '/// How long after the list arrives') + span(panel,'fn visit_project_rows(', 'enum Item {')
            test = span(panel,'    #[::core::prelude::v1::test]\n    fn active_nested_root_stays_visible',
                          '    #[::core::prelude::v1::test]\n    fn show_more_keeps')
        loop = span(panel,'        for (index, project) in listing.projects.iter().enumerate() {',
                           '        if layout.searching {\n            if !listing.archived.is_empty()')
        put(side+'.rs','use super::*;\n'+helpers+'\n'+test+'\n'+
            'impl Panel {\n    pub(super) fn '+side+'''(&self, listing: &Listing, current: Option<&ChatKey>,
               limit: usize, cx: &App) -> (Vec<Item>, usize, Option<usize>) {
        let mut layout = SessionLayout { current, branches: &self.session_list.branches,
            searching: !self.session_list.search.is_empty(), at: Instant::now(),
            limit, ordinal: 0, first_match: None };
        let mut items = Vec::new();
'''+loop+'''
        (items, layout.ordinal, layout.first_match)
    }
}
''')


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('desktop', type=Path)
    args.add_argument('patch', type=Path)
    args.add_argument('--native', action='store_true')
    args.add_argument('--rustc', default='rustc')
    args.add_argument('--dep', type=Path, action='append', default=[])
    for arg in ('serde', 'serde-json', 'uuid', 'out'):
        args.add_argument('--'+arg, type=Path)
    opts = args.parse_args()
    if not __debug__:
        raise SystemExit("Assertions required; do not use -O")
    if opts.native and not (opts.serde and opts.serde_json and opts.uuid):
        args.error('Provide --serde, --serde-json, --uuid and --dep for matching dependencies.')
    patch = opts.patch.read_bytes()
    assert sha(patch) == META['candidate_sha256']
    pin = META['desktop']
    git = lambda *a: run('git',*a,cwd=opts.desktop)
    assert git('rev-parse',pin+'^{tree}').decode().strip() == META['base_tree']
    with tempfile.TemporaryDirectory(prefix='desktop-project-rows-') as tmp:
        root = Path(tmp)
        ENV['TMPDIR'] = tmp
        base = root / 'pinned'
        base.mkdir()
        run('git','init','--quiet',cwd=base)
        sources = {}
        for path,digest in META['pinned_sources'].items():
            data = git('show',pin+':'+path)
            assert sha(data) == digest
            sources[path] = data.decode()
            target = base/path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        a='src/ui/panels/sessions.rs'
        b='src/ui/panels/sessions/project_rows.rs'
        old = sources[a]
        apply=['git','apply','--whitespace=error-all']
        run(*apply,'--check','-',cwd=base,data=patch)
        run(*apply,'-',cwd=base,data=patch)
        new = (base/a).read_text()
        assert not (base/b).exists()
        more='            if !layout.searching && (project.rows.len() > PROJECT_ROWS || has_more) {'
        cfg='#[cfg(test)]\nmod tests {'
        assert span(old,'enum Item {','            let mut visible_roots = 0;') == span(new,'enum Item {','            let hidden = visit_project_rows(')
        assert span(old,more,cfg)==span(new,more,cfg)
        moved = span(new,'    #[::core::prelude::v1::test]\n    fn active_nested_root_stays_visible',
                         '    #[::core::prelude::v1::test]\n    fn show_more_keeps')
        assert old.split(cfg)[1]==new.split(cfg)[1].replace(moved,'')
        assert old.count('project_rows::visit(&project.rows, all, false,')==1
        assert 'more_moving' not in new and 'visible_roots' not in new
        prepare(root,sources,old,new)
        run(*apply,'--reverse','--check','-',cwd=base,data=patch)
        run(*apply,'--reverse','-',cwd=base,data=patch)
        assert all((base/p).read_bytes()==text.encode() for p,text in sources.items())
        print('Pinned source materialized, changed regions bounded; original bytes restored.')
        truth_table()
        if not opts.native:
            print('Source-only. No Rust compilation or execution, no GPUI.')
            return
        command = [opts.rustc,'--edition=2024','--test','--crate-name','project_rows_ab',
                   '-Cdebuginfo=0','-Cstrip=symbols','-Copt-level=0','-Ccodegen-units=2','-Dwarnings']
        for dep in opts.dep:
            command += ['-L','dependency='+str(dep.resolve())]
        for name in ('serde','serde_json','uuid'):
            command += ['--extern',name+'='+str(getattr(opts,name).resolve())]
        print(run(opts.rustc,'--version',cwd=root).decode().strip(),flush=True)
        binary = root / 'ab'
        run(*command,'oracle.rs','-o',str(binary),cwd=root)
        log=run(str(binary),'--test-threads=1','--format=pretty',cwd=root)
        assert b'24 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out' in log
        for name in ('project_list_trace','active_nested_root_stays_visible_without_becoming_an_extra',
                     'active_nested_root_precedes_animation_extras'):
            assert (name+' ... ok').encode() in log
        if opts.out:
            opts.out.write_bytes(log)
        print(log.decode(),end='')


if __name__=='__main__':
    main()


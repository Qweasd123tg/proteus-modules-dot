"""Run with python3 contract.py BEFORE_DIR AFTER_DIR OUTPUT_DIR; source trees left unchanged."""
import hashlib, os, pathlib, tempfile, subprocess, sys, shutil,filecmp
here=pathlib.Path(__file__).resolve().parent
out=pathlib.Path(sys.argv[3]).resolve()
out.mkdir(exist_ok=True,parents=True)
env=dict(os.environ,CARGO_INCREMENTAL="0",CARGO_PROFILE_TEST_DEBUG="0",RUST_TEST_THREADS="1")
env['CARGO_TARGET_DIR']=os.environ.get('ARCH137_SCRATCH_TARGET', str(out/'target'))
for side,src in zip(('before','after'),sys.argv[1:3]):
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        tree=pathlib.Path(tmp)/'fixture'
        shutil.copytree(src,tree,ignore=shutil.ignore_patterns('.git','target'))
        d=tree/'packages/git/src'
        panel=d/'panel.rs'
        old='amend: bool,' in (d/'main.rs').read_text()
        assert old == (side=='before')
        helpers='let (n, c) = Counts::scan(g.changes.list("entries"));g.commit_editor(true,n,model::suggestion(c))'
        if "fn commit_editor(&self, has_head: bool, counts: Counts<'_>)" in panel.read_text():
            helpers='g.commit_editor(true,Counts::scan(g.changes.list("entries")))'
        with panel.open('a') as file:
            print('\n#[cfg(test)] pub(super) fn arch137_editor(g:&Git)->Value{'+helpers+'}',file=file)
        with (d/'tests.rs').open('a') as file:
            probe=(here/'contract.rs').read_text().replace('ARCH137_ENABLED','g.amend' if old else 'g.amend()')
            probe=probe.replace('ARCH137_SET_LOADING', ('g.amend=true;' if old else '')+'g.draft=AmendDraft::Loading;')
            print('\n'+probe,file=file)
        result=out/(side+'.jsonl')
        env['ARCH137_OUT']=str(result)
        for args in [['clean','-p','extension-git','-p','proteus-extension'],['test','--locked','-j2','-p','extension-git','--bin','git','arch137_amend_contract']]:
            subprocess.run(['cargo',args[0],'--offline',*args[1:]],env=env,cwd=tree,check=True)
        with result.open('rb') as f: digest=hashlib.file_digest(f,'sha256').hexdigest()
        with result.open('rb') as f: count=sum(1 for _ in f)
        print(side,count,result.stat().st_size,digest,flush=True)
        assert count==7*729+24+128
assert filecmp.cmp(out/'before.jsonl',out/'after.jsonl',shallow=False)

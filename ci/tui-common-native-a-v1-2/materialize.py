"""Recreate exact phase proofs from a clean public TUI checkout. No compiler."""
from pathlib import Path
import hashlib,json,os,re,shutil,subprocess,sys
BASE='ce0fb189766649bf7780018b6e11c98e517b1fb9'
CLI='packages/cli-rs/'
STAGES={
 'static':{
  'candidate':'9b1fb12ec295b60f0e56144b2be0ac59794d220fd0ed0910bc6a0a140ef7bc8f',
  'plan':'b8b2fdb4420ebeb8093712291aeb075dd82eb3a61143b73a5f9c78abcff5df50',
  'patch_paths':['crates/ui/src/select.rs'],
  'phase':'static-fuzzy/phase-v2.1',
 },
 'draft':{
  'candidate':'b86a34f234fa1e788120025f3e9ce56d5c33f6c0c8d665f590d0173831a1e40d',
  'plan':'c435d2e630119ce460068931da54dd39a95c436acef9f004a94bd62e8c9cb827',
  'patch_paths':['crates/tui/src/prompt/attach.rs','crates/tui/tests/all/attach.rs'],
  'phase':'phase-v1-1',
 },
 'markdown':{
  'candidate':'04ef4ae37e3a4ee729c2db6795b84f59ed4650eb3d3e128d11955d632cecdad1',
  'plan':'e14e70c84932d254c1e41dd712c1adc3ecb8879388cec5d538fb54ccd296c717',
  'patch_paths':['crates/api/src/client.rs','crates/api/tests/all/api.rs','crates/tui/src/routes/session/actions.rs',
                 'crates/tui/src/routes/session/actions/markdown_export.rs','crates/tui/tests/all/actions.rs'],
  'new_paths':['crates/tui/src/routes/session/actions/markdown_export.rs'],
  'phase':'phase-v1',
 },
}
CUSTOM=('extract.py','main.rs','guard.py','native_manifest.py','plan.json')
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def content_sha(b):return hashlib.sha256(b).hexdigest()
def git_env():
    # Local source proof has no network or authenticated operation.
    env={k:os.environ[k]for k in ('PATH','TMPDIR')if k in os.environ}
    env.update({'GIT_CONFIG_NOSYSTEM':'1','GIT_CONFIG_GLOBAL':'/dev/null','GIT_TERMINAL_PROMPT':'0',
                'PYTHONDONTWRITEBYTECODE':'1','LC_ALL':'C','LANG':'C','TZ':'UTC'})
    return env
def git(root,*args):return subprocess.check_output(['git','-C',str(root),*args],env=git_env())
def clean(root):
    assert git(root,'rev-parse','HEAD').decode().strip()==BASE
    assert not git(root,'status','--porcelain=v1','--untracked-files=all')
    assert sha(root/CLI/'Cargo.lock')=='09771dfa222e7ebdd07d001c254871ce5e83a7992c5b4be0cc0e7ee5bd36f5c1'
def source(src,rel):
    p=src/CLI/rel
    assert p.is_file() and not p.is_symlink(),rel
    b=p.read_bytes()
    assert b==git(src,'show',f'{BASE}:{CLI}{rel}'),rel
    return b
def put(p,b):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb')as f:f.write(b)
def patch_check(src,work,patch,spec):
    # All patch paths known and only the new Markdown module may be absent.
    touched=re.findall(r'^diff --git a/(\S+) b/(\S+)$',patch.read_text(),flags=re.M)
    paths=[CLI+x for x in spec['patch_paths']]
    assert touched==[(x,x) for x in paths],touched
    added={CLI+x for x in spec.get('new_paths',[])}
    before={}
    work.mkdir()
    for p in paths:
        if p in added:
            assert not (src/p).exists()
        else:
            before[p]=source(src,p.removeprefix(CLI));put(work/p,before[p])
    subprocess.run(['git','-C',str(work),'init','-q'],env=git_env(),check=True)
    def apply(*args):
        subprocess.run(['git','-C',str(work),'apply',*args,str(patch)],env=git_env(),check=True)
    apply('--check','--whitespace=error-all');apply('--whitespace=error-all')
    after={p:(work/p).read_bytes() for p in paths}
    assert {p.relative_to(work).as_posix() for p in work.rglob('*') if p.is_file() and '.git' not in p.relative_to(work).parts}==set(paths)
    apply('--reverse','--check');apply('--reverse')
    for p,b in before.items():assert (work/p).read_bytes()==b,p
    assert all(not(work/p).exists()for p in added)
    return before,after
def materialize(src,inputs,root,receipt):
    clean(src);root.mkdir()
    result={}
    for name,spec in STAGES.items():
        inp=inputs/name
        assert {p.name for p in inp.iterdir()}==set(CUSTOM)|{'candidate.patch'}
        assert sha(inp/'candidate.patch')==spec['candidate']
        assert sha(inp/'plan.json')==spec['plan']
        plan=json.loads((inp/'plan.json').read_text())
        assert plan['head']==BASE and plan['candidate_sha256']==spec['candidate']
        stage=root/name;phase=stage/spec['phase'];phase.mkdir(parents=True)
        proof=stage/'source-proof';proof.mkdir()
        patch=phase.parent/'candidate.patch';put(patch,(inp/'candidate.patch').read_bytes())
        before,after=patch_check(src,stage/'isolated-patch-check',patch,spec)
        for f in CUSTOM:
            put(phase/f,(inp/f).read_bytes())
        for f in plan['sources']:(phase/f).parent.mkdir(parents=True,exist_ok=True)
        if name=='static':
            files={
                'Cargo.before.lock':source(src,'Cargo.lock'),
                'fuzzy.rs':source(src,'crates/ui/src/fuzzy.rs'),
                'accents.rs':source(src,'crates/ui/src/fuzzy/accents.rs'),
                'select.before.rs':before[CLI+'crates/ui/src/select.rs'],
                'select.after.rs':after[CLI+'crates/ui/src/select.rs'],
            }
        elif name=='draft':
            files={
                'AGENTS.md':source(src,'AGENTS.md'),'Cargo.lock':source(src,'Cargo.lock'),
                'attach.before.rs':before[CLI+'crates/tui/src/prompt/attach.rs'],
                'attach.after.rs':after[CLI+'crates/tui/src/prompt/attach.rs'],
                'generated.mod.rs':source(src,'crates/api/src/generated/mod.rs'),
                'model.rs':source(src,'crates/tui/src/media/model.rs'),
                'path.rs':source(src,'crates/util/src/path.rs'),
                'ui-attach.rs':source(src,'crates/ui/src/prompt_input/attach.rs'),
            }
        else:
            files={
                'AGENTS.md':source(src,'AGENTS.md'),'Cargo.lock':source(src,'Cargo.lock'),
                'session_list.rs':source(src,'crates/tui/src/dialogs/session_list.rs'),
            }
            for directory,rows in [('before',before),('after',after)]:
                for p,b in rows.items():put(stage/directory/p,b)
        assert set(files)==set(plan['proof_sources'])
        for file,b in files.items():
            assert content_sha(b)==plan['proof_sources'][file],(name,file)
            put(proof/file,b)
        for file,h in plan.get('staged_sources',{}).items():assert sha(stage/file)==h,(name,file)
        subprocess.run([sys.executable,'-B',str(phase/'extract.py')],cwd=phase,env=git_env(),check=True)
        actual={p.relative_to(phase).as_posix():sha(p)for p in phase.rglob('*')if p.is_file()}
        assert actual=={**plan['sources'],'plan.json':spec['plan']},(name,actual)
        assert not (phase/'fresh-output').exists()
        result[name]={'phase':str(phase),'candidate_sha256':spec['candidate'],'plan_sha256':spec['plan'],
                      'phase_files':actual,'proof_sources':plan['proof_sources'],
                      'patch_before':{p:content_sha(b)for p,b in before.items()},
                      'patch_after':{p:content_sha(b)for p,b in after.items()}}
    clean(src)
    with receipt.open('x')as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    return result
if __name__=='__main__':
    assert len(sys.argv)==5,'SOURCE INPUTS STAGES RECEIPT'
    materialize(*(Path(p).resolve()for p in sys.argv[1:]))

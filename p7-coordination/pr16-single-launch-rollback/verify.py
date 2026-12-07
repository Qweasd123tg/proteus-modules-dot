"""Small native A/B, using built Core dependencies. No Cargo or network at run time."""
import argparse, hashlib, json, os, pathlib, shutil, subprocess, tempfile

p=argparse.ArgumentParser()
for key in ('source','deps','rustc','scratch'):
    p.add_argument('--'+key,required=True,type=pathlib.Path)
p.add_argument('--tree',required=True)
a=p.parse_args()
here=pathlib.Path(__file__).resolve().parent
git=lambda *args: subprocess.check_output(['git','-C',str(a.source.resolve()),*args])
prefix='crates/proteus-core/src/core/agent_control/'
names=['history.rs','model_options.rs',*['collaboration/'+f+'.rs' for f in ('mod','message','reservation','control','spec')]]
blobs={f:git('show',a.tree+':'+prefix+f) for f in names}
patch=here/'0001-single-owner-launch-rollback.patch'
assert hashlib.sha256(patch.read_bytes()).hexdigest()=='b328f86c14db80e50f8b1989e8e0c0fd64ea4a146e8d45b74e4e9a67635a2ddd'
deps=a.deps.resolve()
# Exact dependency artifacts used in this comparison; refuse a mixed build.
hashes={
    'proteus_contracts':'c958e2e510b4744111a30ff2a6c1cc16cfcf82f327d34ee7d22a9a1dcb7d96df',
    'anyhow':'01a4ded22674af8e87437ab7b24436f02bc0c97d12f5033bc84ce47cd2a1a66e',
    'async_trait':'be47447c09dceecac154186ba32507471af871cef6e712bdb3dc35fa5e2d0c21',
    'serde_json':'34992d597ee9fe5a8381722df07c986844b5e3eb44daa581bbe7a1e5b2edb3ef',
    'tokio':'26113aee2b5dcb54d5c45ab5124a0a8f11c32981ea98f932647aa3d3bdaa8ff2',
}
args=[]
for crate,want in hashes.items():
    ext='so' if crate=='async_trait' else 'rlib'
    hits=[t for t in deps.glob('lib'+crate+'-*.'+ext) if hashlib.sha256(t.read_bytes()).hexdigest()==want]
    if not hits: raise SystemExit('missing recorded dependency '+crate)
    args+=['--extern',crate+'='+str(hits[0])]
check={}
for side in ('before','after'):
    if shutil.disk_usage(a.scratch).free < (2*1024+30)*1024**2:
        raise SystemExit('need 2 GiB + 30 MiB scratch before isolated link')
    with tempfile.TemporaryDirectory(dir=a.scratch.resolve()) as d:
        d=pathlib.Path(d); src=d/'agent_control'; (src/'collaboration').mkdir(parents=True)
        for f,b in blobs.items(): (src/f).write_bytes(b)
        if side=='after':
            subprocess.run(['git','apply','--no-index','-p5',str(patch)],cwd=d,check=True)
        with (src/'collaboration/mod.rs').open('a') as h:h.write('\nmod fixture; pub(super) use fixture::run;\n')
        shutil.copyfile(here/'fixture.rs',src/'collaboration/fixture.rs'); shutil.copyfile(here/'harness.rs',d/'harness.rs')
        # Counters only; no scheduler interleaving, waiter manipulation or state changes.
        ctl=src/'collaboration/control.rs'; lines=ctl.read_text().splitlines(True); out=[]
        for line in lines:
            out.append(line)
            for method,variable in [('release_reservation','RELEASES'),('abort_followup','ABORTS')]:
                if 'pub(super) fn '+method+'(' in line:
                    assert line.rstrip().endswith('{')
                    out.append('        crate::'+variable+'.fetch_add(1, std::sync::atomic::Ordering::Relaxed);\n')
        ctl.write_text(''.join(out))
        subprocess.run([str(a.rustc.resolve()),'--edition','2024','-C','debuginfo=0','-C','codegen-units=1',
                        '-C','strip=debuginfo','-L','dependency='+str(deps),*args,'harness.rs','-o','probe'],
                       cwd=d,env={**os.environ,'TMPDIR':str(d)},check=True)
        got=json.loads(subprocess.check_output([str(d/'probe')],cwd=d,timeout=10))
        n=2 if side=='before' else 1
        assert got=={'fresh_rollback':n,'missing_task_rollback':n,'followup_host_error_rollback':n,'final_generation':2,'host_calls':4}, got
        check[side]=got
print(json.dumps({'tree':a.tree,'results':check},sort_keys=True))

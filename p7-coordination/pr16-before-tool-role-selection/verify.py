"""Local benign equivalence: one pre-tool canonicalization, two equally allowed read-only/no-effect leaf profiles."""
import argparse,hashlib,json,os,shutil,subprocess,sys,tempfile,time
from pathlib import Path
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def pin(p,h):
    assert sha(p)==h,(p,sha(p),h)
    return p
def replace(s,a,b):
    assert s.count(a)==1,(a,s.count(a))
    return s.replace(a,b)
def rows(p):
    return [json.loads(x) for x in p.read_bytes().split(b'\n')[:-1] if x] if p.exists() else []
def run(a):
    root=Path(__file__).resolve().parent; rec=a.recovery.resolve()
    base=rec/'p7-workflow-strategy-native.EiRVSIw2/publication'
    original=rec/'p6-quota-slot.C7p9H5XP'; native=rec/'p6-http-fence-exact-native.78oFEWYB'
    tree='e670a2191d609b67217d59d967c0edbce3f9876c'; receipt=json.loads((native/'native.json').read_text())
    assert receipt['tree']==tree
    bins={'cli':pin(native/'proteus','f9a77af47db05e20242a4152e14b7aaadf77ad4daec6625fc18fc3512bae3d49'),
          'storage':pin(rec/'p8-sse-checked.111R85zT/proteus-session-storage-module-p5','9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06'),
          'reference':pin(rec/'pr11ah-reference/target/debug/proteus-reference-module','2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c')}
    node=pin(Path(shutil.which('node')),'acbe4b8d9153b841ed0697cbfc4f93e767386620edb745ab9358306c0a6f31aa')
    data=pin(original/'verify.py','bc092f7178d2a9145e446d6991d859eeefc1337b6fff438e70a866b9b225243f').read_text()
    ns={'__file__':str(original/'verify.py'),'__name__':'quota_profile'}; exec(compile(data,'quota_profile','exec'),ns)
    worker=pin(original/'worker.py','45d9d388b098beacccceb4c0f9df71447779cc0f97c8e0e768f095a2cad1692d').read_text()
    worker=replace(worker,'call["args"]==make(label)["args"]','call["args"].get("agent_type") in ("alpha","beta") and call["args"]==dict(make(label)["args"],agent_type=call["args"]["agent_type"])')
    worker=replace(worker,'{"id":call["id"],"label":label}', '{"id":call["id"],"label":label,"role":call["args"]["agent_type"]}')
    child=pin(original/'child_exec.py','0479a7c7cb175367a7da9f6ae45a283d86066f70066648653868d2c75554b0c6').read_text()
    child=replace(child,'profile != here / "alpha.json"','profile not in (here / "alpha.json", here / "beta.json")')
    par=pin(base/'parallel.py','a35b6476c8c3a2da08250097412282d0164a817ec7e1c9e1fae23018b695a8e6').read_text()
    par=replace(par,'    denied(c,t)\n','')
    sup=pin(base/'support.py','83cdfaa64332ecb8507020bfeebc192f75f65ac2ce818e0f911ed91c1f5fee36').read_bytes()
    def source(path):
        return subprocess.check_output(['git','-C',str(native/'proof.git'),'show',tree+':'+path])
    results=[]
    for mode in ('unchanged','canonicalize'):
        assert min(shutil.disk_usage(p).free for p in [root,Path('/tmp')])>=2**31
        with tempfile.TemporaryDirectory(dir=root,prefix='witness-') as d:
            top=Path(d); wd=top/'workspace';wd.mkdir()
            (top/'worker.py').write_text(worker);(top/'parallel.py').write_text(par);(top/'support.py').write_bytes(sup)
            (top/'child_exec.py').write_text(child);(top/'child_exec.py').chmod(0o700);(top/'core.path').write_text(str(bins['cli']))
            (top/'component_runtime.py').write_bytes(source('examples/modules/component_runtime.py'))
            for name in ('worker.mjs','hooks.mjs','validation.mjs'):
                (top/name).write_bytes(source('examples/modules/hook-process/'+name))
            shutil.copyfile(root/'entry.mjs',top/'entry.mjs')
            leaf=ns['cfg'](bins,top,'leaf',[]);roles=[]
            for name in ('alpha','beta'):
                dest=top/(name+'.json');dest.write_text(json.dumps(leaf,sort_keys=True))
                roles.append({'name':name,'description':'local inert fixture','config':str(dest),'max_processes':2,'parallel_safe':True,'timeout_ms':16000})
            assert (top/'alpha.json').read_bytes()==(top/'beta.json').read_bytes()
            profile=ns['cfg'](bins,top,'parent',roles);profile['agent_control']['max_parallel']=2
            profile['components']['w']={'command':sys.executable,'args':['-B',str(top/'parallel.py')],'exports':{'workflow':{'parallel':{}}}}
            profile['components']['h']={'command':str(node),'args':[str(top/'worker.mjs')],'exports':{'hook':{'canonical':{}}}}
            profile['modules'].update(workflow='parallel',hooks=['canonical'],hook_events={'canonical':['before_tool']})
            profile['module_config']['hook']={'canonical':{'entry':str(top/'entry.mjs'),'settings':{'mode':mode}}}
            (top/'parent.json').write_text(json.dumps(profile))
            env={k:str(wd) for k in ('HOME','PROTEUS_HOME','XDG_CONFIG_HOME','XDG_DATA_HOME','XDG_CACHE_HOME','XDG_STATE_HOME','TMPDIR')}
            env.update(PATH='/usr/bin:/bin',LANG='C')
            p=subprocess.Popen([str(bins['cli']),'--config',str(top/'parent.json'),'--cwd',str(wd),'--new-session','allowed role batch'],env=env,cwd=wd,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
            try:
                end=time.monotonic()+12
                while len(rows(wd/'entered.jsonl'))<2 and p.poll() is None and time.monotonic()<end:time.sleep(.008)
                observed=rows(wd/'entered.jsonl');(wd/'release').touch()
                stdout,stderr=p.communicate(timeout=12)
                assert p.returncode==0 and len(observed)==2 and 'done amber; done blue' in stdout,(stdout[-800:],stderr[-1000:],observed)
                launch={v['pid']:v['label'] for v in rows(top/'attempts.jsonl')}
                effective={v['label']:launch[v['core_pid']] for v in observed}
                expected={'amber':'beta' if mode=='canonicalize' else 'alpha','blue':'alpha'}
                assert effective==expected and len(launch)==2
                policy=rows(wd/'decisions.jsonl'); seen=rows(wd/'canonical.jsonl'); ret=json.loads((wd/'results.json').read_text())
                assert len(seen)==len(policy)==2 and len(set(ret['ids']))==2
                assert {x['label']:x['role'] for x in policy}=={x['label']:x['effective'] for x in seen}==expected
                assert {x['label']:x['id'] for x in policy}=={x['label']:x['id'] for x in seen}==dict(zip(('amber','blue'),ret['ids']))
                events=[r['event'] for r in rows(top/'parent-events.jsonl')]; ss=[e['SubagentStarted'] for e in events if 'SubagentStarted' in e]; es=[e['SubagentFinished'] for e in events if 'SubagentFinished' in e]
                assert len(ss)==len(es)==2 and {e['child_thread_id'] for e in ss}=={e['child_thread_id'] for e in es} and all(e['status']=='completed' for e in es)
                results.append({'mode':mode,'effective_roles_by_label':effective,'two_live_before_release':True,'hook_policy_spawn_correlated':True,'ordered_results':ret['texts'],'unique_started_finished_pairs':2})
            finally:
                (wd/'release').touch(exist_ok=True)
                if p.poll() is None:p.terminate();p.communicate(timeout=10)
    print(json.dumps({'tree':tree,'core_sha256':receipt['elf_sha256'],'cases':results},sort_keys=True,indent=2))
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--recovery',type=Path,required=True);run(ap.parse_args())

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
    if not __debug__: raise RuntimeError('Assertions must be enabled; do not use Python -O')
    from cfg import cfg
    root=Path(__file__).resolve().parent
    tree='e670a2191d609b67217d59d967c0edbce3f9876c' if a.variant=='baseline' else '12e8809fd78fb548faf5c722d5f9ffb180fad9f5'
    bins={k:getattr(a,k).resolve(strict=True) for k in ('cli','reference','storage')}
    pin(bins['cli'],a.cli_sha)
    pin(bins['reference'],a.reference_sha)
    pin(bins['storage'],a.storage_sha)
    node=pin(Path(shutil.which('node')),a.node_sha)
    worker=pin(root/'quota_worker.py','45d9d388b098beacccceb4c0f9df71447779cc0f97c8e0e768f095a2cad1692d').read_text()
    worker=replace(worker,'call["args"]==make(label)["args"]','call["args"].get("agent_type") in ("alpha","beta") and call["args"]==dict(make(label)["args"],agent_type=call["args"]["agent_type"])')
    worker=replace(worker,'{"id":call["id"],"label":label}', '{"id":call["id"],"label":label,"role":call["args"]["agent_type"]}')
    worker=replace(worker,'        row(wd/"entered.jsonl"','        row(wd/"temporal.jsonl", "start:"+label)\n        row(wd/"entered.jsonl"')
    worker=replace(worker,'        text="done "+label','        row(wd/"temporal.jsonl", "leave:"+label)\n        text="done "+label')
    child=pin(root/'quota_child.py','0479a7c7cb175367a7da9f6ae45a283d86066f70066648653868d2c75554b0c6').read_text()
    child=replace(child,'profile != here / "alpha.json"','profile not in (here / "alpha.json", here / "beta.json")')
    par=pin(root/'parallel.py','a35b6476c8c3a2da08250097412282d0164a817ec7e1c9e1fae23018b695a8e6').read_text()
    par=replace(par,'    denied(c,t)\n','')
    sup=pin(root/'support.py','83cdfaa64332ecb8507020bfeebc192f75f65ac2ce818e0f911ed91c1f5fee36').read_bytes()
    def source(path):
        return pin(a.core/path,{'examples/modules/component_runtime.py': '1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048', 'examples/modules/hook-process/worker.mjs': '731299aafcb7cf2745c1d77e0da6287b2a3a79d612df3d572e32c33b84a4d4c2', 'examples/modules/hook-process/hooks.mjs': '692a956bd033d69d83bf40eb855ef6cc6406b3d831db58edc44fb4de0d69c94f', 'examples/modules/hook-process/validation.mjs': '14dd7139012f84140edff1804c2d5325d0b0c0168471c7a3d9e221b141e4149c'}[path]).read_bytes()
    results=[]
    for mode in ('canonicalize','unchanged','absent'):
        serial = a.variant=='candidate' and mode!='absent'
        assert min(shutil.disk_usage(p).free for p in [a.scratch,Path('/tmp')])>2**31
        with tempfile.TemporaryDirectory(dir=a.scratch,prefix='witness-') as d:
            top=Path(d); wd=top/'workspace';wd.mkdir()
            (top/'worker.py').write_text(worker);(top/'parallel.py').write_text(par);(top/'support.py').write_bytes(sup)
            (top/'child_exec.py').write_text(child);(top/'child_exec.py').chmod(0o700);(top/'core.path').write_text(str(bins['cli']))
            (top/'component_runtime.py').write_bytes(source('examples/modules/component_runtime.py'))
            for name in ('worker.mjs','hooks.mjs','validation.mjs'):
                (top/name).write_bytes(source('examples/modules/hook-process/'+name))
            shutil.copyfile(root/'entry.mjs',top/'entry.mjs')
            leaf=cfg(bins,top,'leaf',[]);roles=[]
            for name in ('alpha','beta'):
                dest=top/(name+'.json');dest.write_text(json.dumps(leaf,sort_keys=True))
                roles.append({'name':name,'description':'local inert fixture','config':str(dest),'max_processes':2,'parallel_safe':True,'timeout_ms':16000})
            assert (top/'alpha.json').read_bytes()==(top/'beta.json').read_bytes()
            profile=cfg(bins,top,'parent',roles);profile['agent_control']['max_parallel']=2
            profile['components']['w']={'command':sys.executable,'args':['-B',str(top/'parallel.py')],'exports':{'workflow':{'parallel':{}}}}
            profile['components']['h']={'command':str(node),'args':[str(top/'worker.mjs')],'exports':{'hook':{'canonical':{}}}}
            profile['modules'].update(workflow='parallel',hooks=['canonical'],hook_events={'canonical':['before_tool']})
            profile['module_config']['hook']={'canonical':{'entry':str(top/'entry.mjs'),'settings':{'mode':mode}}}
            if mode=='absent':
                del profile['components']['h'],profile['modules']['hooks'],profile['modules']['hook_events'],profile['module_config']['hook']
            (top/'parent.json').write_text(json.dumps(profile))
            env={k:str(wd) for k in ('HOME','PROTEUS_HOME','XDG_CONFIG_HOME','XDG_DATA_HOME','XDG_CACHE_HOME','XDG_STATE_HOME','TMPDIR')}
            env.update(PATH='/usr/bin:/bin',LANG='C')
            p=subprocess.Popen([str(bins['cli']),'--config',str(top/'parent.json'),'--cwd',str(wd),'--new-session','allowed role batch'],env=env,cwd=wd,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
            try:
                end=time.monotonic()+12
                # Candidate with an active hook releases upon first entry; only the parallel controls require two.
                required = 1 if serial else 2
                while len(rows(wd/'entered.jsonl'))<required and p.poll() is None and time.monotonic()<end:time.sleep(.008)
                before_release=rows(wd/'entered.jsonl')
                with (wd/'temporal.jsonl').open('a') as f: f.write(json.dumps("release")+"\n")
                (wd/'release').touch()
                stdout,stderr=p.communicate(timeout=12)
                observed=rows(wd/'entered.jsonl')
                trace=rows(wd/'temporal.jsonl')
                assert len(before_release)==required and p.returncode==0, (before_release,trace,stdout[-800:],stderr[-1000:])
                if serial:
                    assert trace==['hook:amber','start:amber','release','leave:amber','hook:blue','start:blue','leave:blue'],trace
                else:
                    assert all(trace.index('start:'+k)<trace.index('release')<trace.index('leave:'+k) for k in ('amber','blue')),trace
                    if mode!='absent':
                        assert all(trace.index('hook:'+k)<trace.index('start:'+k) for k in ('amber','blue')),trace
                    else:
                        assert not any(x.startswith('hook:') for x in trace),trace
                assert p.returncode==0 and len(observed)==2 and 'done amber; done blue' in stdout,(stdout[-800:],stderr[-1000:],observed)
                launch={v['pid']:v['label'] for v in rows(top/'attempts.jsonl')}
                effective={v['label']:launch[v['core_pid']] for v in observed}
                expected={'amber':'beta' if mode=='canonicalize' else 'alpha','blue':'alpha'}
                assert effective==expected and len(launch)==2
                policy=rows(wd/'decisions.jsonl'); seen=rows(wd/'canonical.jsonl'); ret=json.loads((wd/'results.json').read_text())
                assert len(policy)==2 and len(set(ret['ids']))==2
                assert {x['label']:x['role'] for x in policy}==expected
                expected_ids=dict(zip(('amber','blue'),ret['ids']))
                assert {x['label']:x['id'] for x in policy}==expected_ids
                if mode!='absent':
                    assert len(seen)==2 and {x['label']:x['effective'] for x in seen}==expected
                    assert {x['label']:x['id'] for x in seen}==expected_ids
                else:
                    assert seen==[]
                events=[r['event'] for r in rows(top/'parent-events.jsonl')]; ss=[e['SubagentStarted'] for e in events if 'SubagentStarted' in e]; es=[e['SubagentFinished'] for e in events if 'SubagentFinished' in e]
                assert len(ss)==len(es)==2 and {e['child_thread_id'] for e in ss}=={e['child_thread_id'] for e in es} and all(e['status']=='completed' for e in es)
                lifecycle = [(k,x['role'],x['child_thread_id']) for event in events for k,x in event.items() if k in ('SubagentStarted','SubagentFinished')]
                kinds=['start' if k=='SubagentStarted' else 'finish' for k,_,_ in lifecycle]
                if serial:
                    assert kinds==['start','finish','start','finish'] and lifecycle[0][2]==lifecycle[1][2] and lifecycle[2][2]==lifecycle[3][2] and lifecycle[0][2]!=lifecycle[2][2]
                    assert [lifecycle[0][1],lifecycle[2][1]]==[expected['amber'],expected['blue']]
                else:
                    assert kinds==['start','start','finish','finish']
                results.append({'mode':mode,'parent_lifecycle':kinds,'effective_roles_by_label':effective,'live_before_release':len(before_release),'order':trace,'policy_and_spawn_roles_correlated':True,'hook_ids_correlated':mode!='absent','ordered_results':ret['texts'],'unique_started_finished_pairs':2})
            finally:
                (wd/'release').touch(exist_ok=True)
                if p.poll() is None:p.terminate();p.communicate(timeout=10)
    print(json.dumps({'expected_variant_tree':tree,'core_sha256':a.cli_sha,'reference_sha256':a.reference_sha,'storage_sha256':a.storage_sha,'node_sha256':a.node_sha,'cases':results},sort_keys=True,indent=2))
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    for name in ('cli','reference','storage','core','scratch'): ap.add_argument('--'+name,type=Path,required=True)
    ap.add_argument('--reference-sha',default='2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c');ap.add_argument('--storage-sha',default='9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06');ap.add_argument('--node-sha',default='acbe4b8d9153b841ed0697cbfc4f93e767386620edb745ab9358306c0a6f31aa')
    ap.add_argument('--cli-sha',required=True)
    ap.add_argument('--variant',choices=['baseline','candidate'],required=True)
    run(ap.parse_args())

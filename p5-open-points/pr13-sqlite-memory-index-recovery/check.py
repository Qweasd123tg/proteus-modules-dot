"""Real headless Core and SQLite worker, synthetic catalog-incompatible clone only."""
import argparse, hashlib, json, os, pathlib, resource, shutil, signal, sqlite3, subprocess, time

a=argparse.ArgumentParser(description=__doc__)
for key in ('cli','memory','reference','storage','runtime','witness','scratch'):
    a.add_argument('--'+key, type=pathlib.Path, required=True)
p=a.parse_args()
assert __debug__
pins={
 'cli':'ffa487ec763dea94d6c85404d5e4c4eaa527beb3d4a1b3a1370d1fe9174d9d52',
 'memory':'f3a16460d2e5441b092285c1b6855ee500243c1bb981388ff0fe022a737daf8a',
 'reference':'2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c',
 'storage':'9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06',
 'runtime':'1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048',
 'witness':'bb2429e1de1d9639e8f45b46a1a51756aa3fb8962fde464d7d33efd18ad8281d'}
root=p.scratch.resolve(strict=True)
assert root.is_dir() and not any(root.iterdir()), root
def disk():
    free=[shutil.disk_usage(x).free for x in (root,'/tmp')]
    assert min(free)>=2*1024**3, free
    return free
before_free=disk()
def sha(file):
    with file.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()
paths={k:getattr(p,k).resolve(strict=True) for k in pins}
for k, expected in pins.items():
    assert sha(paths[k])==expected, k
    if k in ('witness','runtime'):
        shutil.copyfile(paths[k],root/paths[k].name)
mark='matrixf0e1d2c3b4a59687'; content=mark+' A'
base=root/'healthy'; variant=root/'missing-fts'; results=[]
def mk(spot):
    spot.mkdir(); (spot/'tmp').mkdir()
    cfg={'active_provider':'fake','providers':{'fake':{'provider':'fake','model':'fake-tool-model'}},'tools':{'enabled':['remember_fact']},'modules':{'workflow':'state_fixture','policy':'ask_write','context':'simple','session_storage':'jsonl'},'components':{'driver':{'command':'/usr/bin/python3','args':['-B',str(root/'witness.py')],'exports':{'workflow':{'state_fixture':{}}}},'ref':{'command':str(paths['reference']),'exports':{'policy':{'ask_write':{}},'context':{'simple':{}},'model':{'fake':{}}}},'storage':{'command':str(paths['storage']),'exports':{'session_storage':{'jsonl':{}}}},'memory':{'command':str(paths['memory']),'cwd':str(spot),'exports':{'tool':{'sqlite_memory':{}},'context_provider':{'sqlite_memory':{}}}}},'module_config':{'policy':{'ask_write':{'allow':['remember_fact'],'ask_before':[]}},'model':{'fake':{'implementation':'fake'}},'context':{'simple':{'memory_provider':'sqlite_memory','max_search_results':0}}}}
    (spot/'profile.json').write_text(json.dumps(cfg)+'\n')
def limit():
    resource.setrlimit(resource.RLIMIT_FSIZE,(4*1024**2,4*1024**2))
def run(spot,label,task,expected):
    env=dict(PATH='/usr/bin:/bin',LANG='C',TMPDIR=str(spot/'tmp'),**{k:str(spot) for k in ('HOME','XDG_CONFIG_HOME','XDG_CACHE_HOME','XDG_STATE_HOME','XDG_DATA_HOME','PROTEUS_HOME')})
    argv=[str(paths['cli']),'--config',str(spot/'profile.json'),'--cwd',str(spot),'--new-session',task]
    log=root/(label+'.log')
    with log.open('wb') as file:
        process=subprocess.Popen(argv,stdin=subprocess.DEVNULL,stdout=file,stderr=file,cwd=spot,env=env,start_new_session=True,preexec_fn=limit)
        try:
            process.wait(timeout=22)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid,signal.SIGKILL)
            process.wait()
            raise
    out=log.read_text()
    records=[json.loads(x[8:]) for x in out.splitlines() if x.startswith('WITNESS ')]
    assert process.returncode==0 and records and all(r==expected for r in records),(label, process.returncode, records, out[-1400:])
    results.append({'case':label,'exit':process.returncode,'observed':records[0]})
def db(spot): return spot/'.proteus'/'memory.sqlite'
def snapshot(spot):
    path=db(spot)
    conn=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)
    try:
        names=conn.execute("SELECT name FROM sqlite_schema WHERE name IN ('memory_items_ai','memory_items_ad','memory_fts') ORDER BY name").fetchall()
        facts=conn.execute("SELECT id,kind,content,metadata,created_at FROM memory_items ORDER BY id").fetchall()
        indexed=conn.execute("SELECT rowid FROM memory_fts WHERE memory_fts MATCH ?",(mark,)).fetchall() if ('memory_fts',) in names else None
    finally:
        conn.close()
    return {'sha256':sha(path),'facts':facts,'fts_objects':[x[0] for x in names],'match_rowids':indexed}

mk(base); mk(variant)
run(base,'01-healthy-stock-remember','store '+content,{'write':True})
seed=snapshot(base)
assert len(seed['facts'])==1 and seed['facts'][0][1:4]==('fact',content,'{"scope":"fixture"}')
assert seed['match_rowids']==[(1,)]
assert not any(db(base).parent.glob('memory.sqlite-*'))
db(variant).parent.mkdir(); shutil.copyfile(db(base),db(variant))
assert sha(db(variant))==seed['sha256']
conn=sqlite3.connect(db(variant))
try:
    conn.executescript('BEGIN IMMEDIATE; DROP TRIGGER memory_items_ai; DROP TRIGGER memory_items_ad; DROP TABLE memory_fts; COMMIT;')
finally:
    conn.close()
stripped=snapshot(variant)
assert stripped['facts']==seed['facts'] and stripped['fts_objects']==[] and stripped['match_rowids'] is None
expected=[{'content':content,'source':'memory:fact','metadata':{'scope':'fixture'}}]
run(base,'02-healthy-stock-recall',mark,expected)
healthy_after=snapshot(base)
assert healthy_after==seed
run(variant,'03-partial-catalog-stock-recall',mark,[])
recreated=snapshot(variant)
assert recreated['sha256']!=stripped['sha256']
assert recreated['facts']==stripped['facts'] and recreated['fts_objects']==healthy_after['fts_objects'] and recreated['match_rowids']==[]
run(variant,'04-partial-catalog-stock-reopen',mark,[])
reopened=snapshot(variant)
assert reopened==recreated
after_free=disk()
doc={'scope':'headless synthetic workspaces; genuine reference context and pinned ordinary SQLite memory worker',
     'core_tree':'b657aa95ab8ef9e92f8a7f65aa19925a17960733','memory_worker_tree':'514a470985cd13473e3a8b7d5d915c087f1f8f01',
     'sha256':pins,'observed':results,'healthy':healthy_after,'partial_before':stripped,'partial_after':reopened,
     'free_bytes_workspace_tmp_before':before_free,'free_bytes_workspace_tmp_after':after_free}
(root/'result.json').write_text(json.dumps(doc, indent=2)+'\n')

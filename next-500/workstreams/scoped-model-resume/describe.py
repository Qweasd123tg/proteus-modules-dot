from pathlib import Path
from tempfile import TemporaryDirectory
import contextlib, json, select, subprocess, sys
fixture=Path('crates/proteus-core/tests/fixtures/process_model.py').resolve()
@contextlib.contextmanager
def worker(path):
    with subprocess.Popen([sys.executable,'-B',str(fixture)],text=True,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,cwd=path.parent,env={'PATH':'/usr/bin:/bin','PYTHONDONTWRITEBYTECODE':'1'}) as p:
        def exchange(id,method,params):
            p.stdin.write(json.dumps(dict(jsonrpc='2.0',id=id,method=method,params=params))+'\n')
            p.stdin.flush()
            assert select.select([p.stdout],[],[],3)[0],(method,p.pid)
            out=json.loads(p.stdout.readline())
            assert out['id']==id
            return out
        descriptor={'adapter_id':'fixture-1','capabilities':{},'hosted_tools':[],'session_options':[]}
        init=exchange('h:1:0','initialize',dict(protocol_version='proteus.component/v1',component_id='model-worker',exports=[
          dict(slot='model',module_id='second',contract_version='v1',composition='select_one',host_features=['model.catalog.v1'],
               module_config={'catalog_path':str(path),'describe_from_catalog':True,'descriptor':descriptor})
        ]))
        assert 'result' in init,init
        def describe(seq):
            id=f'h:1:{seq}'
            return exchange(id,'describe',dict(export={'slot':'model','module_id':'second'},
                lineage={'root_invocation_id':id,'parent_invocation_id':None,'depth':0},
                params={'model':{'provider':'second','model':'second-other'}}))
        try: yield p.pid,describe
        finally: p.stdin.close()
def set_models(path, ids):
    path.write_text(json.dumps({'models':[{'id':x} for x in ids]}))
with TemporaryDirectory(prefix='proteus-resume-probe-') as td:
    path=Path(td)/'catalog.json'
    set_models(path,['second-other'])
    with worker(path) as (p,describe):
        accepted=describe(1)
        set_models(path,[])
        same_worker=describe(2)
        with worker(path) as (q,describe_other):
            distinct_worker=describe_other(1)
    assert accepted['result']['adapter_id']=='fixture-1', accepted
    assert (p!=q and same_worker['error']['message']==distinct_worker['error']['message']=='unsupported model second-other')
    print('Same request initially returns descriptor; after fixture catalog removal, same retained worker and second fresh worker both reject it.')
    print('This is a raw local process model RPC witness, not an AppServer startup or a measurement of current bind counts.')

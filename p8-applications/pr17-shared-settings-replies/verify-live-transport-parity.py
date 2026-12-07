"""Native old/new HTTP/stdio parity on four disposable, synthetic profiles."""
import hashlib, http.client, json, os, secrets, select, subprocess, sys, tempfile, tomllib, urllib.parse
from pathlib import Path

source, baseline, candidate, reference, storage = (Path(p).resolve(strict=True) for p in sys.argv[1:])
cases = [
    {'type':'set_model','id':'model', 'model':'  fake-other-model  '},
    {'type':'set_reasoning_effort','id':'effort', 'effort':'high'},
    {'type':'set_reasoning_enabled','id':'disabled', 'enabled':False},
    {'type':'set_reasoning_effort','id':'clear','effort':None},
    {'type':'set_reasoning_enabled','id':'enabled', 'enabled':True},
    {'type':'set_model','id':'invalid', 'model':'   '},
    {'type':'set_permission_mode','id':'plan','mode':'plan'},
    {'type':'config_summary','id':'settings'},
]
shutdown={'type':'shutdown','id':'stop'}
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def reply_stdio(base, root, env, messages):
    p = subprocess.run(base + ['server','stdio'],cwd=root,env=env,text=True,capture_output=True,
                       input=''.join(json.dumps(x)+'\n' for x in [*messages,shutdown]),timeout=40,check=True)
    by_id={}
    for raw in p.stdout.splitlines():
        x=json.loads(raw)
        if x.get('type')=='response':
            assert x['id'] not in by_id
            by_id[x['id']]=x
    assert by_id['stop']['ok'] is True
    return [by_id[m['id']] for m in messages]

def reply_http(base, root, env, journal):
    token = secrets.token_hex(24)
    with subprocess.Popen(base + ['server','http','--host','127.0.0.1','--port','0','--token',token,'--ready-stdout'],
                          env=env,cwd=root,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL,text=True) as p:
        try:
            assert select.select([p.stdout],[],[],12)[0], 'HTTP readiness deadline'
            ready=json.loads(p.stdout.readline())
            origin=urllib.parse.urlsplit(ready['origin'])
            assert ready['type']=='http_ready' and origin.hostname=='127.0.0.1'
            uri='/request?'+urllib.parse.urlencode({'session_dir':str(journal.parent)})
            conn=http.client.HTTPConnection(origin.hostname,origin.port,timeout=15)
            def post(path,value):
                conn.request('POST',path,body=json.dumps(value),headers={'Content-Type':'application/json','Authorization':f'Bearer {token}'})
                a=conn.getresponse()
                assert a.status==200, (value,a.status,a.read())
                return json.load(a)
            try:
                results=[post(uri,x) for x in cases]
                direct=post('/mode',{'id':'plan','session_dir':str(journal.parent),'mode':'plan'})
                assert direct==results[6], (direct,results[6])
                assert post('/request',shutdown)['ok'] is True
                assert p.wait(timeout=10)==0
            finally:
                conn.close()
            return results
        finally:
            if p.poll() is None:
                p.terminate()
                try:
                    p.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    p.kill(); p.wait()

def normalized(obj, root, journal):
    # Replace temporary filesystem spelling, but retain all meaningful wire fields.
    return json.loads(json.dumps(obj).replace(str(journal.parent),'<session-dir>').replace(str(root),'<workspace>'))

def exercise(cli, transport):
    with tempfile.TemporaryDirectory(prefix='setting-wire-', dir=os.environ.get('PROTEUS_TEST_SCRATCH')) as tmp:
        root=Path(tmp)
        config=tomllib.loads((source/'examples/configs/proteus.one-component.example.toml').read_text())
        config.pop('instructions',None)
        config['components']['reference-agent']['command']=str(reference)
        config['components']['session-storage']['command']=str(storage)
        conf=root/'profile.json'; conf.write_text(json.dumps(config))
        env={k:str(root) for k in ('HOME','XDG_CONFIG_HOME','XDG_STATE_HOME','XDG_CACHE_HOME','TMPDIR')}
        env.update(PATH=os.defpath, LANG='C', TZ='UTC')
        base=[str(cli),'--config',str(conf),'--cwd',str(root)]
        seed=subprocess.run(base+['--new-session','a synthetic greeting'],env=env,cwd=root,text=True,
                            stdin=subprocess.DEVNULL,capture_output=True,timeout=35,check=True)
        assert 'Fake final answer.' in seed.stdout
        journal,=root.rglob('journal.jsonl')
        old=sha(journal)
        base+=['--resume-session',str(journal.parent)]
        out=reply_stdio(base,root,env,cases) if transport=='stdio' else reply_http(base,root,env,journal)
        for actual, request in zip(out,cases,strict=True):
            assert actual['id']==request['id']
            assert actual['ok']==(request['id']!='invalid'), (request,actual)
        assert out[0]['output']['model']=='  fake-other-model  '
        assert out[1]['output']=={'effort':'high'} and out[2]['output']=={'enabled':False}
        assert out[3]['output']=={'effort':None} and out[4]['output']=={'enabled':True}
        assert 'model name must not be empty' in out[5]['error'] and out[5]['output'] is None
        assert out[6]['output']=={'mode':'plan'}
        [cold]=reply_stdio(base,root,env,[{'type':'config_summary','id':'cold'}])
        assert cold['ok'] is True and 'fake-other-model' in json.dumps(cold['output'])
        assert sha(journal)==old and len(list(root.rglob('journal.jsonl')))==1
        print(f'PASS {cli.name} {transport}: seven mutation/rejection replies, summary and cold read, unchanged journal',flush=True)
        return normalized([*out,cold],root,journal)

result={f'{mode}/{wire}':exercise(cli,wire) for mode,cli in [('baseline',baseline),('candidate',candidate)] for wire in ('stdio','http')}
def different(a,b,at=''):
    if type(a) is type(b) is dict:
        return [(k,'missing') for k in a.keys()^b.keys()] + [v for k in a.keys()&b.keys() for v in different(a[k],b[k],f'{at}.{k}')]
    if type(a) is type(b) is list and len(a)==len(b):
        return [v for i,(x,y) in enumerate(zip(a,b)) for v in different(x,y,f'{at}[{i}]')]
    return [] if a==b else [(at,str(a)[:100],str(b)[:100])]
base=result['baseline/stdio']
for path,replies in result.items():
    diff=different(base,replies)
    assert not diff, (path,diff)
print('PASS: four real CLI transports/build combinations; all nine normalized replies match')

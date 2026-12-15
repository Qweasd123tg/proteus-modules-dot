"""Compare installed OpenCode and Pi Go adapters. Only generated fixture data and mocked fetch."""
import hashlib, json, os, select, sqlite3, subprocess, sys, tempfile
from pathlib import Path

PRELOAD = r'''
import { appendFileSync, readFileSync } from "node:fs";
const resetsAt="2026-11-15T00:00:00.000Z";
const meter=percent=>({status:"ok",percent,resetsAt});
const window={usage:{rolling:meter(5),weekly:meter(12),monthly:meter(51)}};
const rule={ruleID:"example",limitDollars:15,spentDollars:6,scope:"each",per:"set",
    coverage:"all",models:[],vendors:[],picked:true,shared:false,resetsAt};
const endpoints = new Map([
   ["https://opencode.ai/zen/go/v1/usage", "usage"],
   ["https://opencode.ai/console/api/policies/current-budgets", "budgets"],
]);
const log = row => appendFileSync("trace", row+"\n");
Date.now = () => 1720000000000;
globalThis.fetch = async (url, options) => {
    if (String(url.url ?? url)==="https://models.opencode.ai/api.json") {
        log("catalog");return new Response(readFileSync("seed.json"),{headers:{"Content-Type":"application/json"}});
    }
    const kind=endpoints.get(String(url));
    const key=options?.headers?.Authorization;
    if (!kind || !/^Bearer fixture-[a-z]+$/.test(key) || options.headers.Accept !== "application/json") {
        log("unexpected");
        throw Error("unexpected fetch");
    }
    const label=key.slice("Bearer fixture-".length);
    log(kind+":"+label);
    const signal=options.signal;
    if (label === "wait") {
        if (signal.aborted) throw signal.reason;
        return new Promise((_,reject) => signal.addEventListener("abort",()=>{
            log("aborted:"+kind);reject(signal.reason);
        }, {once:true}));
    }
    if (label === "denied" && kind==="usage") return new Response("fixture-secret",{status:401});
    if (label === "partial" && kind==="budgets") return new Response("fixture-secret",{status:403});
    if (label === "offline" && kind==="usage") throw Error("fixture-secret");
    const body=kind==="usage" ? window : [rule];
    return new Response(JSON.stringify(body));
};
'''

def run(prefix, mode):
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        (root / 'fixture.mjs').write_text(PRELOAD)
        (root / 'trace').touch()
        seeds=prefix/"share/opencode-runtime/model/opencode-provider/catalog-seeds"
        if mode=="opencode":(root/"seed.json").write_bytes(next(seeds.glob("opencode-go.*.json")).read_bytes())
        def trace(): return (root / 'trace').read_text().splitlines()
        env=dict(PATH=os.environ['PATH'],HOME=temp,PI_CODING_AGENT_DIR=str(root/'pi'),XDG_DATA_HOME=str(root/'data'),
            XDG_CONFIG_HOME=str(root/'config'), XDG_CACHE_HOME=str(root/'cache'),TZ='UTC',LANG='C.UTF-8',
            NODE_OPTIONS='--import='+(root/'fixture.mjs').as_uri())
        exe = "pi" if mode.startswith('pi') else "opencode"
        if mode!='pi-no-key':env["OPENCODE_API_KEY"]="fixture-env"
        if exe=="pi":
            configs = {'pi_codex':{'implementation':'openai-codex' if mode=='pi-codex' else 'opencode-go'}}
        else:
            configs={name:dict(provider="opencode-go",api_key="fixture-"+key) for name,key in [
                ("first","one"),("second","one"),("partial","partial"),("denied","denied"),("offline","offline"),("wait","wait")]}
            configs.update({"zen":dict(provider="opencode"),"db":dict(provider="opencode-go",database_path="synthetic.db")})
            db=sqlite3.connect(root/'synthetic.db')
            db.execute('CREATE TABLE credential(id TEXT PRIMARY KEY,integration_id TEXT,value TEXT,active INTEGER,time_created INTEGER)')
            def store(payload):
                db.execute('DELETE FROM credential')
                if payload is not None:
                    db.execute("INSERT INTO credential VALUES('1','opencode-go',?,1,1)",(json.dumps(payload),))
                db.commit()
            store(dict(type='key',key='fixture-original'))
        exports=[dict(slot='model',module_id=name,contract_version='v1',composition='select_one',
                      module_config=conf,host_features=['model.catalog.v1','model.quota.v1']) for name,conf in configs.items()]
        frames=[]
        with (root/'error').open('wb') as err,subprocess.Popen([prefix/('bin/proteus-'+exe+'-module')],cwd=root,
                 env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err) as p:
            def send(method,params,slot=None,cancel=False):
                rid='h:1:'+str(len(frames))
                if slot is not None:params={'export':dict(slot='model',module_id=slot),'lineage':dict(root_invocation_id=rid,parent_invocation_id=None,depth=0),'params':params}
                def write(**kwargs):
                    p.stdin.write(json.dumps(dict(jsonrpc='2.0',**kwargs)).encode()+b'\n'); p.stdin.flush()
                write(id=rid,method=method,params=params)
                if cancel:write(method='$/cancelRequest',params=dict(invocation_id=rid,cause='user'))
                assert select.select([p.stdout],[],[],20)[0], mode
                raw=p.stdout.readline()
                assert raw and b'fixture-' not in raw, (root/'error').read_text()[-300:]
                out=json.loads(raw)
                assert out['id']==rid
                frames.append(raw)
                return out
            def q(name,expected=None,cancel=False):
                out=send('quota',None,name,cancel)
                if expected:
                    assert out['error']['message']==expected,out
                    assert out['error']['code']==(-32800 if cancel else -32000),out
                else:
                    result=out['result']
                    assert result['observed_at']==1720000000 and len(result['buckets'][0]['windows'])==3 and result['plan']=='OpenCode Go'
                    if name=='partial':
                        assert len(result['buckets'])==1 and '403' in result['notices'][0]
                    else:
                        assert len(result['buckets'])==2 and not result['notices']
                return out
            try:
                init=send("initialize",dict(protocol_version='proteus.component/v1',component_id='quota',exports=exports))
                declared=init['result']['exports']
                assert len(declared)==len(configs)
                for d in declared:
                    assert ('model.quota.v1' in d['module_features'])==(d['module_id']!='zen' and mode!='pi-codex')
                if mode=='pi':
                    q('pi_codex');q('pi_codex')
                    assert sorted(trace())==['budgets:env','usage:env']
                if mode=='pi-no-key':
                    q('pi_codex','OpenCode Go API key unavailable')
                    assert not trace()
                if mode=='pi-codex':
                    q('pi_codex','Quota discovery is unsupported by this Pi provider')
                    assert not trace()
                if mode=='opencode':
                    q('first');q('first');q('second');q('partial')
                    q('denied','OpenCode quota returned HTTP 401');q('offline','OpenCode quota request failed')
                    q('zen','OpenCode quota is unsupported for this provider')
                    q('db');q('db')
                    store(dict(type='key',key='fixture-rotated'))
                    q('db')
                    store(dict(type='oauth',methodID="oauth",access='fixture-secret',refresh='fixture-secret',expires=100))
                    q('db','OpenCode Go credentials unavailable')
                    store(dict(type='key',key=''))
                    q('db','OpenCode Go credentials unavailable')
                    store(None)
                    q('db')
                    q('wait','Invocation canceled: user',cancel=True)
                    q('first')
                    labels=['one','one','partial','denied','offline','original','rotated','env']
                    expected=sorted(['catalog']+[kind+':'+k for k in labels for kind in ['usage','budgets']])
                    got=trace()
                    assert sorted(row for row in got if not row.endswith(':wait') and not row.startswith('aborted:'))==expected,got
                    assert sorted(row for row in got if row.endswith(':wait')) in ([],['budgets:wait','usage:wait'])
                    assert sorted(row.split(':')[1] for row in got if row.startswith('aborted:'))==sorted(row.split(':')[0] for row in got if row.endswith(':wait'))
                    db.close()
                p.stdin.close();assert p.wait(timeout=15)==0 and not p.stdout.read()
            finally:
                if p.poll() is None:p.kill();p.wait()
        return b''.join(frames),trace()
if __name__=='__main__':
    prefixes=[Path(v).resolve() for v in sys.argv[1:]]
    total=b''
    for mode in ['opencode','pi','pi-codex','pi-no-key']:
        reference=None
        for p in prefixes:
            value=run(p,mode)
            if reference is None: reference=value
            assert value==reference,(p,mode,value[1],reference[1])
        frames,calls=reference
        total+=frames
        print(mode,len(prefixes),frames.count(b'\n'),len(frames),hashlib.sha256(frames).hexdigest(),calls,flush=True)
    print('All',total.count(b'\n'),len(total),hashlib.sha256(total).hexdigest())

"""Compare two installed OpenCode workers. No network, tokens or provider logins."""
import hashlib, json, os, select, subprocess, sys, tempfile
from pathlib import Path

GO, ZEN = 'opencode-go', 'opencode'
FLASH, EXTRA = 'deepseek-v4.1-flash', 'only-in-refresh'
PRELOAD = """
import { registerHooks } from 'node:module';
import { readFileSync, writeFileSync } from 'node:fs';
globalThis.catalogChecks = {fetch: [], rows: 0, efforts: 0};
const stats = globalThis.catalogChecks;
process.on('exit', () => writeFileSync('counts.json', JSON.stringify(stats)));
globalThis.fetch = async request => {
    const url = String(request.url ?? request);
    stats.fetch.push(url);
    if (!['https://models.opencode.ai/api.json','https://example.invalid/api.json'].includes(url))
        throw Error('unplanned fetch');
    return new Response(readFileSync('refresh.json'), {headers:{'Content-Type':'application/json'}});
};
if (process.env.TRACE_ROWS) registerHooks({load(url, context, next) {
    const mod = next(url, context);
    if (!url.endsWith('/model/opencode-provider/catalog-presentation.mjs')) return mod;
    let source = String(mod.source);
    for (const [fn, key] of [['catalogEntry', 'rows'], ['reasoningFields', 'efforts']]) {
        const i = source.indexOf('export function ' + fn + '(');
        const j = source.indexOf(') {', i) + 3;
        if (i < 0 || j < 3) throw Error('unknown probe target: ' + fn);
        source = source.slice(0, j) + 'globalThis.catalogChecks.' + key + '++;' + source.slice(j);
    }
    return {...mod, source};
}});
"""

def catalog(prefix, mode):
    seeds = prefix / 'share/opencode-runtime/model/opencode-provider/catalog-seeds'
    result = {}
    for provider in (GO, ZEN):
        data = json.loads(next(seeds.glob(provider + '.*.json')).read_bytes())[provider]
        source = data['models']
        if mode in ('live', 'seed-first', 'empty'):
            for item in source.values():
                item['name'] = '↪ ' + item['id']
                item['reasoning_options'] = [{'type': 'effort', 'values': ['low']}]
            source[FLASH]['status'] = 'deprecated'
            source[EXTRA] = {**source[FLASH], 'id': EXTRA, 'name':'Only online', 'status':'beta'}
            source['no-chat'] = {**source[FLASH], 'id': 'no-chat', 'modalities':{'input':['text'],'output':['image']}}
            data['models'] = dict(reversed(source.items())) if mode!='empty' else {'no-chat':source['no-chat']}
        result[provider] = data
    return result

def worker(prefix, mode, trace):
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        (root / 'fixture.mjs').write_text(PRELOAD)
        body = json.dumps(catalog(prefix, mode), ensure_ascii=False)
        (root / 'refresh.json').write_text('{' if mode == 'fallback' else body)
        (root / 'local.json').write_text(body)
        env = {'HOME':temp, 'PATH':os.environ['PATH'], 'NODE_OPTIONS':'--import='+(root/'fixture.mjs').as_uri()}
        if trace: env['TRACE_ROWS'] = '1'
        configs = {p:{'provider':p} for p in (GO,ZEN)}
        if mode == 'live':
            configs.update({'custom':{'provider':GO,'models_file':str(root/'local.json'),'custom_route':True},
                            'explicit':{'provider':ZEN,'models_url':'https://example.invalid'}})
        exports = [dict(slot='model',module_id=k,contract_version='v1',composition='select_one',
                        module_config=cfg,host_features=['model.catalog.v1','model.quota.v1'])
                   for k,cfg in configs.items()]
        frames = []
        with (root/'stderr').open('wb') as err, subprocess.Popen([prefix/'bin/proteus-opencode-module'],
                cwd=root,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err) as p:
            def send(method, params, slot=None):
                rid = 'h:1:' + str(len(frames))
                if slot is not None:
                    params = {'export':{'slot':'model','module_id':slot},
                              'lineage':{'root_invocation_id':rid,'parent_invocation_id':None,'depth':0},'params':params}
                p.stdin.write(json.dumps(dict(jsonrpc='2.0',method=method,id=rid,params=params)).encode()+b'\n')
                p.stdin.flush()
                assert select.select([p.stdout],[],[],20)[0]
                raw=p.stdout.readline()
                assert raw,(root/'stderr').read_text()[-1400:]
                f = json.loads(raw)
                assert f['id']==rid, f
                frames.append(raw)
                return f
            try:
                init=send('initialize',dict(protocol_version='proteus.component/v1',component_id='compare',exports=exports))
                assert len(init['result']['exports'])==len(configs)
                rows=0
                for slot in configs:
                    def describe(model): return send('describe',{'model':{'model':model}},slot)
                    if mode in ('seed-first','fallback'):
                        assert describe(FLASH)['result']['adapter_id']=='opencode'
                    first=send('catalog',None,slot)
                    listing=first['result']['models']
                    index={item['id']:item for item in listing}
                    assert len(index)==len(listing) and 'no-chat' not in index
                    if mode=='empty':assert not listing
                    elif mode in ('live','seed-first'):
                        assert index[FLASH]['display_name']=='↪ '+FLASH and index[FLASH]['hidden']
                        assert index[EXTRA]['display_name']=='Only online'
                        assert index[FLASH]['reasoning_efforts']==(['low'] if slot in ('explicit','custom') else ['low','high','max']), (slot,index[FLASH])
                        assert 'result' in describe(EXTRA)
                        assert 'error' in describe('no-chat')
                    else:
                        assert index[FLASH]['reasoning_efforts']==['low','high','max']
                    if mode!='empty':assert 'result' in describe(FLASH)
                    assert 'error' in describe('no-such-model')
                    assert first['result']==send('catalog',None,slot)['result']
                    rows+=len(listing)*2
                p.stdin.close()
                assert p.wait(timeout=15)==0
            finally:
                if p.poll() is None:p.kill()
        sums=json.loads((root/'counts.json').read_bytes())
        assert sums['fetch']==['https://models.opencode.ai/api.json']*2+(['https://example.invalid/api.json'] if mode=='live' else []),sums
        if trace:assert sums['rows']==rows
        return b''.join(frames),sums

if __name__=='__main__':
    paths=[Path(x).resolve() for x in sys.argv[1:]]
    assert len(paths)>=2
    combined=b''
    for mode in ('live','seed-first','full','fallback','empty'):
        ref=None
        for trace in (False,True):
            counts=[]
            for i,prefix in enumerate(paths):
                frames,sums=worker(prefix,mode,trace)
                if ref is None:ref=frames
                assert ref==frames, (mode,i,'wire diff')
                if trace:
                    counts.append(sums['efforts'])
                    if i%2:assert sums['efforts']==sums['rows']
            if trace:
                print(mode,'frames',ref.count(b'\n'),'rows',sums['rows'],'efforts',counts,'fetches',len(sums['fetch']),flush=True)
        combined+=ref
    print('frames', combined.count(b'\n'), 'bytes',len(combined),'sha256',hashlib.sha256(combined).hexdigest())

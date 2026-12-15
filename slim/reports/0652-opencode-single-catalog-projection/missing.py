"""Simulate a missing bundled catalog only inside the temporary worker."""
from pathlib import Path
import catalog, json, sys, tempfile, subprocess, os, select, hashlib

pre = catalog.PRELOAD+"""
import fs from 'node:fs/promises';
import { syncBuiltinESMExports } from 'node:module';
const originalOpen = fs.open;
globalThis.catalogChecks.probes=0;
fs.open=async function(path, ...args){
    if (String(path).includes('catalog-seeds/')) {
        globalThis.catalogChecks.probes++;
        throw Error('unavailable local fixture');
    }
    return originalOpen.call(this,path,...args);
};
syncBuiltinESMExports();
"""
def run(prefix, mode):
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        (root/'refresh.json').write_text(json.dumps(catalog.catalog(prefix,mode)))
        (root/'fixture.mjs').write_text(pre)
        lines=[]
        env={'HOME':tmp,'PATH':os.environ['PATH'],'NODE_OPTIONS':'--import='+(root/'fixture.mjs').as_uri()}
        with subprocess.Popen([prefix/'bin/proteus-opencode-module'],cwd=root,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE) as p:
            try:
                def frame(method,params):
                    rid='h:2:'+str(len(lines))
                    if method!='initialize':
                        params={'export':{'slot':'model','module_id':'fixture'},'lineage':{'root_invocation_id':rid,'parent_invocation_id':None,'depth':0},'params':params}
                    p.stdin.write(json.dumps(dict(jsonrpc='2.0',id=rid,method=method,params=params)).encode()+b'\n')
                    p.stdin.flush()
                    assert select.select([p.stdout],[],[],15)[0]
                    line=p.stdout.readline()
                    assert line,p.stderr.read().decode()[-800:]
                    lines.append(line)
                    return json.loads(line)
                binding=dict(slot='model',module_id='fixture',contract_version='v1',composition='select_one',host_features=['model.catalog.v1'],module_config={'provider':catalog.GO})
                assert 'result' in frame('initialize',dict(protocol_version='proteus.component/v1',component_id='fixture',exports=[binding]))
                for _ in range(2):
                    f=frame('catalog',None)
                    if mode=='empty':assert f['result']['models']==[]
                    else:assert f['error']['message']=='OpenCode packaged model catalog is missing or invalid'
                assert frame('describe',{'model':{'model':catalog.FLASH}})['error']['message']=='OpenCode packaged model catalog is missing or invalid'
                p.stdin.close()
                assert p.wait(timeout=15)==0
            finally:
                if p.poll() is None:p.kill()
        counts=json.loads((root/'counts.json').read_text())
        assert counts['probes']==(1 if mode=='empty' else 3) and len(counts['fetch'])==1,counts
        return b''.join(lines)
if __name__=='__main__':
    results=[]
    for v in sys.argv[1:]:
        pieces=[run(Path(v).resolve(),mode) for mode in ['live','empty']]
        results.append(b''.join(pieces))
        assert results[-1]==results[0]
    print(len(results),'prefixes',results[0].count(b'\n'),'frames',len(results[0]),'bytes',hashlib.sha256(results[0]).hexdigest())

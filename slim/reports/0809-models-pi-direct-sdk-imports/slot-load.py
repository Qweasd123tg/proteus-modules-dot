"""Import admission and isolation for real packaged Pi worker; no workflow/network calls."""
from pathlib import Path
import json,os,subprocess,sys,tempfile

PRELOAD=r"""
import {Socket} from 'node:net';
import {appendFileSync} from 'node:fs';
import {registerHooks} from 'node:module';
globalThis.fetch=Socket.prototype.connect=()=>{appendFileSync('forbidden','!');throw Error('offline');};
registerHooks({load(url, ctx, next){
    const local=url.match(/\/workflow\/pi-runtime\/([^/]+\.mjs)$/);
    if(local) appendFileSync('loads',local[1]+'\n');
    return next(url,ctx);
}});
"""
KINDS=(("context","pi_context","select_one"),
       ("hook","pi_compact","ordered_many"),("workflow","pi_loop","select_one"))
WRAPPERS={"upstream.mjs","sdk-loop.mjs","sdk-context.mjs"}

def case(prefix,kind,valid):
    slot,module_id,composition=kind
    prefix=Path(prefix).resolve()
    with tempfile.TemporaryDirectory() as d:
        root=Path(d);preload=root/"preload.mjs";preload.write_text(PRELOAD)
        env=dict(HOME=d,PATH=os.environ["PATH"],LANG="C.UTF-8",TZ="UTC",PI_OFFLINE="1",
                 NODE_OPTIONS="--import="+preload.as_uri(),PI_CODING_AGENT_DIR=d+"/agent",
                 XDG_CONFIG_HOME=d+"/cfg",XDG_DATA_HOME=d+"/data",XDG_STATE_HOME=d+"/state",XDG_CACHE_HOME=d+"/cache")
        config=({"catalog_provider":"opencode-go"} if slot!="context" else {}) if valid else {"catalog_provider":"invalid-fixture"}
        manifest=dict(slot=slot,module_id=module_id,contract_version="v1",composition=composition,module_config=config,host_features=[])
        request=dict(jsonrpc="2.0",id="h:81:0",method="initialize",
                     params=dict(component_id="slot-fixture",protocol_version="proteus.component/v1",exports=[manifest]))
        p=subprocess.run([prefix/"bin/proteus-pi-module"],cwd=d,env=env,capture_output=True,
                         input=(json.dumps(request)+"\n").encode(),timeout=18)
        row=json.loads(p.stdout)
        assert row["id"]=="h:81:0" and not (root/"forbidden").exists(),p.stderr
        if valid:
            assert p.returncode==0 and row["result"]["exports"][0]["module_id"]==module_id,row
        else:
            assert p.returncode==1 and row["error"]["code"]==-32602 and "Invalid Pi export binding" in row["error"]["message"],row
        imports=set((root/"loads").read_text().splitlines()) if (root/"loads").exists() else set()
        return p.stdout,imports

def run(before,after):
    old=Path(before).name=="base"
    rank={"context":"context.mjs","workflow":"loop.mjs","hook":"compaction.mjs"}
    for kind in KINDS:
        slot=kind[0]
        for valid in (True,False):
            (out,a),(out2,b)=case(before,kind,valid),case(after,kind,valid)
            assert out==out2 and not b&WRAPPERS,(out,out2,b)
            if old:
                assert (b - {"sdk-sampling.mjs"})==(a - {"upstream.mjs"}) and "sdk-sampling.mjs" in b,(a,b)
            else:
                assert not (b - a),(a,b)
                expected={"sdk-loop.mjs"} if slot=="workflow" else {"sdk-context.mjs"} if slot=="context" else set()
                assert a-b==(expected if valid else set()),(slot,valid,a,b)
                assert all((file in b)==(slot==key and valid) for key,file in rank.items()),(slot,valid,b)
            print(Path(before).name,slot,valid,len(a),len(b),":",",".join(sorted(a-b)) or "-",flush=True)
if __name__=='__main__':
    run(*sys.argv[1:])

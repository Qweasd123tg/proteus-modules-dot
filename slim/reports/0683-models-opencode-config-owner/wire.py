"""Compare installed JSON-RPC workers with isolated HOME, synthetic catalogs and no network."""
import hashlib, json, os, select, subprocess, sys, tempfile
from pathlib import Path

GO="opencode-go"
ZEN="opencode"
OTHER="fixture-route"
FAKE="fixture-not-for-output"
BLOCK="""
import { Socket } from "node:net";
import { appendFileSync } from "node:fs";
globalThis.fetch=Socket.prototype.connect=()=>{appendFileSync("network-attempt","!"); throw Error("unexpected network");};
"""
INVALID=[
    {"provider":""},{"provider":None},{"provider":GO,"api_key":"  "},
    {"provider":GO,"database_path":False},{"provider":GO,"models_file":{}},
    {"provider":GO,"models_url":[]},{"provider":ZEN,"custom_route":"true"},
    {"provider":GO,"constructor":"unknown"},{"provider":OTHER,"__proto__":{}},
    {"provider":GO,"typo":None},
]

def catalog(provider,mid):
    return {provider:dict(id=provider,name="synthetic",env=[],npm="@ai-sdk/openai-compatible",api="http://127.0.0.1:1/v1",
                         models={mid:dict(id=mid,name=mid,release_date="2026-01-01",modalities=dict(input=["text"],output=["text"]),
                                          limit=dict(context=128000,output=8192),reasoning=True,reasoning_options=[dict(type="effort",values=["low"])],
                                          tool_call=True,cost=dict(input=0,output=0))})}

def run(prefix,bad):
    with tempfile.TemporaryDirectory() as home:
        root=Path(home)
        pre=root/"block.mjs";pre.write_text(BLOCK)
        env=dict(HOME=home,PATH=os.environ["PATH"],LANG="C.UTF-8",TZ="UTC",NODE_OPTIONS="--import="+pre.as_uri(),
                 XDG_CONFIG_HOME=home+"/config",XDG_DATA_HOME=home+"/data",XDG_CACHE_HOME=home+"/cache",XDG_STATE_HOME=home+"/state")
        configs={}
        for i,(name,provider,custom) in enumerate([
            ("work-go",GO,None),("zen",ZEN,None),("opencode-custom",ZEN,None),("opencode-custom-7",GO,False),
            ("custom-alias",GO,True),("arbitrary",OTHER,None),("second-go",GO,None),("opencode-custom-b",ZEN,None)]):
            mid="item-"+str(i)
            local=root/(FAKE+str(i)+".json")
            local.write_text(json.dumps(catalog(provider,mid)))
            cfg=dict(provider=provider,models_file=str(local))
            if i%2==0: cfg.update(api_key=FAKE+str(i),database_path=str(root/(FAKE+str(i)+".db")))
            if custom is not None: cfg.update(custom_route=custom)
            configs[name]=(cfg,mid)
        if bad is not None:
            configs={"valid-first":configs["work-go"],"invalid":(bad,None)}
        bindings=[dict(slot="model",module_id=name,contract_version="v1",composition="select_one",module_config=cfg,
                       host_features=["model.catalog.v1","model.quota.v1"]) for name,(cfg,_) in configs.items()]
        frames=[]
        with (root/"stderr").open("wb") as err, subprocess.Popen([prefix/"bin/proteus-opencode-module"],env=env,cwd=root,
                  stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err) as worker:
            def call(method,params=None,name=None):
                rid="h:1:"+str(len(frames))
                if name is not None:
                    params={"export":dict(slot="model",module_id=name),"params":params,
                            "lineage":dict(root_invocation_id=rid,parent_invocation_id=None,depth=0)}
                worker.stdin.write(json.dumps(dict(jsonrpc="2.0",id=rid,method=method,params=params)).encode()+b"\n")
                worker.stdin.flush()
                assert select.select([worker.stdout],[],[],20)[0]
                raw=worker.stdout.readline()
                assert raw,(root/"stderr").read_text()[-300:]
                assert FAKE.encode() not in raw and home.encode() not in raw
                answer=json.loads(raw)
                assert answer["id"]==rid
                frames.append(raw)
                return answer
            try:
                hello=call("initialize",dict(component_id="fixture",protocol_version="proteus.component/v1",exports=bindings))
                if bad is not None:
                    assert hello["error"]==dict(code=-32602,message="Invalid OpenCode model configuration"),hello
                else:
                    exports=hello["result"]["exports"]
                    assert [row["module_id"] for row in exports]==list(configs)
                    for i,entry in enumerate(exports):
                        name=entry["module_id"];cfg,mid=configs[name]
                        fields=entry["config_schema"]["fields"]
                        assert [f["key"] for f in fields]==["provider","api_key"]
                        assert fields[1]["value"]["secret"] and fields[1]["default"] is None
                        assert fields[0]["value"]["type"]==("string" if i in (2,4,5) else "enum")
                        assert ("model.quota.v1" in entry["module_features"])==(cfg["provider"]==GO)
                        first=call("catalog",None,name)
                        assert [r["id"] for r in first["result"]["models"]]==[mid],first
                        desc=call("describe",dict(model=dict(model=mid)),name)
                        assert desc["result"]["capabilities"]["max_input_tokens"]==128000,desc
                        foreign=call("describe",dict(model=dict(model="item-"+str((i+1)%8))),name)
                        assert "unavailable" in foreign["error"]["message"]
                        assert first["result"]==call("catalog",None,name)["result"]
                        assert "Unsupported OpenCode model operation" in call("unknown",None,name)["error"]["message"]
                worker.stdin.close()
                assert worker.wait(timeout=10)==int(bad is not None)
                assert not worker.stdout.read()
            finally:
                if worker.poll() is None: worker.kill()
        assert not (root/"network-attempt").exists() and not list(root.glob("*.db"))
        return b"".join(frames)

if __name__=="__main__":
    assert len(sys.argv)>=3
    base=None
    for arg in sys.argv[1:]:
        prefix=Path(arg).resolve()
        data=b"".join(run(prefix,case) for case in [None,*INVALID])
        if base is None:base=data
        assert data==base
        print(prefix.name,1+len(INVALID),data.count(b"\n"),len(data),hashlib.sha256(data).hexdigest(),flush=True)

"""Exercise the existing read-only catalog error/refresh route with local fixtures."""
import http.client, json, os, secrets, select, subprocess, sys, tempfile, tomllib
from pathlib import Path
from urllib.parse import urlencode, urlsplit
source, cli, reference, storage = (Path(s).resolve(strict=True) for s in sys.argv[1:])
flags="tools parallel_tool_calls freeform_tools streaming json_schema system_role developer_role cache_hints reasoning_config image_input file_input".split()
with tempfile.TemporaryDirectory(prefix="catalog-picker-") as tmp:
    root=Path(tmp)
    config=tomllib.loads((source/"examples/configs/proteus.one-component.example.toml").read_text())
    config.pop("instructions",None)
    config["components"]["reference-agent"]["command"]=str(reference)
    config["components"]["reference-agent"]["exports"].pop("model")
    config["components"]["session-storage"]["command"]=str(storage)
    config["active_provider"]="probe"
    config["providers"]={"probe":{"provider":"external","model":"selected","stream":False,
                                  "reasoning":{"effort":"high"}}}
    config["components"]["external-model"]={
        "command":"python3",
        "args":["-B",str(source/"crates/proteus-core/tests/fixtures/process_model.py")],
        "exports":{"model":{"external":{"timeout_ms":4000}}}}
    catalog=root/"missing-then-present.json"
    config["module_config"]["model"]={"external":{
        "descriptor":{"adapter_id":"local-catalog-probe","capabilities":{
            **{"supports_"+k:k in {"tools","system_role","developer_role"} for k in flags},
            "provider_hosted_tools":[],"max_input_tokens":16000,"max_output_tokens":2048},
            "hosted_tools":[]},"catalog_path":str(catalog)}}
    profile=root/"config.json"; profile.write_text(json.dumps(config))
    original=profile.read_bytes()
    env={k:str(root) for k in ("HOME","PROTEUS_HOME","PROTEUS_CONFIG_HOME","XDG_CONFIG_HOME","XDG_CACHE_HOME",
                               "XDG_DATA_HOME","XDG_STATE_HOME","TMPDIR")}
    env.update(PATH=os.defpath,LANG="C")
    token=secrets.token_hex(20)
    cli_cmd=[str(cli),"--config",str(profile),"--cwd",str(root),"--new-session","server","http",
             "--host","127.0.0.1","--port","0","--token",token,"--ready-stdout"]
    with tempfile.TemporaryFile(mode="w+") as err:
        with subprocess.Popen(cli_cmd,cwd=root,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                              stderr=err,text=True) as server:
            try:
                assert select.select([server.stdout],[],[],8)[0]
                line=server.stdout.readline()
                if not line:
                    err.seek(0)
                    raise RuntimeError(err.read()[-1700:])
                ready=json.loads(line); url=urlsplit(ready["origin"])
                assert ready["type"]=="http_ready" and url.hostname=="127.0.0.1"
                c=http.client.HTTPConnection(url.hostname,url.port,timeout=8)
                def rpc(path,data=None):
                    c.request("GET" if data is None else "POST",path,
                              headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"},
                              body=None if data is None else json.dumps(data))
                    r=c.getresponse(); b=r.read()
                    assert r.status==200,(path,r.status,b[:500])
                    return json.loads(b)
                try:
                    session=rpc("/bootstrap")["session_dir"]; assert session
                    query=urlencode({"session_dir":session})
                    local=rpc("/config/local?"+query)
                    assert local["model"]["name"]=="selected" and local["reasoning"]["effort"]=="high"
                    assert local["model_catalog_error"] is None
                    first=rpc("/config?catalog=active&"+query)
                    assert first["model"]==local["model"] and first["reasoning"]["effort"]=="high"
                    assert "missing-then-present.json" in first["model_catalog_error"]
                    assert first["model_options"]==[], first["model_options"]
                    rejected=rpc("/request?"+query,{"type":"set_model","id":"reject","model":"unvalidated"})
                    assert rejected["id"]=="reject" and not rejected["ok"] and "missing-then-present.json" in rejected["error"]
                    unchanged=rpc("/config/local?"+query)
                    assert unchanged["model"]==local["model"] and unchanged["reasoning"]==local["reasoning"]
                    assert profile.read_bytes()==original
                    assert not list(root.rglob("journal.jsonl"))
                    catalog.write_text(json.dumps({"models":[
                        {"id":"selected","display_name":"Recovered catalog","description":None,"hidden":False,
                         "reasoning_efforts":["high"],"default_reasoning_effort":"high"}
                    ]}))
                    second=rpc("/config?catalog=active&"+query)
                    assert second["model_catalog_error"] is None
                    assert second["model"]==local["model"]
                    assert [(m["name"],m["label"]) for m in second["model_options"]]==[("selected","Recovered catalog")]
                    assert profile.read_bytes()==original and not list(root.rglob("journal.jsonl"))
                    assert rpc("/shutdown",{})["ok"]
                    assert server.wait(timeout=8)==0
                finally: c.close()
            finally:
                if server.poll() is None:
                    server.terminate()
                    try: server.wait(timeout=4)
                    except subprocess.TimeoutExpired: server.kill(); server.wait()
    print("PASS: catalog error visible (not absent); local model/effort preserved; rejected change writes nothing; one explicit refresh recovers")

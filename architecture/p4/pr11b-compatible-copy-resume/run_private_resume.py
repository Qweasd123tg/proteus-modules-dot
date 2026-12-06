"""Runs only inside a private synthetic fixture namespace."""
import json
import os
from pathlib import Path
import re
import runpy
import secrets
import select
import signal
import subprocess
import sys
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler,ProxyHandler,Request,build_opener

ROOT=Path("/probe")
INTRO="PR11 stock compatibility: follow-up text only."
REPLY="Synthetic result: one ordinary resumed turn."


def require(ok,detail):
    if not ok:
        raise AssertionError(detail)


def spec():
    d=json.loads((ROOT/"run-spec.json").read_bytes())
    require(all(not os.path.lexists(p) for p in d["blocked"]),"original legacy data visible")
    return d


def fixture_model():
    sys.path.insert(0,"/kit/source/examples/modules")
    import component_runtime
    run=component_runtime.run_component
    def wrapped(initialize,invoke):
        def call(ctx,method,params):
            d=spec()
            with (ROOT/"evidence"/"model-methods.jsonl").open("a") as f:
                f.write(json.dumps(method)+"\n")
            if method=="stream":
                request=params["request"]
                content=[part["payload"]["Text"]["text"] for m in request["messages"] if m["role"]=="User"
                         for part in m["parts"] if "Text" in part["payload"]]
                require(content.count(INTRO)==1 and not request.get("tools"),"model saw unexpected turn context or tools")
                with (ROOT/"evidence"/"model-stream.json").open("x") as f:
                    json.dump(dict(one_requested_followup=True,tools_available=0),f)
            else:
                require(method in ("describe","catalog","quota"),"non-fixture model action")
            return invoke(ctx,method,params)
        return run(initialize,call)
    component_runtime.run_component=wrapped
    runpy.run_path("/kit/source/crates/proteus-core/tests/fixtures/process_model.py",run_name="__main__")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise ValueError("redirect refused")


def serve_once(phase):
    d=spec()
    root=Path(d["workspace"])
    session=d["session"]
    evidence=ROOT/"evidence"
    env={"PATH":"/usr/bin","HOME":str(ROOT/"home"),"TMPDIR":str(ROOT/"tmp"),"PYTHONDONTWRITEBYTECODE":"1"}
    env.update({f"XDG_{key.upper()}_HOME":str(ROOT/key) for key in ("cache","config","data","state")})
    client=build_opener(ProxyHandler({}),NoRedirect())
    token=secrets.token_hex(32)
    cmd=["/kit/cli","--config",str(ROOT/"settings.json"),"--cwd",str(root),
         "--resume-session",session,"server","http","--port","0","--ready-stdout","--token",token]
    with (evidence/(phase+".server.log")).open("xb") as err:
        proc=subprocess.Popen(cmd,cwd=root,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=err,start_new_session=True)
        try:
            require(select.select([proc.stdout],[],[],12)[0],"ordinary server readiness timeout")
            raw=proc.stdout.readline()
            require(raw,"ordinary server did not start")
            origin=json.loads(raw)["origin"]
            require(re.fullmatch(r"http://127\.0\.0\.1:[1-9][0-9]{0,4}",origin),"non-loopback fixture origin")
            def fetch(path,label,obj=None):
                req=Request(origin+path,data=None if obj is None else json.dumps(obj).encode(),
                            headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})
                with client.open(req,timeout=12) as res:
                    require(res.status==200,"ordinary status")
                    raw=res.read((16<<20)+1)
                require(len(raw)<=16<<20,"excess fixture response")
                (evidence/(phase+"-"+label+".json")).write_bytes(raw)
                return json.loads(raw)
            query="?"+urlencode(dict(session_dir=session))
            boot=fetch("/bootstrap","bootstrap")
            require(boot["session_dir"]==session,"strict --resume-session selected another locator")
            before=fetch("/conversation"+query,"before")
            require(before["source"]["session_id"]==d["session_id"],"resume changed session UUID")
            if phase=="send":
                require(not (evidence/"model-stream.json").exists(),"startup invoked a model stream")
                out=fetch("/send","send",dict(id="pr11-stock-resume",text=INTRO,session_dir=session))
                require(out["ok"] is True and out["output"]["text"]==REPLY and out["output"]["metadata"]["session_id"]==d["session_id"],
                        "ordinary send did not return the requested text-only result")
                tail=fetch("/conversation"+query,"after")
                require(tail["source"]["session_id"] == d["session_id"] and
                        tail["conversation"]["messages"][:len(before["conversation"]["messages"])]==before["conversation"]["messages"],
                        "send changed the visible identity or retained prefix")
            fetch("/history"+query,"display")
            fetch("/shutdown","shutdown",{})
            require(proc.wait(timeout=8)==0,"ordinary shutdown failed")
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid,signal.SIGTERM)
                try:
                    proc.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid,signal.SIGKILL)
                    proc.wait(timeout=4)
    spec()
    methods=[json.loads(x) for x in (evidence/"model-methods.jsonl").read_text().splitlines()]
    require(methods.count("stream")==1,"expected exactly one model stream across send + reopen")
    print(json.dumps(dict(phase=phase,pid=proc.pid,describe=methods.count("describe"),model_streams=1,no_fixture_tools=True)))


if __name__=="__main__":
    require(len(sys.argv)==2 and sys.argv[1] in ("model","send","reopen"),"expected role")
    if sys.argv[1]=="model":
        fixture_model()
    else:
        serve_once(sys.argv[1])

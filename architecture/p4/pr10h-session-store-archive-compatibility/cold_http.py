"""Executed only in isolated fixture namespace. No mutations to donor sessions."""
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


def expect(ok,message):
    if not ok:
        raise AssertionError(message)


def absence(spec):
    for path in spec["blocked"]:
        expect(not os.path.lexists(path),"donor data visible in fixture namespace")


def fake_model():
    sys.path.insert(0,"/kit/source/examples/modules")
    import component_runtime
    ordinary_run=component_runtime.run_component
    def run(initialize,invoke):
        def guard(context,method,params):
            with Path("/probe/evidence/model-methods.jsonl").open("a") as w:
                w.write(json.dumps(method)+"\n")
            expect(method in ("describe","catalog","quota"),"read-only HTTP must not invoke the model")
            return invoke(context,method,params)
        return ordinary_run(initialize,guard)
    component_runtime.run_component=run
    runpy.run_path("/kit/source/crates/proteus-core/tests/fixtures/process_model.py",run_name="__main__")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise AssertionError("redirect refused")


def measure():
    probe=Path("/probe")
    evidence=probe/"evidence"
    spec=json.loads((probe/"run-spec.json").read_bytes())
    absence(spec)
    env={"PATH":"/usr/bin","HOME":str(probe/"home"),"TMPDIR":str(probe/"tmp"),"PYTHONDONTWRITEBYTECODE":"1"}
    env.update({f"XDG_{key.upper()}_HOME":str(probe/key) for key in ("cache","config","data","state")})
    client=build_opener(ProxyHandler({}),NoRedirect())
    token=secrets.token_hex(32)
    args=["/kit/cli","--config",str(probe/"settings.json"),"--cwd",str(probe/"project"),
          "--new-session","server","http","--port","0","--ready-stdout","--token",token]
    with (evidence/"server.log").open("xb") as err:
        proc=subprocess.Popen(args,cwd=probe/"project",env=env,stdin=subprocess.DEVNULL,stderr=err,stdout=subprocess.PIPE,start_new_session=True)
        try:
            expect(select.select([proc.stdout],[],[],15)[0],"ordinary HTTP server readiness timed out")
            ready=proc.stdout.readline()
            expect(ready,"ordinary HTTP server exited before startup")
            origin=json.loads(ready)["origin"]
            expect(re.fullmatch(r"http://127\.0\.0\.1:[1-9][0-9]{0,4}",origin) is not None,"non-loopback origin")
            def fetch(path, name, verb="GET"):
                req=Request(origin+path,data=None if verb=="GET" else b"{}",method=verb,
                            headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})
                with client.open(req,timeout=11) as res:
                    expect(res.status==200,"ordinary endpoint status")
                    raw=res.read((16<<20)+1)
                expect(len(raw)<=16<<20,"synthetic endpoint output budget")
                (evidence/(name+".json")).write_bytes(raw)
                return json.loads(raw)
            session=spec["session"]
            query="?"+urlencode(dict(session_dir=session))
            boot=fetch("/bootstrap","bootstrap")
            expect(boot["session_dir"]!=session,"old session must not be active")
            convo=fetch("/conversation"+query,"conversation")
            hist=fetch("/history"+query,"history")
            expect(fetch("/conversation"+query,"conversation-repeat")==convo,"repeated ordinary conversation changed")
            expect(fetch("/history"+query,"history-repeat")==hist,"repeated ordinary history changed")
            expect(fetch("/bootstrap","bootstrap-after")["session_dir"]==boot["session_dir"],"cold reads switched live session")
            fetch("/shutdown","shutdown","POST")
            expect(proc.wait(timeout=8)==0,"fixture shutdown failed")
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid,signal.SIGTERM)
                try:
                    proc.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid,signal.SIGKILL)
                    proc.wait(timeout=4)
    absence(spec)
    requests=evidence/"model-methods.jsonl"
    methods=[json.loads(line) for line in requests.read_text().splitlines()] if requests.exists() else []
    expect(not (set(methods)-{"describe","catalog","quota"}),"unexpected model method")
    print(json.dumps(dict(ordinary_gets=4,live_session_unchanged=True,model_metadata=methods,
                          model_generation_calls=0,donor_not_visible=True)))


if __name__=="__main__":
    expect(len(sys.argv)==2 and sys.argv[1] in ("http","model"),"usage")
    (fake_model if sys.argv[1]=="model" else measure)()

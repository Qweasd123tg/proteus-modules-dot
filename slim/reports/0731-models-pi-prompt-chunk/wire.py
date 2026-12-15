"""Installed Pi context → workflow with local resources and a non-networked host."""
from pathlib import Path
import hashlib, json, os, select, subprocess, sys, tempfile

PRELOAD=r"""
import {Socket} from 'node:net';
import {appendFileSync} from 'node:fs';
globalThis.fetch=Socket.prototype.connect=()=>{appendFileSync('network','!');throw Error('unexpected network');};
"""
MODEL="gpt-5.6-luna"
CASES=[("GLOBAL_SYSTEM","GLOBAL_APPEND"),("PROJECT_SYSTEM","GLOBAL_APPEND"),("PROJECT_SYSTEM","PROJECT_APPEND"),
       ("GLOBAL_SYSTEM","PROJECT_APPEND")]
def msg(i,r,text):
    return dict(id=i,role=r,name=None,parts=[dict(part_id=i+"-part",scope="conversation",provenance="user" if r=="User" else "model",
                                                 payload=dict(Text=dict(text=text)))],metadata=None)
def snapshot(*roots):
    return [(p.relative_to(root).as_posix(),p.read_bytes() if p.is_file() else None) for root in roots for p in sorted(root.rglob("*"))]
def run(prefix,provider):
    prefix=Path(prefix).resolve()
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        project=root/"workspace";(project/".git").mkdir(parents=True);(project/".pi").mkdir()
        agent=root/"agent";(agent/"extensions").mkdir(parents=True)
        (agent/"AGENTS.md").write_text("\ufeffGLOBAL_AGENTS\n")
        (project/"AGENTS.md").write_text("\ufeffPROJECT_AGENTS\n")
        (agent/"SYSTEM.md").write_text("\ufeffGLOBAL_SYSTEM")
        (agent/"APPEND_SYSTEM.md").write_text("\ufeffGLOBAL_APPEND")
        (agent/"settings.json").write_text('{"packages":["npm:fixture-not-installed"]}')
        (agent/"extensions"/"never-load.js").write_text('throw Error("fixture extension must not load");')
        pre=root/"guard.mjs";pre.write_text(PRELOAD)
        env=dict(PATH=os.environ["PATH"],LANG="C.UTF-8",HOME=tmp,TZ="UTC",PI_OFFLINE="1",PI_CODING_AGENT_DIR=str(agent),
                 NODE_OPTIONS="--import="+pre.as_uri(),XDG_CONFIG_HOME=tmp+"/cfg",XDG_DATA_HOME=tmp+"/data",
                 XDG_CACHE_HOME=tmp+"/cache",XDG_STATE_HOME=tmp+"/state")
        exports=[dict(slot="context",module_id="pi_context",contract_version="v1",composition="select_one",module_config={},host_features=[]),
                 dict(slot="workflow",module_id="pi_loop",contract_version="v1",composition="select_one",module_config=dict(catalog_provider=provider),
                      host_features=[])]
        frames=[]; seq=0; total={"build":0,"run":0,"cancel":0,"events":0,"sample":0}
        with (root/"err").open("wb") as err,subprocess.Popen([prefix/"bin/proteus-pi-module"],env=env,cwd=tmp,
                stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err,bufsize=0) as child:
            def send(**kw):
                child.stdin.write(json.dumps(dict(jsonrpc="2.0",**kw)).encode()+b"\n");child.stdin.flush()
            def read():
                assert select.select([child.stdout],[],[],30)[0],(root/"err").read_text()[-400:]
                raw=child.stdout.readline()
                assert raw,(root/"err").read_text()[-400:]
                frames.append(raw.replace(tmp.encode(),b"<fixture>"))
                return json.loads(raw)
            def invoke(index,method,params,answer=None,cancel=False):
                nonlocal seq
                seq+=1;req="h:7:"+str(seq); export=exports[index]
                send(id=req,method=method,params={"export":dict(slot=export["slot"],module_id=export["module_id"]),
                       "params":params,"lineage":dict(root_invocation_id=req,parent_invocation_id=None,depth=0)})
                callbacks=[]
                while True:
                    msg=read()
                    if msg["id"]==req:return msg,callbacks
                    assert msg["params"]["invocation_id"]==req
                    m=msg["method"];callbacks.append(m)
                    if cancel and m=="host.context.build":
                        send(method="$/cancelRequest",params=dict(invocation_id=req,cause="user"))
                    send(id=msg["id"],result=answer(m,msg["params"]["params"]))
            def make_build(task,system,append,where_sys,where_app):
                reply,callbacks=invoke(0,"build",dict(task=task))
                assert not callbacks and "error" not in reply,reply
                context=reply["result"]["result"]
                chunks=context["chunks"];total["build"]+=1
                assert context["summary"] is None and context["token_estimate"] is None
                assert all(list(c)==["source","path","content","render_mode","score","metadata"] for c in chunks)
                assert all(c["render_mode"]=="verbatim" and c["score"] is None for c in chunks)
                assert [(c["source"],c["metadata"]) for c in chunks]==[
                    ("pi:project_context",None),("pi:project_context",None),("pi:system_prompt",{"pi/prompt":"system"}),
                    ("pi:append_system_prompt",{"pi/prompt":"append"}),
                ],chunks
                assert [c["content"].strip() for c in chunks]==["GLOBAL_AGENTS","PROJECT_AGENTS",system,append],chunks
                assert [c["path"] for c in chunks]==[str(agent/"AGENTS.md"),str(project/"AGENTS.md"),str(where_sys),str(where_app)],chunks
                return context
            try:
                send(id="h:7:0",method="initialize",params=dict(protocol_version="proteus.component/v1",component_id="prompt-fixture",exports=exports))
                assert [r["module_id"] for r in read()["result"]["exports"]]==["pi_context","pi_loop"]
                task=dict(cwd=str(project),text="inspect")
                history=[msg("user","User","brief request")]
                settings=dict(model_ref=dict(provider="profile-alias",model=MODEL),reasoning=dict(effort="high"),
                              instructions=[dict(kind="System",text="prior instruction",priority=10)])
                for i,(system,append) in enumerate(CASES):
                    if i==1:(project/".pi/SYSTEM.md").write_text("PROJECT_SYSTEM")
                    if i==2:(project/".pi/APPEND_SYSTEM.md").write_text("PROJECT_APPEND")
                    if i==3:(project/".pi/SYSTEM.md").unlink()
                    before=snapshot(agent,project)
                    current=make_build(task,system,append,project/".pi/SYSTEM.md" if system.startswith("PROJECT") else agent/"SYSTEM.md",
                                                 project/".pi/APPEND_SYSTEM.md" if append.startswith("PROJECT") else agent/"APPEND_SYSTEM.md")
                    args=dict(task=task,history=history,runtime=settings)
                    def answer(method,p):
                        if method=="host.context.build":
                            assert p["task"]==task
                            return current
                        if method=="host.tools.select":return dict(output=dict(tools=[],metadata=None),candidates=[])
                        if method=="host.context.prepare":return dict(output=dict(messages=p["input"]["messages"],changed=False),target=None)
                        if method=="host.events.emit":
                            total["events"]+=1
                            if "ContextBuilt" in p["event"]:assert p["event"]["ContextBuilt"]=={"chunks":4,"token_estimate":None}
                            return {}
                        if method=="host.model.stream.start":
                            total["sample"]+=1
                            req=p["request"]
                            assert req["model"]==settings["model_ref"] and req["reasoning"]==settings["reasoning"]
                            assert req["instructions"][0]==settings["instructions"][0]
                            prompt=req["instructions"][-1]["text"]
                            assert prompt.startswith(system)
                            for content in (system,append,"GLOBAL_AGENTS","PROJECT_AGENTS"):assert prompt.count(content)==1,prompt
                            assert "<project_context>" in prompt and prompt.index("GLOBAL_AGENTS")<prompt.index("PROJECT_AGENTS")
                            assert not any(other in prompt for other in set(sum(CASES,()))-{system,append})
                            return dict(stream_id="synthetic")
                        if method=="host.model.stream.next":
                            return dict(type="response",response=dict(messages=[msg("assistant","Assistant","done")],finish_reason="Stop",tool_calls=[],
                                        usage=dict(input_tokens=4,output_tokens=3)))
                        if method=="host.history.checkpoint":return dict(revision=None)
                        raise AssertionError(method)
                    if i==2:
                        canceled,calls=invoke(1,"run",args,answer,cancel=True)
                        result=canceled["result"]
                        assert result["status"]=="error" and "canceled" in result["failure"]["message"].lower(),canceled
                        assert calls[-1]=="host.context.build" and "host.model.stream.start" not in calls,calls
                        total["cancel"]+=1
                    result,calls=invoke(1,"run",args,answer)
                    total["run"]+=1
                    assert result["result"]["result"]["output"]["text"]=="done",result
                    assert calls.count("host.model.stream.start")==1 and snapshot(agent,project)==before
                child.stdin.close()
                assert child.wait(timeout=20)==0 and not child.stdout.read()
            finally:
                if child.poll() is None:child.kill()
        assert not (root/"network").exists()
        assert total["build"]==total["sample"]==total["run"]==4 and total["cancel"]==1
        data=b"".join(frames)
        print(prefix.name,provider,len(frames),len(data),hashlib.sha256(data).hexdigest(),total,flush=True)
        return data
if __name__=="__main__":
    assert len(sys.argv)>=3
    for provider in ("openai-codex","opencode-go"):
        results=[run(i,provider) for i in sys.argv[1:]]
        assert all(result==results[0] for result in results)

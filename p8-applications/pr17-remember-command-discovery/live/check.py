"""Actual HTTP Core profile watcher: memory export present → removed → restored."""
import argparse
from contextlib import contextmanager
import copy
import hashlib
import http.client
import json
import os
from pathlib import Path
import secrets
import select
import shutil
import subprocess
import time
import tomllib
import urllib.parse

HERE=Path(__file__).resolve().parent
BASE="b657aa95ab8ef9e92f8a7f65aa19925a17960733"
CANDIDATE="c5a9dfb9148d9d9b822991d0f49fea3f7befc689"
UPSTREAM="b657bfd7cbf9f11ad3853893392ffa1afe95f492"
CLI_PINS={BASE:"ffa487ec763dea94d6c85404d5e4c4eaa527beb3d4a1b3a1370d1fe9174d9d52",
          CANDIDATE:"cda08bff47c3395d558a66d4cef926a2c06d49052117ab0b4dd219ff5f730190"}
PEER_PINS={"reference":"2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c",
           "storage":"9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06"}
CFG_PIN="b346c10cfdef6957dfdbd522376a799947413a842a1e77a79bd34a0c0f405cf9"
LOW_W=LOW_TMP=float("inf")


def guard():
    global LOW_W, LOW_TMP
    LOW_W=min(LOW_W,shutil.disk_usage(HERE).free)
    LOW_TMP=min(LOW_TMP,shutil.disk_usage("/tmp").free)
    assert min(LOW_W,LOW_TMP)>=2**31


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def encoded(value):
    return (json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()


def atomic_profile(profile,cfg):
    next_profile=profile.with_suffix(".next")
    data=encoded(cfg)
    assert not next_profile.exists()
    next_profile.write_bytes(data)
    next_profile.replace(profile)
    return data


@contextmanager
def http_core(root,cli,profile):
    token=secrets.token_hex(24)
    env={k:str(root) for k in ("HOME","XDG_CONFIG_HOME","XDG_DATA_HOME","XDG_CACHE_HOME",
                               "XDG_STATE_HOME","TMPDIR","PROTEUS_HOME")}
    env.update(PATH="/usr/bin:/bin",LANG="C",TZ="UTC")
    command=[str(cli),"--config",str(profile),"--cwd",str(root),"--new-session","server","http",
             "--host","127.0.0.1","--port","0","--token",token,"--ready-stdout"]
    with (root/"stderr.log").open("wb") as stderr, subprocess.Popen(command,env=env,cwd=root,
            stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=stderr) as proc:
        try:
            assert select.select([proc.stdout],[],[],12)[0],"No Core readiness"
            ready=json.loads(proc.stdout.readline())
            address=urllib.parse.urlsplit(ready["origin"])
            assert ready["type"]=="http_ready" and address.scheme=="http" and address.hostname=="127.0.0.1"
            headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"}
            def ask(method,path,body=None,expected=200):
                guard()
                assert proc.poll() is None
                conn=http.client.HTTPConnection(address.hostname,address.port,timeout=8)
                try:
                    conn.request(method,path,body=None if body is None else json.dumps(body),headers=headers)
                    res=conn.getresponse()
                    data=res.read(2**21)
                    assert res.status==expected,(method,path,res.status,data)
                    return json.loads(data)
                finally:
                    conn.close()

            @contextmanager
            def subscribe(path):
                conn=http.client.HTTPConnection(address.hostname,address.port,timeout=10)
                try:
                    conn.request("GET",path,headers=headers)
                    stream=conn.getresponse()
                    assert stream.status==200 and stream.getheader("Content-Type")=="text/event-stream"
                    assert stream.readline(100)==b": connected\n" and stream.readline(100)==b"\n"
                    yield stream
                finally:
                    conn.close()

            yield ask,subscribe,proc
            stop=ask("POST","/request",{"type":"shutdown","id":"stop"})
            assert stop["ok"] and proc.wait(timeout=8)==0
        finally:
            if proc.poll() is None:
                proc.terminate()
                try: proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill(); proc.wait()


def watch_event(stream,previous_epoch,installed):
    deadline=time.monotonic()+9
    for _ in range(180):
        guard()
        assert time.monotonic()<deadline, "profile watcher timed out"
        line=stream.readline(2**20)
        assert line and len(line)<2**20
        if not line.startswith(b"data: "):
            continue
        payload=json.loads(line[6:])
        assert payload["type"]=="event",payload
        event=payload["event"]
        assert not(event["type"]=="profile_reload_status" and event.get("error")),event
        assert event["type"]!="event_stream_lagged",event
        if event["type"]=="modules_reloaded":
            assert event["old_epoch"]==previous_epoch and event["new_epoch"]==previous_epoch+1,event
            assert ("remember_fact" in event["tool_names"])==installed,event
            return event["new_epoch"]
    raise RuntimeError("no matching profile watcher update")


def process_identity(proc):
    assert proc.poll() is None
    # PID plus /proc start ticks, not just a reused process number.
    tail=(Path("/proc")/str(proc.pid)/"stat").read_text().rsplit(")",1)[1].split()
    return proc.pid,tail[19]


def memory_records(root):
    files=list(root.rglob("p4-memory.jsonl"))
    if not files:
        return []
    assert len(files)==1 and files[0].is_relative_to(root)
    rows=[json.loads(line) for line in files[0].read_text().splitlines()]
    return [(row["kind"],row["content"]) for row in rows]


def validate(root,cli,receipt,raw,paths):
    guard()
    profile=root/"profile.json"
    yes=copy.deepcopy(raw)
    yes.pop("instructions")
    yes["components"]["reference-agent"]["command"]=str(paths["reference"])
    yes["components"]["session-storage"]["command"]=str(paths["storage"])
    no=copy.deepcopy(yes)
    for slot in ("tool","context_provider"):
        no["components"]["reference-agent"]["exports"][slot].pop("jsonl_memory")
        no["module_config"][slot].pop("jsonl_memory")
    no["module_config"]["context"]["simple"].pop("memory_provider")
    no["tools"]["enabled"]=[x for x in yes["tools"]["enabled"] if x not in {"remember_fact","recall_memory"}]
    # Same tool allow policy, selected model, and permission mode throughout.
    enforce_filter=receipt["tree"]==CANDIDATE
    saved_profile=atomic_profile(profile,yes)
    stored=[]
    with http_core(root,cli,profile) as (ask,subscribe,proc):
        ident=process_identity(proc)
        session=ask("GET","/bootstrap").get("session_dir")
        if session is None:
            session=ask("POST","/new-session",{"id":"fresh"})["output"]["session_dir"]
        assert Path(session).is_relative_to(root) and not Path(session).exists()
        query="?"+urllib.parse.urlencode({"session_dir":session})
        journal=Path(session)/"journal.jsonl"
        first_summary=ask("GET","/config/local"+query)
        assert first_summary["permission_mode"]=="Normal"
        def call(op,rid,**value):
            res=ask("POST","/request"+query,{"type":op,"id":rid,**value})
            assert res["type"]=="response" and res["id"]==rid,res
            return res
        seq=0
        def inventory(epoch,present):
            nonlocal seq
            seq+=1
            info=ask("GET","/config/local"+query)
            assert info["module_epoch"]==epoch and info["session_dir"]==session
            assert info["permission_mode"]==first_summary["permission_mode"] and info["model"]==first_summary["model"]
            tools={t["name"] for t in info["registered_tools"]}
            assert ("remember_fact" in tools)==present
            listed=call("command_catalog",f"inventory-{seq}")
            help_=call("execute_command",f"help-{seq}",text="/help")
            assert listed["ok"] and help_["ok"]
            cat=[item["name"] for item in listed["output"]]
            expected=present or not enforce_filter
            assert "/history " in help_["output"]["text"]
            assert ("/remember " in help_["output"]["text"])==("remember" in cat)==expected
            assert process_identity(proc)==ident
            return {"epoch":epoch,"registered":present,"advertised":expected}, [name for name in cat if name!="remember"]
        def explicit(tag,present):
            fact="Synthetic watcher fact: "+tag
            pref="Synthetic watcher preference: "+tag
            slash=call("execute_command",tag+"-slash",text="/remember fact "+fact)
            old=call("remember",tag+"-legacy",kind="preference",content=pref)
            assert slash["ok"]==old["ok"]==present,(slash,old)
            if present:
                assert fact in slash["output"]["text"] and old["output"]["content"]==pref
                stored.extend([("fact",fact),("preference",pref)])
            else:
                assert slash["error"]==old["error"]=="remember_fact failed: unknown tool: remember_fact"
            assert memory_records(root)==stored,stored
            then=journal.read_bytes()
            read=ask("GET","/conversation"+query)
            assert read["conversation"]["messages"]==[] and journal.read_bytes()==then
            assert call("history_summary",tag+"-rows")["output"]["messages"]==0
            assert process_identity(proc)==ident
            return read["source"]["session_id"]
        epoch=first_summary["module_epoch"]
        initial,other=inventory(epoch,True)
        assert not journal.exists() and profile.read_bytes()==saved_profile
        uuid=explicit("initial",True)
        initial["saved_items"]=len(stored)
        phases=[initial]
        with subscribe("/events"+query) as stream:
            for tag,cfg,present in (("removed",no,False),("restored",yes,True)):
                before=journal.read_bytes()
                saved_profile=atomic_profile(profile,cfg)
                before_epoch=epoch
                epoch=watch_event(stream,before_epoch,present)
                phase,remaining=inventory(epoch,present)
                assert remaining==other and journal.read_bytes()==before
                assert profile.read_bytes()==saved_profile and memory_records(root)==stored
                assert explicit(tag,present)==uuid
                phase["saved_items"]=len(stored)
                phases.append(phase)
        assert process_identity(proc)==ident
        facts=[json.loads(line) for line in journal.read_bytes().splitlines()]
        assert facts and not any(f["kind"]=="model_request_recorded" or f["turn_id"] is not None for f in facts)
        assert profile.read_bytes()==encoded(yes)
    guard()
    return {"mode":"candidate" if enforce_filter else "baseline","core_tree":receipt["tree"],
            "core_commit":receipt["core_commit"],"elf_sha256":receipt["elf_sha256"],"phases":phases,
            "same_core_process":True,"same_session_uuid":True,"same_permission_mode":True,
            "watcher_sse_publications":2,"watcher_and_discovery_preserved_journal":True,
            "explicit_compatibility_both_forms":True,"chat_messages":0,"stored_model_requests":0,
            "core_clean_exit":True,"only_profile_file_changes_triggered_reload":True,
            "workspace_minimum_free":LOW_W,"tmp_minimum_free":LOW_TMP}


def main():
    guard()
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ("cli","receipt","core-source","reference","storage"):
        parser.add_argument("--"+arg,type=Path,required=True)
    parser.add_argument("--run",required=True)
    a=parser.parse_args()
    assert a.run not in ("",".","..") and a.run==Path(a.run).name
    receipt=json.loads(a.receipt.read_bytes())
    assert receipt["core_commit"]==UPSTREAM and sha(a.cli)==receipt["elf_sha256"]==CLI_PINS[receipt["tree"]]
    paths={name:getattr(a,name).resolve(strict=True) for name in PEER_PINS}
    assert {name:sha(p) for name,p in paths.items()}==PEER_PINS
    profile=subprocess.check_output(["git","-C",str(a.core_source.resolve(strict=True)),"show",
                                     receipt["tree"]+":examples/configs/proteus.one-component.example.toml"])
    assert hashlib.sha256(profile).hexdigest()==CFG_PIN
    root=HERE/a.run
    root.mkdir(mode=0o700)
    result=validate(root,a.cli.resolve(strict=True),receipt,tomllib.loads(profile.decode()),paths)
    assert {name:sha(p) for name,p in paths.items()}==PEER_PINS and sha(a.cli)==receipt["elf_sha256"]
    result["peer_sha256"]=PEER_PINS
    (root/"verification.json").write_bytes(encoded(result))
    print(json.dumps(result),flush=True)

if __name__=="__main__":
    main()

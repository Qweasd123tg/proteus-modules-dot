"""Existing named user-command boundary over real HTTP and stdio; no rollout."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import runpy
import select
import subprocess
import time
from urllib.parse import urlencode

TREE = "df224f14a01ac24aaa480e3d6ebd897963753366"
PINS = {
    "cli":"341f261e522f307781631a4226e1c9896154c01a6f7a071b0382af1fabcf889b",
    "reference":"2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c",
    "storage":"9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06",
    "helper":"aae020b41e362e6f0b03cd3716987b07a0017681a409f7099d2db7be74959bb1",
}
RUNTIME = "1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048"
HERE = Path(__file__).resolve().parent

def digest(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file,"sha256").hexdigest()

@contextmanager
def stdio(root, profile, cli):
    env = {k:str(root) for k in ("HOME","XDG_CONFIG_HOME","XDG_DATA_HOME","XDG_CACHE_HOME",
                               "XDG_STATE_HOME","TMPDIR","PROTEUS_HOME")}
    env.update(PATH="/usr/bin:/bin",LANG="C",TZ="UTC")
    args = [str(cli),"--config",str(profile),"--cwd",str(root),"--new-session","server","stdio"]
    with (root/"stderr.log").open("wb") as err, subprocess.Popen(
            args,cwd=root,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err) as proc:
        pending = b""
        fd = proc.stdout.fileno()
        def request(command):
            nonlocal pending
            proc.stdin.write((json.dumps(command)+"\n").encode())
            proc.stdin.flush()
            deadline = time.monotonic()+12
            for _ in range(300):
                while b"\n" not in pending:
                    remain = deadline-time.monotonic()
                    assert remain > 0 and select.select([fd],[],[],remain)[0], command
                    part = os.read(fd,65536)
                    assert part, proc.poll()
                    pending += part
                    assert len(pending) < 1<<20
                row, pending = pending.split(b"\n",1)
                message = json.loads(row)
                if message.get("type") == "response":
                    assert message["id"] == command["id"], message
                    return message
            raise AssertionError("too many stdio events")
        try:
            yield request
            assert request({"type":"shutdown","id":"stop"})["ok"]
            assert proc.wait(timeout=8) == 0
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)

def probe(request, worker_log):
    def send(kind, id=None, **fields):
        return request({"type":kind,"id":id or kind,**fields})
    registry = send("config_summary")["output"]["registered_tools"]
    assert {"fixture-add-tool","fixture-other-tool"} <= {row["name"] for row in registry}, registry
    exported = [row for row in send("command_catalog")["output"] if row["name"].startswith("fixture-")]
    assert [(row["name"],row["kind"],row["source"]) for row in exported] == [
        ("fixture-add","tool","tool:fixture-add-tool")], exported
    for name in ("fixture-other-tool","fixture-add-tool"):
        negative = send("execute_command",id=name,text=f"/{name} one two three")
        assert not negative["ok"] and f"unknown command: /{name}" in negative["error"], negative
    assert not worker_log.exists()
    before = send("history_summary")["output"]["messages"]
    result = send("execute_command",text="/fixture-add one two three")
    assert result["ok"] and result["output"] == {"kind":"display","text":"6"}, result
    after = send("history_summary",id="after")["output"]["messages"]
    assert before == after == 0, (before,after)
    invocations = [json.loads(line) for line in worker_log.read_text().splitlines()]
    assert invocations == [{"name":"fixture-add-tool","args":{"arguments":"one two three"},"agent":None}], invocations
    return {"registered_tools":2,"exported_command":"fixture-add","unmapped_tool_names_rejected":2,
            "worker_invocations":1,"detached_attribution":True,"display_result":"6",
            "history_messages_before":before,"history_messages_after":after}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for name in (*PINS,"receipt","core-source","scratch"):
        ap.add_argument("--"+name,type=Path,required=True)
    v=ap.parse_args()
    bins={name:getattr(v,name).resolve(strict=True) for name in PINS}
    assert all(digest(path)==PINS[name] for name,path in bins.items())
    receipt=json.loads(v.receipt.read_bytes())
    assert (receipt["tree"],receipt["elf_sha256"]) == (TREE,PINS["cli"])
    body=subprocess.check_output(["git","-C",str(v.core_source),"show",TREE+":examples/modules/component_runtime.py"])
    assert hashlib.sha256(body).hexdigest()==RUNTIME
    helper=runpy.run_path(str(bins["helper"]),run_name="fixture")
    root=v.scratch.absolute()
    assert not root.exists() and not root.is_symlink()
    helper["check_disk"](root.parent)
    root.mkdir(mode=0o700)
    results={}
    for transport in ("http","stdio"):
        work=root/transport
        work.mkdir(mode=0o700)
        (work/"component_runtime.py").write_bytes(body)
        (work/"worker.py").write_bytes((HERE/"worker.py").read_bytes())
        config={"active_provider":"fake","providers":{"fake":{"provider":"fake","model":"fake-tool-model"}},
          "tools":{"enabled":["fixture-add-tool","fixture-other-tool"]},
          "modules":{"workflow":"coding.codex_loop","policy":"ask_write","session_storage":"jsonl"},
          "components":{
            "ref":{"command":str(bins["reference"]),
                   "exports":{"workflow":{"coding.codex_loop":{}},"policy":{"ask_write":{}},"model":{"fake":{}}}},
            "storage":{"command":str(bins["storage"]),"exports":{"session_storage":{"jsonl":{}}}},
            "tool_fixture":{"command":"/usr/bin/python3","args":["-B",str(work/"worker.py")],
                            "exports":{"tool":{"command_fixture":{}}}}},
          "module_config":{"model":{"fake":{"implementation":"fake"}}}}
        profile=work/"profile.json"
        profile.write_text(json.dumps(config))
        trace=work/"invocations.jsonl"
        if transport=="http":
            with helper["instance"](work,bins["cli"],"http",profile) as (ask,_,proc):
                new=ask("POST","/new-session",{"id":"fresh"})
                assert new["ok"],new
                suffix="?"+urlencode({"session_dir":new["output"]["session_dir"]})
                results[transport]=probe(lambda b:ask("POST","/request"+suffix,b),trace)
                assert proc.poll() is None
        else:
            with stdio(work,profile,bins["cli"]) as request:
                results[transport]=probe(request,trace)
    assert results["http"]==results["stdio"]
    result={"core_tree":TREE,"binary_and_http_helper_sha256":PINS,
            "runtime_source_sha256":RUNTIME,"results":results,
            "uses_normal_chat_session_handle":True,"durable_standalone_result_claimed":False}
    (root/"result.json").write_text(json.dumps(result,indent=2)+"\n")

if __name__=="__main__":
    main()

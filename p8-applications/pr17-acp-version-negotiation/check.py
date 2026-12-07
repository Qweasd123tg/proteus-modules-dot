"""ACP v1 negotiation and session admission on an isolated native Core."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import select
import shutil
import subprocess
import time
import tomllib

TREE = "df224f14a01ac24aaa480e3d6ebd897963753366"
PINS = {
    "cli": "341f261e522f307781631a4226e1c9896154c01a6f7a071b0382af1fabcf889b",
    "reference": "2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c",
    "storage": "9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06",
}

def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def check_space(root):
    for p in (root, Path("/tmp")):
        assert shutil.disk_usage(p).free >= 2**31, "fixture disk floor"

def worker(root, cli, label, profile, offered, client_versions):
    check_space(root)
    home = root/label
    home.mkdir(mode=0o700)
    local_profile = home/"profile.json"
    local_profile.write_bytes(profile.read_bytes())
    env = {key:str(home) for key in (
        "HOME","XDG_CONFIG_HOME","XDG_DATA_HOME","XDG_CACHE_HOME","XDG_STATE_HOME","TMPDIR","PROTEUS_HOME")}
    env.update(PATH="/usr/bin:/bin",LANG="C",TZ="UTC")
    args = [str(cli),"--config",str(local_profile),"--cwd",str(home),"server","acp"]
    with (home/"stderr.log").open("wb") as err, subprocess.Popen(
        args,cwd=home,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err,bufsize=0
    ) as proc:
        buf = b""
        notifications = 0
        def ask(i, method, params):
            nonlocal buf, notifications
            check_space(root)
            req = {"jsonrpc":"2.0","id":i,"method":method,"params":params}
            proc.stdin.write((json.dumps(req)+"\n").encode())
            deadline = time.monotonic() + 8
            while True:
                while b"\n" not in buf:
                    left = deadline - time.monotonic()
                    assert left > 0 and select.select([proc.stdout],[],[],left)[0], method
                    chunk = os.read(proc.stdout.fileno(),65536)
                    assert chunk and len(buf) < 2**20, method
                    buf += chunk
                line, buf = buf.split(b"\n",1)
                frame = json.loads(line)
                assert frame.get("jsonrpc")=="2.0", frame
                if frame.get("id")==i:
                    return frame
                assert "id" not in frame and "method" in frame, frame
                notifications += 1
        def journals():
            return sorted(home.rglob("journal.jsonl"))
        try:
            new = {"cwd":str(home),"mcpServers":[]}
            before = ask(1,"session/new",new)
            assert before["error"]["code"]==-32602 and "initialize must precede" in before["error"]["data"],before
            assert not journals()
            init = ask(2,"initialize",{"protocolVersion":offered,"clientCapabilities":{}})
            assert init["result"]["protocolVersion"]==1 and init["result"]["agentInfo"]["name"]=="proteus", init
            assert not journals()
            accepted = init["result"]["protocolVersion"] in client_versions
            if accepted:
                dup = ask(3,"initialize",{"protocolVersion":offered,"clientCapabilities":{}})
                assert dup["error"]["code"]==-32602 and "already initialized" in dup["error"]["data"],dup
                assert not journals()
                result = ask(4,"session/new",new)
                assert result["result"]["sessionId"],result
                assert not journals(), "empty ACP chat should remain a draft"
                prompt = ask(5,"session/prompt",{
                    "sessionId":result["result"]["sessionId"],
                    "prompt":[{"type":"text","text":"local ACP negotiation fixture"}]})
                assert prompt["result"]["stopReason"]=="end_turn",prompt
                assert len(journals())==1
                assert "local ACP negotiation fixture" in journals()[0].read_text()
                assert notifications > 0
            proc.stdin.close()
            assert proc.wait(timeout=8)==0
            if not accepted:
                assert not journals() and not list(home.rglob("session.json"))
            return {"client_offered":offered,"server_selected":1,"client_can_continue":accepted,
                    "pre_init_session_refused":True,"duplicate_init_refused":True if accepted else None,
                    "session_created":accepted,"synthetic_turns":int(accepted),"external_model_turns":0,"clean_eof":True}
        finally:
            if proc.poll() is None:
                proc.terminate()
                try: proc.wait(timeout=4)
                except subprocess.TimeoutExpired: proc.kill(); proc.wait(timeout=4)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for k in (*PINS,"receipt","core-source","scratch"):
        parser.add_argument("--"+k,type=Path,required=True)
    a = parser.parse_args()
    inputs = {k:getattr(a,k).resolve(strict=True) for k in PINS}
    assert {k:digest(p) for k,p in inputs.items()} == PINS
    r = json.loads(a.receipt.read_text())
    assert r["tree"]==TREE and r["elf_sha256"]==PINS["cli"]
    source = subprocess.check_output(["git","-C",str(a.core_source.resolve(strict=True)),
                "show",TREE+":examples/configs/proteus.one-component.example.toml"])
    assert hashlib.sha256(source).hexdigest()=="b346c10cfdef6957dfdbd522376a799947413a842a1e77a79bd34a0c0f405cf9"
    check_space(a.scratch.parent)
    root = a.scratch.absolute()
    assert not root.exists() and not root.is_symlink()
    root.mkdir(mode=0o700)
    c = tomllib.loads(source.decode())
    c.pop("instructions")
    c["components"]["reference-agent"]["command"]=str(inputs["reference"])
    c["components"]["session-storage"]["command"]=str(inputs["storage"])
    c["tools"]["enabled"]=[]
    profile = root/"profile.json"
    profile.write_text(json.dumps(c)+"\n")
    cases = [worker(root,inputs["cli"],label,profile,offered,versions) for label,offered,versions in [
        ("only-v1",1,{1}),("fallback-supported",42,{1,42}),("no-shared-version",42,{42}),
    ]]
    print(json.dumps({"tree":TREE,"sha256":PINS,"cases":cases},indent=2))

if __name__ == "__main__":
    main()

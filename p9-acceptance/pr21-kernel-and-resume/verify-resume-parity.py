"""Stock-storage continuation smoke without a Portable archive or Desktop."""
import contextlib
import hashlib
import http.client
import json
import os
import secrets
import select
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path
from urllib.parse import urlencode, urlsplit

mode = sys.argv[1]
assert mode in ('json', 'stream')
source, cli, reference, storage = (Path(p).resolve(strict=True) for p in sys.argv[2:])
with tempfile.TemporaryDirectory(prefix="proteus-headless-continuation-") as td:
    root = Path(td)
    config = tomllib.loads((source / "examples/configs/proteus.one-component.example.toml").read_text())
    config.pop("instructions", None)
    config["components"]["reference-agent"]["command"] = str(reference)
    config["components"]["session-storage"]["command"] = str(storage)
    cfg = root / "config.json"
    cfg.write_text(json.dumps(config))
    env = {k: str(root) for k in ("HOME","PROTEUS_HOME","PROTEUS_CONFIG_HOME","XDG_CONFIG_HOME",
                                  "XDG_STATE_HOME","XDG_CACHE_HOME","XDG_DATA_HOME","TMPDIR")}
    env.update(PATH=os.defpath, LANG="C")
    base = [str(cli), "--config", str(cfg), "--cwd", str(root)]
    initial_text = "initial synthetic greeting"
    next_text = "one synthetic continuation"
    seed = subprocess.run(base+["--new-session",initial_text], env=env, cwd=root,
                          stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=40, check=True)
    assert "Fake final answer." in seed.stdout
    files = list(root.rglob("journal.jsonl"))
    assert len(files)==1, files
    journal,=files
    before_bytes=journal.read_bytes()
    address=str(journal.parent)
    route_query="?"+urlencode({"session_dir":address})

    @contextlib.contextmanager
    def serve():
        token=secrets.token_hex(24)
        with subprocess.Popen(base+["--new-session","server","http","--host","127.0.0.1","--port","0","--token",token,"--ready-stdout"],
                              env=env,cwd=root,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True) as child:
            try:
                assert select.select([child.stdout],[],[],12)[0], "HTTP did not become ready"
                ready=json.loads(child.stdout.readline())
                origin=urlsplit(ready["origin"])
                assert ready["type"]=="http_ready" and origin.hostname=="127.0.0.1"
                conn=http.client.HTTPConnection(origin.hostname,origin.port,timeout=15)
                def request(method,path,body=None,auth=True,want=200):
                    headers = {"Authorization":"Bearer "+token} if auth else {}
                    if body is not None:
                        headers["Content-Type"]="application/json"
                        body=json.dumps(body)
                    conn.request(method,path,body=body,headers=headers)
                    reply=conn.getresponse()
                    data=reply.read()
                    assert reply.status==want, (path,reply.status,data[:500])
                    if reply.getheader("content-type","").split(";",1)[0] == "application/x-ndjson":
                        return [json.loads(line) for line in data.splitlines() if line.strip()]
                    return json.loads(data)
                yield request
                assert request("POST","/shutdown")["ok"]
                conn.close()
                assert child.wait(timeout=10)==0
            finally:
                if child.poll() is None:
                    child.terminate()
                    try:child.wait(timeout=5)
                    except subprocess.TimeoutExpired:child.kill();child.wait()

    def resume(request):
        body={"id":"synthetic-resume","session_dir":address}
        path = "/resume" if mode == "json" else "/resume/stream"
        request("POST",path,body,auth=False,want=401)
        outcome=request("POST",path,body)
        if mode == "stream":
            assert [item["type"] for item in outcome] == ["history", "finished"], outcome
            assert outcome[0]["session_dir"] == address
            assert len(outcome[0]["page"]["messages"]) >= 2, outcome
            outcome=outcome[-1]["response"]
        assert outcome["id"] == body["id"] and outcome["ok"]
        assert outcome["output"]["session_dir"]==address
    def transcript(request):
        return request("GET","/history"+route_query)
    def conversation(request):
        v=request("GET","/conversation"+route_query)
        return v["source"]["session_id"],v["source"]["revision"],v["conversation"]["messages"]

    def dialogue(rows):
        return [(row["role"],row["text"]) for row in rows if row["role"] in ("user","assistant")]

    with serve() as request:
        request("GET","/sessions",auth=False,want=401)
        cold=transcript(request)
        sid,rev,canonical=conversation(request)
        assert dialogue(cold)[0]==("user",initial_text) and len(dialogue(cold))==2
        assert list(root.rglob("journal.jsonl"))==[journal]
        assert journal.read_bytes()==before_bytes
        resume(request)
        assert conversation(request)==(sid,rev,canonical)
        assert dialogue(transcript(request))==dialogue(cold)
        assert journal.read_bytes()==before_bytes
        sent=request("POST","/send",{"id":"synthetic-continue","text":next_text,"session_dir":address})
        assert sent["ok"], sent
        after_dialogue=dialogue(transcript(request))
        sid2,rev2,canon2=conversation(request)
        assert sid2==sid and rev2>rev, (sid,sid2,rev,rev2)
        assert canon2[:len(canonical)]==canonical and len(canon2)==len(canonical)+2
        assert after_dialogue[:2]==dialogue(cold) and len(after_dialogue)==4
        assert after_dialogue[2]==("user",next_text) and after_dialogue[3][0]=="assistant"
        appended=journal.read_bytes()
        assert len(appended)>len(before_bytes) and appended.startswith(before_bytes)

    reopened_digest = hashlib.sha256(journal.read_bytes()).hexdigest()
    with serve() as request:
        assert conversation(request)==(sid,rev2,canon2)
        assert dialogue(transcript(request))==after_dialogue
        assert hashlib.sha256(journal.read_bytes()).hexdigest()==reopened_digest
    assert list(root.rglob("journal.jsonl"))==[journal]
    assert hashlib.sha256(journal.read_bytes()).hexdigest()==reopened_digest
    print(f"PASS {mode}: one stock JSONL session, token required; cold history/UUID stable, one two-row continuation, independent reopen, journal prefix kept")

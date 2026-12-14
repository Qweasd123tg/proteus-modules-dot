import json, os, select, subprocess, sys, tempfile
from pathlib import Path

def run(binary, root, limit, case):
    conf = {"providers":["project_instructions"],
            "project_instruction_files":["../outside.md", "outside-link.md", "AGENTS.override.md", "AGENTS.md"]}
    bindings=[]
    for module_id,config in (
        ("simple", {}), ("repo_aware", dict(conf,max_bytes_per_file=limit)),
        ("codex_context", dict(conf,project_doc_max_bytes=limit)),
    ):
        bindings.append(dict(slot="context",module_id=module_id,contract_version="v1",
                             composition="select_one",module_config=config,host_features=[]))
    if case == "bad-config":
        bindings[1]["module_config"]["unknown_fixture_field"]=True
    pin="00000000-0000-0000-0000-000000000001"
    with tempfile.TemporaryFile() as err:
        p=subprocess.Popen([binary],cwd=root, stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                           stderr=err,env={"PATH":os.environ["PATH"],"HOME":str(root),
                           "GIT_CONFIG_NOSYSTEM":"1","LANG":"C.UTF-8"},bufsize=0)
        def send(i,method,params):
            msg=dict(jsonrpc="2.0",id=f"h:1:{i}",method=method,params=params)
            p.stdin.write((json.dumps(msg,separators=(",",":"))+"\n").encode())
            if not select.select([p.stdout],[],[],5)[0]:
                err.seek(0)
                raise AssertionError(("timeout",p.poll(),err.read()[:1000]))
            raw=p.stdout.readline()
            if not raw:
                err.seek(0)
                raise AssertionError(("EOF",p.poll(),err.read()[:1000]))
            reply=json.loads(raw)
            assert reply.get("id")==msg["id"] and reply.get("jsonrpc")=="2.0", reply
            return reply
        try:
            replies=[send(0,"initialize",dict(protocol_version="proteus.component/v1",component_id="context-fixture",exports=bindings))]
            assert "result" in replies[0], replies
            assert sorted((x["slot"],x["module_id"]) for x in replies[0]["result"]["exports"])==sorted(("context",x["module_id"]) for x in bindings)
            for i, b in enumerate(bindings,1):
                task={"text":"test context","cwd":str(root/"a"/"b")}
                if case=="bad-input" and i==3: task["cwd"] = 7
                replies.append(send(i,"build",dict(export={"slot":"context","module_id":b["module_id"]},
                    lineage={"root_invocation_id":f"h:1:{i}","parent_invocation_id":None,"depth":0},
                    params={"task":task,"attribution":{"execution_id":pin,"agent":None}})))
                expected_error=(case=="bad-config" and i==2) or (case=="bad-input" and i==3)
                assert ("error" in replies[-1])==expected_error, (case,i,replies[-1])
                assert "OUTSIDE_UNIQUE" not in json.dumps(replies[-1]), replies[-1]
            p.stdin.close()
            assert p.wait(timeout=5)==0
            return replies
        finally:
            if p.poll() is None:
                p.terminate()
                p.wait(timeout=5)

a,b=map(lambda s:str(Path(s).resolve()),sys.argv[1:])
count=0
with tempfile.TemporaryDirectory(prefix="context-stdio-fixture-") as td:
    t=Path(td)
    root=t/"root"
    (root/"a"/"b").mkdir(parents=True)
    (t/"outside.md").write_text("OUTSIDE_UNIQUE")
    for d in (root,root/"a",root/"a"/"b"):
        (d/"outside-link.md").symlink_to(t/"outside.md")
    for idx, data in enumerate((b"", b" ", "Ж🦀tail".encode(), b"\xffbad", b"abc", "ཆ\n".encode())):
        (root/"AGENTS.override.md").write_bytes(data)
        (root/"AGENTS.md").write_text("root fallback")
        (root/"a"/"AGENTS.md").write_text("mid 🦀")
        (root/"a"/"b"/"AGENTS.md").write_text("leaf text")
        for limit in (0,1,2,5,32):
            for case in ("ok","bad-input","bad-config"):
                x,y=run(a,root,limit,case),run(b,root,limit,case)
                assert json.dumps(x,separators=(",",":"))==json.dumps(y,separators=(",",":")), (idx,limit,case,x,y)
                print(json.dumps({"fixture":idx,"limit":limit,"case":case,"replies":x},separators=(",",":")).replace(str(root),"<ROOT>"))
                count+=1
assert count==90

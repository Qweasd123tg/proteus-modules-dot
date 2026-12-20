import json, os, subprocess, sys, tempfile
from pathlib import Path

before, after = map(Path, sys.argv[1:])
root_env = dict(os.environ, LC_ALL="C", LANG="C", PYTHONCOERCECLOCALE="0", PYTHONUTF8="0",
                PYTHONIOENCODING="ascii", PROTEUS_BACKGROUND_GUI_SESSION="fixture-private")
with tempfile.TemporaryDirectory() as td:
    helper = Path(td, "helper.py")
    for title, escaped in [("ASCII only",False),("Уведомление",False),("Уведомление",True)]:
        helper.write_text('import json\nprint(json.dumps([{"title":'+repr(title)+'}], ensure_ascii='+repr(escaped)+'))\n', encoding="utf-8")
        req=[dict(jsonrpc="2.0",id=1,method="tools/call",params=dict(name="windows",arguments={})),
             dict(jsonrpc="2.0",id=2,method="tools/list")]
        body="".join(json.dumps(r)+"\n" for r in req).encode("utf-8")
        for fixed,path in enumerate((before,after)):
            r=subprocess.run([sys.executable,"-B",path,"--helper",helper],input=body,env=root_env,capture_output=True,timeout=4)
            out=[json.loads(line) for line in r.stdout.splitlines()]
            if fixed or title=="ASCII only":
                assert r.returncode==0 and not r.stderr and [row["id"] for row in out]==[1,2],r
                assert json.loads(out[0]["result"]["content"][0]["text"])==[{"title":title}]
            elif escaped:
                assert r.returncode!=0 and b"UnicodeEncodeError" in r.stderr
            else:
                assert r.returncode==0 and out[0]["result"]["isError"]
print("3 paired real bridge + helper subprocesses under ASCII locale; raw and escaped Unicode window titles intact after fix")

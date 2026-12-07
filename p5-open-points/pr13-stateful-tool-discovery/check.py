"""Native stock SDK v7 conformance vs local private-state compatibility, no real profiles."""
from pathlib import Path
import hashlib, json, os, shutil, sqlite3, subprocess, sys, tempfile
home=Path(__file__).resolve().parent
if len(sys.argv)!=3: raise SystemExit("python3 check.py PATH_TO_CONFORMANCE PATH_TO_COUNTER")
conf,mod=(Path(s).resolve(strict=True) for s in sys.argv[1:])
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
pins={"conformance":"71d91fbd7248206b966c4d48213fc3399c223867a22ad2aa0f6e1b06242fe597",
      "counter":"97389e34bbe96ef09b3604399f7c38d3b9519d53c2839ee9ed7f6ce92a22fed9"}
assert {"conformance":sha(conf),"counter":sha(mod)}==pins
assert min(shutil.disk_usage(p).free for p in (home,Path("/tmp"))) >= 2**31
r={"binaries":pins,"cases":[]}
def probe(d,owner,method,args=None):
    exp={"slot":"tool","module_id":"example.counter","contract_version":"v7","module_config":{"owner":owner}}
    payload=None
    if method!="list":
        payload={"call":{"id":"r","name":method,"args":args or {},"surface":"function","raw_arguments":None},"cwd":str(d),"attribution":{"execution_id":"00000000-0000-4000-8000-000000000001","agent":None},"skills":{"disabled":[],"packages":[]}}
    cp=subprocess.run([str(conf),"--component-id","example-counter-"+owner,"--cwd",str(d),"--export",json.dumps(exp),"--probe-export","tool/example.counter","--probe-method","list" if method=="list" else "invoke","--probe-params",json.dumps(payload),"--",str(mod)],cwd=d,
                       env={"PATH":"/usr/bin:/bin","HOME":str(d),"TMPDIR":str(d),"LANG":"C"},
                       capture_output=True,text=True,check=True,timeout=12)
    z=json.loads(cp.stdout); assert z["handshake"]=="success" and z["probe"]["terminal"]=="success",z
    v=z["probe"]["result"]["result"]
    return sorted(x["spec"]["name"] for x in v) if method=="list" else (json.loads(v["output"]) if v["ok"] else v["error"])
with tempfile.TemporaryDirectory(prefix="synthetic-", dir=home) as w:
    root=Path(w); a=root/"owned"; a.mkdir()
    assert probe(a,"alpha","counter_bump",{"operation":"a"*32,"expected":0,"delta":9})=={"revision":1,"value":9}
    filename="counter-v1.sqlite"; f=a/filename
    b=root/"future-schema"; b.mkdir(); shutil.copyfile(f,b/filename)
    with sqlite3.connect(b/filename) as db: db.execute("PRAGMA user_version=2")
    db.close()
    for kind,d,owner,want in [("owner_matches",a,"alpha",{"revision":1,"value":9}),("owner_mismatch",a,"beta","wrong state owner"),("schema_version_mismatch",b,"alpha","unsupported state format")]:
        before=sha(d/filename)
        names=probe(d,owner,"list"); actual=probe(d,owner,"counter_read")
        assert names==["counter_bump","counter_read"],names
        assert actual==want if isinstance(want,dict) else want in actual,(actual,want)
        assert sha(d/filename)==before and sorted(x.name for x in d.iterdir())==[filename]
        r["cases"].append({"case":kind,"advertised":names,"read":actual,"unchanged_db":True})
r["scope"]="pinned public SDK example and stock conformance processes only; discovery is not host-issued namespace admission"
print(json.dumps(r,indent=2,ensure_ascii=False))

"""Real sqlite-memory SDK worker, isolated synthetic files only; no Core installation."""
import argparse, concurrent.futures, contextlib, hashlib, json, os, shutil, sqlite3, subprocess
from pathlib import Path

def sha(path):
    with path.open("rb") as fd:
        return hashlib.file_digest(fd, "sha256").hexdigest()

def sql(path, script):
    with contextlib.closing(sqlite3.connect(path)) as c:
        c.executescript(script)

def invoke(bin, slot, root, db, tool, args, timeout):
    # Confirm handshake and terminal reply before EOF so the invocation is not cancelled.
    import select, uuid
    call_id=str(uuid.uuid4())
    export={"slot":"tool","module_id":slot}
    wire={"protocol_version":"v3","component_id":"fixture",
          "exports":[{**export,"contract_version":"v7","composition":"ordered_many","host_features":[],
                      "module_config":{"path":str(db)}}]}
    params={"export":export,"lineage":{"root_invocation_id":"h:1:1","parent_invocation_id":None,"depth":0},
      "params":{"call":{"id":call_id,"name":tool,"args":args,"surface":"function","raw_arguments":None},
        "cwd":str(root),"attribution":{"execution_id":str(uuid.uuid4()),"agent":None},
        "skills":{"disabled":[],"packages":[]}}}
    lines=[{"jsonrpc":"2.0","id":"h:1:0","method":"initialize","params":wire},
           {"jsonrpc":"2.0","id":"h:1:1","method":"invoke","params":params}]
    proc=subprocess.Popen([str(bin)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
             cwd=root,env={"HOME":str(root),"PATH":os.defpath,"LANG":"C.UTF-8"})
    try:
        replies=[]
        for message in lines:
            proc.stdin.write((json.dumps(message)+"\n").encode());proc.stdin.flush()
            assert select.select([proc.stdout],[],[],timeout)[0], "worker timeout"
            replies.append(json.loads(proc.stdout.readline()))
        proc.stdin.close()
        assert proc.wait(timeout)==0 and not proc.stdout.read(1)
        hello,reply=replies
    finally:
        if proc.poll() is None:
            proc.kill();proc.wait()
        proc.stdin.close();proc.stdout.close();proc.stderr.close()
    assert hello["id"]=="h:1:0" and hello["result"]["protocol_version"]=="v3",hello
    assert reply["id"]=="h:1:1",reply
    result=reply["result"]["result"]
    assert result["call_id"]==call_id and result["ok"] is True and result["error"] is None,result
    return result

def main():
    p=argparse.ArgumentParser()
    for arg in ("stock","candidate","scratch"):
        p.add_argument("--"+arg, type=Path, required=True)
    for arg in ("stock-sha256","candidate-sha256"):
        p.add_argument("--"+arg, required=True)
    a=p.parse_args()
    old,new=(x.resolve(strict=True) for x in (a.stock,a.candidate))
    assert sha(old)==a.stock_sha256 and sha(new)==a.candidate_sha256 and sha(old)!=sha(new)
    root=a.scratch.absolute()
    assert not root.exists() and not root.is_symlink()
    assert min(shutil.disk_usage(root.parent).free,shutil.disk_usage("/tmp").free)>(2<<30)+(8<<20)
    root.mkdir(mode=0o700)
    fact=lambda x:dict(kind="fact",content="amber "+x,metadata={"label":x})
    def remember(bin,db,x):
        return invoke(bin,"sqlite_memory",root,db,"remember_fact",fact(x),8)
    def recall(bin,db):
        return invoke(bin,"sqlite_memory",root,db,"recall_memory",{"query":"amber","limit":8},8)["metadata"]["items"]
    def rejected(db, msg):
        before=sha(db)
        f={"jsonrpc":"2.0","id":"h:1:0","method":"initialize","params":{"protocol_version":"v3",
           "component_id":"fixture","exports":[{"slot":"tool","module_id":"sqlite_memory","contract_version":"v7",
           "composition":"ordered_many","module_config":{"path":str(db)},"host_features":[]}]}}
        exited=subprocess.run([str(new)],input=json.dumps(f)+"\n",text=True,capture_output=True,timeout=8,
                  env={"HOME":str(root),"PATH":os.defpath,"LANG":"C.UTF-8"},cwd=root)
        assert exited.returncode==1 and not exited.stdout and "sqlite-memory init failed" in exited.stderr and msg in exited.stderr, (exited.returncode,exited.stderr)
        assert sha(db)==before
    origin=root/"stock.sqlite"
    remember(old,origin,"first"); orig=sha(origin)
    assert recall(new,origin)==[fact("first")] and sha(origin)==orig
    # The existing complete catalog may be read while another writer has a reserved lock.
    with contextlib.closing(sqlite3.connect(origin)) as conn:
        conn.execute("BEGIN IMMEDIATE")
        assert recall(new,origin)==[fact("first")] and sha(origin)==orig
        conn.rollback()
    cases=[]
    for name,ddl in [("all","DROP TRIGGER memory_items_ai; DROP TRIGGER memory_items_ad; DROP TABLE memory_fts;"),
                     ("one_trigger","DROP TRIGGER memory_items_ai;")]:
        db=root/(name+".sqlite");shutil.copyfile(origin,db);sql(db,ddl)
        rejected(db,"offline copy")
        cases.append(name)
    # Compare the same incident on the baseline: opens with success, but the fact disappears from MATCH.
    masked=root/"masked.sqlite";shutil.copyfile(root/"all.sqlite",masked)
    assert recall(old,masked)==[] and sha(masked)!=sha(root/"all.sqlite")
    after=sha(masked);assert recall(new,masked)==[] and sha(masked)==after
    foreign=root/"foreign.sqlite";sql(foreign,"CREATE TABLE unrelated(note TEXT);");rejected(foreign,"offline copy")
    version=root/"future.sqlite";shutil.copyfile(origin,version);sql(version,"PRAGMA user_version=9;");rejected(version,"unsupported SQLite memory schema version")
    shared=root/"new.sqlite"
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        jobs=[pool.submit(remember,new,shared,n) for n in ("left","right")]
        for j in jobs: j.result()
    assert sorted(recall(new,shared),key=lambda x:x["content"])==[fact("left"),fact("right")]
    assert sha(origin)==orig
    report={"stock_sha256":sha(old),"candidate_sha256":sha(new),"scope":"standalone native worker SDK stdio; synthetic copies; no installed app",
        "partial_known_tree_denied_without_file_change":cases,"foreign_and_nonzero_version_denied_before_change":True,
        "stock_partial_recreated_empty_and_missed_fact":True,"healthy_old_file_unchanged":True,
        "healthy_open_under_other_writer_reservation":True,"concurrent_first_writers_both_recovered_after_reopen":True,
        "already_recreated_empty_index_still_needs_offline_repair":True}
    (root/"result.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report))
if __name__=="__main__": main()

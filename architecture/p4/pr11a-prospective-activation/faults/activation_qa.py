#!/usr/bin/env python3
"""Benevolent PR11 activation guard and lost-ACK tests over synthetic replicas.

No old-writer admission probes, production code, or live data. This is a
process/IO witness, not a simulated power loss or route-to-new-writer proof.
"""
from contextlib import closing
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import sqlite3
import subprocess
import uuid

PINS={
 "jsonl":{
  "sid":"d45c2049-7959-43c9-9b43-35c27312eb82","slot":"5156367234",
  "control":"3a3a076bbdd93fcaf40ec289a3eb63ca8a103985a9d34ee4c86b70d7e60e74ab",
  "session.json":"2c7c2e5cafcd6bcdbda6049ce4b1266ef3d9738027fc4a9e736fd330b5e861b3",
  "journal":"2a8998f74e92ae0904ffa1be48b0cb94531a23cefe894e42702c96fc95fa5ac4",
  "stock_snapshot":"2a8998f74e92ae0904ffa1be48b0cb94531a23cefe894e42702c96fc95fa5ac4",
  "metadata":"a4807902c168cd2ff3fc51995aff38af7b802ff70ac8f0f124b75d848303b61f",
  "objects":["0ebf7519ab5f5435b4e54bcf9d107285108a2e3011a19fb17baef28b24672533",
             "169b83cd707ad2a6661c1b68c04db0566ebd07fc6f8b198e1d48185f7c187fc3"],
  "db":"7f6b00dd712ddcbbbbbe2eafce982765e809db89a8ee85787272f7d4571aa9ba",
  "receipt":"9bb2f35a15050137ba8f7cccfbc908682092b9a712a26a69452d76a59a82e8bf",
 },
 "sqlite":{
  "sid":"fe70bb6c-1386-4407-be22-2b869edeb4ee","slot":"9445632238",
  "control":"706d8dc2708efd48abae2dd874220a2dd32c7b0caa7a245a87e13cfec6ffaea1",
  "session.json":"bf2e14fc4e6d8d8a0e99736c3c2ca78a69526222226d1db229885f32484430f4",
  "journal":"0fbd767201516ed0d8d10062f0a6196d034ea345ebb47ca8049ba07d7277ea94",
  "stock_snapshot":"0637474659d9311d8b1c2b5e17ea997c562ddd238c1d1ee5951ad07bb0530131",
  "metadata":"9f7e0aba7a234eb693780f6d2b0a86e0d9fd328860769b6ecb322033e21fe062",
  "objects":["893247f8c1da3b2197fa33b2ad69eaa03a78625f00f48536d7709262e8a5dec0",
             "388762074d43d1e7ea71ebfa7ca90cc8e36e0b626acc8fdd3d778ed6637cc639"],
  "db":"81b64c5b91c991c94e204f57a0985b188b717028df935427a45c53cc82646704",
  "receipt":"e22ebb6c8ec80aefe2b0ce1b4ae9ca65ef124b2b036793b383a4d96484db001f",
 },
}
PNG="65e026af82b2281370223745ad5c8f35f71344c0bc35d2d00b35809c81f45d8a"
DEFAULT_META="35ffa1a735b3b2e2b6adf2c53b100d002f7e8940c44b1b933ac8e092aae6654e"
REL="config/sessions/fixture|workspace"
FIELD="migration_activation"
COMMON=["/usr/bin/bwrap","--die-with-parent","--dev","/dev","--proc","/proc"]
ZERO="0"*64
REV={"session_seq":16,"history_revision":4}

def encode(obj,pretty=False):
    return (json.dumps(obj,indent=2,ensure_ascii=False) if pretty else
            json.dumps(obj,separators=(",",":"),ensure_ascii=False)).encode()+b"\n"

def digest(path):
    assert path.is_file() and not path.is_symlink()
    with path.open("rb") as fd: return hashlib.file_digest(fd,"sha256").hexdigest()

def write_new(path,data):
    with path.open("xb") as f: f.write(data)

def fresh_copy(src,dest,sha256):
    assert digest(src)==sha256,("input fingerprint",src)
    write_new(dest,src.read_bytes())
    assert digest(dest)==sha256 and not os.path.samefile(src,dest)

def test_case_groups(a,backend):
    pin=PINS[backend]
    short=pin["slot"]
    assert f'{uuid.UUID(pin["sid"]).int%10_000_000_000:010d}'==short
    slot_rel=f"{REL}/{short}"
    [session_meta]=(a.donor/f"http-{backend}"/"sessions").glob(f"*/{short}/session.json")
    source=session_meta.parent
    control_name=f".{short}.storage-control.json"
    control_donor=source.parent/control_name
    files={"session.json":pin["session.json"], f"journal.{backend}":pin["journal"],
           f"images/{PNG}":PNG, ".storage-metadata.json":pin["metadata"]}
    files.update({f".metadata-objects/{h}.json":h for h in pin["objects"]+[DEFAULT_META]})
    donor_db=a.staged/backend/"stage.sqlite"
    donor_receipt=a.staged/backend/"receipt.json"
    assert all(digest(source/f)==s for f,s in files.items())
    assert digest(control_donor)==pin["control"]
    assert digest(donor_db)==pin["db"] and digest(donor_receipt)==pin["receipt"]
    meta=json.loads(donor_receipt.read_bytes())
    manifest=meta["source_manifest"]
    assert manifest["session_id"]==pin["sid"]
    assert meta["rows"]==manifest["source_last_seq"]==REV["session_seq"]
    assert manifest["source_history_revision"]==REV["history_revision"]
    assert manifest["complete_session"] is False and manifest["legacy_records_included"] is True
    plan={"source_backend":backend,"source_session_id":pin["sid"],
          "source_control":json.loads(control_donor.read_bytes()),"source_control_sha256":pin["control"],
          "source_revision":REV,"source_content_sha256":pin["stock_snapshot"],
          "source_typed_records_sha256":manifest["typed_records_sha256"],
          "source_files":files,"destination_receipt_sha256":pin["receipt"]}
    assert FIELD not in plan["source_control"]
    root=a.work/backend
    root.mkdir(mode=0o700)
    assert not any((source/(f"journal.sqlite{s}")).exists() for s in ("-wal","-shm","-journal"))

    def prepare(name, obj=plan, *, alternate=False):
        work=root/name
        area=work/"isolated"
        for directory in (work,area,area/"workspace",area/"proof",area/"proof/destination"):
            directory.mkdir(mode=0o700)
        slot=area/slot_rel
        slot.mkdir(mode=0o700,parents=True)
        for key,sha in files.items():
            target=slot/key
            target.parent.mkdir(mode=0o700,exist_ok=True,parents=True)
            fresh_copy(source/key,target,sha)
        ctrl=slot.parent/control_name
        fresh_copy(control_donor,ctrl,pin["control"])
        # The stage path is deliberately in one canonical private parent,
        # separate from both source slot and plan file.
        dest=area/"proof/destination/archive.sqlite"
        receipt=dest.with_name("receipt.json")
        fresh_copy(donor_db,dest,pin["db"])
        fresh_copy(donor_receipt,receipt,pin["receipt"])
        pf=area/"proof/plan.json"
        write_new(pf,encode(obj,pretty=alternate))
        return work,area,slot,ctrl,dest,receipt,pf

    def command(ctx,pf,expected):
        _,area,slot,_,dest,receipt,_=ctx
        actual=lambda path:"/fixture/"+str(path.relative_to(area))
        return COMMON+["--ro-bind","/usr","/usr","--symlink","usr/lib","/lib",
                       "--symlink","usr/lib64","/lib64","--symlink","usr/bin","/bin",
                       "--tmpfs","/tmp","--bind",str(area),"/fixture","--ro-bind",str(a.native),"/runner/activate",
                       "--ro-bind",str(slot),actual(slot),"--ro-bind",str(dest.parent),actual(dest.parent),
                       "--chdir","/fixture/workspace","--clearenv","--","/runner/activate",
                       "--offline-fixture","/fixture",actual(slot),actual(pf),expected,actual(dest),actual(receipt)]

    def run(ctx,label,mode="ok",expect=None,plan_alt=None,known_plan_sha=None):
        work,area,slot,ctrl,dest,receipt,pf=ctx
        pf=plan_alt or pf
        expected=known_plan_sha or digest(pf)
        cmd=command(ctx,pf,expected)
        conserved={path:digest(path) for path in (dest,receipt,pf,*[slot/f for f in files])}
        if mode=="lost_ack":
            read_fd,write_fd=os.pipe()
            os.close(read_fd)
            try:
                out=subprocess.run(cmd,stdin=subprocess.DEVNULL,stdout=write_fd,stderr=subprocess.PIPE,
                                   timeout=12,check=False)
            finally:
                os.close(write_fd)
        else:
            out=subprocess.run(cmd,stdin=subprocess.DEVNULL,capture_output=True,timeout=12,check=False)
        write_new(work/f"{label}.stderr",out.stderr)
        if out.stdout is not None: write_new(work/f"{label}.stdout",out.stdout)
        assert all(digest(path)==h for path,h in conserved.items()),(label,"source or destination bytes changed")
        if mode=="fail":
            assert out.returncode==1 and not out.stdout and expect in out.stderr,(label,out.returncode,out.stdout,out.stderr)
            return None
        if mode=="lost_ack":
            assert (out.returncode in (-signal.SIGPIPE,1,101)
                    and (out.returncode==-signal.SIGPIPE or b"Broken pipe" in out.stderr)),(out.returncode,out.stderr)
            return None
        assert out.returncode==0, (label,out.returncode,out.stderr)
        doc=json.loads(out.stdout)
        assert doc["outcome"] in ("activated","already_activated") and doc["plan_sha256"]==expected
        assert doc["control_sha256"]==digest(ctrl) and doc["destination_seal_sha256"]==meta["seal_sha256"]
        assert doc["route_cutover_validated"] is False and doc["new_writer_validated"] is False
        return doc

    def no_authority_change(ctx):
        _,_,slot,ctrl,*_=ctx
        assert digest(ctrl)==pin["control"] and FIELD not in json.loads(ctrl.read_bytes())
        # The guard may update/create diagnostic lock text; it must not change
        # durable control or source, and must leave no active temp authority.
        assert not any(".tmp" in p.name or "activation" in p.name for p in slot.parent.iterdir())
    def marker(ctx):
        ctrl=ctx[3]
        data=json.loads(ctrl.read_bytes())
        assert data[FIELD]["plan_sha256"] and set(data)==set(plan["source_control"])|{FIELD}
        assert all(data[k]==v for k,v in plan["source_control"].items())
        return data[FIELD],digest(ctrl),(ctrl.stat().st_dev,ctrl.stat().st_ino)

    cases={}
    def neg(name,candidate,diag):
        ctx=prepare(name,candidate)
        run(ctx,"activation",mode="fail",expect=diag)
        no_authority_change(ctx)
        cases[name]="refused; original authority unchanged"
    neg("wrong-receipt-pin",plan|{"destination_receipt_sha256":ZERO},b"destination receipt digest mismatch")
    neg("wrong-source-revision",plan|{"source_revision":REV|{"history_revision":3}},b"destination manifest differs from pinned source")
    neg("wrong-source-typed-fingerprint",plan|{"source_typed_records_sha256":ZERO},b"destination manifest differs from pinned source")
    bad=prepare("wrong-plan-pin")
    run(bad,"activation",mode="fail",expect=b"plan",known_plan_sha=ZERO)
    no_authority_change(bad)
    cases["wrong-plan-pin"]="refused; original authority unchanged"

    drift=prepare("stale-source-file")
    src=drift[2]/f"journal.{backend}"
    if backend=="jsonl":
        old=src.read_bytes()
        head,rest=old.split(b"\n",1)
        src.write_bytes(head+b" \n"+rest)
        assert [json.loads(x) for x in old.splitlines()]==[json.loads(x) for x in src.read_bytes().splitlines()]
    else:
        with closing(sqlite3.connect(src.as_uri()+"?mode=rw",uri=True)) as db:
            before=db.execute("SELECT sequence,record_id,payload FROM journal ORDER BY sequence").fetchall()
            db.execute("PRAGMA user_version=1")
            db.commit()
            assert before==db.execute("SELECT sequence,record_id,payload FROM journal ORDER BY sequence").fetchall()
    assert digest(src)!=pin["journal"]
    run(drift,"activation",mode="fail",expect=b"source file digest mismatch")
    no_authority_change(drift)
    cases["stale-source-file"]="changed file bytes with unchanged logical records refused"

    altered=prepare("tampered-destination")
    with closing(sqlite3.connect(altered[4].as_uri()+"?mode=rw",uri=True)) as db:
        old,=db.execute("SELECT payload FROM journal WHERE sequence=2").fetchone()
        assert db.execute("UPDATE journal SET payload=? WHERE sequence=2",(old+b" ",)).rowcount==1
        db.commit()
    run(altered,"activation",mode="fail",expect=b"seal mismatch")
    no_authority_change(altered)
    cases["tampered-destination"]="valid JSON with changed physical bytes refused"

    baseline=prepare("alternate-valid-alone",alternate=True)
    alternate=run(baseline,"activation")
    assert alternate["outcome"]=="activated"
    ctx=prepare("lost-ack-and-conflict")
    run(ctx,"initial-broken-pipe",mode="lost_ack")
    once=marker(ctx)
    assert once[0]["plan_sha256"]==digest(ctx[-1])
    after=run(ctx,"retry")
    assert after["outcome"]=="already_activated" and marker(ctx)==once
    contender=ctx[-1].with_name("competing-plan.json")
    write_new(contender,encode(plan,pretty=True))
    assert digest(contender)==alternate["plan_sha256"]!=after["plan_sha256"]
    run(ctx,"competing-marker",mode="fail",expect=b"source control changed or conflicts with activation",plan_alt=contender)
    assert marker(ctx)==once
    # An independently re-pinned caller's reported stock digest is advisory
    # in this prototype. The frozen source file map is enforced separately.
    # Exercise that distinction on another synthetic, isolated copy only.
    claimed=prepare("caller-stock-digest-is-attested",plan|{"source_content_sha256":ZERO})
    advisory=run(claimed,"activation")
    assert advisory["outcome"]=="activated" and marker(claimed)[0]["source_content_sha256"]==ZERO
    again=run(ctx,"retry-after-conflict")
    assert again==after and marker(ctx)==once
    race=prepare("two-native-contenders")
    p_a=race[-1]
    p_b=p_a.with_name("competing-plan.json")
    write_new(p_b,encode(plan,pretty=True))
    race_sources={p:digest(p) for p in (race[4],race[5],p_a,p_b,*[race[2]/f for f in files])}
    with subprocess.Popen(command(race,p_a,digest(p_a)),stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE,stderr=subprocess.PIPE) as actor_a, \
         subprocess.Popen(command(race,p_b,digest(p_b)),stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE,stderr=subprocess.PIPE) as actor_b:
        snapshots=[]
        for actor in (actor_a,actor_b):
            try:
                stdout,stderr=actor.communicate(timeout=12)
                snapshots.append((actor.returncode,stdout,stderr))
            finally:
                if actor.poll() is None:
                    actor.kill()
                    actor.wait(timeout=4)
    assert sorted(r[0] for r in snapshots)==[0,1],snapshots
    winner_i=next(i for i,result in enumerate(snapshots) if result[0]==0)
    winner=(p_a,p_b)[winner_i]
    loser=(p_a,p_b)[1-winner_i]
    first_reply=json.loads(snapshots[winner_i][1])
    assert first_reply["outcome"]=="activated" and first_reply["plan_sha256"]==digest(winner)
    failed=snapshots[1-winner_i]
    assert not failed[1] and any(msg in failed[2] for msg in (
        b"active writer in another process",b"source control changed or conflicts with activation")),failed
    sole=marker(race)
    assert sole[0]["plan_sha256"]==digest(winner)
    run(race,"race-retry-loser",mode="fail",expect=b"source control changed or conflicts with activation",plan_alt=loser)
    retry_winner=run(race,"race-retry-winner",plan_alt=winner)
    assert retry_winner["outcome"]=="already_activated" and marker(race)==sole
    assert all(digest(p)==h for p,h in race_sources.items())
    assert all(digest(source/f)==s for f,s in files.items()) and digest(control_donor)==pin["control"]
    assert digest(donor_db)==pin["db"] and digest(donor_receipt)==pin["receipt"]
    return dict(rejected=cases,ack_channel_broken_before_launch=True,
                accepted_after_lost_ack="already_activated",winner_marker_same_bytes_and_inode=True,
                competing_plan_distinct_accepted_on_pristine_replica=True,
                competing_plan_after_winner_refused=True,two_native_contenders_admitted_exactly_one=True,
                old_source_and_sealed_destination_preserved=True,
                caller_attested_stock_content_sha_not_recomputed=True,
                route_cutover_validated=False,new_writer_validated=False,power_loss_validated=False)

def main():
    args=argparse.ArgumentParser(description=__doc__)
    for k in ("native","donor","staged","work"): args.add_argument("--"+k,required=True,type=Path)
    args.add_argument("--native-sha",required=True)
    a=args.parse_args()
    assert digest(a.native)==a.native_sha
    a.work=a.work.resolve()
    a.work.mkdir(mode=0o700)
    assert shutil.disk_usage(a.work).free>=2**31 and shutil.disk_usage("/tmp").free>=562036736
    assert all(not a.work.is_relative_to(path) for path in (a.donor,a.staged))
    report=dict(schema="proteus-pr11-activation-qa/v0",native_sha256=a.native_sha,synthetic_only=True,
                runs={b:test_case_groups(a,b) for b in PINS})
    assert digest(a.native)==a.native_sha
    write_new(a.work/"result.json",encode(report))
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()

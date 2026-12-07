#!/usr/bin/env python3
"""Paired legitimate storage initialize/reopen against a fresh and an occupied slot."""
import json,os,sys,tempfile
from pathlib import Path
helper = Path(__file__).with_name('physical_sdk.py')
import hashlib
assert hashlib.sha256(helper.read_bytes()).hexdigest()=='c8e98b65eb5b72c8580f021f3bf121df1fabf759bc39446524ea3bc07688feb6'
from physical_sdk import digest,get_cfg,identity, mkdir,physical,result,run_core,sdk_session,snapshot
def main():
 assert len(sys.argv)==8,"check_slot.py HOST HOST_SHA BEFORE BEFORE_SHA AFTER AFTER_SHA SCRATCH"
 binaries=[Path(sys.argv[i]).resolve(strict=True) for i in (1,3,5)]
 for p,i in zip(binaries,(2,4,6)):assert digest(p)==sys.argv[i]
 host,*workers=binaries
 work=Path(sys.argv[7]).resolve(strict=True)
 os.environ["TMPDIR"]=str(work)
 tempfile.tempdir=str(work)
 observations=[]
 with tempfile.TemporaryDirectory(dir=work,prefix="slot-owner-") as temp:
  base=Path(temp)
  exe=mkdir(base/"host-dir")/"host"
  os.link(host,exe)
  for i,worker in enumerate(workers):
   rows={}
   for fmt in ("jsonl","sqlite"):
    r=mkdir(base/(str(i)+"-"+fmt)); home=mkdir(r/"home")
    good=mkdir(r/"good"); occupied=mkdir(r/"occupied")
    born=run_core(exe,worker,good,home,fmt,"run",r,"seed")
    assert born["code"]==0 and not born["stderr"], {k:born[k] for k in ("code","stderr","opens")}
    result(born["wire"],("initialize","append_accepted"),bridged=True)
    init=born["wire"]["frames"][0]["request"]
    assert get_cfg(init)["mode"]=="create_new"
    reopened=run_core(exe,worker,good,home,fmt,"show",r,"show")
    assert reopened["code"]==0 and reopened["opens"]==["host"] and reopened["stdout"]==born["stdout"]
    result(reopened["wire"],("initialize","accepted"),bridged=True)
    p,head,physical_rows=physical(good,fmt)
    assert len(physical_rows)==2
    [good_event]=good.iterdir()
    event=mkdir(occupied/good_event.name)
    slot=event/p.parent.relative_to(good_event)
    slot.mkdir(parents=True,mode=0o700)
    original=identity(slot)
    before=snapshot(event)
    missing=run_core(exe,worker,occupied,home,fmt,"show",r,"empty")
    assert missing["code"]>0 and not missing["stdout"] and missing["opens"]==["host"]
    assert [v["request"]["method"] for v in missing["wire"]["frames"]]==["initialize"]
    assert snapshot(event)==before and identity(slot)==original
    denied=sdk_session(worker,event,fmt,[init])
    assert denied["code"]>0 and denied["frames"]==[{"request":init,"response":None}]
    assert "File exists (os error 17)" in denied["stderr"]
    lock=slot.with_name("."+slot.name+".write.lock")
    assert lock.read_text()==f"pid={denied['pid'][0]}\n"
    after=snapshot(event)
    assert set(after)-set(before)=={str(lock.relative_to(event))}
    assert all(after[k]==v for k,v in before.items())
    assert not list(slot.iterdir()) and identity(slot)==original
    rows[fmt]=dict(two_physical_rows=True,identical_cold_receipt=True,empty_reserved_open_read_only=True,create_new_does_not_adopt_existing_empty_dir=True,only_diagnostic_lock_created_by_create_attempt=True)
   observations.append(rows)
 assert observations[0]==observations[1]
 print(json.dumps({"host_sha256":sys.argv[2],"worker_sha256":[sys.argv[4],sys.argv[6]],"cases":observations[1]},indent=2,sort_keys=True))
if __name__=="__main__":main()

#!/usr/bin/env python3
"""Reconcile a finished synthetic write whose receipt was not delivered."""
import sys, tempfile, json, shutil, hashlib
from pathlib import Path

gate_dir = Path(__file__).resolve().parent.parent / "pr-05f-admission-notice"
# Use the already published/tested reference bridge, not a PATH import.
assert hashlib.sha256((gate_dir / "process_gate.py").read_bytes()).hexdigest() == "b5ef5483ea62b823a2ee1f20307ce1f96df7dbac47f58a0f5d0c7bbf0d919000"
sys.path.insert(0, str(gate_dir))
from process_gate import Driver, calls, filehash, private, ro_result, TYPED, canonical, sha, only_host, durable_snapshot, snapshot
base,host,host_sha,worker,worker_sha=sys.argv[1:]
host,worker=Path(host).resolve(strict=True),Path(worker).resolve(strict=True)
def assert_unchanged():
 assert filehash(host)==host_sha and filehash(worker)==worker_sha
assert_unchanged()
with tempfile.TemporaryDirectory(prefix="lost-receipt-",dir=base) as tmp:
 root=Path(tmp)
 watch=private(root/'exec')
 exe=watch/'host'
 shutil.copy2(host,exe)
 exe.chmod(0o700)
 assert filehash(exe)==host_sha
 cases={}
 for fmt in ('sqlite','jsonl','sqlite-execution-log','jsonl-execution-log'):
  modern=fmt.endswith('-execution-log')
  driver=Driver(exe,worker,watch,private(root/fmt))
  out,events,opens=driver.cli(fmt,drop="commit",imp="fold" if fmt.startswith("sqlite") else "sorted")
  assert opens==["host","admitted","host","terminal"], opens
  assert calls(events)==[("create_new","initialize"),("create_new","append_accepted"),("open_existing","initialize"),("open_existing","accepted")]
  assert [r.get("t") for r in events].count("physical_H1")==int(modern)
  assert [r.get("t") for r in events].count("physical_H2")==int(modern)
  i=next(i for i,r in enumerate(events) if r.get("t")=="dropped_commit")
  ro_result(events[i+1:],"verified_accepted")
  receipt=json.loads(out)["receipt"]
  assert receipt["accepted"]==TYPED and receipt["sequence"]==(2 if modern else 1)
  assert events[i]["digest"]==sha(canonical(receipt))
  primary=durable_snapshot(snapshot(driver.root),fmt)
  for verb in ("show","run"):
   repeated,events,opens=driver.cli(fmt,verb=verb,imp="sorted")
   only_host(opens)
   ro_result(events,"verified_accepted")
   assert repeated==out and durable_snapshot(snapshot(driver.root),fmt)==primary
  cases[fmt]=dict(receipt_sha256=hashlib.sha256(out).hexdigest(),original_compute=1,cold_show_compute=0,cold_duplicate_compute=0,read_only_reconciliation=True)
 assert filehash(exe)==host_sha
assert_unchanged()
print(json.dumps({'host_sha256':host_sha,'worker_sha256':worker_sha,'cases':cases},indent=2,sort_keys=True))

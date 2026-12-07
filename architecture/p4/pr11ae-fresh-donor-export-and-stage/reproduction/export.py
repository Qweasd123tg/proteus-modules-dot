#!/usr/bin/env python3
"""Run PR10j read-side export on two private byte-identical copies, never the donor itself."""
import hashlib,json,os,re,shutil,stat,subprocess,sys,tempfile
from pathlib import Path
if not __debug__: sys.exit("Do not disable checks.")
root=Path(__file__).resolve().parent; recovery=root.parent
worker=recovery/"modules-build/target-ordinary/debug/proteus-session-storage-module"
binary=root/"legacy_session_preflight"
def raw(b): return hashlib.sha256(b).hexdigest()
def h(p): return raw(p.read_bytes())
def etag(x): return raw(json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode())
def inv(d):
    out={}
    for p in sorted(d.rglob("*")):
        if p.is_symlink(): raise ValueError("symlink in synthetic donor")
        if p.is_dir(): out[p.relative_to(d).as_posix()]=None
        elif p.is_file() and stat.S_ISREG(p.stat().st_mode): out[p.relative_to(d).as_posix()]=h(p)
        else: raise ValueError("special file in synthetic donor")
    return out
donor=Path(sys.argv[1]).resolve(strict=True); assert donor.parent==recovery/"pr11ae-capture"
seedpath=donor/"resume-receipt.json"; donor0=inv(donor)
assert h(binary)==(root/"native.sha256").read_text().split()[0]
assert h(worker)=="9009daf701a26b1268f14de3fafc283725f29fb02129bb9e2aefce78a97b6199"
seed=json.loads(seedpath.read_bytes())
assert seed['type']=='ordinary-synthetic-resume-v1' and seed['format']=='jsonl'
assert seed['rows']==2 and seed['model_requests']==0 and seed['interrupted_turns']==0
slot=Path(seed['slot']); journal=Path(seed['journal']); assert (donor/slot).resolve(strict=True).is_relative_to(donor)
assert (donor/journal).resolve(strict=True).is_relative_to(donor/slot)
assert not slot.is_absolute() and not journal.is_absolute() and '..' not in slot.parts and '..' not in journal.parts and re.fullmatch(r'\d{10}',slot.name)
run=Path(tempfile.mkdtemp(prefix="execution-",dir=root)); seedrev=seed['revision']; outputs=[]
def run_once(i):
    d=run/f"pass-{i}"; d.mkdir(); c=d/"donor"; shutil.copytree(donor,c)
    assert inv(c)==donor0
    # Unmoved original is never opened by the worker. A relocated writable
    # copy causes ordinary storage to refresh its path/inode-keyed catalog.
    # Make the full expendable copy read-only, including directory rename.
    for obj in c.rglob("*"): obj.chmod(0o500 if obj.is_dir() else 0o400)
    c.chmod(0o500)
    env={'PATH':os.environ['PATH'],'LANG':'C.UTF-8'}
    for var in ['HOME','XDG_DATA_HOME','XDG_CACHE_HOME','XDG_CONFIG_HOME','XDG_STATE_HOME','TMPDIR']:
        p=d/var; p.mkdir(); env[var]=str(p)
    export=d/"export.json"; report=d/"preflight.json"
    with report.open("xb") as stdout,(d/"stderr.log").open("xb") as stderr:
        subprocess.run([binary,"jsonl",worker,c/slot,"--stage-compatibility-archive",export],cwd=d,env=env,check=True,timeout=60,stdout=stdout,stderr=stderr)
    assert inv(c)==donor0, "input copy modified"
    assert export.stat().st_mode & 0o777 == 0o600
    a=json.loads(export.read_bytes()); m=a['manifest']; rows=a['rows']; f=json.loads(report.read_bytes())
    assert a['ordered_projection_version']==1 and a['compatibility_archive_version']==1 and m['legacy_records_included'] is True
    assert f['session_id']==m['session_id']==seed['session']['session_id']
    assert f['revision']==seedrev and seedrev['history_revision']==m['source_history_revision'] and seedrev['session_seq']==m['source_last_seq']
    assert f['history_messages']==m['history_messages']==seed['rows'] and m['row_count']==len(rows)==m['source_last_seq'] and rows
    assert [r['session_seq'] for r in rows]==list(range(1,len(rows)+1))
    assert all(r['session_id']==m['session_id'] and etag(r['legacy_record'])==r['source_record_sha256'] for r in rows)
    assert f['ordered_export_manifest_sha256']==etag(m) and m['ordered_rows_sha256']==etag(rows)
    assert f['typed_records_sha256']==m['typed_records_sha256']==raw(''.join(r['source_record_sha256'] for r in rows).encode())
    assert m['ordered_history_sha256']==f['ordered_history_sha256']
    return h(export),h(report),m,export
try:
    for i in [1,2]: outputs.append(run_once(i))
finally: assert inv(donor)==donor0,"canonical synthetic donor changed"
assert outputs[0][:3]==outputs[1][:3]; digest,rd,m,ep=outputs[0]
proof={'export_sha256':digest,'export':str(ep),'preflight_sha256':rd,'source_rev':seedrev,'rows':m['row_count'],'session_id':m['session_id'],'source_seed_receipt_sha256':h(seedpath),'source_storage_resume_etag':seed['storage_value_etag'],'source_history_etag':seed['history_etag'],'source_journal_sha256':h(donor/journal),'source_inventory_sha256':etag(donor0),'pass_count':2,'canonical_source_and_copies_unchanged':True,'exporter_sha256':h(binary),'ordinary_worker_sha256':h(worker),'expected_history_checked_by_ordinary_capture':True,'selected_reopen_tested':False}
(run/"export-receipt.json").write_text(json.dumps(proof,indent=2)+"\n"); print(run/"export-receipt.json")

#!/usr/bin/env python3
"""Read-only cross-check of a synthetic positive offline native activation and retry."""
import argparse, hashlib, json, re, sqlite3, stat
from pathlib import Path
P=argparse.ArgumentParser()
P.add_argument("run",type=Path,help="completed private native runner receipt")
a=P.parse_args()
REC=Path(__file__).resolve().parent.parent
DON=REC/"pr11ae-capture/donor-1"
X=REC/"pr11ae-export/execution-5znfq4mh"
S=REC/"pr11ae-stageprep/stage-6osbcj3m"
def check(x,why):
    if not x: raise ValueError(why)
def read(p):
    p=Path(p)
    check(not p.is_symlink() and stat.S_ISREG(p.lstat().st_mode),"expected regular input")
    return p.read_bytes()
def doc(p):return json.loads(read(p))
def sha(p):return hashlib.sha256(read(p)).hexdigest()
def eq(lhs,rhs,why):
    if lhs!=rhs:raise ValueError(why)
def walk(p):
    ans={}
    for f in p.rglob('*'):
        check(not f.is_symlink(),"source link")
        if not f.is_dir():ans[f.relative_to(p).as_posix()]=sha(f)
    return ans
def stable(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
run_path=a.run.resolve(strict=True)
run_root=run_path.parent
check(run_root.parent==REC/'pr11af-runner' and run_root.name.startswith('positive-'),'unexpected run root')
run=doc(run_path);eq(run['kind'],'offline-positive-activation-only','unexpected run')
a.clone_slot=run['slot'];a.db=run_root/'destination/staged.sqlite';a.plan=run_root/'plan.json';a.receipt=run_root/'receipt.json'
a.first=run_root/'call-1.stdout';a.retry=run_root/'call-2.stdout'
s1=doc(run_root/'call-1.stat.json');s2=doc(run_root/'call-2.stat.json');eq(s1,s2,'retry stat changed')
a.first_dev=s1['dev'];a.first_ino=s1['ino']
for idx,path in enumerate((a.first,a.retry)):
    eq(run['calls'][idx],{'native':doc(path),'exit':0,'control_stat':(s1,s2)[idx]},'native exit/bytes/stat discrepancy')
    eq(read(path.with_suffix('.stderr')),b'','unexpected diagnostic')
snap_path=Path(run['snapshot_evidence']).resolve(strict=True)
check(snap_path.parent.parent==REC/'pr11af-snapshot','expected native independent snapshot')
eq(sha(snap_path),run['snapshot_evidence_sha256'],'different snapshot receipt')
snap=doc(snap_path)
eq(snap['witness'],'stock-opensnapshot-fingerprint/v1','not stock snapshot evidence')
eq(snap['collector_tree'],'d15f3feba19b423b6aa6321e44a71351fb099573','collector tree')
eq(snap['production_sources_changed'],0,'not a test-only collector')
eq(snap['native_collector_sha256'],sha(REC/'pr11af-snapshot/legacy_session_preflight'),'native collector')
eq(snap['ordinary_worker_sha256'],sha(REC/'modules-build/target-ordinary/debug/proteus-session-storage-module'),'stock worker')
eq(snap['passes'],2,'two independent snapshots required')
eq(snap['patch_sha256'],sha(REC/'pr11af-snapshot/stock-opensnapshot-content.patch'),'different collector patch')
eq(snap['patch_sha256'],'b9095255c58e26c34efbc78573c44ab78b754c1f17891233602a8f56a052700a','changed stock projection')
eq(snap['ordinary_worker_sha256'],'9009daf701a26b1268f14de3fafc283725f29fb02129bb9e2aefce78a97b6199','not pinned ordinary worker')
eq(sha(DON/'resume-receipt.json'),'fff0cf51666a03839d9bfde2dd5d0e3f6b497110adfffb2229918779d9496824','ordinary Resume evidence')
eq(snap['independent_ordinary_resume_receipt_sha256'],sha(DON/'resume-receipt.json'),'ordinary Resume evidence missing')
a.snapshot_sha=snap['source_content_sha256']
eq(a.snapshot_sha,run['source_content_sha256'],'different source snapshot')
for i in (1,2):
    sp=snap_path.parent/f'pass-{i}'
    snap_report=doc(sp/'preflight.json')
    eq(sha(sp/'preflight.json'),snap['collector_report_sha256'],'different collector report')
    eq(snap_report.pop('source_content_sha256'),a.snapshot_sha,'different stock OpenSnapshot')
    eq(snap_report,doc(X/(f'pass-{i}')/'preflight.json'),'other native report fields changed')
    eq(sha(sp/'export.json'),sha(X/(f'pass-{i}')/'export.json'),'export changed')
    eq(walk(sp/'copy'),walk(DON),'sealed snapshot donor bytes differ')
    for file in (sp/'copy').rglob('*'):
        eq(stat.S_IMODE(file.lstat().st_mode),0o500 if file.is_dir() else 0o400,'unexpected sealed copy mode')
seed=doc(DON/'resume-receipt.json')
src=(DON/seed['slot']).resolve(strict=True)
eq(seed['revision'],{'session_seq':4,'history_revision':2},"not the pinned native capture")
eq(seed['storage_value_etag'],'db19236225c01618d552a8d3f4b69924917462a14555785cf75272bff81999b8','not the original Resume')
eq(seed['history_etag'],'4b7d568ee4ba73c7d92e7fa5180009e12fc0acc6082193c0f660016477803408','not canonical history')
eq(sha(src/'journal.jsonl'),'255045cf62f9a43a245135e7dd01b9866fc04b35e970068030ce1e46dbad2dec','not original journal')
binary=REC/'pr11ae-stageprep/target/debug/examples/pr11a-activate'
eq(sha(binary),'62901185f0f4262c988251cf340ce504cb0ae72211e9fdc0347655eedc502b90','different native binary')
export=X/'pass-1/export.json';archive=doc(export)
for d in [export,X/'pass-2/export.json',S/'pinned-export.json']:
    eq(sha(d),'9054eddf47b0046d22ac8859dbb5d0046a17e46989ff3b26dd9e1c5baa6a66ec','altered archive')
for i in (1,2):
    sealed=X/(f'pass-{i}')/'donor'/seed['slot']
    eq(walk(src.parent),walk(sealed.parent),'donor does not match sealed export copy')
slot=Path(a.clone_slot).resolve(strict=True);check(not slot.is_relative_to(DON) and slot!=src and slot.is_relative_to(REC/'pr11af-runner'),'expected activation runner clone')
sc=src.parent/('.'+src.name+'.storage-control.json');cc=slot.parent/('.'+slot.name+'.storage-control.json')
old=doc(sc);new=doc(cc)
eq(s1['sha256'],sha(cc),'marker changed after native results')
check(not cc.samefile(sc) and not Path(a.db).samefile(S/'physical/staged.sqlite'),'original inode used in clone')
check(not any((slot/r).samefile(src/r) for r in walk(src)),'source clone shares file inode')
eq(set(p.name for p in slot.parent.iterdir()),{slot.name,cc.name,'.'+slot.name+'.write.lock'},'extra source sibling')
eq(len(walk(src.parent)),7,'original seven file donor inventory')
check(bool(re.fullmatch(rb'pid=[1-9][0-9]*\n',read(slot.parent/('.'+slot.name+'.write.lock')))),'unexpected lock')
eq(set(p.name for p in Path(a.db).parent.iterdir()),{Path(a.db).name},'extra destination sibling')
eq(sha(sc),'190f303d3570c935bbaaaf99ec20cbefc0f25f7a12ab7ea559bb91c2a91c47cc','original control changed')
eq(set(new),{'migration_activation','generation','incarnation','deleted','deletes'},'unexpected ledger fields')
eq({k:v for k,v in new.items() if k!='migration_activation'},{'incarnation':None,**old},'original ledger semantics changed')
eq(walk(src),walk(slot),'slot payload differs')
eq(len(walk(src)),5,'source slot count')
plan=doc(a.plan);dst=doc(a.receipt);sm=dst['source_manifest']
eq(sha(a.db),sha(S/'physical/staged.sqlite'),'different target')
eq(sha(a.db),'feda3a36172e94234ddba3d9fec0a92d1d4498ba8c3e01d631fb92fdd41cf1d8','changed stage')
eq(sha(a.receipt),sha(S/'stage-receipt.json'),'different stage receipt')
eq(sha(a.receipt),'e0a5b0307fa62ea6e35f4e835983b9253a4291349ddd1f77430b73cd2b3bda1f','changed receipt')
eq(dst['seal_sha256'],'1e13fb590825d238e05eff694a01e7f140e95a30aa6791ff9d970401b5cd5f49','changed seal')
eq(sm,dict(archive['manifest'],pinned_export_file_sha256=sha(export)),'changed ordered manifest')
eq(dst['export_file_sha256'],sha(export),'unbound ordered export')
eq(plan['source_files'],walk(src),'incomplete source file closure')
eq(plan['source_revision'],seed['revision'],'revision')
eq(plan['source_session_id'],seed['session']['session_id'],'session identity')
eq(plan['source_backend'],'jsonl','source backend')
eq({'incarnation':None,**plan['source_control']},{'incarnation':None,**old},'source control')
eq(plan['source_control_sha256'],sha(sc),'source control SHA')
eq(plan['destination_receipt_sha256'],sha(a.receipt),'target receipt SHA')
eq(plan['source_typed_records_sha256'],sm['typed_records_sha256'],'typed record SHA')
check(re.fullmatch('[0-9a-f]{64}',a.snapshot_sha),'expected native snapshot SHA')
eq(plan['source_content_sha256'],a.snapshot_sha,'native content SHA')
db=Path(a.db).resolve(strict=True)
with sqlite3.connect(db.as_uri()+'?mode=ro&immutable=1',uri=True) as c:
    eq(c.execute('pragma quick_check').fetchall(),[('ok',)],'quick check')
    rows=c.execute('select sequence,record_id,payload from journal order by sequence').fetchall()
    eq([(i,idx,json.loads(p)) for i,idx,p in rows],[(r['session_seq'],r['record_id'],r) for r in archive['rows']],'staged physical rows vs ordered export')
    eq(len(rows),4,'record count')
    line=c.execute('select scope,log_id,incarnation,source_manifest,row_count,seal_sha256 from stage_manifest').fetchall()
    eq(len(line),1,'one stage manifest')
    x=line[0];eq([*x[:3],json.loads(x[3]),*x[4:]], [dst[k] for k in ('scope','log_id','incarnation','source_manifest','rows','seal_sha256')],'physical manifest vs receipt')
check(not any(Path(str(db)+s).exists() for s in ('-wal','-shm','-journal')),'unexpected sqlite sidecars')
m=new['migration_activation'];eq(m,{
 'version':1,'state':'activated_fixture','plan_sha256':sha(a.plan),'source_session_id':plan['source_session_id'],'source_generation':old['generation'],'source_revision':seed['revision'],'source_content_sha256':a.snapshot_sha,'source_typed_records_sha256':sm['typed_records_sha256'],
 'destination_scope':dst['scope'],'destination_log_id':dst['log_id'],'destination_incarnation':dst['incarnation'],'destination_seal_sha256':dst['seal_sha256'],'destination_receipt_sha256':sha(a.receipt)},'activation marker not bound end to end')
for path,expect in [(a.first,'activated'),(a.retry,'already_activated')]:
    eq(doc(path),{'outcome':expect,'control_sha256':sha(cc),'plan_sha256':sha(a.plan),'destination_seal_sha256':dst['seal_sha256'],'new_writer_validated':False,'route_cutover_validated':False},'real native stdout does not match fixture')
eq((int(a.first_dev),int(a.first_ino)),(cc.stat().st_dev,cc.stat().st_ino),'native retry replaced first-run inode')
print(json.dumps({'status':'independent-positive-offline-fixture-audit-passed','actual_binary_sha256':sha(binary),'plan_sha256':sha(a.plan),'snapshot_content_sha256':a.snapshot_sha,'source_slot_files_checked':5,'original_closed_slot_and_control_and_lock_match_two_export_copies':True,'source_original_unchanged':True,'clone_pid_lock_not_part_of_content_identity':True,'unmodified_snapshot_reports_after_projection_removal':2,'marker_is_not_writable_route':True,'native_outcomes':['activated','already_activated'],'same_marker_bytes_and_inode':True,'control_sha256':sha(cc),'stage_sqlite_sha256':sha(db),'stage_receipt_sha256':sha(a.receipt),'stage_seal_sha256':dst['seal_sha256'],'physical_stage_rows_match_export':len(rows),'canonical_history_messages':2,'new_writer_validated':False,'route_cutover_validated':False,'normal_resume_after_activation_validated':False},indent=2))

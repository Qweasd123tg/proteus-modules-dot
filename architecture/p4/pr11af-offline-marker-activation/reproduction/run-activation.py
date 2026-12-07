"""Run the pinned prospective activation helper twice, exclusively on fresh private copies.
The original stock JSONL donor, original stage and export, and all exact receipts are read-only here.
The only source of source_content_sha256 is the supplied, independently measured native snapshot.
"""
import os, sys, json, hashlib, stat, tempfile, re, subprocess, shutil
from pathlib import Path
from uuid import UUID

HERE = Path(__file__).resolve().parent
REC = HERE.parent
CAP = REC / 'pr11ae-capture'
DON = CAP / 'donor-1'
STAGE = REC / 'pr11ae-stageprep/stage-6osbcj3m'
EXPORT = REC / 'pr11ae-export/execution-5znfq4mh'
HELPER = REC / 'pr11ae-stageprep/target/debug/examples/pr11a-activate'
RECEIPT = STAGE / 'stage-receipt.json'
DB = STAGE / 'physical/staged.sqlite'
CLOSED = CAP / 'closed-receipt.json'
RESUME = DON / 'resume-receipt.json'

def require(ok, why):
    if not ok: raise RuntimeError(why)

def digest(x):
    return hashlib.sha256(x).hexdigest()

def regular(p):
    s = p.lstat()
    require(p.resolve(strict=True)==p and stat.S_ISREG(s.st_mode) and s.st_nlink==1, 'not a fresh regular-file input: '+str(p))
    return s

def blob(p):
    regular(p)
    return p.read_bytes()

def obj(p): return json.loads(blob(p))
def hashfile(p): return digest(blob(p))
def put(p, b):
    with p.open('xb') as f: f.write(b)
    p.chmod(0o600)

def inventory(root):
    index = {}
    for p in sorted(root.rglob('*')):
        require(p.resolve(strict=True)==p, 'linked path in input tree')
        if not p.is_dir(): index[str(p.relative_to(root))] = hashfile(p)
    return index

def jsonout(v): return (json.dumps(v,sort_keys=True,indent=2)+'\n').encode()

def copyfile(src,dst):
    original = regular(src)
    put(dst,blob(src))
    new = regular(dst)
    require((original.st_dev,original.st_ino)!=(new.st_dev,new.st_ino) and hashfile(src)==hashfile(dst),'copy not independent')

def snapshot_marker(path):
    s = regular(path)
    return {'dev':s.st_dev,'ino':s.st_ino,'mode':oct(stat.S_IMODE(s.st_mode)),'bytes':s.st_size,'sha256':hashfile(path)}

def run():
    require(len(sys.argv)==4,'usage: run.py NATIVE_EVIDENCE_PATH NATIVE_EVIDENCE_SHA256 NATIVE_SNAPSHOT_CONTENT_SHA256')
    os.umask(0o077)
    native,raw_evidence_sha,content=Path(sys.argv[1]),sys.argv[2],sys.argv[3]
    require(native.is_absolute() and native.resolve(strict=True)==native and native.is_relative_to(REC/'pr11af-snapshot'),'expected measured local PR11af receipt')
    require(re.fullmatch(r'[a-f0-9]{64}',content) and hashfile(native)==raw_evidence_sha,'measurement SHA mismatch')
    measurement=obj(native)
    require(measurement['witness']=='stock-opensnapshot-fingerprint/v1' and measurement['source_content_sha256']==content and measurement['passes']==2 and measurement['export_byte_identical'] is True and measurement['original_and_copies_unchanged'] is True,'stock measurement not bound')
    pins={
        HELPER:'62901185f0f4262c988251cf340ce504cb0ae72211e9fdc0347655eedc502b90',
        DB:'feda3a36172e94234ddba3d9fec0a92d1d4498ba8c3e01d631fb92fdd41cf1d8',
        RECEIPT:'e0a5b0307fa62ea6e35f4e835983b9253a4291349ddd1f77430b73cd2b3bda1f',
        CLOSED:'80c3c5a2659598dd3dd70f5f9d8253e1a631af0b6b9b5c0cb5718bb0adbcb820',
        RESUME:'fff0cf51666a03839d9bfde2dd5d0e3f6b497110adfffb2229918779d9496824',
        native:raw_evidence_sha,
    }
    for p in ['pass-1','pass-2']:
        pins[native.parent/p/'preflight.json']=measurement['collector_report_sha256']
        report=obj(native.parent/p/'preflight.json'); require(report.pop('source_content_sha256')==content and report==obj(EXPORT/p/'preflight.json'),'native reports differ by more than projected content digest')
        pins[EXPORT/p/'export.json']='9054eddf47b0046d22ac8859dbb5d0046a17e46989ff3b26dd9e1c5baa6a66ec'
        pins[EXPORT/p/'preflight.json']='74f02de5a5e7625cee5081ba06b68b1e7f78c1f54c1cc35818a4c4701fbea2a0'
    def check_pins():
        for p,x in pins.items():
            if p==HELPER:
                # Cargo links target/debug/examples/<name> to its hashed name.
                require(p.resolve(strict=True)==p and p.is_file() and digest(p.read_bytes())==x,'wrong helper')
            else: require(hashfile(p)==x,'wrong input hash: '+str(p))
        require({p.name for p in DB.parent.iterdir()}=={DB.name}, 'donor stage not standalone')
    check_pins()
    donor_index=inventory(DON)
    resume,closed,receipt,pref=obj(RESUME),obj(CLOSED),obj(RECEIPT),obj(EXPORT/'pass-1/preflight.json')
    sid=resume['session']['session_id']
    slot0=DON/resume['slot']
    require(slot0.is_relative_to(DON/'sessions') and slot0.resolve(strict=True)==slot0 and slot0.name==f'{UUID(sid).int%10**10:010d}','slot not bound to donor identity')
    control_name='.'+slot0.name+'.storage-control.json'; lock_name='.'+slot0.name+'.write.lock'
    control0=slot0.parent/control_name
    require({e.name for e in slot0.parent.iterdir()}=={slot0.name,control_name,lock_name},'unexpected donor neighbor')
    expected={'metadata':slot0/'session.json','journal':slot0/'journal.jsonl','control':control0}
    for entry in closed['files']: require(hashfile(expected[entry['role']])==entry['sha256'],'closed source changed')
    rev=resume['revision']; record_sha=pref['typed_records_sha256']
    require(measurement['source_revision']==rev and measurement['source_typed_records_sha256']==record_sha and measurement['export_sha256']==receipt['export_file_sha256'] and measurement['staged_receipt_sha256']==pins[RECEIPT] and measurement['independent_ordinary_resume_receipt_sha256']==pins[RESUME],'native receipt belongs to another case')
    require(sid==pref['session_id']==receipt['source_manifest']['session_id'] and rev==closed['revision']==pref['revision']=={'session_seq':4,'history_revision':2} and record_sha==receipt['source_manifest']['typed_records_sha256'],'source identity mismatch')
    root=Path(tempfile.mkdtemp(prefix='positive-',dir=HERE))
    source=root/'source'; source.mkdir(mode=0o700)
    slot=source/slot0.name; slot.mkdir(mode=0o700)
    for p in sorted(slot0.rglob('*')):
        d=slot/p.relative_to(slot0)
        if p.is_dir(): d.mkdir(mode=0o700)
        else: copyfile(p,d)
    ctrl=source/control_name; lock=source/lock_name
    copyfile(control0,ctrl); copyfile(slot0.parent/lock_name,lock)
    dest=root/'destination'; dest.mkdir(mode=0o700)
    db=dest/DB.name; receipt_path=root/'receipt.json'; plan_path=root/'plan.json'
    copyfile(DB,db); copyfile(RECEIPT,receipt_path)
    db.chmod(0o400); receipt_path.chmod(0o400)
    plan={'source_backend':'jsonl','source_session_id':sid,'source_control':obj(control0),
          'source_control_sha256':hashfile(control0),'source_revision':rev,
          'source_content_sha256':content,'source_typed_records_sha256':record_sha,
          'source_files':inventory(slot0),'destination_receipt_sha256':pins[RECEIPT]}
    require(plan['source_files']==inventory(slot),'source copy incomplete')
    put(plan_path,jsonout(plan)); plan_path.chmod(0o400)
    plan_sha=hashfile(plan_path)
    args=list(map(str,[HELPER,'--offline-fixture',root,slot,plan_path,plan_sha,db,receipt_path]))
    results=[]
    for no,outcome in enumerate(['activated','already_activated'],1):
        child=subprocess.run(args,capture_output=True,timeout=30,cwd=root,env={'PATH':'/usr/bin:/bin','LANG':'C'})
        # Capture the marker stat immediately after the process exit, before other actions.
        marker=snapshot_marker(ctrl)
        put(root/f'call-{no}.stdout',child.stdout); put(root/f'call-{no}.stderr',child.stderr)
        put(root/f'call-{no}.stat.json',jsonout(marker))
        require(child.returncode==0,'activation helper failed; logs in '+str(root))
        result=json.loads(child.stdout)
        require(result=={'outcome':outcome,'control_sha256':marker['sha256'],'plan_sha256':plan_sha,
                         'destination_seal_sha256':receipt['seal_sha256'],'new_writer_validated':False,
                         'route_cutover_validated':False},'unexpected native result')
        active=obj(ctrl)['migration_activation']
        require(active['state']=='activated_fixture' and active['source_content_sha256']==content and active['source_revision']==rev and active['source_typed_records_sha256']==record_sha and active['destination_receipt_sha256']==hashfile(receipt_path),'unexpected activation content')
        require(inventory(slot)==plan['source_files'] and hashfile(db)==pins[DB] and hashfile(receipt_path)==pins[RECEIPT] and hashfile(plan_path)==plan_sha,'copied inputs changed')
        require({p.name for p in dest.iterdir()}=={db.name} and {p.name for p in source.iterdir()}=={slot.name,control_name,lock_name},'unexpected additional data')
        require(re.fullmatch(rb'pid=[1-9][0-9]*\n',blob(lock)),'unexpected diagnostic lock content')
        check_pins(); require(inventory(DON)==donor_index,'original donor changed')
        results.append({'native':result,'control_stat':marker,'exit':child.returncode})
    require(results[0]['control_stat']==results[1]['control_stat'],'retry replaced control')
    out={'kind':'offline-positive-activation-only','fixture_root':str(root),'slot':str(slot),'control':str(ctrl),
         'plan_path':str(plan_path),'stage':str(db),'receipt':str(receipt_path),'source_donor':str(DON),
         'snapshot_evidence':str(native),'snapshot_evidence_sha256':raw_evidence_sha,'source_content_sha256':content,
         'helper_sha256':pins[HELPER],'originals_and_copied_data_unchanged':True,'idempotent_marker_same_inode':True,
         'diagnostic_lock_bytes_expected_to_change_on_copy':True,'source_files_checked':len(plan['source_files']),
         'destination_sidecars':False,'new_writer_validated':False,'route_cutover_validated':False,'calls':results}
    put(root/'run.json',jsonout(out))
    print(root/'run.json')

if __name__=='__main__':
    run()

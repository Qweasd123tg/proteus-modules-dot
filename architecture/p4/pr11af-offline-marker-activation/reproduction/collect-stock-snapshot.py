#!/usr/bin/env python3
"""Offline OpenSnapshot fingerprint witness; args refer only to synthetic fixtures."""
import hashlib as H,json,os,re,shutil,stat,subprocess as sp,sys,tempfile
from pathlib import Path
if not __debug__: raise SystemExit("Do not disable assertions")
os.umask(0o077)
root=Path(__file__).resolve().parent
donor,prior,stage,worker=(Path(arg).resolve(strict=True) for arg in sys.argv[1:])
def hash_(b):return H.sha256(b).hexdigest()
def filehash(p):return hash_(p.read_bytes())
def read(p):return json.loads(p.read_bytes())
def canonical(v):return hash_(json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode())
def invent(d,check_mode=False):
    result={}
    for p in [d,*sorted(d.rglob('*'))]:
        st=p.lstat(); k=p.relative_to(d).as_posix()
        if stat.S_ISDIR(st.st_mode):mode=0o500;value=None
        else:
            assert stat.S_ISREG(st.st_mode) and st.st_nlink==1
            mode=0o400;value=filehash(p)
        if check_mode: assert stat.S_IMODE(st.st_mode)==mode
        result[k]=value
    return result
binary=root/'legacy_session_preflight'; digest=filehash(binary)
assert digest==(root/'native.sha256').read_text().split()[0]
assert filehash(worker)=='9009daf701a26b1268f14de3fafc283725f29fb02129bb9e2aefce78a97b6199'
assert filehash(prior/'export.json')=='9054eddf47b0046d22ac8859dbb5d0046a17e46989ff3b26dd9e1c5baa6a66ec'
assert filehash(prior/'preflight.json')=='74f02de5a5e7625cee5081ba06b68b1e7f78c1f54c1cc35818a4c4701fbea2a0'
assert filehash(stage)=='e0a5b0307fa62ea6e35f4e835983b9253a4291349ddd1f77430b73cd2b3bda1f'
before=invent(donor); seed=read(donor/'resume-receipt.json'); rev=seed['revision']; original=read(prior/'preflight.json'); archive=read(prior/'export.json')
manifest=archive['manifest']; prepared=read(stage)
assert prepared['source_manifest']==dict(manifest,pinned_export_file_sha256=filehash(prior/'export.json'))
assert seed['type']=='ordinary-synthetic-resume-v1' and seed['format']=='jsonl' and seed['model_requests']==0 and seed['interrupted_turns']==0
assert rev==dict(session_seq=4,history_revision=2)
assert seed['storage_value_etag']=='db19236225c01618d552a8d3f4b69924917462a14555785cf75272bff81999b8'
slot=Path(seed['slot']);assert not slot.is_absolute() and '..' not in slot.parts and re.fullmatch(r'\d{10}',slot.name)
run=Path(tempfile.mkdtemp(prefix='execution-',dir=root)); results=[]
for i in (1,2):
    d=run/f'pass-{i}'; d.mkdir(); cp=d/'copy'
    shutil.copytree(donor,cp)
    for p in cp.rglob('*'): p.chmod(0o500 if p.is_dir() else 0o400)
    cp.chmod(0o500)
    assert invent(cp,True)==before
    for r,v in before.items():
        if v is not None: assert not (cp/r).samefile(donor/r)
    env={'PATH':os.environ['PATH'],'LANG':'C.UTF-8'}
    for v in ('HOME','XDG_DATA_HOME','XDG_CACHE_HOME','XDG_CONFIG_HOME','XDG_STATE_HOME','TMPDIR'):
        e=d/v;e.mkdir();env[v]=str(e)
    export=d/'export.json'; report=d/'preflight.json'
    try:
        with report.open('xb') as out, (d/'err.log').open('xb') as err:
            sp.run([binary,'jsonl',worker,cp/slot,'--stage-compatibility-archive',export],cwd=d,env=env,stdout=out,stderr=err,timeout=60,check=True)
    finally:
        assert invent(cp,True)==before and invent(donor)==before
    v=read(report);assert v['revision']==rev and v['session_id']==seed['session']['session_id']==manifest['session_id']
    h=v.pop('source_content_sha256'); assert re.fullmatch('[0-9a-f]{64}',h) and v==original
    assert export.read_bytes()==(prior/'export.json').read_bytes()
    assert rev=={'session_seq':manifest['source_last_seq'],'history_revision':manifest['source_history_revision']}
    assert v['typed_records_sha256']==prepared['source_manifest']['typed_records_sha256'] and v['ordered_export_manifest_sha256']==canonical(manifest)
    results.append((h,filehash(report),filehash(export)))
assert results[0]==results[1] and invent(donor)==before
h,rh,eh=results[0]
receipt=dict(witness='stock-opensnapshot-fingerprint/v1',base_tree='31b67669d9fa368f549a5fd99411ca81990bf257',collector_tree='d15f3feba19b423b6aa6321e44a71351fb099573',projection='scan(pin: &StorageSnapshot) after stock OpenSnapshot; source_content_sha256 := pin.content_sha256',production_sources_changed=0,patch_sha256=filehash(root/'stock-opensnapshot-content.patch'),ordinary_worker_sha256=filehash(worker),native_collector_sha256=digest,collector_report_sha256=rh,unmodified_preflight_sha256=filehash(prior/'preflight.json'),source_content_sha256=h,source_revision=rev,source_typed_records_sha256=manifest['typed_records_sha256'],export_sha256=eh,export_manifest_sha256=original['ordered_export_manifest_sha256'],staged_receipt_sha256=filehash(stage),independent_ordinary_resume_receipt_sha256=filehash(donor/'resume-receipt.json'),independent_ordinary_resume_etag=seed['storage_value_etag'],original_and_copies_unchanged=True,all_copies_new_inodes=True,copy_directories='0500',copy_files='0400',passes=2,report_equal_except_new_field=True,export_byte_identical=True,staged_manifest_matches=True,activation_performed=False)
o=run/'receipt.json';o.write_text(json.dumps(receipt,indent=2)+'\n');print('receipt_file',o,'receipt_sha256',filehash(o),'stock_snapshot_content_sha256',h,'report_sha256',rh,sep='\n')

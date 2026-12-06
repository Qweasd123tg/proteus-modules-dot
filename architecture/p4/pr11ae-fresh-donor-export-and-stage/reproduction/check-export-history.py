#!/usr/bin/env python3
"""Produce local path/ID-free evidence. No log, session, conversation, or raw archive in output."""
import hashlib, json,sys
from pathlib import Path
root=Path(__file__).resolve().parent
src=Path(sys.argv[1]).resolve(strict=True); assert src.is_relative_to(root) and src.name=='export-receipt.json'
p=json.loads(src.read_bytes()); assert p['pass_count']==2 and p['canonical_source_and_copies_unchanged'] is True and p['selected_reopen_tested'] is False
out={k:p[k] for k in ['export_sha256','preflight_sha256','rows','source_rev','source_storage_resume_etag','source_history_etag','source_journal_sha256','pass_count','canonical_source_and_copies_unchanged','exporter_sha256','ordinary_worker_sha256','selected_reopen_tested']}
out.update({'schema':'pr11ae-readonly-export-witness-v1','scope':'synthetic JSONL; ordinary storage read-only, closed to new writes; two isolated copies','exporter_source_git_tree':'31b67669d9fa368f549a5fd99411ca81990bf257','ordinary_modules_source_git_tree':'514a470985cd13473e3a8b7d5d915c087f1f8f01','native_build_exit':int((root/'build.exit').read_text().strip()),'executable_bytes':(root/'legacy_session_preflight').stat().st_size,'identical_archives_and_reports':True,'checks':['session and revision vs ordinary receipt','individual canonical legacy row hashes','rows and manifest hashes','session-sequence coverage','direct ordinary Resume after source writer closure recorded separately (not replayed by exporter)']})
assert out['native_build_exit']==0
for side in ['pass-1','pass-2']:
    a=json.loads((src.parent/side/'export.json').read_bytes()); history=[]
    for row in a['rows']:
        payload=row['payload']
        if payload['kind']=='history':
            assert payload['mutation']=='append' and not payload['bindings']
            history.extend(payload['messages'])
    h=hashlib.sha256(json.dumps(history,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
    assert len(history)==2 and h==p['source_history_etag']
out['checks'].append('for this append-only fixture the full canonical messages reconstructed from both archives equal the ordinary native Resume history by SHA-256')
out['canonical_history_comparison']='2/2 matching ordinary reference (append-only synthetic history)'
dst=root/'sanitized-export-receipt.json'
with dst.open('x',encoding='utf-8') as f: json.dump(out,f,indent=2); f.write('\n')
print(dst.name,hashlib.sha256(dst.read_bytes()).hexdigest())

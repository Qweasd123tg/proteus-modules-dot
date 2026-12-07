"""Run paired verifier control on prepared disposable cases. Donor PNG is masked."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
def digest(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def main():
    parser=argparse.ArgumentParser()
    for x in ('archive','worker','old','new','suite'):
        parser.add_argument('--'+x,type=Path,required=True)
    a=parser.parse_args()
    a.suite=a.suite.resolve()
    profiles={k:a.suite/k for k in ('home','tmp','data','config','state','cache')}
    for p in profiles.values(): p.mkdir(exist_ok=True,mode=0o700)
    env={'PATH':'/usr/bin','HOME':str(profiles['home']),'TMPDIR':str(profiles['tmp'])}
    env.update((f'XDG_{k.upper()}_HOME',str(p)) for k,p in profiles.items() if k not in ('home','tmp'))
    assert a.archive.resolve().is_dir() and not a.archive.resolve().is_relative_to(a.suite)
    for f in (a.worker,a.old,a.new): assert f.resolve().is_file() and os.access(f,os.X_OK)
    output=[]
    for variant in ('intact','missing','corrupt'):
        for b in ('jsonl','sqlite'):
            case=a.suite/variant/f'http-{b}'
            session=next((case/'sessions').rglob('session.json')).parent
            donor=next((a.archive/f'http-{b}'/'sessions').rglob('session.json')).parent
            def fingerprints(s):
                files=[s/f'journal.{b}',s/'session.json',s.parent/f'.{s.name}.storage-control.json',
                       *((s/'images').iterdir())]
                return {str(f.relative_to(s.parent)):digest(f) for f in files}
            donor_before=fingerprints(donor)
            copy_before=fingerprints(session)
            original=next((donor/'images').iterdir())
            def run(binary,kind):
                p=subprocess.run(['bwrap','--die-with-parent','--ro-bind','/','/','--dev','/dev','--proc','/proc',
                    '--bind',str(a.suite),str(a.suite),'--tmpfs',str(donor/'images'),'--chdir',str(a.suite),'--clearenv',
                    '--','/usr/bin/env',*[f'{k}={v}' for k,v in env.items()],'/bin/sh','-ec',
                    'test ! -e "$1"; shift; exec "$@"','verify',str(original),
                    str(binary),b,str(a.worker),str(session)],capture_output=True,text=True,timeout=20)
                (a.suite/f'{variant}-{b}-{kind}.stderr').write_text(p.stderr)
                if p.stdout: (a.suite/f'{variant}-{b}-{kind}.json').write_text(p.stdout)
                assert fingerprints(donor)==donor_before and fingerprints(session)==copy_before
                return p
            old=run(a.old,'old')
            assert old.returncode==0,old.stderr
            old_j=json.loads(old.stdout)
            assert len(old_j['blob_bytes']['verified'])==1 and old_j['history_messages']==4
            new=run(a.new,'new')
            fact={'mode':variant,'backend':b,'previous_scanner_exit':old.returncode,
                  'historical_scanner_exit':new.returncode,'original_png_hidden':True,'sources_unchanged':True}
            if variant=='intact':
                assert new.returncode==0,new.stderr
                new_j=json.loads(new.stdout)
                prev=new_j.pop('blob_bytes'); before=old_j.pop('blob_bytes')
                assert new_j==old_j and prev['scope']=='typed_journal_records' and len(prev['verified'])==2
                assert all(p['mime_type']=='image/png' for p in prev['verified'])
                assert {x['sha256'] for x in before['verified']} < {x['sha256'] for x in prev['verified']}
                fact['checked_blobs']=len(prev['verified'])
                fact['same_history_and_records']=True
            else:
                assert new.returncode!=0 and not new.stdout.strip(),(new.stdout,new.stderr)
                assert 'No such file or directory' in new.stderr if variant=='missing' else 'blob hash mismatch' in new.stderr
                fact['manifest_issued']=False
            output.append(fact)
            print(json.dumps(fact),flush=True)
    (a.suite/'results.json').write_text(json.dumps(output,indent=2)+'\n')
if __name__=='__main__': main()

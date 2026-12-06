from pathlib import Path
import hashlib,json,os,sqlite3,subprocess,sys
from contextlib import closing
D=Path(__file__).resolve().parent
A,V,S=map(Path,sys.argv[1:])
def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def fingerprint(root):
    return {str(p.relative_to(root)):sha(p) for p in sorted(root.rglob('*')) if p.is_file()}
def canon(root,j):
    return {str(p.relative_to(root)):sha(p) for p in sorted(root.rglob('*')) if p.is_file() and (p.name.startswith(j) and p.name==j or p.name=='session.json' or p.parent.name=='images' or p.name.endswith('storage-control.json'))}
def launch(args,**kw):
    return subprocess.run(args, check=False, capture_output=True, text=True, timeout=15, **kw)
assert sha(S)=='0e7f508f3695a9c76d10da707ffa7d3520aa563910214ec09d8fbe4fae029686'
assert sha(V)=='04ddd68dbf9f8c43649749bc32526339e92dd9ba553418979e6e7c9fc97f198f'
D0={b:fingerprint(A/f'http-{b}'/'sessions') for b in ('jsonl','sqlite')}
mount=['bwrap','--die-with-parent','--ro-bind','/','/','--dev','/dev','--proc','/proc','--bind',str(D),str(D),'--chdir',str(D),'--clearenv']
out=[]
for label in ('present','missing','changed_bytes','bad_revision'):
    case=D/label
    p=launch(mount+['--','/usr/bin/python3','-B',str(V),'prepare','--source',str(A),'--case',str(case)])
    assert p.returncode==0,p.stderr
    for b in ('jsonl','sqlite'):
        root=case/f'http-{b}'
        s=next(root.rglob('session.json')).parent
        image=next((s/'images').iterdir())
        donor_images=next((A/f'http-{b}'/'sessions').rglob('session.json')).parent/'images'
        assert sha(image)==sha(donor_images/image.name)
        assert image.stat().st_ino!=(donor_images/image.name).stat().st_ino
        if label=='missing':
            image.rename(D/f'{b}-intentionally-unavailable')
        if label=='changed_bytes':
            p=image.read_bytes(); image.write_bytes(p[:-1]+bytes([p[-1]^1]))
        if label=='bad_revision':
            journal=s/f'journal.{b}'
            if b=='jsonl':
                rows=journal.read_bytes().splitlines(keepends=True)
                record=json.loads(rows[14]); p=record['payload']['value']
                assert record['kind']=='history_mutated' and p['new_revision']==4
                p['new_revision']=9
                rows[14]=json.dumps(record,separators=(',',':')).encode()+b"\n"
                journal.write_bytes(b"".join(rows))
            else:
                with closing(sqlite3.connect(journal)) as connection:
                    with connection:
                        raw,=connection.execute('SELECT payload FROM journal WHERE sequence=15').fetchone()
                        record=json.loads(raw); p=record['entry']['payload']
                        assert record['entry']['kind']=='history_mutated' and p['new_revision']==4
                        p['new_revision']=9
                        connection.execute('UPDATE journal SET payload=? WHERE sequence=15',
                                           (json.dumps(record,separators=(',',':')).encode(),))
        before=canon(root,f'journal.{b}')
        env={'PATH':'/usr/bin','HOME':str(D/'home'),'TMPDIR':str(D/'tmp')}
        env.update((f'XDG_{n.upper()}_HOME',str(D/n)) for n in ('config','data','cache','state'))
        guard=['--tmpfs',str(donor_images),'--','/usr/bin/env',*[f'{k}={v}' for k,v in env.items()],
            '/bin/sh','-ec','test ! -e "$1"; shift; exec "$@"','probe',
            str(donor_images/image.name),str(D/'manifest'),b,str(S),str(s)]
        r=launch(mount+guard)
        assert before==canon(root,f'journal.{b}'),(label,b,'canonical mutation')
        (D/f'{b}-{label}.stderr').write_text(r.stderr)
        if label=='present':
            assert r.returncode==0,r.stderr
            report=json.loads(r.stdout)
            assert report['blob_bytes']=={'scope':'folded_current_history','historic_payloads':'not_checked',
                'verified':[{'sha256':image.name,'bytes':40513,'mime_type':'image/png'}]}
            assert report['history_messages']==4 and report['revision']=={'history_revision':4,'session_seq':16}
            repeat=launch(mount+guard)
            assert repeat.returncode==0 and r.stdout==repeat.stdout
            (D/f'{b}-report.json').write_text(r.stdout)
        else:
            assert r.returncode!=0 and not r.stdout.strip(),(label,b,r.stdout,r.stderr)
            assert ('image' in r.stderr.lower() or 'blob' in r.stderr.lower() or (label=='missing' and 'No such file or directory' in r.stderr) or (label=='bad_revision' and 'revision' in r.stderr.lower())),r.stderr
        out.append({'backend':b,'control':label,'exit':r.returncode,'manifest_written':bool(r.stdout.strip()),
                    'source_png_hidden':True,'canonical_files_unchanged':True,
                    'repeat_byte_identical':label=='present','stdout_sha256':hashlib.sha256(r.stdout.encode()).hexdigest()})
        print(b,label,r.returncode,r.stderr.splitlines()[:1],flush=True)
assert D0=={b:fingerprint(A/f'http-{b}'/'sessions') for b in ('jsonl','sqlite')}
(D/'runs.json').write_text(json.dumps(out,indent=2)+'\n')

#!/usr/bin/env python3
"""2x2 source/destination layout control for pinned, benign PR05e fixtures only."""
import argparse
import hashlib
import json
import pathlib
import subprocess

SHA = {
    "preflight": "807de120574f245403b49ee9af20822c3b15b357bd34fd688a76bf65e082406a",
    "worker": "0e7f508f3695a9c76d10da707ffa7d3520aa563910214ec09d8fbe4fae029686",
}
CASES = {
    "jsonl": ("d45c2049-7959-43c9-9b43-35c27312eb82", "5156367234",
              "2a8998f74e92ae0904ffa1be48b0cb94531a23cefe894e42702c96fc95fa5ac4",
              "45119317b63050397b5ecc5b43a7cdce7c940fdcd147c453153243d10b8039bd"),
    "sqlite": ("fe70bb6c-1386-4407-be22-2b869edeb4ee", "9445632238",
               "0fbd767201516ed0d8d10062f0a6196d034ea345ebb47ca8049ba07d7277ea94",
               "e9e8aa1d2e888f35b76511fc58afab7f8f8533d6f0701e1fc937085ed908392c"),
}
IMAGE = "65e026af82b2281370223745ad5c8f35f71344c0bc35d2d00b35809c81f45d8a"
P = pathlib.Path


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


# Only /tmp is writable, private, and is discarded by the kernel on exit.
# Donor is mounted read-only under /donor; its original workspace is absent.
INSIDE = """
import json, pathlib, shutil, subprocess, sys
b, mode, key, slot, digest, image = sys.argv[1:]
p = pathlib.Path
donor = p('/donor')
metadata = json.loads((donor/'session.json').read_bytes())
old = p(metadata['workspace_path'])
assert old.is_absolute() and not old.exists()
assert metadata['schema_version']==4 and metadata['journal_schema_version']==21
assert key == '|'.join(old.parts[1:])  # allowed only for this pinned ASCII PR05e donor
dest = p('/tmp/target')
dest.mkdir()
stage = p('/tmp/offline-stage/sessions') / ('tmp|target' if mode=='destination' else key) / slot
stage.mkdir(parents=True)
for name in ('session.json', 'journal.'+b):
    shutil.copyfile(donor/name, stage/name)
(stage/'images').mkdir()
shutil.copyfile(donor/'images'/image, stage/'images'/image)
# Deliberately do not rewrite session.json. This is a discriminator for which
# field stock Open uses, not a prescription to leave stale target metadata.
assert (stage/'session.json').read_bytes()==(donor/'session.json').read_bytes()
r=subprocess.run(['/native/preflight', b, '/native/worker', str(stage)],capture_output=True,timeout=12)
if mode=='source':
    assert r.returncode!=0 and not r.stdout and b'encoded workspace path does not exist' in r.stderr
    print(json.dumps({'layout': mode, 'stock_open': 'rejected_missing_old_workspace', 'exit_code': r.returncode}))
else:
    assert r.returncode==0, r.stderr.decode()
    report=json.loads(r.stdout)
    assert report['session_id']==metadata['session_id']
    assert report['revision']=={'session_seq':16, 'history_revision':4}
    assert report['history_messages']==4 and report['typed_records_sha256']==digest
    print(json.dumps({'layout': mode, 'stock_open':'strict_snapshot_read', 'exit_code':r.returncode,
        'session_seq':16,'history_revision':4,'messages':4,'typed_records_sha256':digest}))
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for flag in ('archive', 'preflight', 'worker'):
        ap.add_argument('--'+flag, required=True, type=P)
    a = ap.parse_args()
    for key in SHA:
        assert sha(getattr(a,key)) == SHA[key], key
    rows = []
    for backend, (uuid, slot, journal_sha, digest) in CASES.items():
        p = next((a.archive/('http-'+backend)/'sessions').glob('*/'+slot+'/session.json')).parent.resolve()
        assert not p.is_symlink()
        files = {'session_json': p/'session.json', 'journal':p/('journal.'+backend),
                 'fixture_png':p/'images'/IMAGE, 'source_control':p.parent/('.'+slot+'.storage-control.json')}
        assert not any(f.is_symlink() for f in files.values())
        # This seal is admissible only for the static PR05e donor with no SQLite WAL.
        assert not (p/'journal.sqlite-wal').exists() and not (p/'journal.sqlite-shm').exists()
        before = {k:sha(f) for k, f in files.items()}
        assert before['fixture_png']==IMAGE and before['journal']==journal_sha
        meta=json.loads(files['session_json'].read_bytes())
        ctrl=json.loads(files['source_control'].read_bytes())
        old=P(meta['workspace_path'])
        assert old.is_absolute() and meta['session_id']==uuid and not ctrl['deleted']
        assert p.parent.name=='|'.join(old.parts[1:]) and p.name==slot
        outcomes=[]
        for mode in ('source','destination'):
            cmd=['bwrap','--die-with-parent','--ro-bind','/usr','/usr',
                 '--symlink','usr/lib','/lib','--symlink','usr/lib64','/lib64','--symlink','usr/bin','/bin',
                 '--dev','/dev','--proc','/proc','--tmpfs','/tmp',
                 '--ro-bind',str(a.preflight.resolve()),'/native/preflight',
                 '--ro-bind',str(a.worker.resolve()),'/native/worker','--ro-bind',str(p),'/donor',
                 '--chdir','/tmp','--clearenv','--','/usr/bin/env','PATH=/usr/bin','HOME=/tmp',
                 '/usr/bin/python3','-B','-c',INSIDE,backend,mode,p.parent.name,slot,digest,IMAGE]
            r=subprocess.run(cmd,capture_output=True,text=True,timeout=20)
            assert r.returncode==0, r.stderr
            outcomes.append(json.loads(r.stdout))
        after={k:sha(f) for k,f in files.items()}
        assert after==before
        rows.append({'backend':backend,'session_id':uuid,'donor_seal_before':before,
                     'donor_seal_after':after,'outcomes':outcomes})
    print(json.dumps({'scope':'isolated stock Open and strict history read; synthetic fixtures, no chat or activation',
                      'format_version':1,'binary_sha256':SHA,'old_workspace_available':False,
                      'metadata_unchanged_in_staged_copy':True,'cases':rows},indent=2))


if __name__=='__main__':
    main()

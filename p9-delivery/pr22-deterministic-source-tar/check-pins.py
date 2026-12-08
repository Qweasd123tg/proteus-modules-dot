"""Verify deterministic public source export at the Desktop-pinned revisions."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
from unittest.mock import patch

p = argparse.ArgumentParser(description=__doc__)
for name in ('desktop', 'core', 'modules', 'extensions', 'output'):
    p.add_argument('--'+name,type=Path,required=True)
a=p.parse_args()
sys.path.insert(0, str(a.desktop.resolve() / 'scripts'))
import release
paths = {'harness': a.core.resolve(), 'modules': a.modules.resolve(),
         'extensions': a.extensions.resolve()}
canonical = {'desktop': a.desktop.resolve(), 'core': paths['harness'],
             'modules': paths['modules'], 'extensions': paths['extensions']}
roots = {release.SOURCE_NAMES[k]: v for k,v in canonical.items()}
def git(root,*args):
    return subprocess.check_output(['git','-C',str(root),*args],timeout=20)

desktop_commit = git(roots['Proteus-desktop'],'rev-parse','HEAD').decode().strip()
spec = json.loads(git(a.desktop,'show',f'{desktop_commit}:repositories.json'))
records = {name:{'commit': git(path,'rev-parse','HEAD').decode().strip()} for name,path in roots.items()}
for name in ('harness','modules','extensions'):
    assert git(paths[name],'rev-parse','HEAD').decode().strip() == spec[name]['rev']
assert desktop_commit == 'f6edc7231940092f83b4f99b05ed24acb20cf3d2'
def digest(path):
    with path.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
a.output.mkdir()
cases = []
for label, time, mask in [('a', 123456789, 0o022), ('b', 987654321, 0o077)]:
    dest = a.output / (label+'.tar.gz')
    saved = os.umask(mask)
    try:
        with patch('time.time', return_value=time):
            release.source_archive(paths, dest, records)
    finally:
        os.umask(saved)
    cases.append({'archive_sha256':digest(dest),'bytes':dest.stat().st_size,
                  'umask':oct(mask),'mocked_timestamp':time})
assert cases[0]['archive_sha256'] == cases[1]['archive_sha256']
expected = {}
for name, root in roots.items():
    for item in git(root,'ls-tree','-rz',records[name]['commit']).split(b'\0'):
        if not item: continue
        attrs, path = item.split(b'\t',1)
        mode, kind, oid = attrs.split()
        assert kind == b'blob'
        expected[f'sources/{name}/{os.fsdecode(path)}']=(mode,oid)
counts = {name:{'files':0,'symlinks':0,'executable':0} for name in roots}
with tarfile.open(a.output / 'a.tar.gz') as archive:
    for member in archive:
        assert (member.uid,member.gid,member.uname,member.gname,member.mtime)==(0,0,'','',0)
        if member.isdir():
            assert member.mode == 0o755
            continue
        mode,oid=expected.pop(member.name)
        bucket=counts[member.name.split('/')[1]]
        bucket['files']+=1
        if mode==b'120000':
            assert member.issym()
            payload=os.fsencode(member.linkname)
            bucket['symlinks']+=1
        else:
            assert mode in (b'100644',b'100755') and member.isfile()
            assert member.mode == (0o755 if mode==b'100755' else 0o644)
            with archive.extractfile(member) as source: payload=source.read()
            bucket['executable']+=int(mode==b'100755')
        assert hashlib.sha1(f'blob {len(payload)}\0'.encode()+payload).hexdigest().encode()==oid
assert not expected
(a.output/'result.json').write_text(json.dumps({'sources':records,'cases':cases,'counts':counts,
                                               'release_or_install':False}, indent=2,sort_keys=True)+'\n')

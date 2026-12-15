"""Reproduce the ordered patch and undo audit using only local Git objects."""
import argparse, collections, csv, hashlib, os
from pathlib import Path
import subprocess as sp
import tempfile

def invoke(args, *, env=None, data=None):
    return sp.run(args, env=env, input=data, stdout=sp.PIPE, stderr=sp.PIPE)

def check(args, **kw):
    c=invoke(args, **kw)
    if c.returncode:
        raise SystemExit(f"git failed {c.returncode}: {c.stderr.decode(errors='replace')}")
    return c.stdout

def dig(blob):
    return hashlib.sha256(blob).hexdigest()

ap=argparse.ArgumentParser(description=__doc__)
ap.add_argument('ledger', type=Path)
ap.add_argument('dot_checkout', type=Path)
ap.add_argument('dot_commit', help='Exact commit with all patch files')
ap.add_argument('source_directory', type=Path, help='Directory with core, desktop, modules, extensions repositories')
a=ap.parse_args()
with a.ledger.open(encoding='utf-8', newline='') as fin:
    rows=list(csv.DictReader(fin, delimiter='\t'))
assert len({row['archive_path'] for row in rows})==len(rows)
dot=['git','-C',str(a.dot_checkout.resolve())]
ref=check(dot+['rev-parse',a.dot_commit+'^{commit}']).decode().strip()
archived=check(dot+['ls-tree','-r','--name-only',ref,'--','slim/ready']).decode().splitlines()
rows_by_repo=collections.defaultdict(list)
for row in rows:
    rows_by_repo[row['repo']].append(row)
assert sorted(r['archive_path'] for r in rows)==sorted(archived)[401:], 'ledger does not cover the whole round'
for name, candidate_rows in sorted(rows_by_repo.items()):
    source=(a.source_directory/name).resolve()
    src=['git','-C',str(source)]
    bases={r['source_base_commit'] for r in candidate_rows}
    if len(bases)!=1: raise SystemExit("a lane uses multiple base commits")
    base=bases.pop()
    original=check(src+['rev-parse',base+'^{tree}']).decode().strip()
    alt=check(src+['rev-parse','--path-format=absolute','--git-path','objects']).decode().strip()
    with tempfile.TemporaryDirectory(prefix='proteus-ledger-') as work:
        t=Path(work); obj=t/'objects'; obj.mkdir()
        env=os.environ|{'GIT_INDEX_FILE':str(t/'index'),'GIT_OBJECT_DIRECTORY':str(obj),'GIT_ALTERNATE_OBJECT_DIRECTORIES':alt}
        def sc(*args, **kw):
            return check(src+list(args), env=env, **kw)
        def ti():
            return sc('write-tree').decode().strip()
        def patch(blob, *flags):
            return invoke(src+['apply','--cached','--whitespace=error-all',*flags,'-'], data=blob, env=env).returncode
        sc('read-tree',base)
        counts=collections.Counter(); accepted=[]
        for row in sorted(candidate_rows,key=lambda r:int(r['id'])):
            id, name0, name1=row['id'],row['archive_path'],row['tested_path']
            original_patch=check(dot+['show',f'{ref}:{name0}'])
            assert dig(original_patch)==row['archive_sha256'], id
            blob=original_patch if name1==name0 else check(dot+['show',f'{ref}:{name1}'])
            prior=ti()
            assert prior==row['prior_tree'], id
            status=row['result']
            if status=='applied':
                assert patch(blob)==0, id
                sc('diff','--cached','--check',prior)
                accepted.append(blob)
            elif status=='reverse_check_passed_at_this_step':
                # Just a check, not changing an already deployed source.
                assert patch(blob,'--check','-R')==0, id
            elif status=='blocked':
                assert patch(blob,'--check')!=0 and patch(blob,'--check','-R')!=0, id
            else: raise SystemExit(f'unknown result: {status}')
            assert ti()==row['result_tree'], id
            counts[status]+=1
        final=ti()
        paths=sc('diff','--no-renames','--numstat','-z',original,final).decode().strip('\0').split('\0')
        net=sum(int(a)-int(d) for a,d,_ in (item.split('\t',2) for item in paths if item) if a!='-' and d!='-')
        for blob in reversed(accepted):
            assert patch(blob,'-R')==0, name
        assert ti()==original, name
        print(f'{name}: {base} {original} -> {final}; {dict(counts)}; delta {net:+d}; restored {ti()}')

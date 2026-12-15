"""Emit per-repository verification ledgers from the exact round proof."""
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys

proof, repo, output = sys.argv[1:]
rows = [json.loads(line) for line in Path(proof).read_text().splitlines()]
assert len(rows) == 4
out = Path(output)
out.mkdir(exist_ok=True)
seen_sha, seen_id = set(), set()
count = 0

def cert(dot, path):
    b = subprocess.check_output(['git', '-C', repo, 'show', f'{dot}:{path}'])
    p = subprocess.check_output(['git', 'patch-id', '--stable'], input=b).split()
    assert len(p) == 2, path
    return hashlib.sha256(b).hexdigest(), p[0].decode()

for project in rows:
    base, dot, domain = (project[k] for k in ('base','dot','repo'))
    entries = []
    for p in project['proof']:
        assert p['state'] == 'applied'
        sha, pid = cert(dot, p['path'])
        assert sha not in seen_sha and pid not in seen_id, p['path']
        seen_sha.add(sha)
        seen_id.add(pid)
        actual_sha = sha if p['test'] == p['path'] else cert(dot, p['test'])[0]
        entries.append([p['path'], sha, pid, p['test'], actual_sha, base, p['prior'], p['result']])
        count += 1
    for i in range(0, len(entries), 36):
        name = f'ledger-{domain}' + (f'-{i//36+1}' if len(entries)>36 else '')
        with open(out/(name+'.tsv'),'w',newline='') as f:
            w = csv.writer(f, delimiter='\t', lineterminator='\n')
            w.writerow(['path','sha256','git_patch_id_stable','tested_path','tested_sha256','source_base_commit','prior_tree','result_tree'])
            w.writerows(entries[i:i+36])
print(f'{count} distinct SHA-256 and stable patch IDs')

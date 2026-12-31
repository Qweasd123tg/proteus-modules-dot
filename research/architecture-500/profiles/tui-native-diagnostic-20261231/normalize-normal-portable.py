from pathlib import Path
import json,re,hashlib,os
d=Path(os.environ['PROTEUS_PROFILE_OUT']).resolve()
raw=json.loads((d/'normal-results.json').read_text())
assert len(raw)==9
verified=[]
for r in raw:
    log=d/f"normal-{r['scenario']}"/'run.log'
    b=log.read_bytes();assert hashlib.sha256(b).hexdigest()==r['proof_log_sha256']
    t=b.decode(errors='replace')
    vals=[json.loads(m.group(1)) for line in t.splitlines() if (m:=re.fullmatch(r'(?:test perf::[a-z_]+ \.\.\. )?PERF (\{.*\})',line.strip()))]
    assert len(vals)==1 and vals[0]['scenario']==r['scenario']
    assert r['exit']==0 and not r['timeout_or_low_tmp'] and re.search(r'^test result: ok\. 1 passed; 0 failed;',t,re.M)
    result=dict(r,passed=True,perf=vals[0],normalization='raw log anchored PERF token; libtest prefix allowed')
    verified.append(result)
(d/'normal-verified-results.json').write_text(json.dumps(verified,indent=2)+'\n')
print('VERIFIED',len(verified))
for r in verified:
    p=r['perf'];print(r['scenario'],p['units'],p['wall_ms'],p['cpu_ms'],p['allocations'],p['bytes'],p['peak'],p['kept'],p.get('malloc_peak'),p.get('malloc_kept'),p.get('max_loaded'))

"""Run a synthetic same-provider stdio regression on an already linked Core, not user data."""
import argparse, hashlib, json, os, runpy, shutil, subprocess
from pathlib import Path
A=argparse.ArgumentParser()
for arg in ('harness','config','old','new','work'):
    A.add_argument('--'+arg, required=True,type=Path)
args=A.parse_args()
def sha(b): return hashlib.sha256(b).hexdigest()
def filehash(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def dump(x): return json.dumps(x,indent=2,ensure_ascii=False)+'\n'
def checkspace(root):
    assert min(shutil.disk_usage(root).free,shutil.disk_usage('/tmp').free) >= 2**31
root=args.work.resolve(); root.mkdir(exist_ok=False)
checkspace(root)
hpin='1ba4b4372b2585099b92d8140ce2639b2d330bf411be1d538ee3261edf9ac3c6'
assert filehash(args.harness)==hpin
H=runpy.run_path(str(args.harness.resolve()),run_name='harness')
source=args.config.read_bytes()
assert sha(source)=='eaa8be3eecc97ee45c65b163a2332f173edd076b0f3555e8035049368762ac0a'
cfg=json.loads(source)
pins={'reference-agent':'2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c','session-storage':'9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06'}
for k,v in pins.items(): assert filehash(Path(cfg['components'][k]['command']))==v
pins['old']='cda08bff47c3395d558a66d4cef926a2c06d49052117ab0b4dd219ff5f730190'
pins['new']='341f261e522f307781631a4226e1c9896154c01a6f7a071b0382af1fabcf889b'
assert all(filehash(getattr(args,k))==pins[k] for k in ('old','new'))
def extract(a):
    m=a['model']; lines=[line for line in a['display_text'].splitlines() if line.startswith('model: ')]
    assert len(lines)==1 and m['label']==m['provider']+'/'+m['name']
    return dict(model=m,line=lines[0])
runs=[]
for label,cli,correct in [('red',args.old,False),('green-1',args.new,True),('green-2',args.new,True)]:
    d=root/label; d.mkdir(); checkspace(d)
    profile=d/'profile.json'; profile.write_bytes(source)
    assert not (d/'model-selections').exists()
    with H['start'](cli.resolve(),d,profile,'core',['--new-session']) as p:
        def req(t,r,**data): p.send(t,r,**data); return p.need(r)
        def command(r,text):
            out=req('execute_command',r,text=text); assert out['kind']=='display'
            return json.loads(out['text'])
        pre=extract(req('config_summary','before'))
        assert pre['line']=='model: fake/fake-tool-model' and pre['model']['name']=='fake-tool-model'
        change=extract(command('choose','/model fake-session-choice'))
        status=extract(command('inspect','/status'))
        post=extract(req('config_summary','after'))
        assert change==status==post
        assert post['model']=={'provider':'fake','name':'fake-session-choice','label':'fake/fake-session-choice'}
        assert post['line']==('model: fake/fake-session-choice' if correct else pre['line'])
        p.stop()
    assert profile.read_bytes()==source
    f,=list((d/'model-selections').glob('*.json'))
    persisted=json.loads(f.read_bytes())['model']
    assert persisted=={'provider':'fake','model':'fake-session-choice'}
    runs.append(dict(case=label,before=pre,model_command=change,status_command=status,config_summary=post,
                     unchanged_profile_sha256=sha(source),persisted_selection=persisted,exit_code=0))
    checkspace(d)
result={'tree':'df224f14a01ac24aaa480e3d6ebd897963753366','transport':'native CLI server stdio',
        'requests':['config_summary','execute_command /model fake-session-choice','execute_command /status','config_summary','shutdown'],
        'sha256':pins,'runs':runs}
(root/'result.json').write_text(dump(result)); print('one red, two green; unchanged original profile on all three')

from pathlib import Path
import sys,json,subprocess,shutil
exe=Path(sys.argv[1]); parent=Path(sys.argv[2])
assert parent.is_dir() and not any(parent.iterdir())
n=0
def run(ok,*args):
 global n
 n+=1
 p=subprocess.run([exe,*args],capture_output=True,text=True)
 assert (p.returncode==0)==ok,(args,p.stdout,p.stderr)
 return p.stdout.strip()
def fixture(dir,title,id):
 dir.mkdir(parents=True,exist_ok=True)
 (dir/'extension.json').write_text(json.dumps(dict(id=id,title=title,protocol=4,command=['./run'],dependencies={'core':False},required_features=['manifest.dependencies.core.v1'],surfaces={'page':{}})))
 (dir/'run').write_text('not executed');(dir/'run').chmod(0o700)
def catalog(dir,version):
 fixture(dir/'sample',version,'sample')
 (dir/'proteus-catalog.json').write_text(json.dumps(dict(format=1,title='Demo',categories=[dict(id='ui',title='UI')],entries=[dict(id='sample',kind='client_extension',category='ui',title='Cat',version=version,path='sample')])))
root=Path(run(True,'init',parent));cat=parent/'checkout';arc=parent/'archive-after-decoding';catalog(cat,'A');fixture(arc,'Z','zip')
assert run(True,'status',root,'sample')=='new'
a=run(True,'catalog',root,'sample','new',cat)
assert run(True,'status',root,'sample')==a
def record(g): return root/g/'.receipt-v1.json'
rec_a=record(a).read_bytes()
assert json.loads(rec_a)['owner']=={'route':'catalog','source':{'url':str(cat),'branch':None},'version':'A'}
catalog(cat,'B')
subprocess.run([exe,'catalog',root,'sample',a,cat],stdout=subprocess.DEVNULL,check=True);n+=1
b=run(True,'status',root,'sample')
assert a!=b and record(a).read_bytes()==rec_a
assert run(True,'status',root,'sample')==b
run(False,'catalog',root,'sample',a,cat); run(False,'remove',root,'sample',a)
cat2=parent/'checkout-two';catalog(cat2,'B');run(False,'catalog',root,'sample',b,cat2)
other=parent/'other';fixture(other,'Other','sample');run(False,'archive',root,'sample',b,other)
run(False,'legacy-remove',root,'sample');run(False,'legacy-install',root,other)
z=run(True,'archive',root,'zip','new',arc);fixture(arc,'Z2','zip')
y=run(True,'archive',root,'zip',z,arc);assert z!=y and json.loads(record(y).read_bytes())['owner']=={'route':'archive'}
old=record(b).read_bytes();record(b).write_bytes(rec_a)
run(False,'status',root,'sample');run(False,'remove',root,'sample',b);record(b).write_bytes(old)
(root/'oldsibling').mkdir();run(False,'archive',root,'zip',y,arc);(root/'oldsibling').rmdir()
assert run(True,'remove',root,'sample',b)=='removed'
assert run(True,'status',root,'sample')=='new' and record(b).exists()
# Both independent processes present the same old token: one winner, no third selected generation.
calls=[subprocess.Popen([exe,'archive',root,'zip',y,arc],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True) for _ in range(2)]
outs=[c.communicate() for c in calls];n+=2
assert sorted(c.returncode for c in calls)==[0,1],outs
y=next(o[0].strip() for c,o in zip(calls,outs) if c.returncode==0)
mark=root/'.proteus-managed-ui-v1';mark.rename(root/'.withheld')
run(False,'status',root,'zip');run(False,'legacy-remove',root,'zip');(root/'.withheld').rename(mark)
run(False,'status',parent,'sample'); assert run(True,'status',root,'zip')==y
# Legacy folder remains usable, not admitted to the developer route.
legacy=parent/'legacy';legacy.mkdir();run(True,'legacy-install',legacy,arc);run(True,'legacy-remove',legacy,'zip')
print(json.dumps(dict(process_invocations=n,racing_publishers_one_winner=True,missing_root_marker_fail_closed=True,fresh_process_per_command=True,catalog_A_B_restart=True,archive_Z_Z2_postdecode=True,status_after_lost_output=True,stale_token_refused=True,cross_catalog_refused=True,cross_route_refused=True,legacy_write_into_managed_refused=True,mixed_root_refused=True,receipt_from_old_generation_refused=True,removed_generation_retained=True,ordinary_legacy_control=True,zip_decoder=False,gpui=False,fsync_power_loss=False)))

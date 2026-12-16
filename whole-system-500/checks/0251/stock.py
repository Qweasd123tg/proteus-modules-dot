"""Run only the existing offline fixture; no Cargo, simulator binary, network or real installation."""
from pathlib import Path
import hashlib,io,json,os,runpy,socket,subprocess,sys,tempfile,unittest
from unittest.mock import patch
from contextlib import ExitStack
TOP=Path(__file__).resolve().parent
G=json.loads((TOP/'git-scope.json').read_text())
tmp=TOP/'temporary'
tmp.mkdir(exist_ok=True)
tempfile.tempdir=str(tmp)
os.environ.update({'HOME':str(tmp/'test-home'),'XDG_CONFIG_HOME':str(tmp/'test-config'),'TMPDIR':str(tmp)})
def fail(*a,**kw):raise AssertionError('real external operation attempted')
def sha(b):return hashlib.sha256(b).hexdigest()
def oid(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def audited(event,args):
 if event.startswith(('subprocess.Popen','socket.connect','os.system','os.exec','os.posix_spawn')):
  raise AssertionError(event)
sys.addaudithook(audited)
def load(m,arm,testarm=None):
 root=TOP/m/arm
 script=root/'package.py'
 tests=TOP/m/(testarm or arm)/'tests/test_package_selection.py'
 assert oid(script.read_bytes())==G[m]['entries']['package.py'][arm]
 assert oid(tests.read_bytes())==G[m]['entries']['tests/test_package_selection.py'][testarm or arm]
 os.environ['CANDIDATE_PACKAGE']=str(script)
 data=runpy.run_path(str(tests))
 assert data['CANDIDATE']==script
 return data['SelectedPackageReview']
def run_all():
 results={}
 for m in ('clean','stack'):
  count={}
  for arm in ('before','after'):
   cls=load(m,arm)
   suite=unittest.defaultTestLoader.loadTestsFromTestCase(cls)
   stream=io.StringIO(); r=unittest.TextTestRunner(stream=stream).run(suite)
   print(m,arm,r.testsRun,len(r.failures),len(r.errors),len(r.skipped))
   assert r.wasSuccessful() and not r.skipped,stream.getvalue()[-1450:]
   count[arm]=r.testsRun
  assert count['after']==count['before']+1
  c=load(m,'before','after')
  case=c('test_selected_zip_keeps_previous_archive_if_command_changes_during_build')
  r=unittest.TextTestRunner(stream=io.StringIO()).run(case)
  assert r.testsRun==1 and len(r.failures)==1 and not r.errors and 'SystemExit not raised' in r.failures[0][1]
  count['new_test_fails_old']=True
  results[m]=count
 (TOP/'stock.json').write_text(json.dumps(results,indent=2)+'\n')
if __name__=='__main__':run_all()

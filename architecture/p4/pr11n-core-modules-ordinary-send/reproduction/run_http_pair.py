from pathlib import Path as P
import argparse,fcntl,hashlib,json,shutil,sqlite3,subprocess as sp,sys,tempfile
from contextlib import closing
sys.dont_write_bytecode=True
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def pin(p,h):
 assert p.is_absolute() and p.resolve(strict=True)==p and p.is_file() and sha(p)==h,p
 return p
def main(a):
 p=a.donor
 birth=json.loads((p/'verified-birth.stock-witness.json').read_bytes())
 seed=json.loads((p/'canonical-seed.stock-witness.json').read_bytes())
 ds=pin(p/'descriptor.json',a.descriptor_sha)
 d=json.loads(ds.read_bytes())
 assert set(d)=={'marker','marker_sha256','stage','receipt','verifier','verifier_sha256'}
 deps={k:P(d[k]) for k in ('marker','stage','receipt','verifier')}
 assert sha(deps['marker'])==d['marker_sha256'] and sha(deps['verifier'])==d['verifier_sha256']
 assert deps['stage'].parent==deps['receipt'].parent and {f.name for f in deps['stage'].parent.iterdir()}=={deps['stage'].name,deps['receipt'].name}
 old={p:sha(p) for p in [ds,*deps.values(),a.core,a.worker,a.reference]}
 t=P(tempfile.mkdtemp(dir=a.out,prefix='paired-http.'))
 f=t/'artifacts';f.mkdir(mode=0o700);print(t,flush=True)
 cmd=['/usr/bin/bwrap','--die-with-parent','--dev','/dev','--proc','/proc','--ro-bind','/usr','/usr',
      '--symlink','usr/lib','/lib','--symlink','usr/lib64','/lib64','--symlink','usr/bin','/bin',
      '--ro-bind',str(pin(a.core,a.core_sha)),'/runner/core-libtest',
      '--ro-bind',str(pin(a.worker,a.worker_sha)),'/runner/modules-worker',
      '--ro-bind',str(pin(a.reference,a.reference_sha)),'/runner/reference-worker',
      '--ro-bind',str(ds),'/runner/trusted-descriptor.json',
      '--bind',str(f),'/artifacts','--tmpfs','/tmp','--chdir','/artifacts','--clearenv']
 env={'PATH':'/usr/bin','HOME':'/artifacts','TMPDIR':'/tmp',
      'PROTEUS_TEST_REFERENCE_MODULE':'/runner/reference-worker',
      'PROTEUS_TEST_SESSION_STORAGE_MODULE':'/unavailable/old-worker',
      'PROTEUS_TEST_MIGRATED_TEXT_DESCRIPTOR':'/runner/trusted-descriptor.json',
      'PROTEUS_TEST_MIGRATED_TEXT_ARTIFACT_DIR':'/artifacts',
      'PROTEUS_TEST_MIGRATED_TEXT_SEED_SHA256':birth['canonical_seed_sha256'],
      'PROTEUS_TEST_PRIVATE_CONVERSATION_WORKER':'/runner/modules-worker',
      'PROTEUS_TEST_PRIVATE_CONVERSATION_WORKER_SHA256':a.worker_sha}
 for k,v in env.items():cmd+=['--setenv',k,v]
 for path in (deps['marker'],deps['verifier'],deps['stage'].parent):cmd+=['--ro-bind',str(path),str(path)]
 cmd+=['--','/runner/core-libtest','--ignored','--exact',
       'app_server::http::tests::migrated_text::socket::paired_process::ordinary_two_sends_use_the_real_selected_modules_writer',
       '--test-threads=1','--nocapture']
 log=t/'native.log'
 with log.open('xb') as file:
  result=sp.run(cmd,stdin=sp.DEVNULL,stdout=file,stderr=sp.STDOUT,timeout=40)
 if result.returncode:print(log.read_text());raise SystemExit(result.returncode)
 assert '1 passed; 0 failed;' in log.read_text()
 assert all(sha(p)==h for p,h in old.items())
 payload=json.loads((f/'paired-http-receipt.json').read_bytes())
 assert all(payload[k]==birth[k] for k in ('scope','log_id','session_id','base_seal_sha256'))
 assert payload['ordinary_send_count']==2 and payload['legacy_storage'] is False
 sys.path.insert(0,str(a.oracle))
 from verify_restart_chain import snapshot,verify_turn
 from verify_committed_http_db import FORMAT,decode,file_sha
 from loopback_probe import json_digest
 from two_turn_probe import INPUTS,OUTPUTS
 hist=seed['conversation']['messages']; assert len(hist)==2
 db=f/'destination'/birth['scope']/birth['log_id']/'conversation.sqlite'
 lock=f/'destination'/birth['scope']/('.'+birth['log_id']+'.write.lock')
 def members():
  result={}
  for suffix in ('','-wal','-shm','-journal'):
   x=db.with_name(db.name+suffix)
   if suffix and not x.exists():continue
   assert x.is_file() and not x.is_symlink() and x.stat().st_nlink==1 and x.stat().st_size<=32<<20
   result[suffix]=(x.stat().st_size,sha(x))
  return result
 with lock.open('rb') as lk:
  fcntl.flock(lk,fcntl.LOCK_EX|fcntl.LOCK_NB)
  original=members()
  assert original.get('-journal',(0,''))[0]==0
  cold=db
  if original.get('-wal',(0,''))[0]:
   shadow=t/'shadow';shadow.mkdir(mode=0o700)
   view=t/'cold';view.mkdir(mode=0o700)
   copied=shadow/db.name;cold=view/db.name
   for suffix in ('','-wal'):
    source=db.with_name(db.name+suffix);target=copied.with_name(copied.name+suffix)
    shutil.copyfile(source,target)
    assert (target.stat().st_size,sha(target))==original[suffix]
   with closing(sqlite3.connect(copied.as_uri()+'?mode=ro',uri=True,timeout=1)) as src, closing(sqlite3.connect(cold,timeout=1)) as dest:
    src.execute('PRAGMA query_only=ON')
    src.execute('PRAGMA trusted_schema=OFF')
    src.backup(dest)
  dbsha,head,opens,terminal,facts=snapshot(cold)
  assert original==members()
 assert head==(1,FORMAT.decode(),birth['scope'],birth['log_id'],birth['session_id'],birth['generation'],2,birth['base_seal_sha256'],2,4)
 assert len(opens)==len(terminal)==2 and len(facts)==10
 owners=set(); out=[]
 for i in range(2):
  ff=facts[i*5:(i+1)*5]
  x=verify_turn(head,opens[i],terminal[i],ff,i+1,INPUTS[i],OUTPUTS[i],owners)
  pair=x.pop('appended_messages')
  req=decode(ff[2][3][32:])['entry']['payload'];res=decode(ff[3][3][32:])['entry']['payload']
  assert req['exchange_id']==res['exchange_id'] and req['request']['messages']==hist+[pair[0]]
  hist=hist+pair
  out.append(x)
 assert len(hist)==6 and json_digest(hist)==payload['redacted_history_sha256']
 assert file_sha(cold)==dbsha and original==members()
 proof=dict(core_elf_sha256=a.core_sha,worker_elf_sha256=a.worker_sha,
        ordinary_send_dispatcher=True,external_http_listener=False,native_nonfixture_legacy=False,
        two_confirmed_turns=True,physical_cold_read_only=True,old_sources_unchanged=True,
        ordinary_send_count=2,physical_turns=len(terminal),physical_facts=len(facts),
        revisions=[2,3,4],past_messages_preserved=True,physical_sha256=dbsha,original_main_and_wal_unchanged=True,
        shadow_wal_included=(cold!=db),writer_lease_released=True,turns=out)
 result=t/'result.json';result.write_text(json.dumps(proof,indent=2)+'\n')
 print(sha(result),result)
if __name__=='__main__':
 p=argparse.ArgumentParser(description="Real Modules process with trusted Core fixture, ordinary in-process /send dispatcher.")
 for k in ('core','worker','reference','donor','out','oracle'):p.add_argument('--'+k,type=P,required=True)
 for k in ('core-sha','worker-sha','reference-sha','descriptor-sha'):p.add_argument('--'+k,required=True)
 main(p.parse_args())

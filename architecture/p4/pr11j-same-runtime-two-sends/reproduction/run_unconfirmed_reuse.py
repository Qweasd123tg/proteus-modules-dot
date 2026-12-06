#!/usr/bin/env python3
"""Run the exact selected reusable-runtime negative on one synthetic SQLite birth."""
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
import argparse, hashlib, importlib.util, json, re, shutil, sqlite3, subprocess as sp, sys, tempfile, time

D=Path(__file__).resolve().parent
W=D.parent
BIRTH=W/'proteus-pr11e-trusted-text-birth.VYZP75kP/prepared-0qnk0us1/sqlite'
REFERENCE=W/'proteus-source-cache/p102b-modules-private-oQTWaZuc/debug/proteus-reference-module'
VERIFY=W/'proteus-pr11f-real-http-native.fUtma73v/public/verify_committed_http_db.py'
CLIENT=D/'distinct_send_unknown.py'
EXACT='app_server::http::tests::migrated_text::socket::second_denied::distinct_send_stays_unconfirmed_after_lost_first_terminal_ack'
PINS={
 REFERENCE:'bcf0b16a2b63cc3c3649d9edb67bbca4940ff551437562013cd3d608c526545f',
 VERIFY:'19c89dd4d65bd0bba170525e026314f2bc26b82cc0f3e076386b159f2e2174f8',
 CLIENT:'63f8f24c25ef06599a462186ccb68e5b0c134273eac6fd1cd1bbe4ebc10ecab6',
 BIRTH/'descriptor.json':'9a94e054ce7684f5c181af7fb4c5b64f82820d73c17eb02a5d8e9525ff55b118',
 BIRTH/'canonical-seed.stock-witness.json':'6e52865e76026c14332cc5e651618141300fbc1279f33df7b9ed16ce82ae317a',
 BIRTH/'verified-birth.stock-witness.json':'b107399a8a2dc9e961f452e8f5b152d4b2c889688b21c52d71e93cc895501d08',
}
SOURCE={'marker':'1de21029884d8eb44b61c616296acc07772814293da0c19946a53d0997098ae7',
        'stage':'f4beab7f5cdffaffa4ad6e6658555e6434cd81e17adb539cbc8a57c483cabf57',
        'receipt':'592e541024c9dc170217dcc4eead6ecc9b1aeb4b38e1e5a50595abf3b64b90dd',
        'verifier':'30fa038240ffe350f9b0c172890db407002f4a20ed98e757a3d960397948d0d9'}
NEXT='ordinary migrated followup'
INPUT='ordinary migrated hello'
OUTPUT='typed outcome, not context or transcript'
PHASE='two-turn-unconfirmed'

def need(ok,why):
    if not ok: raise AssertionError(why)
def sha(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def value_digest(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def pinned(p,digest):
    need(p.is_absolute() and p.resolve(strict=True)==p and p.is_file()
         and re.fullmatch('[0-9a-f]{64}',digest) and sha(p)==digest,('explicit input pin differs',str(p)))
    return p
def read(p): return json.loads(p.read_bytes())

def run_cmd(binary,artifacts,source,staged,native_seed):
    cmd=['/usr/bin/bwrap','--die-with-parent','--dev','/dev','--proc','/proc',
         '--ro-bind','/usr','/usr','--symlink','usr/lib','/lib','--symlink','usr/lib64','/lib64','--symlink','usr/bin','/bin',
         '--ro-bind',str(binary),'/runner/http-libtest','--ro-bind',str(REFERENCE),'/runner/reference-module',
         '--ro-bind',str(BIRTH/'descriptor.json'),'/runner/trusted-descriptor.json',
         '--bind',str(artifacts),'/artifacts','--tmpfs','/tmp','--chdir','/artifacts','--clearenv']
    for k,v in {'PATH':'/usr/bin','HOME':'/artifacts','TMPDIR':'/tmp',
                'PROTEUS_TEST_REFERENCE_MODULE':'/runner/reference-module',
                'PROTEUS_TEST_SESSION_STORAGE_MODULE':'/unavailable/old-worker',
                'PROTEUS_TEST_MIGRATED_TEXT_DESCRIPTOR':'/runner/trusted-descriptor.json',
                'PROTEUS_TEST_MIGRATED_TEXT_ARTIFACT_DIR':'/artifacts',
                'PROTEUS_TEST_MIGRATED_TEXT_SEED_SHA256':native_seed}.items():
        cmd.extend(('--setenv',k,v))
    for p in (source['marker'],source['verifier'],staged): cmd.extend(('--ro-bind',str(p),str(p)))
    return cmd+['--','/runner/http-libtest','--ignored','--exact',EXACT,'--test-threads=1','--nocapture']

def correlate(out,seed,birth):
    artifacts=out/'artifacts'
    client_path=artifacts/'client-done'
    native_path=artifacts/'socket-two-turn-receipt.json'
    client=read(client_path); native=read(native_path)
    need(client['same_session_id']==native['session_id']==birth['session_id'] and native['phase']==PHASE and
         native['birth_boundary']==birth['boundary']=={'session_seq':0,'history_revision':2} and
         native['canonical_seed_sha256']==birth['canonical_seed_sha256']==value_digest(seed),'wrong selected witness identity')
    need(all(native[k]==birth[k] for k in ('scope','log_id','generation','base_seal_sha256')),'foreign cold activation')
    need(all(client.get(k) is True for k in ('first_outcome_unconfirmed','distinct_retry_refused',
         'warm_reads_still_409','same_command_connection','held_sql_ack_proven','first_send_pending_before_release',
         'warm_reads_held_409','distinct_command_id','distinct_text')),'missing exact wire or pending proof')
    need(native['latest_outcome_confirmed'] is False and len(native['turns'])==1 and
         native['physical_finish_calls']==native['same_operation_readback_calls']==native['model_workflow_entries']==1,
         'second request started workflow, recovery, physical admission, or commit')
    [turn]=native['turns']
    need(turn['predecessor']==birth['boundary'] and turn['cold_boundary']=={'session_seq':1,'history_revision':3}
         and turn['input_text']==INPUT and turn['typed_output']['metadata']['secret']=='[REDACTED]','wrong sole durable first turn')
    slot=artifacts/'destination'/birth['scope']/birth['log_id']
    db=slot/'conversation.sqlite'
    sys.dont_write_bytecode=True
    spec=importlib.util.spec_from_file_location('offline_pinned_first',VERIFY)
    independent=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(independent)
    physical=independent.verify(SimpleNamespace(database=db,http_receipt=None,expect_receipt_sha=None,base_rev=2,
       expect_session=birth['session_id'],expect_base_seal=birth['base_seal_sha256'],expect_input=INPUT,expect_output=OUTPUT,
       expect_assistant='Fake final answer. task="ordinary migrated hello"; context_chunks=0; tools=0',expect_redacted_key='secret',streaming=False))
    need(physical['terminal_digest']==turn['record_sha256'] and physical['terminal_body_digest']==turn['body_sha256']
         and physical['durable_fact_kinds'].count('model_request_recorded')==physical['durable_fact_kinds'].count('model_response_recorded')==1,
         'cold physical result does not match exactly one model request and receipt')
    with closing(sqlite3.connect(db.as_uri()+'?mode=ro&immutable=1',uri=True,timeout=1)) as rd:
        [owner]=rd.execute('SELECT opened_id,execution_id,terminal_id FROM conversation_open').fetchall()
        [frame]=rd.execute('SELECT payload FROM journal WHERE sequence=1').fetchone()
        [head]=rd.execute('SELECT scope,log_id,generation FROM conversation_head').fetchall()
    old=seed['conversation']['messages']
    full=old+independent.decode(frame[48:])['body']['history']['messages']
    need(owner==tuple(turn[k] for k in ('opened_id','execution_id','terminal_operation_id'))
         and head==tuple(birth[k] for k in ('scope','log_id','generation'))
         and len(full)==4 and value_digest(full)==turn['cold_history_messages_sha256']
         and value_digest(old)==client['seed_messages_sha256'] and sha(db)==physical['database_sha256'],
         'cold first owner/history does not match native or immutable physical SQL changed')
    return dict(phase=PHASE,one_same_live_reusable_runtime=True,auth_tcp_same_socket_for_distinct_requests=True,
        first_commit_real_unknown_to_caller=True,warm_reads_explicitly_pending=True,second_workflow_entries=0,
        second_physical_opening=False,exactly_one_physical_model_request_and_response=True,
        physical_terminal_sha256=physical['terminal_digest'],physical_database_sha256=physical['database_sha256'],
        native_report_sha256=sha(native_path),client_report_sha256=sha(client_path),native_log_sha256=sha(out/'native.log'),
        cold_history_revision=3,physical_body_sha256=physical['terminal_body_digest'],
        no_source_changes=True,immutable_sql_checker_changed_nothing=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('binary',type=Path)
    p.add_argument('binary_sha256')
    a=p.parse_args()
    need(shutil.disk_usage(W).free>2**31+32*2**20 and shutil.disk_usage('/tmp').free>562036736,'disk floor')
    pins=PINS|{a.binary:a.binary_sha256}
    for f,h in pins.items(): pinned(f,h)
    inputs=read(BIRTH/'descriptor.json')
    need(set(inputs)=={*SOURCE,'marker_sha256','verifier_sha256'} and inputs['marker_sha256']==SOURCE['marker']
         and inputs['verifier_sha256']==SOURCE['verifier'],'unexpected exact descriptor shape')
    source={k:pinned(Path(inputs[k]),h) for k,h in SOURCE.items()}
    pins|={p:SOURCE[k] for k,p in source.items()}
    staged=source['stage'].parent
    need(source['receipt'].parent==staged and set(staged.iterdir())=={source['stage'],source['receipt']}
         and staged.stat().st_mode&0o077==0,'would mount more than the sealed stage pair')
    seed=read(BIRTH/'canonical-seed.stock-witness.json')
    birth=read(BIRTH/'verified-birth.stock-witness.json')
    need(value_digest(seed)==birth['canonical_seed_sha256'] and birth['boundary']=={'session_seq':0,'history_revision':2},
         'independently pinned stock data does not bind exact baseline')
    out=Path(tempfile.mkdtemp(prefix='unknown-native.',dir=D))
    print(out,flush=True)
    artifacts=out/'artifacts'
    artifacts.mkdir(mode=0o700)
    ready=artifacts/'ready.json'
    with (out/'native.log').open('xb') as log:
        child=sp.Popen(run_cmd(a.binary,artifacts,source,staged,birth['canonical_seed_sha256']),
                       stdin=sp.DEVNULL,stdout=log,stderr=sp.STDOUT)
        try:
            time_limit=time.monotonic()+12
            while not ready.exists() and child.poll() is None and time.monotonic()<time_limit:
                time.sleep(.015)
            need(ready.is_file() and child.poll() is None and ready.stat().st_mode&0o077==0,
                 'selected test did not expose a private rendezvous')
            with (out/'client.log').open('xb') as client:
                sp.run([sys.executable,'-B',str(CLIENT),'--ready',str(ready),'--result',str(artifacts/'client-done'),
                        '--session-id',birth['session_id'],'--seed-messages-sha256',value_digest(seed['conversation']['messages']),
                        '--expected-next-text',NEXT],stdin=sp.DEVNULL,stdout=client,stderr=sp.STDOUT,timeout=14,check=True)
            need(child.wait(timeout=8)==0,'exact native listener test failed after client')
        finally:
            if child.poll() is None:
                child.terminate()
                try: child.wait(timeout=2)
                except sp.TimeoutExpired:
                    child.kill()
                    child.wait(timeout=2)
            ready.unlink(missing_ok=True)
    need('1 passed; 0 failed;' in (out/'native.log').read_text(),'native selection was not conclusive')
    for f,h in pins.items(): pinned(f,h)
    report=correlate(out,seed,birth)|{'native_binary_sha256':a.binary_sha256,'exact_native_test':EXACT}
    dest=out/'result.json'
    dest.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    print(dest,sha(dest))

if __name__=='__main__': main()

#!/usr/bin/env python3
"""Actual disposable 127.0.0.1 HTTP client for one unknown + one distinct retry."""
import argparse
import concurrent.futures as cf
import contextlib
import hashlib
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import re
import socket
import time
import urllib.parse
import uuid

PHASE='two-turn-unconfirmed'
ORIGIN='https://proteus-fixture.invalid'
FIRST='ordinary migrated hello'
FIRST_ID='11j-first-unknown'
SECOND_ID='11j-distinct-after-unknown'
LIMIT=1 << 20

def must(ok,detail):
    if not ok: raise AssertionError(detail)

def canonical_bytes(v):
    return json.dumps(v,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()

def sha_value(v): return hashlib.sha256(canonical_bytes(v)).hexdigest()

def wait_file(path,timeout):
    end=time.monotonic()+timeout
    while not path.exists():
        must(time.monotonic()<end, f'no bounded fixture marker: {path.name}')
        time.sleep(.015)
    must(path.is_file() and not path.is_symlink() and path.stat().st_size<=16 << 10,
         f'non-canonical fixture marker: {path.name}')
    return json.loads(path.read_bytes())

def request(conn,token,method,path,body=None,http=200):
    headers={'Accept':'application/json','Authorization':'Bearer '+token,'Origin':ORIGIN}
    if body is not None:
        headers['Content-Type']='application/json'
    conn.request(method,path,None if body is None else canonical_bytes(body),headers)
    with conn.getresponse() as r:
        must(r.status==http and (r.getheader('Content-Type') or '').startswith('application/json'),
             f'{method} {path.split("?")[0]} expected HTTP {http}, got {r.status}')
        data=r.read(LIMIT+1)
        must(len(data)<=LIMIT,'fixture response exceeded byte cap')
    return json.loads(data)

def release_once(path):
    fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
    os.close(fd)

def text(m,role):
    must(m['role']==role and m['parts'],'unexpected canonical fixture role')
    parts=[]
    for part in m['parts']:
        must(part['scope']=='conversation' and set(part['payload'])=={'Text'},'fixture is not plain text')
        parts.append(part['payload']['Text']['text'])
    return ''.join(parts)

def pending_reads(port,token,alias):
    suffix='?'+urllib.parse.urlencode({'session_dir':alias})
    for endpoint in ('/conversation','/history'):
        connection=HTTPConnection('127.0.0.1',port,timeout=2)
        try:
            body=request(connection,token,'GET',endpoint+suffix,http=409)
            msg=body.get('error')
            must(isinstance(msg,str) and 'not yet confirmed' in msg,'warm read not explicitly pending')
        finally:
            connection.close()

def probe(a):
    ready=wait_file(a.ready,12)
    match=re.fullmatch(r'http://127\.0\.0\.1:([1-9][0-9]{0,4})',ready.get('origin',''))
    must(match is not None and int(match.group(1))<65536,'only exact local fixture listener supported')
    port=int(match.group(1))
    token=ready['token']
    must(re.fullmatch(r'[A-Za-z0-9._~+/-]{10,128}',token) is not None,'bad exact test token')
    alias=ready['session_dir']
    must(alias=='/artifacts/workspace/admitted-text','fixture namespace/alias mismatch')
    must(ready['session_id']==a.session_id and str(uuid.UUID(a.session_id))==a.session_id
         and uuid.UUID(a.session_id).int!=0 and ready['phase']==PHASE and ready['allowed_origin']==ORIGIN
         and ready['seed_revision']==2 and ready['send_text']==FIRST and ready['next_send_text']==a.expected_next_text
         and a.expected_next_text!=FIRST and len(a.expected_next_text)<=128,
         'fixture readiness not bound to expected two-turn capable profile')
    url='/conversation?'+urllib.parse.urlencode({'session_dir':alias})
    ack_release=a.ready.with_name('release-terminal')
    held_file=a.ready.with_name('terminal-held.json')
    conn=HTTPConnection('127.0.0.1',port,timeout=8)
    try:
        conn.connect()
        pinned_socket=conn.sock
        must(pinned_socket is not None,'not an actual TCP connection')
        before=request(conn,token,'GET',url)
        seed=before['conversation']
        must(before['source']['session_id']==a.session_id and before['source']['revision']==2
             and seed['revision']==2 and len(seed['messages'])==2 and sha_value(seed['messages'])==a.seed_messages_sha256,
             'initial reusable runtime differs from independently pinned birth')
        text(seed['messages'][0],'User'); text(seed['messages'][1],'Assistant')
        must(conn.sock is pinned_socket,'initial request did not preserve the command TCP connection')
        with cf.ThreadPoolExecutor(max_workers=1) as worker:
            future=worker.submit(request,conn,token,'POST','/send',
                                 dict(id=FIRST_ID,text=FIRST,session_dir=alias))
            try:
                held=wait_file(held_file,4)
                must(held=={'phase':'physically_committed_response_not_delivered'},
                     'incorrect durable SQL gate marker')
                must(not future.done(),'reusable first send completed without release')
                pending_reads(port,token,alias)
                must(not future.done(),'reusable first send appeared during explicit pending reads')
                release_once(ack_release)
                first=future.result(timeout=5)
            finally:
                if not future.done():
                    # Only release this owned fixture; never send another request
                    # on failure. The Rust watcher also releases on error.
                    with contextlib.suppress(FileExistsError):
                        if held_file.is_file() and not held_file.is_symlink():
                            release_once(ack_release)
        must(first.get('type')=='response' and first.get('id')==FIRST_ID and first.get('ok') is False
             and first.get('output') is None and 'migrated Turn outcome unconfirmed; no redispatch' in first.get('error',''),
             'unknown first outcome became an ordinary successful result')
        must(conn.sock is pinned_socket,'first command closed or changed the exact connection')
        pending_reads(port,token,alias)
        second=request(conn,token,'POST','/send',
                       dict(id=SECOND_ID,text=a.expected_next_text,session_dir=alias))
        why=second.get('error')
        must(second.get('type')=='response' and second.get('id')==SECOND_ID and second.get('ok') is False
             and second.get('output') is None and isinstance(why,str)
             and ('unconfirmed' in why or 'must be reopened before another Turn' in why)
             and 'active writer' not in why and 'stale Conversation' not in why
             and 'unsupported' not in why and 'invalid' not in why,
             f'distinct request did not reach explicit unconfirmed/reopen refusal: {why}')
        must(conn.sock is pinned_socket,'second command was not sent on the first command connection')
        pending_reads(port,token,alias)
        return dict(first_outcome_unconfirmed=True,distinct_retry_refused=True,warm_reads_still_409=True,
                    same_command_connection=True,held_sql_ack_proven=True,first_send_pending_before_release=True,
                    warm_reads_held_409=True,same_session_id=a.session_id,seed_history_revision=2,
                    seed_messages_sha256=a.seed_messages_sha256,distinct_command_id=True,
                    distinct_text=True,second_refusal=why,require_independent_sql_and_workflow_counter=True)
    finally:
        conn.close()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ready',type=Path,required=True)
    parser.add_argument('--result',type=Path,required=True)
    parser.add_argument('--session-id',required=True)
    parser.add_argument('--seed-messages-sha256',required=True)
    parser.add_argument('--expected-next-text',required=True)
    a=parser.parse_args()
    must(a.ready.is_absolute() and a.ready.name=='ready.json' and a.result.is_absolute()
         and a.ready.parent==a.result.parent and a.result.name=='client-done'
         and a.result.parent.resolve(strict=True)==a.result.parent
         and a.result.parent.stat().st_mode&0o077==0
         and re.fullmatch('[0-9a-f]{64}',a.seed_messages_sha256),'private fresh fixture artifacts required')
    result=probe(a)
    draft=a.result.with_name('client-done.partial')
    with os.fdopen(os.open(draft,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600),'wb') as f:
        f.write(canonical_bytes(result)+b'\n')
        f.flush()
        os.fsync(f.fileno())
    os.link(draft,a.result)
    draft.unlink()
    print(json.dumps(result,sort_keys=True))

if __name__=='__main__': main()

"""Pinned read-only oracle and clean session staging for the two synthetic 05e chats. No subprocess/HTTP."""
import argparse, hashlib, json, os, sqlite3
from pathlib import Path
from contextlib import closing

PNG = '65e026af82b2281370223745ad5c8f35f71344c0bc35d2d00b35809c81f45d8a'
PINS = {
'jsonl': ('5156367234','d45c2049-7959-43c9-9b43-35c27312eb82',
 '2a8998f74e92ae0904ffa1be48b0cb94531a23cefe894e42702c96fc95fa5ac4',
 '2c7c2e5cafcd6bcdbda6049ce4b1266ef3d9738027fc4a9e736fd330b5e861b3',
 '3a3a076bbdd93fcaf40ec289a3eb63ca8a103985a9d34ee4c86b70d7e60e74ab',
 '166cd474d038a06780b372b3d0ea014bdd1defd48ce04102f4648dcad55b94b3',
 'ee4f94a1ba6f669c7eb9b37cd3942a3c70ce5271bd224351b983a30433abd273'),
'sqlite': ('9445632238','fe70bb6c-1386-4407-be22-2b869edeb4ee',
 '0fbd767201516ed0d8d10062f0a6196d034ea345ebb47ca8049ba07d7277ea94',
 'bf2e14fc4e6d8d8a0e99736c3c2ca78a69526222226d1db229885f32484430f4',
 '706d8dc2708efd48abae2dd874220a2dd32c7b0caa7a245a87e13cfec6ffaea1',
 '208b0b57dac8e502dfa84a952612e3b1b3eafdec603fbf5b3943664c5828a687',
 '7f6d7cc7c989f2920047d993b31a62a0b6632a40afe9fc8ba6be8f50b70efe3b'),
}
def check(ok,msg):
    if not ok: raise ValueError(msg)
def sha(b): return hashlib.sha256(b).hexdigest()
def checked_file(p):
    check(p.is_file() and p==p.resolve(), 'file is absent or not a regular non-symlink path: '+str(p))
    return p
def load(p):return json.loads(checked_file(p).read_bytes())
def pinned(p,h):
    data=checked_file(p).read_bytes()
    check(sha(data)==h, 'hash mismatch: '+p.name)
    return data
def shape(src,b):
    slot,sid,_,manifest_hash,*_=PINS[b]
    root=src/f'http-{b}'
    candidates=list((root/'sessions').glob('*/'+slot+'/session.json'))
    check(len(candidates)==1,'expected one historical numeric slot')
    meta=json.loads(pinned(candidates[0],manifest_hash))
    ws=Path(meta['workspace_path'])
    check(ws.is_absolute() and ws.name=='project','historic workspace is not absolute')
    rel=Path('sessions')/str(ws).strip('/').replace('/','|')/slot
    check(candidates[0].parent==root/rel,'encoded workspace key disagrees with manifest')
    return rel,ws,sid
def paths(s,b):
    slot=s.name
    return (s/f'journal.{b}',s/'session.json',s.parent/f'.{slot}.storage-control.json',s/'images'/PNG)
def no_live_sidecars(j):
    for suffix in ('-journal','-wal','-shm'):
        check(not (j.parent/(j.name+suffix)).exists(), 'requires a quiesced/checkpointed disposable database, not a live WAL')
def journal(s,b):
    j,_,_,_=paths(s,b);checked_file(j)
    if b=='jsonl':
        raw=j.read_bytes().splitlines(keepends=True)
        check(all(r.endswith(b'\n') for r in raw), 'incomplete JSONL tail')
        observed=[json.loads(r) for r in raw]
        for row in observed: check(row['payload']['storage']=='inline','fixture expected inline JSONL')
        return [(r,row['kind'],row['payload']['value'],row) for r,row in zip(raw,observed,strict=True)]
    no_live_sidecars(j)
    with closing(sqlite3.connect(j.as_uri()+'?mode=ro&immutable=1', uri=True)) as db:
        check(db.execute('PRAGMA quick_check').fetchall()==[('ok',)],'database integrity')
        check(db.execute('SELECT * FROM journal_identity').fetchall()==[(1,21,PINS[b][1])],'database identity')
        rows=[]
        for seq,rid,raw in db.execute('SELECT sequence,record_id,payload FROM journal ORDER BY sequence'):
            row=json.loads(raw)
            check((seq,rid)==(row['session_seq'],row['record_id']), 'column vs row disagreement')
            rows.append((raw,row['entry']['kind'],row['entry']['payload'],row))
        return rows
def check_rows(rows,sid):
    check(len({r[3]['record_id'] for r in rows})==len(rows),'duplicate record ID')
    for seq,(_,_,_,row) in enumerate(rows,1):
        check((row['schema_version'],row['session_id'],row['session_seq'])==(21,sid,seq),'wrong sequence/session/schema')
def historical(src,b):
    rel,ws,sid=shape(src,b);s=src/f'http-{b}'/rel
    j,manifest,ledger,png=paths(s,b)
    slot,_,jh,mh,lh,cache,ch=PINS[b]
    for p,h in zip((j,manifest,ledger,png),(jh,mh,lh,PNG),strict=True): pinned(p,h)
    check(load(manifest)==dict(schema_version=4,session_id=sid,workspace_path=str(ws),journal_schema_version=21),'session manifest')
    check(len(png.read_bytes())==40513,'PNG length')
    display_obj=json.loads(pinned(s/('.storage-cache-'+cache+'.json'),ch))
    check(display_obj['source']['revision']==dict(session_seq=16,history_revision=4),'display revision')
    display=display_obj['value']
    rows=journal(s,b);check(len(rows)==16,'fixture rows');check_rows(rows,sid)
    hist=[p for _,k,p,_ in rows if k=='history_mutated'];check([p['new_revision'] for p in hist]==[1,2,3,4],'revision chain')
    check(hist[-1]['mutation']=='checkpoint','expected final checkpoint')
    archived=hist[-1]['messages']
    check(len(archived)==4==len(display),'original count')
    for msg,view in zip(archived,display,strict=True):
        parts=[p['payload'] for p in msg['parts']]
        check((msg['id'],msg['role'].lower(),[p['Text']['text'] for p in parts if 'Text'in p],[p['Image']['image'] for p in parts if 'Image'in p])==(view['message_id'],view['role'],[view['text']],view['images']),'display oracle disagrees with journal')
    check(display[0]['images'][0]['path']==str(ws.parent/rel/'images'/PNG),'original fixture image path shape')
    return s,rows,display
def prod_path_disposition(path,dest,old_ref,old_file):
    p=Path(path)
    if p in (old_ref,old_file):return 'old_absolute_reference'
    if p==dest and p==p.resolve() and not os.path.samefile(dest,old_file) and sha(checked_file(p).read_bytes())==PNG:
        return 'verified_destination_file'
    raise ValueError('unexpected or indirect attachment path')
def one(src,b,case,mode,history=None,capture=None,require_new_image=False):
    old,oldrows,display=historical(src,b);rel,ws,sid=shape(src,b);s=case/f'http-{b}'/rel
    source_paths=paths(old,b);dest_paths=paths(s,b)
    if mode=='prepare':
        for a,z in zip(source_paths,dest_paths,strict=True):
            z.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
            with z.open('xb') as fp: fp.write(checked_file(a).read_bytes())
        check(len(list(s.rglob('.storage-cache*')))==0,'not cache-empty at staging')
    for a,z in zip(source_paths,dest_paths,strict=True):
        checked_file(z);check(not os.path.samefile(a,z),'hard-linked canonical input')
    unchanged=all(a.read_bytes()==z.read_bytes() for a,z in zip(source_paths,dest_paths,strict=True))
    current=journal(s,b);check_rows(current,sid)
    check([r[0] for r in current[:16]]==[r[0] for r in oldrows], 'original record payload prefix changed')
    result=dict(backend=b,old_schema=21,old_rows=16,old_revision=4,old_messages=4,
        old_journal_sha256=PINS[b][2],attachment_sha256=PNG,attachment_size=40513,
        workspace_key_and_slot_retained=True,session_id=sid,canonical_copy_independent=True)
    if mode in ('prepare','after-read'):
        check(len(current)==16 and unchanged,'canonical files changed before sending a turn')
    if mode=='prepare':
        result['staged_files']=4;result['inherited_image_path']=prod_path_disposition(display[0]['images'][0]['path'],dest_paths[3],ws.parent/rel/'images'/PNG,source_paths[3])
    elif mode in ('after-read','after-turn'):
        got=load(history)
        check(isinstance(got,list) and got[:4]==display,'cold transcript/prefix differs from original')
        if mode=='after-read': check(len(got)==4,'unexpected extra rows');result['supplied_transcript_matches_05e']=True
        else:
            suffix=current[16:]
            opens=[r for r in suffix if r[1]=='turn_opened'];settles=[r for r in suffix if r[1]=='turn_settled']
            check(len(opens)==len(settles)==1 and opens[0][3]['turn_id']==settles[0][3]['turn_id'],'one new settled turn')
            check(settles[0][2]['status']=='success' and settles[0][2]['output']['text']=='Images received: 1','one successful image response')
            check(opens[0][3]['turn_id'] not in {o[3]['turn_id'] for o in oldrows},'reused old turn id')
            changes=[p for _,k,p,_ in suffix if k=='history_mutated'];rev=4
            for change in changes:
                check(change['previous_revision']==rev and change['new_revision']==rev+1,'revision gap after resume');rev+=1
            check(rev==6,'exactly two new history revisions required by this 05e single-turn oracle')
            check(len(got)==6 and got[4]['role']=='user' and got[5]['role']=='assistant' and got[5]['text']=='Images received: 1','wrong continuation')
            cap=[json.loads(l) for l in checked_file(capture).read_text().splitlines()]
            check(len(cap)==1, 'must start with a fresh, single-call capture')
            imgs=[p['payload']['Image']['image'] for m in cap[0]['messages'] for p in m['parts'] if 'Image' in p['payload']]
            check(len(imgs)==1 and imgs[0]['id']==PNG,'original image absent from next model request')
            result['image_path_in_new_request']=prod_path_disposition(imgs[0]['path'],dest_paths[3],ws.parent/rel/'images'/PNG,source_paths[3])
            if require_new_image: check(result['image_path_in_new_request']=='verified_destination_file','model received original path; copied attachment NOT proven independently usable')
            result['old_effects_not_replayed']='not tested by this image-only fixture'
    return result
def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('mode',choices=['prepare','after-read','after-turn'])
    ap.add_argument('--source',type=Path,required=True,help='local evidence directory containing both historical fixtures');ap.add_argument('--case',type=Path,required=True)
    ap.add_argument('--backend',choices=tuple(PINS));ap.add_argument('--history',type=Path);ap.add_argument('--capture',type=Path)
    ap.add_argument('--require-destination-image',action='store_true',help='Reject historical/original attachment references in the new model capture (relocation check only).')
    args=ap.parse_args();src=args.source.resolve();case=args.case.absolute()
    check(case==case.resolve() and src!=case and not src.is_relative_to(case) and not case.is_relative_to(src),'paths alias or nest')
    pinned(src/'v21-schema-sidecar.json','e217fc8fc6260d857b03a4805852fff29ccfd4ac1cbfb5d3288d461c60829fa0')
    pinned(src/'png-http-receipt.json','dc272e01a368cf4f0b275984daa0723b3de6273eac7e87095f23c86d312984f6')
    if args.require_destination_image: check(args.mode=='after-turn','destination check requires a new model capture')
    if args.mode=='prepare':
        for b in PINS: historical(src,b)
        case.mkdir(mode=0o700)  # fail closed if exists; never reuse original or a previous candidate's copy
        chosen=PINS
    else:
        check(args.backend and args.history and (args.mode!='after-turn' or args.capture), 'missing observation inputs')
        chosen=[args.backend]
    print(json.dumps({'mode':args.mode,'verified':[one(src,b,case,args.mode,args.history,args.capture,args.require_destination_image) for b in chosen]},indent=2))
if __name__=='__main__': main()

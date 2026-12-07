"""Live session telemetry must be read from the same log the session is still writing."""
import argparse, hashlib, json, runpy, subprocess, tomllib, urllib.parse
from pathlib import Path

def digest(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def write(p,v):
    q=p.with_suffix('.next')
    q.write_text(json.dumps(v,indent=2)+'\n')
    q.replace(p)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('cli','receipt','reference','storage','core-source','http-helper','scratch'):
        p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--expect',choices=['baseline','fixed'],default='baseline')
    p.add_argument('--candidate-sha256',help='SHA-256 from your independent exact binary build; required for --expect fixed')
    a=p.parse_args()
    fixed=(a.expect=='fixed')
    if fixed:
        assert a.candidate_sha256 and len(a.candidate_sha256)==64 and all(ch in '0123456789abcdef' for ch in a.candidate_sha256)
    else: assert a.candidate_sha256 is None
    root=a.scratch.absolute()
    assert not root.exists() and not root.is_symlink()
    cli,ref,storage,helper=[x.resolve(strict=True) for x in (a.cli,a.reference,a.storage,a.http_helper)]
    receipt=json.loads(a.receipt.read_bytes())
    expected_tree='df224f14a01ac24aaa480e3d6ebd897963753366' if fixed else 'b657aa95ab8ef9e92f8a7f65aa19925a17960733'
    assert receipt['tree']==expected_tree
    assert receipt['core_commit']=='b657bfd7cbf9f11ad3853893392ffa1afe95f492'
    assert digest(cli)==receipt['elf_sha256']==(a.candidate_sha256 if fixed else 'ffa487ec763dea94d6c85404d5e4c4eaa527beb3d4a1b3a1370d1fe9174d9d52')
    assert digest(ref)=='2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c'
    assert digest(storage)=='9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06'
    assert digest(helper)=='aae020b41e362e6f0b03cd3716987b07a0017681a409f7099d2db7be74959bb1'
    h=runpy.run_path(str(helper),run_name='http_fixture')
    h['check_disk'](root.parent)
    root.mkdir(mode=0o700)
    cfg_raw=subprocess.check_output(['git','-C',str(a.core_source.resolve(strict=True)),'show',receipt['tree']+':examples/configs/proteus.one-component.example.toml'])
    assert hashlib.sha256(cfg_raw).hexdigest()=='b346c10cfdef6957dfdbd522376a799947413a842a1e77a79bd34a0c0f405cf9'
    cfg=tomllib.loads(cfg_raw.decode())
    cfg.pop('instructions')
    cfg['components']['reference-agent']['command']=str(ref)
    cfg['components']['session-storage']['command']=str(storage)
    cfg['tools']['enabled']=[]
    cfg['event_log']['path']='a.jsonl'
    profile=root/'profile.json'; write(profile,cfg)
    def suffix(s):
        assert Path(s).is_relative_to(root)
        return '?'+urllib.parse.urlencode({'session_dir':s})
    def rows(path,sid):
        return [r for r in map(json.loads,path.read_text().splitlines()) if r['session_id']==sid] if path.exists() else []
    with h['instance'](root,cli,'app',profile) as (ask,sub,proc):
        def fresh(k):
            return ask('POST','/new-session',{'id':k})['output']['session_dir']
        def read(session):
            return ask('GET','/context'+suffix(session))
        def send(s,tag):
            reply=ask('POST','/request'+suffix(s),{'type':'send','id':tag,'text':'hello fixture '+tag})
            assert reply['ok'],reply
            av=ask('GET','/analysis'+suffix(s))
            assert av['selected']['task']['text']=='hello fixture '+tag and not av['selected']['error']
            return av['selected']['turn_id']
        def switch(sess,mut):
            with sub('/events'+suffix(sess)) as reload:
                mut(); write(profile,cfg); return reload()
        old=fresh('first')
        t1=send(old,'old-first'); before=read(old); sid=before['session_id']
        def check_visible(view,tid):
            assert view['latest_context']['turn_id']==tid,view
        check_visible(before,t1)
        # Changing a permitted unrelated profile setting keeps path A.
        e1=switch(old,lambda:cfg['runtime'].__setitem__('workflow_timeout_ms',31000))
        t2=send(old,'same-path'); same=read(old); check_visible(same,t2)
        e2=switch(old,lambda:cfg['event_log'].__setitem__('path','b.jsonl'))
        t3=send(old,'after-rotation'); changed=read(old)
        t3a=rows(root/'a.jsonl',sid)
        assert any(x['turn_id']==t3 and 'ContextBuilt' in x['event'] for x in t3a),t3a[-3:]
        assert not rows(root/'b.jsonl',sid)
        assert changed['session_id']==sid
        if fixed: check_visible(changed,t3)
        else: assert changed.get('latest_context') is None,changed
        younger=fresh('new')
        t4=send(younger,'new-path'); younger_view=read(younger); check_visible(younger_view,t4)
        new_id=younger_view['session_id']; assert new_id!=sid
        assert any(x['turn_id']==t4 and 'ContextBuilt' in x['event'] for x in rows(root/'b.jsonl',new_id))
        assert not rows(root/'a.jsonl',new_id)
        after=read(old); assert after['session_id']==sid
        if fixed: check_visible(after,t3)
        else: assert after.get('latest_context') is None,after
        e3=switch(old,lambda:cfg['event_log'].__setitem__('path','a.jsonl'))
        restored=read(old); check_visible(restored,t3)
        assert (e1,e2,e3)==([0,1],[1,2],[2,3])
        assert proc.poll() is None
    result={'core_tree':receipt['tree'],'cli_sha256':receipt['elf_sha256'],'core_upstream':receipt['core_commit'],
            'expect':a.expect,'epochs':[0,1,2,3],'same_session_three_turns':True,'unrelated_edit_preserved_trace':True,
            'old_turn_written_to_original_log':True,'old_turn_missing_from_context_after_rotation':not fixed,
            'fresh_session_context_uses_new_log':True,'old_session_still_missing_after_fresh_write':not fixed,
            'old_turn_visible_after_path_restored_without_new_turn':True,'analysis_selected_four_matching_completed_turns':True,
            'sessions':2,'completed_synthetic_turns':4,'shutdown':True}
    (root/'result.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result))
if __name__=='__main__': main()

"""Offline history proof against independently decoded pinned synthetic source rows."""
import argparse, hashlib, importlib.util, json, os, subprocess, sys
from pathlib import Path
def sha(p):
    with p.open('rb') as f: return hashlib.file_digest(f, 'sha256').hexdigest()
def main():
    args=argparse.ArgumentParser()
    for k in ('run','archive','worker','manifest','verifier'): args.add_argument('--'+k,type=Path,required=True)
    a=args.parse_args()
    dirs=[a.run,a.archive]
    assert all(p==p.resolve() for p in dirs)
    assert not a.run.exists() and not a.run.is_relative_to(a.archive) and not a.archive.is_relative_to(a.run)
    assert sha(a.verifier)=='04ddd68dbf9f8c43649749bc32526339e92dd9ba553418979e6e7c9fc97f198f'
    assert sha(a.worker)=='0e7f508f3695a9c76d10da707ffa7d3520aa563910214ec09d8fbe4fae029686'
    spec=importlib.util.spec_from_file_location('verify_05e',a.verifier)
    v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)
    a.run.mkdir(mode=0o700)
    local=(a.run/'home',a.run/'tmp',a.run/'cache',a.run/'config',a.run/'data',a.run/'state')
    for p in local:p.mkdir(mode=0o700)
    env={'PATH':'/usr/bin','HOME':str(local[0]),'TMPDIR':str(local[1])}
    env.update({f'XDG_{k}_HOME':str(p) for k,p in zip(('CACHE','CONFIG','DATA','STATE'),local[2:])})
    envv=['/usr/bin/env',*[f'{k}={val}' for k,val in env.items()]]
    pre=['bwrap','--die-with-parent','--ro-bind','/','/','--dev','/dev','--proc','/proc',
         '--bind',str(a.run),str(a.run),'--chdir',str(a.run),'--clearenv']
    def run(args):
        return subprocess.run(args,capture_output=True,text=True,timeout=20)
    setup=run(pre+['--','/usr/bin/python3','-B',str(a.verifier),'prepare','--source',str(a.archive),'--case',str(a.run/'copies')])
    assert setup.returncode==0,setup.stderr
    results=[]
    for b in ('jsonl','sqlite'):
        src,source_rows,_=v.historical(a.archive,b)
        def hash_canonical(p): return [sha(x) for x in v.paths(p,b)]
        source_hash=hash_canonical(src)
        path=next((a.run/'copies'/f'http-{b}').rglob('session.json')).parent
        before=hash_canonical(path)
        stage=a.run/f'{b}-history-preview.json'
        stage_command=pre+['--',*envv,str(a.manifest),b,str(a.worker),str(path),'--stage-history-preview',str(stage)]
        producer=run(stage_command)
        assert producer.returncode==0,producer.stderr
        staged_sha=sha(stage)
        overwrite=run(stage_command)
        assert overwrite.returncode!=0 and not overwrite.stdout and sha(stage)==staged_sha
        expected=[]
        for _,kind,payload,envelope in source_rows:
            if kind!='history_mutated': continue
            row={f:envelope[f] for f in ('session_id','record_id','session_seq','timestamp_ms','execution_id','thread_id','turn_id')}
            row.update({f:payload[f] for f in ('previous_revision','new_revision','mutation','messages')})
            expected.append(row)
        emitted=json.loads(stage.read_bytes())
        assert emitted['facts']==expected,(emitted['facts'],expected)
        assert len(expected)==4
        # The cold reader sees only a copy of the staged file and its own executable.
        def cold(input):
            return run(['bwrap','--die-with-parent','--ro-bind','/usr','/usr',
                   '--symlink','usr/lib','/lib','--symlink','usr/lib64','/lib64',
                   '--symlink','usr/bin','/bin','--proc','/proc','--dev','/dev','--tmpfs','/tmp',
                   '--ro-bind',str(a.manifest),'/run/bin','--ro-bind',str(input),'/run/archive.json',
                   '--clearenv','--','/run/bin','read-history-preview','/run/archive.json'])
        reader=cold(stage)
        assert reader.returncode==0,reader.stderr
        baseline=json.loads(producer.stdout); recovered=json.loads(reader.stdout)
        assert recovered['ordered_history_sha256']==baseline['ordered_history_sha256']
        assert recovered['history_messages']==4 and recovered['history_revision']==4 and recovered['fact_count']==4
        assert recovered['complete_session'] is False
        cases={}
        for kind in ('truncated','missing_final_fact','unexpected_version','duplicate_source_record'):
            changed=a.run/f'{b}-{kind}.json'
            record=json.loads(stage.read_bytes())
            if kind=='truncated': changed.write_bytes(stage.read_bytes()[:-3])
            else:
                if kind=='missing_final_fact':record['facts'].pop()
                elif kind=='unexpected_version':record['history_projection_version']=99
                elif kind=='duplicate_source_record':record['facts'][1]['record_id']=record['facts'][0]['record_id']
                changed.write_text(json.dumps(record))
            negative=cold(changed)
            assert negative.returncode!=0 and not negative.stdout.strip(),(kind,negative.stdout,negative.stderr)
            cases[kind]=negative.returncode
        assert hash_canonical(src)==source_hash and hash_canonical(path)==before
        row={'backend':b,'history_record_id_payload_match':True,'source_and_copy_unchanged':True,
             'cold_without_storage_or_source':True,'overwrite_rejected':True,'history_messages':4,'history_revision':4,
             'history_fact_count':4,'stage_sha256':staged_sha,'negative_reader_exits':cases,'complete_session':False}
        results.append(row);print(json.dumps(row),flush=True)
    (a.run/'results.json').write_text(json.dumps(results,indent=2)+'\n')
if __name__=='__main__':main()

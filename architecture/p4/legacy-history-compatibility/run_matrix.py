"""Exercise verified staged schema21 copies through real localhost HTTP; canonical archive is read-only."""
import argparse, hashlib, importlib.util, json, os, shutil, sqlite3, sys
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
def load_module(name,p):
    s = importlib.util.spec_from_file_location(name,p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
def digest(path):
    with path.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def require(x,msg):
    if not x: raise RuntimeError(msg)
def counts(trace):
    return trace.read_text().splitlines() if trace.exists() else []
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ('suite','gate','verifier','matrix','archive','core','cli','reference','storage'):
        ap.add_argument('--'+k,type=Path,required=True)
    ap.add_argument('--cli-sha',required=True)
    a=ap.parse_args()
    suite=a.suite.resolve(); archive=a.archive.resolve()
    require(not (suite.is_relative_to(archive) or archive.is_relative_to(suite)), 'overlap')
    gate=load_module('legacy_gate',a.gate)
    gate.pin(a.verifier,gate.VERIFIER)
    oracle=load_module('oracle',a.verifier)
    fs=(archive,*(oracle.shape(archive,b)[1] for b in gate.SCHEMAS))
    require(all(os.statvfs(p).f_flag & os.ST_RDONLY for p in fs),'old archive must be read-only')
    require(a.matrix.resolve().is_relative_to(suite),'matrix outside output')
    old_journal=oracle.journal
    def canonic(s,b):
        if b != 'sqlite' or not s.is_relative_to(a.matrix):
            return old_journal(s,b)
        f=oracle.checked_file(oracle.paths(s,b)[0])
        require(not f.with_name(f.name+'-journal').exists(),'unexpected rollback journal in staged WAL database')
        # The HTTP process has exited by this point. Read committed WAL frames rather than silently
        # dropping them with SQLite immutable=1. Keep the original archive on its strict oracle.
        with closing(sqlite3.connect(f.as_uri()+'?mode=ro',uri=True)) as db:
            require(db.execute('PRAGMA quick_check').fetchall()==[('ok',)],'staged SQLite integrity')
            require(db.execute('SELECT * FROM journal_identity').fetchall()==[(1,21,oracle.PINS[b][1])],'staged identity')
            rows=[]
            for seq,rid,raw in db.execute('SELECT sequence,record_id,payload FROM journal ORDER BY sequence'):
                row=json.loads(raw)
                require((seq,rid)==(row['session_seq'],row['record_id']),'staged row disagreement')
                rows.append((raw,row['entry']['kind'],row['entry']['payload'],row))
            return rows
    oracle.journal=canonic
    assert os.access(a.cli,os.X_OK)
    pins={
        'cli':gate.pin(a.cli,a.cli_sha),
        'reference':gate.pin(a.reference,'bcf0b16a2b63cc3c3649d9edb67bbca4940ff551437562013cd3d608c526545f'),
        'storage':gate.pin(a.storage,'0e7f508f3695a9c76d10da707ffa7d3520aa563910214ec09d8fbe4fae029686'),
    }
    # Test-only copy of the model fixture; unchanged worker runtime is pinned separately.
    rel=Path('crates/proteus-core/tests/fixtures/process_model.py')
    origin=(a.core/rel).resolve()
    pins['stock_model']=gate.pin(origin,'859917bc6afdbb25fd3eea3d57f31cb53d42a0ced0f89b6e8c7cbc48b68f25d7')
    models=suite/'trace-model'
    model=models/rel
    model.parent.mkdir(parents=True)
    runtime=Path('examples/modules/component_runtime.py')
    (models/runtime).parent.mkdir(parents=True)
    pins['model_runtime']=gate.pin(a.core/runtime,gate.ADAPTER)
    shutil.copyfile(a.core/runtime,models/runtime)
    old=origin.read_text()
    marker='    config = settings[context.export["module_id"]]\n'
    require(old.count(marker)==1,'unexpected fixture source')
    model.write_text(old.replace(marker,marker+'''    if "entry_capture" in config:
        with Path(config["entry_capture"]).open("a") as file:
            file.write(method + "\\n")
'''))
    pins['traced_model']=digest(model)
    args=SimpleNamespace(cli=a.cli,require_destination=False)
    summary=[]
    for mode,nc in [('without-cache',0),('with-cache',8)]:
        case=a.matrix/mode
        for p in json.loads((case/'plan.json').read_bytes()):
            b=p['backend']; root=case/f'http-{b}'
            target=Path(p['directory'])
            require(target.resolve()==target and target.is_relative_to(root/'sessions'),'bad destination')
            before_src=[digest(q) for q in oracle.paths(oracle.historical(archive,b)[0],b)]
            # Make app inputs and output paths explicit. No credential environment is inherited.
            path=root/'config.json'
            config=json.loads(path.read_bytes())
            for key,f in [('workflow',a.reference),('storage',a.storage)]:
                config['components'][key]['command']=str(f.resolve())
            config['components']['vision'].update(command=sys.executable,args=['-B',str(model)])
            log=root/'evidence/entry-method.txt'
            config['module_config']['model']['vision']['entry_capture']=str(log)
            require(config['tools']=={'enabled':[]} and config['agent_control']=={'surface':'none'}, 'unexpected tools/surface')
            require(str(archive) not in json.dumps(config),'archive reference in launch config')
            path.write_text(json.dumps(config,indent=2)+'\n')
            require(len(list(target.glob('.storage-cache-*.json')))==nc,'unexpected initial cache files')
            checkpoints={}
            orig=oracle.one
            def check_read(s,b2,c,phase,*other):
                methods=counts(log)
                streams=methods.count('stream')
                require(streams=={'after-read':0,'after-turn':1}[phase], 'unexpected stream entry count')
                checkpoints[phase]={'stream_entries':streams,'method_entries':{m:methods.count(m) for m in sorted(set(methods))}}
                if b2=='sqlite':
                    wal=target/'journal.sqlite-wal'
                    wal_size=oracle.checked_file(wal).stat().st_size if wal.exists() else 0
                    checkpoints[phase]['wal_bytes']=wal_size
                    if phase=='after-read': require(wal_size==0,'read-only history left WAL frames')
                return orig(s,b2,c,phase,*other)
            oracle.one=check_read
            finding={'backend':b,'initial_cache_files':nc}
            try:
                gate.run_backend(args,oracle,archive,case,p)
                finding.update(status='verified',read=checkpoints['after-read'],resume=checkpoints['after-turn'],
                    relocation=json.loads((root/'evidence/relocation.json').read_bytes()))
            except (Exception, KeyboardInterrupt) as ex:
                finding.update(status='blocked_or_failed',kind=type(ex).__name__,reason=str(ex),phases=checkpoints)
                if isinstance(ex,KeyboardInterrupt): raise
            finally:
                oracle.one=orig
            require(before_src==[digest(q) for q in oracle.paths(oracle.historical(archive,b)[0],b)],'canonical archive changed')
            finding['archive_unchanged']=True
            summary.append(finding)
            print(json.dumps(finding,ensure_ascii=False),flush=True)
    gate.dump(suite/'result.json',dict(binary_pins=pins,cases=summary,verified=sum(f['status']=='verified' for f in summary)))
    return int(any(f['status']!='verified' for f in summary))
if __name__=='__main__': sys.exit(main())

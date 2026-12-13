"""Stage a narrow history fixture from an existing Core checkout, or compare four serial test transcripts.
No repository writes. Use an empty destination in a scratch tree.
"""
import hashlib
import re
import sys
from pathlib import Path
def sha(data):return hashlib.sha256(data).hexdigest()
keep=('mod.rs history.rs pending.rs mailbox.rs tool_host.rs model_options.rs '
      'collaboration/mod.rs collaboration/control.rs collaboration/message.rs collaboration/spec.rs collaboration/tests.rs collaboration/tests/wait.rs '
      'process/mod.rs process/pool.rs process/reservation.rs process/messaging.rs process/outcome.rs process/config.rs process/turn.rs process/run_turn.rs process/tests.rs').split()
def stage(root,dest):
    repo=Path(root)/'crates/proteus-core'
    out=Path(dest)
    out.mkdir(parents=True,exist_ok=False)
    lab=Path(__file__).parent
    def put(name,data):
        path=out/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(data)
    for rel in keep:
        put('core/agent_control/'+rel,(repo/'src/core/agent_control'/rel).read_bytes())
    put('core/collaboration.rs',(repo/'tests/process_agent_pool/collaboration.rs').read_bytes())
    prelude=b''.join((repo/'src/core/config.rs').read_bytes().splitlines(keepends=True)[120:254])
    assert sha(prelude)=='b5c42d1085482904af8534519032b9dd73a198be83221b2dcc30887864250678'
    put('core/config_slice.rs',prelude)
    for target,src in [('lib.rs','lib.rs'),('core/mod.rs','core.rs'),('core/probes.rs','probes.rs'),
        ('core/agent_control/task.rs','task.rs'),('core/agent_control/coordination.rs','coordination.rs'),
        ('core/agent_control/process/child.rs','child.rs'),('core/agent_control/process/detached.rs','detached.rs'),
        ('core/agent_control/process/model_selection.rs','model_selection.rs')]:
        put(target,(lab/src).read_bytes())
    for empty in ('workspace.rs','process/output.rs'):put('core/agent_control/'+empty,b'')
    for path in sorted(out.rglob('*.rs')):
        print(sha(path.read_bytes()),str(path.relative_to(out)))
def compare(inputs):
    assert len(inputs)==4
    rows=[]
    for item in inputs:
        data=Path(item).read_bytes().replace(b'\r\n',b'\n')
        assert data.count(b'47 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;')==1
        # Ignore timestamps and cargo's build log, not the observed names or outcomes.
        starts=data.index(b'running 47 tests\n')
        raw=data[starts:].split(b'; finished in')[0]+b'\n'
        names=re.findall(rb'^test (core::\S+) \.\.\. (?:ARCH49 [^\n]*\n)?ok$',raw,re.M)
        assert len(set(names))==len(names)==47
        traces=re.findall(rb'ARCH49 ([^\n]*)',raw)
        assert len(traces)==5
        text=b'\n'.join(traces)+b'\n'
        print(Path(item).name, 'tests=47',len(raw),sha(raw),'traces=5',len(text),sha(text))
        rows.append((raw,text))
    assert all(r==rows[0] for r in rows[1:])
    print('All four test transcripts and event summaries agree after timing normalization.')
if __name__=='__main__':
    if sys.argv[1]=='compare':compare(sys.argv[2:])
    else:stage(*sys.argv[1:])

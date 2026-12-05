#!/usr/bin/env python3
"""Linux private lab. Signal only the sealed CLI through pidfd after physical H2 and before genuine ACK.
This witnesses kernel SIGINT delivery, not the exact instruction where Tokio polled its cancellation token.
"""
import argparse, json, os, select, shutil, signal, subprocess, sys, tempfile, time
from pathlib import Path
from process_gate import (Driver, Inotify, TYPED, bridge, calls, canonical, durable_snapshot, filehash,
                          need, only_host, physical, private, ro_result, sha, snapshot)
HOST='e188e7918b03fbfbec3cc2a0e115cb3a217eef539f513fa16d4c5298e3892382'
STORE='3414445092caf2b7fa4e9d273628dde8670449255970f34fe44db4c2b4aed5fb'

def wire(args, control, lose):
    ctl=Path(control)
    class PauseAck:
        def __init__(self):
            self.buffer=self
            self.raw=sys.stdout.buffer
        def write(self, frame):
            result=json.loads(frame).get('result',{})
            if result.get('sequence')==2 and not (ctl/'H2-before-ACK').exists():
                trace=Path(args[1])
                events=[json.loads(x)['t'] for x in trace.read_text().splitlines()]
                need(events[-1:] == ['physical_H2'],'hold applied to wrong ACK')
                (ctl/'received-ack').write_bytes(frame)
                (ctl/'H2-before-ACK').touch(exist_ok=False)
                deadline=time.monotonic()+1.8
                while not (ctl/'release').exists():
                    need(time.monotonic()<deadline,'no explicit release before transport timeout')
                    time.sleep(.001)
                (ctl/'released').touch(exist_ok=False)
                if lose:raise SystemExit(0)
            return self.raw.write(frame)
        def flush(self):self.raw.flush()
    previous=sys.stdout
    sys.stdout=PauseAck()
    try:bridge(*args)
    finally:sys.stdout=previous

def status(path):
    return {k:int(v.strip(),16) for k,v in (x.split(':',1) for x in path.read_text().splitlines() if ':' in x)
            if k in ('SigCgt','SigIgn','SigPnd','ShdPnd','SigBlk')}

def case(root,host,store,fmt,lose):
    base=private(root/(fmt+('-drop' if lose else '-pass')))
    watch=private(base/'watch'); cli=watch/'host';shutil.copyfile(host,cli);cli.chmod(0o700)
    need(filehash(cli)==HOST,'host witness seal')
    d=Driver(cli,store,watch,base)
    trace=base/'trace'; ctl=private(base/'control')
    shim=base/'store-shim'; args=tuple(map(str,(store,trace,d.root,watch,fmt)))+(None,)
    shim.write_text('#!'+sys.executable+'\nimport sys\nsys.dont_write_bytecode=True\nsys.path.insert(0,'+
                    repr(str(Path(__file__).resolve().parent))+')\nfrom post_h2_sigint import wire\nwire(*'+repr((args,str(ctl),lose))+')\n')
    shim.chmod(0o700)
    cmd=[str(cli),'--root',str(d.root),'--store-worker',str(shim),'--store-format',fmt,
         'run','--source','dual-fixture','--event','same','--implementation','fold','--values=5,-4,10,0']
    env={k:str(d.home) for k in ('HOME','TMPDIR','XDG_STATE_HOME','XDG_CACHE_HOME','XDG_CONFIG_HOME','XDG_DATA_HOME')}
    monitor=Inotify(watch)
    p=None; fd=None
    try:
        p=subprocess.Popen(cmd,cwd=d.home,env=dict(env,PATH=os.defpath,LANG='C'),stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
        fd=os.pidfd_open(p.pid)
        end=time.monotonic()+5
        while not (ctl/'H2-before-ACK').exists():
            need(time.monotonic()<end and p.poll() is None,'host ended or no confirmed H2 hold')
            time.sleep(.001)
        rows=physical(d.root,fmt)
        need([r[0] for r in rows]==[1,2] and rows[1][2]['fact']['candidate']==TYPED,'H2 missing at held boundary')
        observed=monitor.drain()
        need(observed==['host','admitted','host','terminal'],f'unexpected dispatch {observed!r}')
        statusfile=Path(f'/proc/{p.pid}/status'); mask=1<<(signal.SIGINT-1)
        s=status(statusfile)
        need(s['SigCgt']&mask and not s['SigIgn']&mask and not (s['SigPnd']|s['ShdPnd'])&mask,
             'SIGINT not caught or was already pending')
        need(not select.select([p.stdout],[],[],0)[0],'unexpected pre-ACK output')
        t_send=time.monotonic_ns()
        signal.pidfd_send_signal(fd,signal.SIGINT)
        end=time.monotonic()+.45
        while True:
            states=[status(f) for f in Path(f'/proc/{p.pid}/task').glob('*/status')]
            need(bool(states) and p.poll() is None,'host did not survive scoped SIGINT')
            if all((q['SigCgt'] & mask) and not ((q['SigPnd']|q['ShdPnd']|q['SigIgn']) & mask) for q in states):break
            need(time.monotonic()<end,'SIGINT stayed pending')
            time.sleep(.001)
        t_dequeued=time.monotonic_ns()
        # Give the unrelated Tokio signal task scheduling room while the verified ACK physically remains held.
        time.sleep(.04)
        need(not (ctl/'released').exists() and not select.select([p.stdout],[],[],0)[0] and p.poll() is None,
             'host or captured ACK escaped before release')
        t_release=time.monotonic_ns()
        (ctl/'release').touch(exist_ok=False)
        out,err=p.communicate(timeout=7)
        need(p.returncode==0 and not err and (ctl/'released').is_file(),'host did not return committed result')
        need(monitor.drain()==[],'post-H2 recompute')
    finally:
        if p is not None and p.poll() is None:
            os.killpg(p.pid,signal.SIGKILL);p.communicate(timeout=3)
        if fd is not None:os.close(fd)
        monitor.close()
    e=[json.loads(x) for x in trace.read_text().splitlines()]
    need(not any(x['t']=='gate_failure' for x in e),'bridge failure')
    expected=[('create_new','initialize'),('create_new','append_accepted')]
    if lose:expected += [('open_existing','initialize'),('open_existing','accepted')]
    need(calls(e)==expected,'unexpected storage writes or reconciliation calls')
    result=json.loads(out)
    raw=json.loads((ctl/'received-ack').read_bytes())['result']
    need(result['receipt']==raw and raw['accepted']==TYPED and raw['sequence']==2,'not the exact genuine H2 receipt')
    need(result['execution_id']==rows[1][2]['execution_id'],'receipt identity conflict')
    before=durable_snapshot(snapshot(d.root),fmt)
    for verb in ('show','run'):
        cold,ev,opens=d.cli(fmt,verb=verb,imp='sorted')
        only_host(opens);ro_result(ev,'verified_accepted')
        need(cold==out and durable_snapshot(snapshot(d.root),fmt)==before and physical(d.root,fmt)==rows,
             'cold '+verb+' changed the receipt or authoritative state')
    return {'method':'pidfd SIGINT to CLI only; caught/not ignored, no outstanding SIGINT on all surviving threads before ACK release',
            'physical_rows_before_signal':[1,2], 'ack':'dropped' if lose else 'released','hold_after_kernel_dequeue_ms':round((t_release-t_dequeued)/1e6,1),
            'pre_release_elapsed_ms':round((t_release-t_send)/1e6,1),'direct_exit':p.returncode,'original_receipt_sha256':sha(canonical(raw)),
            'stdout_sha256':sha(out),'compute_self_execs':[1,0,0],'show_duplicate_identical':True,'reconciliation':lose}

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--host',required=True,type=Path);parser.add_argument('--store',required=True,type=Path)
    parser.add_argument("--host-sha",default=HOST);parser.add_argument("--store-sha",default=STORE)
    a=parser.parse_args(); a.host=a.host.resolve(strict=True); a.store=a.store.resolve(strict=True)
    need(filehash(a.host)==a.host_sha and filehash(a.store)==a.store_sha,'binary seals before')
    data={}
    with tempfile.TemporaryDirectory(prefix='proteus-private-post-h2-') as t:
        for fmt in ('jsonl-execution-log','sqlite-execution-log'):
            for lose in (False,True):data[f'{fmt}/'+('lost' if lose else 'ok')]=case(Path(t),a.host,a.store,fmt,lose)
    need(filehash(a.host)==a.host_sha and filehash(a.store)==a.store_sha,'binary seals after')
    print(json.dumps({'host_sha256':a.host_sha,'store_sha256':a.store_sha,'cases':data},indent=2,sort_keys=True))
if __name__=='__main__':main()

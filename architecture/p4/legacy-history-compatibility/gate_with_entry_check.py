"""Read archived, synthetic 05e chats with a newer, explicitly pinned HTTP Core. Preflight never starts a binary or opens a socket."""
import argparse, hashlib, importlib.util, json, os, secrets, select, signal, subprocess, sys
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler

SCHEMAS = {'jsonl': '39ed6d3de4799ec6ecfee25e130c5f6da4ec920a3accaaab5d84bf98c061dc87',
           'sqlite': '4e9ea7db3b692383391aedd7456b91ee93fe9abf41d793d48be3f43c8e7a3a88'}
VERIFIER = '04ddd68dbf9f8c43649749bc32526339e92dd9ba553418979e6e7c9fc97f198f'
MODEL = '211518cc229b75ad69988ff80b2b85ded51c362e92bbfcf7ec6ae08f962f4e97'
ADAPTER = '1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048'

def need(ok, reason):
    if not ok: raise ValueError(reason)
def pin(path, expected):
    with Path(path).open('rb') as f: got = hashlib.file_digest(f,'sha256').hexdigest()
    need(got == expected, 'digest mismatch: '+Path(path).name)
    return got
def dump(path, value):
    with path.open('x') as f: json.dump(value, f, indent=2, ensure_ascii=False); f.write('\n')
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args): raise ValueError('unexpected HTTP redirect')
def preflight(args, g):
    src, case = args.archive.resolve(), args.case.absolute()
    need(case == case.resolve() and not case.exists() and not src.is_relative_to(case) and not case.is_relative_to(src),
         'a fresh case outside archive is mandatory')
    g.pinned(src/'v21-schema-sidecar.json','e217fc8fc6260d857b03a4805852fff29ccfd4ac1cbfb5d3288d461c60829fa0')
    g.pinned(src/'png-http-receipt.json','dc272e01a368cf4f0b275984daa0723b3de6273eac7e87095f23c86d312984f6')
    for b in SCHEMAS:
        g.historical(src,b); pin(src/f'http-{b}'/'config.json',SCHEMAS[b])
    case.mkdir(mode=0o700)
    reports = {}; plans = []
    for b in SCHEMAS:
        reports[b] = g.one(src,b,case,'prepare')
        rel, ws, sid = g.shape(src,b)
        root = case/f'http-{b}'
        profiles = [root/p for p in ('project','home','xdg','configdir','cache','data','state','tmp','evidence')]
        for p in profiles: p.mkdir(mode=0o700)
        t = json.loads((src/f'http-{b}'/'config.json').read_bytes()) # pinned exemplar; NEVER executed directly
        w, s, v = (t['components'][k] for k in ('workflow','storage','vision'))
        w['command'] = str(args.reference.resolve()) if args.reference else '<REFERENCE>'
        s['command'] = str(args.storage.resolve()) if args.storage else '<STORAGE>'
        model = str(args.model_source.resolve()/'crates/proteus-core/tests/fixtures/process_model.py') if args.model_source else '<MODEL>'
        v.update(command=sys.executable,args=['-B',model])
        cap = root/'evidence/capture.jsonl'
        t['module_config']['model']['vision']['capture_path'] = str(cap)
        need(str(src) not in json.dumps(t), 'old capture/source escaped into launcher config')
        need(t['tools']=={'enabled':[]} and t['agent_control']=={'surface':'none'}, 'unexpected experiment permissions')
        dump(root/'config.json',t)
        target = root/rel
        q = '/history?'+urlencode({'session_dir':str(target)})
        plans.append(dict(backend=b,sid=sid,directory=str(target),original_workspace=str(ws),
                          read=['GET /bootstrap', 'GET '+q, 'POST /shutdown'], resume=['GET /bootstrap','POST /resume','POST /send','GET '+q,'POST /shutdown']))
    dump(case/'staging.json',reports); dump(case/'plan.json',plans)
    return src,case,plans
def run_backend(args,g,src,case,p):
    b = p['backend']; root = case/f'http-{b}'; e=root/'evidence'; target=Path(p['directory']); cap=e/'capture.jsonl'
    env = dict(PATH=os.defpath,HOME=str(root/'home'),XDG_CONFIG_HOME=str(root/'configdir'),XDG_CACHE_HOME=str(root/'cache'),
               XDG_DATA_HOME=str(root/'data'),XDG_STATE_HOME=str(root/'state'),XDG_RUNTIME_DIR=str(root/'xdg'),
               TMPDIR=str(root/'tmp'),PYTHONDONTWRITEBYTECODE='1',RUST_LOG='warn')
    http = build_opener(ProxyHandler({}), NoRedirect()); ids=[]
    for phase in ['read','resume']:
        need(not cap.exists(), 'unexpected completion before read/turn')
        token=secrets.token_hex(24)
        cmd=[str(args.cli.resolve()),'--config',str(root/'config.json'),'--cwd',str(root/'project'),'--new-session',
             'server','http','--port','0','--ready-stdout','--token',token]
        with (e/f'{phase}.stderr').open('x') as log:
            proc=subprocess.Popen(cmd,cwd=root/'project',env=env,stdout=subprocess.PIPE,stderr=log,start_new_session=True)
            try:
                need(select.select([proc.stdout],[],[],20)[0], 'readiness timeout'); ids.append(proc.pid)
                ready=json.loads(proc.stdout.readline()); u=urlsplit(ready['origin'])
                need(u.scheme=='http' and u.hostname=='127.0.0.1' and u.port and not u.username and not u.password and
                     not u.path and not u.query and not u.fragment, 'non-loopback or malformed origin')
                def fetch(name,path,data=None):
                    req=Request(f'http://127.0.0.1:{u.port}'+path, data=None if data is None else json.dumps(data).encode(),
                                headers={'Content-Type':'application/json','Authorization':'Bearer '+token})
                    with http.open(req,timeout=30) as r: obs=json.load(r)
                    dump(e/f'{phase}-{name}.json',obs)
                    return obs
                boot=fetch('bootstrap','/bootstrap')
                live=Path(boot['session_dir']).resolve()
                need(live.is_relative_to(root/'sessions') and live!=target and Path(boot['cwd']).resolve()==root/'project',
                     'target already active, or config not confined to the staged root')
                q='/history?'+urlencode({'session_dir':str(target)})
                if phase=='resume':
                    rr=fetch('resume','/resume',{'id':'compat-resume','session_dir':str(target)})
                    need(rr['ok'] is True and rr['output']['session_dir']==str(target) and rr['output']['workspace_path']==p['original_workspace'],'resume identity')
                    need(not cap.exists(), 'completion during resume')
                    trace=root/'evidence/entry-method.txt'
                    need(not trace.exists() or 'stream' not in trace.read_text().splitlines(),
                         'model stream entered before explicit send')
                    sr=fetch('send','/send',{'id':'compat-one','text':'Do you still see the PNG?','session_dir':str(target)})
                    need(sr['ok'] is True and sr['output']['text']=='Images received: 1' and
                         sr['output']['metadata']['session_id']==p['sid'], 'wrong continuation result')
                fetch('history',q)
                fetch('shutdown','/shutdown',{})
                need(proc.wait(timeout=8)==0, 'unclean shutdown')
            finally:
                if proc.poll() is None:
                    os.killpg(proc.pid,signal.SIGTERM); proc.wait(timeout=8)
        if phase=='read': need(not cap.exists(), 'read triggered completion')
        report=g.one(src,b,case,'after-read' if phase=='read' else 'after-turn',e/f'{phase}-history.json',cap)
        dump(e/f'{phase}-canonical.json',report)
        if phase=='resume':
            disposition=report['image_path_in_new_request']; dump(e/'relocation.json',dict(
                tested=True,passed=disposition=='verified_destination_file',origin=disposition))
            if args.require_destination: need(disposition=='verified_destination_file','archive reference; not a relocated attachment')
    dump(e/'processes.json',dict(pids=ids,distinct_launches=2))
def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('mode',choices=['preflight','exercise'])
    for n in ['archive','case','verifier','cli','reference','storage','model-source']:
        ap.add_argument('--'+n,type=Path,required=n in ['archive','case','verifier'])
    for n in ['cli','reference','storage']: ap.add_argument('--'+n+'-sha')
    ap.add_argument('--require-destination',action='store_true'); a=ap.parse_args()
    need(not sys.flags.optimize,'run without -O'); pin(a.verifier,VERIFIER)
    spec=importlib.util.spec_from_file_location('oracle',a.verifier); g=importlib.util.module_from_spec(spec); spec.loader.exec_module(g)
    binary={}
    if a.mode=='exercise':
        for n in ['cli','reference','storage']:
            f=getattr(a,n); need(f and getattr(a,n+'_sha') and os.access(f,os.X_OK), 'missing explicit executable + digest: '+n)
            binary[n]=pin(f,getattr(a,n+'_sha'))
        need(a.model_source, 'missing exact Core sources for fake model')
        pin(a.model_source/'crates/proteus-core/tests/fixtures/process_model.py',MODEL)
        pin(a.model_source/'examples/modules/component_runtime.py',ADAPTER)
        for b in SCHEMAS:
            ws=g.shape(a.archive.resolve(),b)[1]; oldroot=a.archive.resolve()/f'http-{b}'
            need(all(os.statvfs(x).f_flag & os.ST_RDONLY for x in (ws, oldroot, ws.parent)),
                 'mount original archive and old workspace paths read-only before exercising')
    src,case,plans=preflight(a,g)
    if a.mode=='exercise':
        dump(case/'binary-sha256.json',binary)
        for p in plans: run_backend(a,g,src,case,p)
    print(json.dumps(dict(mode=a.mode,staged_backends=len(plans),http_completed=(2 if a.mode=='exercise' else 0))))
if __name__=='__main__': main()

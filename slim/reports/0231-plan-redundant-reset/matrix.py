"""Run unmodified Plan executables and separately instrumented copies on synthetic stdin only."""
import json, subprocess as sp, itertools, hashlib
def series(first, second, a, b, always):
    out=[dict(type='hello',protocol=4,features=['preferences.visual.v1'])]
    def send(t,ctx,key,**kw):
        out.append(dict(type=t,context=ctx,session_dir=key,**kw))
    def context(ctx,k,whole=False):
        send('context',ctx,k,window_visual={'revision':1,'preferences':{'visibility':'always' if whole else 'current'}})
    def snapshot(ctx,k,mark):
        rows=[] if not mark else [{'role':'user'},{'role':'assistant','tool':{'name':'update_plan','status':'done','args':{'plan':[{'step':mark,'status':'pending'}]}}}]
        send('session_snapshot',ctx,k,entries=rows,state={})
    def render(ctx,k,surface='popup'):
        send('render',ctx,k,view='p',surface=surface)
    def move(ctx):out.append(dict(type='rehost',context=ctx,view='p'))
    def close(ctx):out.append(dict(type='close_context',context=ctx))
    def start(which,ctx,k):
        if which==0: context(ctx,k)
        if which==1: snapshot(ctx,k,None)
        if which==2: render(ctx,k)
        if which==3: send('event',ctx,k,event='session_opened')
    start(first,'one',a)
    snapshot('one',a,'A_old')
    render('one',a,'badge')
    render('one',a)
    context('two',a)
    move('two')
    start(second,'one',b)
    snapshot('one',b,'B_old')
    move('one')
    render('one',b)
    move('two')
    close('one')
    # A normal nonfatal routing error with no new context must not remove live plans.
    render('two',a,'not_a_surface')
    start(second,'other',b)
    render('other',b)
    snapshot('other',b,'B_new')
    render('other',b)
    if always:
        context('aux',b,True)
        move('aux')
        out.append(dict(type='action',view='p',action='retry_plan',sequence=6))
        move('other')
        close('aux')
    move('two')
    render('two',a)
    out.append(dict(type='close',view='p'))
    close('two');close('other')
    start(first,'again',a)
    render('again',a)
    snapshot('again',a,'A_new')
    render('again',a)
    render('again',a,'badge')
    return b''.join(json.dumps(r,separators=(',',':')).encode()+b'\n' for r in out)
def check(exe,observed):
    traces=[];lives=[];ninputs=nrows=nmarks=nfresh=0
    for first,second,(a,b),always in itertools.product(range(4),range(4),[('A','B'),(None,'B'),('A',None),('', 'B')],[False,True]):
        inp=series(first,second,a,b,always)
        r=sp.run([exe],input=inp,capture_output=True,timeout=8,check=True,cwd=exe.parent)
        diag=r.stderr.splitlines(keepends=True)
        assert [s for s in diag if not s.startswith(b'LIFE ')]==[b'extension: unknown surface\n'],diag
        ninputs+=inp.count(b'\n')
        rows=r.stdout.splitlines();nrows+=len(rows)
        markers=['A_old','B_old','B_new','A_new']
        seen=[]
        for raw in rows:
            row=json.loads(raw)
            assert row['type'] in ['badge','view'] and row['view']=='p',row
            for key in markers:
                if key.encode() in raw:
                    assert row.get('session_dir')==(a if key[0]=='A' else b),row
                    seen.append(key)
        assert set(seen)==set(markers) and seen[-1]=='A_new',(first,second,a,b,always,seen,r.stdout)
        assert seen.index('B_old')<seen.index('B_new')<len(seen)-1
        assert 'A_old' in seen[seen.index('B_new')+1:]
        assert 'B_old' not in seen[seen.index('B_new')+1:]
        assert any(json.loads(s).get('type')=='badge' for s in rows)
        if always:assert 'Повторить'.encode() in r.stdout
        traces.append(r.stdout)
        raw=b''.join(s for s in diag if s.startswith(b'LIFE '))
        if observed:
            lives.append(raw)
            life=[json.loads(l[5:]) for l in raw.splitlines()];nmarks+=len(life)
            touched=set();mapping={k:set() for k in markers}
            for ident,n,kind,scope,entries,previous in life:
                if kind=='fresh':
                    assert ident not in touched and n==0 and previous==None and not entries
                    nfresh+=1
                touched.add(ident)
                if kind=='render':
                    for k in markers:
                        if k in str(entries):mapping[k].add(ident)
            assert all(len(ids)==1 for ids in mapping.values()),mapping
            assert len(set.union(*mapping.values()))==4,mapping
            assert {row[2] for row in life}>={'closed','render','fresh'}
            if always:assert any(row[2]=='action' for row in life)
        else:assert not raw
    for name,ds in [('wire',traces),('lifetime',lives)]:
        if ds:
            data=b''.join(ds)
            print(name,len(ds),len(data),hashlib.sha256(data).hexdigest())
    print('in',ninputs,'out',nrows,'observations',nmarks,'fresh',nfresh)
    return traces,lives


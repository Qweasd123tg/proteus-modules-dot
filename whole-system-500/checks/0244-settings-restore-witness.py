"""Run exact Desktop settings archive reader over isolated synthetic fixtures."""
from collections import Counter
from contextlib import ExitStack
from pathlib import Path
from statistics import median
from unittest.mock import patch
import gzip
import hashlib
import io
import json
import os
import runpy
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import tracemalloc

HERE=Path(__file__).resolve().parent
SCENARIOS=['small','pax-global','gnu-long','empty-members','split-gzip','split-gzip-three',
 'tail-raw','tail-gzip','negative-gzip','cut-gzip','cut-tar','bad-first','bad-second',
 'checksum','missing-manifest','bad-manifest','bad-roots','file-list-diverges','duplicate-manifest',
 'duplicate-member','absolute-presentation','parent-name','folder','symbolic','hardlink','unknown-type',
 'declared-oversize','member-cap','exact-cap','total-cap']
file1='files/agent/configs/docs/alpha.txt'
file2='files/desktop/desktop/bravo.txt'
file3='files/agent/configs/docs/charlie.txt'
BASE={file1:b'first',file2:b'',file3:b'third'}

def manifest(files, root='/synthetic/source'):
    docs={'schema':1,'home':root,'roots':{'agent':root+'/.config/Proteus-harness','desktop':root+'/.config/dev.proteus.native'},
          'files':{name:hashlib.sha256(contents).hexdigest() for name,contents in files.items()}}
    return json.dumps(docs,ensure_ascii=True).encode()

def member(name,data=b'',*,typ=None,link=None,size=None):
    entry=tarfile.TarInfo(name)
    if typ is not None: entry.type=typ
    if link is not None: entry.linkname=link
    entry.size=len(data) if size is None else size
    return (entry,data)

def raw_archive(entries, fmt=tarfile.PAX_FORMAT, ph=None):
    destination=io.BytesIO()
    with tarfile.open(fileobj=destination,mode='w',format=fmt,pax_headers=ph) as tar:
        for entry,data in entries:
            tar.addfile(entry,io.BytesIO(data) if entry.isfile() else None)
    return destination.getvalue()

def compressed(data):
    return gzip.compress(data,mtime=0)

def scenarios(root):
    target=root/'settings.tar.gz'
    p='files/agent/configs/docs/'+'юникод'*21+'-plain'
    g='files/desktop/desktop/'+'gnu'*55+'-text'
    z={**BASE,p:b'4',g:b'5'}
    def get(a,manifest_data=None,**kw):
        return raw_archive([*(member(p,x) for p,x in a.items()),
          member('manifest.json',manifest(a) if manifest_data is None else manifest_data)],**kw)
    plain=get(BASE)
    first=plain[:1200];rest=plain[1200:]
    multi=(128,3900)
    result={
      'small':compressed(plain),
      'pax-global':compressed(get(z,ph={'comment':'synthetic ubiquitous PAX metadata'})),
      'gnu-long':compressed(get({**BASE,g:b'long'},fmt=tarfile.GNU_FORMAT)),
      'empty-members':compressed(get({f'files/agent/configs/docs/empty-{i}':b'' for i in range(30)})),
      'split-gzip':compressed(first)+compressed(rest),
      'split-gzip-three':b''.join(map(compressed,[plain[:multi[0]],plain[multi[0]:multi[1]],plain[multi[1]:]])),
      'tail-raw':compressed(plain)+b'synthetic inert trailing bytes',
      'tail-gzip':compressed(plain)+compressed(b'data after the ordered tar record'),
      'negative-gzip':b'not an archive',
      'cut-gzip':compressed(plain)[:70],
      'cut-tar':compressed(plain[:513]),
      'bad-first':compressed(b'?' + plain[1:]),
      'bad-second':compressed(plain[:1024]+b'?' + plain[1025:]),
      'checksum':compressed(get(BASE,manifest({**BASE,file2:b'not equal'}))),
      'missing-manifest':compressed(raw_archive([member(file1,BASE[file1])])),
      'bad-manifest':compressed(get(BASE,b'not json')),
      'bad-roots':compressed(get(BASE,b'{"schema":1,"roots":{"agent":"/local"}}')),
      'file-list-diverges':compressed(get(BASE,manifest({file1:BASE[file1]}))),
      'duplicate-manifest':compressed(raw_archive([member('manifest.json',manifest({})),member('manifest.json',manifest({}))])),
      'duplicate-member':compressed(raw_archive([member(file1,b'one'),member(file1,b'two')])),
      'absolute-presentation':compressed(raw_archive([member('/synthetic/inert-name.txt',b'no extraction')])),
      'parent-name':compressed(raw_archive([member('files/agent/configs/../ambiguous.txt',b'no extraction')])),
      'folder':compressed(raw_archive([member('files/agent/configs/docs',typ=tarfile.DIRTYPE)])),
      'symbolic':compressed(raw_archive([member(file1,b'fixture'),member(file2,typ=tarfile.SYMTYPE,link=file1)])),
      'hardlink':compressed(raw_archive([member(file1,b'fixture'),member(file2,typ=tarfile.LNKTYPE,link=file1)])),
      'unknown-type':compressed(raw_archive([member(file1,typ=b'Z')])),
      'declared-oversize':compressed(member(file1,size=16*1024*1024+1)[0].tobuf() + bytes(1024)),
      'member-cap':compressed(plain), 'exact-cap':compressed(plain), 'total-cap':compressed(plain),
    }
    assert list(result)==SCENARIOS
    limits={'member-cap':{'MAX_FILE':len(manifest(BASE))-1},
            'exact-cap':{'MAX_FILE':len(manifest(BASE)),'MAX_TOTAL':len(manifest(BASE))+sum(map(len,BASE.values()))},
            'total-cap':{'MAX_TOTAL':len(manifest(BASE))+sum(map(len,BASE.values()))-1}}
    for name,body in result.items():
        target.write_bytes(body)
        yield name,target,limits.get(name,{})

def outcome(read,path,limits={}):
    try:
        with patch.dict(read.__globals__, limits):
            output=read(path)
    except Exception as error:
        return ('error',type(error).__name__,str(error))
    doc,files=output
    # Compare full sorted-vs-insertion-order representation, not dict equality.
    return ('success',tuple(doc),doc,tuple(files.items()))

def trace(read,path,limits):
    calls=[];peak=[0]
    def hooked(method,label):
        def wrapped(self,*args,**kwargs):
            simple=tuple(a.name if isinstance(a,tarfile.TarInfo) else a for a in args)
            calls.append((label,'call',simple))
            try: result=method(self,*args,**kwargs)
            except Exception as e:
                calls.append((label,'error',type(e).__name__))
                raise
            if label=='tar.next':
                peak[0]=max(peak[0], len(self.members))  # witness only; not production
            r=result.name if isinstance(result,tarfile.TarInfo) else len(result) if isinstance(result,bytes) else result if isinstance(result,(int,type(None))) else type(result).__name__
            calls.append((label,'return',r))
            return result
        return wrapped
    with ExitStack() as st:
        for prefix,owner,methods in (('tar',tarfile.TarFile,('next','extractfile')),
                     ('member',tarfile.ExFileObject,('read',)),('gzip',gzip.GzipFile,('read','seek'))):
            for method in methods:
                label=f'{prefix}.{method}'
                st.enter_context(patch.object(owner,method,hooked(getattr(owner,method),label)))
        result=outcome(read,path,limits)
    return result,calls,peak[0]

def cli_mode(pair,archive,outcome):
    # Fixed paths across a pair, explicit temporary --home, no actual launch, no account.
    d=archive.parent
    home=d/'restored-profile'
    def invoke(side,use_preview):
        env={**os.environ,'HOME':str(home),'TZ':'UTC','PYTHONDONTWRITEBYTECODE':'1'}
        args=[sys.executable,'-B',pair[side][0],'restore',str(archive),'--home',str(home)]
        cmd=subprocess.run(args+(['--dry-run'] if use_preview else []),env=env,timeout=30,capture_output=True)
        # In a successful write the final line contains a real backup timestamp.
        if not use_preview and cmd.returncode==0:
            assert cmd.stdout.splitlines()[0]==b'Restored 3 settings files'
            assert cmd.stdout.splitlines()[1].startswith(b'Previous files backed up at ')
            payload=tuple(sorted((str(p.relative_to(home)),p.read_bytes()) for p in home.joinpath('.config').rglob('*') if p.is_file()))
            backup,=home.joinpath('.local/state/Proteus-settings-backups').iterdir()
            records=json.loads(backup.joinpath('manifest.json').read_text())
            assert records=={}
            shutil.rmtree(home)
            return cmd.returncode,cmd.stdout.splitlines()[0],cmd.stderr,payload
        assert not home.exists()
        return cmd.returncode,cmd.stdout,cmd.stderr
    a,b=[invoke(k,True) for k in pair]
    assert a==b,(a,b)
    expected=outcome[0]=='success'
    assert (a[0]==0)==expected,(a,outcome)
    if expected and archive.read_bytes()==compressed(raw_archive([*(member(p,x) for p,x in BASE.items()),member('manifest.json',manifest(BASE))])):
        a,b=[invoke(k,False) for k in pair]
        assert a==b,(a,b)
        assert len(a[3])==3
        return 2
    return 1

def scale(read_pair,path,counts):
    for count in counts:
        files={f'files/agent/configs/docs/option-{i:07d}.txt':b'' for i in range(count)}
        path.write_bytes(compressed(raw_archive([*(member(p,x) for p,x in files.items()),member('manifest.json',manifest(files))])))
        # Separate timed/uninstrumented from retention and allocator diagnostics.
        mem={x:[] for x in read_pair};times={x:[] for x in read_pair};indices={}
        for side,(_,reader) in read_pair.items():
            result,callseq,indices[side]=trace(reader,path,{})
            assert result[0]=='success' and len(result[-1])==count
        for i in range(6):
            ordered=list(read_pair) if i%2==0 else list(reversed(read_pair))
            for side in ordered:
                reader=read_pair[side][1]
                if i<3:
                    tracemalloc.start()
                    result=reader(path)
                    live,peak=tracemalloc.get_traced_memory()
                    tracemalloc.stop()
                    assert len(result[1])==count
                    mem[side].append((live,peak));del result
                else:
                    t=time.perf_counter_ns()
                    result=reader(path)
                    times[side].append((time.perf_counter_ns()-t)/1e6)
                    del result
        print('scale',count,'archive bytes',path.stat().st_size,'TarInfo index peaks',indices,
              'median traced live/peak B', {side:tuple(int(median(x[i] for x in values)) for i in (0,1)) for side,values in mem.items()},
              'median reader ms',{side:round(median(values),3) for side,values in times.items()},flush=True)

def run(mode,perf):
    pair={}
    for side in ('old','new'):
        p=HERE/mode/side/'scripts/settings-migration.py'
        pair[side]=(p,runpy.run_path(str(p))['read_archive'])
    all_counts=Counter();peaks={side:0 for side in pair};cli=0;pass_count=0;errors=0
    with tempfile.TemporaryDirectory(prefix='proteus-settings-tar-ab-') as temp:
        temp=Path(temp)
        for name,path,limits in scenarios(temp):
            a,b=[trace(f,path,limits) for _,f in pair.values()]
            assert a[:2]==b[:2],(mode,name,a,b)
            for side,peak in (('old',a[2]),('new',b[2])):
                peaks[side]=max(peaks[side],peak)
            if sys.version_info >= (3,13):
                assert b[2]==0,(mode,name,b[2])
            else:
                assert a[2]==b[2],(mode,name,a[2],b[2])
            all_counts.update(label for label,phase,_ in a[1] if phase=='call')
            pass_count+=1;errors+=a[0][0]=='error'
            # CLI traces of parser EOFError expose source-code line numbers by design.
            if name in {'small','pax-global','gnu-long','empty-members','split-gzip','split-gzip-three',
                         'tail-raw','tail-gzip','negative-gzip','checksum','missing-manifest','bad-manifest',
                         'bad-roots','file-list-diverges','duplicate-manifest','duplicate-member',
                         'absolute-presentation','parent-name','folder','symbolic','hardlink','unknown-type',
                         'declared-oversize'}:
                cli+=cli_mode(pair,path,a[0])
        print(sys.version.split()[0],mode,pass_count,'direct A/B,',errors,'exact errors;',
              cli,'real CLI pairs; gzip/read/tar traces',dict(all_counts),'TarInfo peak',peaks,flush=True)
        if perf and mode=='clean':
            scale(pair,temp/'benchmark.tar.gz',[25,500,10000] if sys.version_info>=(3,13) else [])
if __name__=='__main__':
    for mode in ('clean','stack'):
        run(mode,'--perf' in sys.argv)

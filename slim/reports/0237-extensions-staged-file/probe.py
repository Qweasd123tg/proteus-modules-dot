"""Native Python file operations only. No Cargo, network, app, or deployment."""
import contextlib, hashlib, importlib.util, io, json, os, re, shutil, stat, sys, tempfile
from pathlib import Path
from unittest.mock import patch
import zipfile

here=Path(__file__).resolve().parent
os.chdir(here)
tempfile.tempdir=str(here)
assert os.geteuid()!=0
def sha(b):
    return hashlib.sha256(b).hexdigest()
def load(side):
    spec=importlib.util.spec_from_file_location('package_'+side, here/side/'package.py')
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod
def one(mod,top,kind,state,fault,mask):
    package=top/"пакет A"
    binary=top/"new"
    package.mkdir()
    body=b"\x01binary data\xff"
    binary.write_bytes(body)
    binary.chmod(0o751)
    for name,b in [('asset.txt',b'asset'),('nested/π.js',b'\x00contents'),('nested/empty',b'')]:
        item=package/name
        item.parent.mkdir(exist_ok=True)
        item.write_bytes(b)
        os.utime(item,(1700000000,1700000000))
    folder=package/"bin" if kind=='dev' else top/"output with spaces"
    dest=folder/(package.name if kind=='dev' else package.name+'.zip')
    backup=top/"sibling"
    if state=='parent-link':
        (top/"actual").mkdir()
        folder.symlink_to(top/"actual",target_is_directory=True)
    elif state=='parent-file':
        folder.write_bytes(b'not a folder')
    elif state!='fresh':
        folder.mkdir()
    if state in {'existing','readonly','no-write','hardlink','parent-link'}:
        dest.write_bytes(b'old')
        if state=='hardlink': os.link(dest,backup)
        if state=='readonly': dest.chmod(0o400)
        if state=='no-write': folder.chmod(0o555)
    if state=='target-dir': dest.mkdir()
    if state in {'link','broken-link'}:
        if state=='link': backup.write_bytes(b'original')
        dest.symlink_to(backup)
    events=[]
    temp,fd=None,None
    mkdir,mkstemp,close,copy2,write,testzip,replace,unlink=(
        Path.mkdir,tempfile.mkstemp,os.close,shutil.copy2,zipfile.ZipFile.write,
        zipfile.ZipFile.testzip,os.replace,Path.unlink)
    def norm(s):
        s=str(s)
        if temp is not None: s=s.replace(temp,"<tmp>")
        elif state=="no-write":
            s=re.sub(re.escape(str(folder/("."+dest.name+".")))+r"[a-z0-9_]{8}(?=\x27)", "<tmp>", s)
        return s.replace(str(top),"<session>")
    def snap(p):
        try: mode=p.lstat().st_mode
        except (FileNotFoundError,NotADirectoryError): return "-"
        if stat.S_ISLNK(mode): return '@'+norm(os.readlink(p))
        if stat.S_ISDIR(mode): return 'dir'
        return [stat.S_IMODE(mode),p.stat().st_nlink,sha(p.read_bytes())]
    def fail(label):
        if fault==label or (label=='write' and fault=='write-cleanup'):
            raise OSError('injected '+label)
    def makedir(path,*a,**kw):
        assert path==folder and kw=={'parents':True,'exist_ok':True}
        events.append("mkdir")
        fail("mkdir")
        return mkdir(path,*a,**kw)
    def create(*a,**kw):
        nonlocal temp,fd
        assert kw==dict(prefix='.'+dest.name+'.',dir=folder)
        events.append("mkstemp")
        fail("mkstemp")
        fd,temp=mkstemp(*a,**kw)
        return fd,temp
    def shut(d):
        nonlocal fd
        assert d==fd
        events.append("close")
        fail("close")
        close(d)
        fd=None
    def copied(src,dst,*a,**kw):
        assert src==binary and dst==temp
        events.append("copy")
        fail("before-write")
        ret=copy2(src,dst,*a,**kw)
        fail("write")
        if fault=='signal': raise KeyboardInterrupt("after write")
        return ret
    def member(z,src,arc,*a,**kw):
        events.append("zip:"+str(arc))
        fail("before-write")
        ret=write(z,src,arc,*a,**kw)
        fail("write")
        if fault=='signal': raise KeyboardInterrupt("after write")
        return ret
    def validate(z):
        events.append("check")
        fail("check")
        if fault=='bad-crc': return 'bad entry'
        return testzip(z)
    def swap(a,b):
        assert a==temp and b==dest
        events.append("replace")
        fail("replace")
        replace(a,b)
        fail("after-replace")
    def clean(p,*a,**kw):
        assert p==Path(temp) and kw=={'missing_ok':True}
        events.append("cleanup")
        if fault=='write-cleanup': raise OSError("injected cleanup")
        fail("cleanup")
        return unlink(p,*a,**kw)
    before=snap(dest)
    sibling=snap(backup)
    out=io.StringIO()
    caught=None
    old=os.umask(mask)
    try:
        with (patch.object(Path,"mkdir",makedir),patch.object(tempfile,"mkstemp",create),
              patch.object(os,"close",shut),patch.object(shutil,"copy2",copied),
              patch.object(zipfile.ZipFile,"write",member),patch.object(zipfile.ZipFile,"testzip",validate),
              patch.object(os,"replace",swap),patch.object(Path,"unlink",clean),contextlib.redirect_stdout(out)):
            try:
                if kind=='dev': mod.selected_develop(package,binary)
                else: mod.publish_archive(package,folder)
            except BaseException as e:
                caught=[type(e).__name__,norm(e)]
    finally:
        os.umask(old)
        if state=='no-write': folder.chmod(0o755)
        if fd is not None: close(fd)
    after=snap(dest)
    residue=snap(Path(temp)) if temp else "-"
    replaced='replace' in events and fault!='replace' and state!='target-dir'
    if not replaced:
        assert before==after,(state,fault,after)
        assert caught,(state,fault,events)
    elif kind=='dev':
        assert after==[0o751,1,sha(body)],after
    else:
        assert after[0]==0o600
        with zipfile.ZipFile(dest) as z:
            assert z.testzip() is None
            assert z.namelist()==['asset.txt','nested/empty','nested/π.js']
    if state=='hardlink' and replaced:
        assert snap(backup)==[sibling[0],1,sibling[-1]]
    else:
        assert snap(backup)==sibling
    if fault=='close':
        assert 'cleanup' not in events and residue!='-'
    if fault=='write-cleanup': assert residue!='-'
    if fault not in ('close','write-cleanup'): assert residue=='-'
    if fault!='ok': assert caught is not None
    if fault=='ok' and state in ('fresh','existing','readonly','hardlink','link','broken-link'):
        assert caught is None
    return [kind,state,fault,oct(mask),events,caught,norm(out.getvalue()),after,residue,snap(backup)]
def run(side):
    mod=load(side)
    rows=[]
    for kind in ('dev','zip'):
        cases=['ok','mkdir','mkstemp','close','before-write','write','signal','replace','after-replace','cleanup','write-cleanup']
        if kind=='zip': cases+=['check','bad-crc']
        for mask in [0o022,0o077]:
            for state in ['fresh','existing','readonly','hardlink','link','broken-link','parent-link','parent-file','no-write','target-dir']:
                for case in cases if state in ('fresh','existing','readonly','hardlink','link','broken-link') else ['ok']:
                    with tempfile.TemporaryDirectory(dir=here) as root:
                        rows.append(one(mod,Path(root),kind,state,case,mask))
    data=(json.dumps(rows,sort_keys=True,ensure_ascii=False,separators=(',',':'))+'\n').encode()
    print(side,len(rows),len(data),sha(data),'failures',sum(r[5] is not None for r in rows))
    return rows,data
reference,raw=run('before')
for side in sys.argv[1:]:
    after,data=run(side)
    assert reference==after,next(((a,b) for a,b in zip(reference,after) if a!=b),len(after))
    assert raw==data
(here/'matrix.json').write_bytes(raw)
print('Exact parity: emitted bytes, mode/nlink, stdout/errors, operation order, retained old files, sibling links, cleanup residue.')


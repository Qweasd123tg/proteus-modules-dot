#!/usr/bin/env python3
"""Exact pinned Files SDK workspace and actual Desktop synthetic wire gate."""
from pathlib import Path
import hashlib,json,os,platform,re,resource,shutil,stat,subprocess,sys,tarfile,time,tomllib,urllib.parse
assert __debug__ and sys.flags.isolated and sys.dont_write_bytecode
BUNDLE=Path(__file__).resolve().parent
assert BUNDLE.name=="files-live-sdk-wire-v1-2" and len(sys.argv)==4
RUN=Path(sys.argv[1]).resolve(); REPORT=Path(sys.argv[2]).resolve(); GRANT=sys.argv[3]
assert not RUN.exists() and REPORT.is_dir() and not any(REPORT.iterdir())
assert RUN.parent==REPORT.parent and RUN.name.startswith("files-sdk-wire-v1-2-")
assert os.environ["GITHUB_REPOSITORY"]=="Qweasd123tg/proteus-modules-dot"
assert os.environ["GITHUB_REF"]=="refs/heads/ci/files-live-sdk-wire-20270101-v1-2"
assert os.environ["GITHUB_EVENT_NAME"]=="push" and os.environ["GITHUB_RUN_ATTEMPT"]=="1"
event=json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text());before=os.environ["DOT_EXPECTED_BEFORE"]
assert re.fullmatch("[0-9a-f]{40}",before) and event["before"]==before
assert event["after"]==os.environ["GITHUB_SHA"]!=before and event["ref"]==os.environ["GITHUB_REF"]
assert event["repository"]["full_name"]==os.environ["GITHUB_REPOSITORY"]
assert event["created"] is False and event["deleted"] is False
M=1024**2;G=1024**3
def ident(p):
    p=Path(p);assert p.is_file() and not p.is_symlink(),p
    with p.open("rb") as f:h=hashlib.file_digest(f,"sha256").hexdigest()
    return {"bytes":p.stat().st_size,"sha256":h}
def sha(p):return ident(p)["sha256"]
def load(p):assert Path(p).is_file() and not Path(p).is_symlink();return json.loads(Path(p).read_bytes())
def save(p,x):
    with Path(p).open("x",encoding="utf-8") as f:json.dump(x,f,indent=2,sort_keys=True);f.write("\n")
assert sha(BUNDLE/"manifest.json")==GRANT
P=load(BUNDLE/"manifest.json")
assert {p.name for p in BUNDLE.iterdir()}==set(P["bundle"])|{"manifest.json"}
for n,w in P["bundle"].items():assert ident(BUNDLE/n)==w,n
sys.path.insert(0,str(BUNDLE))
import own_child as owner
import phase_supervision as sup
assert Path(owner.__file__).resolve()==BUNDLE/"own_child.py" and Path(sup.__file__).resolve()==BUNDLE/"phase_supervision.py"
owner.install()
assert platform.system()=="Linux" and platform.machine()=="x86_64"
assert 'VERSION_ID="24.04"' in Path("/etc/os-release").read_text()
RUN.mkdir(mode=0o700);deadline=time.monotonic()+140*60
cpu=min(os.sched_getaffinity(0))
for n in ("home","tmp","rustup-home","cargo-bootstrap","cargo-ext","cargo-desktop","ext-test-target","ext-release-target","desktop-target","ext-fetch-target","desktop-fetch-target"):
    (RUN/n).mkdir(mode=0o700)
for n in ("cache","config","data","state","runtime"):(RUN/"home"/("xdg-"+n)).mkdir(mode=0o700)
env={"PATH":"/usr/bin:/bin","HOME":str(RUN/"home"),"TMPDIR":str(RUN/"tmp"),"TMP":str(RUN/"tmp"),"TEMP":str(RUN/"tmp"),
     "LC_ALL":"C.UTF-8","TZ":"UTC","GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":"/dev/null","GIT_TERMINAL_PROMPT":"0",
     "GIT_LFS_SKIP_SMUDGE":"1","CARGO_HOME":str(RUN/"cargo-bootstrap"),"RUSTUP_HOME":str(RUN/"rustup-home"),
     "CARGO_BUILD_JOBS":"1","CARGO_INCREMENTAL":"0","CARGO_NET_RETRY":"0","CARGO_HTTP_TIMEOUT":"60",
     "CARGO_NET_GIT_FETCH_WITH_CLI":"true","RUST_TEST_THREADS":"1","CARGO_PROFILE_DEV_DEBUG":"0","CARGO_PROFILE_TEST_DEBUG":"0",
     "PYTHONDONTWRITEBYTECODE":"1","NO_PROXY":"127.0.0.1,localhost","no_proxy":"127.0.0.1,localhost"}
for n in ("cache","config","data","state"):env["XDG_"+n.upper()+"_HOME"]=str(RUN/"home"/("xdg-"+n))
env["XDG_RUNTIME_DIR"]=str(RUN/"home/xdg-runtime")
network={}
for k in ("SSL_CERT_FILE","SSL_CERT_DIR","HTTP_PROXY","HTTPS_PROXY","http_proxy","https_proxy"):
    if k not in os.environ:continue
    v=os.environ[k]
    if "proxy" in k.lower():
        u=urllib.parse.urlsplit(v if "://" in v else "http://"+v);assert u.username is None and u.password is None
    network[k]=v
def resources(initial=False,desktop=False):
    owner.pending();a=os.statvfs(RUN);b=os.statvfs("/tmp")
    m=next(int(l.split()[1])*1024 for l in Path("/proc/meminfo").read_text().splitlines() if l.startswith("MemAvailable:"))
    root=Path("/sys/fs/cgroup").resolve()
    for line in Path("/proc/self/cgroup").read_text().splitlines():
        _,controllers,rel=line.split(":",2)
        if controllers:continue
        leaf=(root/rel.lstrip("/")).resolve();assert leaf.is_relative_to(root)
        for q in (leaf,*leaf.parents):
            if not q.is_relative_to(root):break
            limit=q/"memory.max";current=q/"memory.current"
            if limit.exists() and current.exists():
                cap=limit.read_text().strip()
                if cap!="max":m=min(m,max(0,int(cap)-int(current.read_text().strip())))
    r={"disk":a.f_bavail*a.f_frsize,"tmp":b.f_bavail*b.f_frsize,"mem":m}
    assert r["disk"]>=(8*G if initial else 2*G) and r["tmp"]>=(512*M if initial else 128*M)
    assert r["mem"]>=((8*G if desktop else 4*G) if initial else 1536*M),r
    assert time.monotonic()<deadline
    assert sum(p.stat().st_size for p in REPORT.iterdir() if p.is_file())<=512*M,"aggregate report cap"
    return r
def command(name,argv,cwd=RUN,e=None,seconds=120,*,net=False,kernel=1024*M,logs=64*M,desktop=False,pin=False,initial=True):
    assert re.fullmatch("[A-Za-z0-9_.-]+",name);e=env if e is None else e
    o=REPORT/(name+".stdout");r=REPORT/(name+".stderr");rp=REPORT/(name+".receipt.json")
    assert not any(x.exists() for x in (o,r,rp))
    entry=resources(initial,desktop);minimum=dict(entry)
    soft,hard=resource.getrlimit(resource.RLIMIT_FSIZE)
    assert kernel>=logs>0 and (soft==resource.RLIM_INFINITY or soft>=kernel) and (hard==resource.RLIM_INFINITY or hard>=kernel)
    start=time.monotonic();started=time.time_ns();cleanup={};failure=None;child=None
    actual=list(map(str,argv))
    if pin:actual=["/usr/bin/taskset","-c",str(cpu),*actual]
    try:
        with o.open("xb") as f,r.open("xb") as g:
            with owner.owned(actual,cwd=cwd,env={**e,**network} if net else e,stdout=f,stderr=g,
                             cleanup=cleanup,preexec_fn=sup.limit_child_files(kernel)) as (child,cleanup):
                while True:
                    z=resources();minimum={k:min(minimum[k],z[k]) for k in minimum}
                    assert o.stat().st_size+r.stat().st_size<=logs and time.monotonic()-start<seconds
                    if owner.leader_exited(child):break
                    time.sleep(.15)
        assert o.stat().st_size+r.stat().st_size<=logs and time.monotonic()-start<seconds
        z=resources();minimum={k:min(minimum[k],z[k]) for k in minimum}
    except BaseException as exc:failure=repr(exc)[:4096]
    receipt={"argv":actual,"cwd":str(cwd),"provision_network":net,"env_keys":sorted(set(e)|set(network if net else {})),
             "started_ns":started,"elapsed_seconds":time.monotonic()-start,"deadline_seconds":seconds,
             "kernel_file_cap":kernel,"aggregate_log_cap":logs,"entry":entry,"minimum":minimum,
             "rc":None if child is None else child.returncode,"failure":failure,"cleanup":cleanup,
             "stdout":sup.evidence(o,logs),"stderr":sup.evidence(r,logs)}
    save(rp,receipt)
    assert child is not None and child.returncode==0 and failure is None,receipt
    assert not receipt["stdout"]["oversized"] and not receipt["stderr"]["oversized"]
    assert cleanup["leader_rc"]==0 and not any(cleanup[k] for k in ("live_before","live_after","inspection_errors","kill_errors"))
    return o
def git(repo,*args):
    owner.pending();assert time.monotonic()<deadline
    return subprocess.check_output(["/usr/bin/git","-c","core.hooksPath=/dev/null","-C",str(repo),*map(str,args)],env=env,timeout=60,stderr=subprocess.STDOUT)
def gs(repo,*args):return git(repo,*args).decode().strip()
def snap(repo,meta,change):
    assert gs(repo,"rev-parse","HEAD")==meta["head"]
    assert not git(repo,"diff","--name-only","-z") and not git(repo,"ls-files","--others","--exclude-standard","-z")
    assert {os.fsdecode(x) for x in git(repo,"diff","--cached","--name-only","-z").split(b"\0") if x}==set(change)
    files={}
    for raw in git(repo,"ls-files","--stage","-z").split(b"\0"):
        if not raw:continue
        f,n=raw.split(b"\t",1);mode,blob,stage=f.decode().split();n=os.fsdecode(n);q=repo/n
        assert stage=="0" and n not in files and not Path(n).is_absolute() and ".." not in Path(n).parts and q.parent.resolve().is_relative_to(repo)
        if mode=="120000":assert q.is_symlink();b=os.fsencode(os.readlink(q))
        else:
            assert mode in ("100644","100755") and q.is_file() and not q.is_symlink()
            assert bool(q.stat().st_mode&stat.S_IXUSR)==(mode=="100755")
            b=q.read_bytes()
        assert hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==blob,n
        files[n]={"mode":mode,"blob":blob,"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
    for n,w in meta["blobs"].items():assert files[n]["blob"]==change.get(n,w),(n,files[n])
    for n,w in change.items():assert files[n]["blob"]==w
    return {"head":meta["head"],"tree":gs(repo,"rev-parse","HEAD^{tree}"),"files":files}
def heads(label,required):
    seen={}
    for k,m in P["repos"].items():
        try:
            o=command(label+"-"+k,["/usr/bin/git","-c","credential.helper=","ls-remote","--heads",m["url"],"refs/heads/main"],net=True,kernel=8*M,logs=2*M,initial=False)
            row=o.read_text().split()
            assert len(row)==2 and re.fullmatch("[0-9a-f]{40}",row[0]) and row[1]=="refs/heads/main",row
            seen[k]={"observed":row[0],"pinned":m["head"],"matches":row[0]==m["head"]}
            if required: assert seen[k]["matches"],k
        except Exception as e:
            if required: raise
            seen[k]={"observed":None,"pinned":m["head"],"matches":None,"error":repr(e)[:4096]}
    save(REPORT/(label+".json"),seen);return seen
def checkout(k,m):
    q=RUN/k;q.mkdir(mode=0o700)
    command(k+"-init",["/usr/bin/git","init","-q"],q,kernel=8*M,logs=2*M)
    command(k+"-fetch",["/usr/bin/git","-c","credential.helper=","fetch","--no-tags","--depth=1",m["url"],m["head"]],q,seconds=900,net=True)
    command(k+"-checkout",["/usr/bin/git","-c","core.hooksPath=/dev/null","checkout","--detach","FETCH_HEAD"],q,seconds=180)
    s=snap(q,m,{});save(REPORT/(k+"-source-before.json"),s);return q,s
def config_guard(repo,home):
    for d in (repo,*repo.parents):
        for n in ("config","config.toml"):
            p=d/".cargo"/n
            if p.exists() or p.is_symlink():
                assert d==repo and p.is_file() and not p.is_symlink()
                assert gs(repo,"ls-files","--error-unmatch",str(p.relative_to(repo)))
    for d in (home,RUN/"home"/".cargo"):
        for n in ("config","config.toml"):assert not (d/n).exists() and not (d/n).is_symlink()
def metadata(repo,home,log):
    rows={};lock={(x["name"],x["version"],x.get("source")):x for x in tomllib.loads((repo/"Cargo.lock").read_text())["package"]}
    for p in load(log)["packages"]:
        source=p.get("source");k=(p["name"],p["version"],source);assert k in lock,k
        mf=Path(p["manifest_path"]);assert mf.is_file() and not mf.is_symlink();q=mf.resolve()
        row={"package":p["name"],"version":p["version"],"source":source,"manifest":str(q),"manifest_identity":ident(q)}
        if source=="registry+https://github.com/rust-lang/crates.io-index":
            stem=p["name"]+"-"+p["version"];a=list((home/"registry/cache").glob("*/"+stem+".crate"))
            assert len(a)==1 and sha(a[0])==lock[k]["checksum"],stem
            assert q==home/"registry/src"/a[0].parent.name/stem/"Cargo.toml"
            row["archive"]={"path":str(a[0]),**ident(a[0])}
        elif source and source.startswith("git+"):
            c=source.rsplit("#",1)[-1];assert q.is_relative_to(home/"git/checkouts") and re.fullmatch("[0-9a-f]{40}",c)
            assert gs(q.parent,"rev-parse","HEAD")==c;row["commit"]=c
        else:assert source is None and q.is_relative_to(repo)
        assert p["id"] not in rows;rows[p["id"]]=row
    return rows
def artifacts(log,target,meta):
    out=[];tests={};artifact_paths=set();finished=[]
    started=load(REPORT/(log.name.removesuffix(".stdout")+".receipt.json"))["started_ns"]
    for line in log.read_text().splitlines():
        if not line.lstrip().startswith("{"):continue
        e=json.loads(line);reason=e.get("reason")
        if reason=="build-finished":finished.append(e["success"])
        if reason!="compiler-artifact":continue
        p=meta[e["package_id"]];t=e["target"];key=json.dumps([e["package_id"],t["kind"],t["name"],e["features"],e["profile"]],sort_keys=True)
        assert e["fresh"] is False
        a={"package":p,"kind":t["kind"],"target":t["name"],"features":e["features"],"profile":e["profile"],"files":[]}
        for n in e["filenames"]:
            q=Path(n);assert q.resolve().is_relative_to(target) and q.is_file() and not q.is_symlink() and q.stat().st_mtime_ns>=started,q
            a["files"].append({"path":str(q),**ident(q),"mtime_ns":q.stat().st_mtime_ns})
        assert a["files"];path_key=(key,tuple(sorted(f["path"] for f in a["files"])))
        assert path_key not in artifact_paths;artifact_paths.add(path_key);out.append(a)
        if e["profile"]["test"] and e.get("executable"):
            q=Path(e["executable"]);assert q.resolve().is_relative_to(target) and os.access(q,os.X_OK) and str(q) not in tests
            with q.open("rb") as f:assert f.read(4)==b"\x7fELF"
            tests[str(q)]={"path":str(q),**ident(q),"mtime_ns":q.stat().st_mtime_ns,"package":p["package"],"manifest":p["manifest"],"target":t["name"],"kind":t["kind"]}
    assert finished==[True] and tests
    return {"artifacts":out,"tests":tests}
def seal(o):
    for x in [f for a in o["artifacts"] for f in a["files"]]+list(o["tests"].values()):
        q=Path(x["path"]);assert ident(q)=={"bytes":x["bytes"],"sha256":x["sha256"]} and q.stat().st_mtime_ns==x["mtime_ns"],q
def compiled_sources(a):
    # Fresh Cargo cache was provisioned from official exact lock archives. Verify
    # actual compiled source trees against those archive bytes, not metadata alone.
    rows={}
    for item in a["artifacts"]:
        p=item["package"];key=json.dumps([p["package"],p["version"],p["source"]],sort_keys=True)
        if key in rows:continue
        row={"manifest":p["manifest"],"manifest_identity":ident(p["manifest"]),"source":p["source"]}
        assert row["manifest_identity"]==p["manifest_identity"]
        if "archive" in p:
            ar=Path(p["archive"]["path"]);assert ident(ar)=={"bytes":p["archive"]["bytes"],"sha256":p["archive"]["sha256"]}
            root=Path(p["manifest"]).parent;stem=root.name;seen={};dirs=set();total=0
            with tarfile.open(ar,"r:gz") as tar:
                for z in tar:
                    parts=z.name.rstrip("/").split("/")
                    assert parts and parts[0]==stem and all(x not in ("",".","..") for x in parts)
                    if len(parts)==1:assert z.isdir();continue
                    rel=Path(*parts[1:]);n=rel.as_posix();assert not rel.is_absolute()
                    dirs.update(x.as_posix() for x in rel.parents if x.as_posix()!=".")
                    if z.isdir():dirs.add(n);continue
                    assert z.isfile() and not z.issym() and not z.islnk() and n not in seen
                    assert 0<=z.size<=256*M
                    with tar.extractfile(z) as f:h=hashlib.file_digest(f,"sha256").hexdigest()
                    q=root/rel;assert ident(q)=={"bytes":z.size,"sha256":h},q
                    seen[n]={"bytes":z.size,"sha256":h};total+=z.size
                    assert len(seen)<=100000 and total<=2*G
            marker=root/".cargo-ok";assert marker.is_file() and not marker.is_symlink() and marker.read_bytes()==b'{"v":1}'
            actual_files=set();actual_dirs=set()
            for q in root.rglob("*"):
                assert not q.is_symlink() and q.resolve()==q
                n=q.relative_to(root).as_posix()
                if q.is_file():actual_files.add(n)
                else:assert q.is_dir();actual_dirs.add(n)
            assert actual_files==set(seen)|{".cargo-ok"} and actual_dirs==dirs,(stem,len(actual_files),len(seen))
            row["archive"]=p["archive"];row["source_files"]=len(seen);row["source_bytes"]=total
            row["tree_sha256"]=hashlib.sha256(json.dumps(seen,sort_keys=True,separators=(",",":")).encode()).hexdigest()
        elif "commit" in p:
            q=Path(p["manifest"]).parent
            assert gs(q,"rev-parse","HEAD")==p["commit"] and not git(q,"diff","--name-only","-z") and not git(q,"diff","--cached","--name-only","-z")
            row["commit"]=p["commit"]
        rows[key]=row;resources()
    return rows
def roster(log):
    lines=log.read_text().splitlines();names=[l[:-6] for l in lines if l.endswith(": test")];b=[l[:-11] for l in lines if l.endswith(": benchmark")]
    assert len(names)==len(set(names)) and len(b)==len(set(b))
    assert re.fullmatch(f"{len(names)} tests?, {len(b)} benchmarks?",lines[-1])
    assert all(not l or l.endswith((": test",": benchmark")) or l==lines[-1] for l in lines)
    return sorted(names),sorted(b)
def results(log,filtered=False):
    out=[]
    for l in log.read_text().splitlines():
        if l.startswith("test result:"):
            m=re.fullmatch(r"test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out; finished in .+",l);assert m,l
            a,b,c,d,e=map(int,m.groups());assert b==d==0 and (filtered or c==e==0)
            out.append({"passed":a,"failed":b,"ignored":c,"measured":d,"filtered":e})
    assert out and sum(r["passed"] for r in out)>0
    return out
def suite_results(log,lists):
    # Cargo serial test invocation, exact target headers and stdout test names.
    # A test can print arbitrary JSON between its name and libtest's final "ok";
    # compare complete names independently of that output, then exact pass result.
    lines=(REPORT/"ext-workspace.stderr").read_text().splitlines()
    ordered=[]
    for l in lines:
        if not l.lstrip().startswith(("Running ","Doc-tests ")):continue
        doc=l.lstrip()=="Doc-tests proteus_extension"
        if doc:ordered.append(("doc",None));continue
        assert l.lstrip().startswith("Running "),l
        found=[path for path in lists if l.rstrip().endswith("("+path+")") or l.rstrip().endswith("/"+Path(path).name+")")]
        assert len(found)==1,l
        ordered.append(("elf",found[0]))
    assert len(ordered)==41 and len(set(ordered))==41
    assert {p for k,p in ordered if k=="elf"}==set(lists) and ordered.count(("doc",None))==1
    suites=[];cur=None
    for l in log.read_text().splitlines():
        m=re.fullmatch(r"running (\d+) tests?",l)
        if m:
            assert cur is None;cur={"running":int(m.group(1)),"names":[]};continue
        if l.startswith("test ") and not l.startswith("test result:"):
            assert cur is not None
            name=re.match(r"test (.+?) \.\.\. (?:.*)",l)
            assert name,l
            cur["names"].append(name.group(1));continue
        if l.startswith("test result:"):
            assert cur is not None
            m=re.fullmatch(r"test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in .+",l)
            assert m and int(m.group(1))==cur["running"]==len(cur["names"])
            assert len(cur["names"])==len(set(cur["names"]))
            cur["names"].sort();suites.append(cur);cur=None
    assert cur is None and len(suites)==len(ordered)==41
    for (kind,path),suite in zip(ordered,suites):
        if kind=="elf":assert suite["names"]==lists[path]["names"],(path,suite)
        else:
            assert len(suite["names"])==1 and suite["names"][0] in P["ext_doctest"]["names"],suite
    assert sum(s["running"] for s in suites)==1261
    return [{"kind":kind,"path":path,**suite} for (kind,path),suite in zip(ordered,suites)]
def main():
    applied=False;ext=None;ep=None;done=None
    try:
        resources(True,True);save(REPORT/"bundle.json",{"grant":GRANT,"manifest":P,"dot_head":os.environ["GITHUB_SHA"],"dot_before":before,"cpu":cpu})
        heads("head-before",required=True)
        missing=[]
        for n in P["ubuntu_packages"]:
            r=subprocess.run(["/usr/bin/dpkg-query","-W","-f=$"+"{Status}",n],env=env,capture_output=True,text=True,timeout=30)
            if r.returncode or r.stdout!="install ok installed":missing.append(n)
        if missing:
            command("apt-update",["/usr/bin/sudo","-n","/usr/bin/timeout","--kill-after=10s","240s","apt-get","update"],seconds=270,net=True)
            command("apt-install",["/usr/bin/sudo","-n","/usr/bin/env","DEBIAN_FRONTEND=noninteractive","/usr/bin/timeout","--kill-after=10s","300s","apt-get","install","--no-install-recommends","-y",*missing],seconds=330,net=True)
        command("host-packages",["/usr/bin/dpkg-query","-W","-f=$"+"{Package}\t$"+"{Version}\t$"+"{Architecture}\n",*P["ubuntu_packages"]])
        command("host-uname",["/usr/bin/uname","-a"]);command("host-python",[sys.executable,"--version"])
        ru=shutil.which("rustup");assert ru and Path(ru).is_file()
        h=command("rustup-help",[ru,"toolchain","install","--help"]);assert "--no-self-update" in h.read_text()
        command("rust-install",[ru,"toolchain","install","1.100.1","--profile","minimal","--component","rustfmt","--no-self-update"],seconds=900,net=True)
        rustc=Path(command("rustc-path",[ru,"which","--toolchain","1.100.1","rustc"]).read_text().strip()).resolve()
        cargo=Path(command("cargo-path",[ru,"which","--toolchain","1.100.1","cargo"]).read_text().strip()).resolve()
        tool=rustc.parent;assert cargo.parent==tool and tool.is_relative_to(RUN/"rustup-home")
        assert sha(cargo)==P["toolchain"]["cargo"] and sha(rustc)==P["toolchain"]["rustc"]
        rv=command("rustc-version",[rustc,"-vV"]).read_text();assert all(x in rv for x in ("release: 1.100.1\n","commit-hash: 20ddd01716a87c0fcf06ae4752d85a4abc15bcdf\n","host: x86_64-unknown-linux-gnu\n"))
        cv=command("cargo-version",[cargo,"-V"]).read_text();assert cv.startswith("cargo 1.100.1 ")
        save(REPORT/"toolchain.json",{"rustc":ident(rustc),"cargo":ident(cargo),"rustdoc":ident(tool/"rustdoc"),"rustc_version":rv,"cargo_version":cv})
        desktop,db=checkout("desktop",P["repos"]["desktop"]);ext,eb=checkout("ext",P["repos"]["ext"])
        assert load(desktop/"repositories.json")["extensions"]["rev"]==P["repos"]["ext"]["head"]
        assert sha(ext/"Cargo.lock")==P["ext_lock_sha"]
        assert {r["id"] for r in load(ext/"proteus-catalog.json")["entries"]}==set(P["packages"])
        for n,w in P["packages"].items():
            p=ext/"packages"/n/"extension.json"
            assert gs(ext,"hash-object",str(p.relative_to(ext)))==w and load(p)["command"]==["bin/"+n] and load(p)["protocol"]==1
        patch=BUNDLE/"candidate.patch";assert sha(patch)==P["patch_sha"]
        command("patch-check",["/usr/bin/git","-c","core.hooksPath=/dev/null","apply","--check","--index",patch],ext)
        command("patch-apply",["/usr/bin/git","-c","core.hooksPath=/dev/null","apply","--index",patch],ext);applied=True
        ep=snap(ext,P["repos"]["ext"],P["post_blobs"]);assert {n for n,x in ep["files"].items() if x!=eb["files"][n]}==set(P["post_blobs"])
        save(REPORT/"ext-source-patched.json",ep)
        node_path=shutil.which("node",path=os.environ["PATH"]);assert node_path
        node=Path(node_path).resolve();assert node.is_absolute() and os.access(node,os.X_OK) and not node.is_symlink()
        assert node.name=="node"
        node_id=ident(node);nv=command("node-version",[node,"--version"]).read_text().strip()
        vm=re.fullmatch(r"v(\d+)\.(\d+)\.(\d+)(?:[-+][A-Za-z0-9.+-]+)?",nv)
        assert vm and int(vm.group(1))>=P["node_min_major"],nv
        node_bin=str(node.parent)
        save(REPORT/"node.json",{"path":str(node),"runner_lookup":node_path,"version":nv,**node_id})
        def ce(k,target):
            p=node_bin+":"+str(tool)+":/usr/bin:/bin"
            assert Path(shutil.which("node",path=p)).resolve()==node and Path(shutil.which("cargo",path=p)).resolve()==cargo and Path(shutil.which("rustc",path=p)).resolve()==rustc
            return {**env,"PATH":p,"CARGO_HOME":str(RUN/("cargo-"+k)),"RUSTC":str(rustc),"RUSTDOC":str(tool/"rustdoc"),"CARGO_TARGET_DIR":str(target),"CARGO_NET_OFFLINE":"true"}
        et=RUN/"ext-test-target";er=RUN/"ext-release-target";dt=RUN/"desktop-target";ee=ce("ext",et);de=ce("desktop",dt)
        for k,repo,e in (("ext",ext,ee),("desktop",desktop,de)):
            config_guard(repo,Path(e["CARGO_HOME"]))
            n=dict(e,CARGO_TARGET_DIR=str(RUN/(k+"-fetch-target")));n.pop("CARGO_NET_OFFLINE")
            command(k+"-fetch-lock",[cargo,"fetch","--locked"],repo,n,1800,net=True,desktop=k=="desktop")
        assert not any(et.iterdir()) and not any(er.iterdir()) and not any(dt.iterdir())
        em=command("ext-metadata",[cargo,"metadata","--format-version","1","--locked","--offline","--filter-platform","x86_64-unknown-linux-gnu"],ext,ee,300)
        emr=metadata(ext,Path(ee["CARGO_HOME"]),em);save(REPORT/"ext-dependencies.json",emr)
        assert len(emr)==P["ext_metadata_packages"] and len([p for p in emr.values() if p["source"] and p["source"].startswith("registry+")])==27
        el=command("ext-build-tests",[cargo,"test","--workspace","--locked","--offline","--jobs","1","--no-run","--message-format=json-render-diagnostics"],ext,ee,1800)
        ea=artifacts(el,et,emr);save(REPORT/"ext-artifacts.json",ea);seal(ea)
        es=compiled_sources(ea);save(REPORT/"ext-compiled-sources.json",es)
        lists={};total=0;observed=set()
        expected={(x["package"],x["kind"],x["target"]):x for x in P["ext_workspace_roster"]}
        assert len(expected)==40 and sum(x["count"] for x in expected.values())==1260
        assert len(ea["tests"])==40
        for i,(path,rec) in enumerate(sorted(ea["tests"].items())):
            assert len(rec["kind"])==1
            key=(rec["package"],rec["kind"][0],rec["target"]);assert key in expected and key not in observed,key
            observed.add(key);want=expected[key]
            pl=command(f"ext-roster-{i:03d}",[path,"--list"],Path(rec["manifest"]).parent,ee,120,kernel=128*M,logs=8*M,initial=False)
            names,benches=roster(pl)
            suffixes=sorted(n.rsplit("::",1)[-1] for n in names)
            h=hashlib.sha256(("\n".join(suffixes)+"\n").encode()).hexdigest()
            assert not benches and len(names)==len(set(suffixes))==want["count"] and h==want["suffix_sha256"],(key,len(names),h)
            pl=command(f"ext-ignored-roster-{i:03d}",[path,"--list","--ignored"],Path(rec["manifest"]).parent,ee,120,kernel=128*M,logs=8*M,initial=False)
            assert roster(pl)==([],[])
            lists[path]={"package":rec["package"],"kind":rec["kind"],"target":rec["target"],"names":names,"benchmarks":benches,"suffix_sha256":h};total+=len(names)
        assert total==1260 and observed==set(expected)
        save(REPORT/"ext-rosters.json",lists);seal(ea)
        ex=command("ext-workspace",[cargo,"test","--workspace","--locked","--offline","--jobs","1","--","--test-threads=1"],ext,ee,1800)
        sums=results(ex);assert len(sums)==41 and sum(x["passed"] for x in sums)==1261
        suite_detail=suite_results(ex,lists)
        save(REPORT/"ext-workspace-summary.json",{"built_test_roster_total":total,"result_summaries":sums,"built_targets":len(lists),"exact_suites":suite_detail});seal(ea)
        assert compiled_sources(ea)==es
        assert snap(ext,P["repos"]["ext"],P["post_blobs"])==ep
        start=time.time_ns()
        command("ext-package-dev",[sys.executable,"-B","package.py","--dev"],ext,ce("ext",er),1800)
        bins={}
        for n,w in P["packages"].items():
            q=ext/"packages"/n/"bin"/n;built=er/"release"/n
            assert gs(ext,"hash-object",f"packages/{n}/extension.json")==w and os.access(q,os.X_OK)
            assert ident(q)==ident(built) and built.stat().st_mtime_ns>=start,n
            with q.open("rb") as f:assert f.read(4)==b"\x7fELF"
            bins[n]={"path":str(q),"source_artifact":str(built),**ident(q)}
        assert len(bins)==13 and {p.parent.name for p in (ext/"packages").glob("*/extension.json")}==set(bins)
        save(REPORT/"ext-release-binaries.json",bins)
        assert snap(ext,P["repos"]["ext"],P["post_blobs"])==ep
        assert compiled_sources(ea)==es and ident(node)==node_id
        dm=command("desktop-metadata",[cargo,"metadata","--format-version","1","--locked","--offline","--filter-platform","x86_64-unknown-linux-gnu","--no-default-features"],desktop,de,600,desktop=True)
        dmr=metadata(desktop,Path(de["CARGO_HOME"]),dm);save(REPORT/"desktop-dependencies.json",dmr)
        assert any(x["package"]=="proteus-contracts" and x.get("commit")==P["contract"] for x in dmr.values())
        dl=command("desktop-build-test",[sys.executable,"-B","scripts/test.py","-p","proteus-native","--bin","proteus-native","--no-default-features","--locked","--offline","--jobs","1","--no-run","--message-format=json-render-diagnostics"],desktop,de,4200,desktop=True)
        da=artifacts(dl,dt,dmr);save(REPORT/"desktop-artifacts.json",da);seal(da)
        ds=compiled_sources(da);save(REPORT/"desktop-compiled-sources.json",ds)
        assert len(da["tests"])==1;rec=next(iter(da["tests"].values()))
        assert rec["package"]=="proteus-native" and rec["target"]=="proteus-native" and rec["kind"]==["bin"]
        exe=Path(rec["path"]);name=P["desktop_test"]
        pl=command("desktop-roster",[exe,"--list"],desktop,de,120,desktop=True,kernel=128*M,logs=8*M,initial=False)
        names,_=roster(pl);assert names.count(name)==1
        pl=command("desktop-ignored-roster",[exe,"--list","--ignored"],desktop,de,120,desktop=True,kernel=128*M,logs=8*M,initial=False)
        ignored,_=roster(pl);assert ignored.count(name)==1
        marker=RUN/"wire-complete";assert not marker.exists() and not marker.is_symlink()
        we={**de,"PROTEUS_TEST_EXTENSIONS_SOURCE":str(ext),"PROTEUS_TEST_WIRE_COMPLETED":str(marker)}
        p=command("desktop-actual-wire",[exe,name,"--ignored","--exact","--test-threads=1","--nocapture"],desktop,we,900,desktop=True,kernel=128*M,logs=32*M,pin=True,initial=False)
        lines=p.read_text().splitlines();assert sum(x.strip()=="running 1 test" for x in lines)==1 and sum(x==f"test {name} ... ok" for x in lines)==1
        sums2=results(p,filtered=True)
        assert len(sums2)==1 and sums2[0]["passed"]==1 and sums2[0]["ignored"]==0
        assert marker.is_file() and not marker.is_symlink() and marker.stat().st_size==0
        seal(da);assert compiled_sources(da)==ds
        assert compiled_sources(ea)==es and ident(node)==node_id
        for n,r in bins.items():assert ident(Path(r["path"]))==ident(Path(r["source_artifact"]))=={"bytes":r["bytes"],"sha256":r["sha256"]},n
        assert snap(desktop,P["repos"]["desktop"],{})==db and snap(ext,P["repos"]["ext"],P["post_blobs"])==ep
        later_heads=heads("head-after",required=False)
        done={"measured_base":P["measured_base"],"desktop":P["repos"]["desktop"]["head"],"extensions":P["repos"]["ext"]["head"],"patch_sha256":P["patch_sha"],"ext_workspace":sums,"ext_release_bins":bins,"desktop_elf":rec,"desktop_test":name,"node":{"path":str(node),"version":nv,**node_id},"marker":ident(marker),"later_live_heads":later_heads,"scope":"exact pinned compatibility; full Extensions workspace and 13 shipped wire processes through actual Desktop parser; Desktop no-default-features, no UI/device/full Desktop workspace/performance claim; later live head movement requires separate compatibility review"}
    finally:
        if applied:
            assert ep is not None and snap(ext,P["repos"]["ext"],P["post_blobs"])==ep
            command("patch-reverse-check",["/usr/bin/git","-c","core.hooksPath=/dev/null","apply","--reverse","--check","--index",BUNDLE/"candidate.patch"],ext,initial=False)
            command("patch-reverse",["/usr/bin/git","-c","core.hooksPath=/dev/null","apply","--reverse","--index",BUNDLE/"candidate.patch"],ext,initial=False)
            assert snap(ext,P["repos"]["ext"],{})==eb
            save(REPORT/"ext-source-restored.json",{"head":eb["head"],"before_sha256":sha(REPORT/"ext-source-before.json"),"restored_clean":True})
    assert done is not None
    assert all(ident(BUNDLE/n)==w for n,w in P["bundle"].items())
    done["report_files"]={p.name:ident(p) for p in REPORT.iterdir() if p.is_file()}
    save(REPORT/"COMPLETE.json",done);print("LIVE_SDK_DESKTOP_WIRE_DONE",sha(REPORT/"COMPLETE.json"),flush=True)
try:main()
except BaseException as e:
    if not (REPORT/"FAILED.json").exists():save(REPORT/"FAILED.json",{"error":repr(e)[:4096],"complete":False})
    raise

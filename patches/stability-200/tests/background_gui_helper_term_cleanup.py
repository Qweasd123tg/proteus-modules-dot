import ctypes,json,os,selectors,signal,subprocess,sys,time
from pathlib import Path
data = {variant: Path(path).read_text()
        for variant,path in zip(("before","after"),sys.argv[1:3])}
if ctypes.CDLL(None,use_errno=True).prctl(36,1,0,0,0)!=0:
    raise OSError(ctypes.get_errno(),"PR_SET_CHILD_SUBREAPER")
helper=r'''
import json,os,subprocess,sys,time
assert sys.argv[1:]==["windows","fixture-session"],sys.argv
mode=os.environ["MCP_FIXTURE_MODE"]
if mode=="slow":
    subprocess.Popen([sys.executable,"-B","-c","import time; time.sleep(7)","fixture-persistent-peer"],
                     stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    time.sleep(7)
if mode=="error":
    print("fixture helper refused",file=sys.stderr)
    raise SystemExit(7)
print(json.dumps([{"title":"ordinary fixture window"}]))
'''
def find_child(parent, token, deadline):
    while time.monotonic()<deadline:
        for leaf in Path("/proc").iterdir():
            if not leaf.name.isdigit():
                continue
            try:
                pid=int(leaf.name)
                state, ppid,*_= (leaf/"stat").read_text().rsplit(")",1)[-1].split()
                if int(ppid)!=parent or state=="Z":
                    continue
                if token.encode() in (leaf/"cmdline").read_bytes():
                    return pid
            except (OSError,ValueError):
                continue
        time.sleep(0.005)
    raise TimeoutError("owned ordinary fixture subprocess did not reach blocking call")
def running(pid):
    try: return Path(f"/proc/{pid}/stat").read_text().rsplit(")",1)[-1].split()[0]!="Z"
    except FileNotFoundError: return False
def run(variant,mode):
    fd=os.memfd_create("mcp-benign-local-helper",os.MFD_CLOEXEC)
    os.write(fd,helper.encode())
    helper_path=f"/proc/{os.getpid()}/fd/{fd}"
    env={**os.environ,"PROTEUS_BACKGROUND_GUI_SESSION":"fixture-session","MCP_FIXTURE_MODE":mode}
    p=subprocess.Popen([sys.executable,"-B","-c",data[variant],"--helper",helper_path],
                       stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                       env=env,start_new_session=True)
    owned=peer=None
    def send(frame):
        p.stdin.write((json.dumps({"jsonrpc":"2.0",**frame})+"\n").encode()); p.stdin.flush()
    def recv():
        with selectors.DefaultSelector() as read:
            read.register(p.stdout,selectors.EVENT_READ)
            if not read.select(3):
                raise TimeoutError("MCP bridge response")
        return json.loads(p.stdout.readline())
    try:
        send({"id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25"}})
        assert recv()["result"]["protocolVersion"]=="2025-11-25"
        send({"id":2,"method":"tools/call","params":{"name":"windows","arguments":{}}})
        if mode=="slow":
            owned=find_child(p.pid,helper_path,time.monotonic()+2)
            peer=find_child(owned,"fixture-persistent-peer",time.monotonic()+2)
            assert os.getpgrp()!=os.getpgid(owned) and os.getpgid(owned)==os.getpgid(peer)
            p.send_signal(signal.SIGTERM)
            assert p.wait(timeout=3)==-signal.SIGTERM
            assert running(owned)==(variant=="before")
            if variant=="after":
                assert not os.path.exists(f"/proc/{owned}")
            assert running(peer)
            assert p.stdout.read()==b""
        else:
            frame=recv()
            assert frame["id"]==2,frame
            result=frame["result"]
            if mode=="normal":
                assert result=={"content":[{"type":"text","text":'[{"title": "ordinary fixture window"}]'}]}
            else:
                assert result=={"content":[{"type":"text","text":"background-gui windows failed: fixture helper refused"}],"isError":True}
            p.stdin.close()
            assert p.wait(timeout=2)==0
        print(variant,mode,"PASS",flush=True)
    finally:
        if p.poll() is None:
            p.kill(); p.wait(timeout=2)
        for pid in (owned,peer):
            if pid is None:
                continue
            try:
                ready, _ = os.waitpid(pid, os.WNOHANG)
            except ChildProcessError:
                continue
            if ready == 0:
                # Only an adopted child whose PID is still reserved can be signaled.
                try:
                    os.kill(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                os.waitpid(pid, 0)
        os.close(fd)
        for f in (p.stdin,p.stdout,p.stderr): f.close()
for n in range(3):
    for mode in ("slow","normal","error"):
        for variant in ("before","after"):
            run(variant,mode)


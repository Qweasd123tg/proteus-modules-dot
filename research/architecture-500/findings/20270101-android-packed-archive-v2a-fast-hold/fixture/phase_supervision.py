#!/usr/bin/env python3
"""Linux host fixture supervisor support; no product or compiler changes.

A child is started in its own session. Detect leader exit with waitid/WNOWAIT,
never Popen.poll()/wait() before group cleanup: the unreaped leader reserves its
PID, so killpg cannot target a reused unrelated group ID after leader exit.
"""
import hashlib,os,resource,signal,time,base64
from pathlib import Path

M=1024*1024
BUILD_FILE_CAP=32*M
BUILD_LOG_CAP=4*M
SYMBOL_LOG_CAP=2*M
DISASM_LOG_CAP=8*M
RUN_FILE_CAP=M
RUN_LOG_CAP=M
PREFIX_CAP=64*1024

def limit_child_files(cap):
    """Only tighten inherited limits. No compiler artifact cap below ordinary
    expected output: compiler gets 32 MiB per file, diagnostic/fixture files
    use their smaller caps; independent parent log/aggregate poll remains.
    """
    soft,hard=resource.getrlimit(resource.RLIMIT_FSIZE)
    assert type(cap)is int and cap>0
    assert soft==resource.RLIM_INFINITY or soft>=cap,("inherited fsize soft",soft,cap)
    assert hard==resource.RLIM_INFINITY or hard>=cap,("inherited fsize hard",hard,cap)
    def set_cap():
        resource.setrlimit(resource.RLIMIT_FSIZE,(cap,cap))
    return set_cap

def leader_exited(child):
    assert child.returncode is None,"leader reaped before group cleanup"
    state=os.waitid(os.P_PID,child.pid,os.WEXITED|os.WNOHANG|os.WNOWAIT)
    return state is not None and state.si_pid==child.pid

def live_group_members(pgid):
    """Only session/group IDs of current own group's live Linux processes.
    The unreaped leader keeps its PID unique during this scan.
    """
    members=[]
    for p in Path("/proc").iterdir():
        if not p.name.isdecimal():continue
        try:
            line=(p/"stat").read_text()
            fields=line[line.rfind(")")+1:].split()
            state=fields[0];group=int(fields[2]);session=int(fields[3])
        except (OSError,ValueError,IndexError):continue
        if group==pgid and session==pgid and state not in ("Z","X","x"):
            members.append(int(p.name))
    return sorted(members)

def cleanup_group(child):
    """Always signal our own group even when the leader has already exited
    or proc enumeration fails. Hold unreaped leader until inspection/kill,
    then reap exactly once in finally. Any inspection/kill error is returned
    and fails the calling step, not silently treated as a clean group.
    """
    assert child.returncode is None,"cleanup requires unreaped leader"
    pgid=child.pid
    before=[];remaining=[];inspection_errors=[];kill_errors=[];signaled=True
    try:
        try:
            before=live_group_members(pgid)
        except BaseException as e:
            inspection_errors.append(repr(e))
        finally:
            # No inspection failure may skip signaling the owned PGID.
            try:os.killpg(pgid,signal.SIGKILL)
            except ProcessLookupError:signaled=False
            except OSError as e:
                signaled=False;kill_errors.append(repr(e))
                # Still signal our unreaped leader directly if group kill failed.
                try:os.kill(pgid,signal.SIGKILL)
                except ProcessLookupError:pass
                except OSError as e:kill_errors.append(repr(e))
        try:
            end=time.monotonic()+5.
            remaining=live_group_members(pgid)
            while remaining and time.monotonic()<end:
                time.sleep(.05)
                remaining=live_group_members(pgid)
        except BaseException as e:
            inspection_errors.append(repr(e))
    finally:
        # A terminating (but already Z) member cannot run. Reap leader after
        # group signal/inspection, not before, avoiding PGID reuse.
        try:child.wait(timeout=5)
        except TimeoutExpired:
            raise RuntimeError(f"own child not reaped after group SIGKILL: {pgid}, live members {remaining}")
    return {"pgid":pgid,"signaled":signaled,"live_before":before,
        "live_after":remaining,"inspection_errors":inspection_errors,
        "kill_errors":kill_errors,"leader_rc":child.returncode}

# Import TimeoutExpired without creating a process or thread.
from subprocess import TimeoutExpired

def digest(path,maximum=8*M,expected_bytes=None):
    p=Path(path);size=p.stat().st_size
    assert p.is_file() and size<=maximum,(str(p),size,maximum)
    if expected_bytes is not None:assert size==expected_bytes,(str(p),size,expected_bytes)
    with p.open("rb")as f:return hashlib.file_digest(f,"sha256").hexdigest()

def evidence(path,cap):
    p=Path(path);size=p.stat().st_size
    if size<=cap:
        return {"bytes":size,"sha256":digest(p,cap,size),"oversized":False}
    # Preserve original raw file but don't hash/read the oversize body.
    with p.open("rb")as f:prefix=f.read(PREFIX_CAP)
    return {"bytes":size,"sha256":None,"oversized":True,
        "prefix_bytes":len(prefix),"prefix_sha256":hashlib.sha256(prefix).hexdigest()}

def capture(f,cap):
    size=os.fstat(f.fileno()).st_size;f.seek(0)
    if size>cap:
        prefix=f.read(PREFIX_CAP)
        return {"bytes":size,"sha256":None,"oversized":True,
            "prefix_bytes":len(prefix),"prefix_sha256":hashlib.sha256(prefix).hexdigest(),
            "prefix_b64":base64.b64encode(prefix).decode()}
    data=f.read(cap)
    assert len(data)==size
    return {"bytes":size,"sha256":hashlib.sha256(data).hexdigest(),"oversized":False,
        "prefix_b64":base64.b64encode(data).decode()}

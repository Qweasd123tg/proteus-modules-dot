"""Exact-input A/B for the Component v1 wire ID grammar; ordinary local fixtures."""
import collections
import hashlib
import importlib.util
import itertools
import json
import os
from pathlib import Path
import re
import select
import subprocess
import sys
import tempfile

MOD="examples/modules/component_runtime.py"
TOOL="examples/modules/tgrep-search/tool.py"
EXPORT={"slot":"tool","module_id":"tgrep_search"}
COMPONENT={**EXPORT,"contract_version":"v1","composition":"ordered_many"}
TOKENS=["","0","1","2","8","-0","-1","+1","00","01","001","10","12",
        " 1","1 ","01\n","1_0","𝟏","٠","０","¹","²","①","1²","9\N{ZERO WIDTH JOINER}",
        "1.0","0x1","\n","x","∞","日本","\x00"]
CANONICAL=re.compile(r"0|[1-9][0-9]*",re.ASCII)

def repr_error(cls,message):
    return ("error",cls,message)

def oracle(value,kind,direction="h",current=7,allow_zero=False):
    initial=kind=="init"
    label="initialize id" if initial else "component wire id"
    if not isinstance(value,str):
        return repr_error("ProtocolError",f"{label} must be a string")
    segments=value.split(":")
    if len(segments)!=3 or segments[0]!=direction:
        detail="must be host-directed" if initial else f"has wrong direction: {value!r}"
        return repr_error("ProtocolError",f"{label} {detail}")
    numbers=[]
    for raw in segments[1:]:
        # Standard Python digit-conversion exceptions are an existing detail,
        # not part of a new acceptance rule. Check left-to-right.
        if raw.isdigit():
            try:
                parsed=int(raw)
            except ValueError as problem:
                return repr_error("ValueError",str(problem))
            if CANONICAL.fullmatch(raw):
                numbers.append(parsed)
                continue
        detail="must be canonical" if initial else f"is not canonical: {value!r}"
        return repr_error("ProtocolError",f"{label} {detail}")
    generation,seq=numbers
    if initial:
        if seq:
            return repr_error("ProtocolError","initialize id sequence must be zero")
        return ("ok",generation)
    if generation!=current:
        return repr_error("ProtocolError",f"component wire id has stale generation: {value!r}")
    if seq==0 and not allow_zero:
        return repr_error("ProtocolError",f"component wire id sequence must be non-zero: {value!r}")
    return ("ok",seq)

def load(directory):
    path=directory/MOD
    spec=importlib.util.spec_from_file_location("_core_wire_id_fixture",path)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def json_bytes(value):
    return json.dumps(value,separators=(",",":"),ensure_ascii=False).encode()+b"\n"

def local_matrix(directory):
    mod=load(directory)
    runtime=mod.ComponentRuntime(lambda _: {},lambda *_: {})
    d=hashlib.sha256()
    counts=collections.Counter()
    def run(value,kind,direction="h",generation=7,allow_zero=False):
        try:
            result=runtime._initialize_generation(value) if kind=="init" else mod.parse_wire_id(
                value,direction,generation,allow_zero)
            actual=("ok",result)
        except Exception as problem:
            actual=repr_error(type(problem).__name__,str(problem))
        expected=oracle(value,kind,direction,generation,allow_zero)
        assert actual==expected, ("oracle mismatch",value,kind,direction,generation,allow_zero,actual,expected)
        counts[(kind,actual[0])]+=1
        d.update(json_bytes([value,kind,direction,generation,allow_zero,actual]))
    candidates=list(itertools.chain(
        [None,False,1,[],{},"","h","m:","h:7","h:7:1:2","h:7:1\x00"],
        (f"{tag}:{one}:{two}" for tag,one,two in itertools.product(("h","m","x"),TOKENS,TOKENS)),
        [f"h:{'9'*4301}:1",f"h:7:{'9'*4301}",f"h:01:{'9'*4301}",f"h:{'9'*4300}:0",
         f"h:7:{'9'*4300}"]))
    for value in candidates:
        run(value,"init")
        for direction in ("h","m"):
            for generation in (0,1,7):
                for allow_zero in (False,True):
                    run(value,"frame",direction,generation,allow_zero)
    print("grammar",sorted(counts.items()),d.hexdigest())

    counts=collections.Counter()
    def convert(value):
        counts["int"]+=1
        return int(value)
    mod.int=convert
    for n in range(512):
        assert runtime._initialize_generation(f"h:{n}:0")==n
        assert mod.parse_wire_id(f"h:{n}:{n+1}","h",n,False)==n+1
    print("number-conversions",counts["int"])

def ready(conn):
    readers,_,_=select.select([conn.stdout],[],[],8)
    assert readers,"stdio response timeout"
    data=conn.stdout.readline()
    assert data.endswith(b"\n"),(conn.poll(),data)
    return data

def request(connection, raw_id, init=False):
    if init:
        body={"protocol_version":"proteus.component/v1","component_id":"wire-fixture",
              "exports":[{**COMPONENT,"module_config":{},"host_features":[]}]}
        frame={"jsonrpc":"2.0","id":raw_id,"method":"initialize","params":body}
    else:
        frame={"jsonrpc":"2.0","id":raw_id,"method":"list","params":{
            "export":EXPORT,"lineage":{"root_invocation_id":raw_id,"parent_invocation_id":None,"depth":0},
            "params":None}}
    encoded=json_bytes(frame)
    connection.stdin.write(encoded)
    connection.stdin.flush()
    return encoded

def close(conn, status):
    conn.stdin.close()
    assert conn.wait(timeout=8)==status, (status, conn.returncode)
    assert not conn.stdout.read()
    return conn.stderr.read()

def native(directory):
    seen=collections.Counter()
    d=hashlib.sha256()
    with tempfile.TemporaryDirectory(prefix="core-wire-id-") as work:
        env={"HOME":work,"TMPDIR":work,"PATH":os.defpath,"LANG":"C.UTF-8","PYTHONHASHSEED":"1"}
        def spawn():
            return subprocess.Popen([sys.executable,"-B",str(directory/TOOL)],
                stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,cwd=work)

        def update(*records):
            for record in records:
                d.update(record if isinstance(record,bytes) else json_bytes(record))

        for value in ["h:7:0","h:0:0","h:2:0","h:432198021:0",None,True,3,{},[],
                      "x:7:0","h:7:0:0","h:7","h:7:1","h:07:0","h:7:00","h:٢:0","h:7:²",
                      "h:٠:²","h:7:Ⅳ","h:7: 0","h:+7:0","h:7:"]:
            conn=spawn()
            try:
                encoded=request(conn,value,True)
                raw=ready(conn)
                actual=json.loads(raw)
                expected=oracle(value,"init",current=7)
                assert actual["id"]==value
                if expected[0]=="ok":
                    assert actual["result"]=={"protocol_version":"proteus.component/v1",
                        "component_id":"wire-fixture","exports":[{**COMPONENT,
                        "module_features":[],"config_schema":None}]}
                    assert not close(conn,0)
                    seen["init accepted"]+=1
                    update(encoded,raw,"exit=0")
                else:
                    assert actual["error"]=={"code":-32602,"message":expected[2]},(value,actual,expected)
                    assert not close(conn,2)
                    seen["init rejected"]+=1
                    update(encoded,raw,"exit=2")
            finally:
                if conn.poll() is None:
                    conn.kill()
                    conn.wait()
                for stream in (conn.stdin,conn.stdout,conn.stderr):
                    stream.close()

        for value in ["h:7:1","h:7:2","h:7:99999","m:7:1","h:8:1","h:0:1","h:7:0","h:8:0",
                      "h:7:01","h:07:1","h:7:1:1","h:7:−1","h: 7:1","h:7:1_0","h:7:²",
                      "h:٠:²","bogus",None,False,123]:
            conn=spawn()
            try:
                startup=request(conn,"h:7:0",True)
                manifest=ready(conn)
                assert json.loads(manifest)["result"]["exports"][0]["slot"]=="tool"
                update(startup,manifest)
                encoded=request(conn,value)
                expected=oracle(value,"frame",current=7)
                if expected[0]=="ok":
                    raw=ready(conn)
                    msg=json.loads(raw)
                    assert msg["id"]==value and msg["result"]["result"][0]["spec"]["name"]=="search"
                    assert not close(conn,0)
                    seen["frame accepted"]+=1
                    update(encoded,raw,"exit=0")
                else:
                    stderr=close(conn,1).decode()
                    # Python traceback locations change with a source refactor.
                    # The final exception type and complete diagnostic do not.
                    tail=stderr.splitlines()[-1]
                    qual=("component_runtime." if expected[1]=="ProtocolError" else "")
                    assert tail==qual+expected[1]+": "+expected[2], (value,tail,expected)
                    seen["frame rejected"]+=1
                    update(encoded,tail,"exit=1")
            finally:
                if conn.poll() is None:
                    conn.kill()
                    conn.wait()
                for stream in (conn.stdin,conn.stdout,conn.stderr):
                    stream.close()
    print("native",sorted(seen.items()),d.hexdigest())

if __name__=="__main__":
    root=Path(sys.argv[1]).resolve()
    local_matrix(root)
    native(root)

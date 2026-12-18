#!/usr/bin/env python3
"""Stand-alone local stdio A/B. Intended for a pinned pair of real worker binaries."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import time
import uuid

def uid(n): return str(uuid.UUID(int=n))
EXPORT = {"slot":"session_storage","module_id":"conversation"}
CHUNKS = "proteus/history_chunks_v1"
DELTA = "proteus/history_delta_v1"
def line(v): return json.dumps(v, ensure_ascii=False, separators=(",", ":")).encode() + b"\n"

class Client:
    def __init__(self, binary, mode, generation=1):
        self.p = subprocess.Popen([binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.seq = 0
        self.generation = generation
        chunks = mode=="multipart"
        _, initialized, _ = self.call_frame("initialize", {
            "protocol_version":"proteus.component/v1","component_id":"storage-test",
            "exports":[dict(EXPORT, contract_version="v1", composition="select_one",
                            module_config={},host_features=[])],
            **({"_meta":{CHUNKS:True}} if chunks else {}),
        }, init=True)
        manifest = initialized["result"]
        assert manifest["component_id"]=="storage-test", manifest
        features = manifest.get("_meta",{})
        assert (features.get(CHUNKS) is True)==chunks, features
        if mode!="legacy":
            assert features.get(DELTA) is True, features
    def close(self):
        if self.p.stdin.closed: return
        self.p.stdin.close()
        self.p.wait(timeout=10)
        assert not self.p.returncode
    def call_frame(self, method, params, init=False):
        ident = f"h:{self.generation}:{self.seq}"
        self.seq += 1
        if not init:
            params = {"export":EXPORT,"lineage":{"root_invocation_id":ident,
                      "parent_invocation_id":None,"depth":0},"params":params}
        self.p.stdin.write(line({"jsonrpc":"2.0","id":ident,"method":method,"params":params}))
        self.p.stdin.flush()
        frames=[]
        start=time.monotonic_ns()
        while True:
            data=self.p.stdout.readline()
            assert data, (method, self.p.poll())
            frames.append(data)
            if b'"method":"$/proteus/historyChunk"' not in data:
                break
        elapsed=(time.monotonic_ns()-start)/1e6
        frames_decoded=list(map(json.loads, frames))
        terminal=frames_decoded[-1]
        assert terminal["id"]==ident
        if len(frames)>1:
            result=terminal["result"]
            if "conversation" in result["state"]:
                root=result["state"]["conversation"]
            else:
                root=result["state"]
            body=root["messages"]
            key="history_seed" if "history_seed" in body else "added" if "added" in body else None
            array=body[key] if key else body
            expected=array["history_chunks"]
            rows=[]
            for f in frames_decoded[:-1]:
                p=f["params"]
                assert p["id"]==ident and p["offset"]==len(rows) and isinstance(p["rows"],list)
                rows.extend(p["rows"])
            assert len(rows)==expected and terminal["history_chunk_count"]==len(frames)-1
            if key: body[key]=rows
            else: root["messages"]=rows
        return ident,terminal, {
            "ms": round(elapsed,3), "bytes":sum(map(len,frames)),
            "sha":hashlib.sha256(b"".join(frames)).hexdigest(), "frames":len(frames)}
    def call(self, op, **kwargs):
        return self.call_frame("execute", dict(operation=op,**kwargs))
    def get(self, op, **kwargs):
        _,r,_=self.call(op,**kwargs)
        assert "error" not in r, r
        return r["result"]

def message(n, text_size, metadata_size):
    return dict(id=uid(10000+n),role="User",phase=None,name=None,tool_call_id=None,
                metadata={"fixture":{"label":"nested","tail":"m"*metadata_size,"list":[None,[32]]}},
                parts=[dict(part_id=uid(20000+n),provenance="user",scope="conversation",
                            payload={"Text":{"text":"δ\"\\\n" + "x"*text_size}})])
def commit(c, lease, revision, rows, n, mutation="append"):
    reply=c.get("commit",commit=dict(lease=lease,operation_id=uid(30000+n),expected=revision,
            attribution=dict(execution_id=None,thread_id=uid(400),turn_id=None),timestamp_ms=1234+n,
            entry=dict(kind="history_mutated",payload=dict(previous_revision=revision["history_revision"],
              new_revision=revision["history_revision"]+1,mutation=mutation,messages=rows,
              compaction=None,tool_results=[]))))
    return reply["ack"]["revision"]

def measure(binary, mode, rows, text_size, metadata_size, rounds):
    with tempfile.TemporaryDirectory(prefix="w79-stdio-") as d:
        d=Path(d); (d/"config").mkdir(); (d/"workspace").mkdir()
        c=Client(binary, mode)
        hist=[message(n,text_size,metadata_size) for n in range(rows)]
        receipts=[]
        history_base=None
        history_rows=[]
        def create(n):
            return c.get("create",config_root=str(d/"config"),workspace_path=str(d/"workspace"),
                         session_id=uid(n),parent_session_id=None)["descriptor"]["session"]
        def read(name, expected, lease, revision, delta_id=None, base=()):
            extra={"history_reply_v1":delta_id} if mode!="legacy" else {}
            if name=="read_committed_turn":
                extra.update(thread_id=uid(400),turn_id=uid(401))
            ident,res,art=c.call(name,lease=lease,**extra)
            assert "error" not in res, res
            state=res["result"]["state"]
            root=state["conversation"] if name=="resume" else state
            assert root["revision"]==revision
            if name=="read_committed_turn":
                assert state["changed_compactions"]==0
            m=root["messages"]
            if isinstance(m,dict):
                if "history_seed" in m:
                    decoded=m["history_seed"]
                    kind="seed"
                else:
                    assert m["history_base"]==delta_id
                    decoded=[]; added=iter(m["added"])
                    for at,src,n in m["spans"]:
                        decoded.extend(next(added) for _ in range(at-len(decoded)))
                        decoded.extend(base[src:src+n])
                    decoded.extend(added)
                    kind="delta"
            else:
                decoded=m
                kind="plain"
            assert decoded==expected, (name,len(decoded),len(expected),kind)
            receipts.append(dict(operation=name,kind=kind,**art))
            return (None if kind=="plain" else ident),decoded
        try:
            session=create(900)
            w=c.get("acquire_writer",session=session)
            lease,rev=w["lease"],w["revision"]
            for part in range(0,len(hist),32):
                rev=commit(c,lease,rev,hist[part:part+32],part)
            for _ in range(rounds):
                for name in ("resume","read_committed_turn"):
                    history_base,history_rows=read(name,hist,lease,rev,history_base,history_rows)
            newer=message(rows+1,text_size,metadata_size)
            hist.append(newer)
            rev=commit(c,lease,rev,[newer],rows+100)
            history_base,history_rows=read("resume",hist,lease,rev,history_base,history_rows)
            history_base,history_rows=read("read_committed_turn",hist,lease,rev,history_base,history_rows)
            other=c.get("acquire_writer",session=create(901))
            # A small ineligible reply does not replace the owned base, but
            # another sizeable session reseeds it without reusing this one.
            _,_=read("resume",[],other["lease"],other["revision"],history_base,history_rows)
            assert receipts[-1]["kind"]=="plain"
            other_history = [message(rows+2,70000,64)]
            other_revision=commit(c,other["lease"],other["revision"],other_history,rows+101)
            _,_=read("resume",other_history,other["lease"],other_revision,history_base,history_rows)
            assert receipts[-1]["kind"]==("plain" if mode=="legacy" else "seed")
            history_base,history_rows=read("resume",hist,lease,rev,history_base,history_rows)
            assert receipts[-1]["kind"]==("plain" if mode=="legacy" else "seed")
            c.get("release_writer",lease=lease)
            for name in ("resume","read_committed_turn"):
                extra={"thread_id":uid(400),"turn_id":uid(401)} if name=="read_committed_turn" else {}
                _,r,_=c.call(name,lease=lease,**extra)
                assert "error" in r and "writer" in str(r["error"]).lower(), r
            # A different worker generation may read the same committed journal,
            # but has no seed from the previous process.
            c.close()
            c=Client(binary, mode, generation=2)
            w=c.get("acquire_writer",session=session)
            assert w["revision"]==rev
            new_base, rows_after=read("resume",hist,w["lease"],rev,history_base,history_rows)
            assert receipts[-1]["kind"]==("plain" if mode=="legacy" else "seed")
            read("read_committed_turn",hist,w["lease"],rev,new_base,rows_after)
        finally:
            c.close()
        return receipts

def main():
    p=argparse.ArgumentParser()
    p.add_argument("baseline")
    p.add_argument("candidate",nargs="?")
    p.add_argument("--rows",type=int,default=160)
    p.add_argument("--text",type=int,default=8192)
    p.add_argument("--metadata",type=int,default=256)
    p.add_argument("--rounds",type=int,default=3)
    p.add_argument("--modes",nargs="+",choices=["legacy","delta","multipart"],default=["legacy","delta","multipart"])
    args=p.parse_args()
    for mode in args.modes:
        a=measure(str(Path(args.baseline).resolve()),mode,args.rows,args.text,args.metadata,args.rounds)
        b=measure(str(Path(args.candidate).resolve()),mode,args.rows,args.text,args.metadata,args.rounds) if args.candidate else None
        signature=lambda xs:[(r["operation"],r["kind"],r["bytes"],r["sha"],r["frames"]) for r in xs]
        if b is not None:
            assert signature(a)==signature(b),(mode,a,b)
        print(json.dumps({"mode":mode,"baseline":a,"candidate":b,"byte_identity": None if b is None else True}),flush=True)
if __name__ == "__main__": main()

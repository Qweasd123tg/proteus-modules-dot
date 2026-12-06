#!/usr/bin/env python3
"""A small host driver for one real known Modules process (not an SDK or mock)."""
import json
import os
from pathlib import Path
import selectors
import subprocess
import time

from unary_payload_oracle import FRAME,need,strict_json

SLOT="conversation_store_private"
MID="sqlite"
VERSION="v1"
METHOD="conversation_store_private.request"
MODE="conversation-sqlite-v1"
COMPONENT="fixture-conversation"
EXPORT={"slot":SLOT,"module_id":MID}
BASE_EXPORT=dict(EXPORT,contract_version=VERSION,composition="select_one")
MANIFEST={"protocol_version":"v3","component_id":COMPONENT,
          "exports":[dict(BASE_EXPORT,module_features=[],config_schema=None)]}


class Worker:
    def __init__(self,argv,raw_stderr,*,generation=1):
        need(generation>0,"host generation must be nonzero")
        self.generation=generation
        self.sequence=0
        self.last_rpc={}
        self.buffer=bytearray()
        self.argv=argv
        self.stderr=raw_stderr
        self.proc=None

    def __enter__(self):
        self.proc=subprocess.Popen(self.argv,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=self.stderr,
                                   start_new_session=False,bufsize=0)
        for fd in (self.proc.stdin.fileno(),self.proc.stdout.fileno()):
            os.set_blocking(fd,False)
        return self

    def __exit__(self,typ,value,tb):
        if self.proc.stdin and not self.proc.stdin.closed:
            self.proc.stdin.close()
        try:
            status=self.proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.proc.terminate()
            try:
                status=self.proc.wait(timeout=1)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                status=self.proc.wait(timeout=2)
            if typ is None:
                raise AssertionError("real child did not exit on normal v3 EOF")
        finally:
            self.proc.stdout.close()
        if typ is None:
            need(status==0,"real child did not exit successfully after EOF")

    @staticmethod
    def await_fd(fd,mask,end):
        with selectors.DefaultSelector() as s:
            s.register(fd,mask)
            remaining=end-time.monotonic()
            need(remaining>0 and s.select(remaining),"real v3 child request timed out")

    def raw(self,method,params):
        ident=f"h:{self.generation}:{self.sequence}"
        payload={"jsonrpc":"2.0","id":ident,"method":method,"params":params}
        raw=json.dumps(payload,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode()+b"\n"
        need(len(raw)<=FRAME,"fixture outbound frame exceeds v3 cap")
        end=time.monotonic()+7
        writer=self.proc.stdin.fileno()
        rdr=self.proc.stdout.fileno()
        view=memoryview(raw)
        while view:
            self.await_fd(writer,selectors.EVENT_WRITE,end)
            try:
                count=os.write(writer,view)
            except BlockingIOError:
                continue
            need(count>0,"real v3 pipe closed on send")
            view=view[count:]
        while self.buffer.find(10)<0:
            self.await_fd(rdr,selectors.EVENT_READ,end)
            try:
                more=os.read(rdr,65536)
            except BlockingIOError:
                continue
            need(more,"real child EOF before matching framed reply")
            self.buffer.extend(more)
            need(len(self.buffer)<=FRAME,"oversized child frame")
        first=self.buffer.index(10)+1
        line=bytes(self.buffer[:first]); del self.buffer[:first]
        out=strict_json(line)
        need(out.get("jsonrpc")=="2.0" and out.get("id")==ident and
             set(out) in ({"jsonrpc","id","result"},{"jsonrpc","id","error"}),
             "foreign RPC, callback, or response envelope from fixed callback-free child")
        self.sequence+=1
        self.last_rpc={"id":ident,"out_wire":raw,"in_wire":line}
        return out

    def initialize(self,launch):
        need(self.sequence==0,"fixture may initialize worker only once")
        reply=self.raw("initialize",{"protocol_version":"v3","component_id":COMPONENT,
                                    "exports":[dict(BASE_EXPORT,module_config=launch,host_features=[])]})
        need(reply.get("result")==MANIFEST,"real Rust child advertised unsupported authority or feature")
        return reply["result"]

    def invoke(self,payload):
        need(self.sequence>0,"fixture requires initialized worker")
        ident=f"h:{self.generation}:{self.sequence}"
        return self.raw(METHOD,{"export":EXPORT,"lineage":{"root_invocation_id":ident,
                        "parent_invocation_id":None,"depth":0},"params":payload})


def command(worker:Path,carrier:Path):
    # Only a scratch selected slot in the child mount, no source worker or
    # donor home. Root is trusted cwd, never an IPC/config path.
    return ["/usr/bin/bwrap","--die-with-parent","--dev","/dev","--proc","/proc",
            "--ro-bind","/usr","/usr","--symlink","usr/lib","/lib",
            "--symlink","usr/lib64","/lib64","--symlink","usr/bin","/bin",
            "--ro-bind",str(worker),"/runner/session-storage-module",
            "--bind",str(carrier),"/carrier","--chdir","/carrier","--tmpfs","/tmp",
            "--clearenv","--setenv","PATH","/usr/bin","--setenv","TMPDIR","/tmp",
            "--setenv","HOME","/tmp","--setenv","PROTEUS_INTERNAL_RECORD_STORE",MODE,
            "--","/runner/session-storage-module"]

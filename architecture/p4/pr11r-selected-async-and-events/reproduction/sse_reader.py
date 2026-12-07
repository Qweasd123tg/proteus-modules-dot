"""Bounded local SSE decoder for the selected normal command tests."""
import contextlib,json,socket,threading,time
from loopback_probe import LIMIT,must

class SSE:
    def __init__(self,peer,path,*,previous=None,defer_reads=False):
        headers={} if previous is None else {"Last-Event-ID":str(previous)}
        self.conn,self.response=peer.request("GET",path,accept="text/event-stream",extra=headers)
        must(self.response.status==200 and self.response.getheader("Content-Type")=="text/event-stream"
             and self.response.getheader("Cache-Control")=="no-cache",
             f"expected ordinary SSE envelope, got HTTP {self.response.status}")
        self.cv=threading.Condition()
        self.events=[]
        self.connected=False
        self.ended=False
        self.error=None
        self.stopping=False
        self.thread=threading.Thread(target=self.read,name="fixture-sse",daemon=True)
        if not defer_reads:
            self.start()

    def start(self):
        self.thread.start()

    def read(self):
        size=0
        fields=[]
        tag=None
        try:
            while True:
                line=self.response.readline(LIMIT+1)
                if not line:
                    break
                size+=len(line)
                must(size<LIMIT,"received oversized fixture stream")
                line=line.rstrip(b"\r\n")
                if line==b": connected":
                    self.connected=True
                elif line.startswith(b":"):
                    continue
                elif line.startswith(b"event:"):
                    tag=line[6:].strip()
                elif line.startswith(b"data:"):
                    fields.append(line[5:].lstrip(b" "))
                elif not line and fields:
                    must(self.connected and tag==b"output","wrong ordinary SSE frame type or missing connected frame")
                    msg=json.loads(b"\n".join(fields))
                    fields=[]
                    tag=None
                    must(msg.get("type")=="event","unexpected stdio/SSE error response")
                    e=msg["event"]
                    must(e.get("type") in ("session_snapshot","turn_output","execution_updated"),
                         "test stream leaked a Global, Runtime, or provisional event")
                    with self.cv:
                        self.events.append((time.monotonic_ns(),e))
                        self.cv.notify_all()
        except Exception as err:
            with self.cv:
                if not self.stopping:
                    self.error=err
        finally:
            try:
                self.response.close()
                self.conn.close()
            finally:
                with self.cv:
                    self.ended=True
                    self.cv.notify_all()

    def until(self,pred,timeout=3.5):
        def any_match():
            return next(((t,e) for t,e in self.events if pred(e)),None)
        with self.cv:
            ready=self.cv.wait_for(lambda: any_match() is not None or self.ended or self.error,timeout=timeout)
            if not ready or any_match() is None:
                raise AssertionError(f"required SSE frame missing: {[e['type'] for _,e in self.events]}; "
                                     f"ended={self.ended}; error={type(self.error).__name__ if self.error else None}")
            return any_match()

    def all(self):
        with self.cv:
            must(self.error is None,"SSE reader error")
            return list(self.events)

    def wait_closed(self):
        with self.cv:
            must(self.cv.wait_for(lambda:self.ended,timeout=3.5) and self.error is None,
                 "unknown fixture stream did not cleanly close at terminal error")

    def close(self):
        with self.cv:
            self.stopping=True
        with contextlib.suppress(OSError,AttributeError):
            self.conn.sock.shutdown(socket.SHUT_RDWR)
        if self.thread.ident is None:
            self.response.close()
        else:
            self.thread.join(timeout=1)
        self.conn.close()
        must(not self.thread.is_alive(),"SSE client did not disconnect")

    def __enter__(self):
        return self

    def __exit__(self,*_):
        self.close()


def is_snapshot(e):
    return e["type"]=="session_snapshot"


